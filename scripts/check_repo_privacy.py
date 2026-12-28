"""Check exact staged Git blobs, not working-tree files. Manual review still required."""
import hashlib
import re
import subprocess
from pathlib import PurePosixPath

IMAGE_SHA256 = {'docs/screenshots/risen-logistics-workbench.png': 'be02832079ac774900d8abaec5321fc14e3d5e194eac8d0eeb50e4c7de9486c7', 'docs/screenshots/risen-experts-demo.png': 'b5a52bd1e5d3fbbe1e427b333af32358f9088df2b01c9e31a64042c45d1cb10e', 'docs/screenshots/risen-automation-demo.png': '6df074295fd800341b86befc43b25a9cc7c8ddd6e77f554a49cd986c9aa4f72f'}
ALLOWED_SUFFIXES = {".py", ".js", ".cjs", ".css", ".html", ".yaml", ".csv", ".json", ".md", ".txt", ".cmd"}
ALLOWED_ROOT = {".gitignore", "README.md", "ENTERPRISE-LICENSE.md", "launch.py", "requirements.txt", "requirements-dev.txt"}
ALLOWED_DIRS = {"freight", "plugin", "samples", "docs", "tools", "tests", "scripts", "licenses"}
DENIED = {".runtime", ".venv", "venv", "node_modules", "__pycache__", "work", "build", "deliverables", "artifacts", "uploads", "exports", "backups", "private-data", "customer-data", "employee-data", "business-data", "data"}
SECRET_PATTERNS = [
    rb"gh[pousr]_[A-Za-z0-9]{20,}",
    rb"github_pat_[A-Za-z0-9_]{20,}",
    rb"sk-[A-Za-z0-9_-]{24,}",
    rb"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    rb"AKIA[A-Z0-9]{16}",
]


def main():
    records = subprocess.check_output(["git", "ls-files", "--stage", "-z"]).split(b"\0")
    scanned = 0
    problems = []
    for record in filter(None, records):
        meta, name = record.split(b"\t", 1)
        mode, obj, stage = meta.decode("ascii").split()
        path = name.decode("utf8")
        parts = PurePosixPath(path).parts
        if stage != "0" or mode not in {"100644", "100755"}:
            problems.append((path, "unmerged or nonregular"))
            continue
        if any(part.lower() in DENIED or part.startswith(".env") for part in parts):
            problems.append((path, "runtime or private directory"))
            continue
        blob = subprocess.check_output(["git", "cat-file", "blob", obj])
        if path in IMAGE_SHA256:
            if hashlib.sha256(blob).hexdigest() != IMAGE_SHA256[path]:
                problems.append((path, "unreviewed screenshot"))
            scanned += 1
            continue
        allowed = (path in ALLOWED_ROOT or len(parts) == 1 and PurePosixPath(path).suffix == ".cmd" or
                   len(parts) >= 2 and parts[0] in ALLOWED_DIRS and PurePosixPath(path).suffix in ALLOWED_SUFFIXES)
        if not allowed:
            problems.append((path, "not an allowed source/doc path"))
            continue
        if b"\0" in blob or len(blob) > 5_000_000:
            problems.append((path, "binary or unexpectedly large source"))
            continue
        try:
            blob.decode("utf8")
        except UnicodeDecodeError:
            problems.append((path, "not UTF-8"))
            continue
        if any(re.search(pattern, blob) for pattern in SECRET_PATTERNS):
            problems.append((path, "credential-like content"))
        scanned += 1
    for path, reason in problems:
        print(f"BLOCK {path}: {reason}")
    print(f"Scanned {scanned} staged files; {len(problems)} issue(s). Manual data/screenshot review still required.")
    return bool(problems)


if __name__ == "__main__":
    raise SystemExit(main())
