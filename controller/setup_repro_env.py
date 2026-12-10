"""Zero-dependency environment and directory readiness check for WSL/Linux reproduction."""
import argparse
import json
import os
from pathlib import Path
import pwd
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from workflow import ROOT, controller_fingerprint, digest, git, read, save


def check_local_tools():
    python_ok = sys.version_info >= (3, 10)
    git_sha256_ok = False
    if shutil.which("git") is not None:
        with TemporaryDirectory(prefix="rsi-repro-git-") as tmp:
            proc = subprocess.run(["git", "init", "-q", "--object-format=sha256", tmp],
                                  capture_output=True, text=True)
            git_sha256_ok = proc.returncode == 0
    bwrap_ok = False
    if shutil.which("bwrap") is not None:
        proc = subprocess.run(
            ["bwrap", "--unshare-all", "--ro-bind", "/usr", "/usr",
             "--ro-bind-try", "/lib", "/lib", "--ro-bind-try", "/lib64", "/lib64",
             "/usr/bin/true"],
            capture_output=True,
            text=True,
        )
        bwrap_ok = proc.returncode == 0
    runuser_ok = shutil.which("runuser") is not None

    manifest_path = ROOT / "benchmark/corpus-manifest.json"
    corpus_manifest_ok = False
    if manifest_path.is_file():
        manifest = read(manifest_path)
        files_ok = all(
            (ROOT / "benchmark" / name).is_file() and digest(ROOT / "benchmark" / name) == wanted
            for name, wanted in manifest.get("files_sha256", {}).items()
        )
        dev_decl = manifest.get("decks", {}).get("development", {})
        dev_ok = (
            (ROOT / "benchmark/development.json").is_file()
            and digest(ROOT / "benchmark/development.json") == dev_decl.get("dataset_sha256")
            and (ROOT / "benchmark/development-robustness.json").is_file()
            and digest(ROOT / "benchmark/development-robustness.json") == dev_decl.get("robustness_sha256")
            and (ROOT / "benchmark/public-checkpoints.json").is_file()
        )
        corpus_manifest_ok = bool(files_ok and dev_ok)

    ready = bool(python_ok and git_sha256_ok and bwrap_ok and runuser_ok and corpus_manifest_ok)
    return {
        "ready": ready,
        "python_version": sys.version.split()[0],
        "python_ok": python_ok,
        "git_sha256_ok": git_sha256_ok,
        "bwrap_ok": bwrap_ok,
        "runuser_ok": runuser_ok,
        "corpus_manifest_ok": corpus_manifest_ok,
        "controller_sha256": controller_fingerprint(),
    }


def _ensure_owned_dir(user, path, init_dirs=False):
    entry = pwd.getpwnam(user)
    if init_dirs and not path.exists():
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
        if os.geteuid() == 0:
            os.chown(path, entry.pw_uid, entry.pw_gid)
            path.chmod(0o700)
    if not path.is_dir() or path.resolve() != path:
        return False
    return path.stat().st_uid == entry.pw_uid


def check_environment(args):
    report = check_local_tools()
    checks = {}
    if args.optimizer or args.evaluator:
        try:
            opt_pw = pwd.getpwnam(args.optimizer) if args.optimizer else None
            eval_pw = pwd.getpwnam(args.evaluator) if args.evaluator else None
            accounts_ok = bool(
                (opt_pw is None or opt_pw.pw_name != "root")
                and (eval_pw is None or eval_pw.pw_name != "root")
                and (not (opt_pw and eval_pw) or opt_pw.pw_uid != eval_pw.pw_uid)
            )
        except KeyError:
            accounts_ok = False
        checks["accounts_ok"] = accounts_ok
    if args.optimizer and args.optimizer_root:
        try:
            checks["optimizer_root_ok"] = _ensure_owned_dir(args.optimizer, args.optimizer_root, args.init_dirs)
        except (KeyError, OSError):
            checks["optimizer_root_ok"] = False
    if args.evaluator and args.evaluation_root:
        try:
            checks["evaluation_root_ok"] = _ensure_owned_dir(args.evaluator, args.evaluation_root, args.init_dirs)
        except (KeyError, OSError):
            checks["evaluation_root_ok"] = False
    if args.source:
        try:
            checks["source_clean_ok"] = (
                args.source.is_dir()
                and not git(args.source, "status", "--porcelain")
                and bool(git(args.source, "rev-parse", "HEAD"))
            )
        except Exception:
            checks["source_clean_ok"] = False
    if args.sealed and args.optimizer and args.evaluator:
        manifest = read(ROOT / "benchmark/corpus-manifest.json")["decks"]
        sealed_ok = True
        for split in ("validation", "test"):
            for suffix, key in (("", "dataset_sha256"), ("-robustness", "robustness_sha256")):
                file = args.sealed / f"{split}{suffix}.json"
                if os.geteuid() == 0:
                    concealed = subprocess.run(["runuser", "-u", args.optimizer, "--", "test", "-r", str(file)])
                    if concealed.returncode != 1:
                        sealed_ok = False
                        break
                    out = subprocess.run(["runuser", "-u", args.evaluator, "--", "sha256sum", "--", str(file)],
                                         capture_output=True, text=True)
                    if out.returncode != 0 or out.stdout.split()[0] != manifest[split][key]:
                        sealed_ok = False
                        break
                else:
                    if not file.is_file() or digest(file) != manifest[split][key]:
                        sealed_ok = False
                        break
        checks["sealed_ok"] = sealed_ok
    if checks:
        report["deployment_checks"] = checks
        report["ready"] = bool(report["ready"] and all(checks.values()))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--optimizer", help="Non-root Unix account for optimization tasks.")
    parser.add_argument("--evaluator", help="Distinct non-root Unix account for sealed evaluation.")
    parser.add_argument("--optimizer-root", type=Path, help="Run parent directory owned by --optimizer.")
    parser.add_argument("--evaluation-root", type=Path, help="Evaluation parent directory owned by --evaluator.")
    parser.add_argument("--source", type=Path, help="Clean development git checkout.")
    parser.add_argument("--sealed", type=Path, help="Sealed validation/test deck directory.")
    parser.add_argument("--init-dirs", action="store_true", help="Create missing run parent directories with mode 0700.")
    parser.add_argument("--out", type=Path, help="Optional JSON file output path.")
    args = parser.parse_args()
    result = check_environment(args)
    if args.out:
        save(args.out, result)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
