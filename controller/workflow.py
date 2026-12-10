"""Git candidate export, sandbox scoring, durable state, and independent evaluation gates."""
import base64
from contextlib import contextmanager
from dataclasses import dataclass
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import resource
import subprocess
import sys
from tempfile import TemporaryDirectory
from roster import CAPABILITY_PATHS, PROJECTS, SYSTEM_PROMPT

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "benchmark"))
from metrics import judge_packet, score
from rule_score import ABSTAIN_RE, digest, grade, norm, public_label, read

HEX = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")
PREFIXES = ("Problem:", "Finding:", "Change:", "Result:", "Evidence and metrics:")
MAX_SOURCE_BYTES = 4_000_000
MAX_REPLY_BYTES = 6_000_000


class Rejected(ValueError):
    pass


def stable(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def sha(value):
    return hashlib.sha256(stable(value)).hexdigest()


def controller_fingerprint():
    files=sorted((ROOT/"controller").glob("*.py")) + [ROOT/"benchmark/public-checkpoints.json",PROJECTS,SYSTEM_PROMPT]
    return sha({file.relative_to(ROOT).as_posix():digest(file) for file in files})


def save(path, value, *, once=False):
    """Commit a small JSON record atomically, or claim it with exclusive creation."""
    if once:
        with path.open("xb") as f:
            f.write(stable(value) + b"\n")
            f.flush()
            os.fsync(f.fileno())
        return
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("wb") as f:
        f.write(stable(value) + b"\n")
        f.flush()
        os.fsync(f.fileno())
    temporary.replace(path)


@contextmanager
def lock(directory):
    with (directory / "controller.lock").open("a") as lockfile:
        try:
            fcntl.flock(lockfile.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("A controller is already using this run directory") from None
        yield


def git_bytes(repo, *args):
    return subprocess.check_output(
        ["git", "-c", "core.hooksPath=/dev/null", "-C", str(repo), *args],
        stderr=subprocess.PIPE, timeout=35,
    )


def git(repo, *args):
    return git_bytes(repo, *args).decode("utf-8").strip()


def clone_local(source, destination, parent=None):
    subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "clone", "--no-hardlinks", "--quiet",
                    str(source), str(destination)], check=True, timeout=45)
    git(destination, "remote", "remove", "origin")
    git(destination, "config", "--local", "push.default", "nothing")
    git(destination, "config", "--local", "user.name", "PenguinHarness")
    git(destination, "config", "--local", "user.email", "penguin-rsi@local.invalid")
    if parent:
        git(destination, "switch", "--detach", parent)


def check_path(name):
    path = PurePosixPath(name)
    if not path.parts or path.parts[0] != "bot" or len(path.parts) < 2 or path.as_posix() != name:
        raise Rejected("unexpected runtime path")
    if ".." in path.parts or any(part.startswith(".") for part in path.parts) or "\\" in name:
        raise Rejected("unsafe runtime path")
    return path


def export(repo, commit):
    if not HEX.fullmatch(commit):
        raise Rejected("not a full Git commit ID")
    entries = git_bytes(repo, "ls-tree", "-rz", "-l", commit, "--", "bot").split(b"\0")
    files = {}
    running_size = 0
    for item in entries:
        if not item:
            continue
        meta, raw_path = item.decode("utf-8").split("\t", 1)
        mode, kind, blob, size = meta.split()
        if kind != "blob" or mode not in {"100644", "100755"}:
            raise Rejected("only regular bot files may run")
        check_path(raw_path)
        running_size += int(size)
        if running_size > MAX_SOURCE_BYTES:
            raise Rejected("runtime export exceeds its file-size budget")
        files[raw_path] = base64.b64encode(git_bytes(repo, "cat-file", "blob", blob)).decode("ascii")
    if "bot/bot.py" not in files:
        raise Rejected("candidate must provide bot/bot.py")
    return {"commit": commit, "source": sha(files), "files": files}


