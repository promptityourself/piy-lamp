"""piy-sops: a tiny password manager for API keys, built on SOPS + age.

Commands:
  piy-sops get <name>        print the key (for code that needs it)
  piy-sops set <name>        open a small window to type the key, hidden
  piy-sops list              show key names and dates, never values
  piy-sops delete <name>     remove a key
  piy-sops master-key        open a small window that shows the master key, for a backup
  piy-sops check <project>   look for leaked keys in a project (add --clean to remove them)
  piy-sops type-key <name>   same as set, typed in this terminal (when no window can open)
  piy-sops show-master-key   same as master-key, shown in this terminal

Works on Windows, Mac and Linux. Copied into the student's piy-sops project by piy-lamp.
Rule: this script never prints a key value, except `get` (to its caller)
and the master-key window or terminal (to that screen only).
"""

import datetime
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD_AFTER_DAYS = 365
MIN_SEARCH_LENGTH = 8  # shorter values would match by accident
REMOVED = "[REMOVED-LEAKED-KEY]"

# Where to make a new key, per service. Unknown services get a general hint.
NEW_KEY_PAGES = {
    "replicate": "https://replicate.com/account/api-tokens",
    "cloudflare": "https://dash.cloudflare.com/profile/api-tokens",
    "openai": "https://platform.openai.com/api-keys",
    "anthropic": "https://console.anthropic.com/settings/keys",
    "github": "https://github.com/settings/tokens",
    "google": "https://console.cloud.google.com/apis/credentials",
    "elevenlabs": "https://elevenlabs.io/app/settings/api-keys",
    "stripe": "https://dashboard.stripe.com/apikeys",
    "resend": "https://resend.com/api-keys",
}


# ---------- settings (tests override these with environment variables) ----------

def store_file():
    return Path(os.environ.get("PIY_SOPS_STORE", HERE / "keys.sops.json"))


def master_key_file():
    if sys.platform == "win32":
        default = Path(os.environ.get("APPDATA", Path.home())) / "sops" / "age" / "keys.txt"
    else:
        default = Path.home() / ".config" / "sops" / "age" / "keys.txt"
    return Path(os.environ.get("PIY_SOPS_KEY_FILE", default))


def projects_root():
    return Path(os.environ.get("PIY_SOPS_PROJECTS", HERE.parent))


def claude_dir():
    return Path(os.environ.get("PIY_SOPS_CLAUDE_DIR", Path.home() / ".claude"))


def codex_dir():
    return Path(os.environ.get("PIY_SOPS_CODEX_DIR", Path.home() / ".codex"))


def today():
    return os.environ.get("PIY_SOPS_TODAY") or datetime.date.today().isoformat()


class Problem(Exception):
    """A plain-language error for the user."""


# ---------- names ----------

PART = re.compile(r"^[a-z0-9][a-z0-9.-]*$")


def full_name(short):
    """Fill in the defaults: project 'shared', postfix 'main'.

    replicate                -> shared_replicate_main
    replicate_backup         -> shared_replicate_backup
    my-app_replicate         -> my-app_replicate_main   (my-app is a project folder)
    my-app_replicate_backup  -> unchanged
    """
    parts = short.strip().lower().split("_")
    if not all(PART.match(p) for p in parts) or not 1 <= len(parts) <= 3:
        raise Problem(
            f'"{short}" is not a valid key name. Use project_service_postfix, '
            "for example shared_replicate_main, or just the service, like replicate."
        )
    if len(parts) == 1:
        return f"shared_{parts[0]}_main"
    if len(parts) == 2:
        first, second = parts
        if first == "shared" or (projects_root() / first).is_dir():
            return f"{first}_{second}_main"
        return f"shared_{first}_{second}"
    return "_".join(parts)


# ---------- the locked file ----------

def test_env(name):
    """Test shortcuts (skip the windows) work only in the test suite, never for an agent."""
    return os.environ.get(name) if os.environ.get("PIY_SOPS_TESTING") == "1" else None


def run(cmd, input_text=None, check=True):
    env = dict(os.environ, SOPS_AGE_KEY_FILE=str(master_key_file()))
    result = subprocess.run(
        cmd, input=input_text, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env
    )
    if check and result.returncode != 0:
        # sops/age errors never contain key values, but keep it short anyway.
        raise Problem(f"{cmd[0]} failed: {result.stderr.strip()[:500]}")
    return result


