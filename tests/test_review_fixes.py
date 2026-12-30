"""Tests for the problems found in the December 2026 reviews (code review, sandbox rehearsal).

Each test names the problem it guards against. Everything runs in a throwaway home folder.
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import unittest

from test_lamp import OPEN, ROOT, Home

sys.dont_write_bytecode = True  # a cache file in genie/ would fail the fingerprint check
sys.path.insert(0, str(ROOT / "genie" / "tools"))
import piy_open  # noqa: E402


class FileFormats(Home):
    """Profiles and rules files keep their own encoding, BOM and line endings."""

    def profile(self):
        p = self.home / "Documents" / "WindowsPowerShell" / "Microsoft.PowerShell_profile.ps1"
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    @unittest.skipUnless(sys.platform == "win32", "PowerShell profiles are a Windows thing")
    def test_utf16_profile_is_kept_utf16(self):
        p = self.profile()
        p.write_bytes("function mine { 'é' }\r\n".encode("utf-16"))
        r = self.setup("shell")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        raw = p.read_bytes()
        self.assertTrue(raw.startswith(b"\xff\xfe"), "still UTF-16")
        text = raw.decode("utf-16")
        self.assertIn("function mine { 'é' }", text)
        self.assertIn("# >>> piy-lamp >>>", text)
        self.assertEqual(self.setup("uninstall").returncode, 0)
        self.assertIn("function mine", p.read_bytes().decode("utf-16"))

    @unittest.skipUnless(sys.platform == "win32", "PowerShell profiles are a Windows thing")
    def test_bom_and_crlf_survive(self):
        p = self.profile()
        p.write_bytes(b"\xef\xbb\xbf# \xc3\xa9kezet\r\n")
        self.assertEqual(self.setup("shell").returncode, 0)
        raw = p.read_bytes()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), "BOM kept")
        self.assertNotIn(b"\n", raw.replace(b"\r\n", b""), "only CRLF line endings")
        self.assertIn("# ékezet", raw.decode("utf-8-sig"))

    def test_claude_settings_with_bom(self):
        claude = self.home / ".claude"
        claude.mkdir()
        (claude / "settings.json").write_bytes(b"\xef\xbb\xbf" + json.dumps({"theme": "dark"}).encode())
        self.setup("copy-from", str(ROOT))
        r = self.setup("claude-extras")
        self.assertEqual(r.returncode, 0, r.stdout)
        raw = (claude / "settings.json").read_bytes()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        data = json.loads(raw.decode("utf-8-sig"))
        self.assertEqual((data["theme"], data["permissions"]["defaultMode"]), ("dark", "auto"))


class Markers(Home):
    def test_damaged_marker_changes_nothing(self):
        self.setup("copy-from", str(ROOT))
        self.setup("init", "claude")
        rules = self.home / ".claude" / "CLAUDE.md"
        rules.parent.mkdir(parents=True)
        broken = "mine A\n<!-- piy-lamp rules start -->\nold\nmine B\n"
        rules.write_text(broken, encoding="utf-8")
        for _ in range(2):
            r = self.setup("rules")
            self.assertEqual(r.returncode, 1)
            self.assertIn("damaged", r.stdout)
        self.assertEqual(rules.read_text(encoding="utf-8"), broken)


@unittest.skipIf(sys.platform == "win32", "login files are for Mac and Linux")
class LoginFiles(Home):
    def test_profile_is_plain_sh(self):
        self.assertEqual(self.setup("shell").returncode, 0)
        profile = self.home / ".profile" if sys.platform != "darwin" else self.home / ".zprofile"
        text = profile.read_text(encoding="utf-8")
        self.assertNotIn("piy-genie()", text)
        if shutil.which("dash"):
            self.assertEqual(subprocess.run(["dash", "-n", str(profile)]).returncode, 0)


class LoginBlockText(unittest.TestCase):
    def test_path_block_has_no_function_names(self):
        sys.path.insert(0, str(ROOT / "genie" / "tools"))
        import piy_setup
        self.assertNotIn("()", piy_setup.SH_PATH_BLOCK)
        self.assertIn("export PATH=", piy_setup.SH_PATH_BLOCK)


class Quoting(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "PowerShell quoting")
    def test_curly_quotes_cannot_end_the_string(self):
        q = piy_open.quote("it’s fine; Write-Output INJECTED #")
        inner = q[1:-1]
        for mark in ("'", "‘", "’", "‚", "‛"):
            # every quote mark inside comes as a doubled pair, so none ends the string
            self.assertEqual(len(re.findall(re.escape(mark) + "+", inner)),
                             len(re.findall("(?:" + re.escape(mark * 2) + ")+", inner)))
        if shutil.which("powershell.exe"):
            out = subprocess.run(["powershell.exe", "-NoProfile", "-Command", f"Write-Output {q}"],
                                 capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
            self.assertNotIn("INJECTED\n", out.replace("\r", "").split("fine;")[0])
            self.assertIn("Write-Output INJECTED", out)

    def test_one_line_only(self):
        self.assertNotIn("\n", piy_open.quote("line one\nline two"))


class TabOpener(Home):
    def test_prompt_is_never_dropped(self):
        project = self.home / "piy-projects" / "piy-aladin"
        project.mkdir(parents=True)
        store = self.home / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(project))
        store.mkdir(parents=True)
        (store / "old.jsonl").write_text("{}", encoding="utf-8")
        record = self.tmp / "record.json"
        env = dict(self.env, PIY_OPEN_RECORD=str(record), USERPROFILE=str(self.home), HOME=str(self.home))
        self.run_py(OPEN, "open", "piy-aladin", "--prompt", "Run the checklist", env=env)
        command = json.loads(record.read_text(encoding="utf-8"))["command"]
        self.assertIn("Run the checklist", command)
        self.assertNotIn("--continue", command)
        self.run_py(OPEN, "open", "piy-aladin", env=env)
        self.assertIn("--continue", json.loads(record.read_text(encoding="utf-8"))["command"])

    def test_start_checks_the_name(self):
        r = self.run_py(OPEN, "start", "x; rm -rf ~")
        self.assertEqual(r.returncode, 1)


class Download(Home):
    def copy_of_lamp(self):
        fake = self.tmp / "lamp"
        shutil.copytree(ROOT, fake, ignore=shutil.ignore_patterns(".git", "__pycache__", "node_modules"))
        return fake

    def test_install_file_must_be_the_one_followed(self):
        good = hashlib.sha256((ROOT / "INSTALL.md").read_bytes()).hexdigest()
        r = self.setup("copy-from", str(ROOT), "--expect-install-sha", "0" * 64)
        self.assertEqual(r.returncode, 1)
        self.assertIn("not the file you are following", r.stdout)
        r = self.setup("copy-from", str(ROOT), "--expect-install-sha", good)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_paths_outside_the_folders_are_refused(self):
        fake = self.copy_of_lamp()
        install = fake / "INSTALL.md"
        text = install.read_text(encoding="utf-8")
        install.write_text(text.replace("<!-- fingerprints end -->",
                                        "| `genie/../../evil.txt` | `" + "a" * 64 + "` |\n<!-- fingerprints end -->"),
                           encoding="utf-8")
        r = self.setup("copy-from", str(fake))
        self.assertEqual(r.returncode, 1)
        self.assertIn("isn't allowed", r.stdout)

    def test_files_dropped_by_a_newer_version_are_removed(self):
        self.assertEqual(self.setup("copy-from", str(ROOT)).returncode, 0)
        hub = self.home / "piy-projects" / "piy-genie"
        manifest = hub / "tools" / "piy-lamp-files.txt"
        old = hub / "tools" / "old_tool.py"
        old.write_text("old", encoding="utf-8")
        manifest.write_text(manifest.read_text(encoding="utf-8") + "piy-projects/piy-genie/tools/old_tool.py\n",
                            encoding="utf-8")
        mine = hub / "tools" / "my_own.py"
        mine.write_text("mine", encoding="utf-8")
        r = self.setup("copy-from", str(ROOT))
        self.assertIn("removed", r.stdout)
        self.assertFalse(old.exists())
        self.assertTrue(mine.exists(), "files the user made stay")
        self.assertIn("nothing changed", self.setup("copy-from", str(ROOT)).stdout)
        notes = hub / "AGENTS.md"
        notes.write_text("my own hub notes", encoding="utf-8")
        for _ in range(3):
            self.setup("copy-from", str(ROOT))
        self.assertEqual(notes.read_text(encoding="utf-8"), "my own hub notes", "hub notes are never removed")


class ClaudeFiles(Home):
    def test_own_status_line_and_own_skill_are_left_alone(self):
        self.setup("copy-from", str(ROOT))
        self.setup("init", "claude")
        claude = self.home / ".claude"
        own = claude / "skills" / "piy-save" / "SKILL.md"
        own.parent.mkdir(parents=True)
        own.write_text("my very own save skill", encoding="utf-8")
        (claude / "settings.json").write_text(json.dumps(
            {"statusLine": {"type": "command", "command": "node ~/.claude/statusline.js"},
             "permissions": {"defaultMode": "plan"}}), encoding="utf-8")
        self.assertEqual(self.setup("claude-extras").returncode, 0)
        self.assertEqual(own.read_text(encoding="utf-8"), "my very own save skill")
        data = json.loads((claude / "settings.json").read_text(encoding="utf-8"))
        self.assertEqual(data["statusLine"]["command"], "node ~/.claude/statusline.js")
        self.assertEqual(data["permissions"]["defaultMode"], "auto")
        self.assertTrue((claude / "skills" / "piy-sops" / "SKILL.md").exists())
        self.assertEqual(self.setup("uninstall").returncode, 0)
        self.assertEqual(own.read_text(encoding="utf-8"), "my very own save skill")
        self.assertFalse((claude / "skills" / "piy-sops").exists())
        data = json.loads((claude / "settings.json").read_text(encoding="utf-8"))
        self.assertEqual(data["permissions"]["defaultMode"], "plan", "the old mode comes back")


    def test_update_refreshes_both_skills(self):
        self.setup("copy-from", str(ROOT))
        self.setup("init", "claude")
        self.setup("claude-extras")
        for skill in ("piy-save", "piy-sops"):
            new = self.home / "piy-projects" / "piy-genie" / "skills" / skill / "SKILL.md"
            new.write_text(new.read_text(encoding="utf-8") + "\nnewer version\n", encoding="utf-8")
        self.assertNotIn("Kept your own", self.setup("claude-extras").stdout)
        for skill in ("piy-save", "piy-sops"):
            text = (self.home / ".claude" / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("newer version", text)


class SaveHelper(Home):
    def test_uploads_after_taking_a_key_out(self):
        def git(*args):
            return subprocess.run(["git", *args], cwd=project, env=env, capture_output=True, text=True, check=True).stdout
        project = self.home / "piy-projects" / "demo"
        project.mkdir(parents=True)
        env = dict(self.env, PIY_SAVE_NO_SOPS="1", GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
                   GIT_COMMITTER_EMAIL="t@t")
        remote = self.tmp / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
        git("init", "-q", "-b", "main")
        git("remote", "add", "origin", str(remote))
        fake = "ghp_" + "a1B2c3D4e5F6" * 3  # made up
        (project / "a.txt").write_text(f"token = {fake}\n", encoding="utf-8")
        git("add", "-A")
        git("commit", "-q", "-m", "oops")
        (project / "a.txt").write_text("clean\n", encoding="utf-8")
        r = subprocess.run([sys.executable, "-B", str(ROOT / "genie" / "skills" / "piy-save" / "piy_save.py"),
                            "save", "-m", "Clean"], cwd=project, env=env, capture_output=True, text=True,
                           encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("key taken out", r.stdout)
        self.assertIn("uploaded: ", r.stdout)
        self.assertNotIn("not uploaded:", r.stdout)
        self.assertEqual(git("rev-parse", "HEAD"), git("rev-parse", "origin/main"))
        self.assertNotIn(fake, git("log", "-p", "origin/main"))


class Rules(Home):
    def test_old_agents_rules_go_when_the_agent_changes(self):
        self.setup("copy-from", str(ROOT))
        self.setup("init", "codex")
        self.assertEqual(self.setup("rules").returncode, 0)
        codex = self.home / ".codex" / "AGENTS.md"
        self.assertIn("piy-lamp rules start", codex.read_text(encoding="utf-8"))
        self.setup("init", "claude")
        self.assertEqual(self.setup("rules").returncode, 0)
        self.assertNotIn("piy-lamp rules start", codex.read_text(encoding="utf-8"))
        self.assertIn("piy-lamp rules start", (self.home / ".claude" / "CLAUDE.md").read_text(encoding="utf-8"))

    def test_rules_never_start_an_update_alone(self):
        rules = (ROOT / "genie" / "rules.md").read_text(encoding="utf-8")
        self.assertNotIn("when a tool stops working)", rules)
        self.assertIn("only when I ask", rules)
        self.assertIn("raw.githubusercontent.com", rules)


class TypeScriptChecker(Home):
    def test_needs_typescript_right_beside_it(self):
        import piy_setup
        good = subprocess.CompletedProcess([], 0)
        real = piy_setup.run
        try:
            for where, modules in (("win", "win"), ("unix/bin", "unix/lib")):
                (self.tmp / where).mkdir(parents=True)
                good.stdout = str(self.tmp / where / "typescript-language-server") + "\n"
                piy_setup.run = lambda *a, **k: good
                self.assertFalse(piy_setup.ts_checker(), "alone: it can't start")
                (self.tmp / modules / "node_modules" / "typescript").mkdir(parents=True)
                self.assertTrue(piy_setup.ts_checker())
        finally:
            piy_setup.run = real


class InstallText(unittest.TestCase):
    def test_every_python_command_is_isolated_and_absolute(self):
        text = (ROOT / "INSTALL.md").read_text(encoding="utf-8")
        body = text[:text.index("## File fingerprints")]
        for cmd in re.findall(r"`([^`]*python[^`]*\.py[^`]*)`", body):
            self.assertIn("-I", cmd.split(), cmd)
            self.assertNotRegex(cmd, r"(^|\s)tools/", f"relative path: {cmd}")

    def test_students_make_no_folders_and_get_one_agent_message(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        install = (ROOT / "INSTALL.md").read_text(encoding="utf-8")
        for text in (readme, install):
            self.assertNotIn("mkdir", text)
        message = re.search(r"Install or update piy-genie for me\..*?do myself\.", readme, re.S)
        assert message
        self.assertIn(message.group(), " ".join(install.split()), "the same message in both files")

    def test_windows_download_uses_real_curl(self):
        text = (ROOT / "INSTALL.md").read_text(encoding="utf-8")
        self.assertIn("curl.exe", text)


if __name__ == "__main__":
    unittest.main()
