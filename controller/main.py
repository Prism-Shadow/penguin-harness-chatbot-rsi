"""Command-line loop for from-scratch development and sealed evaluation."""
import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

from penguin_tasks import DEFAULT_TASK_HARD_SECONDS, DEFAULT_TASK_STALL_SECONDS, Dispatch
from public_history import PublicHistory
from roster import DEFAULT_PARALLEL, DEFAULT_REQUESTS, LANES, MAX_TASK_REQUESTS, PROMPT
from starter_bot import ORDER
from workflow import (ROOT, CAPABILITY_PATHS, Development, Rejected, clone_local, development_rank, digest, evaluate_bundle,
                      export, frozen_handoff, git, git_bytes, independent_evaluation, inspect, interceptions, lock, rank,
                      read, regression, save)


MAX_BOOTSTRAP_TASKS = 2
MAX_BOOTSTRAP_REQUESTS = 16
MAX_LANE_PASSES = 2
BOOTSTRAP_ROLE = "formatting"
BOOTSTRAP_FOCUS = (
    ("development-single-format-002", "对名单保序去重，按要求的分隔符输出"),
    ("development-single-format-012", "去掉清单里每项的指定后缀，再按要求连接"),
)


def setup_baseline(source, control):
    clone_local(source, control)
    if (control / "bot").exists():
        raise ValueError("from-scratch source must not contain a bot yet")
    (control / "bot").mkdir()
    (control / "bot/bot.py").write_bytes((ROOT/"controller/starter_bot.py").read_bytes())
    message = ("启动：登记固定兜底对照\n\n问题：需要零能力对照。\n发现：仓库无机器人。\n"
               "解决：实现固定兜底。\n效果：可以端到端评分。\n证据与指标：从零实验 B0。")
    git(control, "add", "--", "bot/bot.py")
    git(control, "commit", "-m", message)
    return export(control, git(control,"rev-parse","HEAD"))


def bootstrap_order(parent, attempt, rows, self_check=True):
    example_id, focus=BOOTSTRAP_FOCUS[attempt-1]
    row=next((row for row in rows if row["id"]==example_id),None)
    example="" if row is None else f'公开练习输入：{row["prompt"]}\n公开参考答：{row["label"]["reference"]}\n'
    check_cmd=("python3 -B .local/self_check.py 核验公开例题与保护点，并对换过数据的输入自测 Bot().reply([用户输入])"
               if self_check else "python3 -B 对换过数据的输入自测 Bot().reply([用户输入])")
    return ("首版交付任务。第一次工具调用一起读 AGENTS.md 和 bot/bot.py，随后直接实现。"
            "首版工作区按需检出这两个范围。控制器已核对父版，HEAD 分离是正常的，直接在该 HEAD 上提交。\n"
            f"父版 Git 提交 {parent}。只修改 bot/formatting.py。能力：{focus}。\n"
            "实现 answer(history, memory)，接受就返回字符串，其他请求返回 None。Bot().reply(history) 会自动调用模块。"
            "先实现一个最小可用的通用规则，再继续扩展。此工单已经给出范围和公开例子，无需通读题库、评分器或架构文档。\n"
            f"{example}"
            "从用户输入提取实际内容与格式要求，其他输入保留兜底。不把样例题号、原句、名字或参考答案写入规则。\n"
            f"安排一个 exec_command 同时完成写入、用 {check_cmd}，"
            "以及自测通过后用 git add -- bot/formatting.py 和 git commit 提交。不要把提交拆到下一次模型请求。"
            "若自测未通过，先在剩余轮次内修正再提交。"
            "保留一个候选 Git commit，正文用五个中文行首写实际信息：问题：、发现：、解决：、效果：、证据与指标：。"
            "整机开发评测由控制器负责。交候选哈希后结束本轮。")