def need_master_key():
    if not master_key_file().exists():
        raise Problem(
            f"The master key is missing. It should be at {master_key_file()}. "
            "Without it the locked keys can't be opened on this computer. To start fresh: move "
            f"{store_file().name} aside (rename it, never delete it), run piy-sops master-key to make "
            "a new master key, then save fresh API keys. The piy-sops skill has the steps."
        )


def ensure_store():
    """Create the master key and the empty locked file on first use."""
    key = master_key_file()
    store = store_file()
    if not key.exists():
        if store.exists():
            need_master_key()  # never make a new key when a locked file exists
        key.parent.mkdir(parents=True, exist_ok=True)
        run(["age-keygen", "-o", str(key)])
        print(f"Made a new master key at {key}. Back it up with: piy-sops master-key")
    if not store.exists():
        public = run(["age-keygen", "-y", str(key)]).stdout.strip()
        tmp = store.with_suffix(".empty.json")  # holds just "{}", nothing secret
        tmp.write_text("{}", encoding="utf-8")
        try:
            empty = run(["sops", "encrypt", "--age", public, "--encrypted-regex",
                         "^(value|previous)$", "--input-type", "json",
                         "--output-type", "json", str(tmp)])
        finally:
            tmp.unlink()
        store.write_text(empty.stdout, encoding="utf-8")


def read_names():
    """Names and saved dates. They are not locked, so no master key is needed."""
    if not store_file().exists():
        return {}
    data = json.loads(store_file().read_text(encoding="utf-8"))
    return {k: v.get("saved", "?") for k, v in data.items() if k != "sops"}


def unlock_all():
    if not store_file().exists():
        return {}
    need_master_key()
    out = run(["sops", "decrypt", "--input-type", "json", "--output-type", "json",
               str(store_file())]).stdout
    return {k: v for k, v in json.loads(out).items() if k != "sops"}


def get_value(name):
    if name not in read_names():
        raise Problem(f"There is no key called {name}. Save it with: piy-sops set {name}")
    need_master_key()
    return run(["sops", "decrypt", "--extract", f'["{name}"]["value"]',
                str(store_file())]).stdout


def save_value(name, value):
    ensure_store()
    entry = {"value": value, "saved": today()}
    if name in read_names():
        old = get_value(name)
        if old and old != value:
            entry["previous"] = old  # kept so `check` can still find a leaked old key
    run(["sops", "set", "--value-stdin", "--input-type", "json", "--output-type", "json",
         str(store_file()), f'["{name}"]'], input_text=json.dumps(entry))
    git_save(f"Save key {name}")


def git_save(message):
    """Commit and push the locked file. Only that one file is ever committed."""
    folder = store_file().parent
    if run(["git", "-C", str(folder), "rev-parse", "--git-dir"], check=False).returncode:
        return
    run(["git", "-C", str(folder), "add", "--", store_file().name])
    commit = run(["git", "-C", str(folder), "commit", "-m", message, "--",
                  store_file().name], check=False)
    if commit.returncode:
        print("Note: nothing new to save in Git.")
        return
    push = run(["git", "-C", str(folder), "push", "--quiet"], check=False)
    if push.returncode:
        print("Saved here, but could not push to GitHub. It will go up with the next push.")
    else:
        print("Saved and pushed to GitHub.")


# ---------- small windows (popups) ----------
# Every computer has its own built-in way to show a small window:
#   Windows: PowerShell with Windows Forms   Mac: AppleScript   Linux: zenity or kdialog
# Values travel back through a pipe, never through the screen or a file.

WIN_ASK = r"""
Add-Type -AssemblyName System.Windows.Forms
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$f = New-Object Windows.Forms.Form
$f.Text = $env:PIY_T; $f.ClientSize = New-Object Drawing.Size(460, 150)
$f.StartPosition = 'CenterScreen'; $f.TopMost = $true
$f.FormBorderStyle = 'FixedDialog'; $f.MaximizeBox = $false; $f.MinimizeBox = $false
$l = New-Object Windows.Forms.Label; $l.Text = $env:PIY_M; $l.SetBounds(12, 12, 436, 44)
$t = New-Object Windows.Forms.TextBox; $t.UseSystemPasswordChar = $true; $t.SetBounds(12, 62, 436, 24)
$ok = New-Object Windows.Forms.Button; $ok.Text = 'Save'; $ok.DialogResult = 'OK'; $ok.SetBounds(272, 104, 85, 30)
$no = New-Object Windows.Forms.Button; $no.Text = 'Cancel'; $no.DialogResult = 'Cancel'; $no.SetBounds(363, 104, 85, 30)
$n = New-Object Windows.Forms.Label; $n.Text = '0 characters'; $n.SetBounds(12, 110, 110, 20)
$s = New-Object Windows.Forms.CheckBox; $s.Text = 'Show it'; $s.SetBounds(126, 106, 120, 24)
$t.Add_TextChanged({ $n.Text = "$($t.Text.Trim().Length) characters" })
$s.Add_CheckedChanged({ $t.UseSystemPasswordChar = -not $s.Checked; $t.Focus(); $t.Select($t.Text.Length, 0) })
$f.AcceptButton = $ok; $f.CancelButton = $no; $f.Controls.AddRange(@($l, $t, $ok, $no, $n, $s))
$f.Add_Shown({ $f.Activate(); $t.Focus() })
if ($f.ShowDialog() -eq 'OK') { [Console]::Out.Write($t.Text) } else { exit 3 }
"""

