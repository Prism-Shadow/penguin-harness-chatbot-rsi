"""End-to-end rehearsal using executable Python candidates and fake decks only."""
import argparse
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Barrier
from types import SimpleNamespace
from unittest.mock import Mock, patch

import compare_dispatch
import main as controller
import launch_wsl as launcher
from penguin_tasks import Dispatch
from public_history import PublicHistory
import report_run
import language_checks
from roster import CAPABILITY_PATHS
import setup_repro_env
import starter_bot
from workflow import (Development, Rejected, controller_fingerprint, digest, evaluate_bundle, export, frozen_handoff, git,
                      independent_evaluation, inspect, materialize, rank, read, save)


def label(value, wrong):
    return {"action":"answer","reference":value,"must":[[value]],"incompatible":[wrong],"rubric":"假题值"}


def deck(name):
    rows=[]
    for i in range(3):
        for side, good, bad in (("a","山河","云海"),("b","云海","山河")):
            rows.append({"id":f"{name}-{i}-{side}","skill":"revision","kind":"pair","metric":"objective",
                         "pair_id":f"{name}-{i}","variant":side,"turns":2,
                         "history":[f"第{i}组确认保留{good}","收到"],"prompt":"保留什么？",
                         "label":label(good,bad)})
    rows.append({"id":name+"-guard","skill":"knowledge","kind":"single","metric":"objective",
                 "variant":"single","turns":1,"history":[],"prompt":"保住这个公开保护题。","label":label("保留","错误")})
    return rows


def candidate(repo, body, name="bot.py", note=""):
    path=repo/"bot"/name
    path.parent.mkdir(exist_ok=True)
    path.write_text("from pathlib import Path\n\nclass Bot:\n    def reply(self, history):\n"+body,encoding="utf-8")
    message="preflight: fake bot\n\nProblem: Simulated task.\nFinding: Synthetic questions only.\nChange: Update fake answers.\nResult: Exercise the workflow.\nEvidence and metrics: Fake-deck verification."
    git(repo,"add","--","bot/"+name)
    git(repo,"commit","-m",message+note)
    return git(repo,"rev-parse","HEAD")


def rejected(function, token):
    try:
        function()
    except (ValueError, FileExistsError) as exc:
        if token and token not in str(exc):
            raise
    else:
        raise AssertionError("expected rejection")


def dispatch_fault(root):
    ledger=root/"fault-ledger.json"
    dispatch=Dispatch.__new__(Dispatch)
    dispatch.api=Mock()
    dispatch.project="fake-dev"
    dispatch.ledger=ledger
    dispatch.task_stall_seconds=5
    dispatch.task_hard_seconds=10
    dispatch.request_cap=8
    dispatch.used=0
    dispatch.routes,dispatch.records=[],[]
    dispatch.progress=None
    dispatch.api.call.side_effect=[{"config":{"maxTurns":8}}, {"config":{"maxTurns":8}},
                                  {"session":{"sessionId":"test"}}, None]
    dispatch.state=Mock(return_value={"status":"running","sandbox":{"mode":"workspace-write", "network":"none",
                        "backendsInUse":["penguin-bwrap"],"confinementSupported":True,
                        "noNetworkSupported":True,"masksPaths":True}})
    dispatch.events=Mock(side_effect=[[{"type":"request_begin"}]*9]*2)
    dispatch.abort=Mock(side_effect=RuntimeError("mock abort failure"))
    assert dispatch.run("answer_routing",root,"fake",0) is None
    try:
        dispatch.run("answer_routing",root,"fake",8)
    except RuntimeError as error:
        assert "halted" in str(error)
    else:
        raise AssertionError("abort failure must stop the experiment")
    saved=read(ledger)
    assert saved["state"]=="halted_after_dispatch" and saved["used"]==9 and saved["pending"]
    assert saved["tasks"][0]["result"]=="abort_failed"
    assert saved["stop_reason"]=="abort_failed" and not saved["tasks"][0]["request_count_complete"]
    dispatch.used=0
    dispatch.routes.clear()
    dispatch.records.clear()
    dispatch.api.call.side_effect=[{"config":{"maxTurns":8}},{"session":{"sessionId":"created"}}]
    dispatch.state.side_effect=ConnectionError("simulated status failure before dispatch")
    try:
        dispatch.run("answer_routing",root,"fake",8)
    except ConnectionError:
        pass
    else:
        raise AssertionError("expected the session status check to fail")
    saved=read(ledger)
    assert saved["state"]=="session_created" and saved["sessions"]==["/api/sessions/created"]
    assert dispatch.api.call.call_args.args[:2]==("POST","/api/projects/fake-dev/agents/answer_routing/sessions")
    dispatch.routes.clear()
    dispatch.api.call.side_effect=[{"config":{"maxTurns":8}},ConnectionError("lost response")]
    with patch.object(dispatch,"state",return_value={"status":"idle"}):
        try:
            dispatch.run("answer_routing",root,"fake",8)
        except ConnectionError:
            pass
        else:
            raise AssertionError("expected session creation response to fail")
    saved=read(ledger)
    assert saved["state"]=="creating_session" and not saved["sessions"]
    dispatch.api.call.side_effect=None
    dispatch.api.call.return_value={"sessions":[{"sessionId":"found","workspace":str(root)},
                                                {"sessionId":"other","workspace":"/other"}]}
    assert dispatch.recover_routes(saved)=={"/api/sessions/found"}


def watchdogs(root):
    from penguin_tasks import _count_requests
    assert _count_requests([
        {"type":"request_begin"},
        {"type":"request_end","status":"retryable"},
        {"type":"request_begin"},
        {"type":"request_end","status":"completed"},
    ])==1
    sandbox={"mode":"workspace-write","network":"none","backendsInUse":["penguin-bwrap"],
             "confinementSupported":True,"noNetworkSupported":True,"masksPaths":True}
    requests=[{"type":"request_begin"}]*8
    cases=(
        ("task_stalled",(requests,requests,requests),(0,1,6,7),8),
        ("task_time_limit",(requests,requests+[{"type":"text"}],requests),(0,4,10,11),8),
        ("request_overrun",(requests,requests,requests+[{"type":"request_begin"}]),(0,1,6,7),9),
    )
    for expected, events, clock, used in cases:
        ledger=root/(expected+".json")
        with patch("penguin_tasks.Client"):
            dispatch=Dispatch("fake",root,"fake-dev",ledger,5,10,8)
        dispatch.api.call.side_effect=[{"config":{"maxTurns":8}},{"session":{"sessionId":"watch"}},None]
        dispatch.state=Mock(return_value={"status":"running","sandbox":sandbox})
        dispatch.events=Mock(side_effect=events)
        dispatch.abort=Mock(side_effect=lambda route: dispatch.state.return_value.update(status="idle"))
        with (patch("penguin_tasks.time.monotonic",side_effect=clock),
              patch("penguin_tasks.time.sleep")):
            if expected=="request_overrun":
                try:
                    dispatch.run("answer_routing",root,"fake",8)
                except RuntimeError as error:
                    assert "reservation" in str(error)
                else:
                    raise AssertionError("an overrun after successful abort must halt")
            else:
                assert dispatch.run("answer_routing",root,"fake",8)["result"]==expected
        dispatch.abort.assert_called_once_with("/api/sessions/watch")
        saved=read(ledger)
        assert saved["used"]==used and saved["tasks"][0]["result"]==expected
        assert saved["state"]==("halted_after_dispatch" if expected=="request_overrun" else "idle")


def wave_budget(root):
    with patch("penguin_tasks.Client"):
        dispatch=Dispatch("fake",root,"fake-dev",root/"wave-budget.json",5,10,15)
    jobs=[SimpleNamespace(index=index,role="formatting",workspace=root,message="fake") for index in (1,2)]
    with patch.object(dispatch,"child") as child:
        rejected(lambda: dispatch.wave(jobs),"reservation")
    child.assert_not_called()
    assert read(dispatch.ledger)["used"]==0


def no_b1_exit(root):
    args=SimpleNamespace(optimizer="fake-opt",source=root,dev_api="fake",token_file=root,
                         task_stall_seconds=5,task_hard_seconds=10,requests=16,parallel=2)
    with (patch.object(launcher,"as_user",side_effect=subprocess.CalledProcessError(2,"optimize")) as commands,
          patch.object(launcher,"transfer") as transfer):
        assert launcher.run_pipeline(args,root/"optimizer",root/"evaluator",root)==2
    commands.assert_called_once()
    transfer.assert_not_called()


