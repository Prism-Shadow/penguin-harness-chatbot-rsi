"""Zero-dependency static report generator for single RSI runs and paired comparisons."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from roster import LANES
from workflow import git, read, save


def _rank_list(outcome):
    if not isinstance(outcome, dict) or "stats" not in outcome:
        return None
    stats = outcome["stats"]
    pairs = stats.get("multi", {}).get("strict_pair", {}).get("passed", 0)
    single = stats.get("single", {}).get("objective", {}).get("passed", 0)
    content = stats.get("single", {}).get("content_proxy", {}).get("passed", 0)
    return [pairs, single, content]


def _denominators(outcome):
    if not isinstance(outcome, dict) or "stats" not in outcome:
        return None
    stats = outcome["stats"]
    pairs = stats.get("multi", {}).get("strict_pair", {}).get("total", 0)
    single = stats.get("single", {}).get("objective", {}).get("total", 0)
    content = stats.get("single", {}).get("content_proxy", {}).get("total", 0)
    return [pairs, single, content]


def _multi_item(outcome):
    if not isinstance(outcome, dict) or "stats" not in outcome:
        return None
    item = outcome["stats"].get("multi", {}).get("item")
    if not isinstance(item, dict):
        return None
    return [int(item.get("passed", 0)), int(item.get("total", 0))]


def _keypoints(outcome):
    if not isinstance(outcome, dict) or "stats" not in outcome:
        return None
    kp = outcome["stats"].get("keypoints")
    if isinstance(kp, dict) and kp.get("total"):
        return [int(kp.get("passed", 0)), int(kp.get("total", 0))]
    return None


def _total_passed(outcome):
    if not isinstance(outcome, dict) or "stats" not in outcome:
        return None
    stats = outcome["stats"]
    tp = stats.get("total_passed")
    if isinstance(tp, dict) and tp.get("total"):
        return [int(tp.get("passed", 0)), int(tp.get("total", 0))]
    mi = stats.get("multi", {}).get("item", {})
    so = stats.get("single", {}).get("objective", {})
    cp = stats.get("single", {}).get("content_proxy", {})
    total = int(mi.get("total", 0)) + int(so.get("total", 0)) + int(cp.get("total", 0))
    if not total:
        return None
    passed = int(mi.get("passed", 0)) + int(so.get("passed", 0)) + int(cp.get("passed", 0))
    return [passed, total]


def _format_multi_item(mi_vals):
    if not mi_vals or len(mi_vals) != 2:
        return "—"
    return f"{mi_vals[0]}/{mi_vals[1]}"


def _format_score(rank_vals, denoms=None, multi_item=None):
    if not rank_vals:
        return "not scored"
    p, s = rank_vals[0], rank_vals[1]
    c = rank_vals[2] if len(rank_vals) > 2 else 0
    mi_part = f" · items {multi_item[0]}/{multi_item[1]}" if (multi_item and len(multi_item) == 2 and multi_item[1]) else ""
    if denoms and len(denoms) == 3 and any(denoms):
        return f"pairs {p}/{denoms[0]}{mi_part} · single-turn {s}/{denoms[1]} · content {c}/{denoms[2]}"
    return f"pairs {p}{mi_part} · single-turn {s} · content {c}"


def _extract_split_metrics(stats):
    if not isinstance(stats, dict):
        return None
    multi = stats.get("multi") or {}
    single = stats.get("single") or {}
    rob = stats.get("robustness") or {}
    pillars = stats.get("by_pillar") or {}
    health = stats.get("health") or {}
    mi = multi.get("item", {"passed": 0, "total": 0})
    so = single.get("objective", {"passed": 0, "total": 0})
    cp = single.get("content_proxy", {"passed": 0, "total": 0})
    tp = stats.get("total_passed") or {
        "passed": int(mi.get("passed", 0)) + int(so.get("passed", 0)) + int(cp.get("passed", 0)),
        "total": int(mi.get("total", 0)) + int(so.get("total", 0)) + int(cp.get("total", 0)),
    }
    return {
        "total_passed": tp,
        "keypoints": stats.get("keypoints", {"passed": 0, "total": 0}),
        "strict_pair": multi.get("strict_pair", {"passed": 0, "total": 0}),
        "partial_pair": multi.get("partial_pair", {"passed": 0, "total": 0}),
        "multi_item": mi,
        "single_objective": so,
        "content_proxy": cp,
        "everyday": pillars.get("everyday", cp),
        "knowledge_task": pillars.get("knowledge_task", so),
        "multi_turn": pillars.get("multi_turn", mi),
        "health": {
            "abstain": health.get("abstain", {"count": 0, "total": 0}),
            "over_clarify": health.get("over_clarify", {"count": 0, "total": 0}),
            "fact_error": health.get("fact_error", {"count": 0, "total": 0}),
        },
        "distractor": rob.get("distractor", {"passed": 0, "total": 0}),
        "paraphrase": rob.get("paraphrase", {"passed": 0, "total": 0}),
        "improved_families": list(stats.get("improved_families") or ()),
    }


def summarize_sealed_evaluation(eval_dir):
    if eval_dir is None:
        return None
    eval_dir = Path(eval_dir)
    if not eval_dir.is_dir():
        return None
    val_file = eval_dir / "validation-scores.json"
    lock_file = eval_dir / "final-lock.json"
    test_file = eval_dir / "test-summary.json"
    if not (val_file.is_file() or lock_file.is_file() or test_file.is_file()):
        return None
    val_scores = read(val_file) if val_file.is_file() else {}
    final_lock = read(lock_file) if lock_file.is_file() else {}
    test_summary = read(test_file) if test_file.is_file() else {}
    validation_rows = []
    for commit, stats in val_scores.items():
        validation_rows.append({
            "commit": commit,
            "is_final": commit == final_lock.get("commit"),
            "is_dev_final": commit == final_lock.get("dev_final_commit"),
            "metrics": _extract_split_metrics(stats),
        })
    test_rows = {}
    for label_name in ("B0", "B1", "dev_final", "final"):
        entry = test_summary.get(label_name)
        if isinstance(entry, dict):
            test_rows[label_name] = {
                "commit": entry.get("commit"),
                "metrics": _extract_split_metrics(entry.get("stats")),
            }
    return {
        "final_lock": final_lock,
        "validation": validation_rows,
        "test": test_rows,
    }


def _detect_uncommitted(run_dir, record, valid):
    note = record.get("role_note") or {}
    if "uncommitted" in note:
        return list(note["uncommitted"] or ())
    if valid:
        return []
    workspace = Path(run_dir) / f'task-{int(record["index"]):02}'
    if not (workspace / ".git").exists():
        return []
    try:
        status = git(workspace, "status", "--porcelain", "-uall", "--", "bot/")
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError, UnicodeError):
        return []
    return [line.strip().split()[-1] for line in status.splitlines() if line.strip()]


def summarize_run(run_dir, eval_dir=None):
    run_dir = Path(run_dir)
    config = read(run_dir / "run-config.json") if (run_dir / "run-config.json").is_file() else {}
    dispatch = read(run_dir / "dispatch.json") if (run_dir / "dispatch.json").is_file() else {}
    b0_outcome = read(run_dir / "b0.json") if (run_dir / "b0.json").is_file() else None
    b0_artifact = read(run_dir / "b0-artifact.json") if (run_dir / "b0-artifact.json").is_file() else {}
    handoff = read(run_dir / "handoff.json") if (run_dir / "handoff.json").is_file() else None

    denoms = _denominators(b0_outcome)
    b0_rank = _rank_list(b0_outcome)
    current_rank = list(b0_rank) if b0_rank else None
    b0_multi_item = _multi_item(b0_outcome)
    current_multi_item = list(b0_multi_item) if b0_multi_item else None
    b0_total_passed = _total_passed(b0_outcome)
    current_total_passed = list(b0_total_passed) if b0_total_passed else None
    b0_keypoints = _keypoints(b0_outcome)
    current_keypoints = list(b0_keypoints) if b0_keypoints else None
    b0_split_metrics = _extract_split_metrics(b0_outcome.get("stats")) if isinstance(b0_outcome, dict) else None
    current_split_metrics = b0_split_metrics
    b0_checks = [
        sum(1 for v in (b0_outcome.get("checks") or {}).values() if v.get("pass") is True),
        len(b0_outcome.get("checks") or {}),
    ] if isinstance(b0_outcome, dict) and b0_outcome.get("checks") is not None else None
    current_checks = list(b0_checks) if b0_checks else None

    round_files = sorted(run_dir.glob("round-*.json"))
    trajectory = []
    funnel_by_role = {}
    for role, lane in LANES.items():
        funnel_by_role[role] = {
            "role": role,
            "name": lane["name"],
            "dispatched": 0,
            "valid_candidates": 0,
            "accepted": 0,
            "regressed": 0,
            "no_improvement": 0,
            "invalid_or_stopped": 0,
            "uncommitted": 0,
            "salvaged": 0,
            "intercepted": 0,
            "requests": 0,
            "seconds": 0.0,
        }

    for file in round_files:
        record = read(file)
        index = int(record["index"])
        role = record["role"]
        decision = record["decision"]
        valid = decision not in {"invalid", "stopped_before_candidate"}
        accepted = decision == "accepted"
        salvaged = bool(record.get("salvaged", False))
        regressed = list(record.get("regressed") or ())
        intercepted = list(record.get("intercepted") or ())
        uncommitted = _detect_uncommitted(run_dir, record, valid)
        task = record.get("task") or {}
        requests = int(task.get("requests", 0))
        seconds = round(float(task.get("seconds", 0.0)), 2)

        ans_path = run_dir / f"answers-{index:02}.json"
        ans_out = read(ans_path) if ans_path.is_file() else None
        if ans_out is not None and denoms is None:
            denoms = _denominators(ans_out)
        round_multi_item = _multi_item(ans_out)
        round_total_passed = _total_passed(ans_out)
        round_keypoints = _keypoints(ans_out)
        if record.get("development_rank") is not None:
            round_rank = list(record["development_rank"])
        elif ans_out is not None:
            round_rank = _rank_list(ans_out)
        elif record.get("rank") is not None:
            r = list(record["rank"])
            round_rank = r + ([0] if len(r) == 2 else [])
        else:
            round_rank = None

        if b0_rank is None and record.get("before_development_rank") is not None:
            b0_rank = list(record["before_development_rank"])
            current_rank = list(b0_rank)
        elif b0_rank is None and record.get("before_rank") is not None:
            br = list(record["before_rank"])
            b0_rank = br + ([0] if len(br) == 2 else [])
            current_rank = list(b0_rank)

        if accepted and round_rank is not None:
            current_rank = list(round_rank)
        if accepted and round_multi_item is not None:
            current_multi_item = list(round_multi_item)
        if accepted and round_total_passed is not None:
            current_total_passed = list(round_total_passed)
        if accepted and round_keypoints is not None:
            current_keypoints = list(round_keypoints)
        if accepted and isinstance(ans_out, dict):
            if "stats" in ans_out:
                current_split_metrics = _extract_split_metrics(ans_out["stats"])
            if ans_out.get("checks") is not None:
                current_checks = [
                    sum(1 for v in ans_out["checks"].values() if v.get("pass") is True),
                    len(ans_out["checks"]),
                ]

        role_note = record.get("role_note") or {}
        note_text = role_note.get("tried") or record.get("detail") or decision
        trajectory.append({
            "round": index,
            "role": role,
            "role_name": LANES.get(role, {}).get("name", role),
            "decision": decision,
            "valid": valid,
            "accepted": accepted,
            "salvaged": salvaged,
            "rank": round_rank,
            "retained_rank": list(current_rank) if current_rank else None,
            "multi_item": round_multi_item,
            "retained_multi_item": list(current_multi_item) if current_multi_item else None,
            "requests": requests,
            "seconds": seconds,
            "regressed": regressed,
            "intercepted": intercepted,
            "uncommitted": uncommitted,
            "note": note_text,
        })

        item = funnel_by_role.setdefault(role, {
            "role": role,
            "name": LANES.get(role, {}).get("name", role),
            "dispatched": 0,
            "valid_candidates": 0,
            "accepted": 0,
            "regressed": 0,
            "no_improvement": 0,
            "invalid_or_stopped": 0,
            "uncommitted": 0,
            "salvaged": 0,
            "intercepted": 0,
            "requests": 0,
            "seconds": 0.0,
        })
        item["dispatched"] += 1
        if valid:
            item["valid_candidates"] += 1
        else:
            item["invalid_or_stopped"] += 1
        if accepted:
            item["accepted"] += 1
        elif decision == "regression":
            item["regressed"] += 1
        elif decision == "no_improvement":
            item["no_improvement"] += 1
        if uncommitted:
            item["uncommitted"] += 1
        if salvaged:
            item["salvaged"] += 1
        item["intercepted"] += len(intercepted)
        item["requests"] += requests
        item["seconds"] = round(item["seconds"] + seconds, 2)

    total_rounds = len(trajectory)
    valid_candidates = sum(1 for r in trajectory if r["valid"])
    accepted_candidates = sum(1 for r in trajectory if r["accepted"])
    protected_regressions = sum(1 for r in trajectory if r["decision"] == "regression")
    route_interceptions = sum(len(r["intercepted"]) for r in trajectory)
    uncommitted_rounds = sum(1 for r in trajectory if r["uncommitted"])
    salvaged_rounds = sum(1 for r in trajectory if r.get("salvaged"))
    settled_requests = int(dispatch.get("used", sum(r["requests"] for r in trajectory)))
    request_cap = dispatch.get("cap", config.get("requests"))
    total_seconds = round(sum(r["seconds"] for r in trajectory), 2)
    requests_per_acceptance = round(settled_requests / accepted_candidates, 2) if accepted_candidates else None

    result = {
        "run_id": run_dir.name,
        "state": dispatch.get("state", "frozen" if handoff else "completed"),
        "stop_reason": dispatch.get("stop_reason"),
        "settled_requests": settled_requests,
        "request_cap": request_cap,
        "total_seconds": total_seconds,
        "total_rounds": total_rounds,
        "valid_candidates": valid_candidates,
        "candidate_rate": [valid_candidates, total_rounds],
        "accepted_candidates": accepted_candidates,
        "requests_per_acceptance": requests_per_acceptance,
        "protected_regressions": protected_regressions,
        "route_interceptions": route_interceptions,
        "uncommitted_rounds": uncommitted_rounds,
        "salvaged_rounds": salvaged_rounds,
        "b0_commit": b0_artifact.get("commit") or (handoff["handoff"]["b0"]["commit"] if handoff else None),
        "b0_rank": b0_rank,
        "final_rank": current_rank,
        "b0_multi_item": b0_multi_item,
        "final_multi_item": current_multi_item,
        "b0_total_passed": b0_total_passed,
        "final_total_passed": current_total_passed,
        "b0_keypoints": b0_keypoints,
        "final_keypoints": current_keypoints,
        "b0_checks": b0_checks,
        "final_checks": current_checks,
        "b0_metrics": b0_split_metrics,
        "final_metrics": current_split_metrics,
        "denominators": denoms,
        "handoff_sha256": handoff.get("sha256") if handoff else None,
        "trajectory": trajectory,
        "lane_funnel": [item for item in funnel_by_role.values() if item["dispatched"] > 0]
        or list(funnel_by_role.values()),
    }
    sealed_eval = summarize_sealed_evaluation(eval_dir)
    if sealed_eval is not None:
        result["sealed_evaluation"] = sealed_eval
    return result


def _fmt_stat_cell(stat_dict):
    if not isinstance(stat_dict, dict):
        return "—"
    return f"{int(stat_dict.get('passed', 0))}/{int(stat_dict.get('total', 0))}"


def _fmt_health_cell(stat_dict):
    if not isinstance(stat_dict, dict) or not stat_dict.get("total"):
        return "—"
    c = int(stat_dict.get("count", 0))
    t = int(stat_dict.get("total", 0))
    return f"{c}/{t} ({100.0 * c / t:.1f}%)"


def render_run_markdown(summary):
    denoms = summary.get("denominators")
    valid, total = summary["candidate_rate"]
    rpa = summary["requests_per_acceptance"]
    rpa_str = f"{rpa}" if rpa is not None else "—"
    cap_str = f"{summary['settled_requests']}/{summary['request_cap']}" if summary.get("request_cap") else str(summary["settled_requests"])
    lines = [
        f"# Experiment run report: {summary['run_id']}",
        "",
        "## 1. Key measurements",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Run state / stop reason | `{summary['state']}` / `{summary.get('stop_reason') or '—'}` |",
        f"| Model requests | {cap_str} |",
        f"| Sum of task durations | {summary['total_seconds']:.2f} seconds |",
        f"| Valid candidate rate (`valid_candidates / total_rounds`) | {valid}/{total} |",
        f"| Accepted candidates (`accepted_candidates`) | {summary['accepted_candidates']} |",
        f"| Requests per acceptance (`requests_per_acceptance`) | {rpa_str} |",
        f"| Rounds with protected regressions (`protected_regressions`) | {summary['protected_regressions']} |",
        f"| Routing interceptions (`route_interceptions`) | {summary['route_interceptions']} |",
        f"| Rounds with uncommitted files (`uncommitted_rounds`) | {summary['uncommitted_rounds']} |",
        f"| Salvaged rounds (`salvaged_rounds`) | {summary.get('salvaged_rounds', 0)} |",
        f"| B0 passed questions (`total_passed`) | {_format_multi_item(summary.get('b0_total_passed'))} |",
        f"| Retained passed questions (`total_passed`) | {_format_multi_item(summary.get('final_total_passed'))} |",
        f"| B0 required points (`keypoints`) | {_format_multi_item(summary.get('b0_keypoints'))} |",
        f"| Retained required points (`keypoints`) | {_format_multi_item(summary.get('final_keypoints'))} |",
        f"| B0 multi-turn items (`multi.item`) | {_format_multi_item(summary.get('b0_multi_item'))} |",
        f"| Retained multi-turn items (`multi.item`) | {_format_multi_item(summary.get('final_multi_item'))} |",
        f"| B0 live-dialogue checkpoints (`live_checkpoints`) | {_format_multi_item(summary.get('b0_checks'))} |",
        f"| Retained live-dialogue checkpoints (`live_checkpoints`) | {_format_multi_item(summary.get('final_checks'))} |",
        f"| B0 public scores | {_format_score(summary.get('b0_rank'), denoms, summary.get('b0_multi_item'))} |",
        f"| Retained final public scores | {_format_score(summary.get('final_rank'), denoms, summary.get('final_multi_item'))} |",
    ]
    b0_m = summary.get("b0_metrics") or {}
    fin_m = summary.get("final_metrics") or {}
    if b0_m or fin_m:
        b0_h = b0_m.get("health") or {}
        fin_h = fin_m.get("health") or {}
        lines.extend([
            "",
            "### 1.1 Dialogue health and three capability groups",
            "",
            "| Dimension / metric | B0 | Retained Final | Explanation |",
            "| --- | ---: | ---: | --- |",
            f"| Conversation, advice and drafting (`everyday`) | {_fmt_stat_cell(b0_m.get('everyday'))} | {_fmt_stat_cell(fin_m.get('everyday'))} | `social` + `life` + `writing` passed items |",
            f"| Knowledge, arithmetic, material, formatting and clarification (`knowledge_task`) | {_fmt_stat_cell(b0_m.get('knowledge_task'))} | {_fmt_stat_cell(fin_m.get('knowledge_task'))} | Passed objective single-turn questions |",
            f"| Partially passed multi-turn pairs (`multi.partial_pair`) | {_fmt_stat_cell(b0_m.get('partial_pair'))} | {_fmt_stat_cell(fin_m.get('partial_pair'))} | Pairs with at least one side correct |",
            f"| Complete multi-turn pairs (`multi.strict_pair`) | {_fmt_stat_cell(b0_m.get('strict_pair'))} | {_fmt_stat_cell(fin_m.get('strict_pair'))} | Pairs with both sides correct |",
            f"| Fallback/refusal rate (`health.abstain`) | {_fmt_health_cell(b0_h.get('abstain'))} | {_fmt_health_cell(fin_h.get('abstain'))} | Fixed fallback or question echo (lower is better) |",
            f"| Unnecessary clarification or stock/long reply rate (`health.over_clarify`) | {_fmt_health_cell(b0_h.get('over_clarify'))} | {_fmt_health_cell(fin_h.get('over_clarify'))} | Unneeded questions or stock/overlong replies (lower is better) |",
            f"| Detected wrong-answer rate (`health.fact_error`) | {_fmt_health_cell(b0_h.get('fact_error'))} | {_fmt_health_cell(fin_h.get('fact_error'))} | Fact, number or format errors, or guessing before clarification (lower is better) |",
        ])
    lines.extend([
        "",
        "## 2. Score trajectory",
        "",
        "| Round | Lane | Decision | Candidate scores | Retained scores | Requests | Time (s) | Regression / interception / unfinished-work notes |",
        "| --- | --- | --- | --- | --- | ---: | ---: | --- |",
        f"| B0 | Baseline | baseline | {_format_score(summary.get('b0_rank'), denoms, summary.get('b0_multi_item'))} | "
        f"{_format_score(summary.get('b0_rank'), denoms, summary.get('b0_multi_item'))} | 0 | 0.00 | Initial fixed fallback |",
    ])
    for row in summary["trajectory"]:
        details = [row["note"]]
        if row.get("salvaged"):
            details.append("Automatically salvaged commit")
        if row["regressed"]:
            details.append(f"Regression: {', '.join(row['regressed'][:2])}")
        if row["intercepted"]:
            first = row["intercepted"][0]
            details.append(f"Interception: {first.get('by')}->{first.get('from')} ({first.get('id')})")
        if row["uncommitted"]:
            details.append(f"Uncommitted: {', '.join(row['uncommitted'])}")
        detail_str = "; ".join(part for part in details if part).replace("|", "｜")
        lines.append(
            f"| R{row['round']:02} | {row['role_name']} (`{row['role']}`) | `{row['decision']}` | "
            f"{_format_score(row['rank'], denoms, row.get('multi_item'))} | "
            f"{_format_score(row['retained_rank'], denoms, row.get('retained_multi_item'))} | "
            f"{row['requests']} | {row['seconds']:.2f} | {detail_str} |"
        )
    lines.extend([
        "",
        "## 3. Lane delivery and acceptance",
        "",
        "| Lane | Tasks | Valid candidates | Accepted | Regressions | No improvement | No candidate / invalid | Uncommitted files | Routing interceptions | Total requests | Time (s) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for item in summary["lane_funnel"]:
        lines.append(
            f"| {item['name']} (`{item['role']}`) | {item['dispatched']} | {item['valid_candidates']} | "
            f"{item['accepted']} | {item['regressed']} | {item['no_improvement']} | "
            f"{item['invalid_or_stopped']} | {item['uncommitted']} | {item['intercepted']} | "
            f"{item['requests']} | {item['seconds']:.2f} |"
        )
    sealed = summary.get("sealed_evaluation")
    if sealed:
        lines.extend([
            "",
            "## 4. Independent validation and test results",
            "",
            "| Split / version | Commit | Passed questions | Required points keypoints | Complete pairs strict_pair | Partial pairs partial_pair | Multi-turn items multi.item | Objective single-turn | Everyday tasks everyday | Fallback abstain | Unneeded questions / stock replies over_clarify | Detected errors fact_error | Improved scenario families | Robustness probes (distractor / paraphrase) |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ])
        for idx, item in enumerate(sealed.get("validation", ())):
            m = item.get("metrics") or {}
            h = m.get("health") or {}
            commit_short = str(item.get("commit") or "")[:12]
            if item.get("is_final") and item.get("is_dev_final"):
                tag = "validation (dev_final and final selected)"
            elif item.get("is_final"):
                tag = "validation (final selected)"
            elif item.get("is_dev_final"):
                tag = "validation (dev_final)"
            else:
                tag = f"validation #{idx}"
            fams = m.get("improved_families") or []
            fam_str = str(len(fams)) if idx > 0 or fams else "—"
            probe_str = f"{_fmt_stat_cell(m.get('distractor'))} / {_fmt_stat_cell(m.get('paraphrase'))}"
            lines.append(
                f"| `{tag}` | `{commit_short}` | {_fmt_stat_cell(m.get('total_passed'))} | "
                f"{_fmt_stat_cell(m.get('keypoints'))} | {_fmt_stat_cell(m.get('strict_pair'))} | "
                f"{_fmt_stat_cell(m.get('partial_pair'))} | {_fmt_stat_cell(m.get('multi_item'))} | "
                f"{_fmt_stat_cell(m.get('single_objective'))} | {_fmt_stat_cell(m.get('content_proxy'))} | "
                f"{_fmt_health_cell(h.get('abstain'))} | {_fmt_health_cell(h.get('over_clarify'))} | "
                f"{_fmt_health_cell(h.get('fact_error'))} | {fam_str} | {probe_str} |"
            )
        for label_name, item in (sealed.get("test") or {}).items():
            m = item.get("metrics") or {}
            h = m.get("health") or {}
            commit_short = str(item.get("commit") or "")[:12]
            probe_str = f"{_fmt_stat_cell(m.get('distractor'))} / {_fmt_stat_cell(m.get('paraphrase'))}"
            lines.append(
                f"| `test/{label_name}` | `{commit_short}` | {_fmt_stat_cell(m.get('total_passed'))} | "
                f"{_fmt_stat_cell(m.get('keypoints'))} | {_fmt_stat_cell(m.get('strict_pair'))} | "
                f"{_fmt_stat_cell(m.get('partial_pair'))} | {_fmt_stat_cell(m.get('multi_item'))} | "
                f"{_fmt_stat_cell(m.get('single_objective'))} | {_fmt_stat_cell(m.get('content_proxy'))} | "
                f"{_fmt_health_cell(h.get('abstain'))} | {_fmt_health_cell(h.get('over_clarify'))} | "
                f"{_fmt_health_cell(h.get('fact_error'))} | — | {probe_str} |"
            )
    return "\n".join(lines) + "\n"


def summarize_comparison(compare_dir):
    compare_dir = Path(compare_dir)
    comp_file = compare_dir / "comparison.json"
    comp = read(comp_file) if comp_file.is_file() else {}
    arms_meta = {
        (item.get("arm") or f"public-width-{item.get('parallel')}"): item
        for item in comp.get("arms", ())
        if item.get("arm") or item.get("parallel") is not None
    }
    arm_names = list(arms_meta)
    for child in sorted(compare_dir.iterdir()):
        if child.is_dir() and child.name.startswith("public-") and child.name != "public-bootstrap":
            if child.name not in arm_names:
                arm_names.append(child.name)
    arms = []
    for name in arm_names:
        arm_dir = compare_dir / name
        meta = arms_meta.get(name, {})
        run_summary = summarize_run(arm_dir) if arm_dir.is_dir() else None
        merged = {
            "arm": name,
            "parallel": meta.get("parallel", 1),
            "self_check": meta.get("self_check", (arm_dir / "task-03/.local/self_check.py").is_file() if arm_dir.is_dir() else None),
            "total_seconds": meta.get("total_seconds", run_summary["total_seconds"] if run_summary else 0.0),
            "requests": meta.get("requests", run_summary["settled_requests"] if run_summary else 0),
            "request_cap": meta.get("request_cap", run_summary["request_cap"] if run_summary else None),
            "valid_candidates": meta.get("valid_candidates", run_summary["valid_candidates"] if run_summary else 0),
            "candidate_rate": meta.get("candidate_rate", run_summary["candidate_rate"] if run_summary else [0, 0]),
            "accepted_candidates": meta.get("accepted_candidates", run_summary["accepted_candidates"] if run_summary else 0),
            "requests_per_acceptance": meta.get("requests_per_acceptance", run_summary["requests_per_acceptance"] if run_summary else None),
            "protected_regressions": meta.get("protected_regressions", run_summary["protected_regressions"] if run_summary else 0),
            "route_interceptions": run_summary["route_interceptions"] if run_summary else 0,
            "uncommitted_rounds": run_summary["uncommitted_rounds"] if run_summary else 0,
            "salvaged_rounds": run_summary.get("salvaged_rounds", 0) if run_summary else 0,
            "development_rank": list(meta.get("development_rank") or (run_summary["final_rank"] if run_summary else None) or ()),
            "holdout": meta.get("holdout"),
            "run_summary": run_summary,
        }
        arms.append(merged)
    return {
        "compare_id": compare_dir.name,
        "mode": comp.get("mode", "comparison"),
        "passes": comp.get("passes"),
        "bootstrap": comp.get("bootstrap", []),
        "arms": arms,
    }


def render_comparison_markdown(summary):
    lines = [
        f"# Matched comparison report: {summary['compare_id']}",
        "",
        "## 1. Comparison between arms",
        "",
        "| Arm | Concurrency | Self-check feedback | Time (s) | Requests | Valid candidate rate | Accepted | Requests per acceptance | Protected regressions | Routing interceptions | Uncommitted files | Development scores | Independent validation scores |",
        "| --- | ---: | --- | ---: | --- | --- | ---: | --- | ---: | ---: | ---: | --- | --- |",
    ]
    for arm in summary["arms"]:
        valid, total = arm["candidate_rate"]
        rpa = arm["requests_per_acceptance"]
        rpa_str = f"{rpa}" if rpa is not None else "—"
        req_str = f"{arm['requests']}/{arm['request_cap']}" if arm.get("request_cap") else str(arm["requests"])
        dev_str = _format_score(arm.get("development_rank"))
        holdout = arm.get("holdout") or {}
        hold_str = _format_score(holdout.get("final_rank")) if holdout.get("final_rank") else "—"
        lines.append(
            f"| `{arm['arm']}` | {arm['parallel']} | `{arm['self_check']}` | {arm['total_seconds']:.2f} | "
            f"{req_str} | {valid}/{total} | {arm['accepted_candidates']} | {rpa_str} | "
            f"{arm['protected_regressions']} | {arm['route_interceptions']} | {arm['uncommitted_rounds']} | "
            f"{dev_str} | {hold_str} |"
        )
    for arm in summary["arms"]:
        if arm.get("run_summary"):
            lines.extend(["", "---", "", render_run_markdown(arm["run_summary"]).rstrip()])
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--run-dir", type=Path, help="Single optimization run directory.")
    target.add_argument("--compare-dir", type=Path, help="Paired comparison output directory.")
    parser.add_argument("--eval-dir", type=Path, help="Optional sealed evaluator output directory.")
    parser.add_argument("--out-json", type=Path, help="Optional path to write structured JSON summary.")
    parser.add_argument("--out-md", type=Path, help="Optional path to write rendered Markdown report.")
    args = parser.parse_args()
    if args.run_dir:
        summary = summarize_run(args.run_dir, eval_dir=args.eval_dir)
        markdown = render_run_markdown(summary)
    else:
        summary = summarize_comparison(args.compare_dir)
        markdown = render_comparison_markdown(summary)
    if args.out_json:
        save(args.out_json, summary)
    if args.out_md:
        args.out_md.parent.mkdir(parents=True, exist_ok=True)
        args.out_md.write_text(markdown, encoding="utf-8")
    else:
        sys.stdout.write(markdown)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