WIN_SHOW = r"""
Add-Type -AssemblyName System.Windows.Forms
$f = New-Object Windows.Forms.Form
$f.Text = $env:PIY_T; $f.ClientSize = New-Object Drawing.Size(620, 300)
$f.StartPosition = 'CenterScreen'; $f.TopMost = $true
$l = New-Object Windows.Forms.Label; $l.Text = $env:PIY_M; $l.SetBounds(12, 12, 596, 60)
$t = New-Object Windows.Forms.TextBox; $t.Multiline = $true; $t.ReadOnly = $true
$t.Font = New-Object Drawing.Font('Consolas', 10); $t.Text = [IO.File]::ReadAllText($env:PIY_F)
$t.SetBounds(12, 78, 596, 168)
$ok = New-Object Windows.Forms.Button; $ok.Text = 'Done'; $ok.DialogResult = 'OK'; $ok.SetBounds(523, 256, 85, 30)
$f.AcceptButton = $ok; $f.Controls.AddRange(@($l, $t, $ok))
$f.Add_Shown({ $f.Activate() }); [void]$f.ShowDialog()
"""

WIN_NOTE = r"""
Add-Type -AssemblyName System.Windows.Forms
[void][Windows.Forms.MessageBox]::Show($env:PIY_M, $env:PIY_T)
"""


def popup_available():
    if test_env("PIY_SOPS_POPUP_ANSWER") is not None:  # tests
        return True
    if sys.platform in ("win32", "darwin"):
        return True
    has_screen = os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
    return bool(has_screen and (shutil.which("zenity") or shutil.which("kdialog")))


def _powershell(script, **values):
    import base64
    env = dict(os.environ, **values)
    encoded = base64.b64encode(script.encode("utf-16-le")).decode()
    return subprocess.run(["powershell.exe", "-NoProfile", "-STA", "-EncodedCommand", encoded],
                          capture_output=True, text=True, encoding="utf-8", env=env)


def _apple(lines, **values):
    env = dict(os.environ, **values)
    args = ["osascript"]
    for line in lines:
        args += ["-e", line]
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", env=env)


def _linux(zenity_args, kdialog_args):
    tool = "zenity" if shutil.which("zenity") else "kdialog"
    args = [tool, *(zenity_args if tool == "zenity" else kdialog_args)]
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8")


def popup_ask(title, message):
    """A small window with a hidden text box. Returns the text, or "" if cancelled."""
    answer = test_env("PIY_SOPS_POPUP_ANSWER")
    if answer is not None:  # tests
        return answer
    if sys.platform == "win32":
        r = _powershell(WIN_ASK, PIY_T=title, PIY_M=message)
    elif sys.platform == "darwin":
        r = _apple(['display dialog (system attribute "PIY_M") with title (system attribute "PIY_T") '
                    'default answer "" with hidden answer buttons {"Cancel", "Save"} default button "Save"',
                    "text returned of result"], PIY_T=title, PIY_M=message)
    else:
        r = _linux(["--entry", "--hide-text", "--title", title, "--text", message],
                   ["--title", title, "--password", message])
    if r.returncode:
        return ""
    return r.stdout.rstrip("\r\n")


