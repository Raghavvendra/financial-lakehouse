"""Read-only review of the FL002 development repository. Python 3.10+.

Check working-tree contents for tracked and visible untracked files from the
project root. This script does not execute notebooks, contact a remote, or
print matched data. Review staged changes separately before committing.
Extend WANTED deliberately when adding files. Pattern checks have blind spots.
"""
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote

BOOKS = (
    "FL002_01_Register", "FL002_02_Bronze",
    "silver/FL002_17_Silver_Payments", "silver/FL002_18_Silver_Merchant_SCD2",
    "silver/FL002_19_Silver_Settlement_Reconciliation", "gold/FL002_20_Gold_Publication",
)
WANTED = {".gitignore", "databricks.yml", "resources/fl002_output.schema.yml",
          "resources/financial_lakehouse_002_end_to_end.job.yml",
          *(f"src/{name}.ipynb" for name in BOOKS)}
WANTED.update({
    ".github/workflows/repository-checks.yml",
    "README.md", "docs/architecture.md", "docs/runbook.md",
    "docs/evidence/replay-validation.md", "sql/verify_replay.sql",
    "tests/check_repository.py",
    "requirements-test.txt", "tests/test_reconciliation.py",
})
RULES = {
    "possible credential": r"""\b(?:dapi[a-z\d]{20,}|gh[pousr]_[a-z\d_]{20,}|github_pat_[\w]{20,}|(?:AKIA|ASIA)[A-Z0-9]{16}|eyJ[\w-]{10,}\.[\w-]+\.[\w-]+)\b|-----BEGIN [A-Z ]*PRIVATE KEY-----|bearer\s+\S{10,}|[?&]sig=|https?://[^/\s]+:[^/\s]+@""",
    "credential field": r"""\b(?:databricks_token|password|passwd|client[_-]?secret|api[_-]?key|accountkey|access[_-]?token|refresh[_-]?token|token|secret[_-]?access[_-]?key)\b["']?\s*[:=]\s*["']?[^\s"']+""",
    "email": r"[\w.+-]+@[\w.-]+\.[a-z]{2,}",
    "personal path": r"(?:/(?:Workspace/)?Users/|/home[/]|[a-z]:[\\/]+Users[\\/]+|/mnt/[a-z]/Users[/])",
    "workspace address or link": r"(?:[\w.-]+\.(?:azuredatabricks\.net|cloud\.databricks\.com|gcp\.databricks\.com)|/jobs/\d{5,}|/runs/\d{5,})",
    "user-specific dev schema": r"\bdev_\w+_fl002_bundle_dev\b",
    "possible embedded identity or run ID": r"""\b(?:user_?id|workspace_?id|job_?id|run_?id|creator_?user_?name|user_?name|author|lastModifiedBy)\b["']?\s*[:=]\s*["']?(?:\d{6,}|[A-Za-z][\w.-]{2,}["'])""",
}
RULES = {label: re.compile(pattern, re.I) for label, pattern in RULES.items()}
old = re.compile(r"\bworkspace\s*\.\s*default\b", re.I)
issues = set()
notes = set()


def git(*args, allow_missing=False):
    result = subprocess.run(["git", "--no-optional-locks", *args],
                            capture_output=True, check=False)
    if allow_missing and result.returncode == 1:
        return b""
    if result.returncode:
        raise SystemExit("STOP: Git check failed. Confirm the current project directory.")
    return result.stdout


def scan(where, text):
    value = unquote(text)
    for label, rule in RULES.items():
        if rule.search(value):
            issues.add(f"{where} | {label}")


