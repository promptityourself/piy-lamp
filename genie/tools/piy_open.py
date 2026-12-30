"""piy-open: opens a project in a new terminal tab, with the user's agent running there.

  python piy_open.py open <project-name> [--prompt "first message"]
  python piy_open.py start <project-name>     start the agent here, in this terminal

Creates ~/piy-projects/<project-name> if it doesn't exist yet. Works on Windows
(Windows Terminal), Mac (Terminal app, a new window), Linux (GNOME Terminal,
Konsole or any terminal) and Ubuntu inside Windows (WSL, a new Windows Terminal tab).

Which agent starts, and how, comes from ~/piy-projects/piy-genie/piy-genie.json:
  {"agent": "claude", "new": "claude --name {name}", "continue": "claude --continue --name {name}"}
"continue" is used when the agent already has a conversation for that folder
(only Claude Code can be checked; other agents always get "new").
Part of piy-lamp. Updated by piy-lamp: don't edit it here.
"""
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PROJECTS = Path(os.environ.get("PIY_PROJECTS", Path.home() / "piy-projects"))
SETTINGS = PROJECTS / "piy-genie" / "piy-genie.json"
NAME = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")
# Settings an agent sets for itself; a new tab must not inherit them, or the
# agent there thinks it runs inside another agent.
AGENT_VARS = re.compile(r"^(CLAUDECODE|CLAUDE_CODE_(ENTRYPOINT|SSE_PORT|SESSION_.*|AGENT_.*|CHILD_.*)|"
                        r"CLAUDE_AGENT_.*|CODEX_(SANDBOX.*|SESSION.*|THREAD.*|MANAGED.*)|MISE_SHELL|__MISE_.*)$", re.I)


def problem_with(name):
    if not name:
        return "No project name was given."
    if len(name) > 60:
        return "The name is too long (60 characters at most)."
    if not NAME.match(name):
        return ("Names use lowercase letters and numbers, with single dashes between words, "
                "and start with a letter. Like: my-new-project")
    if name in ("con", "prn", "aux", "nul") or re.match(r"^(com|lpt)[0-9]$", name):
        return f"'{name}' is a name Windows keeps for itself."
    return None