def popup_show_file(title, message, path):
    """A small window showing a file's text, so it can be copied."""
    if test_env("PIY_SOPS_POPUP_ANSWER") is not None:  # tests
        return
    if sys.platform == "win32":
        _powershell(WIN_SHOW, PIY_T=title, PIY_M=message, PIY_F=str(path))
    elif sys.platform == "darwin":
        _apple(['display dialog (system attribute "PIY_M") with title (system attribute "PIY_T") '
                'default answer (read POSIX file (system attribute "PIY_F")) buttons {"Done"} '
                'default button "Done"'], PIY_T=title, PIY_M=message, PIY_F=str(path))
    else:
        _linux(["--text-info", "--title", title, "--filename", str(path), "--width", "640"],
               ["--title", title, "--textbox", str(path), "640", "300"])


def popup_note(title, message):
    """A small window with a short message and an OK button."""
    record = test_env("PIY_SOPS_NOTE_RECORD")
    if record:  # tests
        with open(record, "a", encoding="utf-8") as f:
            f.write(message + "\n")
        return
    if sys.platform == "win32":
        _powershell(WIN_NOTE, PIY_T=title, PIY_M=message)
    elif sys.platform == "darwin":
        _apple(['display dialog (system attribute "PIY_M") with title (system attribute "PIY_T") '
                'buttons {"OK"} default button "OK"'], PIY_T=title, PIY_M=message)
    else:
        _linux(["--info", "--title", title, "--text", message], ["--title", title, "--msgbox", message])


def start_in_background(args):
    """Run piy-sops <args> on its own, so the window stays open after the agent's command ends."""
    command = [sys.executable, str(Path(__file__).resolve()), *args]
    if test_env("PIY_SOPS_NO_BACKGROUND"):  # tests: run it right here
        return subprocess.run(command).returncode
    quiet = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                 close_fds=True)
    if sys.platform == "win32":
        no_window, own_group, breakaway = 0x08000000, 0x00000200, 0x01000000
        try:
            subprocess.Popen(command, creationflags=no_window | own_group | breakaway, **quiet)
        except OSError:  # breaking away from the agent's job is not always allowed
            subprocess.Popen(command, creationflags=no_window | own_group, **quiet)
    else:
        subprocess.Popen(command, start_new_session=True, **quiet)
    return 0


def ask_hidden(prompt):
    if sys.stdin.isatty():
        import getpass
        return getpass.getpass(prompt)
    return sys.stdin.readline().rstrip("\r\n")  # tests and scripts pipe it in


def wait_for_enter():
    if sys.stdin.isatty():
        input("\nPress Enter when you're done.")


def clear_screen():
    if sys.stdin.isatty():
        subprocess.run(["cmd", "/c", "cls"] if sys.platform == "win32" else ["clear"])


# ---------- commands ----------

def cmd_get(name):
    sys.stdout.write(get_value(full_name(name)))


def cmd_set(name):
    name = full_name(name)
    if not popup_available():
        print("No window can open on this computer. Ask the user to type this in a terminal")
        print(f"(they type the key there, hidden):  piy-sops type-key {name}")
        return 1
    start_in_background(["_popup-key", name])
    print(f"A small window opened. Type or paste the key for {name} there and click Save.")
    print("It stays hidden. Check it arrived with: piy-sops list")


def cmd_popup_key(name):
    """Runs on its own, in the background: the window, then the save."""
    name = full_name(name)
    value = popup_ask(f"piy-sops: {name}",
                      f"Paste or type the key for {name}.\nIt stays hidden and is saved locked.").strip()
    if not value:
        popup_note("piy-sops", "Nothing typed, nothing saved.")
        return 0
    try:
        save_value(name, value)
    except Problem as problem:
        popup_note("piy-sops", f"Not saved: {problem}")
        return 1
    popup_note("piy-sops", f"Saved {name}.")
    return 0


def cmd_type_key(name):
    """The terminal way, for computers where no window can open."""
    name = full_name(name)
    if not sys.stdin.isatty() and os.environ.get("PIY_SOPS_TESTING") != "1":
        # A key piped in from a command would sit in that command line or in a chat log.
        print("type-key works only when the user types in their own terminal window.")
        return 1
    print(f"Saving {name}. What you type stays hidden. Paste with right-click or Ctrl+V.")
    value = ask_hidden("Key: ").strip()
    if not value:
        print("Nothing typed, nothing saved.")
    elif sys.stdin.isatty() and ask_hidden("Once more, to be sure: ").strip() != value:
        print("The two did not match. Nothing saved. Try again.")
    else:
        save_value(name, value)
        print(f"Saved {name}.")


def cmd_delete(name):
    name = full_name(name)
    if name not in read_names():
        raise Problem(f"There is no key called {name}.")
    need_master_key()
    run(["sops", "unset", "--input-type", "json", "--output-type", "json",
         str(store_file()), f'["{name}"]'])
    git_save(f"Delete key {name}")
    print(f"Deleted {name}.")


