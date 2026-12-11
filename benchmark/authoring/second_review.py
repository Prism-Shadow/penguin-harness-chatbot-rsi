"""Independent second check of repaired dialogues; no author labels are sent."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

from assemble_corpus import ROOT,SPLITS,gather
from author_corpus import call_model
from publish_corpus import review_summary

def main():
    decks,_=gather()
    jobs=[]
    for split,rows in decks.items():
        review_summary(split,rows)
        repaired=[]
        details=json.loads((ROOT/split/"review-disputes.json").read_text(encoding="utf8"))
        for entry in details:
            flag=entry["review"]
            if not flag["issue"]:
                continue
            group=[r for r in rows if r["id"]==flag["id"] or r["pair_id"]==flag["id"]]
            repaired.append({"id":flag["id"],"dialogues":[{key:r[key] for key in ("prompt","history")} for r in group]})
        prompt="""请独立复核下面经过修订的成对中文开发/验收题。每组只有一条用户历史不同，末问相同；知识单题只有一个输入。没有提供金标，逐组独立作答。只有确有唯一结论不明确、历史助手把另一侧事实说成已确认事实、或上下文别扭到会改变正确作答时才填 issue，其他写空字符串。只返回 JSONL，字段为 id, answer, issue。不用工具。"""
        if repaired:
            jobs.append(((split,"review",("finalcheck",),()),prompt+"\n"+json.dumps(repaired,ensure_ascii=False)))
    with ThreadPoolExecutor(max_workers=3) as pool:
        for result in [pool.submit(call_model,j,p) for j,p in jobs]:
            result.result()

if __name__=="__main__":
    main()
