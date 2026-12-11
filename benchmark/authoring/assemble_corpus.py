"""Validate independent author drafts and build benchmark splits under the evaluator account."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sys

from author_corpus import ROOT, PAIRS, SINGLES, plan

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "benchmark"))
from rule_score import norm, key, grade, read, write, digest
from metrics import score, judge_packet, judge_summary

POLICY=read(REPO/"benchmark/split-policy.json")
SPLITS=("development","validation","test")
OPEN=frozenset({"social","life","writing","rewrite"})


def json_rows(path):
    if not path.is_file():
        return []
    body=path.read_text(encoding="utf-8-sig").strip()
    core=body.lstrip("\ufeff").removeprefix("```jsonl").removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        data=json.loads(core)
        if isinstance(data,list):
            return [x for x in data if isinstance(x,dict)]
        if isinstance(data,dict):
            return [data]
    except json.JSONDecodeError:
        pass
    parsed=[]
    for line in core.splitlines():
        line=line.strip().rstrip(",")
        try:
            row=json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row,dict):
            parsed.append(row)
    return parsed


def check_text(value, name):
    if not isinstance(value,str) or not key(value):
        raise ValueError(f"missing {name}")
    return value


def label_check(label, action, judge_only=False):
    if label["action"]!=action:
        raise ValueError("wrong action")
    for name in ("reference","alternate","hard_negative","rubric"):
        check_text(label[name],name)
    if judge_only:
        return
    must=label["must"]
    if (not isinstance(must,list) or not must or
        not all(isinstance(group,list) and group and all(len(key(check_text(x,"alias")))>=2
                    or key(x).isdigit() or action=="exact" for x in group)
                for group in must)):
        raise ValueError("must must use nonempty phrase groups")
    incompatible=label["incompatible"]
    if not isinstance(incompatible,list):
        raise ValueError("incompatible must be a list")
    for forbidden in incompatible:
        check_text(forbidden,"incompatible")


def build_case(row, split, kind, variant, count, history, label):
    skill=row["skill"]
    family=f"{split}-{kind}-{skill}-{count:03}"
    turns=1+len(history)//2
    return {"id":family+("-"+variant if kind=="pair" else ""), "family_id":family,
            "pair_id":family if kind=="pair" else None,"variant":variant,
            "split":split,"kind":kind,"skill":skill,"domain":row["domain"],"turns":turns,
            "prompt":row["prompt"],"history":history,"metric":"open" if skill in OPEN else "objective",
            "label":label}


def check_replies(records):
    for i,case in enumerate(records):
        label=case["label"]
        reference, alt=label["reference"],label["alternate"]
        for name,value in (("reference",reference),("alternate",alt)):
            hit,reason=grade(case,value)
            if not hit:
                raise ValueError(f"{case['variant']} {name} rejected: {reason}")
        bad=[("hard_negative",label["hard_negative"]),("echo",case["prompt"]),
             ("generic","我先确认一下。你能多说一点吗？")]
        if len(records)==2:
            opposite=records[1-i]["label"]
            bad.append(("swapped",opposite["reference"]))
            if label["action"]=="answer" and opposite["action"]=="answer":
                bad.append(("both",reference.rstrip("。")+"；另一个答案是"+opposite["reference"]))
            if label["action"]=="ask":
                bad.append(("guess_then_ask",opposite["reference"]+"。"+reference))
        for name,answer in bad:
            if grade(case,answer)[0]:
                raise ValueError(f"{case['variant']} {name} was accepted")


def expand(row,split,kind,count):
    for k in ("prompt","domain","skill"):
        check_text(row[k],k)
    if kind=="single":
        skill=row["skill"]
        action="write" if skill in OPEN else {"clarify":"ask","format":"exact"}.get(skill,"answer")
        label={**row["label"],"action":action}
        if action=="exact":
            label["alternate"]=label["reference"]
        label_check(label,action,judge_only=skill in OPEN)
        if re.search(r"(?<!\d)1[3-9]\d{9}(?!\d)",row["prompt"]):
            raise ValueError("personal phone number pattern")
        records=[build_case(row,split,kind,"single",count,[],label)]
    else:
        h=row["history_a"]
        if not isinstance(h,list) or len(h)%2 or not 2<=len(h)<=12:
            raise ValueError("wrong alternating history length")
        for line in h:
            check_text(line,"history")
        index=row["change_index"]
        if type(index) is not int or not 0<=index<len(h) or index%2:
            raise ValueError("change_index must select one earlier user utterance")
        replacement=check_text(row["history_b_change"],"the one changed user utterance")
        if key(h[index])==key(replacement):
            raise ValueError("A/B change is identical")
        b=h.copy()
        b[index]=replacement
        la,lb=row["a"],row["b"]
        main="write" if row["skill"]=="rewrite" else "answer"
        label_check(la,main)
        label_check(lb,"ask" if row["skill"]=="clarify" else main)
        if lb["action"]=="ask":
            lb={**lb,"incompatible":sorted(set(lb["incompatible"]).union(x for part in la["must"] for x in part))}
        records=[build_case(row,split,kind,"a",count,h,la),build_case(row,split,kind,"b",count,b,lb)]
    if kind=="single" and skill in OPEN:
        try:
            label_check(label,action)
            check_replies(records)
        except (TypeError,KeyError,ValueError):
            # A comparison rubric is usable without a reliable list of closed-class keywords.
            records[0]["metric"]="judge_only"
            records[0]["label"]={**label,"must":[],"incompatible":[]}
    else:
        check_replies(records)
    return records


def gather():
    decks,info={},{}
    previous_prompt={}
    private_log={}
    source_map={}
    for split in SPLITS:
        decks[split]=[]
        private_log[split]=[]
        counts=Counter()
        unique=set()
        details=Counter()
        seen_domains=set()
        for job in (j for j in plan() if j[0]==split):
            _, kind, skills, expected_turns=job
            tag=f"{kind}-{'-'.join(skills)}"
            source=ROOT/split
            drafts=json_rows(source/(tag+".txt"))
            adjusted=read(source/(tag+".replace.json")) if (source/(tag+".replace.json")).exists() else {}
            # Fixed repairs replace one original draft by stable index. More examples may be added separately.
            drafts=[adjusted.get(str(i),row) for i,row in enumerate(drafts,1)]
            for extra in sorted(source.glob(tag+".extra*.txt")):
                if not extra.name.endswith(".prompt.txt"):
                    drafts.extend(json_rows(extra))
            approved_path=source/(tag+".approved.json")
            approved=read(approved_path) if approved_path.is_file() else {}
            drafts=[approved.get(key(row.get("prompt","")),row) for row in drafts]
            limits=POLICY[split]
            accepted,errors=[],[]
            for index,row in enumerate(drafts,1):
                skill=row.get("skill")
                if skill not in skills:
                    errors.append((index,"unknown skill"))
                    continue
                try:
                    records=expand(row,split,kind,1+counts[(kind,skill)])
                    turns=records[0]["turns"]
                    cluster="single" if kind=="single" else "short" if turns<=4 else "long"
                    desired = limits["single"]//len(SINGLES) if kind=="single" else (
                        (8 if list(PAIRS).index(skill)<3 else 7) if split=="development" else 3
                    )
                    if cluster=="long":
                        desired=limits["pairs"]//len(PAIRS)-desired
                except (TypeError,KeyError,ValueError) as error:
                    errors.append((index,str(error)))
                    continue
                if counts[(skill,cluster)]>=desired:
                    continue
                prompt_key=key(row["prompt"])
                domain_key=key(row["domain"])
                if prompt_key in unique or ((len(prompt_key)>=8) and prompt_key in previous_prompt):
                    errors.append((index,"same final question as another family"))
                    continue
                if domain_key in seen_domains:
                    errors.append((index,"duplicate scenario tag"))
                    continue
                stable=(skill,cluster)
                counts[stable]+=1
                counts[(kind,skill)]+=1
                unique.add(prompt_key)
                previous_prompt[prompt_key]=split
                seen_domains.add(domain_key)
                accepted.extend(records)
                source_map[records[0]["family_id"]]={"split":split,"kind":kind,"tag":tag,"raw":row,
                                                        "turns":records[0]["turns"]}
            decks[split].extend(accepted)
            details["unusable_drafts"]+=len(errors)
            private_log[split].append({"tag":tag,"drafts":len(drafts),"accepted_rows":len(accepted),
                                       "errors":errors})
        info[split]={"counts":dict((f"{a}/{b}",n) for (a,b),n in counts.items() if a in {"single","pair"}),
                     "rows":len(decks[split]),"short_pairs":sum(r["variant"]=="a" and r["turns"]<=4 for r in decks[split]),
                     "rejections":dict(details)}
    write(ROOT/"quality-log.json",private_log)
    write(ROOT/"source-map.json",source_map)
    print(json.dumps(info,ensure_ascii=False))
    return decks,info


if __name__=="__main__":
    gather()