def cmd_list():
    names = read_names()
    if not names:
        print("No keys saved yet. Add one with: piy-sops set <name>")
        return
    print(f"{'NAME':40} SAVED")
    for name in sorted(names):
        print(f"{name:40} {names[name]}{'  (old: consider replacing)' if is_old(names[name]) else ''}")


MASTER_KEY_NOTE = ("YOUR MASTER KEY: it unlocks all your API keys. Copy all of it into a safe place, "
                   "like a password manager. Never put it on GitHub or in a project folder.")


def cmd_master_key():
    ensure_store()
    if not popup_available():
        print("No window can open on this computer. Ask the user to type this in a terminal:")
        print("  piy-sops show-master-key")
        return 1
    start_in_background(["_popup-master-key"])
    print("A small window opened with the master key, so the user can back it up.")


def cmd_popup_master_key():
    """Runs on its own, in the background."""
    popup_show_file("piy-sops: master key", MASTER_KEY_NOTE, master_key_file())
    return 0


def cmd_show_master_key():
    """The terminal way."""
    ensure_store()
    print(MASTER_KEY_NOTE + "\n")
    print(master_key_file().read_text(encoding="utf-8"))
    print(f"It lives at: {master_key_file()}")
    wait_for_enter()
    clear_screen()


def is_old(saved):
    try:
        age = datetime.date.fromisoformat(today()) - datetime.date.fromisoformat(saved)
    except ValueError:
        return False
    return age.days > OLD_AFTER_DAYS


# ---------- security check ----------

def chat_folder(project_dir):
    return claude_dir() / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(project_dir))


def places_to_search(project_dir):
    """(label, path) for every local file to search, outside Git history."""
    for path in sorted(project_dir.rglob("*")):
        if path.is_file() and ".git" not in path.relative_to(project_dir).parts:
            yield "project file", path
    claude = claude_dir()
    for label, folder in [("Claude chat history", chat_folder(project_dir)),
                          ("Claude pasted text", claude / "paste-cache"),
                          ("Claude file backups", claude / "file-history"),
                          ("Codex chat history", codex_dir() / "sessions")]:
        if folder.is_dir():
            for path in sorted(folder.rglob("*")):
                if path.is_file():
                    yield label, path
    if (claude / "history.jsonl").is_file():
        yield "Claude prompt history", claude / "history.jsonl"


def secrets_to_find():
    """[(name, is_previous, {byte pattern: what --clean puts there})] for every saved value."""
    found = []
    for name, entry in unlock_all().items():
        for field, previous in (("value", False), ("previous", True)):
            value = entry.get(field)
            if not value or len(value) < MIN_SEARCH_LENGTH:
                continue
            patterns = {text.encode(encoding): REMOVED.encode(encoding)
                        for text in (value, json.dumps(value)[1:-1])  # chat logs are JSON
                        for encoding in ("utf-8", "utf-16-le", "utf-16-be")}  # some Windows files are UTF-16
            found.append((name, previous, patterns))
    return found


def search_git(project_dir, secrets):
    """Find secrets in every commit of every branch on this computer.

    No automatic `git fetch`: fetching would follow settings in the checked project
    that can run other programs. Local history normally matches GitHub.
    """
    if not (project_dir / ".git").exists():
        return []
    # Git runs inside the project being checked: ignore settings there that could run
    # other programs, never ask for passwords, and don't tell Git where the master key is.
    safe_git = ["git", "-C", str(project_dir), "-c", "core.fsmonitor=", "-c", "core.sshCommand=",
                "-c", "protocol.ext.allow=never", "-c", "diff.external=", "-c", "core.pager=cat"]
    env = {k: v for k, v in os.environ.items() if not k.startswith(("SOPS", "PIY_SOPS"))}
    env["GIT_TERMINAL_PROMPT"] = "0"
    log = subprocess.run(
        [*safe_git, "log", "--all", "-p", "--no-color", "--no-ext-diff", "--no-textconv",
         "--no-show-signature", "--text", "--format=@@piy-commit %h %s"], capture_output=True, env=env)
    if log.returncode:  # a failed search is not a clean one
        raise Problem("Could not search the project's Git history: "
                      + log.stderr.decode("utf-8", "replace").strip()[:300])
    hits, commit = set(), None
    for line in log.stdout.split(b"\n"):  # as Git ends lines
        if line.startswith(b"@@piy-commit "):
            commit = line[len(b"@@piy-commit "):].decode("utf-8", "replace")
        elif not line.startswith(b"+"):
            continue  # only the save point that added a key counts, not the one that took it out
        for name, previous, patterns in secrets:
            if any(p in line for p in patterns):
                hits.add((name, previous, "Git/GitHub history", f"commit {commit}"))
    return sorted(hits)


