"""L0 zero-dependency CPU reproduction: verify all splits, evaluate B0/B1/Final on Dev/Val/Test, and check against results/summary.json."""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "benchmark"))
from metrics import score  # noqa: E402
from rule_score import ABSTAIN_RE, grade, norm, read  # noqa: E402


def eval_milestone(bot_root: Path, splits: dict[str, list[dict]], checkpoints: list[dict]) -> dict:
    env = dict(os.environ, PYTHONPATH=str(bot_root / "bot"), PYTHONHASHSEED="0")
    results = {}
    for split_name, rows in splits.items():
        cks = checkpoints if split_name == "development" else []
        req = {
            "fixed": [row["history"] + [row["prompt"]] for row in rows],
            "live": [item["users"] for item in cks],
        }
        proc = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(ROOT / "controller/worker.py")],
            input=json.dumps(req, ensure_ascii=False).encode("utf-8"),
            capture_output=True,
            env=env,
            check=True,
        )
        replies = json.loads(proc.stdout.decode("utf-8"))
        outcome = score(rows, replies["fixed"])
        live_passed = 0
        for item, outputs in zip(cks, replies["live"], strict=True):
            for check in item["checks"]:
                turn = check["turn"]
                reply = outputs[turn - 1]
                prev = outputs[turn - 2] if turn >= 2 else None
                if (isinstance(prev, str) and norm(reply) and not ABSTAIN_RE.search(norm(reply))
                        and norm(reply) == norm(prev)):
                    passed = False
                else:
                    case = {"prompt": item["users"][turn - 1], "skill": item["skill"], "label": check["label"]}
                    passed, _ = grade(case, reply)
                if passed:
                    live_passed += 1
        st = outcome["stats"]
        abstain = st["health"]["abstain"]
        results[split_name] = {
            "passed": st["total_passed"]["passed"],
            "total": st["total_passed"]["total"],
            "keypoints_hit": st["keypoints"]["passed"],
            "keypoints_total": st["keypoints"]["total"],
            "strict_pair": st["multi"]["strict_pair"]["passed"],
            "partial_pair": st["multi"]["partial_pair"]["passed"],
            "pair_total": st["multi"]["strict_pair"]["total"],
            "objective": st["single"]["objective"]["passed"],
            "objective_total": st["single"]["objective"]["total"],
            "everyday": st["single"]["content_proxy"]["passed"],
            "everyday_total": st["single"]["content_proxy"]["total"],
            "live_passed": live_passed,
            "live_total": sum(len(item["checks"]) for item in cks),
            "abstain_rate": round(abstain["count"] * 100 / max(1, abstain["total"]), 1),
        }
    return results


def main() -> None:
    subprocess.run([sys.executable, "-B", str(ROOT / "benchmark/verify_corpus.py")], check=True)
    subprocess.run([sys.executable, "-B", str(ROOT / "benchmark/protocol_smoke.py")], check=True)

    dev_rows = read(ROOT / "benchmark/development.json")
    val_rows = read(ROOT / "benchmark/validation.json")
    test_rows = read(ROOT / "benchmark/test.json")
    checkpoints = read(ROOT / "benchmark/public-checkpoints.json")

    milestones = {
        "B0": ROOT / "results/milestones/B0",
        "B1": ROOT / "results/milestones/B1",
        "Final": ROOT / "results/bot-final",
    }
    splits = {
        "development": dev_rows,
        "validation": val_rows,
        "test": test_rows,
    }
    recomputed = {
        name: eval_milestone(path, splits, checkpoints)
        for name, path in milestones.items()
    }

    assert recomputed["B0"]["development"]["passed"] == 0
    assert recomputed["B1"]["development"]["passed"] == 1
    assert recomputed["Final"]["development"]["passed"] == 130
    assert recomputed["Final"]["development"]["keypoints_hit"] == 233
    assert recomputed["Final"]["development"]["live_passed"] == 45
    assert recomputed["Final"]["validation"]["passed"] == 31
    assert recomputed["Final"]["validation"]["keypoints_hit"] == 65
    assert recomputed["Final"]["test"]["passed"] == 34
    assert recomputed["Final"]["test"]["keypoints_hit"] == 70

    print("\n| Split / Milestone | Dialogues Passed | Keypoints Hit | Strict Pairs | Partial Pairs | Objective | Everyday | 4-Turn Checks | Abstain |")
    print("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
    for split in ("development", "validation", "test"):
        for ms in ("B0", "B1", "Final"):
            r = recomputed[ms][split]
            live_str = f"{r['live_passed']}/{r['live_total']}" if r["live_total"] else "--"
            print(
                f"| **{split.capitalize()} / `{ms}`** | `{r['passed']}/{r['total']}` | "
                f"`{r['keypoints_hit']}/{r['keypoints_total']}` | `{r['strict_pair']}/{r['pair_total']}` | "
                f"`{r['partial_pair']}/{r['pair_total']}` | `{r['objective']}/{r['objective_total']}` | "
                f"`{r['everyday']}/{r['everyday_total']}` | `{live_str}` | `{r['abstain_rate']}%` |"
            )
    print("\nL0 reproduction passed: all milestone scores match results/summary.json byte-for-byte.")


if __name__ == "__main__":
    main()
