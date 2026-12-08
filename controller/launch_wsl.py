"""Operator-only WSL entry point. Dispatch and sealed evaluation use distinct Unix accounts."""
import argparse
import json
import os
from pathlib import Path
import pwd
import re
import subprocess
import sys

from workflow import ROOT, controller_fingerprint, read, sha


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


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",required=True,type=Path,help="Trusted development checkout on WSL.")
    parser.add_argument("--run-id",required=True)
    parser.add_argument("--optimizer",default="penguinlabopt")
    parser.add_argument("--evaluator",default="helian")
    parser.add_argument("--optimizer-root",required=True,type=Path)
    parser.add_argument("--evaluation-root",required=True,type=Path)
    parser.add_argument("--dev-api",default="http://localhost:49736")
    parser.add_argument("--token-file",required=True,type=Path)
    parser.add_argument("--sealed",required=True,type=Path)
    parser.add_argument("--preflight",required=True,type=Path)
    parser.add_argument("--seconds",type=int,default=3000)
    parser.add_argument("--requests",type=int,default=64)
    parser.add_argument("--start-real",action="store_true")
    args=parser.parse_args()
    if not args.start_real:
        parser.error("Formal launch requires --start-real")
    if os.geteuid()!=0 or args.optimizer==args.evaluator or "root" in (args.optimizer,args.evaluator):
        parser.error("Launch as operator root using two different non-root accounts")
    if not re.fullmatch(r"[a-z][a-z0-9_-]{2,35}",args.run_id):
        parser.error("invalid run-id")
    if min(args.seconds,args.requests)<1:
        parser.error("budgets must be positive")
    receipt=read(args.preflight)
    if receipt.get("controller_sha256")!=controller_fingerprint() or not all(receipt.get(field) is True for field in (
        "coordinator_git_fetch_merge_and_freeze","protected_regression_rejected","test_reopen_rejected",
        "abort_failure_stopped_and_ledger_persisted","public_history_scope_verified",
    )):
        parser.error("Run the fake-chain preflight again for this version of the controller")
    owned_dir(args.optimizer,args.optimizer_root)
    owned_dir(args.evaluator,args.evaluation_root)
    evaluator_home=Path(pwd.getpwnam(args.evaluator).pw_dir)
    if evaluator_home not in args.sealed.resolve().parents:
        parser.error("the sealed deck must be inside the evaluator account's hidden home")
    if not args.source.is_absolute() or not args.source.is_dir():
        parser.error("--source must be an absolute trusted development checkout")
    for name in ("validation.json","validation-robustness.json","test.json","test-robustness.json"):
        path=args.sealed/name
        as_user(args.evaluator,"test","-r",path)
        concealed=subprocess.run(["runuser","-u",args.optimizer,"--","test","-r",str(path)])
        if concealed.returncode!=1:
            parser.error(f"Optimizer account can read sealed {name} or its access check failed")
    dev=args.optimizer_root/args.run_id
    evaluator=args.evaluation_root/args.run_id
    as_user(args.evaluator,"mkdir","-m","0700",evaluator)
    entry=ROOT/"controller"/"main.py"
    as_user(args.optimizer,sys.executable,"-B",entry,"optimize","--source",args.source,
            "--run-dir",dev,"--server",args.dev_api,"--token-file",args.token_file,
            "--seconds",args.seconds,"--requests",args.requests,"--mask-root",evaluator_home,"--start-real")
    frozen=evaluator/"candidate-handoff.json"
    trusted_sha=transfer(args.optimizer,dev/"handoff.json",args.evaluator,frozen)
    as_user(args.evaluator,sys.executable,"-B",entry,"evaluate","--sealed",args.sealed,"--out",evaluator,
            "--handoff",frozen,"--expected-sha256",trusted_sha,"--start-real")


if __name__=="__main__":
    main()