def cmd_check(project, clean=False):
    project_dir = Path(project)
    if not project_dir.is_absolute():
        project_dir = projects_root() / project
    project_dir = project_dir.resolve()
    if not project_dir.is_dir():
        raise Problem(f"There is no project folder at {project_dir}.")
    secrets = secrets_to_find()
    key_count = len({name for name, *_ in secrets})

    hits = []
    for label, path in places_to_search(project_dir):
        try:
            data = path.read_bytes()
        except OSError:
            continue
        for name, previous, patterns in secrets:
            if any(p in data for p in patterns):
                hits.append((name, previous, label, str(path)))
                if clean:
                    for p, removed in patterns.items():
                        data = data.replace(p, removed)
                    path.write_bytes(data)
    hits += search_git(project_dir, secrets)

    print(f"Security check of {project_dir.name}: searched for {key_count} saved keys.\n")
    if not hits:
        print("No leaked keys found.")
    else:
        print("LEAKED KEYS FOUND (values not shown):")
        for name, previous, label, where in hits:
            which = f"{name} (old value, already replaced)" if previous else name
            print(f"  - {which}: {label}: {where}")
        if clean:
            print(f"\nCleaned: in the local files above the key was replaced with {REMOVED}.")
            print("Git/GitHub history is not cleaned; replacing the key makes those copies useless.")
        leaked = sorted({name for name, previous, *_ in hits if not previous})
        if leaked:
            print("\nREPLACE THESE KEYS (the leaked ones can be misused):")
            for name in leaked:
                service = name.split("_")[1]
                page = NEW_KEY_PAGES.get(service, f"the {service} website (account or API settings)")
                print(f"  - {name}: make a new key at {page}, delete the old one there,")
                print(f"    then save the new one with: piy-sops set {name}")
        if not clean:
            print("\nThe leaked copies can be cleaned out of the local files and chat history:")
            print(f"  piy-sops check {project} --clean   (only with your OK)")

    old = [n for n, saved in read_names().items() if is_old(saved)]
    if old:
        print(f"\nOLD KEYS (saved more than {OLD_AFTER_DAYS} days ago), consider replacing:")
        for name in sorted(old):
            print(f"  - {name}: saved {read_names()[name]}")
    return 1 if hits else 0


# ---------- entry point ----------

USAGE = """piy-sops - your API key manager

  piy-sops get <name>          give the key to the code that asks for it
  piy-sops set <name>          open a small window to type a key, hidden
  piy-sops list                show key names and dates (never values)
  piy-sops delete <name>       remove a key
  piy-sops master-key          open a small window that shows your master key
  piy-sops check <project>     look for leaked keys (add --clean to remove them)
  piy-sops type-key <name>     type a key in this terminal (when no window can open)
  piy-sops show-master-key     show the master key in this terminal

Names: project_service_postfix, like shared_replicate_main.
Short names fill in the defaults: "replicate" means shared_replicate_main.
"""


def main(argv):
    # Windows looks for programs in the current folder first: never run one from a project.
    os.environ["NoDefaultCurrentDirectoryInExePath"] = "1"
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    commands = {
        "get": (cmd_get, 1), "set": (cmd_set, 1), "list": (cmd_list, 0), "delete": (cmd_delete, 1),
        "master-key": (cmd_master_key, 0), "type-key": (cmd_type_key, 1),
        "show-master-key": (cmd_show_master_key, 0), "_popup-key": (cmd_popup_key, 1),
        "_popup-master-key": (cmd_popup_master_key, 0),
    }
    try:
        if argv[:1] == ["check"] and len(argv) in (2, 3) and argv[2:] in ([], ["--clean"]):
            return cmd_check(argv[1], clean=len(argv) == 3)
        if not argv or argv[0] not in commands or len(argv) - 1 != commands[argv[0]][1]:
            print(USAGE)
            return 0 if not argv or argv[0] in ("help", "-h", "--help") else 2
        func, _ = commands[argv[0]]
        return func(*argv[1:]) or 0
    except Problem as problem:
        print(f"piy-sops: {problem}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