def inspect_notebook(name, text):
    short = Path(name).stem
    data = json.loads(text)
    cells = data["cells"]
    if not isinstance(cells, list) or not cells:
        raise ValueError()
    meta = {k: v for k, v in data.items() if k != "cells"}
    scan(short + " metadata", json.dumps(meta, ensure_ascii=False))
    metadata = data.get("metadata", {})
    vendor = metadata.get("application/vnd.databricks.v1+notebook", {}) or {}
    if metadata.get("widgets") or (isinstance(vendor, dict) and vendor.get("widgets")):
        issues.add(f"{short} metadata | review saved widget state")
    code_cells = 0
    for n, cell in enumerate(cells, 1):
        loc = f"{short} cell {n}"
        source = "".join(cell["source"])
        kind = cell["cell_type"]
        scan(loc, source)
        scan(loc + " metadata", json.dumps({k:v for k,v in cell.items()
              if k not in ("outputs","source","attachments")}, ensure_ascii=False))
        if cell.get("outputs") or cell.get("execution_count") is not None:
            issues.add(loc + " | saved output or execution count")
        if cell.get("attachments"):
            issues.add(loc + " | embedded attachment")
        if kind == "code" and not source.lstrip().startswith("%md"):
            code_cells += 1
            if old.search(source.replace(chr(96), "")) or re.search(r"/Volumes/[\w.-]+/",source):
                issues.add(loc + " | check fixed data location in code")
        elif old.search(source.replace(chr(96), "")):
            notes.add(loc + " | old schema in documentation")
    if not code_cells:
        raise ValueError()


def main():
    if git("rev-parse", "--show-prefix").strip():
        raise SystemExit("STOP: Run at the top of financial-lakehouse-002.")
    paths = git("ls-files", "--cached", "--others", "--exclude-standard", "-z")
    candidates = set(paths.decode().split("\0")) - {""}
    print(f"Git candidates: {len(candidates)} | expected: {len(WANTED)}")
    if candidates != WANTED:
        print(f"Unexpected: {len(candidates-WANTED)} | missing: {len(WANTED-candidates)}")
        raise SystemExit("STOP: Review git status locally. Unexpected filenames withheld.")
    for probe in (".databricks/bundle/dev/state.json",".databrickscfg",".env",".env.local","backup.zip"):
        if not git("check-ignore","--",probe,allow_missing=True):
            issues.add("Ignore rule missing for " + probe)
    count = 0
    for name in sorted(candidates):
        p = Path(name)
        if p.resolve() != p.absolute() or not p.is_file() or p.stat().st_size > 10_000_000:
            issues.add(name + " | linked, large, or unavailable file, skipped")
            continue
        try:
            text = p.read_text(encoding="utf-8-sig")
            if p.suffix == ".ipynb":
                inspect_notebook(name, text)
                count += 1
            else:
                if p.suffix == ".md":
                    for href in re.findall(r"\]\(([^)]+)\)", text):
                        if href.startswith(("https://", "http://", "#")):
                            continue
                        target = (p.parent / unquote(href.split("#")[0])).resolve()
                        if (not target.is_relative_to(Path.cwd()) or
                                target.relative_to(Path.cwd()).as_posix() not in WANTED):
                            issues.add(name + " | invalid local documentation link")
                for i, line in enumerate(text.splitlines(), 1):
                    scan(f"{name} line {i}", line)
                    if p.suffix in (".yml", ".yaml") and "/Volumes/" in line:
                        if name == "databricks.yml" and line.strip() == "landing_file: /Volumes/workspace/default/fl001_landing/fl001.zip":
                            notes.add("databricks.yml | expected dev input volume")
                        else:
                            issues.add(f"{name} line {i} | review data location")
        except (OSError, ValueError, AttributeError, KeyError, TypeError, RecursionError):
            issues.add(name + " | unable to read or parse")
    print(f"Notebooks inspected: {count}/6")
    for label, findings in (("NOTE", notes),("REVIEW",issues)):
        for finding in sorted(findings):
            print(label, finding)
    print(f"Review findings: {len(issues)} | Notes: {len(notes)}")
    print("Read-only working tree check complete.")
    return int(bool(issues))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, UnicodeError, RuntimeError):
        sys.exit("STOP: Local check failed. Review paths and Git availability.")
