"""Freeze corpus bytes inside evaluator storage and export only public development data."""
from collections import Counter
from itertools import combinations
import json
import os
from pathlib import Path
import sys

from assemble_corpus import gather, json_rows, ROOT, REPO, POLICY, SPLITS, SINGLES, PAIRS, digest, key, read, write
from metrics import judge_packet, judge_summary, score
from rule_score import grade


def validate_counts(split, rows):
    plan=POLICY[split]
    single=[r for r in rows if r["kind"]=="single"]
    a=[r for r in rows if r["variant"]=="a"]
    assert len(single)==plan["single"], (split,"single",len(single))
    assert len(a)==plan["pairs"], (split,"pairs",len(a))
    assert sum(r["turns"]<=4 for r in a)==plan["short_pairs"], (split,"short pairs")
    assert Counter(r["skill"] for r in single)=={skill:plan["single"]//len(SINGLES) for skill in SINGLES}
    assert Counter(r["skill"] for r in a)=={skill:plan["pairs"]//len(PAIRS) for skill in PAIRS}
    assert len({r["id"] for r in rows})==len(rows)


def tokens(text):
    text=key(text)
    return {text[i:i+3] for i in range(len(text)-2)}


def near_audit(decks):
    measures={}
    for a,b in combinations(decks,2):
        def user_inputs(split):
            return [(r["id"],key(" ".join(r["history"][::2]+[r["prompt"]])))
                    for r in decks[split] if r["variant"] in {"a","single"}]
        x,y=user_inputs(a),user_inputs(b)
        xa,ya={t for _,t in x},{t for _,t in y}
        top=sorted(((len(lt & rt)/max(1,len(lt|rt)),li,ri)
                    for li,lv in x for ri,rv in y if (lt:=tokens(lv)) and (rt:=tokens(rv))),reverse=True)[:8]
        if xa & ya:
            raise ValueError(f"Duplicate full user input across {a} / {b}")
        write(ROOT/f"similarity-{a}-{b}.json", top)
        measures[f"{a}/{b}"]={"profiles_compared":len(x)*len(y),"exact_user_input_overlap":len(xa&ya),
                              "largest_trigram_jaccard":round(top[0][0],4)}
    return measures


def add_probes(split, rows):
    probe_file=ROOT/split/"review-perturb.txt"
    by_id={r["id"]:r for r in rows if r["variant"]=="a"}
    probes=[]
    for row in json_rows(probe_file):
        base=by_id.get(row.get("id"))
        if base is None:
            continue
        paraphrase=row.get("paraphrase")
        distractor=row.get("distractor")
        if not (isinstance(paraphrase,str) and isinstance(distractor,str) and key(paraphrase)
                and key(distractor) and key(paraphrase)!=key(base["prompt"])):
            continue
        for variant in ("paraphrase","distractor"):
            probe={**base,"id":base["id"]+"-"+variant,"variant":variant,"kind":"probe",
                   "pair_id":None,"source_id":base["id"]}
            if variant=="paraphrase":
                probe["prompt"]=paraphrase
            else:
                history=base["history"].copy()
                history[-2]=history[-2]+" "+distractor
                probe["history"]=history
            if grade(probe,base["label"]["reference"])[0]:
                probes.append(probe)
    return probes


def review_summary(split, rows):
    main={r["id"]:r for r in rows}
    counts=Counter()
    disputes=[]
    for r in json_rows(ROOT/split/"review-knowledge.txt"):
        if r.get("id") not in main or main[r["id"]]["skill"]!="knowledge":
            continue
        counts["knowledge_reviewed"]+=1
        pred=main[r["id"]]
        status,reason=grade(pred,r["answer"])
        if r.get("issue") or not status:
            disputes.append({"case":pred, "review":r, "reason":reason})
        if r.get("issue"):
            counts["knowledge_issues_flagged"]+=1
    for path in sorted((ROOT/split).glob("review-pairs-*.txt")):
        for r in json_rows(path):
            family=r["id"]
            group=[main.get(family+v) for v in ("-a","-b")]
            if not all(group):
                continue
            counts["pairs_reviewed"]+=1
            if r.get("issue"):
                counts["pair_issues_flagged"]+=1
                disputes.append({"cases":group,"review":r})
    write(ROOT/split/"review-disputes.json",disputes)
    rechecked = json_rows(ROOT/split/"review-finalcheck.txt")
    flagged = {item["review"]["id"] for item in disputes if item["review"].get("issue")}
    resolved = {item["id"] for item in rechecked if not item.get("issue")}
    counts["repaired_and_rechecked"] = len(flagged & resolved)
    counts["unresolved_review_flags"] = len(flagged - resolved)
    return dict(counts)


def freeze_write(path, value):
    new=json.dumps(value,ensure_ascii=False,indent=2)+"\n"
    if path.is_file():
        if path.read_text(encoding="utf-8")!=new:
            raise ValueError(f"Refusing to change already frozen {path.name}")
    else:
        path.write_text(new,encoding="utf-8")
    return digest(path)


def main():
    decks,info=gather()
    review={k:review_summary(k,v) for k,v in decks.items()}
    print(json.dumps({"review":review},ensure_ascii=False))
    if "--release" not in sys.argv:
        return
    for split,rows in decks.items():
        validate_counts(split,rows)
        if review[split].get("knowledge_reviewed",0)!=POLICY[split]["single"]//len(SINGLES):
            raise ValueError(f"{split} expects a blind review of all first-turn knowledge cases")
        if review[split].get("unresolved_review_flags",0):
            raise ValueError(f"{split} still has unresolved blind review flags")
    cross=near_audit(decks)
    public=REPO/"benchmark"
    locked=ROOT/"sealed-release"
    locked.mkdir(exist_ok=True, mode=0o700)
    manifests={}
    for split,rows in decks.items():
        for row in rows:
            if row["metric"]!="judge_only":
                assert grade(row,row["label"]["reference"])[0]
                assert grade(row,row["label"]["alternate"])[0]
        probes=add_probes(split,rows)
        if Counter(p["variant"] for p in probes) != {"paraphrase":6,"distractor":6}:
            raise ValueError(f"{split} is missing targeted robustness probes")
        dest=public/"development.json" if split=="development" else locked/(split+".json")
        companion=public/"development-robustness.json" if split=="development" else locked/(split+"-robustness.json")
        deck_sha=freeze_write(dest,rows)
        probe_sha=freeze_write(companion,probes)
        if split!="development":
            dest.chmod(0o600)
            companion.chmod(0o600)
        manifests[split]={
            "rows":len(rows),"single":sum(r["kind"]=="single" for r in rows),
            "strict_pairs":sum(r["variant"]=="a" for r in rows),
            "by_turns":dict(sorted(Counter(r["turns"] for r in rows).items())),
            "single_by_skill":dict(Counter(r["skill"] for r in rows if r["kind"]=="single")),
            "pairs_by_skill":dict(Counter(r["skill"] for r in rows if r["variant"]=="a")),
            "metrics":dict(Counter(r["metric"] for r in rows)),
            "robustness":dict(Counter(r["variant"] for r in probes)),
            "dataset_sha256":deck_sha,"robustness_sha256":probe_sha,
            "quality_review":review[split],
        }
    manifest={"dataset_version":"corpus-v1","language":"zh-CN","authorship":"Penguin Go Gemini Argon, original synthetic dialogue",
              "decks":manifests,"cross_split_checks":cross,
              "files_sha256":{name:digest(public/name) for name in (
                "rule_score.py","metrics.py","judge-rubric.md","split-policy.json")},
              "model_run_performed":False}
    freeze_write(public/"corpus-manifest.json",manifest)
    print(json.dumps(manifests,ensure_ascii=False))


if __name__=="__main__":
    main()
