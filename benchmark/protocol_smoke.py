"""Exercise the data and freeze protocol with synthetic fixtures, without a chatbot or real exam."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path


POLICY = json.loads(Path(__file__).with_name("split-policy.json").read_text(encoding="utf-8"))
SPLITS = ("development", "validation", "test")
SINGLE_SKILLS = ("social", "life", "knowledge", "material", "math", "format", "writing", "clarify")
PAIR_SKILLS = ("reference", "revision", "constraints", "clarify", "combine", "rewrite")


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def synthetic(split):
    plan = POLICY[split]
    singles = [(f"{split}-s-{i}", 1, SINGLE_SKILLS[i % len(SINGLE_SKILLS)])
               for i in range(plan["single"])]
    pairs = [(f"{split}-p-{i}", 2 + i % 3 if i < plan["short_pairs"] else 5 + i % 3,
              PAIR_SKILLS[i % len(PAIR_SKILLS)]) for i in range(plan["pairs"])]
    # This length-only fixture exercises quotas and cross-split family ownership.
    return {"singles": singles, "pairs": pairs}


def check_decks(decks):
    claimed = set()
    for split, deck in decks.items():
        plan = POLICY[split]
        singles, pairs = deck["singles"], deck["pairs"]
        if len(singles) != plan["single"] or len(pairs) != plan["pairs"]:
            raise ValueError("quota")
        if any(length != 1 for _, length, _ in singles) or any(not 2 <= n <= 7 for _, n, _ in pairs):
            raise ValueError("turn range")
        if sum(n <= 4 for _, n, _ in pairs) != plan["short_pairs"]:
            raise ValueError("short-turn quota")
        for groups, skills in ((singles, SINGLE_SKILLS), (pairs, PAIR_SKILLS)):
            if Counter(skill for _, _, skill in groups) != {
                skill: len(groups) // len(skills) for skill in skills
            }:
                raise ValueError("skill quota")
        families = {family for family, _, _ in singles + pairs}
        if len(families) != len(singles) + len(pairs) or claimed & families:
            raise ValueError("overlapping scenario family")
        claimed.update(families)


class Handoff:
    """Toy phase gate. The real controller supplies verified idle and sealed source IDs."""

    def __init__(self, validation, test, b0, b1):
        self.validation_digest = digest(validation)
        self.test_digest = digest(test)
        self.b0, self.b1 = b0, b1
        self.shortlist = None
        self.final = None
        self.test_taken = False

    def freeze_shortlist(self, idle, public_rows):
        if not idle or self.shortlist is not None:
            raise ValueError("optimization has not ended or shortlist already frozen")
        ranked = sorted(public_rows, key=lambda r: (-r["pairs"], -r["single"], r["order"]))
        ids = dict.fromkeys(r["sha"] for r in ranked if r["eligible"] and r["sha"] != self.b1)
        self.shortlist = tuple(ids)[:POLICY["validation_candidate_cap"]]
        return self.shortlist

    def select(self, validation, results):
        if self.shortlist is None or self.final is not None or digest(validation) != self.validation_digest:
            raise ValueError("validation phase or frozen validation fingerprint")
        if results.keys() != {self.b1, *self.shortlist}:
            raise ValueError("unregistered candidate or missing validation result")
        baseline = results[self.b1]
        eligible = [
            (sha, score) for sha, score in results.items() if sha in self.shortlist
            and score["pairs"] - baseline["pairs"] >= POLICY["validation_min_pair_gain"]
            and score["single"] >= baseline["single"] and score["serious_regressions"] == 0
        ]
        order = lambda item: (-item[1]["pairs"], -item[1]["single"], item[1]["changed"], self.shortlist.index(item[0]))
        self.final = min(eligible, key=order)[0] if eligible else self.b1
        # This return goes only to the mock evaluator, not to an optimizer prompt.
        return self.final

    def open_test(self, test, sources):
        if self.final is None or self.test_taken or digest(test) != self.test_digest:
            raise ValueError("test phase or frozen test fingerprint")
        if sources != (self.b0, self.b1, self.final):
            raise ValueError("final evaluation source hash mismatch")
        self.test_taken = True
        return sources


def rejects(action, reason):
    try:
        action()
    except ValueError as error:
        assert reason in str(error), (reason, str(error))
    else:
        raise AssertionError(f"expected rejection: {reason}")


def demonstration_pairs():
    # Room choice changes with the confirmation. Paraphrases and distractors do not change it.
    cases = [
        ("确认用洄堂。", "定在洄堂。", "隔壁活动定在栖室。", "洄堂"),
        ("确认用楹屋。", "还是按楹屋那版。", "隔壁活动定在栖室。", "楹屋"),
    ]
    valid = {"洄堂", "楹屋"}

    def pair_pass(answers):
        return all(normal == paraphrase == distractor == ref
                   for (normal, paraphrase, distractor), (_, _, _, ref) in zip(answers, cases, strict=True))

    oracle = [(ref, ref, ref) for _, _, _, ref in cases]
    assert pair_pass(oracle)
    controls = {
        "last_question_only": [("洄堂",) * 3 for _ in cases],
        "latest_value": [(ref, ref, "栖室") for _, _, _, ref in cases],
        "always_asks": [("到底是哪间？",) * 3 for _ in cases],
        "lists_all_values": [("洄堂或楹屋",) * 3 for _ in cases],
    }
    assert all(not pair_pass(rows) for rows in controls.values())
    assert valid == {row[-1] for row in cases}
    return len(controls)


def main():
    if not __debug__:
        raise SystemExit("Run this rehearsal without Python -O")
    decks = {name: synthetic(name) for name in SPLITS}
    check_decks(decks)
    overlap = {**decks["test"], "singles": [decks["validation"]["singles"][0], *decks["test"]["singles"][1:]]}
    rejects(lambda: check_decks({**decks, "test": overlap}), "overlapping")
    assert POLICY["development"]["access"] == "optimizer"
    assert all(POLICY[name]["access"] == "evaluator" for name in ("validation", "test"))
    control_count = demonstration_pairs()

    b0, b1 = digest("mock-b0"), digest("mock-b1")
    a, b, c, d = (digest(name) for name in ("candidate-a", "candidate-b", "candidate-c", "candidate-d"))
    gate = Handoff(decks["validation"], decks["test"], b0, b1)
    public = [
        {"sha": sha, "pairs": pairs, "single": 18, "eligible": eligible, "order": order}
        for order, (sha, pairs, eligible) in enumerate(((a, 10, True), (a, 9, True),
                                                         (b, 8, True), (c, 7, True), (d, 6, True),
                                                         (digest("failed-regression"), 11, False)))
    ]
    rejects(lambda: gate.freeze_shortlist(False, public), "not ended")
    rejects(lambda: gate.select(decks["validation"], {}), "validation phase")
    rejects(lambda: gate.open_test(decks["test"], (b0, b1, a)), "test phase")
    assert gate.freeze_shortlist(True, public) == (a, b, c)
    rejects(lambda: gate.freeze_shortlist(True, public), "already frozen")
    results = {
        b1: {"pairs": 4, "single": 16, "serious_regressions": 0, "changed": 0},
        a: {"pairs": 10, "single": 18, "serious_regressions": 1, "changed": 30},
        b: {"pairs": 6, "single": 18, "serious_regressions": 0, "changed": 20},
        c: {"pairs": 5, "single": 18, "serious_regressions": 0, "changed": 20},
    }
    rejects(lambda: gate.select(overlap, results), "fingerprint")
    rejects(lambda: gate.select(decks["validation"], {**results, d: results[b]}), "unregistered")
    assert gate.select(decks["validation"], results) == b
    rejects(lambda: gate.open_test(decks["test"], (b0, b1, a)), "source hash")
    assert gate.open_test(decks["test"], (b0, b1, b)) == (b0, b1, b)
    rejects(lambda: gate.open_test(decks["test"], (b0, b1, b)), "test phase")
    no_gain = Handoff(decks["validation"], decks["test"], b0, b1)
    assert no_gain.freeze_shortlist(True, []) == ()
    assert no_gain.select(decks["validation"], {b1: results[b1]}) == b1
    print(json.dumps({
        "synthetic_deck_sizes": {name: len(deck["singles"]) + 2 * len(deck["pairs"])
                                 for name, deck in decks.items()},
        "skill_and_turn_quotas_verified": True, "cross_split_family_rejected": True,
        "shortcut_controls_rejected": control_count, "shortlist_distinct_candidates": 3,
        "synthetic_validation_gate": "passed", "one_shot_test_gate": "passed",
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
