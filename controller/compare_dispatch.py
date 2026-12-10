"""Public-only, paired dispatch rehearsal. Uses real Penguin Go requests."""
import argparse
import json
from pathlib import Path
import time

from main import candidate_task, integrate, prepare_task, public_deck, setup_baseline, write_lane_board
from penguin_tasks import DEFAULT_TASK_HARD_SECONDS, DEFAULT_TASK_STALL_SECONDS, Dispatch
from public_history import PublicHistory
from roster import DEVELOPMENT, MAX_TASK_REQUESTS
from workflow import ROOT, Development, clone_local, development_rank, evaluate_bundle, frozen_handoff, git, rank, read, save, sha


ROLES = ("answer_routing", "knowledge", "reasoning")


def score_holdout(envelope, holdout_rows):
    payload=envelope["handoff"]
    if not payload["optimizer_idle"] or sha(payload)!=envelope["sha256"]:
        raise ValueError("unverified handoff for holdout check")
    b0,b1,candidates=payload["b0"],payload["b1"],payload["candidates"]
    chosen=candidates[0] if candidates else b1
    return {
        "b0_rank":list(development_rank(evaluate_bundle(b0,holdout_rows))),
        "b1_rank":list(development_rank(evaluate_bundle(b1,holdout_rows))),
        "final_commit":chosen["commit"],
        "final_rank":list(development_rank(evaluate_bundle(chosen,holdout_rows))),
    }


def dispatch_for(directory,args,requests):
    dispatch=Dispatch(args.server,args.token_file,DEVELOPMENT["project_id"],directory/"dispatch.json",
                      DEFAULT_TASK_STALL_SECONDS,DEFAULT_TASK_HARD_SECONDS,requests)
    dispatch.verify_masks(("/mnt","/run/WSL",*args.mask_root))
    return dispatch


