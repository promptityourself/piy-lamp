"""piy-save helper: the fixed, mechanical steps of /piy-save.

Run it from the project folder (the folder being saved):

  python piy_save.py check            is this its own project, and what changed this session?
  python piy_save.py notes            file paths the notes mention that don't exist
  python piy_save.py scan             keys or passwords in files that would be saved
  python piy_save.py save -m "..."    save point + upload (private GitHub copy if none yet)
  python piy_save.py save --local -m "..."   save point only, no upload

It never prints a key value. Exit code 0 = fine, anything else = read the output.
Test hook: PIY_SAVE_GH replaces the `gh` command (a stand-in for GitHub).
"""
import datetime
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

HEADER = "Read TODO.md first."
PROJECT_MARKERS = (".git", "CLAUDE.md", "TODO.md", "package.json", "mise.toml", "pyproject.toml")
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".next"}
MAX_FILE = 2_000_000
TEMP_NAME = re.compile(r"(^|[._-])(tmp|temp|scratch|test|debug|old|copy|backup)([._-]|\d|$)|\.(bak|log|orig|swp)$|~$", re.I)

EXAMPLE_MARK = re.compile(r"(?i)made[ -]up|\bexample\b|\bfake\b|\bdummy\b|\bsample\b|not a real")

KEY_PATTERNS = [
    ("Anthropic/OpenAI key", re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_\-]{20,}")),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})")),
    ("Replicate key", re.compile(r"\br8_[A-Za-z0-9]{30,}")),
    ("AWS key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Google key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("Stripe key", re.compile(r"\b[sr]k_(?:live|test)_[A-Za-z0-9]{16,}")),
    ("private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("age master key", re.compile(r"AGE-SECRET-KEY-1[0-9A-Z]{50,}")),
    ("password or key", re.compile(
        r"""(?i)[\w-]*(?:api[_-]?key|secret|token|password|passwd|pwd)[\w-]*["']?\s*[:=]\s*["']([^"'\s]{12,})["']""")),
    ("password or key", re.compile(
        r"""(?m)^\s*(?:export\s+)?[A-Z0-9_]*(?:KEY|SECRET|TOKEN|PASSWORD)[A-Z0-9_]*\s*=\s*([^\s"'$]{12,})\s*$""")),
]


def out(line=""):
    print(line, flush=True)


def git(*args, check=False, cwd=None):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    r = subprocess.run(["git", "-c", "core.quotepath=false", *args], cwd=cwd or Path.cwd(),
                       capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    if check and r.returncode:
        raise SystemExit(f"git {args[0]} failed: {last_line(r)}")
    return r


def last_line(r):
    lines = [l.strip() for l in (r.stderr + "\n" + r.stdout).splitlines() if l.strip()]
    text = "\n".join(lines)
    if "[rejected]" in text:
        return "GitHub has newer work from somewhere else. Nothing was overwritten."
    errors = [l for l in lines if l.lower().startswith(("fatal:", "error:"))]
    if errors:
        return errors[0]
    return lines[-1] if lines else f"exit code {r.returncode}"


def root():
    return Path.cwd().resolve()


def own_git(p):
    return (p / ".git").exists()


# ---------- check ----------

def parent_project(p):
    """The folder above p that is itself a project, if any (stops below the home folder)."""
    home = Path.home().resolve()
    for parent in p.parents:
        if parent == home or parent == parent.parent:
            break
        if any((parent / m).exists() for m in PROJECT_MARKERS):
            return parent
    if not own_git(p):
        r = git("rev-parse", "--show-toplevel")
        if r.returncode == 0 and r.stdout.strip():
            return Path(r.stdout.strip()).resolve()
    return None


def has_remote(p):
    return bool(git("remote", cwd=p).stdout.strip())


def unpushed(p):
    """Number of save points not on GitHub yet, or None if there is no upload target."""
    if not own_git(p) or not has_remote(p):
        return None
    if git("rev-parse", "--verify", "-q", "HEAD", cwd=p).returncode:
        return 0
    r = git("rev-list", "--count", "@{u}..HEAD", cwd=p)
    if r.returncode:
        return None  # no upstream: never uploaded
    return int(r.stdout.strip() or 0)


def session_files(p, limit=50):
    """Files changed in save points made since TODO.md last changed (the last /piy-save)."""
    last = git("log", "-1", "--format=%H", "--", "TODO.md", cwd=p).stdout.strip()
    rng = [f"{last}..HEAD"] if last else ["-n", str(limit), "HEAD"]
    r = git("log", "--name-only", "--format=", *rng, cwd=p)
    files = []
    for f in r.stdout.splitlines():
        if f.strip() and f not in files:
            files.append(f)
    return files[:limit]


def cmd_check():
    p = root()
    out(f"project: {p.name} ({p})")
    parent = parent_project(p)
    if parent:
        out(f"status: nested - this folder is inside another project: {parent}")
        return 0  # a normal answer, not an error: the status line says what to do
    if own_git(p):
        changes = [l for l in git("status", "--porcelain", "-uall", cwd=p).stdout.splitlines() if l.strip()]
        ahead = unpushed(p)
        remote = git("remote", "get-url", "origin", cwd=p).stdout.strip()
    else:
        changes, ahead, remote = ["(no save points yet)"], None, ""
    out(f"github: {remote or 'none yet'}")
    if not changes and ahead == 0:
        # Work is often saved and uploaded during the session. That is no reason to skip
        # the housekeeping, so this answer says "go on", never "stop".
        out("status: already-saved - the work is saved and uploaded, but the housekeeping still runs:")
        out("  go on with clean-up, notes, the two lists and TODO.md (steps 2 to 6)")
        session = session_files(p)
        if session:
            out("files saved since the last /piy-save (this session's work):")
            for f in session:
                out(f"  {f}")
            maybe = [f for f in session if TEMP_NAME.search(Path(f).name) and (p / f).exists()]
            if maybe:
                out("saved files that look like leftovers (check them):")
                for f in maybe:
                    out(f"  {f}")
        return 0
    out("status: needs-save")
    if ahead:
        out(f"save points not uploaded yet: {ahead}")
    if changes:
        out("changed or new files:")
        for l in changes:
            out(f"  {l}")
        maybe = [l[3:] for l in changes if l.startswith("??") and TEMP_NAME.search(Path(l[3:]).name)]
        if maybe:
            out("new files that look like leftovers (check them):")
            for f in maybe:
                out(f"  {f}")
    return 0


# ---------- notes ----------

def looks_like_path(s):
    if not s or " " in s or len(s) > 200 or re.search(r"[<>*${}|?]|://|^[-@#]|^/[\w-]+$", s):
        return False
    return ("/" in s or "\\" in s or re.search(r"^[\w.-]+\.[A-Za-z][\w]{0,5}$", s)) and not re.match(r"^\d", s)


def cmd_notes():
    p = root()
    problems = 0
    claude = p / "CLAUDE.md"
    if not claude.exists():
        out("CLAUDE.md: missing")
        problems += 1
    else:
        text = claude.read_text(encoding="utf-8", errors="replace")
        first = next((l.strip() for l in text.splitlines() if l.strip()), "")
        if first != HEADER:
            out(f'CLAUDE.md: does not start with "{HEADER}"')
            problems += 1
        for section in ("Decided", "Tried, didn't work"):
            pattern = re.escape(section).replace("'", "['’]")
            if not re.search(rf"(?im)^#+\s*{pattern}\s*$", text):
                out(f'CLAUDE.md: no "{section}" list')
                problems += 1
    if not (p / "TODO.md").exists():
        out("TODO.md: missing")
        problems += 1
    scripts = set()
    pkg = p / "package.json"
    if pkg.exists():
        import json
        try:
            scripts = set(json.loads(pkg.read_text(encoding="utf-8")).get("scripts", {}))
        except Exception:
            pass
    for name in ("CLAUDE.md", "README.md", "TODO.md", "notes.md"):
        f = p / name
        if not f.exists():
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        seen = set()
        for span in re.findall(r"`([^`\n]+)`", text):
            span = span.strip()
            m = re.match(r"npm run ([\w:-]+)", span)
            if m and m.group(1) not in scripts and span not in seen:
                seen.add(span)
                out(f"{name}: mentions `{span}` but package.json has no such script")
                problems += 1
            if not looks_like_path(span) or span in seen:
                continue
            seen.add(span)
            target = Path(os.path.expandvars(os.path.expanduser(span.replace("%APPDATA%", os.environ.get("APPDATA", "%APPDATA%")))))
            if not target.is_absolute():
                target = p / target
            if not target.exists() and not (p / Path(span).name).exists() and not (p.parent / span).exists():
                out(f"{name}: mentions `{span}` but it does not exist")
                problems += 1
    if not problems:
        out("notes: no problems found")
    return 1 if problems else 0


# ---------- scan ----------

def files_to_save(p):
    if own_git(p):
        r = git("ls-files", "-co", "--exclude-standard", "-z", cwd=p)
        names = [n for n in r.stdout.split("\0") if n]
        return [p / n for n in names if (p / n).is_file()]
    found = []
    for dirpath, dirnames, filenames in os.walk(p):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        found += [Path(dirpath) / f for f in filenames]
    return found


def plausible(kind, value):
    if kind != "password or key":
        return True
    low = value.lower()
    if any(w in low for w in ("example", "your", "placeholder", "xxxx", "changeme", "piy-sops", "process.env", "getenv")):
        return False
    return bool(re.search(r"[A-Za-z]", value) and re.search(r"\d", value))


def find_keys(text):
    """[(line number, kind)] - never the value."""
    hits = []
    for kind, rx in KEY_PATTERNS:
        for m in rx.finditer(text):
            value = m.group(m.lastindex or 0)
            line = text[text.rfind("\n", 0, m.start()) + 1:text.find("\n", m.end()) % (len(text) + 1)]
            if EXAMPLE_MARK.search(line):
                continue  # a made-up example on a teaching page; real saved keys are found by piy-sops
            if plausible(kind, value):
                hits.append((text.count("\n", 0, m.start()) + 1, kind))
    return sorted(set(hits))


def scan_files(p):
    hits = []
    for f in files_to_save(p):
        try:
            if f.stat().st_size > MAX_FILE:
                continue
            data = f.read_bytes()
        except OSError:
            continue
        if b"\0" in data[:4096]:
            continue
        for line, kind in find_keys(data.decode("utf-8", "replace")):
            hits.append((f.relative_to(p).as_posix(), line, kind))
    return hits


def scan_unuploaded_history(p):
    """Keys inside save points that would be uploaded now."""
    if not own_git(p) or git("rev-parse", "--verify", "-q", "HEAD", cwd=p).returncode:
        return []
    # Only save points that exist on no remote (never uploaded anywhere).
    log = git("log", "-p", "--no-color", "--no-ext-diff", "--format=@@commit %h", "HEAD", "--not", "--remotes",
              cwd=p).stdout
    hits, commit = set(), "?"
    for line in log.splitlines():
        if line.startswith("@@commit "):
            commit = line.split()[1]
        elif line.startswith("+") and not line.startswith("+++"):
            for _, kind in find_keys(line[1:]):
                hits.add((commit, kind))
    return sorted(hits)


def piy_sops_check(p):
    """The user's saved keys, searched by exact value with `piy-sops check`.

    Returns (lines to show, problem found). piy-sops prints names and places, never values.
    """
    if os.environ.get("PIY_SAVE_NO_SOPS"):
        return [], False
    launcher = Path.home() / "piy-projects" / "piy-sops" / "bin" / ("piy-sops.cmd" if os.name == "nt" else "piy-sops")
    found = shutil.which("piy-sops.cmd") or shutil.which("piy-sops")
    if found:
        cmd = [found]
    elif launcher.exists():
        cmd = [str(launcher)]
    else:
        return ["SAVED KEYS: not checked (piy-sops not found)"], False
    try:
        r = subprocess.run([*cmd, "check", str(p)], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=300)
    except (OSError, subprocess.TimeoutExpired) as e:
        return [f"SAVED KEYS: not checked ({e})"], False
    lines = []
    for l in r.stdout.splitlines():
        m = re.match(r"\s+- (.+?): (project file|Git/GitHub history): (.+)$", l)
        if not m:
            continue
        name, label, where = m.groups()
        if label == "project file":
            try:
                where = Path(where).resolve().relative_to(p).as_posix()
            except ValueError:
                pass
            lines.append(f"SAVED KEY: {name} is in {where} - value not shown")
        else:
            lines.append(f"SAVED KEY IN OLD SAVE POINTS: {name} ({where}) - replace this key")
    if "Security check of" not in r.stdout:
        return [f"SAVED KEYS: not checked ({last_line(r)})"], False
    return lines, bool(lines)


def cmd_scan():
    p = root()
    hits = scan_files(p)
    for path, line, kind in hits:
        out(f"KEY: {path} line {line} ({kind}) - value not shown")
    old = scan_unuploaded_history(p)
    for commit, kind in old:
        out(f"KEY IN SAVE POINT: {commit} ({kind}) - not uploaded yet")
    sops_lines, sops_hit = piy_sops_check(p)
    for l in sops_lines:
        out(l)
    if sops_hit:
        return 1
    if not hits and not old:
        out("scan: no keys or passwords found")
        return 0
    return 1


# ---------- save ----------

def ensure_header(p):
    claude = p / "CLAUDE.md"
    text = claude.read_text(encoding="utf-8") if claude.exists() else ""
    first = next((l.strip() for l in text.splitlines() if l.strip()), "")
    if first != HEADER:
        claude.write_text(f"{HEADER}\n\n{text}" if text else f"{HEADER}\n", encoding="utf-8")


def gh_command():
    custom = os.environ.get("PIY_SAVE_GH")
    return [t.strip('"') for t in shlex.split(custom, posix=False)] if custom else ["gh"]


def run_gh(*args, p):
    try:
        return subprocess.run([*gh_command(), *args], cwd=p, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=180)
    except (OSError, subprocess.TimeoutExpired) as e:
        return subprocess.CompletedProcess(args, 1, "", str(e))


def upload(p):
    if has_remote(p):
        r = git("push", "-u", "origin", "HEAD", cwd=p)
        if r.returncode:
            out(f"upload failed: {last_line(r)}")
            return 4
        out(f"uploaded: {git('remote', 'get-url', 'origin', cwd=p).stdout.strip()}")
        return 0
    r = run_gh("repo", "create", p.name, "--private", "--source", ".", "--remote", "origin", "--push", p=p)
    if r.returncode:
        out(f"upload failed: could not make the GitHub copy: {last_line(r)}")
        return 4
    v = run_gh("repo", "view", p.name, "--json", "isPrivate", "-q", ".isPrivate", p=p)
    if v.stdout.strip().lower() != "true":
        out("WARNING: the new GitHub copy is not confirmed private - check it now")
        return 5
    out(f"made a private GitHub copy and uploaded: {git('remote', 'get-url', 'origin', cwd=p).stdout.strip()}")
    return 0


def cmd_save(messages, local=False):
    if not messages:
        raise SystemExit('save needs a message: save -m "one plain sentence"')
    p = root()
    parent = parent_project(p)
    if parent:
        out(f"not saved: this folder is inside another project: {parent}")
        return 2
    if not own_git(p):
        git("init", "-q", "-b", "main", cwd=p, check=True)
    ensure_header(p)
    hits = scan_files(p)
    if hits:
        for path, line, kind in hits:
            out(f"not saved: KEY in {path} line {line} ({kind}) - take it out first")
        return 1
    if scan_unuploaded_history(p):
        # The files are clean now, but a save point that never left this computer still
        # holds a key. Merge those save points into one: every file stays as it is.
        pending = git("rev-list", "--reverse", "HEAD", "--not", "--remotes", cwd=p).stdout.split()
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        # A local backup of the old save points (never uploaded: Git doesn't push this name).
        git("update-ref", f"refs/piy-save/backup-{stamp}", "HEAD", cwd=p, check=True)
        before = git("rev-parse", "--verify", "-q", f"{pending[0]}^", cwd=p)
        if before.returncode == 0:
            git("reset", "-q", "--soft", before.stdout.strip(), cwd=p, check=True)
        else:
            git("update-ref", "-d", "HEAD", cwd=p, check=True)
        out(f"key taken out: merged {len(pending)} save points that were not uploaded yet into one "
            "(uploaded save points stay as they are)")
    git("add", "-A", cwd=p, check=True)
    if git("diff", "--cached", "--quiet", cwd=p).returncode:
        args = []
        for m in messages:
            args += ["-m", m]
        git("commit", "-q", *args, cwd=p, check=True)
        out(f"saved: {git('log', '-1', '--format=%h %s', cwd=p).stdout.strip()}")
    else:
        out("saved: nothing new to save, uploading what is there")
    old = scan_unuploaded_history(p)
    if old:
        for commit, kind in old:
            out(f"not uploaded: a key ({kind}) is in save point {commit}")
        return 1
    if local:
        out("not uploaded: saved on this computer only (as asked)")
        return 0
    return upload(p)


def main(argv):
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    if argv[:1] == ["check"]:
        return cmd_check()
    if argv[:1] == ["notes"]:
        return cmd_notes()
    if argv[:1] == ["scan"]:
        return cmd_scan()
    if argv[:1] == ["save"]:
        rest, messages, local = argv[1:], [], False
        while rest:
            if rest[0] == "--local":
                local, rest = True, rest[1:]
            elif rest[0] == "-m" and len(rest) >= 2:
                messages.append(rest[1])
                rest = rest[2:]
            else:
                break
        return cmd_save(messages, local)
    out(__doc__ or "")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