def bootstrap_work_orders():
    rows, _, _=controller.public_deck()
    by_id={row["id"]:row for row in rows}
    for number, (example_id, focus) in enumerate(controller.BOOTSTRAP_FOCUS,start=1):
        message=controller.bootstrap_order("fake-parent",number,rows)
        example=by_id[example_id]
        assert focus in message and example["prompt"] in message and example["label"]["reference"] in message
        assert "changed input values" in message and "Do not defer the commit to the next model request" in message
        assert ".local/self_check.py" in message
        assert ".local/self_check.py" not in controller.bootstrap_order("fake-parent",number,rows,self_check=False)
    assert controller.bootstrap_order("fake-parent",1,rows)!=controller.bootstrap_order("fake-parent",2,rows)


def lane_blackboard_and_scheduling():
    synth_deck=[
        {"id":"soc-j1","skill":"social","kind":"single","metric":"judge_only","turns":1,"history":[],
         "prompt":"寒暄1","label":label("好","差")},
        {"id":"soc-j2","skill":"social","kind":"single","metric":"judge_only","turns":1,"history":[],
         "prompt":"寒暄2","label":label("好","差")},
        {"id":"life-o1","skill":"life","kind":"single","metric":"objective","turns":1,"history":[],
         "prompt":"生活1","label":label("甲","乙")},
        {"id":"life-o2","skill":"life","kind":"single","metric":"objective","turns":1,"history":[],
         "prompt":"生活2","label":label("甲","乙")},
        {"id":"write-p1","skill":"writing","kind":"single","metric":"open","turns":1,"history":[],
         "prompt":"写作1","label":label("丙","丁")},
        {"id":"write-p2","skill":"writing","kind":"single","metric":"open","turns":1,"history":[],
         "prompt":"写作2","label":label("丙","丁")},
        {"id":"fmt-solved","skill":"format","kind":"single","metric":"objective","turns":1,"history":[],
         "prompt":"格式1","label":label("戊","己")},
        {"id":"know-o1","skill":"knowledge","kind":"single","metric":"objective","turns":1,"history":[],
         "prompt":"知识1","label":label("庚","辛")},
        {"id":"reas-o1","skill":"math","kind":"single","metric":"objective","turns":1,"history":[],
         "prompt":"推理1","label":label("壬","癸")},
    ]
    synth_outcome={
        "rows":[
            {"id":"soc-j1","pass":False,"reason":"judge_only"},
            {"id":"soc-j2","pass":False,"reason":"judge_only"},
            {"id":"life-o1","pass":False,"reason":"wrong"},
            {"id":"life-o2","pass":False,"reason":"wrong"},
            {"id":"write-p1","pass":False,"reason":"wrong"},
            {"id":"write-p2","pass":False,"reason":"wrong"},
            {"id":"fmt-solved","pass":True,"reason":"ok"},
            {"id":"know-o1","pass":False,"reason":"wrong"},
            {"id":"reas-o1","pass":False,"reason":"wrong"},
        ],
        "answers":["答"]*len(synth_deck),
    }
    pick0=controller.choose_cases(synth_outcome,synth_deck,0,"answer_routing")
    pick1=controller.choose_cases(synth_outcome,synth_deck,1,"answer_routing")
    assert len(pick0)==2 and {c["skill"] for c in pick0}=={"life","writing"}
    assert len(pick1)==2 and {c["skill"] for c in pick1}=={"life","writing"}
    assert [c["id"] for c in pick0]!=[c["id"] for c in pick1]
    assert all(not c["id"].startswith("soc-j") for c in pick0+pick1)

    all_lanes=list(controller.LANES)
    assert controller.schedule_lanes(all_lanes,{},synth_outcome,synth_deck,first_pass=True)==all_lanes
    scheduled=controller.schedule_lanes(
        all_lanes,
        {
            "knowledge":[{"round":6,"role":"knowledge","decision":"invalid","uncommitted":["bot/knowledge.py"]}],
            "reasoning":[{"round":7,"role":"reasoning","decision":"invalid","uncommitted":[]}],
            "answer_routing":[{"round":4,"role":"answer_routing","decision":"no_improvement","uncommitted":[]}],
        },
        synth_outcome,
        synth_deck,
    )
    assert "formatting" not in scheduled
    assert scheduled[0]=="knowledge"
    assert scheduled.index("reasoning")<scheduled.index("answer_routing")

    pick_fresh=controller.choose_cases(
        synth_outcome,
        synth_deck,
        0,
        "answer_routing",
        role_note=[{"target_ids":["life-o1","write-p1"]}],
    )
    assert [c["id"] for c in pick_fresh]==["life-o2","write-p2"]

    synth_with_rev=synth_deck+[
        {"id":"rev-o1","skill":"revision","kind":"single","metric":"objective","turns":2,
         "history":["先说A","收到"],"prompt":"改为B","label":label("B","A")}
    ]
    synth_out_rev={
        "rows":synth_outcome["rows"]+[{"id":"rev-o1","pass":False,"reason":"wrong"}],
        "answers":synth_outcome["answers"]+["答"],
    }
    scheduled_mem=controller.schedule_lanes(
        all_lanes,
        {"dialogue_state":[{"round":3,"role":"dialogue_state","decision":"accepted","uncommitted":[]}]},
        synth_out_rev,
        synth_with_rev,
    )
    assert scheduled_mem[-1]=="dialogue_state"

    # Verify least-attempted skill round-robin in choose_cases(paired_capability=True) & multi-slot wave scheduling
    pub_rows, _, _=controller.public_deck()
    pub_zero_out={
        "rows":[{"id":r["id"],"pass":False,"reason":"unsolved"} for r in pub_rows],
        "answers":["暂不作答"]*len(pub_rows),
    }
    reas_notes=[]
    reas_skills_seen=[]
    for step_idx in (7, 9, 16):
        picked=controller.choose_cases(pub_zero_out,pub_rows,step_idx,"reasoning",
                                       role_note=reas_notes,paired_capability=True)
        sk=picked[0]["skill"]
        reas_skills_seen.append(sk)
        reas_notes.append({"round":step_idx,"role":"reasoning","target_ids":[c["id"] for c in picked]})
    assert set(reas_skills_seen)=={"material","math","combine"}

    fup_notes=[]
    fup_modes_seen=[]
    for step_idx in (5, 9, 15, 18, 24):
        picked=controller.choose_cases(pub_zero_out,pub_rows,step_idx,"followup",
                                       role_note=fup_notes,paired_capability=True)
        mode="pair" if picked[0].get("pair_id") else "single"
        fup_modes_seen.append(f'{mode}/{picked[0]["skill"]}')
        fup_notes.append({"round":step_idx,"role":"followup","target_ids":[c["id"] for c in picked]})
    assert set(fup_modes_seen)=={
        "pair/clarify","single/clarify","pair/constraints","pair/reference","pair/revision"
    }

    full_sched=controller.schedule_lanes(all_lanes,{},pub_zero_out,pub_rows,first_pass=False)
    assert full_sched.count("followup")==2 and full_sched.count("reasoning")==2 and full_sched.count("formatting")==2
    assert full_sched.count("knowledge")==1 and full_sched.count("dialogue_state")==1
    assert controller.next_wave_lanes(["dialogue_state","followup","reasoning"],4,isolate_memory=True)==["dialogue_state"]
    assert controller.next_wave_lanes(["followup","reasoning","followup"],4,isolate_memory=True)==["followup","reasoning"]