def arm(args,b0,base,b1,b1_result,b1_outcome,seed,rows,checks,width,*,self_check=True,name=None,holdout=None):
    folder=name or f"public-width-{width}"
    root=args.out/folder
    root.mkdir(mode=0o700)
    control=root/"controller-git"
    clone_local(seed,control,b1["commit"])
    history=PublicHistory(root/"public-git",root.name,args.source,git(args.source,"rev-parse","HEAD"),control)
    history.baseline(b0,base)
    history.round(b1_result,base,b1_outcome,b1,True)
    development=Development(b1,b1_outcome,{b0["source"],b1["source"]})
    schedule=ROLES*getattr(args,"passes",1)
    dispatch=dispatch_for(root,args,len(schedule)*MAX_TASK_REQUESTS)
    role_notes={b1_result["role"]:[b1_result["role_note"]]} if "role_note" in b1_result else {}
    for role,notes in role_notes.items():
        write_lane_board(root,None,role,notes,self_check=self_check)
    elapsed_start=time.monotonic()
    elapsed_dispatch=0.0
    decisions=[]
    snapshots=[]
    if getattr(args,"mode","parallel")=="parallel":
        jobs=[prepare_task(index,role,control,root,development,rows,False,[b1_result],
                           checks,role_notes.get(role) if self_check else None,self_check=self_check)
              for index,role in enumerate(schedule,start=3)]
        replies=[]
        for offset in range(0,len(jobs),width):
            t0=time.monotonic()
            replies.extend(dispatch.wave(jobs[offset:offset+width]))
            elapsed_dispatch+=time.monotonic()-t0
        for job,result in zip(jobs,replies,strict=True):
            record,artifact=integrate(job,result,control,root,history,development,rows,checks,False,self_check=self_check)
            if "role_note" in record:
                role_notes.setdefault(job.role,[]).append(record["role_note"])
                write_lane_board(root,None,job.role,role_notes[job.role],self_check=self_check)
            decisions.append({k:record.get(k) for k in ("role","decision","assigned_parent","rank","detail","regressed","intercepted")})
            if artifact:
                snapshots.append((artifact,rank(development.outcome)))
    else:
        feedback=[b1_result]
        for offset in range(0,len(schedule),width):
            batch=schedule[offset:offset+width]
            jobs=[prepare_task(3+offset+i,role,control,root,development,rows,False,feedback,
                               checks,role_notes.get(role) if self_check else None,self_check=self_check)
                  for i,role in enumerate(batch)]
            t0=time.monotonic()
            replies=dispatch.wave(jobs)
            elapsed_dispatch+=time.monotonic()-t0
            feedback=[]
            for job,result in zip(jobs,replies,strict=True):
                record,artifact=integrate(job,result,control,root,history,development,rows,checks,False,self_check=self_check)
                feedback.append(record)
                if "role_note" in record:
                    role_notes.setdefault(job.role,[]).append(record["role_note"])
                    write_lane_board(root,None,job.role,role_notes[job.role],self_check=self_check)
                decisions.append({k:record.get(k) for k in ("role","decision","assigned_parent","rank","detail","regressed","intercepted")})
                if artifact:
                    snapshots.append((artifact,rank(development.outcome)))
    total_seconds=round(time.monotonic()-elapsed_start,2)
    idle=dispatch.all_idle()
    cap=read(ROOT/"benchmark/split-policy.json")["validation_candidate_cap"]
    envelope=frozen_handoff(b0,b1,snapshots,idle,cap)
    save(root/"handoff.json",envelope,once=True)
    valid_count=sum(1 for item in decisions if item["decision"] not in {"invalid","stopped_before_candidate"})
    accepted_count=sum(1 for item in decisions if item["decision"]=="accepted")
    regressed_count=sum(1 for item in decisions if item["decision"]=="regression")
    result={"arm":folder,"parallel":width,"self_check":self_check,"dispatch_seconds":round(elapsed_dispatch,2),
            "total_seconds":total_seconds,"requests":dispatch.used,"request_cap":dispatch.request_cap,
            "idle":idle,"valid_candidates":valid_count,"accepted_candidates":accepted_count,
            "candidate_rate":[valid_count,len(decisions)],
            "requests_per_acceptance":round(dispatch.used/accepted_count,2) if accepted_count else None,
            "protected_regressions":regressed_count,"decisions":decisions,
            "development_rank":development_rank(development.outcome),"handoff_sha256":envelope["sha256"]}
    if holdout is not None:
        result["holdout"]=score_holdout(read(root/"handoff.json"),holdout)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",required=True,type=Path)
    parser.add_argument("--out",required=True,type=Path)
    parser.add_argument("--server",required=True)
    parser.add_argument("--token-file",type=Path,required=True)
    parser.add_argument("--mask-root",required=True,action="append")
    parser.add_argument("--mode",choices=("parallel","self-check"),default="parallel",
                        help="Compare serial vs 3-parallel, or legacy flow vs pre-commit public self-check.")
    parser.add_argument("--passes",type=int,default=1,help="Number of passes over the compared roles per arm.")
    parser.add_argument("--holdout",type=Path,help="Optional unseen deck JSON scored only after each arm freezes.")
    parser.add_argument("--start-public",action="store_true")
    args=parser.parse_args()
    if args.passes<1:
        parser.error("--passes must be >= 1")
    if not args.start_public:
        parser.error("requires explicit --start-public for up to 64 model requests")
    holdout_rows=read(args.holdout) if args.holdout else None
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
    summary={"mode":args.mode,"passes":args.passes,"bootstrap":[],"arms":[]}
    prior={}
    for index in (1,2):
        prior,b1=candidate_task(index,dispatch,control,boot,history,development,rows,checks,True,prior,16-dispatch.used)
        summary["bootstrap"].append({"decision":prior["decision"],"requests":prior["task"]["requests"],
                                     "rank":rank(development.outcome),"detail":prior.get("detail")})
        print(json.dumps({"bootstrap":index,**summary["bootstrap"][-1]},ensure_ascii=False),flush=True)
        if b1:
            break
    if b1 is not None and dispatch.all_idle():
        configs=(((1,True,"public-width-1"),(3,True,"public-width-3")) if args.mode=="parallel"
                 else ((1,False,"public-no-self-check"),(1,True,"public-self-check")))
        for width,self_check,name in configs:
            measured=arm(args,b0,base,b1,prior,development.outcome,control,rows,checks,width,
                         self_check=self_check,name=name,holdout=holdout_rows)
            summary["arms"].append(measured)
            print(json.dumps(measured,ensure_ascii=False),flush=True)
    save(args.out/"comparison.json",summary,once=True)
    return 0 if summary["arms"] else 2


if __name__=="__main__":
    raise SystemExit(main())
