"""Check the exact Git index for common privacy mistakes in this distribution."""
import argparse
from pathlib import Path
import re
import subprocess
import sys

HOME = re.compile(r"(?i)(?:/(?:users|home)/|[a-z]:/users/)(?!(?:demo|example)(?![\w.-]))[\w.-]+")
EMAIL = re.compile(r"(?i)\b[\w.+-]+@([\w.-]+\.[a-z]{2,})\b")
DIR = re.compile(r"(?i)\b[\w.-]+-(?:notes|uxkit|design|agent-kit)\b")
FIXTURES = {"release-notes", "dev-notes", "ant-design", "sample-notes", "site-notes",
            "plan-notes", "old-notes", "p-notes", "x-notes", "s-notes", "xxx-notes",
            "acme-notes", "acme-design", "acme-uxkit", "bad-uxkit"}


def reasons(text, private=()):
    text = text.casefold().replace(chr(92), "/")
    if HOME.search(text):
        yield "home path"
    if any(d not in {"example.org", "example.com", "example.net", "pytest.fixture", "pytest.mark.skip"}
           for d in EMAIL.findall(text)):
        yield "email"
    if any(d not in FIXTURES for d in DIR.findall(text)):
        yield "project directory"
    if any(term in text for term in private):
        yield "local denylist"


def git(*args):
    return subprocess.check_output(["git", *args])


def check(message=None):
    local = Path(git("rev-parse", "--git-common-dir").decode().strip()) / "private-terms.txt"
    terms = [s.strip().casefold() for s in local.read_text(encoding="utf8").splitlines()
             if s.strip()] if local.exists() else []
    bad = 0
    if message:
        issues = list(reasons(message.read_text(encoding="utf8"), terms))
        if issues:
            print("Commit message blocked:", ", ".join(issues))
        return int(bool(issues))
    entries = git("ls-files", "--stage", "-z").split(b"\0")
    for entry in filter(None, entries):
        meta, raw = entry.split(b"\t", 1)
        mode, oid, stage = meta.split()
        path = raw.decode("utf8", "replace")
        if mode not in (b"100644", b"100755") or stage != b"0":
            print("Blocked link, submodule or unresolved index entry")
            bad += 1
            continue
        if list(reasons(path, terms)) or Path(path).name in {".env", "sdd-private.json", "private-terms.txt"}:
            print("Blocked private filename (redacted)")
            bad += 1
            continue
        try:
            data = git("cat-file", "blob", oid.decode()).decode("utf8")
            issues = list(reasons(data, terms))
            if "\0" in data:
                issues.append("binary content")
        except UnicodeDecodeError:
            issues = ["non-UTF8 file"]
        if issues:
            print("Blocked index blob", oid[:10].decode(), ", ".join(issues))
            bad += 1
    print("Public snapshot:", len(entries)-1, "entries,", bad, "blocked")
    return int(bool(bad))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--message", type=Path, help="check a commit message instead")
    sys.exit(check(parser.parse_args().message))