def work_order(parent, role, previous, current, guards=(), role_note=None, self_check=True):
    lane=LANES[role]
    feedback=[{key:row[key] for key in ("role","decision","rank","regressed","intercepted") if key in row}
              for row in previous]
    check_step=(f"同一次 exec_command 中写入 {lane['path']}，运行 python3 -B .local/self_check.py 并用换过数据的输入检查，"
                f"确认保护题零退步且目标题通过后用 git add -- {lane['path']} 和 git commit 交付。"
                "若 self_check.py 提示保护题退步或目标题未过，先修正再提交；检查通过时不要把提交留到下一次请求。\n"
                if self_check else
                f"同一次 exec_command 中写入 {lane['path']}，用 python3 -B 检查换过数据的输入，"
                f"检查通过后用 git add -- {lane['path']} 和 git commit 交付。不要把提交留到下一次请求。\n")
    extra=""
    if self_check:
        extra+=f"公开保护题：{json.dumps(guards,ensure_ascii=False)}\n"
    if role_note is not None:
        extra+=f"本席上次尝试：{json.dumps(role_note,ensure_ascii=False)}\n"
    return (f"本轮席位：{lane['name']}。只改 {lane['path']}。已核对父版 Git 提交 {parent}。\n"
            "工作区内只有必要的本地源码和约定，分离 HEAD 可直接提交。"
            "用一次工具调用读当前模块（如存在）和入口。选下面的一个公开问题直接开始写。\n"
            f"{check_step}"
            f"{lane['instructions']}\n"
            f"公开错例：{json.dumps(current,ensure_ascii=False)}\n"
            f"{extra}"
            f"上一批公开决定：{json.dumps(feedback,ensure_ascii=False)}\n{PROMPT}")


def choose_cases(outcome, deck, attempt, role):
    byid={r["id"]:r for r in deck}
    failed=[]
    for verdict, reply in zip(outcome["rows"], outcome["answers"], strict=True):
        if verdict["pass"] is False:
            row=byid[verdict["id"]]
            if row["skill"] in LANES[role]["skills"]:
                failed.append({"id":row["id"],"prompt":row["prompt"],"skill":row["skill"],
                               "history":row["history"],"reply":reply[:250],"reason":verdict["reason"],
                               "reference":row["label"]["reference"]})
    return failed[attempt%len(failed):][:2] if failed else []


def choose_guards(outcome, deck, role, limit=6):
    byid={r["id"]:r for r in deck}
    own=set(LANES[role]["skills"])
    module=Path(LANES[role]["path"]).stem
    downstream=set(ORDER[ORDER.index(module):]) if module in ORDER else set(ORDER)
    at_risk, other=[], []
    for verdict, reply in zip(outcome["rows"], outcome["answers"], strict=True):
        if verdict["pass"] is True:
            row=byid[verdict["id"]]
            answering=verdict.get("module")
            item={"id":row["id"],"prompt":row["prompt"],"skill":row["skill"],
                  "history":row["history"],"reply":reply[:250],"module":answering}
            (at_risk if answering in downstream or row["skill"] in own else other).append(item)
    at_risk.sort(key=lambda item: (item.get("module") not in downstream, item["skill"] in own))
    return (at_risk+other)[:limit]


def write_self_check(workspace, role, targets, guards, outcome, deck, checkpoints):
    byid={r["id"]:r for r in deck}
    exclude=workspace/".git/info/exclude"
    exclude.parent.mkdir(parents=True,exist_ok=True)
    with exclude.open("a",encoding="utf-8") as f:
        f.write("\n/.local/\n")
    local=workspace/".local"
    local.mkdir(exist_ok=True)
    (local/"rule_score.py").write_bytes((ROOT/"benchmark/rule_score.py").read_bytes())
    (local/"self_check.py").write_bytes((ROOT/"controller/self_check.py").read_bytes())
    target_specs=[{k:byid[item["id"]][k] for k in ("id","prompt","skill","history","label")}
                  for item in targets if item["id"] in byid]
    guard_specs=[{**{k:byid[item["id"]][k] for k in ("id","prompt","skill","history","label")},
                  "module":item.get("module")} for item in guards if item["id"] in byid]
    passed_checks=[key for key, item in outcome.get("checks",{}).items() if item.get("pass") is True]
    save(local/"cases.json",{"role":role,"targets":target_specs,"guards":guard_specs,
                             "checkpoints":list(checkpoints),"passed_checks":passed_checks})


