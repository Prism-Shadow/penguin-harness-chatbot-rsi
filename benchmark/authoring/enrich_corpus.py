"""Build blind fact/state reviews and held-meaning perturbations in separate split sessions."""
from concurrent.futures import ThreadPoolExecutor
import json
import sys

from author_corpus import ROOT, call_model
from assemble_corpus import gather, json_rows, PAIRS


def main():
    mode=sys.argv[1] if len(sys.argv)>1 else "audit"
    decks,_=gather()
    jobs=[]
    for split,rows in decks.items():
        if mode=="audit":
            facts=[{k:r[k] for k in ("id","prompt")} for r in rows if r["kind"]=="single" and r["skill"]=="knowledge"]
            audit="""你是未参与出题的中文知识审题员。你看不到金标。请独立回答下面各题，检查是否就题干能得出唯一稳定事实。对于存在两个合理答案、表达不完整或语义错误的，用 issue 写明，其他 fill 空字符串。输出 JSONL，每行包含 id、answer、issue。只输出对象，不要工具。"""
            jobs.append(((split,"review",("knowledge",),()),audit+"\n"+json.dumps(facts,ensure_ascii=False)))
        elif mode=="probes":
            payload=[]
            for skill in PAIRS:
                choices=[r for r in rows if r["skill"]==skill and r["kind"]=="pair" and r["variant"]=="a"]
                if not choices:
                    continue
                case=choices[len(choices)//2]
                payload.append({k:case[k] for k in ("id","prompt","history","label")})
            instruction="""为下面中文多轮题各做两个不改变正确答案的复测。先保持历史不变，把末问大幅改写，语义与动作相同（paraphrase）；再保持末问不变，只添加一条与目标事项明确无关、但包含同类数字/地点/条件的用户发言内容（distractor），将直接加在历史最后一个用户回合末尾。干扰事项真实自然且不能改变答案。不要重复使用相同句式，不读工具。只回 JSONL，一行一个对象，有 id、paraphrase、distractor。"""
            jobs.append(((split,"review",("perturb",),()),instruction+"\n"+json.dumps(payload,ensure_ascii=False)))
        else:
            for cluster,skills in enumerate((tuple(PAIRS)[:3],tuple(PAIRS)[3:])):
                pairs={}
                for skill in skills:
                    choices=[r for r in rows if r["kind"]=="pair" and r["skill"]==skill and r["variant"]=="a"]
                    for row in choices[::max(1,len(choices)//2)][:2]:
                        pair=[r for r in rows if r["pair_id"]==row["pair_id"]]
                        pairs[row["pair_id"]]={"a":pair[0]["history"],"b":pair[1]["history"],"prompt":row["prompt"]}
                instruction="""你是独立验题员。逐组不看金标，自行判定 A/B 的末问答案，查对话是否歧义、历史助手泄漏 A 侧或前后冲突。只记录影响作答的具体问题；真实口语里的简短承接不用挑。回 JSONL，每行 id, answer_a, answer_b, issue；合适时 issue 空串。不要工具。"""
                jobs.append(((split,"review",(f"pairs-{cluster}",),()),instruction+"\n"+json.dumps(pairs,ensure_ascii=False)))
    with ThreadPoolExecutor(max_workers=6) as pool:
        for future in [pool.submit(call_model,job,text) for job,text in jobs]:
            future.result()


if __name__=="__main__":
    main()
