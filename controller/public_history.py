"""Publish structured development evidence to a separate local Git branch."""
from pathlib import Path
import re
import shutil
import subprocess

from workflow import HEX, git, git_bytes, interceptions, materialize
from roster import LANES


CONTROLLER_NAME = "Penguin Experiment Controller"
REASONS = {
    "accepted": ("Accepted", "passed the development acceptance gate", "The candidate met the acceptance gate with no regression on passed items or live checkpoints."),
    "regression": ("Rejected", "previously correct behavior regressed", "Some previously passed items or live checkpoints regressed."),
    "no_improvement": ("Rejected", "did not meet the improvement gate", "Development scores did not meet the integration requirements."),
    "duplicate": ("Skipped", "duplicate source", "This source fingerprint was already seen; it was not scored again."),
    "invalid": ("Rejected", "candidate failed validation", "The candidate failed handoff or offline-execution checks."),
    "stopped_before_candidate": ("Stopped", "no scorable candidate delivered", "The task ended before delivering a scorable candidate."),
}
ROLES = {role: role.replace("_", " ") for role in LANES}
MODULES = tuple(lane["path"] for lane in LANES.values())
ROUTE_NAMES = {Path(path).stem for path in MODULES} | {"fallback", "bot"}
SCORE_NAMES = ("Objective single-turn", "Strict pairs", "Open-content checks", "Live checkpoints")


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
        return "; ".join(f"{label} {count}" for label, count in zip(SCORE_NAMES, left, strict=True))
    right = counts(after) if after is not None else ("not scored",) * len(left)
    return "; ".join(f"{label} {a} → {b}" for label, a, b in zip(SCORE_NAMES, left, right, strict=True))


def public_evidence(before, after):
    if after is None:
        return "No public item-level scoring was performed this round."
    prior = {row["id"]: row["pass"] for row in before["rows"]}
    current = {row["id"]: row["pass"] for row in after["rows"]}
    prior.update((id_, check["pass"]) for id_, check in before["checks"].items())
    current.update((id_, check["pass"]) for id_, check in after["checks"].items())
    groups = {"Newly correct": [], "Regressed": [], "Still incorrect": []}
    for case, passed in current.items():
        if not re.fullmatch(r"[a-zA-Z0-9_:-]{1,100}", case):
            continue
        if prior[case] is False and passed is True:
            groups["Newly correct"].append(case)
        elif prior[case] is True and passed is False:
            groups["Regressed"].append(case)
        elif prior[case] is False and passed is False:
            groups["Still incorrect"].append(case)
    parts = [f"{label}: {len(cases)}; example {cases[0]}" for label, cases in groups.items() if cases]
    taken = [item for item in interceptions(before, after)
             if re.fullmatch(r"[a-zA-Z0-9_:-]{1,100}", item["id"])
             and item["from"] in ROUTE_NAMES and item["by"] in ROUTE_NAMES]
    if taken:
        first = taken[0]
        parts.append(f'Routing regressions: {len(taken)}; example {first["by"]} replaced {first["from"]} on {first["id"]}')
    return "; ".join(parts) or "No reportable judgment changes."


def five_sections(problem, finding, change, effect, evidence):
    return "\n".join(f"{label}: {value}" for label, value in
                     zip(("Problem", "Finding", "Change", "Result", "Evidence and metrics"),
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
        title = "Baseline B0 | Register the fixed fallback bot"
        scores = score_line(outcome, outcome)
        body = five_sections("Establish a starting point for later comparisons.", "The starting repository contains no bot.", "Save the scored fixed-fallback source.",
                             scores + ". Development requests: 0.",
                             f'Original B0 {bundle["commit"]}; source SHA-256 {bundle["source"]}.')
        self.commit("baseline.md", title, body, bundle)

    def round(self, record, before, after, retained, bootstrap):
        decision = record["decision"]
        accepted = decision == "accepted"
        label, headline, explanation = REASONS[decision]
        number = record["index"]
        title = f"Round {number:02} | {label}: {'freeze the first working version B1' if bootstrap and accepted else headline}"
        candidate = record.get("candidate")
        submitted = record.get("submitted_candidate")
        source = record.get("source")
        if any(value is not None and not HEX.fullmatch(value) for value in
               (candidate, submitted, source, record.get("assigned_parent"), record["parent"], retained["commit"])):
            raise ValueError("invalid publication fingerprint")
        role = ROLES[record["role"]]
        operation = f'Bot files changed: {record["changed"]}. ' if candidate else "No candidate passed handoff checks. "
        modules = [module for module in MODULES if any(
            path == module or (module.endswith("/") and path.startswith(module)) for path in record.get("paths", []))]
        if modules:
            operation += f'Modules: {", ".join(modules)}. '
        snapshot = "Publish scored source and the round report. " if accepted else "Publish only the round report. "
        task = record["task"]
        elapsed = f'{float(task["seconds"]):.2f} seconds' if "seconds" in task else "not recorded"
        requests = int(task["requests"])
        body = five_sections(
            f"The {role} lane is {'building the first working version' if bootstrap else 'testing an improvement hypothesis from public failures'}.",
            public_evidence(before, after),
            operation + snapshot + "The original hypothesis and self-check remain in the candidate commit.",
            f"{score_line(before, after)}. {explanation} Model requests: {requests}; task duration: {elapsed}.",
            f'Assigned parent {record.get("assigned_parent",record["parent"])}; submitted commit {submitted or "none"}; '
            f'Retest parent {record["parent"]}; retested candidate {candidate or "none"}; candidate source SHA-256 {source or "none"}; '
            f'Next parent {retained["commit"]}; retained source SHA-256 {retained["source"]}.')
        self.commit(f"round-{number:02}.md", title, body, retained if accepted else None)