def summarize_role_note(record, commit_message, role, rows, output):
    if commit_message:
        lines=[line.strip() for line in commit_message.splitlines() if line.strip()]
        change=next((line for line in lines if line.startswith("解决：")),"")
        tried=" | ".join(part for part in (lines[0][:100] if lines else "", change[:140]) if part)
    else:
        tried=record.get("detail") or record["decision"]
    cases=[]
    if output is not None:
        byid={r["id"]:r for r in rows}
        verdicts={r["id"]:(r,ans) for r,ans in zip(output["rows"],output["answers"],strict=True)}
        if record.get("regressed"):
            for case_id in record["regressed"][:2]:
                if case_id in verdicts:
                    verdict,reply=verdicts[case_id]
                    row=byid[case_id]
                    cases.append({"id":case_id,"kind":"regressed","prompt":row["prompt"],
                                  "reply":reply[:200],"reason":verdict["reason"],"module":verdict.get("module")})
                elif case_id in output.get("checks",{}):
                    chk=output["checks"][case_id]
                    cases.append({"id":case_id,"kind":"regressed_check","reply":chk["answer"][:200],
                                  "reason":chk["reason"]})
        elif record["decision"]=="no_improvement":
            for verdict,reply in zip(output["rows"],output["answers"],strict=True):
                row=byid[verdict["id"]]
                if verdict["pass"] is False and row["skill"] in LANES[role]["skills"]:
                    cases.append({"id":row["id"],"kind":"unsolved","prompt":row["prompt"],
                                  "reply":reply[:200],"reason":verdict["reason"],"module":verdict.get("module")})
                    if len(cases)>=2:
                        break
    return {"round":record["index"],"role":role,"decision":record["decision"],
            "tried":tried,"cases":cases,"intercepted":record.get("intercepted",[])[:2]}


@dataclass(frozen=True)
class Job:
    index: int
    role: str
    workspace: Path
    parent: str
    message: str


def prepare_task(index, role, control, run, development, rows, bootstrap, previous,
                 checkpoints=(), role_note=None, *, self_check=True):
    parent=development.bundle["commit"]
    workspace=run/f"task-{index:02}"
    clone_local(control,workspace,parent)
    git(workspace,"sparse-checkout","set","--no-cone","/AGENTS.md","/.gitignore","/bot/")
    if bootstrap:
        example_id,_=BOOTSTRAP_FOCUS[index-1]
        targets=[{"id":example_id}] if any(r["id"]==example_id for r in rows) else []
        guards=choose_guards(development.outcome,rows,role) if self_check else []
        message=bootstrap_order(parent,index,rows,self_check=self_check)
    else:
        targets=choose_cases(development.outcome,rows,index,role)
        guards=choose_guards(development.outcome,rows,role) if self_check else []
        message=work_order(parent,role,previous,targets,guards=guards,role_note=role_note,self_check=self_check)
    if self_check:
        write_self_check(workspace,role,targets,guards,development.outcome,rows,checkpoints)
    return Job(index,role,workspace,parent,message)


