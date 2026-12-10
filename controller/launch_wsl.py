"""Operator-only WSL entry point. Dispatch and sealed evaluation use distinct Unix accounts."""
import argparse
import json
import os
from pathlib import Path
import pwd
import re
import subprocess
import sys

from main import MAX_LANE_PASSES
from penguin_tasks import DEFAULT_TASK_HARD_SECONDS, DEFAULT_TASK_STALL_SECONDS
from roster import DEFAULT_REQUESTS, DEFAULT_PARALLEL, LANES
from workflow import ROOT, controller_fingerprint, git, read, sha


def as_user(user, *commands, **kwargs):
    return subprocess.run(["runuser","-u",user,"--",*map(str,commands)],check=True,**kwargs)


def transfer(source_user, from_path, destination_user, destination_path):
    payload=as_user(source_user,sys.executable,"-B","-c",
        "import sys; f=open(sys.argv[1],'rb'); sys.stdout.buffer.write(f.read(32_000_001))",
        from_path,capture_output=True,timeout=40).stdout
    if len(payload)>32_000_000:
        raise ValueError("handoff exceeds transfer limit")
    contents=json.loads(payload)
    if not contents["handoff"]["optimizer_idle"] or sha(contents["handoff"])!=contents["sha256"]:
        raise ValueError("handoff is not frozen")
    as_user(destination_user,sys.executable,"-B","-c",
        "import os,sys; os.umask(0o077); f=open(sys.argv[1],'xb'); f.write(sys.stdin.buffer.read()); f.close()",
        destination_path,input=payload,timeout=40)
    return contents["sha256"]


def owned_dir(user,path):
    if not path.is_absolute() or not path.is_dir() or path.resolve()!=path:
        raise ValueError("expected an existing absolute, canonical account directory")
    if path.stat().st_uid!=pwd.getpwnam(user).pw_uid:
        raise ValueError("run parent directory is not owned by its configured account")


def pinned_source(source, optimizer, tag):
    def source_git(*args):
        return as_user(optimizer, "git", "-c", "core.hooksPath=/dev/null", "-C", source, *args,
                       capture_output=True, text=True, timeout=35).stdout.strip()

    if (git(ROOT, "status", "--porcelain") or source_git("status", "--porcelain")
            or source_git("rev-parse", "--show-toplevel") != str(source)):
        raise ValueError("expected clean controller and optimizer checkouts at repository roots")
    commit = git(ROOT, "rev-parse", "HEAD")
    if source_git("rev-parse", "HEAD") != commit:
        raise ValueError("controller and optimizer source do not point to the same commit")
    if tag:
        ref = f"refs/tags/{tag}"
        git(ROOT, "check-ref-format", ref)
        if (git(ROOT, "rev-parse", "--verify", ref + "^{commit}") != commit
                or source_git("rev-parse", "--verify", ref + "^{commit}") != commit):
            raise ValueError("selected tag does not pin both checkouts")
    return commit


