"""piy-setup: the fixed, mechanical steps of piy-lamp's install and update.

The agent following INSTALL.md runs these. Every command is safe to run again.

  python piy_setup.py plan [<agent>]             what the install will add or change, in plain words
  python piy_setup.py copy-from <piy-lamp-dir> [--expect-install-sha <sha256 of the INSTALL.md you follow>]
                                                 check fingerprints, copy into piy-genie and piy-sops
  python piy_setup.py aladin <piy-lamp-dir> [--expect-install-sha <sha256>]
                                                 make the piy-aladin demo project (update: its checklist)
  python piy_setup.py init <agent> [--new "<cmd>"] [--continue "<cmd>"]
                                                 remember which agent the user has (claude, codex, ...)
  python piy_setup.py rules [--file <path>]      write the rules block into the agent's rules file
  python piy_setup.py shell                      the piy-genie and piy-open commands, and PATH
  python piy_setup.py claude-extras              status line and skills for Claude Code
  python piy_setup.py check                      the final checklist (exit code 0 = all core pieces fine)
  python piy_setup.py welcome                    open the welcome page in the browser
  python piy_setup.py welcome-link <link>        remember where Claude Code saved it on claude.ai
  python piy_setup.py log "<what was done>"      add a line to piy-genie's install log
  python piy_setup.py uninstall                  take out what piy-lamp added (keeps projects and keys)

Never touches the user's keys, projects, or anything outside the piy-lamp blocks.
Every change is written to ~/piy-projects/piy-genie/install-log.md.
PIY_HOME (tests and rehearsals) moves everything into another folder and leaves the
computer's own settings (PATH, PowerShell) alone.
Part of piy-lamp. Updated by piy-lamp: don't edit it here.
"""
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HOME = Path(os.environ.get("PIY_HOME", Path.home()))
SANDBOX = bool(os.environ.get("PIY_HOME"))
PROJECTS = HOME / "piy-projects"
HUB = PROJECTS / "piy-genie"
SOPS = PROJECTS / "piy-sops"
SETTINGS = HUB / "piy-genie.json"
LOG = HUB / "install-log.md"
START, END = "<!-- piy-lamp rules start -->", "<!-- piy-lamp rules end -->"
SH_START, SH_END = "# >>> piy-lamp >>>", "# <<< piy-lamp <<<"
WINDOWS = sys.platform == "win32"

AGENTS = {
    "claude": {"new": "claude --name {name}", "continue": "claude --continue --name {name}",
               "rules": HOME / ".claude" / "CLAUDE.md"},
    "codex": {"new": "codex", "continue": "", "rules": HOME / ".codex" / "AGENTS.md"},
    "gemini": {"new": "gemini", "continue": "", "rules": HOME / ".gemini" / "GEMINI.md"},
}
CLAUDE_PLUGINS = ["typescript-lsp", "pyright-lsp", "frontend-design", "security-guidance"]


def say(line=""):
    print(line, flush=True)


def read_text(path):
    """A text file's content plus how it was stored, so it can be written back the same way.

    PowerShell 5.1 saves profiles as UTF-16 or UTF-8 with a BOM; editors may use CRLF. Rewriting
    them as plain UTF-8 would break accented text, so the original format is kept.
    """
    raw = path.read_bytes()
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        enc = "utf-16"
    elif raw.startswith(b"\xef\xbb\xbf"):
        enc = "utf-8-sig"
    else:
        enc = "utf-8"
        try:
            raw.decode("utf-8")
        except UnicodeDecodeError:
            import locale
            enc = locale.getpreferredencoding(False)
    text = raw.decode(enc, errors="replace")
    newline = "\r\n" if "\r\n" in text else "\n"
    return text.replace("\r\n", "\n"), (enc, newline)


def write_text(path, text, how=None):
    if how is None:  # a new file
        how = ("utf-8-sig", "\r\n") if path.suffix.lower() == ".ps1" else ("utf-8", "\n")
    enc, newline = how
    path.write_bytes(text.replace("\n", newline).encode(enc))


def read_json(path):
    text, how = read_text(path)
    return json.loads(text), how


def log(line, once=False):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    if not LOG.exists():
        LOG.write_text("# piy-genie install log\n\nWhat piy-lamp installed and changed on this computer.\n\n",
                       encoding="utf-8")
    if once and f": {line}\n" in LOG.read_text(encoding="utf-8"):
        return  # already noted, and nothing new happened
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    with LOG.open("a", encoding="utf-8") as f:
        f.write(f"- {stamp}: {line}\n")


