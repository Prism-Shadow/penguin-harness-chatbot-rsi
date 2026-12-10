"""Check English framework text while preserving Chinese dialogue payloads."""
import ast
import json
from pathlib import Path
import re


HAN = re.compile(r"[\u3400-\u9fff]")
# Input matching is deliberately bilingual: these strings read historical
# records or recognize Chinese bot replies. They are not new instructions.
LEGACY_AND_REPLY_STRINGS = {
    "解决：", "# 席位黑板", "- 目标模块", "- 负责技能", "- 累计尝试", "## 第 ",
    "- 尝试摘要", "- 未提交残留", "- 上次未提交", "- 题目 ", "- 跨席抢答",
    "暂时无法作答", "无法作答",
}


def verify(controller, report_run, root):
    root = Path(root)
    source_root = Path(controller.ROOT)
    outputs = {}
    for attempt in (1, 2):
        for enabled in (False, True):
            outputs[f"bootstrap-{attempt}-{enabled}"] = controller.bootstrap_order(
                "0" * 64, attempt, [], self_check=enabled)
    for role, lane in controller.LANES.items():
        for multi in (False, True):
            for enabled in (False, True):
                case = {"id": "language-check", "skill": lane["skills"][0],
                        "history": ["A fact", "Acknowledged"] if multi else [],
                        "prompt": "A request", "reply": "A reply", "reason": "unsolved",
                        "label": {"action": "answer", "reference": "A correct reply"}}
                note = {"round": 1, "decision": "regression", "tried": "A failed attempt",
                        "uncommitted_draft": "def helper(): pass", "uncommitted_draft_file": "helper.py"}
                outputs[f"order-{role}-{multi}-{enabled}"] = controller.work_order(
                    "0" * 64, role, [], [case], guards=(), role_note=note,
                    self_check=enabled, has_memory=True)
        outputs[f"board-{role}"] = controller.format_lane_board(role, [{
            "round": 1, "decision": "regression", "tried": "A failed attempt",
            "uncommitted": [lane["path"]], "cases": [], "intercepted": [],
        }])
    for name, text in outputs.items():
        assert not HAN.search(text), f"Unexpected Chinese framework prose in {name}"
    projects = json.loads((source_root / "penguin/projects.json").read_text(encoding="utf-8"))
    assert not HAN.search(json.dumps(projects, ensure_ascii=False))

    # Chinese belongs in quoted benchmark payloads, not in the surrounding order.
    question, answer = "最后确认的是西门吗？", "最后确认的是西门。"
    row = {"id": "development-single-format-002", "skill": "format", "kind": "single",
           "metric": "objective", "history": [], "prompt": question,
           "label": {"action": "answer", "reference": answer, "must": [["西门"]]}}
    mixed = controller.bootstrap_order("0" * 64, 1, [row])
    assert question in mixed and answer in mixed
    assert "Public practice input:\n" in mixed and "Public reference answer:\n" in mixed
    assert not HAN.search(mixed.replace(question, "").replace(answer, "").replace("西门", ""))

    for name in ("controller/main.py", "controller/self_check.py", "controller/report_run.py",
                 "controller/public_history.py", "controller/launch_wsl.py"):
        tree = ast.parse((source_root / name).read_text(encoding="utf-8"))
        chinese_literals = {node.value for node in ast.walk(tree)
                            if isinstance(node, ast.Constant) and isinstance(node.value, str)
                            and HAN.search(node.value)}
        allowed = LEGACY_AND_REPLY_STRINGS if name.endswith("main.py") else set()
        assert chinese_literals <= allowed, (name, chinese_literals - allowed)

    # Render a minimal no-model run through the real report code.
    run = root / "language-report"
    run.mkdir(parents=True)
    (run / "dispatch.json").write_text(json.dumps({"state": "idle", "used": 0,
        "request_cap": 8, "records": [], "routes": []}), encoding="utf-8")
    summary = report_run.summarize_run(run)
    report = report_run.render_run_markdown(summary)
    assert not HAN.search(report)
    outputs["report"] = report
    # Preserve a real generated example for inspection.
    (root / "english-bootstrap-example.txt").write_text(
        outputs["bootstrap-1-True"], encoding="utf-8")
    (root / "english-report-example.md").write_text(report, encoding="utf-8")
    return {"english_outputs_checked": len(outputs), "chinese_payload_preserved": True,
            "legacy_matching_preserved": True}