def integrate(job, task, control, run, history, development, rows, checkpoints, bootstrap):
    if task is None:
        return None,None
    index,role,workspace=job.index,job.role,job.workspace
    parent=development.bundle["commit"]
    before=development.outcome
    allowed=CAPABILITY_PATHS[role]
    record={"index":index,"role":role,"parent":parent,"assigned_parent":job.parent,"task":task}
    output=None
    commit_message=None
    if task["result"]!="task_end":
        record["decision"]="stopped_before_candidate"
    else:
        try:
            candidate=inspect(workspace,job.parent,allowed)
            record["submitted_candidate"]=candidate["commit"]
            commit_message=git(workspace,"show","-s","--format=%B",candidate["commit"])
            if parent!=job.parent:
                staged=run/f"integrate-{index:02}"
                clone_local(control,staged,parent)
                git(staged,"fetch","--no-tags",str(workspace),candidate["commit"])
                git(staged,"cherry-pick","--no-gpg-sign",candidate["commit"])
                workspace=staged
                candidate=inspect(workspace,parent,allowed)
            paths=git_bytes(workspace,"diff","--name-only","--no-renames","-z",parent,candidate["commit"])
            record.update(candidate=candidate["commit"],source=candidate["source"],changed=candidate["changed"],
                          paths=paths.decode("utf-8").rstrip("\0").split("\0"))
            decision,regressed,output=development.decide(candidate,rows,checkpoints)
            if output is not None:
                save(run/f"answers-{index:02}.json",output)
                record.update(before_rank=rank(before),rank=rank(output))
                record.update(before_development_rank=development_rank(before),development_rank=development_rank(output))
                record["intercepted"]=interceptions(before,output)
            record.update(decision=decision,regressed=regressed)
        except (Rejected, subprocess.CalledProcessError, subprocess.TimeoutExpired, UnicodeError) as error:
            record.update(decision="invalid", detail=str(error) if isinstance(error,Rejected) else type(error).__name__)
    record["role_note"]=summarize_role_note(record,commit_message,role,rows,output)
    artifact=None
    if record["decision"]=="accepted":
        artifact=candidate
        git(control,"fetch","--no-tags",str(workspace),artifact["commit"])
        git(control,"merge","--ff-only",artifact["commit"])
    save(run/f"round-{index:02}.json",record)
    if artifact and bootstrap:
        save(run/"b1-lock.json",{"commit":artifact["commit"],"source":artifact["source"]},once=True)
    history.round(record,before,output,development.bundle,bootstrap)
    return record,artifact


def candidate_task(index, dispatch, control, run, history, development, rows, checkpoints, bootstrap, previous, budget,
                   *, self_check=True):
    job=prepare_task(index,BOOTSTRAP_ROLE,control,run,development,rows,bootstrap,previous,
                     checkpoints,self_check=self_check)
    return integrate(job,dispatch.run(job.role,job.workspace,job.message,budget),
                     control,run,history,development,rows,checkpoints,bootstrap)


def public_deck():
    manifest=read(ROOT/"benchmark/corpus-manifest.json")
    for name,wanted in manifest["files_sha256"].items():
        if digest(ROOT/"benchmark"/name)!=wanted:
            raise ValueError("a frozen method file changed")
    declared=manifest["decks"]["development"]
    rows=[]
    for file,expected in (("development.json","dataset_sha256"),("development-robustness.json","robustness_sha256")):
        path=ROOT/"benchmark"/file
        if digest(path)!=declared[expected]:
            raise ValueError("a frozen public development deck changed")
        rows.extend(read(path))
    path=ROOT/"benchmark/public-checkpoints.json"
    return rows,read(path),digest(path)


def record_progress(dispatch, history, development, completed_rounds, last_round, b1_formed):
    stats=development.outcome["stats"]
    dispatch.progress={
        "completed_rounds":completed_rounds,
        "last_round":None if last_round is None else last_round["index"],
        "last_decision":None if last_round is None else last_round["decision"],
        "last_task_result":None if last_round is None else last_round["task"]["result"],
        "b1_formed":b1_formed,
        "retained_source_commit":development.bundle["commit"],
        "published_commit":git(history.directory,"rev-parse","HEAD"),
        "public_objective_first_turn":stats["single"].get("objective",{"passed":0,"total":0}),
        "public_strict_pairs":stats["multi"].get("strict_pair",{"passed":0,"total":0}),
    }
    dispatch.flush("between_tasks")


def observation(ledger):
    pending=ledger["pending"]
    return {"state":ledger["state"],"stop_reason":ledger.get("stop_reason"),
            "settled_requests":ledger["used"],"request_cap":ledger["cap"],
            "settled_requests_complete":all(task.get("request_count_complete",True) for task in ledger["tasks"]),
            "pending_reservation":pending["reserved"] if pending else 0,
            "published_progress":ledger.get("progress")}


def observe(args):
    snapshot={"run_id":args.run_dir.name,"observed_at":datetime.now(timezone.utc).isoformat()}
    try:
        config=read(args.run_dir/"run-config.json")
        snapshot["started_at"]=config.get("started_at")
        snapshot.update(observation(read(args.run_dir/"dispatch.json")))
    except FileNotFoundError:
        snapshot["state"]="initializing" if args.run_dir.is_dir() else "not_started"
    print(json.dumps(snapshot,ensure_ascii=False))
    return 0