def load_settings():
    try:
        return read_json(SETTINGS)[0]
    except (OSError, ValueError):
        return {}


def save_settings(data):
    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def today():
    return datetime.date.today().strftime("%Y%m%d")


def backup(path):
    """Keep a copy before changing a file that isn't ours."""
    if path.exists():
        copy = path.with_name(f"{path.name}.before-piy-lamp-{today()}")
        if not copy.exists():
            shutil.copy2(path, copy)


class BrokenMarkers(ValueError):
    pass


def check_markers(text, start, end, path):
    s, e = text.count(start), text.count(end)
    if (s, e) == (0, 0) or (s, e) == (1, 1) and text.index(start) < text.index(end):
        return
    raise BrokenMarkers(
        f"{path} has a damaged piy-lamp block (the lines '{start}' and '{end}' should each appear "
        "once, in that order). Nothing was changed, so none of the user's own text is lost. "
        "Show the user that part of the file, fix the marker lines with their OK, then run this again.")


def replace_block(text, block, start, end):
    """Put block between the markers, replacing an old block, or add it at the end."""
    new = f"{start}\n{block.strip()}\n{end}"
    pattern = re.compile(re.escape(start) + r".*?" + re.escape(end), re.S)
    if pattern.search(text):
        return pattern.sub(lambda _: new, text, count=1)
    return (text.rstrip() + "\n\n" if text.strip() else "") + new + "\n"


def write_block(path, block, start, end):
    path.parent.mkdir(parents=True, exist_ok=True)
    old, how = read_text(path) if path.exists() else ("", None)
    check_markers(old, start, end, path)
    new = replace_block(old, block, start, end)
    if new != old:
        if old and start not in old:
            backup(path)
        write_text(path, new, how)
        log(f"Wrote the piy-lamp block in {path}")
        return True
    return False


# ---------- copy-from ----------

