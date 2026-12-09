"""Publish structured development evidence to a separate local Git branch."""
from pathlib import Path
import re
import shutil
import subprocess

from workflow import HEX, git, git_bytes, interceptions, materialize
from roster import LANES


CONTROLLER_NAME = "Penguin Experiment Controller"
REASONS = {
    "accepted": ("采纳", "公开分提高且通过回归", "公开分项有净改善，已通过的题和续聊检查点没有退步。"),
    "regression": ("回退", "已有能力退步", "部分原先通过的题或续聊检查点退步。"),
    "no_improvement": ("回退", "公开分未达合入门槛", "严格配对、客观首句或开放内容检查没有达到合入条件。"),
    "duplicate": ("跳过", "源码重复", "源码指纹已出现，本轮未重新评分。"),
    "invalid": ("拒绝", "候选未通过检查", "候选没有通过交接或离线执行检查。"),
    "stopped_before_candidate": ("停止", "未交付可评分候选", "本轮在交付可评分候选前收束。"),
}
ROLES = {role: lane["name"] for role,lane in LANES.items()}
MODULES = tuple(lane["path"] for lane in LANES.values())
ROUTE_NAMES = {Path(path).stem for path in MODULES} | {"fallback", "bot"}
SCORE_NAMES = ("客观首句", "严格配对", "开放内容检查", "续聊检查点")


def score_line(before, after):
    def counts(outcome):
        stats = outcome["stats"]
        single = stats["single"].get("objective", {"passed": 0, "total": 0})
        pairs = stats["multi"].get("strict_pair", {"passed": 0, "total": 0})
        content = stats["single"].get("content_proxy", {"passed": 0, "total": 0})
        checks = outcome["checks"]
        return (f'{single["passed"]}/{single["total"]}', f'{pairs["passed"]}/{pairs["total"]}',
                f'{content["passed"]}/{content["total"]}',
                f'{sum(check["pass"] for check in checks.values())}/{len(checks)}')

    left = counts(before)
    if before is after:
        return "；".join(f"{label} {count}" for label, count in zip(SCORE_NAMES, left, strict=True))
    right = counts(after) if after is not None else ("未测",) * len(left)
    return "；".join(f"{label} {a} → {b}" for label, a, b in zip(SCORE_NAMES, left, right, strict=True))


def public_evidence(before, after):
    if after is None:
        return "本轮没有公开逐题评分。"
    prior = {row["id"]: row["pass"] for row in before["rows"]}
    current = {row["id"]: row["pass"] for row in after["rows"]}
    prior.update((id_, check["pass"]) for id_, check in before["checks"].items())
    current.update((id_, check["pass"]) for id_, check in after["checks"].items())
    groups = {"改对": [], "退步": [], "仍错": []}
    for case, passed in current.items():
        if not re.fullmatch(r"[a-zA-Z0-9_:-]{1,100}", case):
            continue
        if prior[case] is False and passed is True:
            groups["改对"].append(case)
        elif prior[case] is True and passed is False:
            groups["退步"].append(case)
        elif prior[case] is False and passed is False:
            groups["仍错"].append(case)
    parts = [f"{label} {len(cases)} 个，例 {cases[0]}" for label, cases in groups.items() if cases]
    taken = [item for item in interceptions(before, after)
             if re.fullmatch(r"[a-zA-Z0-9_:-]{1,100}", item["id"])
             and item["from"] in ROUTE_NAMES and item["by"] in ROUTE_NAMES]
    if taken:
        first = taken[0]
        parts.append(f'抢答误伤 {len(taken)} 个，例 {first["by"]} 截走 {first["from"]} 的 {first["id"]}')
    return "；".join(parts) or "没有可列出的判定变化。"


def five_sections(problem, finding, change, effect, evidence):
    return "\n".join(f"{label}：{value}" for label, value in
                     zip(("问题", "发现", "解决", "效果", "证据与指标"),
                         (problem, finding, change, effect, evidence), strict=True))