def optimize(args):
    if not args.start_real:
        raise SystemExit("Formal optimization requires --start-real")
    run=args.run_dir
    run.mkdir(mode=0o700,parents=True,exist_ok=False)
    with lock(run):
        rows,checkpoints,checkpoint_sha=public_deck()
        starting_commit=git(args.source,"rev-parse","HEAD")
        self_check=getattr(args,"self_check",True)
        save(run/"run-config.json",{"source":starting_commit,
                                  "started_at":datetime.now(timezone.utc).isoformat(),
                                  "task_stall_seconds":args.task_stall_seconds,"task_hard_seconds":args.task_hard_seconds,
                                  "requests":args.requests,"parallel":args.parallel,"self_check":self_check,
                                  "lanes":list(LANES),"checkpoints":checkpoint_sha})
        control=run/"controller-git"
        b0=setup_baseline(args.source,control)
        baseline=evaluate_bundle(b0,rows,checkpoints)
        save(run/"b0.json",baseline)
        save(run/"b0-artifact.json",b0)
        history=PublicHistory(run/"public-git",run.name,args.source,starting_commit,control)
        history.baseline(b0,baseline)
        developer=Development(b0,baseline,{b0["source"]})
        dispatch=Dispatch(args.server,args.token_file,args.project,run/"dispatch.json",
                          args.task_stall_seconds,args.task_hard_seconds,args.requests)
        completed_rounds=0
        record_progress(dispatch,history,developer,completed_rounds,None,False)
        dispatch.verify_masks(("/mnt","/run/WSL",*args.mask_root))
        b1=None
        stop_reason="bootstrap_attempt_limit"
        last={"rank":rank(baseline)}
        role_notes={}
        for i in range(1,MAX_BOOTSTRAP_TASKS+1):
            record,artifact=candidate_task(i,dispatch,control,run,history,developer,rows,checkpoints,True,last,
                                           MAX_BOOTSTRAP_REQUESTS-dispatch.used,self_check=self_check)
            if not record:
                stop_reason="request_reservation_unavailable"
                break
            completed_rounds+=1
            record_progress(dispatch,history,developer,completed_rounds,record,artifact is not None)
            last=record
            role_notes[record["role"]]=record["role_note"]
            if artifact:
                b1=artifact
                break
        if not b1:
            dispatch.flush("b1_not_formed",stop_reason=stop_reason)
            print("No B1 crossed the public threshold within the bootstrap budget.")
            return 2
        snapshots=[]
        stop_reason="lane_pass_limit"
        feedback=[last]
        next_index=MAX_BOOTSTRAP_TASKS+1
        lanes=list(LANES)
        for _ in range(MAX_LANE_PASSES):
            accepted_at_start=len(snapshots)
            remaining_lanes=lanes[:]
            while remaining_lanes:
                available=(args.requests-dispatch.used)//MAX_TASK_REQUESTS
                size=min(args.parallel,available)
                if size==0:
                    stop_reason="request_reservation_unavailable"
                    break
                jobs=[prepare_task(next_index+i,role,control,run,developer,rows,False,feedback,
                                   checkpoints,role_notes.get(role),self_check=self_check)
                      for i,role in enumerate(remaining_lanes[:size])]
                next_index+=len(jobs)
                del remaining_lanes[:size]
                feedback=[]
                for job,task in zip(jobs,dispatch.wave(jobs),strict=True):
                    record,artifact=integrate(job,task,control,run,history,developer,rows,checkpoints,False)
                    completed_rounds+=1
                    record_progress(dispatch,history,developer,completed_rounds,record,True)
                    feedback.append(record)
                    role_notes[job.role]=record["role_note"]
                    if artifact:
                        snapshots.append((artifact,rank(developer.outcome)))
            if remaining_lanes:
                break
            if len(snapshots)==accepted_at_start:
                stop_reason="no_acceptance_in_lane_pass"
                break
        cap=read(ROOT/"benchmark/split-policy.json")["validation_candidate_cap"]
        try:
            envelope=frozen_handoff(b0,b1,snapshots,dispatch.all_idle(),cap)
        except (Exception,SystemExit):
            dispatch.flush("halted_before_handoff",stop_reason="idle_unconfirmed")
            raise
        save(run/"handoff.json",envelope,once=True)
        dispatch.flush("frozen",stop_reason=stop_reason)
        print(json.dumps({"handoff_sha256":envelope["sha256"],"candidates":len(envelope["handoff"]["candidates"]),
                          "model_requests":dispatch.used,"stop_reason":stop_reason},ensure_ascii=False))
        return 0