def copy_file(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


FOLDERS = ("genie", "sops", "aladin")
HUB_NOTES = ("genie/AGENTS.md", "genie/CLAUDE.md", "genie/.gitignore")
MANIFEST = HUB / "tools" / "piy-lamp-files.txt"  # what piy-lamp placed last time


def verified_files(src):
    """The fingerprint list in INSTALL.md, checked against the download.

    Returns {relative path: Path}, or raises with a plain reason. Every file in genie/,
    sops/ and aladin/ must be listed and match; anything else means the download was changed.
    """
    rows = dict(re.findall(r"\| `([^`]+)` \| `([0-9a-f]{64})` \|",
                           (src / "INSTALL.md").read_text(encoding="utf-8")))
    if not rows:
        raise ValueError("INSTALL.md has no fingerprint list")
    found = {f.relative_to(src).as_posix() for folder in FOLDERS if (src / folder).is_dir()
             for f in (src / folder).rglob("*") if f.is_file()}
    extra = sorted(found - set(rows))
    if extra:
        raise ValueError("the download has files that aren't in the fingerprint list: " + ", ".join(extra))
    files = {}
    for rel in rows:
        parts = rel.split("/")
        if rel.startswith("/") or ":" in rel or "\\" in rel or ".." in parts or parts[0] not in FOLDERS:
            raise ValueError(f"the fingerprint list has a path that isn't allowed: {rel}")
    for rel, digest in rows.items():
        f = src / rel
        if f.is_symlink() or not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest() != digest:
            raise ValueError(f"{rel} is missing or doesn't match its fingerprint")
        files[rel] = f
    return files


def same_install_file(src, expect):
    """The download's INSTALL.md must be the very file the agent follows (and the user checked)."""
    if not expect:
        return True
    return hashlib.sha256((src / "INSTALL.md").read_bytes()).hexdigest() == expect.lower()


def cmd_copy_from(source, expect=None):
    src = Path(source).resolve()
    if not (src / "INSTALL.md").exists() or not (src / "genie").is_dir():
        say(f"That isn't a piy-lamp folder: {src}")
        return 1
    if not same_install_file(src, expect):
        say("STOP: nothing was copied, because the download's INSTALL.md is not the file you are "
            "following. Download both again, a few minutes apart if piy-lamp just changed.")
        return 1
    try:
        files = verified_files(src)
    except ValueError as problem:
        say(f"STOP: nothing was copied, because {problem}.")
        return 1
    changed, placed = [], []
    for rel, f in files.items():
        top, _, rest = rel.partition("/")
        if top == "genie":
            target = HUB / rest
        elif top == "sops":
            target = SOPS / rest
            if target.name == "keys.sops.json":
                continue  # the locked keys file is never touched
        else:
            continue  # aladin/ is copied by cmd_aladin
        placed.append(target.relative_to(HOME).as_posix())  # never cleaned up as "dropped"
        if target.exists() and (rel in HUB_NOTES or rel == "sops/.gitignore"):
            continue  # the hub's own notes are only made when missing, then they are the user's
        if not target.exists() or target.read_bytes() != f.read_bytes():
            changed.append(rel)
            copy_file(f, target)
    # Files an older piy-lamp put here but the new one no longer has.
    old = MANIFEST.read_text(encoding="utf-8").split() if MANIFEST.exists() else []
    for gone in sorted(set(old) - set(placed)):
        path = HOME / gone
        if path.is_file():
            path.unlink()
            changed.append(f"{gone} (removed: no longer part of piy-lamp)")
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text("\n".join(sorted(placed)) + "\n", encoding="utf-8")
    if not WINDOWS:
        (SOPS / "bin" / "piy-sops").chmod(0o755)
    (HUB / "explained").mkdir(exist_ok=True)
    if changed:
        log(f"Copied piy-lamp's files into {HUB} and {SOPS}: " + ", ".join(changed))
        say(f"Copied piy-lamp's files into {HUB} and {SOPS}. Changed:")
        for rel in changed:
            say(f"- {rel}")
    else:
        say("piy-lamp's files are already up to date: nothing changed.")
    return 0


# ---------- piy-aladin ----------

def cmd_aladin(source, expect=None):
    """Copies the demo project: everything on a fresh install, only its checklist on an update."""
    src = Path(source).resolve()
    if not same_install_file(src, expect):
        say("STOP: nothing was copied, because the download's INSTALL.md is not the file you are following.")
        return 1
    try:
        files = verified_files(src)
    except ValueError as problem:
        say(f"STOP: nothing was copied, because {problem}.")
        return 1
    aladin = PROJECTS / "piy-aladin"
    fresh = not aladin.exists()
    for rel, f in files.items():
        if rel.startswith("aladin/") and (fresh or rel == "aladin/CHECKLIST.md"):
            copy_file(f, aladin / rel[len("aladin/"):])
    log(f"{'Made' if fresh else 'Updated the checklist of'} the piy-aladin demo project")
    say(f"piy-aladin {'made' if fresh else 'checklist updated'}: {aladin}")
    return 0


# ---------- init ----------

def cmd_init(agent, new=None, cont=None):
    agent = agent.lower()
    known = AGENTS.get(agent, {})
    data = load_settings()
    same = data.get("agent") == agent
    data["agent"] = agent
    data["new"] = new or (data.get("new") if same else None) or known.get("new") or agent
    data["continue"] = cont if cont is not None else (
        (data.get("continue") if same else None) or known.get("continue", ""))
    if not same:
        data.pop("rules_file", None)  # the old agent's own rules file isn't this agent's
    save_settings(data)
    log(f"Agent: {agent} (starts with: {data['new']})", once=True)
    say(f"piy-genie will start {agent} with: {data['new']}")
    return 0


# ---------- rules ----------

def rules_file(explicit=None):
    if explicit:
        return Path(explicit).expanduser()
    data = load_settings()
    known = AGENTS.get(data.get("agent", ""))
    if known:
        return known["rules"]
    return Path(data["rules_file"]) if data.get("rules_file") else None


def cmd_rules(explicit=None):
    target = rules_file(explicit)
    if not target:
        say("I don't know where this agent keeps its personal rules. Run again with "
            "--file <path to the agent's rules file for all projects>.")
        return 1
    rules = (HUB / "rules.md").read_text(encoding="utf-8")
    data = load_settings()
    if explicit:
        data["rules_file"] = str(target)
    before = data.get("rules_written")
    if before and Path(before) != target and remove_block(Path(before), START, END):
        log(f"Took the piy-lamp block out of {before} (the rules now live in {target})")
    data["rules_written"] = str(target)
    save_settings(data)
    try:
        changed = write_block(target, rules, START, END)
    except BrokenMarkers as problem:
        say(f"STOP: {problem}")
        return 1
    say(f"Rules {'written to' if changed else 'already up to date in'} {target}")
    return 0


# ---------- shell ----------

def powershell_profiles():
    if SANDBOX:
        return [HOME / "Documents" / "WindowsPowerShell" / "Microsoft.PowerShell_profile.ps1"]
    found = []
    for exe in ("powershell.exe", "pwsh.exe"):
        if not shutil.which(exe):
            continue
        r = subprocess.run([exe, "-NoProfile", "-Command",
                            "[Console]::OutputEncoding=[Text.Encoding]::UTF8; $PROFILE.CurrentUserCurrentHost"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode == 0 and r.stdout.strip():
            found.append(Path(r.stdout.strip()))
    return found or [HOME / "Documents" / "WindowsPowerShell" / "Microsoft.PowerShell_profile.ps1"]


def add_to_windows_path(folders):
    """Adds folders to the user's PATH for good (new terminals and agents find them)."""
    import ctypes
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0,
                        winreg.KEY_READ | winreg.KEY_WRITE) as key:
        try:
            current, kind = winreg.QueryValueEx(key, "Path")
        except OSError:
            current, kind = "", winreg.REG_EXPAND_SZ
        parts = [p for p in current.split(";") if p]
        lowered = {os.path.expandvars(p).rstrip("\\").lower() for p in parts}
        added = [f for f in folders if os.path.expandvars(f).rstrip("\\").lower() not in lowered]
        if kind == winreg.REG_SZ:
            # A plain-text PATH (setx writes one) never expands %NAMES%: write the real folders.
            added = [os.path.expandvars(f) for f in added]
        if added:
            winreg.SetValueEx(key, "Path", 0, kind if kind == winreg.REG_SZ else winreg.REG_EXPAND_SZ,
                              ";".join(added + parts))
            ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x1A, 0, "Environment", 2, 5000, None)
    return added


PATH_FOLDERS = [r"%LOCALAPPDATA%\mise\shims", r"%USERPROFILE%\piy-projects\piy-sops\bin"]

PS_BLOCK = r"""
# piy-genie: reopen your home base with your agent. piy-open: open a project in a new tab.
function piy-genie { Set-Location -LiteralPath "$HOME\piy-projects\piy-genie"; python "$HOME\piy-projects\piy-genie\tools\piy_open.py" start piy-genie }
function piy-open { python "$HOME\piy-projects\piy-genie\tools\piy_open.py" open @args }
"""

SH_PATH_BLOCK = """
# piy-genie: the tools piy-lamp set up (plain sh, so login scripts can read it).
export PATH="$HOME/.local/bin:$HOME/.local/share/mise/shims:$HOME/piy-projects/piy-sops/bin:$PATH"
"""

SH_BLOCK = """
# piy-genie: reopen your home base with your agent. piy-open: open a project in a new tab.
export PATH="$HOME/.local/bin:$HOME/.local/share/mise/shims:$HOME/piy-projects/piy-sops/bin:$PATH"
piy-genie() { cd "$HOME/piy-projects/piy-genie" && python "$HOME/piy-projects/piy-genie/tools/piy_open.py" start piy-genie; }
piy-open() { python "$HOME/piy-projects/piy-genie/tools/piy_open.py" open "$@"; }
"""


def shell_files():
    if WINDOWS:
        return powershell_profiles()
    if sys.platform == "darwin":
        return [HOME / ".zshrc", HOME / ".zprofile"]
    files = [HOME / ".bashrc", HOME / ".profile"]
    if (HOME / ".zshrc").exists():
        files.append(HOME / ".zshrc")
    return files


def cmd_shell():
    if WINDOWS and not SANDBOX:
        added = add_to_windows_path(PATH_FOLDERS)
        if added:
            data = load_settings()
            data["path_added"] = sorted(set(data.get("path_added", []) + added))
            save_settings(data)
            log("Added to PATH: " + ", ".join(added))
            say("Added to PATH: " + ", ".join(added))
        # Windows blocks profile scripts until this is set (for this user only, no admin needed).
        subprocess.run(["powershell.exe", "-NoProfile", "-Command",
                        "if ((Get-ExecutionPolicy -Scope CurrentUser) -in 'Undefined','Restricted') "
                        "{ Set-ExecutionPolicy -Scope CurrentUser RemoteSigned -Force }"])
    for f in shell_files():
        # Login files (.profile, .zprofile) may be read by plain sh, which can't parse the
        # piy-genie() function names: they only get the PATH line.
        block = PS_BLOCK if WINDOWS else SH_PATH_BLOCK if f.name in (".profile", ".zprofile") else SH_BLOCK
        try:
            changed = write_block(f, block, SH_START, SH_END)
        except BrokenMarkers as problem:
            say(f"STOP: {problem}")
            return 1
        say(f"{'Wrote' if changed else 'Already up to date:'} {f}")
    say("New terminals know piy-genie and piy-open. Close this terminal and open a new one to use them.")
    return 0


# ---------- claude extras ----------

def cmd_claude_extras():
    claude = HOME / ".claude"
    kept = []
    for skill in ("piy-save", "piy-sops"):
        target = claude / "skills" / skill
        if (target / "SKILL.md").exists() and not ours_skill(target):
            kept.append(skill)  # the user's own skill with the same name: leave it
            continue
        for f in (HUB / "skills" / skill).iterdir():
            if f.is_file():
                copy_file(f, target / f.name)
    if kept:
        say("Kept your own Claude skill(s) with the same name: " + ", ".join(kept)
            + ". piy-genie's versions stay in piy-genie/skills.")
    settings_file = claude / "settings.json"
    try:
        data, how = read_json(settings_file) if settings_file.exists() else ({}, None)
    except ValueError:
        say(f"{settings_file} isn't valid JSON, so the status line and auto mode were not set. "
            "Fix or remove the broken part of that file, then run this again.")
        return 1
    changed = []
    ours = f'node "{(HUB / "tools" / "statusline.js").as_posix()}"'
    current = (data.get("statusLine") or {}).get("command", "")
    if current and HUB.as_posix() not in current.replace("\\", "/"):
        say("Status line: you already have your own, so it was kept.")
    elif current != ours:
        data["statusLine"] = {"type": "command", "command": ours, "padding": 0}
        changed.append("status line")
    perms = data.setdefault("permissions", {})
    mode = perms.get("defaultMode")
    if mode == "bypassPermissions":
        say("Your Claude Code skips all safety checks (bypassPermissions). piy-lamp switches it to auto.")
    if mode != "auto":
        s = load_settings()
        s.setdefault("claude_mode_before", mode or "")
        save_settings(s)
        perms["defaultMode"] = "auto"
        changed.append(f"auto mode (was {mode or 'not set'})")
    if changed:
        backup(settings_file)
        settings_file.parent.mkdir(parents=True, exist_ok=True)
        write_text(settings_file, json.dumps(data, indent=2) + "\n", how)
        log(f"Claude Code settings: {', '.join(changed)}")
        say("Set in Claude Code: " + ", ".join(changed) + ".")
    log("Copied piy-save and piy-sops into Claude Code's skills", once=True)
    say("Skills copied into Claude Code.")
    return 0


def ours_skill(folder):
    """A skill folder piy-lamp put there (its files match piy-genie's copy of the skill)."""
    mine = HUB / "skills" / folder.name / "SKILL.md"
    theirs = folder / "SKILL.md"
    try:
        return theirs.read_bytes() == mine.read_bytes() or b"piy-lamp" in theirs.read_bytes()
    except OSError:
        return False


# ---------- check ----------

def run(cmd, cwd=None, timeout=60):
    try:
        exe = shutil.which(cmd[0])
        if not exe:
            return None
        return subprocess.run([exe, *cmd[1:]], cwd=cwd, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None


def ok(r):
    return r is not None and r.returncode == 0


def has_remote(folder):
    return ok(run(["git", "-C", str(folder), "remote", "get-url", "origin"]))


def mise_has(tool):
    return ok(run(["mise", "which", tool]))


def ts_checker():
    """The TypeScript checker, with TypeScript right beside it (else it can't start)."""
    r = run(["mise", "which", "typescript-language-server"])
    if not ok(r):
        return False
    here = Path(r.stdout.strip()).parent
    return any((d / "node_modules" / "typescript").is_dir() for d in (here, here.parent / "lib"))


def sops_list():
    launcher = SOPS / "bin" / ("piy-sops.cmd" if WINDOWS else "piy-sops")
    if not launcher.exists():
        return False
    try:
        r = subprocess.run([str(launcher), "list"], capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return r.returncode == 0


def master_key():
    if os.environ.get("PIY_SOPS_KEY_FILE"):
        return Path(os.environ["PIY_SOPS_KEY_FILE"])
    if WINDOWS and not SANDBOX:
        return Path(os.environ.get("APPDATA", HOME)) / "sops" / "age" / "keys.txt"
    return HOME / ".config" / "sops" / "age" / "keys.txt"


def cmd_check():
    s = load_settings()
    agent = s.get("agent", "")
    rules = rules_file()
    core = [
        ("Home base (piy-genie)", SETTINGS.exists(), "run piy-lamp's install again"),
        ("Tool installer (mise)", ok(run(["mise", "--version"])), "install mise again (INSTALL.md step 4)"),
        ("Python", mise_has("python"), "mise use -g python@3.13"),
        ("Node.js", mise_has("node"), "mise use -g node@lts"),
        ("Git", ok(run(["git", "--version"])), "install Git (INSTALL.md step 4)"),
        ("GitHub sign-in", ok(run(["gh", "auth", "status"])), "gh auth login --web"),
        ("piy-genie saved to GitHub", has_remote(HUB), "make its private GitHub copy (INSTALL.md step 6)"),
        ("Key safe (piy-sops)", sops_list(), "copy piy-lamp's files again, then piy-sops list"),
        ("Master key", master_key().exists(), "piy-sops master-key makes and shows it"),
        ("Key safe saved to GitHub", has_remote(SOPS), "make piy-sops's private GitHub copy (INSTALL.md step 6)"),
        ("End-of-session save (piy-save)", (HUB / "skills" / "piy-save" / "SKILL.md").exists(), "copy piy-lamp's files again"),
        ("Tab opener (piy-open)", (HUB / "tools" / "piy_open.py").exists(), "copy piy-lamp's files again"),
        ("Rules", bool(rules and has_block(rules, START)), "python piy_setup.py rules"),
        ("piy-genie command", any(has_block(f, SH_START) for f in shell_files()), "python piy_setup.py shell"),
    ]
    extras = []
    claude = HOME / ".claude"
    if agent == "claude":
        try:
            cs = read_json(claude / "settings.json")[0]
        except (OSError, ValueError):
            cs = {}
        enabled = " ".join(k for k, v in (cs.get("enabledPlugins") or {}).items() if v)
        extras += [
            ("Status line", bool((cs.get("statusLine") or {}).get("command")), "python piy_setup.py claude-extras"),
            ("Auto mode (safety checker)", (cs.get("permissions") or {}).get("defaultMode") == "auto", "python piy_setup.py claude-extras"),
            ("Skills in Claude Code", (claude / "skills" / "piy-save" / "SKILL.md").exists(), "python piy_setup.py claude-extras"),
            ("Code checkers", "typescript-lsp" in enabled and "pyright-lsp" in enabled
             and ts_checker() and mise_has("pyright"), "INSTALL.md step 9"),
            ("Design helper", "frontend-design" in enabled, "INSTALL.md step 9"),
            ("Security check", "security-guidance" in enabled, "INSTALL.md step 9"),
        ]
    aladin = PROJECTS / "piy-aladin"
    say("piy-genie checklist\n")
    for name, good, fix in core + extras:
        say(f"  {'OK     ' if good else 'MISSING'}  {name}" + ("" if good else f"  ->  fix: {fix}"))
    if agent != "claude":
        for name in ("Status line", "Auto mode (safety checker)", "Code checkers", "Design helper", "Security check"):
            say(f"  SKIPPED  {name}  (not available in {agent or 'this agent'} yet)")
    say(f"  {'OK     ' if has_remote(aladin) else 'NOT YET'}  piy-aladin test drive"
        + ("" if has_remote(aladin) else "  (step 10)"))
    missing = [n for n, good, _ in core + extras if not good]
    say("\nAll pieces work." if not missing else f"\n{len(missing)} to fix: " + ", ".join(missing))
    return 0 if not missing else 1


# ---------- welcome ----------

WELCOME = HUB / "explained" / "piy-genie-welcome-explained.html"
MY_WELCOME = WELCOME.with_name("my-" + WELCOME.name)  # the user's own improved copy
SAVED_PAGE = re.compile(r"https://claude\.ai/(?:[\w-]+/)*artifacts?/[\w-]+")


def cmd_welcome():
    page = MY_WELCOME if MY_WELCOME.exists() else WELCOME
    if not page.exists():
        say("The welcome page is missing: copy piy-lamp's files again.")
        return 1
    if not SANDBOX:
        import webbrowser
        webbrowser.open(page.resolve().as_uri())
    say(f"Opened the welcome page in the browser: {page}")
    data = load_settings()
    if data.get("agent") == "claude":
        say(f"Saved on claude.ai: {data.get('welcome_link') or 'no link remembered yet'}")
    return 0


def cmd_welcome_link(link):
    """Remembers the saved page, so an update refreshes it instead of making a second one."""
    if not SAVED_PAGE.fullmatch(link):
        say("That isn't the link of a page saved on claude.ai. Nothing was changed.")
        return 1
    data = load_settings()
    if not data:
        say("piy-genie isn't set up yet: run init first. Nothing was changed.")
        return 1
    if data.get("welcome_link") != link:
        data["welcome_link"] = link
        save_settings(data)
        log(f"Welcome page saved on claude.ai: {link}")
    say("Remembered: the next update refreshes this same page.")
    return 0


# ---------- plan ----------

def cmd_plan(agent=None):
    agent = (agent or load_settings().get("agent") or "").lower()
    tools = [("mise", ["mise", "--version"]), ("Git", ["git", "--version"]), ("GitHub's tool (gh)", ["gh", "--version"])]
    missing = [name for name, cmd in tools if not ok(run(cmd))]
    known = AGENTS.get(agent)
    fresh = not SETTINGS.exists()
    say("Fresh install. This is what I'll do on your computer:" if fresh
        else "Update. This is what I'll check and bring up to date:")
    if fresh:
        say(f"- Install: {', '.join(missing + ['Python', 'Node.js'])} (only what's missing)")
        present = [name for name, _ in tools if name not in missing]
        if present:
            say(f"- Already there, kept as they are: {', '.join(present)}")
    else:
        say("- Bring up to date: mise, Git, GitHub's tool, Python, Node.js")
    say(f"- Create or update {HUB} (your home base) and {SOPS} (your key safe)")
    say(f"- Write piy-genie's rules into {known['rules'] if known else 'your agent’s personal rules file'} "
        "(only inside a marked block; your own rules stay, and a backup is kept the first time)")
    say("- Add the piy-genie and piy-open commands to your terminal"
        + (" and two folders to your PATH" if WINDOWS else ""))
    if fresh or not has_remote(HUB):
        say("- Sign in to GitHub in your browser, and make private GitHub copies of piy-genie and piy-sops")
    if fresh or not master_key().exists():
        say("- Make your master key and show it once in a small window, so you can back it up")
    if agent == "claude":
        say("- Claude Code: status line, auto mode (a safety checker approves harmless actions and "
            "stops risky ones), code checkers, design helper, security check")
        say("- Save your welcome page as a private page in your Claude account, pinned in the sidebar")
    say("- Test everything with a small demo project, piy-aladin, in a new tab")
    say("Nothing else is sent anywhere, except your private GitHub copies. Every change goes into "
        f"{LOG.name} in your home base.")
    return 0


def cmd_log(line):
    log(line)
    say("Noted in the install log.")
    return 0


# ---------- uninstall ----------

def remove_block(path, start, end):
    if not path.exists():
        return False
    text, how = read_text(path)
    check_markers(text, start, end, path)
    new = re.sub(r"\n*" + re.escape(start) + r".*?" + re.escape(end) + r"\n?", "\n", text, flags=re.S)
    if new == text:
        return False
    write_text(path, new.strip() + "\n" if new.strip() else "", how)
    return True


def has_block(path, start):
    try:
        return start in read_text(path)[0]
    except OSError:
        return False


def remove_from_windows_path(folders):
    import ctypes
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0,
                        winreg.KEY_READ | winreg.KEY_WRITE) as key:
        try:
            current, kind = winreg.QueryValueEx(key, "Path")
        except OSError:
            return []
        drop = {f.lower() for f in folders} | {os.path.expandvars(f).lower() for f in folders}
        parts = [p for p in current.split(";") if p]
        kept = [p for p in parts if p.lower() not in drop]
        if len(kept) != len(parts):
            winreg.SetValueEx(key, "Path", 0, kind, ";".join(kept))
            ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x1A, 0, "Environment", 2, 5000, None)
        return [p for p in parts if p.lower() in drop]


def cmd_uninstall():
    try:
        return uninstall()
    except BrokenMarkers as problem:
        say(f"STOP: {problem}")
        return 1


def uninstall():
    done = []
    for agent in AGENTS.values():
        if remove_block(agent["rules"], START, END):
            done.append(f"rules taken out of {agent['rules']}")
    s = load_settings()
    for extra in {s.get("rules_file"), s.get("rules_written")} - {None}:
        if remove_block(Path(extra), START, END):
            done.append(f"rules taken out of {extra}")
    for f in shell_files():
        if remove_block(f, SH_START, SH_END):
            done.append(f"commands taken out of {f}")
    if WINDOWS and not SANDBOX:
        # Only what piy-lamp itself added: a folder that was on PATH before stays.
        removed = remove_from_windows_path(s.get("path_added", []))
        if removed:
            done.append("PATH entries removed: " + ", ".join(removed))
    claude = HOME / ".claude"
    for skill in ("piy-save", "piy-sops"):
        if (claude / "skills" / skill).is_dir() and ours_skill(claude / "skills" / skill):
            shutil.rmtree(claude / "skills" / skill)
            done.append(f"Claude skill {skill} removed")
    settings_file = claude / "settings.json"
    if settings_file.exists():
        try:
            data, how = read_json(settings_file)
        except ValueError:
            data = None
        if data is not None:
            changed = False
            if "statusline.js" in (data.get("statusLine") or {}).get("command", "") and \
                    str(HUB.as_posix()) in data["statusLine"]["command"]:
                del data["statusLine"]
                changed = True
                done.append("status line removed")
            before = s.get("claude_mode_before")
            if before is not None and (data.get("permissions") or {}).get("defaultMode") == "auto":
                if before:
                    data["permissions"]["defaultMode"] = before
                else:
                    del data["permissions"]["defaultMode"]
                changed = True
                done.append(f"Claude Code mode set back to {before or 'its default'}")
            if changed:
                write_text(settings_file, json.dumps(data, indent=2) + "\n", how)
    if SETTINGS.exists():
        SETTINGS.unlink()
        done.append("piy-genie.json removed (piy-lamp now sees this computer as not installed)")
    for line in done:
        log("Uninstall: " + line)
    say("Taken out:" if done else "Nothing of piy-lamp was found to take out.")
    for line in done:
        say(f"- {line}")
    say("\nKept on purpose: your projects (all of piy-projects, including your key safe and its keys),\n"
        "their private GitHub copies, your master key, and the tools mise installed.\n"
        "Claude Code's plugins stay installed too (remove them in Claude Code if you want).")
    if s.get("welcome_link"):
        say(f"Your welcome page stays in your Claude account: {s['welcome_link']}")
    return 0


# ---------- entry point ----------

def option(argv, name):
    if name in argv:
        i = argv.index(name)
        value = argv[i + 1] if i + 1 < len(argv) else ""
        del argv[i:i + 2]
        return value
    return None


def main(argv):
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    argv = list(argv)
    new, cont, file_ = option(argv, "--new"), option(argv, "--continue"), option(argv, "--file")
    expect = option(argv, "--expect-install-sha")
    jobs = {
        ("plan", 1): lambda: cmd_plan(),
        ("plan", 2): lambda: cmd_plan(argv[1]),
        ("log", 2): lambda: cmd_log(argv[1]),
        ("uninstall", 1): lambda: cmd_uninstall(),
        ("copy-from", 2): lambda: cmd_copy_from(argv[1], expect),
        ("aladin", 2): lambda: cmd_aladin(argv[1], expect),
        ("init", 2): lambda: cmd_init(argv[1], new, cont),
        ("rules", 1): lambda: cmd_rules(file_),
        ("shell", 1): lambda: cmd_shell(),
        ("claude-extras", 1): lambda: cmd_claude_extras(),
        ("check", 1): lambda: cmd_check(),
        ("welcome", 1): lambda: cmd_welcome(),
        ("welcome-link", 2): lambda: cmd_welcome_link(argv[1]),
    }
    job = jobs.get((argv[0] if argv else "", len(argv)))
    if not job:
        say(__doc__ or "")
        return 0 if not argv or argv[0] in ("help", "-h", "--help") else 2
    return job()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