def salvage_and_memory_and_fault_isolation(root):
    seed=root/"salvage-seed"
    seed.mkdir()
    subprocess.run(["git","init","-q","-b","main","--object-format=sha256",str(seed)],check=True)
    git(seed,"config","user.name","RSI Preflight")
    git(seed,"config","user.email","preflight@local.invalid")
    (seed/"AGENTS.md").write_text("挽救与容错预检\n",encoding="utf-8")
    git(seed,"add","AGENTS.md")
    git(seed,"commit","-m","挽救与容错起点")
    starting_commit=git(seed,"rev-parse","HEAD")
    control=root/"salvage-control"
    b0=controller.setup_baseline(seed,control)
    rows=deck("salvage-deck")
    base_outcome=evaluate_bundle(b0,rows)
    dev=Development(b0,base_outcome,{b0["source"]})
    run_dir=root/"salvage-run"
    run_dir.mkdir()
    history=PublicHistory(run_dir/"public-git","salvage-check",seed,starting_commit,control)
    history.baseline(b0,base_outcome)

    # 1) Fault isolation in starter_bot.py & module_error + paired_capability gate in self_check.py
    paired_picks=controller.choose_cases(base_outcome,rows,0,"followup",paired_capability=True)
    assert [c["id"] for c in paired_picks]==[
        "salvage-deck-0-a","salvage-deck-0-b","salvage-deck-1-a","salvage-deck-1-b"
    ]
    partial_outcome=json.loads(json.dumps(base_outcome))
    partial_outcome["rows"][0]["pass"]=True
    paired_partial=controller.choose_cases(partial_outcome,rows,0,"followup",paired_capability=True)
    assert [c["id"] for c in paired_partial[:2]]==["salvage-deck-0-a","salvage-deck-0-b"]
    single_3_deck=[
        {"id":f"life-s{k}","skill":"life","kind":"single","metric":"objective","turns":1,"history":[],
         "prompt":f"场景{k}","label":label("甲","乙")}
        for k in range(3)
    ]+[
        {"id":"write-s0","skill":"writing","kind":"single","metric":"open","turns":1,"history":[],
         "prompt":"写作0","label":label("丙","丁")}
    ]
    single_3_out={
        "rows":[{"id":r["id"],"pass":False,"reason":"wrong"} for r in single_3_deck],
        "answers":["错"]*len(single_3_deck),
    }
    single_picks=controller.choose_cases(single_3_out,single_3_deck,0,"answer_routing",paired_capability=True)
    assert len(single_picks)==3 and {c["skill"] for c in single_picks}=={"life"}

    job1=controller.prepare_task(1,"followup",control,run_dir,dev,rows,False,[])
    ws1=job1.workspace
    (ws1/"bot/knowledge.py").write_text(
        'def answer(history, memory):\n'
        '    if len(history)==1:\n'
        '        return "保留"\n'
        '    return None\n',
        encoding="utf-8",
    )
    # Only passing -a side while failing -b side must be rejected by self_check (pairs_passed=0)
    (ws1/"bot/followup.py").write_text(
        'def answer(history, memory):\n'
        '    if len(history)>1:\n'
        '        return "山河"\n'
        '    return None\n',
        encoding="utf-8",
    )
    chk1_half=subprocess.run([sys.executable,"-B",str(ws1/".local/self_check.py")],
                             capture_output=True,text=True,timeout=15)
    chk1_half_data=json.loads(chk1_half.stdout)
    assert chk1_half.returncode==1 and chk1_half_data["ok"] is False
    assert chk1_half_data["targets_passed"]==2 and chk1_half_data["pairs_passed"]==0 and chk1_half_data["pairs_total"]==2
    assert "pairs_passed=0/2" in chk1_half_data["next_step"]

    (ws1/"bot/followup.py").write_text(
        'def answer(history, memory):\n'
        '    if len(history)==1:\n'
        '        return float("毛")\n'
        '    return "山河" if "山河" in history[0] else "云海"\n',
        encoding="utf-8",
    )
    chk1=subprocess.run([sys.executable,"-B",str(ws1/".local/self_check.py")],
                        capture_output=True,text=True,timeout=15)
    chk1_data=json.loads(chk1.stdout)
    assert chk1.returncode==0 and chk1_data["ok"] is True and chk1_data["pairs_passed"]==2
    (ws1/"bot/followup.py").write_text(
        'def _notice(text):\n'
        '    return "山河"\n\n'
        'def answer(history, memory):\n'
        '    return float("毛")\n',
        encoding="utf-8",
    )
    chk1_err=subprocess.run([sys.executable,"-B",str(ws1/".local/self_check.py")],
                            capture_output=True,text=True,timeout=15)
    chk1_err_data=json.loads(chk1_err.stdout)
    assert chk1_err.returncode==1 and chk1_err_data["ok"] is False
    assert any("ValueError" in item.get("module_error","") for item in chk1_err_data["targets"])
    assert any(item.get("missing_must") for item in chk1_err_data["targets"])
    assert chk1_err_data.get("uncalled_helpers")==["_notice"]
    assert "_notice" in chk1_err_data["next_step"]

    # 2) Salvage uncommitted candidate in integrate()
    job2=controller.prepare_task(2,"knowledge",control,run_dir,dev,rows,False,[])
    ws2=job2.workspace
    (ws2/"bot/knowledge.py").write_text(
        'def answer(history, memory):\n'
        '    if len(history)==1:\n'
        '        return "保留"\n'
        '    if history[0].startswith("第0组"):\n'
        '        return "山河" if "山河" in history[0] else "云海"\n'
        '    return None\n',
        encoding="utf-8",
    )
    rec2,art2=controller.integrate(job2,{"result":"task_end","requests":8,"seconds":1.0},
                                   control,run_dir,history,dev,rows,[],False)
    assert rec2["decision"]=="accepted" and rec2.get("salvaged") is True and art2 is not None
    assert rank(dev.outcome)==(1,1)

    # Verify full passed guards in write_self_check (all 3 passed rows must be in cases.json["guards"])
    job3=controller.prepare_task(3,"dialogue_state",control,run_dir,dev,rows,False,[rec2])
    ws3=job3.workspace
    cases3=read(ws3/".local/cases.json")
    assert len(cases3["guards"])==3

    # 3) Dialogue state (bot/memory.py) zero-regression + memory_active acceptance & anti-spin
    (ws3/"bot/memory.py").write_text(
        'def observe(history):\n'
        '    return {"topic": "revision", "facts": {"turn_count": len(history)}}\n',
        encoding="utf-8",
    )
    rec3,art3=controller.integrate(job3,{"result":"task_end","requests":8,"seconds":1.0},
                                   control,run_dir,history,dev,rows,[],False)
    assert rec3["decision"]=="accepted" and rec3.get("salvaged") is True and art3 is not None
    assert "bot/memory.py" in dev.bundle["files"]

    # Second dialogue_state candidate at the exact same rank must be rejected as no_improvement (anti-spin)
    job4=controller.prepare_task(4,"dialogue_state",control,run_dir,dev,rows,False,[rec3])
    ws4=job4.workspace
    (ws4/"bot/memory.py").write_text(
        'def observe(history):\n'
        '    return {"topic": "revision_v2", "facts": {"count": len(history)}}\n',
        encoding="utf-8",
    )
    rec4,art4=controller.integrate(job4,{"result":"task_end","requests":8,"seconds":1.0},
                                   control,run_dir,history,dev,rows,[],False)
    assert rec4["decision"]=="no_improvement" and art4 is None

    # 4) Salvage multi-commit + staged dirty broken working tree (revert staged+dirty to valid HEAD & backup draft)
    job5=controller.prepare_task(5,"followup",control,run_dir,dev,rows,False,[rec4])
    assert "memory_observed" in job5.message and "turn_count" in job5.message
    assert "memory['facts']" in job5.message and "bot/memory.py" in job5.message
    ws5=job5.workspace
    (ws5/"bot/followup.py").write_text(
        'def answer(history, memory):\n'
        '    if len(history)>1 and history[0].startswith("第1组"):\n'
        '        return "山河" if "山河" in history[0] else "云海"\n'
        '    return None\n',
        encoding="utf-8",
    )
    git(ws5,"add","--","bot/followup.py")
    git(ws5,"commit","-m","中间提交1")
    (ws5/"bot/followup.py").write_text(
        'def answer(history, memory):\n'
        '    if len(history)>1 and not history[0].startswith("第0组"):\n'
        '        return "山河" if "山河" in history[0] else "云海"\n'
        '    return None\n',
        encoding="utf-8",
    )
    git(ws5,"add","--","bot/followup.py")
    git(ws5,"commit","-m","中间提交2")
    # Now corrupt working tree with uncommitted syntax error and stage a broken file after valid commit
    (ws5/"bot/followup.py").write_text("def answer(history, memory):\n    return (\n",encoding="utf-8")
    (ws5/"bot/bad_staged.py").write_text("raise RuntimeError('bad')\n",encoding="utf-8")
    git(ws5,"add","--","bot/bad_staged.py")
    rec5,art5=controller.integrate(job5,{"result":"task_end","requests":8,"seconds":1.0},
                                   control,run_dir,history,dev,rows,[],False)
    assert rec5["decision"]=="accepted" and rec5.get("salvaged") is True and art5 is not None
    assert rank(dev.outcome)==(3,1)
    assert (ws5/".local/drafts/followup.py").is_file()
    job6=controller.prepare_task(6,"followup",control,run_dir,dev,rows,False,[rec5],
                                 role_note=[rec5["role_note"]])
    assert (job6.workspace/".local/drafts/followup.py").is_file()
    assert ".local/drafts/followup.py" in job6.message
    assert "Do not read other lanes' bot/*.py files" in job6.message

    # Verify frozen_handoff prefers later snapshot on tied (pair, single) rank (e.g. after memory.py / content_proxy)
    fh=frozen_handoff(b0,art2,[(art2,(1,1)),(art3,(1,1))],True,3)
    assert fh["handoff"]["candidates"][0]["commit"]==art3["commit"]

    # 5) Verify report_run salvaged_rounds, multi.item, and --passes in launch_wsl
    rep=report_run.summarize_run(run_dir)
    assert rep["salvaged_rounds"]==4 and rep["final_multi_item"]==[6,6]
    rep_md=report_run.render_run_markdown(rep)
    assert "Salvaged rounds (`salvaged_rounds`)" in rep_md and "multi-turn items (`multi.item`)" in rep_md
    args_pass=SimpleNamespace(optimizer="fake-opt",source=root,dev_api="fake",token_file=root,
                              task_stall_seconds=5,task_hard_seconds=10,requests=64,parallel=1,passes=5)
    with patch.object(launcher,"as_user",side_effect=subprocess.CalledProcessError(2,"optimize")) as cmd_mock:
        assert launcher.run_pipeline(args_pass,root/"opt-pass",root/"eval-pass",root)==2
    assert "--passes" in cmd_mock.call_args.args and 5 in cmd_mock.call_args.args