def evaluate(args):
    if not args.start_real:
        raise SystemExit("Formal holdout evaluation requires --start-real")
    args.out.mkdir(mode=0o700,parents=True,exist_ok=True)
    with lock(args.out):
        policy=read(ROOT/"benchmark/split-policy.json")
        expected=read(ROOT/"benchmark/corpus-manifest.json")["decks"]
        public_deck()
        summary=independent_evaluation(read(args.handoff),args.expected_sha256,expected,args.sealed,args.out,policy,
                                       supplied_robustness=True)
        print(json.dumps(summary,ensure_ascii=False))
    return 0


def recover(args):
    # A crashed run does not get an automatic retry. Abort its known sessions to leave a clean endpoint.
    path=args.run_dir/"dispatch.json"
    with lock(args.run_dir):
        status=read(path)
        proxy=Dispatch.__new__(Dispatch)
        from penguin_tasks import Client
        proxy.api=Client(args.server,args.token_file)
        routes=proxy.recover_routes(status)
        for ledger in (args.run_dir/"wave-ledgers").glob("*.json"):
            routes.update(proxy.recover_routes(read(ledger)))
        for route in sorted(routes):
            if proxy.state(route)["status"]!="idle":
                proxy.abort(route)
        save(args.run_dir/"recovered-idle.json",{"verified_idle":True,"sessions":sorted(routes)},once=True)
    return 0


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest="mode",required=True)
    opt=subs.add_parser("optimize")
    judge=subs.add_parser("evaluate")
    cleanup=subs.add_parser("recover")
    viewer=subs.add_parser("observe")
    viewer.add_argument("--run-dir",required=True,type=Path)
    for cli in (opt,cleanup):
        cli.add_argument("--run-dir",required=True,type=Path)
        cli.add_argument("--server",required=True)
        cli.add_argument("--token-file",required=True,type=Path)
    opt.add_argument("--source",required=True,type=Path)
    opt.add_argument("--project",default="chatbot_rsi_scratch_dev")
    opt.add_argument("--task-stall-seconds",type=int,default=DEFAULT_TASK_STALL_SECONDS)
    opt.add_argument("--task-hard-seconds",type=int,default=DEFAULT_TASK_HARD_SECONDS)
    opt.add_argument("--requests",type=int,default=DEFAULT_REQUESTS)
    opt.add_argument("--parallel",type=int,default=DEFAULT_PARALLEL)
    opt.add_argument("--no-self-check",dest="self_check",action="store_false",
                     help="Disable workspace-local public self-check before candidate commits.")
    opt.add_argument("--mask-root",required=True,action="append",help="One evaluator-owned tree to confirm is masked.")
    for cli in (opt,judge):
        cli.add_argument("--start-real",action="store_true")
    for name in ("sealed","out","handoff"):
        judge.add_argument("--"+name,required=True,type=Path)
    judge.add_argument("--expected-sha256",required=True)
    args=parser.parse_args()
    if args.mode=="optimize" and not (0<args.task_stall_seconds<=args.task_hard_seconds and args.requests>0):
        parser.error("require positive request and task limits, with the stall limit no greater than the hard limit")
    if args.mode=="optimize" and not 1<=args.parallel<=len(LANES):
        parser.error("parallel must fit the development roster")
    return {"optimize":optimize,"evaluate":evaluate,"recover":recover,"observe":observe}[args.mode](args)


if __name__=="__main__":
    raise SystemExit(main())
