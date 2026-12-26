"""Writes the SHA-256 fingerprint of every file INSTALL.md uses into its fingerprint list.

Run after every change, before saving:  mise exec -- python dev/fingerprints.py
Hashes the files exactly as Git stores them (what GitHub's download contains).
Use --check to only compare (exit code 1 if the list is out of date).
"""
import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FOLDERS = ("genie/", "sops/", "aladin/")
START, END = "<!-- fingerprints start -->", "<!-- fingerprints end -->"


def tracked():
    out = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z", *FOLDERS],
                         capture_output=True, check=True).stdout
    return sorted(p for p in out.decode().split("\0") if p)


def fingerprint(path):
    # The working copy must match what Git stores (.gitattributes turns off line-ending changes).
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def table():
    rows = ["| File | SHA-256 |", "|---|---|"]
    rows += [f"| `{p}` | `{fingerprint(p)}` |" for p in tracked()]
    return "\n".join(rows)


CODE = re.compile(r"^Check code: [0-9a-f]{8,16}\.$", re.M)


def with_check_code(text):
    """A short code from the whole file (its own line left out), shown at the top.

    The agent reads it out from the copy it follows; the student compares it with the code at
    the top of the copy they had checked in the web chat. Any change to the file changes it.
    """
    blank = CODE.sub("Check code: ________________.", text)
    code = hashlib.sha256(blank.encode("utf-8")).hexdigest()[:16]
    return CODE.sub(f"Check code: {code}.", text)


def main(argv):
    install = ROOT / "INSTALL.md"
    text = install.read_text(encoding="utf-8")
    new = re.sub(re.escape(START) + r".*?" + re.escape(END),
                 lambda _: f"{START}\n{table()}\n{END}", text, flags=re.S)
    new = with_check_code(new)
    if "--check" in argv:
        print("fingerprints: up to date" if new == text else "fingerprints: OUT OF DATE")
        return 0 if new == text else 1
    if new != text:
        install.write_bytes(new.encode("utf-8"))
    print(f"fingerprints: {len(tracked())} files")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
