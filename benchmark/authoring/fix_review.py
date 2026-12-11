"""Request focused fixes for issues found in label-blind independent review."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys

from assemble_corpus import ROOT, SPLITS, gather, json_rows, expand, check_replies
from author_corpus import call_model
from publish_corpus import review_summary
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"benchmark"))
from rule_score import key,read,write

def main():
    decks,_=gather()
    source=read(ROOT/"source-map.json")
    for split,rows in decks.items():
        review_summary(split,rows)
    jobs=[]
    for split in SPLITS:
        details=read(ROOT/split/"review-disputes.json")
        payload=[]
        for dispute in details:
            review=dispute["review"]
            if not review["issue"]:
                continue
            family=review["id"]
            if family not in source:
                continue
            data=source[family]
            payload.append({"id":family,"turns":data["turns"],"issue":review["issue"],
                            "item":data["raw"]})
        if not payload:
            continue
        job=(split,"review",("fix",),())
        prompt="""修复独立审题发现的歧义。只输出 JSONL，逐条对象 {"id":"原编号","item":{完整修订后的 item}}。场景、能力、轮数保持。若助手前一句向另一侧透露前者专属事实，将该句改成自然中性的承接；若后续用户话在另一侧不合理，轻微调整共享句以适配两边。知识题要让问题明确只问唯一事实。对 A/B 保持同一个末问、只换一条前文用户话，保住原题测的能力。标签要同样完整。不要用工具。"""
        jobs.append((job,prompt+"\n"+json.dumps(payload,ensure_ascii=False)))
    if "--apply" not in sys.argv:
        with ThreadPoolExecutor(max_workers=3) as pool:
            for result in [pool.submit(call_model,job,data) for job,data in jobs]:
                result.result()
        return
    for split in SPLITS:
        for row in json_rows(ROOT/split/"review-fix.txt"):
            ref=source.get(row.get("id"))
            if not ref or "item" not in row:
                continue
            revised=row["item"]
            try:
                case=expand(revised,split,ref["kind"],1)
                if revised["skill"]!=ref["raw"]["skill"] or case[0]["turns"]!=ref["turns"]:
                    raise ValueError("changed scope")
            except (TypeError,KeyError,ValueError) as error:
                print(split,row["id"],"needs manual check",str(error))
                continue
            dest=ROOT/split/(ref["tag"]+".approved.json")
            existing=read(dest) if dest.exists() else {}
            existing[key(ref["raw"]["prompt"])]=revised
            write(dest,existing)
            print(split,row["id"],"revised and passed fixtures")

if __name__=="__main__":
    main()
