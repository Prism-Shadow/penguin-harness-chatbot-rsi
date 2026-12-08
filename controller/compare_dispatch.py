"""Public-only, paired dispatch rehearsal. Uses real Penguin Go requests."""
import argparse
import json
from pathlib import Path
import time

from main import candidate_task, integrate, prepare_task, public_deck, setup_baseline
from penguin_tasks import DEFAULT_TASK_HARD_SECONDS, DEFAULT_TASK_STALL_SECONDS, Dispatch
from public_history import PublicHistory
from roster import DEVELOPMENT, MAX_TASK_REQUESTS
from workflow import Development, clone_local, development_rank, evaluate_bundle, git, rank, save


ROLES = ("answer_routing", "knowledge", "reasoning")


def dispatch_for(directory,args,requests):
    dispatch=Dispatch(args.server,args.token_file,DEVELOPMENT["project_id"],directory/"dispatch.json",
                      DEFAULT_TASK_STALL_SECONDS,DEFAULT_TASK_HARD_SECONDS,requests)
    dispatch.verify_masks(("/mnt","/run/WSL",*args.mask_root))
    return dispatch


def arm(args,b0,base,b1,b1_result,b1_outcome,seed,rows,checks,width):
    root=args.out/f"public-width-{width}"
    root.mkdir(mode=0o700)
    control=root/"controller-git"
    clone_local(seed,control,b1["commit"])
    history=PublicHistory(root/"public-git",root.name,args.source,git(args.source,"rev-parse","HEAD"),control)
    history.baseline(b0,base)
    history.round(b1_result,base,b1_outcome,b1,True)
    development=Development(b1,b1_outcome,{b0["source"],b1["source"]})
    dispatch=dispatch_for(root,args,len(ROLES)*MAX_TASK_REQUESTS)
    jobs=[prepare_task(index,role,control,root,development,rows,False,[b1_result])
          for index,role in enumerate(ROLES,start=3)]
    elapsed_start=time.monotonic()
    replies=[]
    for offset in range(0,len(jobs),width):
        replies.extend(dispatch.wave(jobs[offset:offset+width]))
    elapsed_dispatch=time.monotonic()-elapsed_start
    decisions=[]
    for job,result in zip(jobs,replies,strict=True):
        record,_=integrate(job,result,control,root,history,development,rows,checks,False)
        decisions.append({k:record.get(k) for k in ("role","decision","assigned_parent","rank","detail","regressed")})
    return {"parallel":width,"dispatch_seconds":round(elapsed_dispatch,2),
            "total_seconds":round(time.monotonic()-elapsed_start,2),
            "requests":dispatch.used,"request_cap":dispatch.request_cap,
            "idle":dispatch.all_idle(),"decisions":decisions,"development_rank":development_rank(development.outcome)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",required=True,type=Path)
    parser.add_argument("--out",required=True,type=Path)
    parser.add_argument("--server",required=True)
    parser.add_argument("--token-file",type=Path,required=True)
    parser.add_argument("--mask-root",required=True,action="append")
    parser.add_argument("--start-public",action="store_true")
    args=parser.parse_args()
    if not args.start_public:
        parser.error("requires explicit --start-public for up to 64 model requests")
    args.out.mkdir(mode=0o700)
    boot=args.out/"public-bootstrap"
    boot.mkdir(mode=0o700)
    rows,checks,_=public_deck()
    control=boot/"controller-git"
    b0=setup_baseline(args.source,control)
    base=evaluate_bundle(b0,rows,checks)
    development=Development(b0,base,{b0["source"]})
    history=PublicHistory(boot/"public-git",boot.name,args.source,git(args.source,"rev-parse","HEAD"),control)
    history.baseline(b0,base)
    dispatch=dispatch_for(boot,args,16)
    summary={"bootstrap":[],"arms":[]}
    prior={}
    for index in (1,2):
        prior,b1=candidate_task(index,dispatch,control,boot,history,development,rows,checks,True,prior,16-dispatch.used)
        summary["bootstrap"].append({"decision":prior["decision"],"requests":prior["task"]["requests"],
                                     "rank":rank(development.outcome),"detail":prior.get("detail")})
        print(json.dumps({"bootstrap":index,**summary["bootstrap"][-1]},ensure_ascii=False),flush=True)
        if b1:
            break
    if b1 is not None and dispatch.all_idle():
        for width in (1,3):
            measured=arm(args,b0,base,b1,prior,development.outcome,control,rows,checks,width)
            summary["arms"].append(measured)
            print(json.dumps(measured,ensure_ascii=False),flush=True)
    save(args.out/"comparison.json",summary,once=True)
    return 0 if summary["arms"] else 2


if __name__=="__main__":
    raise SystemExit(main())