def run_pipeline(args, dev, evaluator, evaluator_home):
    entry=ROOT/"controller"/"main.py"
    extra=tuple(flag for flag,cond in (("--no-self-check",not getattr(args,"self_check",True)),
                                       ("--resume",getattr(args,"resume",False))) if cond)
    passes=getattr(args,"passes",MAX_LANE_PASSES)
    try:
        as_user(args.optimizer,sys.executable,"-B",entry,"optimize","--source",args.source,
                "--run-dir",dev,"--server",args.dev_api,"--token-file",args.token_file,
                "--task-stall-seconds",args.task_stall_seconds,"--task-hard-seconds",args.task_hard_seconds,
                "--requests",args.requests,"--parallel",args.parallel,"--passes",passes,
                "--mask-root",evaluator_home,*extra,"--start-real")
    except subprocess.CalledProcessError as error:
        if error.returncode!=2:
            raise
        print("Run stopped under the registered rules: no B1 was produced; independent evaluation has not started.")
        return 2
    if args.development_only:
        return 0
    as_user(args.evaluator,"mkdir","-m","0700",evaluator)
    frozen=evaluator/"candidate-handoff.json"
    trusted_sha=transfer(args.optimizer,dev/"handoff.json",args.evaluator,frozen)
    as_user(args.evaluator,sys.executable,"-B",entry,"evaluate","--sealed",args.sealed,"--out",evaluator,
            "--handoff",frozen,"--expected-sha256",trusted_sha,"--start-real")
    return 0


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",required=True,type=Path,help="Trusted development checkout on WSL.")
    parser.add_argument("--run-id",required=True)
    parser.add_argument("--optimizer",default="penguinlabopt")
    parser.add_argument("--evaluator",default="helian")
    parser.add_argument("--optimizer-root",required=True,type=Path)
    parser.add_argument("--evaluation-root",type=Path)
    parser.add_argument("--dev-api",default="http://localhost:49736")
    parser.add_argument("--token-file",required=True,type=Path)
    parser.add_argument("--sealed",type=Path)
    parser.add_argument("--preflight",required=True,type=Path)
    parser.add_argument("--source-tag",help="Require both checkouts to point at this local tag.")
    parser.add_argument("--task-stall-seconds",type=int,default=DEFAULT_TASK_STALL_SECONDS)
    parser.add_argument("--task-hard-seconds",type=int,default=DEFAULT_TASK_HARD_SECONDS)
    parser.add_argument("--requests",type=int,default=DEFAULT_REQUESTS)
    parser.add_argument("--parallel",type=int,default=DEFAULT_PARALLEL)
    parser.add_argument("--passes",type=int,default=MAX_LANE_PASSES)
    parser.add_argument("--no-self-check",dest="self_check",action="store_false",
                        help="Disable workspace-local public self-check before candidate commits.")
    parser.add_argument("--resume",action="store_true",
                        help="Idempotently resume an interrupted optimization run from its latest persisted round.")
    parser.add_argument("--development-only",action="store_true",help="Run the public development loop without opening an independent deck.")
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--start-real",action="store_true")
    mode.add_argument("--check-only",action="store_true",help="Verify inputs and isolation without creating a run.")
    args=parser.parse_args()
    if os.geteuid()!=0 or args.optimizer==args.evaluator or "root" in (args.optimizer,args.evaluator):
        parser.error("Launch as operator root using two different non-root accounts")
    if not re.fullmatch(r"[a-z][a-z0-9_-]{2,35}",args.run_id):
        parser.error("invalid run-id")
    if not (0<args.task_stall_seconds<=args.task_hard_seconds and args.requests>0 and args.passes>=1):
        parser.error("require positive request, pass, and task limits, with the stall limit no greater than the hard limit")
    if not 1<=args.parallel<=len(LANES):
        parser.error("parallel must fit the development roster")
    receipt=read(args.preflight)
    if receipt.get("controller_sha256")!=controller_fingerprint() or not all(receipt.get(field) is True for field in (
        "coordinator_git_fetch_merge_and_freeze","protected_regression_rejected","test_reopen_rejected",
        "abort_failure_stopped_and_ledger_persisted","public_history_scope_verified",
        "detached_tag_preflight_verified","validation_probe_regression_rejected",
        "created_session_recoverable","no_b1_stops_before_evaluation",
        "bootstrap_orders_use_distinct_public_tasks",
        "task_watchdogs_and_reservation_verified","read_only_observation_verified",
        "parallel_candidates_rebased_and_retested","route_interception_recorded",
        "precommit_public_self_check_verified","role_rollback_feedback_verified",
        "matched_self_check_comparison_verified","lane_blackboard_and_three_step_loop_verified",
        "arbiter_and_lane_subdir_verified","repro_env_and_static_report_verified",
        "salvage_and_memory_and_fault_isolation_verified",
    )):
        parser.error("Run the fake-chain preflight again for this version of the controller")
    owned_dir(args.optimizer,args.optimizer_root)
    evaluator_home=Path(pwd.getpwnam(args.evaluator).pw_dir)
    evaluator=None
    if not args.development_only:
        if args.evaluation_root is None or args.sealed is None:
            parser.error("independent evaluation requires --evaluation-root and --sealed")
        owned_dir(args.evaluator,args.evaluation_root)
        evaluator=args.evaluation_root/args.run_id
        if evaluator_home not in args.sealed.resolve().parents:
            parser.error("the sealed deck must be inside the evaluator account's hidden home")
    if not args.source.is_absolute() or not args.source.is_dir() or args.source.resolve()!=args.source:
        parser.error("--source must be an absolute canonical development checkout")
    try:
        starting_commit=pinned_source(args.source,args.optimizer,args.source_tag)
    except (ValueError,subprocess.CalledProcessError,subprocess.TimeoutExpired) as error:
        parser.error(f"Could not verify pinned source: {error}")
    manifest=read(ROOT/"benchmark"/"corpus-manifest.json")["decks"]
    for split in (() if args.development_only else ("validation","test")):
        for suffix, key in (("", "dataset_sha256"),("-robustness","robustness_sha256")):
            name=f"{split}{suffix}.json"
            path=args.sealed/name
            concealed=subprocess.run(["runuser","-u",args.optimizer,"--","test","-r",str(path)])
            if concealed.returncode!=1:
                parser.error(f"Optimizer account can read sealed {name} or its access check failed")
            checksum=as_user(args.evaluator,"sha256sum","--",path,capture_output=True,text=True).stdout.split()[0]
            if checksum!=manifest[split][key]:
                parser.error(f"Fingerprint differs for sealed {name}")
    dev=args.optimizer_root/args.run_id
    if (not args.resume and os.path.lexists(dev)) or (evaluator is not None and os.path.lexists(evaluator)):
        parser.error("Run name already exists on the optimization or evaluation side")
    if args.check_only:
        print(json.dumps({"source":starting_commit,"tag":args.source_tag,
                          "sealed_permissions_and_hashes_checked":0 if args.development_only else 4,
                          "run_id":args.run_id,"parallel":args.parallel,"passes":args.passes,"started":False}))
        return 0
    return run_pipeline(args,dev,evaluator,evaluator_home)


if __name__=="__main__":
    sys.exit(main())