class PublicHistory:
    def __init__(self, directory, run_id, source, starting_commit, control, *, resume=False):
        if not re.fullmatch(r"[a-z][a-z0-9_-]{2,35}", run_id):
            raise ValueError("invalid public run-id")
        self.directory = directory
        self.control = control
        self.branch = f"runs/{run_id}"
        self.report_dir = self.branch
        if resume and (directory / ".git").is_dir():
            git(directory, "switch", self.branch)
            (directory / self.report_dir).mkdir(parents=True, exist_ok=True)
            return
        # Only fetch the trusted seed's reachable history. Never fetch candidate commits.
        subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "clone", "--quiet", "--no-local",
                        "--single-branch", "--no-tags", str(source), str(directory)], check=True, timeout=45)
        if git(directory, "rev-parse", "HEAD") != starting_commit:
            raise ValueError("publication seed does not match the registered starting commit")
        git(directory, "remote", "remove", "origin")
        git(directory, "config", "--local", "push.default", "nothing")
        git(directory, "config", "--local", "commit.gpgSign", "false")
        git(directory, "config", "--local", "user.name", CONTROLLER_NAME)
        git(directory, "config", "--local", "user.email", "penguin-controller@local.invalid")
        git(directory, "switch", "-c", self.branch)
        (directory / self.report_dir).mkdir(parents=True)

    def commit(self, filename, title, body, bundle=None):
        path = f"{self.report_dir}/{filename}"
        with (self.directory / path).open("x", encoding="utf-8") as report:
            report.write(f"# {title}\n\n" + "\n\n".join(body.splitlines()) + "\n")
        git(self.directory, "add", "--", path)
        if bundle is not None:
            tree = git_bytes(self.control, "ls-tree", "-rz", bundle["commit"], "--", "bot")
            bot = self.directory / "bot"
            if bot.exists():
                shutil.rmtree(bot)
            materialize(bundle, self.directory)
            for entry in tree.split(b"\0"):
                if entry.startswith(b"100755 "):
                    name = entry.split(b"\t", 1)[1].decode("utf-8")
                    (self.directory / name).chmod(0o755)
            git(self.directory, "add", "-A", "--", "bot/")
            staged = git(self.directory, "write-tree")
            if git_bytes(self.directory, "ls-tree", "-rz", staged, "--", "bot") != tree:
                raise ValueError("published bot snapshot differs from the scored Git tree")
        names = git(self.directory, "diff", "--cached", "--name-only", "--no-renames", "-z").split("\0")
        changed = set(filter(None, names))
        if path not in changed or any(name != path and (bundle is None or not name.startswith("bot/"))
                                      for name in changed):
            raise ValueError("unexpected files staged for publication")
        git(self.directory, "commit", "-m", f"{title}\n\n{body}")

    def baseline(self, bundle, outcome):
        title = "基线 B0｜登记固定兜底版"
        scores = score_line(outcome, outcome)
        body = five_sections("建立后续比较的起点。", "起始仓库尚无机器人。", "保存固定兜底实现的已评分源码。",
                             scores + "。开发请求 0 次。",
                             f'原始 B0 {bundle["commit"]}，源码 SHA-256 {bundle["source"]}。')
        self.commit("baseline.md", title, body, bundle)

    def round(self, record, before, after, retained, bootstrap):
        decision = record["decision"]
        accepted = decision == "accepted"
        label, headline, explanation = REASONS[decision]
        number = record["index"]
        title = f"第 {number:02} 轮｜{label}：{'冻结首个可用版 B1' if bootstrap and accepted else headline}"
        candidate = record.get("candidate")
        submitted = record.get("submitted_candidate")
        source = record.get("source")
        if any(value is not None and not HEX.fullmatch(value) for value in
               (candidate, submitted, source, record.get("assigned_parent"), record["parent"], retained["commit"])):
            raise ValueError("invalid publication fingerprint")
        role = ROLES[record["role"]]
        operation = f'候选改动 {record["changed"]} 个机器人文件。' if candidate else "本轮无通过交接检查的候选。"
        modules = [module for module in MODULES if any(
            path == module or (module.endswith("/") and path.startswith(module)) for path in record.get("paths", []))]
        if modules:
            operation += f'涉及 {"、".join(modules)}。'
        snapshot = "提交已评分源码和轮报。" if accepted else "只提交轮报。"
        task = record["task"]
        elapsed = f'{float(task["seconds"]):.2f} 秒' if "seconds" in task else "未记录"
        requests = int(task["requests"])
        body = five_sections(
            f"{role}负责{'构建首个可用版' if bootstrap else '从公开错题中检验改进假设'}。",
            public_evidence(before, after),
            operation + snapshot + "原始假设和自测留在候选提交。",
            f"{score_line(before, after)}。{explanation}模型请求 {requests} 次，任务计时 {elapsed}。",
            f'工单父版 {record.get("assigned_parent",record["parent"])}，原交提交 {submitted or "无"}，'
            f'复测父版 {record["parent"]}，复测候选 {candidate or "无"}，候选源码 SHA-256 {source or "无"}，'
            f'下一轮父版 {retained["commit"]}，保留源码 SHA-256 {retained["source"]}。')
        self.commit(f"round-{number:02}.md", title, body, retained if accepted else None)
