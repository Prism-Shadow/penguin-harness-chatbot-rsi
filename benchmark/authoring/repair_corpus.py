"""Fill only underrepresented skills from completed author batches."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys

from assemble_corpus import gather, json_rows, POLICY, ROOT
from author_corpus import call_model, plan, prompt, PAIRS, SINGLES


def main():
    suffix=sys.argv[1] if len(sys.argv)>1 else "1"
    mode=sys.argv[2] if len(sys.argv)>2 else "all"
    decks,_=gather()
    jobs=[]
    for job in plan():
        split,kind,skills,rounds=job
        if mode!="all" and mode!=kind:
            continue
        tag=f"{kind}-{'-'.join(skills)}"
        root=ROOT/split
        if not (root/(tag+".txt")).exists():
            continue
        rows=decks[split]
        ready=set(row["domain"] for row in rows if row["kind"]==kind and row["skill"] in skills)
        if kind=="single":
            limits=Counter(r["skill"] for r in rows if r["kind"]=="single")
            missing={k:POLICY[split]["single"]//len(SINGLES)-limits[k] for k in skills}
            need={k:n+2 for k,n in missing.items() if n>0}
            if not need:
                continue
            text=prompt(job)+f"""\n补题任务覆盖且仅覆盖 {need}；这条配额覆盖前文原始数量。避开已经使用的情境 {sorted(ready)}。手机号和个人身份号码不要出现。澄清的 reference 和 alternate 用一句自然问句准确问一个缺失槽位。数学只把错误结论的值放 incompatible，reference 可以简答。知识题只给核心事实，不完整复制题干。"""
        else:
            skill=skills[0]
            short=sum(r["kind"]=="pair" and r["skill"]==skill and r["variant"]=="a" and r["turns"]<=4 for r in rows)
            total=sum(r["kind"]=="pair" and r["skill"]==skill and r["variant"]=="a" for r in rows)
            expected_short=(8 if list(PAIRS).index(skill)<3 else 7) if split=="development" else 3
            expected_long=POLICY[split]["pairs"]//len(PAIRS)-expected_short
            needed_short=max(0,expected_short-short)
            needed_long=max(0,expected_long-(total-short))
            if not (needed_short or needed_long):
                continue
            new_turns=tuple(2+j%3 for j in range(needed_short+int(needed_short>0)))+tuple(5+j%2 for j in range(needed_long+int(needed_long>0)))
            text=prompt((split,kind,skills,new_turns))+f"""\n补题时避开已经采用的情境名 {sorted(ready)}，保持不同场景。兜底不能答对任何一道，另一侧的答案必须因信息改变而不合格。尤其是澄清题只问确切缺项，正答不先列两套价格；计算的 incompatible 只列真正错误的最终值。若是改稿，改变条件在答复中必须能客观核对。"""
        jobs.append((job,text))
    print(f"补题批次 {len(jobs)}",flush=True)
    with ThreadPoolExecutor(max_workers=6) as pool:
        for result in [pool.submit(call_model,j,t,".extra-"+suffix) for j,t in jobs]:
            try:
                result.result()
            except Exception as error:
                print(type(error).__name__,str(error),flush=True)


if __name__=="__main__":
    main()
