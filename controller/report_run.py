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


def _format_score(rank_vals, denoms=None):
    if not rank_vals:
        return "未测"
    p, s = rank_vals[0], rank_vals[1]
    c = rank_vals[2] if len(rank_vals) > 2 else 0
    if denoms and len(denoms) == 3 and any(denoms):
        return f"配对 {p}/{denoms[0]} · 首句 {s}/{denoms[1]} · 内容 {c}/{denoms[2]}"
    return f"配对 {p} · 首句 {s} · 内容 {c}"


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


def summarize_run(run_dir):
    run_dir = Path(run_dir)
    config = read(run_dir / "run-config.json") if (run_dir / "run-config.json").is_file() else {}
    dispatch = read(run_dir / "dispatch.json") if (run_dir / "dispatch.json").is_file() else {}
    b0_outcome = read(run_dir / "b0.json") if (run_dir / "b0.json").is_file() else None
    b0_artifact = read(run_dir / "b0-artifact.json") if (run_dir / "b0-artifact.json").is_file() else {}
    handoff = read(run_dir / "handoff.json") if (run_dir / "handoff.json").is_file() else None

    denoms = _denominators(b0_outcome)
    b0_rank = _rank_list(b0_outcome)
    current_rank = list(b0_rank) if b0_rank else None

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
        if record.get("development_rank") is not None:
            round_rank = list(record["development_rank"])
        elif ans_path.is_file():
            ans_out = read(ans_path)
            if denoms is None:
                denoms = _denominators(ans_out)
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

    return {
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
        "denominators": denoms,
        "handoff_sha256": handoff.get("sha256") if handoff else None,
        "trajectory": trajectory,
        "lane_funnel": [item for item in funnel_by_role.values() if item["dispatched"] > 0]
        or list(funnel_by_role.values()),
    }


def render_run_markdown(summary):
    denoms = summary.get("denominators")
    valid, total = summary["candidate_rate"]
    rpa = summary["requests_per_acceptance"]
    rpa_str = f"{rpa}" if rpa is not None else "—"
    cap_str = f"{summary['settled_requests']}/{summary['request_cap']}" if summary.get("request_cap") else str(summary["settled_requests"])
    lines = [
        f"# 实验运行汇总报告：{summary['run_id']}",
        "",
        "## 1. 核心指标总览",
        "",
        "| 指标 | 数值 |",
        "| --- | --- |",
        f"| 运行状态 / 停止原因 | `{summary['state']}` / `{summary.get('stop_reason') or '—'}` |",
        f"| 模型请求用量 | {cap_str} |",
        f"| 累计任务耗时 | {summary['total_seconds']:.2f} 秒 |",
        f"| 有效候选比例 (`valid_candidates / total_rounds`) | {valid}/{total} |",
        f"| 采纳候选数 (`accepted_candidates`) | {summary['accepted_candidates']} |",
        f"| 单次采纳请求数 (`requests_per_acceptance`) | {rpa_str} |",
        f"| 保护题退步轮数 (`protected_regressions`) | {summary['protected_regressions']} |",
        f"| 跨席抢答总次数 (`route_interceptions`) | {summary['route_interceptions']} |",
        f"| 未提交文件残留轮数 (`uncommitted_rounds`) | {summary['uncommitted_rounds']} |",
        f"| 轮末自动挽救轮数 (`salvaged_rounds`) | {summary.get('salvaged_rounds', 0)} |",
        f"| 起点 B0 公开得分 | {_format_score(summary.get('b0_rank'), denoms)} |",
        f"| 保留版最终公开得分 | {_format_score(summary.get('final_rank'), denoms)} |",
        "",
        "## 2. 逐轮得分演化表（Trajectory）",
        "",
        "| 轮号 | 席位 | 决定 | 候选得分 | 保留版得分 | 请求数 | 耗时(s) | 退步 / 抢答 / 未提交说明 |",
        "| --- | --- | --- | --- | --- | ---: | ---: | --- |",
        f"| B0 | 基线 | baseline | {_format_score(summary.get('b0_rank'), denoms)} | "
        f"{_format_score(summary.get('b0_rank'), denoms)} | 0 | 0.00 | 初始固定兜底基线 |",
    ]
    for row in summary["trajectory"]:
        details = [row["note"]]
        if row.get("salvaged"):
            details.append("自动挽救提交")
        if row["regressed"]:
            details.append(f"退步: {', '.join(row['regressed'][:2])}")
        if row["intercepted"]:
            first = row["intercepted"][0]
            details.append(f"抢答: {first.get('by')}->{first.get('from')} ({first.get('id')})")
        if row["uncommitted"]:
            details.append(f"未提交: {', '.join(row['uncommitted'])}")
        detail_str = "；".join(part for part in details if part).replace("|", "｜")
        lines.append(
            f"| R{row['round']:02} | {row['role_name']} (`{row['role']}`) | `{row['decision']}` | "
            f"{_format_score(row['rank'], denoms)} | {_format_score(row['retained_rank'], denoms)} | "
            f"{row['requests']} | {row['seconds']:.2f} | {detail_str} |"
        )
    lines.extend([
        "",
        "## 3. 各席位采纳/回退漏斗表（Lane Funnel）",
        "",
        "| 席位 | 派单数 | 有效候选 | 采纳数 | 退步数 | 无改善 | 无候选/无效 | 未提交残留 | 跨席抢答 | 累计请求 | 耗时(s) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for item in summary["lane_funnel"]:
        lines.append(
            f"| {item['name']} (`{item['role']}`) | {item['dispatched']} | {item['valid_candidates']} | "
            f"{item['accepted']} | {item['regressed']} | {item['no_improvement']} | "
            f"{item['invalid_or_stopped']} | {item['uncommitted']} | {item['intercepted']} | "
            f"{item['requests']} | {item['seconds']:.2f} |"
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
        f"# 对照实验静态汇总报告：{summary['compare_id']}",
        "",
        "## 1. 对照臂横向对比表",
        "",
        "| 对照臂 | 并发度 | 自测反馈 | 耗时(s) | 请求数 | 有效候选率 | 采纳数 | 单采纳请求 | 保护题退步 | 跨席抢答 | 未提交残留 | 开发分 | 独立验证分 |",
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
    parser.add_argument("--out-json", type=Path, help="Optional path to write structured JSON summary.")
    parser.add_argument("--out-md", type=Path, help="Optional path to write rendered Markdown report.")
    args = parser.parse_args()
    if args.run_dir:
        summary = summarize_run(args.run_dir)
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