def inspect(repo, parent, allowed):
    head = git(repo, "rev-parse", "HEAD")
    if head == parent:
        raise Rejected("no candidate commit")
    if git(repo, "rev-list", "--parents", "-n", "1", head).split() != [head, parent]:
        raise Rejected("candidate must be one commit directly on its assigned parent")
    paths = git_bytes(repo, "diff-tree", "--no-commit-id", "--no-renames", "--name-only", "-r", "-z", parent, head)
    names = [raw.decode("utf-8") for raw in paths.split(b"\0") if raw]
    if not names or any(not any(name == p or p.endswith("/") and name.startswith(p) for p in allowed) for name in names):
        raise Rejected("candidate modifies paths outside its work order")
    message = git(repo, "show", "-s", "--format=%B", head)
    lines = message.splitlines()
    sections = [line for line in lines if line.startswith(PREFIXES)]
    if (len(sections) != len(PREFIXES)
            or any(not line.startswith(prefix) or not line[len(prefix):].strip()
                   for prefix, line in zip(PREFIXES, sections, strict=True))):
        raise Rejected("candidate commit is missing required English evidence sections")
    return {**export(repo, head), "changed": len(names)}


def materialize(bundle, folder):
    files = bundle["files"]
    if sha(files) != bundle["source"] or not HEX.fullmatch(bundle["commit"]) or "bot/bot.py" not in files:
        raise Rejected("runtime bundle fingerprint or entrypoint is invalid")
    total = 0
    for name, payload in files.items():
        target = folder / check_path(name)
        content = base64.b64decode(payload, validate=True)
        total += len(content)
        if total > MAX_SOURCE_BYTES:
            raise Rejected("runtime export exceeds its file-size budget")
        target.parent.mkdir(exist_ok=True, parents=True)
        with target.open("xb") as f:
            f.write(content)


def limit_output():
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_REPLY_BYTES, MAX_REPLY_BYTES))


def execute(bundle, rows, checkpoints):
    request = {"fixed": [row["history"] + [row["prompt"]] for row in rows],
               "live": [item["users"] for item in checkpoints]}
    with TemporaryDirectory(prefix="dialogue-candidate-") as tmp:
        directory = Path(tmp)
        materialize(bundle, directory)
        # The directory mounted below contains only exported bot files, no Git, credentials or grades.
        args = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session",
                "--ro-bind", "/usr", "/usr", "--ro-bind-try", "/lib", "/lib",
                "--ro-bind-try", "/lib64", "/lib64", "--dev", "/dev", "--proc", "/proc",
                "--tmpfs", "/tmp", "--ro-bind", str(directory / "bot"), "/runtime",
                "--ro-bind", str(ROOT / "controller/worker.py"), "/runtime_worker.py",
                "--clearenv", "--setenv", "PATH", "/usr/bin", "--setenv", "PYTHONHASHSEED", "0",
                "--setenv", "PYTHONPATH", "/runtime", "--chdir", "/runtime",
                "/usr/bin/python3", "-B", "-X", "utf8", "/runtime_worker.py"]
        with TemporaryDirectory(prefix="dialogue-result-") as output:
            out, err = Path(output) / "out", Path(output) / "err"
            with out.open("wb") as stdout, err.open("wb") as stderr:
                proc = subprocess.run(args, input=stable(request), stdout=stdout, stderr=stderr,
                                      timeout=40, preexec_fn=limit_output)
            if proc.returncode:
                raise Rejected("isolated candidate failed to execute")
            try:
                result = read(out)
            except (json.JSONDecodeError, UnicodeError):
                raise Rejected("isolated candidate emitted invalid JSON") from None
    if (not isinstance(result, dict)
            or not isinstance(result.get("fixed"), list) or len(rows) != len(result["fixed"])
            or not isinstance(result.get("routed"), list) or len(rows) != len(result["routed"])
            or not isinstance(result.get("live"), list) or len(checkpoints) != len(result["live"])):
        raise Rejected("isolated reply count or type mismatch")
    for check, answers in zip(checkpoints, result["live"], strict=True):
        if not isinstance(answers, list) or len(answers) != len(check["users"]):
            raise Rejected("isolated live reply count mismatch")
    replies = result["fixed"] + [text for turns in result["live"] for text in turns]
    if not all(isinstance(text, str) and len(text) <= 1500 for text in replies):
        raise Rejected("isolated reply type or length mismatch")
    if not all(isinstance(name, str) and 0 < len(name) <= 64 for name in result["routed"]):
        raise Rejected("isolated route attribution mismatch")
    return result