def suggestion(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def settings():
    try:
        return json.loads(SETTINGS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"agent": "claude", "new": "claude --name {name}",
                "continue": "claude --continue --name {name}"}


def has_claude_conversation(folder):
    key = re.sub(r"[^A-Za-z0-9]", "-", str(folder))
    store = Path.home() / ".claude" / "projects" / key
    return store.is_dir() and any(store.glob("*.jsonl"))


def agent_command(name, folder, prompt):
    s = settings()
    # A first message means a fresh start (continuing an old conversation would drop it).
    use_continue = (not prompt and s.get("agent") == "claude" and s.get("continue")
                    and has_claude_conversation(folder))
    command = (s["continue"] if use_continue else s["new"]).replace("{name}", name)
    if prompt:
        command += " " + quote(prompt)
    return command


def quote(text):
    text = " ".join(text.split())  # one line: a line break would end the command
    if text.startswith("-"):
        text = " " + text  # or the agent would read the message as one of its options
    if sys.platform == "win32":
        # Windows PowerShell loses double quotes on the way to a program, and the message falls
        # apart. A backslash at the very end would do the same to the closing quote.
        text = text.replace('"', "'")
        if text.endswith("\\"):
            text += " "
        # PowerShell treats the curly quotes as quote marks too: double every kind.
        for q in ("'", "\u2018", "\u2019", "\u201a", "\u201b"):
            text = text.replace(q, q + q)
        return "'" + text + "'"
    return shlex.quote(text)


def clean_env():
    env = {k: v for k, v in os.environ.items() if not AGENT_VARS.match(k)}
    if sys.platform == "win32":
        env["PATH"] = fresh_windows_path() or env.get("PATH", "")
    return env


def fresh_windows_path():
    """PATH as a tab opened by hand would see it, so newly installed tools are found."""
    import winreg
    parts = []
    for root, sub in ((winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
                      (winreg.HKEY_CURRENT_USER, "Environment")):
        try:
            with winreg.OpenKey(root, sub) as key:
                parts.append(os.path.expandvars(winreg.QueryValueEx(key, "Path")[0]))
        except OSError:
            pass
    return ";".join(p for p in parts if p)


def in_wsl():
    try:
        return "microsoft" in Path("/proc/version").read_text().lower()
    except OSError:
        return False


def wsl_script(command):
    """The command in a small file that removes itself.

    On its way to a Windows Terminal tab in WSL a command line is read by several programs, each
    with its own special signs (; $ and quotes). A file name has none of those.
    """
    fd, path = tempfile.mkstemp(prefix="piy-open-", suffix=".sh")  # only this user can read it
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        f.write(f'rm -f -- "$0"\n{command}\nexec bash\n')
    return path


def launch(folder, name, command):
    """Opens the new tab. Returns a plain sentence about what happened, or raises OSError."""
    record = os.environ.get("PIY_OPEN_RECORD")
    if record:  # tests: write down what would run
        Path(record).write_text(json.dumps({"folder": str(folder), "name": name, "command": command}),
                                encoding="utf-8")
        return "recorded"
    env = clean_env()
    posix_line = f"cd {shlex.quote(str(folder))} && {command}; exec $SHELL -l"
    if sys.platform == "win32":
        wt = shutil.which("wt", path=env["PATH"]) or shutil.which("wt")
        if wt:
            subprocess.Popen([wt, "-w", "0", "new-tab", "--title", name, "-d", str(folder),
                              "powershell.exe", "-NoExit", "-Command", command.replace(";", "\\;")], env=env)
            return "opened a new tab"
        subprocess.Popen(["powershell.exe", "-NoExit", "-Command", command], cwd=folder, env=env,
                         creationflags=subprocess.CREATE_NEW_CONSOLE)
        return "opened a new window"
    if sys.platform == "darwin":
        script = ('tell application "Terminal"\n activate\n do script (system attribute "PIY_LINE")\nend tell')
        subprocess.run(["osascript", "-e", script], env=dict(env, PIY_LINE=posix_line), check=True)
        return "opened a new Terminal window"
    if in_wsl() and shutil.which("wt.exe"):
        distro = os.environ.get("WSL_DISTRO_NAME")  # this Linux, even if it isn't the default one
        subprocess.Popen(["wt.exe", "-w", "0", "new-tab", "--title", name, "wsl.exe",
                          *(["-d", distro] if distro else []), "--cd", str(folder),
                          "--", "bash", "-li", wsl_script(command)], env=env)
        return "opened a new tab"
    bash_line = ["bash", "-lic", posix_line]
    for args in (["gnome-terminal", "--tab", "--title", name, "--"],
                 ["konsole", "--new-tab", "-e"],
                 ["x-terminal-emulator", "-e"]):
        if shutil.which(args[0]):
            subprocess.Popen(args + bash_line, env=env)
            return "opened a new tab" if "--tab" in args or "--new-tab" in args else "opened a new window"
    raise OSError("no terminal program was found")


def cmd_open(name, prompt=None):
    issue = problem_with(name)
    if issue:
        print(f"Can't open '{name}': {issue}")
        tip = suggestion(name)
        if tip and not problem_with(tip):
            print(f"Try this instead: {tip}")
        return 1
    folder = PROJECTS / name
    if folder.is_file():
        print(f"There's a file (not a folder) called '{name}' in piy-projects. Nothing was opened.")
        return 1
    created = not folder.exists()
    folder.mkdir(parents=True, exist_ok=True)
    command = agent_command(name, folder, prompt)
    try:
        what = launch(folder, name, command)
    except (OSError, subprocess.CalledProcessError) as e:
        print(f"Couldn't open a terminal ({e}). Open one yourself and type:")
        print(f"  cd {folder}")
        print(f"  {command}")
        return 1
    print(f"{'Created' if created else 'Opened'} '{name}': {what} with {settings().get('agent', 'the agent')} running there.")
    return 0


def cmd_start(name):
    """Runs the agent in this terminal, in the project's folder (the piy-genie command uses it)."""
    if problem_with(name):
        print(problem_with(name))
        return 1
    folder = PROJECTS / name
    if not folder.is_dir():
        print(f"There's no project called '{name}' in {PROJECTS}.")
        return 1
    command = agent_command(name, folder, None)
    if os.environ.get("PIY_OPEN_RECORD"):
        return 0 if launch(folder, name, command) else 1
    shell = ["powershell.exe", "-NoProfile", "-Command", command] if sys.platform == "win32" else ["bash", "-lc", command]
    return subprocess.run(shell, cwd=folder, env=clean_env()).returncode


def main(argv):
    prompt = None
    if "--prompt" in argv:
        i = argv.index("--prompt")
        if i + 1 >= len(argv):
            print("--prompt needs the message after it.")
            return 2
        prompt = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    if len(argv) == 2 and argv[0] == "open":
        return cmd_open(argv[1], prompt)
    if len(argv) == 2 and argv[0] == "start":
        return cmd_start(argv[1])
    print(__doc__)
    return 0 if not argv or argv[0] in ("help", "-h", "--help") else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
