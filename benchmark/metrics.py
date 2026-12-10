"""Structured Chinese dialogue scores and anonymous, order-swapped reference judging."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import secrets

from rule_score import grade_detail, read, write


def score(rows, replies):
    if len(rows) != len(replies):
        raise ValueError("One reply per dialogue is required")
    report = {
        "single": {},
        "multi": {},
        "robustness": {},
        "by_skill": {},
        "by_turns": {},
        "by_family": {},
        "by_pillar": {},
        "health": {
            "abstain": {"count": 0, "total": 0},
            "over_clarify": {"count": 0, "total": 0},
            "fact_error": {"count": 0, "total": 0},
        },
        "total_passed": {"passed": 0, "total": 0},
        "keypoints": {"passed": 0, "total": 0},
    }
    trial = []
    pairs = defaultdict(list)

    def add(group, name, passed):
        counts = group.setdefault(str(name), {"passed": 0, "total": 0})
        counts["passed"] += passed
        counts["total"] += 1

    for row, reply in zip(rows, replies, strict=True):
        detail = grade_detail(row, reply)
        passed, reason = detail["pass"], detail["reason"]
        kp_hits, kp_total = detail["keypoint_hits"], detail["keypoint_total"]
        trial.append({"id": row["id"], "pass": passed, "reason": reason,
                      "keypoint_hits": kp_hits, "keypoint_total": kp_total})
        if row["kind"] == "probe":
            add(report["robustness"], row["variant"], passed)
            continue
        report["total_passed"]["passed"] += int(passed)
        report["total_passed"]["total"] += 1
        report["keypoints"]["passed"] += kp_hits
        report["keypoints"]["total"] += kp_total
        for key_name, reasons in (
            ("abstain", {"fallback_or_echo", "empty_or_excessive"}),
            ("over_clarify", {"should_answer_directly", "robotic_or_verbose"}),
            ("fact_error", {"conflicting_claim", "guesses_before_clarifying", "wrong_format_or_value"}),
        ):
            report["health"][key_name]["total"] += 1
            if reason in reasons:
                report["health"][key_name]["count"] += 1
        family_id = row.get("family_id") or row.get("pair_id") or row["id"]
        add(report["by_family"], family_id, passed)
        if row["kind"] == "single":
            add(report["single"], "content_proxy" if row["metric"] in {"open", "judge_only"} else "objective", passed)
            pillar = "everyday" if row["skill"] in {"social", "life", "writing"} else "knowledge_task"
            add(report["by_pillar"], pillar, passed)
        else:
            add(report["multi"], "item", passed)
            add(report["by_pillar"], "multi_turn", passed)
            pairs[row["pair_id"]].append((row, passed))
        add(report["by_skill"], row["kind"] + "/" + row["skill"], passed)
        add(report["by_turns"], row["turns"], passed)

    report["pair_by_skill"] = {}
    for records in pairs.values():
        if len(records) != 2 or {r["variant"] for r, _ in records} != {"a", "b"}:
            raise ValueError("Each counterfactual pair needs its two sides and no probes")
        passed = all(ok for _, ok in records)
        any_passed = any(ok for _, ok in records)
        add(report["multi"], "strict_pair", passed)
        add(report["multi"], "partial_pair", any_passed)
        add(report["pair_by_skill"], records[0][0]["skill"], passed)
    return {"stats": report, "rows": trial}


def judge_packet(rows, replies):
    if len(rows) != len(replies):
        raise ValueError("One reply per dialogue is required")
    items, private_key = [], {}
    for row, reply in zip(rows, replies, strict=True):
        if row["metric"] not in {"open", "judge_only"} or row["kind"] == "probe":
            continue
        tag = hashlib.sha256((row["id"] + "\n" + row["prompt"]).encode()).hexdigest()[:14]
        if tag in private_key:
            raise ValueError("Duplicate opaque judge ID")
        first_on_left = bool(secrets.randbits(1))
        target = row["label"]["reference"]
        a, b = (reply, target) if first_on_left else (target, reply)
        common = {"history": row["history"], "prompt": row["prompt"], "rubric": row["label"]["rubric"]}
        items.extend([{"judge_id": tag+"0", "A": a, "B": b, **common},
                      {"judge_id": tag+"1", "A": b, "B": a, **common}])
        private_key[tag] = "A" if first_on_left else "B"
    return items, private_key


def judge_summary(votes, private_key):
    expected = {tag+suffix for tag in private_key for suffix in ("0", "1")}
    if votes.keys() - expected:
        raise ValueError("Judge returned an unregistered answer ID")
    if any(value not in ("A", "B", "tie") for value in votes.values()):
        raise ValueError("Judgment must be A, B or tie")
    counts = Counter({"win": 0, "tie": 0, "loss": 0, "disagreement": 0, "missing": 0})
    for tag, first in private_key.items():
        second = "B" if first == "A" else "A"
        outcomes = []
        for suffix, side in (("0", first), ("1", second)):
            vote = votes.get(tag+suffix)
            outcomes.append("missing" if vote is None else "tie" if vote == "tie"
                            else "win" if vote == side else "loss")
        if "missing" in outcomes:
            counts["missing"] += 1
        else:
            counts[outcomes[0] if outcomes[0] == outcomes[1] else "disagreement"] += 1
    decided = counts["win"] + counts["tie"] + counts["loss"]
    return {**counts, "decided": decided, "total": len(private_key),
            "win_rate_ties_half": (counts["win"] + counts["tie"]/2)/decided if decided else None}


def load_votes(paths):
    merged = {}
    for path in paths:
        text = path.read_text(encoding="utf-8-sig").strip()
        if text.startswith("```"):
            text = "\n".join(text.splitlines()[1:-1])
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = [json.loads(line) for line in text.splitlines() if line.strip()]
        if isinstance(data, dict) and "judge_id" in data:
            data = [data]
        entries = data.items() if isinstance(data, dict) else ((row["judge_id"], row["winner"]) for row in data)
        for identifier, winner in entries:
            if identifier in merged:
                raise ValueError(f"Duplicate judge vote: {identifier}")
            merged[identifier] = winner
    return merged


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(dest="action", required=True)
    for name, fields in {
        "inputs": ("deck", "out"),
        "score": ("deck", "answers", "out"),
        "judge-packet": ("deck", "answers", "out", "swap_out", "private_key"),
        "judge-score": ("private_key", "out"),
    }.items():
        sub = cmds.add_parser(name)
        for field in fields:
            sub.add_argument(field, type=Path)
        if name == "judge-score":
            sub.add_argument("votes", type=Path, nargs="+")
    args = parser.parse_args()
    if args.action == "judge-score":
        result = judge_summary(load_votes(args.votes), read(args.private_key))
    else:
        rows = read(args.deck)
        if args.action == "inputs":
            result = [row["history"]+[row["prompt"]] for row in rows]
        elif args.action == "score":
            result = score(rows, read(args.answers))
        else:
            packet, private = judge_packet(rows, read(args.answers))
            result = packet[::2]
            write(args.swap_out, packet[1::2])
            write(args.private_key, private)
    write(args.out, result)


if __name__ == "__main__":
    main()