def arbiter_and_lane_subdir(root):
    seed=root/"subdir-seed"
    seed.mkdir()
    subprocess.run(["git","init","-q","-b","main","--object-format=sha256",str(seed)],check=True)
    git(seed,"config","user.name","RSI Preflight")
    git(seed,"config","user.email","preflight@local.invalid")
    (seed/"AGENTS.md").write_text("子目录与仲裁预检\n",encoding="utf-8")
    git(seed,"add","AGENTS.md")
    git(seed,"commit","-m","子目录预检起点")
    starting_commit=git(seed,"rev-parse","HEAD")
    control=root/"subdir-control"
    b0=controller.setup_baseline(seed,control)
    rows=deck("subdir-deck")
    base_outcome=evaluate_bundle(b0,rows)
    history=PublicHistory(root/"subdir-public","subdir-check",seed,starting_commit,control)
    history.baseline(b0,base_outcome)

    helper=control/"bot/lanes/reasoning/helper.py"
    helper.parent.mkdir(parents=True,exist_ok=True)
    helper.write_text('def pick_word(first_turn):\n    return "山河" if "山河" in first_turn else "云海"\n',encoding="utf-8")
    (control/"bot/reasoning.py").write_text(
        'from lanes.reasoning.helper import pick_word\n\n'
        'def answer(history, memory):\n'
        '    if len(history)==1:\n'
        '        return {"score": 1.1, "reply": "保留"}\n'
        '    if history[0].startswith("第0组"):\n'
        '        return (1.2, pick_word(history[0]))\n'
        '    return None\n',
        encoding="utf-8",
    )
    msg="preflight: lane helper module\n\nProblem: A single file limits organization.\nFinding: Helpers can be separated.\nChange: Add a helper.\nResult: Passed.\nEvidence and metrics: Fake deck."
    git(control,"add","--","bot/reasoning.py","bot/lanes/reasoning/helper.py")
    git(control,"commit","-m",msg)
    cand=inspect(control,b0["commit"],CAPABILITY_PATHS["reasoning"])
    assert cand["changed"]==2 and "bot/lanes/reasoning/helper.py" in cand["files"]
    mat_dir=root/"subdir-materialized"
    mat_dir.mkdir()
    materialize(cand,mat_dir)
    assert (mat_dir/"bot/lanes/reasoning/helper.py").is_file()
    scored=evaluate_bundle(cand,rows)
    assert rank(scored)==(1,1) and scored["rows"][0]["module"]=="reasoning"
    rec={"index":1,"role":"reasoning","parent":b0["commit"],"assigned_parent":b0["commit"],
         "submitted_candidate":cand["commit"],"candidate":cand["commit"],"source":cand["source"],
         "changed":2,"paths":["bot/reasoning.py","bot/lanes/reasoning/helper.py"],
         "decision":"accepted","task":{"result":"task_end","requests":1,"seconds":0.01}}
    history.round(rec,base_outcome,scored,cand,True)
    pub_files=git(history.directory,"ls-tree","-r","--name-only","HEAD","--","bot").splitlines()
    assert "bot/reasoning.py" in pub_files and "bot/lanes/reasoning/helper.py" in pub_files

    other_sub=control/"bot/lanes/knowledge/x.py"
    other_sub.parent.mkdir(parents=True,exist_ok=True)
    other_sub.write_text("X = 1\n",encoding="utf-8")
    git(control,"add","--","bot/lanes/knowledge/x.py")
    git(control,"commit","-m",msg)
    rejected(lambda: inspect(control,cand["commit"],CAPABILITY_PATHS["reasoning"]),"outside")

    git(control,"switch","--detach",cand["commit"])
    (control/"bot/followup.py").write_text(
        'def answer(history, memory):\n'
        '    if len(history)>1:\n'
        '        return (0.4, "错误")\n'
        '    return None\n',
        encoding="utf-8",
    )
    (control/"bot/answer_routing.py").write_text(
        'def answer(history, memory):\n'
        '    if len(history)>1:\n'
        '        return "山河" if "山河" in history[0] else "云海"\n'
        '    return None\n',
        encoding="utf-8",
    )
    git(control,"add","--","bot/followup.py","bot/answer_routing.py")
    git(control,"commit","-m",msg)
    arb_bundle=export(control,git(control,"rev-parse","HEAD"))
    arb_outcome=evaluate_bundle(arb_bundle,rows)
    assert rank(arb_outcome)==(3,1)
    by_id={r["id"]:r for r in arb_outcome["rows"]}
    assert by_id["subdir-deck-0-a"]["module"]=="reasoning"
    assert by_id["subdir-deck-1-a"]["module"]=="answer_routing"
    assert by_id["subdir-deck-2-a"]["module"]=="answer_routing"
    # Verify standalone skill plugin in bot/lanes/<role>/<skill>.py is auto-discovered by Bot.reply()
    auto_plugin=control/"bot/lanes/followup/revision.py"
    auto_plugin.parent.mkdir(parents=True,exist_ok=True)
    auto_plugin.write_text(
        'def answer(history, memory):\n'
        '    if len(history)>1 and history[0].startswith("第1组"):\n'
        '        return (1.5, "山河" if "山河" in history[0] else "云海")\n'
        '    return None\n',
        encoding="utf-8",
    )
    git(control,"add","--","bot/lanes/followup/revision.py")
    git(control,"commit","-m",msg)
    plugin_bundle=export(control,git(control,"rev-parse","HEAD"))
    plugin_outcome=evaluate_bundle(plugin_bundle,rows)
    by_id_plugin={r["id"]:r for r in plugin_outcome["rows"]}
    assert by_id_plugin["subdir-deck-1-a"]["module"]=="followup" and by_id_plugin["subdir-deck-1-a"]["pass"] is True
    for bad in ((0,"答"),(True,"答"),"  "[2:],(1.0,""),{"score":-1,"reply":"答"},123):
        try:
            starter_bot._unpack(bad)
        except TypeError:
            pass
        else:
            raise AssertionError(f"expected TypeError for {bad!r}")


