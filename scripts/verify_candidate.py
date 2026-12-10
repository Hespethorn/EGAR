"""Local-only EGAR verification. No network, no Git push, no public release."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = {"trajectories": 15, "events": 33, "passed": 15, "failed": 0}
LINK = re.compile(r"\]\(([^)\s]+)\)")

def sha256(data):
    return hashlib.sha256(data).hexdigest()

def local_links():
    files = [ROOT / "README.md", ROOT / "AGENTS.md"]
    for sub in ("blogs", "docs", "evidence", "examples", "templates"):
        files.extend(sorted((ROOT / sub).rglob("*.md")))
    checked = 0
    errors = []
    for file in files:
        content = file.read_text(encoding="utf-8")
        # Simple inline Markdown link targets; not a full Markdown parser.
        for target in LINK.findall(content):
            parsed = urlsplit(target)
            if parsed.scheme or parsed.netloc or not parsed.path:
                continue
            path = (file.parent / unquote(parsed.path)).resolve()
            checked += 1
            if not path.is_relative_to(ROOT) or not path.exists():
                errors.append(str(file.relative_to(ROOT)) + ": " + target)
    if errors:
        raise ValueError("broken/out-of-tree local links: " + "; ".join(errors))
    if len(list((ROOT / "blogs").glob("[0-9][0-9]-*.md"))) != 15:
        raise ValueError("expected 15 blog articles")
    return {"markdown_files": len(files), "local_links_checked": checked}

def main():
    if sys.version_info < (3, 10):
        raise SystemExit("Python 3.10+ required")
    if not shutil.which("git"):
        raise SystemExit("Git required")
    logs = Path(tempfile.mkdtemp(prefix="egar-check-"))
    report = {"classification": "DEVELOPMENT_ONLY", "status": "INCOMPLETE",
              "environment": {"python": sys.version.split()[0],
                              "sqlite": sqlite3.sqlite_version},
              "checks": {}, "release_authorized": False}
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")

    def run(label, command):
        p = subprocess.run(command, cwd=ROOT, env=env, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, check=False)
        (logs / (label + ".log")).write_bytes(p.stdout)
        report["checks"][label] = {"command": command, "exit_code": p.returncode,
                                   "log_sha256": sha256(p.stdout)}
        print("===== " + label + " =====", flush=True)
        print(p.stdout.decode("utf-8", errors="replace"), end="", flush=True)
        if p.returncode:
            raise RuntimeError(label + " failed")

    try:
        report["environment"]["git"] = subprocess.check_output(
            ["git", "--version"], text=True).strip()
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT,
                              capture_output=True, text=True)
        report["tested_head"] = head.stdout.strip() if head.returncode == 0 else None
        dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"],
                               cwd=ROOT, capture_output=True, text=True)
        report["working_tree_clean"] = (not dirty.stdout) if dirty.returncode == 0 else None
        report["documentation"] = local_links()
        run("unit_tests", [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"])
        run("local_example", [sys.executable, "-m", "examples.local_fixture"])
        out = logs / "sqlite-results.json"
        run("sqlite_replay", [sys.executable, "examples/ivm_replay/sqlite_baseline.py",
                              "examples/ivm_replay/matrix.json", str(out)])
        data = json.loads(out.read_text())
        if any(data.get(k) != v for k, v in EXPECTED.items()):
            raise RuntimeError("unexpected bounded SQLite result")
        report["sqlite"] = dict(EXPECTED, result_sha256=sha256(out.read_bytes()))
        report["node"] = {"status": "SKIPPED_OPTIONAL"}
        if shutil.which("node"):
            version = subprocess.check_output(["node", "--version"], text=True).strip()
            report["node"]["version"] = version
            major = re.match(r"v(\d+)", version)
            if major and int(major.group(1)) >= 18:
                run("node_replay", ["node", "examples/ivm_replay/replay.mjs"])
                report["node"]["status"] = "PASS"
        report["status"] = "PASS"
        print("EGAR_CANDIDATE_CHECK_PASS", flush=True)
    except BaseException as exc:
        report["status"] = "FAIL"
        report["error"] = str(exc)
        raise
    finally:
        encoded = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()
        (logs / "report.json").write_bytes(encoded)
        print("VERIFICATION_DIR", logs)
        print("REPORT_SHA256", sha256(encoded))

if __name__ == "__main__":
    main()