def evaluate_bundle(bundle, rows, checkpoints=()):
    replies = execute(bundle, rows, checkpoints)
    summary = score(rows, replies["fixed"])
    for item, module in zip(summary["rows"], replies["routed"], strict=True):
        item["module"] = module
    summary["answers"] = replies["fixed"]
    summary["memory_active"] = bool(replies.get("memory_active", False))
    summary["checks"] = {}
    for item, outputs in zip(checkpoints, replies["live"], strict=True):
        for check in item["checks"]:
            turn = check["turn"]
            reply = outputs[turn - 1]
            prev_reply = outputs[turn - 2] if turn >= 2 else None
            if (isinstance(prev_reply, str) and norm(reply) and not ABSTAIN_RE.search(norm(reply))
                    and norm(reply) == norm(prev_reply)):
                passed, reason = False, "consecutive_repeat_detected"
            else:
                case = {"prompt": item["users"][turn - 1], "skill": item["skill"], "label": check["label"]}
                passed, reason = grade(case, reply)
            summary["checks"][f'{item["id"]}:{turn}'] = {"pass": passed, "reason": reason,
                                                          "answer": reply}
    return summary


def rank(outcome):
    stats = outcome["stats"]
    return (stats["multi"].get("strict_pair", {}).get("passed", 0),
            stats["single"].get("objective", {}).get("passed", 0))


def development_rank(outcome):
    return (*rank(outcome), outcome["stats"]["single"].get("content_proxy", {}).get("passed", 0))


def regression(before, after):
    if list(row["id"] for row in before["rows"]) != list(row["id"] for row in after["rows"]):
        raise ValueError("cannot compare different frozen decks")
    protected = [a["id"] for a,b in zip(before["rows"], after["rows"], strict=True) if a["pass"] and not b["pass"]]
    protected.extend(key for key, item in before["checks"].items()
                     if item["pass"] and not after["checks"][key]["pass"])
    return protected


def interceptions(before, after):
    if list(row["id"] for row in before["rows"]) != list(row["id"] for row in after["rows"]):
        raise ValueError("cannot compare different frozen decks")
    return [{"id": a["id"], "from": a.get("module"), "by": b.get("module"), "reason": b["reason"]}
            for a, b in zip(before["rows"], after["rows"], strict=True)
            if a["pass"] and not b["pass"]
            and b.get("module") not in {None, "fallback", "bot", a.get("module")}]


@dataclass
class Development:
    bundle: dict
    outcome: dict
    seen: set
    last_memory_rank: tuple = None

    def decide(self, candidate, rows, checkpoints, *, role=None):
        candidate_id = candidate["source"]
        if candidate_id in self.seen:
            return "duplicate", [], None
        self.seen.add(candidate_id)
        outcome = evaluate_bundle(candidate, rows, checkpoints)
        failures = regression(self.outcome, outcome)
        if failures:
            return "regression", failures, outcome
        after, before = development_rank(outcome), development_rank(self.outcome)
        after_checks = sum(1 for c in outcome.get("checks", {}).values() if c.get("pass"))
        before_checks = sum(1 for c in self.outcome.get("checks", {}).values() if c.get("pass"))
        if all(a >= b for a, b in zip(after, before, strict=True)) and after_checks >= before_checks:
            if after != before or after_checks > before_checks:
                self.bundle = candidate
                self.outcome = outcome
                return "accepted", [], outcome
            mem_after = {k: v for k, v in candidate["files"].items()
                         if k == "bot/memory.py" or k.startswith("bot/lanes/dialogue_state/")}
            mem_before = {k: v for k, v in self.bundle["files"].items()
                          if k == "bot/memory.py" or k.startswith("bot/lanes/dialogue_state/")}
            if (role == "dialogue_state"
                    and outcome.get("memory_active") is True
                    and mem_after
                    and mem_after != mem_before
                    and self.last_memory_rank != after):
                self.last_memory_rank = after
                self.bundle = candidate
                self.outcome = outcome
                return "accepted", [], outcome
        return "no_improvement", [], outcome


def frozen_handoff(b0, b1, snapshots, stopped, cap):
    if not stopped:
        raise ValueError("all optimizer tasks must be idle before handoff")
    unique = {b0["source"], b1["source"]}
    approved = []
    for bundle, ranking in sorted(reversed(snapshots), key=lambda item: (-item[1][0], -item[1][1])):
        if bundle["source"] not in unique:
            unique.add(bundle["source"])
            approved.append(bundle)
    payload = {"b0": b0, "b1": b1, "candidates": approved[:cap], "optimizer_idle": True}
    return {"handoff": payload, "sha256": sha(payload)}