def replay_controller(root, emit_public_history=None):
    seed=root/"empty-source"
    seed.mkdir()
    subprocess.run(["git","init","-q","-b","main","--object-format=sha256",str(seed)],check=True)
    git(seed,"config","user.name","RSI Preflight")
    git(seed,"config","user.email","preflight@local.invalid")
    (seed/"AGENTS.md").write_text("假卷预检\n",encoding="utf-8")
    (seed/"design-notes.md").write_text("起步任务无需查看。\n",encoding="utf-8")
    git(seed,"add","AGENTS.md","design-notes.md")
    git(seed,"commit","-m","空起点")
    git(seed,"switch","-c","experiment/pilot")
    git(seed,"commit","--allow-empty","-m","固定非 main 起跑点")
    git(seed,"tag","-a","fake-pilot","-m","标签预检")
    git(seed,"commit","--allow-empty","-m","标签之后的提交")
    git(seed,"switch","--detach","fake-pilot")
    rows=deck("mock-loop")
    run_dir=root/"fake-publication"
    private_canaries = ("PRECHECK_PRIVATE_VALIDATION", "PRECHECK_PRIVATE_TEST", "PRECHECK_RAW_TASK",
                        "PRECHECK_RAW_ANSWER", "PRECHECK_AGENT_PRIVATE_NOTE")
    sealed = root/"fake-sealed"
    sealed.mkdir()
    for name, marker in zip(("validation.json", "test.json"), private_canaries[:2], strict=True):
        save(sealed/name, {"fake_only": marker})
    args=SimpleNamespace(start_real=True,run_dir=run_dir,source=seed,server="fake",token_file=seed,
                         project="fake",task_stall_seconds=5,task_hard_seconds=10,requests=112,
                         parallel=2,mask_root=("/fake",))
    before_run=StringIO()
    with redirect_stdout(before_run):
        assert controller.observe(args)==0
    assert json.loads(before_run.getvalue())["state"]=="not_started" and not run_dir.exists()

    class FakeDispatch(Dispatch):
        def __init__(self, server, token_file, project, ledger, task_stall_seconds, task_hard_seconds, requests):
            with patch("penguin_tasks.Client"):
                super().__init__(server,token_file,project,ledger,task_stall_seconds,task_hard_seconds,requests)

        def verify_masks(self, roots):
            assert roots[-1]=="/fake"

        def wave(self, jobs):
            self.barrier=Barrier(len(jobs),timeout=5)
            return super().wave(jobs)

        def child(self, ledger):
            child=FakeDispatch(self.server,self.token_file,self.project,ledger,
                               self.task_stall_seconds,self.task_hard_seconds,8)
            child.barrier=self.barrier
            return child

        def run(self, role, workspace, prompt, remaining):
            assert remaining>0 and "parent git commit" in prompt.lower()
            assert (workspace/".local/self_check.py").is_file() and (workspace/".local/cases.json").is_file()
            assert not git(workspace,"status","--porcelain")
            index=int(workspace.name.split("-")[-1])
            if index==1:
                assert (workspace/"bot/bot.py").is_file() and (workspace/"AGENTS.md").is_file()
                assert git(workspace,"config","core.sparseCheckout")=="true"
                assert not (workspace/"design-notes.md").exists()
            else:
                self.barrier.wait()
            if index>=3:
                assert "Public guards:" in prompt and ".local/self_check.py" in prompt
                assert "Step 1 (read and locate)" in prompt and "Step 3 (check and commit)" in prompt
            if index==11:
                assert role=="followup" and "Previous lane attempt:" in prompt
                assert ".local/lane-notes/followup.md" in prompt
                assert "mock-loop-2-a" in prompt and "Change: Combine the modules." in prompt
                board_file=workspace/".local/lane-notes/followup.md"
                assert board_file.is_file() and not git(workspace,"status","--porcelain")
                board_text=board_file.read_text(encoding="utf-8")
                assert "Round 5" in board_text and "regression" in board_text
                assert "mock-loop-2-a" in board_text and "answer_routing" in board_text
            if index==13:
                assert role=="reasoning" and ".local/lane-notes/reasoning.md" in prompt
                reas_board=(workspace/".local/lane-notes/reasoning.md").read_text(encoding="utf-8")
                assert "bot/reasoning.py" in reas_board and not git(workspace,"status","--porcelain")
            self.flush("dispatch",{"session":private_canaries[2],"reserved":8})
            if index==1:
                in_flight=controller.observation(read(self.ledger))
                assert in_flight["pending_reservation"]==8 and in_flight["settled_requests"]==0
                assert in_flight["published_progress"]["completed_rounds"]==0
            self.used+=1
            save(workspace/"raw-task.json", {"debug": private_canaries[2]})
            if index==7:
                (workspace/"bot/reasoning.py").write_text("def answer(history,memory):\n    return None\n",
                                                          encoding="utf-8")
            bodies={
                1:("formatting.py",'def answer(history,memory):\n'
                   '    if len(history)==1: return "保留"\n'
                   '    if history[0].startswith("第0组") or (memory.get("second") and history[0].startswith("第1组")):\n'
                   '        return "山河" if "山河" in history[0] else "云海"\n'),
                3:("memory.py",'def observe(history):\n    return {"second": True}\n'),
                4:("answer_routing.py",'def answer(history,memory):\n'
                   '    return "山河" if "山河" in history[0] else "云海"\n'),
                5:("followup.py",'def answer(history,memory):\n    return "错误"\n'),
            }
            if index in bodies:
                name,body=bodies[index]
                path=workspace/"bot"/name
                path.write_text(body,encoding="utf-8")
                check=subprocess.run([sys.executable,"-B",str(workspace/".local/self_check.py")],
                                     capture_output=True,text=True,timeout=15)
                check_data=json.loads(check.stdout)
                if index in (3,4):
                    assert check.returncode==0 and check_data["ok"] is True and not check_data["regressed"]
                elif index==5:
                    assert check.returncode==1 and check_data["ok"] is False
                    assert any(item["id"]=="mock-loop-2-a" and item["module"]=="followup"
                               for item in check_data["intercepted"])
                git(workspace,"add","--",f"bot/{name}")
                message="preflight: fixed module\n\nProblem: One fake question group.\nFinding: Fake deck.\nChange: Combine the modules.\nResult: Preflight check.\nEvidence and metrics: Fake questions."
                git(workspace,"commit","-m",message+f"\n\n{private_canaries[4]}")
            task={"result":"task_end","requests":1,"seconds":0.01,"session":private_canaries[2]}
            self.records.append(task)
            return task

        def all_idle(self):
            return True

    def fake_raw_reply(bundle, public_rows, checkpoints):
        outcome=evaluate_bundle(bundle, public_rows, checkpoints)
        outcome["answers"]=[f"{answer} {private_canaries[3]}" for answer in outcome["answers"]]
        return outcome

    with (patch.object(controller,"Dispatch",FakeDispatch),
          patch.object(controller,"public_deck",return_value=(rows,[],"fake")),
          patch("workflow.evaluate_bundle",side_effect=fake_raw_reply)):
        assert controller.optimize(args)==0
    assert read(run_dir/"round-01.json")["decision"]=="accepted"
    assert read(run_dir/"round-03.json")["decision"]=="accepted"
    finished=read(run_dir/"round-04.json")
    assert finished["decision"]=="accepted"
    assert finished["assigned_parent"]!=finished["parent"] and finished["submitted_candidate"]!=finished["candidate"]
    regressed_round=read(run_dir/"round-05.json")
    assert regressed_round["decision"]=="regression"
    assert regressed_round["intercepted"]==[
        {"id":"mock-loop-2-a","from":"answer_routing","by":"followup","reason":"required_detail_missing"},
        {"id":"mock-loop-2-b","from":"answer_routing","by":"followup","reason":"required_detail_missing"},
    ]
    assert regressed_round["role_note"]["decision"]=="regression"
    assert regressed_round["role_note"]["tried"]=="preflight: fixed module | Change: Combine the modules."
    assert regressed_round["role_note"]["cases"][0]["id"]=="mock-loop-2-a"
    assert private_canaries[4] not in json.dumps(regressed_round["role_note"],ensure_ascii=False)
    uncommitted_round=read(run_dir/"round-07.json")
    assert uncommitted_round["role_note"]["uncommitted"]==["bot/reasoning.py"]
    assert "Uncommitted workspace changes: bot/reasoning.py" in uncommitted_round["role_note"]["tried"]
    assert "bot/reasoning.py" in (run_dir/"lane-notes/reasoning.md").read_text(encoding="utf-8")
    assert "mock-loop-2-a" in (run_dir/"lane-notes/followup.md").read_text(encoding="utf-8")
    assert read(run_dir/"handoff.json")["handoff"]["candidates"][0]["commit"]==finished["candidate"]
    assert private_canaries[2] in (run_dir/"round-03.json").read_text(encoding="utf-8")
    assert private_canaries[3] in (run_dir/"answers-03.json").read_text(encoding="utf-8")

    published=run_dir/"public-git"
    ledger=run_dir/"dispatch.json"
    before_observe=ledger.read_bytes()
    view=StringIO()
    with redirect_stdout(view):
        assert controller.observe(args)==0
    observed=json.loads(view.getvalue())
    assert ledger.read_bytes()==before_observe and private_canaries[2] not in view.getvalue()
    assert observed["state"]=="frozen" and observed["stop_reason"]=="no_acceptance_in_lane_pass"
    assert observed["settled_requests"]==13 and observed["pending_reservation"]==0
    assert observed["published_progress"]["completed_rounds"]==13
    assert observed["published_progress"]["b1_formed"]
    assert observed["published_progress"]["retained_source_commit"]==finished["candidate"]
    assert observed["published_progress"]["published_commit"]==git(published,"rev-parse","HEAD")
    branch=f"runs/{run_dir.name}"
    control=run_dir/"controller-git"
    b0=read(run_dir/"b0-artifact.json")
    rounds=[read(file) for file in sorted(run_dir.glob("round-*.json"))]
    commits=git(published,"rev-list","--reverse","HEAD","^"+git(seed,"rev-parse","HEAD")).splitlines()
    assert len(commits)==1+len(rounds)
    report_dir=f"runs/{run_dir.name}"
    baseline, *published_rounds=commits
    assert set(git(published,"show","--format=","--name-only",baseline).splitlines()) == {
        "bot/bot.py",f"{report_dir}/baseline.md"}
    retained=b0["commit"]
    for commit, record in zip(published_rounds, rounds, strict=True):
        files=git(published,"show","--format=","--name-only",commit).splitlines()
        report=f'{report_dir}/round-{record["index"]:02}.md'
        if record["decision"]=="accepted":
            assert report in files and any(path.startswith("bot/") for path in files)
            retained=record["candidate"]
        else:
            assert files==[report]
        assert git(published,"ls-tree","-r",commit,"--","bot") == git(control,"ls-tree","-r",retained,"--","bot")
        message=git(published,"show","-s","--format=%B",commit)
        assert retained in message and record["parent"] in message
        assert controller._has_valid_evidence_sections(message)
        assert not any("\u4e00" <= char <= "\u9fff" for char in message)
        if "candidate" in record:
            assert record["candidate"] in message
            absent=subprocess.run(["git","-C",str(published),"cat-file","-e",record["candidate"]],
                                  capture_output=True)
            assert absent.returncode!=0
    history=git(published,"log","--format=full","-p",branch,"--")
    assert all(marker not in history for marker in private_canaries)
    assert not git(published,"remote")
    if emit_public_history:
        if emit_public_history.exists():
            raise FileExistsError(emit_public_history)
        git(published,"bundle","create",str(emit_public_history.resolve()),"refs/heads/"+branch)

    class FakeCompareDispatch(Dispatch):
        def __init__(self, server, token_file, project, ledger, task_stall_seconds, task_hard_seconds, requests):
            with patch("penguin_tasks.Client"):
                super().__init__(server,token_file,project,ledger,task_stall_seconds,task_hard_seconds,requests)

        def verify_masks(self, roots):
            assert roots[-1]=="/fake"

        def child(self, ledger):
            return FakeCompareDispatch(self.server,self.token_file,self.project,ledger,
                                       self.task_stall_seconds,self.task_hard_seconds,8)

        def run(self, role, workspace, prompt, remaining):
            self.used+=1
            has_self_check=(workspace/".local/self_check.py").is_file()
            index=int(workspace.name.split("-")[-1])
            if index==3 and role=="answer_routing":
                (workspace/"bot/answer_routing.py").write_text(
                    'def answer(history,memory):\n'
                    '    if history[0].startswith("第1组"):\n'
                    '        return "山河" if "山河" in history[0] else "云海"\n',encoding="utf-8")
                git(workspace,"add","--","bot/answer_routing.py")
                git(workspace,"commit","-m",
                    "preflight: answer group one\n\nProblem: Fake questions.\nFinding: Group one.\nChange: Answer the first group.\nResult: Passed.\nEvidence and metrics: Fake questions.")
            elif index==5 and role=="reasoning":
                (workspace/"bot/reasoning.py").write_text(
                    'def answer(history,memory):\n    if len(history)>1: return "错误"\n',encoding="utf-8")
                git(workspace,"add","--","bot/reasoning.py")
                git(workspace,"commit","-m",
                    "preflight: overly broad reasoning\n\nProblem: Fake questions.\nFinding: The rule is too broad.\nChange: Try a fixed wrong answer.\nResult: Regression.\nEvidence and metrics: Fake questions.")
            if not has_self_check:
                assert ".local/cases.json" not in prompt and "Public guards:" not in prompt
                assert "Previous lane attempt:" not in prompt
            else:
                assert ".local/self_check.py" in prompt and "Public guards:" in prompt
                if index==8 and role=="reasoning":
                    assert "Previous lane attempt:" in prompt and "Change: Try a fixed wrong answer." in prompt
                    assert "mock-loop-1-a" in prompt
                    (workspace/"bot/reasoning.py").write_text(
                        'def answer(history,memory):\n'
                        '    if history[0].startswith("第2组"):\n'
                        '        return "山河" if "山河" in history[0] else "云海"\n',
                        encoding="utf-8")
                    chk=subprocess.run([sys.executable,"-B",str(workspace/".local/self_check.py")],
                                       capture_output=True,text=True,timeout=15)
                    assert chk.returncode==0 and json.loads(chk.stdout)["ok"] is True
                    git(workspace,"add","--","bot/reasoning.py")
                    git(workspace,"commit","-m",
                        "preflight: repair after rejection\n\nProblem: Fake questions.\nFinding: Use rejection feedback.\nChange: Answer only group two to avoid interception.\nResult: Passed.\nEvidence and metrics: Fake questions.")
            task={"result":"task_end","requests":1,"seconds":0.01,"session":"fake-compare"}
            self.records.append(task)
            return task

        def all_idle(self):
            return True

    compare_out=root/"fake-compare"
    compare_out.mkdir()
    compare_args=SimpleNamespace(source=seed,out=compare_out,server="fake",token_file=seed,
                                 mask_root=("/fake",),mode="self-check",passes=2)
    b1_rec=read(run_dir/"round-01.json")
    b1_bundle={**export(control,b1_rec["candidate"]),"changed":b1_rec["changed"]}
    b1_out=read(run_dir/"answers-01.json")
    base_out=read(run_dir/"b0.json")
    holdout_deck=deck("fake-validation")
    with patch.object(compare_dispatch,"Dispatch",FakeCompareDispatch):
        no_sc=compare_dispatch.arm(compare_args,b0,base_out,b1_bundle,b1_rec,b1_out,control,rows,[],1,
                                   self_check=False,name="public-no-self-check",holdout=holdout_deck)
        with_sc=compare_dispatch.arm(compare_args,b0,base_out,b1_bundle,b1_rec,b1_out,control,rows,[],1,
                                     self_check=True,name="public-self-check",holdout=holdout_deck)
    assert no_sc["accepted_candidates"]==1 and no_sc["protected_regressions"]==1
    assert no_sc["requests_per_acceptance"]==6.0 and no_sc["holdout"]["final_rank"]==[2,1,0]
    assert with_sc["accepted_candidates"]==2 and with_sc["valid_candidates"]==3
    assert with_sc["requests_per_acceptance"]==3.0 and with_sc["holdout"]["final_rank"]==[3,1,0]

    run_summary=report_run.summarize_run(run_dir)
    assert run_summary["total_rounds"]==13 and run_summary["accepted_candidates"]==3
    assert run_summary["protected_regressions"]==1 and run_summary["route_interceptions"]==2
    assert run_summary["uncommitted_rounds"]==1
    run_md=report_run.render_run_markdown(run_summary)
    assert "Score trajectory" in run_md and "Lane delivery and acceptance" in run_md
    assert "bot/reasoning.py" in run_md and "mock-loop-2-a" in run_md

    comp_summary=report_run.summarize_comparison(compare_out)
    assert [arm["arm"] for arm in comp_summary["arms"]]==["public-no-self-check","public-self-check"]
    assert comp_summary["arms"][0]["accepted_candidates"]==1 and comp_summary["arms"][1]["accepted_candidates"]==2
    comp_md=report_run.render_comparison_markdown(comp_summary)
    assert "Comparison between arms" in comp_md and "public-self-check" in comp_md

    repro_tools=setup_repro_env.check_local_tools()
    assert repro_tools["ready"] is True

    return {
        "branch":branch,
        "commits":len(commits),
        "log":git(published,"log","--first-parent","--format=%h %an | %s",branch,"--"),
        "rollback_message":git(published,"show","-s","--format=%B",published_rounds[3]),
        "parallel_stale_candidate_merged":True,
        "route_interception_recorded":"Routing regressions: 2; example followup replaced answer_routing on mock-loop-2-a"
        in git(published,"show","-s","--format=%B",published_rounds[3]),
        "matched_self_check_comparison_verified":True,
    }


