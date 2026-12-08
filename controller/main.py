"""Command-line loop for from-scratch development and sealed evaluation."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from penguin_tasks import Dispatch
from public_history import PublicHistory
from workflow import (ROOT, CAPABILITY_PATHS, Development, Rejected, clone_local, digest, evaluate_bundle,
                      export, frozen_handoff, git, git_bytes, independent_evaluation, inspect, lock, rank,
                      read, regression, save)


MAX_BOOTSTRAP_TASKS = 2
MAX_BOOTSTRAP_REQUESTS = 16
MAX_CANDIDATES = 6


def setup_baseline(source, control):
    clone_local(source, control)
    if (control / "bot").exists():
        raise ValueError("from-scratch source must not contain a bot yet")
    (control / "bot").mkdir()
    (control / "bot/bot.py").write_text('class Bot:\n    def reply(self, history):\n        return "暂时无法作答。"\n',
                                        encoding="utf-8")
    message = ("启动：登记固定兜底对照\n\n问题：需要零能力对照。\n发现：仓库无机器人。\n"
               "解决：实现固定兜底。\n效果：可以端到端评分。\n证据与指标：从零实验 B0。")
    git(control, "add", "--", "bot/bot.py")
    git(control, "commit", "-m", message)
    return export(control, git(control,"rev-parse","HEAD"))


def work_order(parent, allowed, bootstrap, previous, current):
    goal = ("写出第一版 CPU 离线中文机器人，优先常识直答、明确澄清和近距离多轮状态。"
            if bootstrap else "根据下面公开失败例，选择一个可泛化的假设并在职责范围内验证。")
    feedback={key:previous[key] for key in ("decision","rank","regressed") if key in previous}
    return ("先阅读本工作区根 AGENTS.md。只做本轮工单。\n"
            f"父版 Git 提交 {parent}。可改路径 {', '.join(allowed)}。\n"
            f"目标：{goal}\n"
            "输入入口为 bot/bot.py 中 Bot.reply(history) -> str，只用 Python 标准库。"
            "开发题是 benchmark/development.json。程序用一般规则，从运行时传入的上下文读取事实。\n"
            f"公开错例：{json.dumps(current,ensure_ascii=False)}\n"
            f"上轮公开决定：{json.dumps(feedback,ensure_ascii=False)}\n"
            "保住已会的公开题。若引入新模块，代码与数据都留在 bot/ 允许范围内。"
            "完成后提交一个父版之上的原子 commit，中文正文包含问题、发现、解决、效果、证据与指标五段，"
            "写明实际测了什么。不要修改卷、评分器、控制器或文档。交候选哈希后结束本轮。")


def choose_cases(outcome, deck, attempt):
    byid={r["id"]:r for r in deck}
    failed=[]
    for verdict, reply in zip(outcome["rows"], outcome["answers"], strict=True):
        if verdict["pass"] is False:
            row=byid[verdict["id"]]
            failed.append({"id":row["id"],"prompt":row["prompt"],"skill":row["skill"],
                           "reply":reply[:250],"reason":verdict["reason"]})
    return failed[attempt%len(failed):][:3] if failed else []


def candidate_task(index, dispatch, control, run, history, development, rows, checkpoints, bootstrap, previous, budget):
    parent=development.bundle["commit"]
    before=development.outcome
    workspace=run/f"task-{index:02}"
    clone_local(control,workspace,parent)
    role="answer_routing" if bootstrap or index%2==0 else "dialogue_state"
    allowed=("bot/",) if bootstrap else CAPABILITY_PATHS[role]
    message=work_order(parent,allowed,bootstrap,previous,choose_cases(development.outcome,rows,index))
    task=dispatch.run(role,workspace,message,budget)
    if task is None:
        return None,None
    record={"index":index,"role":role,"parent":parent,"task":task}
    output=None
    if task["result"]!="task_end":
        record["decision"]="stopped_before_candidate"
    else:
        try:
            candidate=inspect(workspace,parent,allowed)
            paths=git_bytes(workspace,"diff","--name-only","--no-renames","-z",parent,candidate["commit"])
            record.update(candidate=candidate["commit"],source=candidate["source"],changed=candidate["changed"],
                          paths=paths.decode("utf-8").rstrip("\0").split("\0"))
            decision,regressed,output=development.decide(candidate,rows,checkpoints)
            if output is not None:
                save(run/f"answers-{index:02}.json",output)
                record.update(before_rank=rank(before),rank=rank(output))
            record.update(decision=decision,regressed=regressed)
        except (Rejected, subprocess.CalledProcessError, subprocess.TimeoutExpired, UnicodeError) as error:
            record.update(decision="invalid", detail=str(error) if isinstance(error,Rejected) else type(error).__name__)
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


def optimize(args):
    if not args.start_real:
        raise SystemExit("Formal optimization requires --start-real")
    run=args.run_dir
    run.mkdir(mode=0o700,parents=True,exist_ok=False)
    with lock(run):
        rows,checkpoints,checkpoint_sha=public_deck()
        starting_commit=git(args.source,"rev-parse","HEAD")
        save(run/"run-config.json",{"source":starting_commit,
                                  "seconds":args.seconds,"requests":args.requests,"checkpoints":checkpoint_sha})
        control=run/"controller-git"
        b0=setup_baseline(args.source,control)
        baseline=evaluate_bundle(b0,rows,checkpoints)
        save(run/"b0.json",baseline)
        save(run/"b0-artifact.json",b0)
        history=PublicHistory(run/"public-git",run.name,args.source,starting_commit,control)
        history.baseline(b0,baseline)
        developer=Development(b0,baseline,{b0["source"]})
        dispatch=Dispatch(args.server,args.token_file,args.project,run/"dispatch.json",args.seconds,args.requests)
        dispatch.verify_masks(("/mnt","/run/WSL",*args.mask_root))
        b1=None
        last={"rank":rank(baseline)}
        for i in range(1,MAX_BOOTSTRAP_TASKS+1):
            record,artifact=candidate_task(i,dispatch,control,run,history,developer,rows,checkpoints,True,last,
                                           MAX_BOOTSTRAP_REQUESTS-dispatch.used)
            if not record:
                break
            last=record
            if artifact:
                b1=artifact
                break
        if not b1:
            dispatch.flush("b1_not_formed")
            print("No B1 crossed the public threshold within the bootstrap budget.")
            return 2
        snapshots=[]
        no_improvement=0
        for i in range(MAX_BOOTSTRAP_TASKS+1,MAX_BOOTSTRAP_TASKS+MAX_CANDIDATES+1):
            remaining=args.requests-dispatch.used
            record,artifact=candidate_task(i,dispatch,control,run,history,developer,rows,checkpoints,False,last,remaining)
            if not record:
                break
            last=record
            if artifact:
                snapshots.append((artifact,rank(developer.outcome)))
                no_improvement=0
            else:
                no_improvement+=1
                if no_improvement>=2:
                    break
        cap=read(ROOT/"benchmark/split-policy.json")["validation_candidate_cap"]
        envelope=frozen_handoff(b0,b1,snapshots,dispatch.all_idle(),cap)
        save(run/"handoff.json",envelope,once=True)
        dispatch.flush("frozen")
        print(json.dumps({"handoff_sha256":envelope["sha256"],"candidates":len(envelope["handoff"]["candidates"]),
                          "model_requests":dispatch.used},ensure_ascii=False))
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
        for route in status["sessions"]:
            if proxy.state(route)["status"]!="idle":
                proxy.abort(route)
        save(args.run_dir/"recovered-idle.json",{"verified_idle":True,"sessions":status["sessions"]},once=True)
    return 0


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest="mode",required=True)
    opt=subs.add_parser("optimize")
    judge=subs.add_parser("evaluate")
    cleanup=subs.add_parser("recover")
    for cli in (opt,cleanup):
        cli.add_argument("--run-dir",required=True,type=Path)
        cli.add_argument("--server",required=True)
        cli.add_argument("--token-file",required=True,type=Path)
    opt.add_argument("--source",required=True,type=Path)
    opt.add_argument("--project",default="chatbot_rsi_scratch_dev")
    opt.add_argument("--seconds",type=int,default=3000)
    opt.add_argument("--requests",type=int,default=64)
    opt.add_argument("--mask-root",required=True,action="append",help="One evaluator-owned tree to confirm is masked.")
    for cli in (opt,judge):
        cli.add_argument("--start-real",action="store_true")
    for name in ("sealed","out","handoff"):
        judge.add_argument("--"+name,required=True,type=Path)
    judge.add_argument("--expected-sha256",required=True)
    args=parser.parse_args()
    if args.mode=="optimize" and (args.seconds<=0 or args.requests<=0):
        parser.error("budgets must be positive")
    return {"optimize":optimize,"evaluate":evaluate,"recover":recover}[args.mode](args)


if __name__=="__main__":
    raise SystemExit(main())