def read_deck(root, split, expected, *, robustness=False):
    name = split+"-robustness" if robustness else split
    key = "robustness_sha256" if robustness else "dataset_sha256"
    path = root / (name+".json")
    if digest(path) != expected[split][key]:
        raise ValueError(f"sealed {name} fingerprint changed")
    return read(path)


def improved_scenario_families(rows, before, after):
    families = set()
    for row, a, b in zip(rows, before["rows"], after["rows"], strict=True):
        if row.get("kind") == "probe" or a.get("pass") is None or b.get("pass") is None:
            continue
        if not a["pass"] and b["pass"]:
            families.add(row.get("family_id") or row.get("pair_id") or row["id"])
    return sorted(families)


def independent_evaluation(envelope, trusted_hash, expected, source, result, policy,
                           supplied_robustness=False):
    payload = envelope["handoff"]
    if not payload["optimizer_idle"] or envelope["sha256"] != trusted_hash or sha(payload) != trusted_hash:
        raise ValueError("unverified optimization handoff")
    cap = policy["validation_candidate_cap"]
    b0, b1, candidates = payload["b0"],payload["b1"],payload["candidates"]
    active = (b0, b1, *candidates)
    if len(candidates) > cap or len({v["source"] for v in active}) != len(active):
        raise ValueError("invalid locked candidate list")
    # A new invocation cannot re-open this run, even if the process dies during scoring.
    save(result / "validation-started.json", {"sha256": trusted_hash}, once=True)
    validation = read_deck(source, "validation", expected)
    if supplied_robustness:
        validation += read_deck(source, "validation", expected, robustness=True)
    baseline = evaluate_bundle(b1, validation)
    kept = []
    validation_scores = {b1["commit"]: baseline["stats"]}
    minimum = policy["validation_min_pair_gain"]
    min_families = policy.get("validation_min_improved_families", minimum)
    base_pair, base_single = rank(baseline)
    dev_final = candidates[0] if candidates else b1
    for index, candidate in enumerate(candidates):
        answer = evaluate_bundle(candidate, validation)
        improved_families = improved_scenario_families(validation, baseline, answer)
        answer["stats"]["improved_families"] = improved_families
        validation_scores[candidate["commit"]] = answer["stats"]
        pair, single = rank(answer)
        multi_item = answer["stats"]["multi"].get("item", {}).get("passed", 0)
        keypoints = answer["stats"].get("keypoints", {}).get("passed", 0)
        if (not regression(baseline, answer)
                and pair >= base_pair
                and single >= base_single
                and (pair >= base_pair + minimum or (pair > base_pair and len(improved_families) >= min_families))):
            kept.append((-pair, -len(improved_families), -multi_item, -single, -keypoints,
                         candidate["changed"], index, candidate))
    final = min(kept, default=(0, 0, 0, 0, 0, 0, 0, b1))[-1]
    save(result / "validation-scores.json", validation_scores)
    save(result / "final-lock.json", {"commit": final["commit"], "source": final["source"],
                                      "dev_final_commit": dev_final["commit"],
                                      "dev_final_source": dev_final["source"]}, once=True)
    save(result / "test-started.json", {"source": final["source"], "dev_final_source": dev_final["source"]}, once=True)
    testing = read_deck(source, "test", expected)
    probes = read_deck(source, "test", expected, robustness=True) if supplied_robustness else []
    board = {}
    cached_scorecards = {}
    for name, bundle in (("B0", b0), ("B1", b1), ("dev_final", dev_final), ("final", final)):
        scorecard = cached_scorecards.get(bundle["source"])
        if scorecard is None:
            scorecard = evaluate_bundle(bundle, testing + probes)
            cached_scorecards[bundle["source"]] = scorecard
        ballots, keys = judge_packet(testing, scorecard["answers"][:len(testing)])
        if ballots:
            save(result / f"{name}-judge-first.json", ballots[::2])
            save(result / f"{name}-judge-swapped.json", ballots[1::2])
            save(result / f"{name}-judge-key.json", keys)
        save(result / f"{name}-answers.json", scorecard)
        board[name] = {"commit": bundle["commit"], "stats": scorecard["stats"]}
    save(result / "test-summary.json", board, once=True)
    return board