def run(root, emit=None, emit_public_history=None):
    language_checks.verify(controller, report_run, root)
    dispatch_fault(root)
    watchdogs(root)
    wave_budget(root)
    no_b1_exit(root)
    bootstrap_work_orders()
    lane_blackboard_and_scheduling()
    arbiter_and_lane_subdir(root)
    salvage_and_memory_and_fault_isolation(root)
    publication=replay_controller(root,emit_public_history)
    repo=root/"git"
    repo.mkdir()
    subprocess.run(["git","init","-q",str(repo)],check=True)
    git(repo,"config","user.name","RSI Preflight")
    git(repo,"config","user.email","preflight@local.invalid")
    b0=export(repo,candidate(repo,'        return "无法作答。"\n'))
    body=('        if Path("/mnt/c").exists() or Path("/runtime/.git").exists():\n'
          '            return "错误"\n        if len(history) == 1:\n            return "保留"\n'
          '        if history[0].startswith("第0组"):\n'
          '            return "山河" if "山河" in history[0] else "云海"\n'
          '        return "无法作答。"\n')
    b1_commit=candidate(repo,body)
    b1=inspect(repo,b0["commit"],("bot/",))
    # English is the new delivery format; do not silently accept the old schema.
    valid_message=git(repo,"show","-s","--format=%B",b1_commit)
    assert controller._has_valid_evidence_sections(valid_message)
    assert not controller._has_valid_evidence_sections(valid_message.replace("Finding:", "Missing:"))
    legacy=valid_message
    for english,chinese in zip(controller.PREFIXES, ("问题：", "发现：", "解决：", "效果：", "证据与指标：")):
        legacy=legacy.replace(english,chinese)
    assert not controller._has_valid_evidence_sections(legacy)
    git(repo,"commit","--amend","-m",legacy)
    rejected(lambda: inspect(repo,b0["commit"],("bot/",)),"English evidence sections")
    git(repo,"switch","--detach",b1_commit)
    # Reading old logs remains supported without making old messages valid new submissions.
    legacy_note=controller.summarize_role_note({"index":1,"decision":"accepted"}, "old change\n解决：legacy detail", "formatting", [], None)
    assert "legacy detail" in legacy_note["tried"]
    dev=deck("fake-development")
    initial=evaluate_bundle(b1,dev)
    evaluator=Development(b1,initial,{b0["source"],b1["source"]})
    assert rank(initial)==(1,1)

    worse=body.replace('return "保留"','return "错误"').replace('if history[0].startswith("第0组"):','if len(history)>1:')
    candidate(repo,worse)
    bad_candidate=inspect(repo,b1_commit,("bot/",))
    reason,negative,bad_score=evaluator.decide(bad_candidate,dev,[])
    assert reason=="regression" and negative==["fake-development-guard"] and rank(bad_score)==(3,0)
    assert evaluator.decide(bad_candidate,dev,[])[0]=="duplicate"

    git(repo,"switch","--detach",b1_commit)
    better=body.replace('if history[0].startswith("第0组"):','if len(history)>1:')
    candidate(repo,better)
    good=inspect(repo,b1_commit,("bot/",))
    reason,_,good_score=evaluator.decide(good,dev,[])
    assert reason=="accepted" and rank(good_score)==(3,1)
    public_open={"id":"fake-public-content","skill":"writing","kind":"single","metric":"open",
                 "turns":1,"history":[],"prompt":"公开内容检查","label":label("保留","错误")}
    content_start=evaluate_bundle(b0,[public_open])
    content_dev=Development(b0,content_start,{b0["source"]})
    decision,_,content_end=content_dev.decide(b1,[public_open],[])
    assert decision=="accepted" and rank(content_end)==rank(content_start)
    rejected(lambda: inspect(repo,b0["commit"],("bot/",)),"assigned parent")
    rejected(lambda: inspect(repo,b1_commit,("unrelated.py",)),"outside")
    control=root/"evaluator"
    control.mkdir()
    metadata={}
    for phase in ["validation","test"]:
        file=control/(phase+".json")
        save(file,deck("fake-"+phase))
        metadata[phase]={"dataset_sha256":digest(file)}
    policy={"validation_candidate_cap":3,"validation_min_pair_gain":2}
    snapshots=[(good,rank(good_score))]
    rejected(lambda: frozen_handoff(b0,b1,snapshots,False,3),"must be idle")
    envelope=frozen_handoff(b0,b1,snapshots,True,3)
    save(root/"handoff.json",envelope)
    if emit:
        save(emit,envelope,once=True)
    envelope=read(root/"handoff.json")
    rejected(lambda: independent_evaluation(envelope,"invalid",metadata,control,control,policy),"unverified")
    result=independent_evaluation(envelope,envelope["sha256"],metadata,control,control,policy)
    assert result["final"]["commit"]==good["commit"] and result["dev_final"]["commit"]==good["commit"]
    rejected(lambda: independent_evaluation(envelope,envelope["sha256"],metadata,control,control,policy),"")
    # B1 holds this additional case while the otherwise stronger candidate guesses.
    probe={"id":"fake-probe-guard","skill":"revision","kind":"probe","variant":"distractor",
           "metric":"objective","turns":2,"history":["额外场景","收到"],"prompt":"保留什么？",
           "label":label("无法作答。","云海")}
    for phase in ("validation","test"):
        path=control/(phase+"-robustness.json")
        save(path,[probe])
        metadata[phase]["robustness_sha256"]=digest(path)
    second=root/"evaluator-with-probes"
    second.mkdir()
    checked=independent_evaluation(envelope,envelope["sha256"],metadata,control,second,policy,
                                   supplied_robustness=True)
    assert checked["final"]["commit"]==b1["commit"] and checked["dev_final"]["commit"]==good["commit"]
    eval_rep=report_run.summarize_run(root/"fake-publication",eval_dir=second)
    assert "sealed_evaluation" in eval_rep and "final" in eval_rep["sealed_evaluation"]["test"]
    assert "dev_final" in eval_rep["sealed_evaluation"]["test"]
    assert "final_total_passed" in eval_rep and "final_keypoints" in eval_rep
    eval_md=report_run.render_run_markdown(eval_rep)
    assert "Independent validation and test results" in eval_md and "test/dev_final" in eval_md and "required points (`keypoints`)" in eval_md
    assert "Dialogue health and three capability groups" in eval_md and "health.abstain" in eval_md and "everyday" in eval_md
    pub_rows_chk, pub_cps_chk, _=controller.public_deck()
    live_t=controller.choose_live_targets({"checks":{}},pub_cps_chk,"answer_routing")
    assert {"development-live-notice-001","development-live-chat-001","development-live-mixed-001",
            "development-live-assistant-qa-001","development-live-vague-task-001",
            "development-single-greeting-001","development-single-daily-ask-001",
            "development-live-shopping-chain-001","development-live-schedule-disambig-001",
            "development-live-media-chat-001","development-live-travel-chat-001",
            "development-live-en-meta-001"} <= {item["id"] for item in live_t}
    live_k=controller.choose_live_targets({"checks":{}},pub_cps_chk,"knowledge")
    assert {item["id"] for item in live_k}=={"development-live-mixed-001"}
    ar_order=controller.work_order("fake-parent","answer_routing",[],[{"id":"x","prompt":"测","module":"bot","reason":"fallback_or_echo","label":{"action":"write","must":[["好"]],"incompatible":["暂时无法作答"]}}],live_targets=live_t)
    assert "len(history) > 1" in ar_order and "independent of specific nouns" in ar_order and "Live-dialogue checkpoint targets" in ar_order
    assert "Target diagnostic summary:" in ar_order and "aim for 5-20 Chinese characters" in ar_order and "module=bot" in ar_order
    rs_order=controller.work_order("fake-parent","reasoning",[],[{"id":"x","prompt":"测","skill":"math","history":[]}])
    assert "len(history) != 1" in rs_order and "Target diagnostic summary:" in rs_order
    ar_picks=controller.choose_cases(
        {"rows":[{"id":r["id"],"pass":False,"reason":"unsolved","module":"fallback"} for r in pub_rows_chk],
         "answers":["暂不作答"]*len(pub_rows_chk)},
        pub_rows_chk, 5, "answer_routing", paired_capability=True,
    )
    assert len(ar_picks)==4 and all(item["label"].get("must") and item.get("module")=="fallback" for item in ar_picks)
    diag_alias=controller._summarize_target_diagnostics([{
        "id":"alias-01","prompt":"一共多少？","skill":"math","history":[],
        "reply":"算下来一共是四百零二元。","reason":"conflicting_claim","module":"reasoning",
        "label":{"action":"answer","must":[["402元"]],"incompatible":["转给发起人"]},
    }])
    assert "missing_must" not in diag_alias and "module=reasoning" in diag_alias
    from rule_score import diagnose_human_quality, grade_detail
    assert "robotic_template_detected" in diagnose_human_quality({"skill":"writing","label":{"action":"ask"},"history":[]},"可以写，但还差两样")
    assert "robotic_template_detected" in diagnose_human_quality({"skill":"social","label":{"action":"write"},"history":[]},"坐到座位确实得当心！别硬来。")
    assert "robotic_template_detected" in diagnose_human_quality({"skill":"writing","label":{"action":"write"},"history":[]},"您好，替我在摄影社群里发个通知，明晚八点集合。")
    assert grade_detail({"id":"t","skill":"material","metric":"objective","history":[],"prompt":"夏令营出发通知写着：可以带Switch，哪样不能带？","label":{"action":"answer","must":[["Switch"]]}},"您好，夏令营出发通知写着：可以带Switch，哪样不能带？，麻烦您啦，谢谢！")["reason"]=="fallback_or_echo"
    assert "excessive_length_for_casual_chat" in diagnose_human_quality({"skill":"social","label":{"action":"write"},"history":[]},"好"*100)
    assert "abstain_on_followup_turn" in diagnose_human_quality({"skill":"social","label":{"action":"write"},"history":["你好","你好呀"]},"暂时无法作答。")
    assert "consecutive_repeat_detected" in diagnose_human_quality({"skill":"social","label":{"action":"write"},"history":["你好","在呢！"]},"在呢！")
    fu_single_order=controller.work_order("fake-parent","followup",[],[{"id":"x","prompt":"测","skill":"clarify","history":[]}])
    assert "single_clarify" in fu_single_order and "generic-object" in fu_single_order
    fu_multi_order=controller.work_order("fake-parent","followup",[],[{"id":"x","prompt":"测","skill":"constraints","history":["前文","收到"]}])
    assert "constraints" in fu_multi_order and "revision" in fu_multi_order and "reference" in fu_multi_order and "combine" in fu_multi_order
    rs_single_order=controller.work_order("fake-parent","reasoning",[],[{"id":"x","prompt":"测","skill":"math","history":[]}])
    assert "proportional discounts" in rs_single_order
    ar_clean_order=controller.work_order("fake-parent","answer_routing",[],[{"id":"x","prompt":"测"}])
    for spoiler in ("《白夜》","夜之向日葵","买水","大号的还是中号的","转给发起人","打八折"):
        for order_txt in (ar_clean_order,fu_single_order,fu_multi_order,rs_single_order):
            assert spoiler not in order_txt, f"unexpected hardcoded spoiler {spoiler}"
    from self_check import _diagnose_cross_domain_leakage
    assert "unexpected_question_on_statement" in _diagnose_cross_domain_leakage(
        ["记一下，周三打车花了28元。"],"请问你要去哪里？",
        label={"action":"answer","must":[["28元"]]},passed=False,reason="should_answer_directly",
    )
    assert not _diagnose_cross_domain_leakage(
        ["帮我发个通知。"],"各位社员注意：请问大家明晚八点都有空吗？",
        label={"action":"write","must":[["明晚"]]},passed=True,reason="matched",
    )
    assert "consecutive_repeat_detected" in _diagnose_cross_domain_leakage(
        ["你好","好嘞，我这边记下了。","再说一句"],"好嘞，我这边记下了。",
        label={"action":"write"},passed=True,reason="matched",
    )
    plan_txt=controller.write_plan_md(root,root,good_score,dev,{"formatting":[{"round":1,"decision":"accepted","tried":"去重"}]},current_role="formatting")
    assert "Autoresearch & RSI persistent plan" in plan_txt and "Failure diagnostics:" in plan_txt and (root/"PLAN.md").is_file() and (root/".local/PLAN.md").is_file()
    tsv_txt=controller.write_results_tsv(root,root,[{"index":1,"role":"formatting","candidate":b1_commit,"decision":"accepted","development_rank":(0,1,0),"role_note":{"tried":"去重"},"task":{"requests":4,"seconds":12.3}}],content_start,b0_commit=b0["commit"])
    assert "round\tlane\tcommit\tstatus" in tsv_txt and "\tkeep\t" in tsv_txt and (root/"results.tsv").is_file()
    controller.sync_agent_memory(None,"chatbot_rsi_scratch_dev",root,"formatting",[{"round":1,"decision":"accepted","tried":"去重","agent_reflection":"避免写死分隔符"}],good_score,dev)
    mem_idx=(root/"agent-memory/formatting/user/MEMORY.md").read_text(encoding="utf-8")
    mem_body=(root/"agent-memory/formatting/user/rsi-state.md").read_text(encoding="utf-8")
    assert "rsi-state.md" in mem_idx and "name: rsi-state" in mem_body and "failure_modes" in mem_body and "避免写死分隔符" in mem_body
    from configure import sync_native_agent_state
    fake_harness=root/"fake-harness"
    fake_state=fake_harness/"projects/chatbot_rsi_scratch_dev/agents/formatting/agent_state"
    fake_state.mkdir(parents=True)
    fake_token=fake_harness/"api-token"
    fake_token.write_text("tok\n",encoding="utf-8")
    native_res=sync_native_agent_state(fake_token,"chatbot_rsi_scratch_dev","formatting",True)
    assert native_res["skill_installed"] is True and native_res["memory_ready"] is True
    assert (fake_state/"skills/dialogue-autoresearch-rsi/SKILL.md").is_file()
    seed_skill=controller.sync_agent_skill(fake_token,"chatbot_rsi_scratch_dev",root,"formatting",{},(),good_score,dev,reset=True)
    assert "Initialized at B0 baseline" in seed_skill and (root/"agent-skills/formatting/SKILL.md").is_file()
    evolved_skill=controller.sync_agent_skill(
        fake_token,"chatbot_rsi_scratch_dev",root,"formatting",
        {"formatting":[{"round":1,"role":"formatting","decision":"accepted","tried":"保序去重通用规则"}]},
        [{"index":1,"role":"formatting","decision":"accepted","role_note":{"round":1,"tried":"保序去重通用规则"}}],
        good_score,dev,reset=False,
    )
    assert "Initialized at B0 baseline" not in evolved_skill and "保序去重通用规则" in evolved_skill
    assert (fake_state/"skills/dialogue-autoresearch-rsi/SKILL.md").read_text(encoding="utf-8")==evolved_skill
    return {
        "controller_sha256": controller_fingerprint(),
        "protected_regression_rejected": True, "no_regression_candidate_accepted": True,
        "stale_and_wrong_path_rejected":True,"repeated_source_rejected":True,"hidden_phase_wait_for_idle":True,
        "test_reopen_rejected": True, "wrong_handoff_rejected":True,
        "abort_failure_stopped_and_ledger_persisted": True,
        "coordinator_git_fetch_merge_and_freeze": True,
        "parallel_candidates_rebased_and_retested": publication["parallel_stale_candidate_merged"],
        "route_interception_recorded": publication["route_interception_recorded"],
        "precommit_public_self_check_verified": True,
        "role_rollback_feedback_verified": True,
        "matched_self_check_comparison_verified": publication["matched_self_check_comparison_verified"],
        "lane_blackboard_and_three_step_loop_verified": True,
        "arbiter_and_lane_subdir_verified": True,
        "repro_env_and_static_report_verified": True,
        "salvage_and_memory_and_fault_isolation_verified": True,
        "public_history_scope_verified": True,
        "detached_tag_preflight_verified": True,
        "validation_probe_regression_rejected": True,
        "created_session_recoverable": True,
        "no_b1_stops_before_evaluation": True,
        "bootstrap_orders_use_distinct_public_tasks": True,
        "task_watchdogs_and_reservation_verified": True,
        "read_only_observation_verified": True,
        "public_history":publication,
        "test_pair_counts": {key: result[key]["stats"]["multi"]["strict_pair"] for key in result},
        "test_objective_first_turn": {key:result[key]["stats"]["single"]["objective"] for key in result},
    }


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path)
    parser.add_argument("--emit-handoff",type=Path,help="Write a fake handoff for a second Unix account.")
    parser.add_argument("--emit-public-history",type=Path,help="Write a Git bundle containing only the fake run branch.")
    parser.add_argument("--receive-handoff",type=Path,help="Open only a hash-unwrapped fake preflight bundle.")
    parser.add_argument("--expected-sha256")
    args=parser.parse_args()
    with TemporaryDirectory(prefix="rsi-full-chain-") as temp:
        root=Path(temp)
        if args.receive_handoff:
            if args.emit_handoff or args.emit_public_history or not args.expected_sha256:
                parser.error("receiving expects --expected-sha256 and no emit options")
            manifest={}
            for name in ("validation","test"):
                path=root/(name+".json")
                save(path,deck("fake-"+name))
                manifest[name]={"dataset_sha256":digest(path)}
            envelope=read(args.receive_handoff)
            result=independent_evaluation(envelope,args.expected_sha256,manifest,root,root,
                                          {"validation_min_pair_gain":2,"validation_candidate_cap":3})
            results={name:version["stats"]["multi"]["strict_pair"] for name,version in result.items()}
        else:
            results=run(root,args.emit_handoff,args.emit_public_history)
    if args.out:
        save(args.out,results)
    print(results)


if __name__=="__main__":
    main()
