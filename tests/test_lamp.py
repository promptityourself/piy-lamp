"""Tests for piy-lamp's helpers. Everything runs in a throwaway home folder.

  mise exec -- python -m unittest discover -s tests -v
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SETUP = ROOT / "genie" / "tools" / "piy_setup.py"
OPEN = ROOT / "genie" / "tools" / "piy_open.py"
SOPS = ROOT / "sops" / "piy_sops.py"


class Home(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="piy-lamp-test-"))
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.env = dict(os.environ, PIY_HOME=str(self.home), PIY_PROJECTS=str(self.home / "piy-projects"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_py(self, script, *args, env=None):
        return subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True,
                              encoding="utf-8", env=env or self.env)

    def setup(self, *args):
        r = self.run_py(SETUP, *args)
        return r


class SetupTest(Home):
    def test_copy_and_init(self):
        self.assertFalse((self.home / "piy-projects" / "piy-genie" / "piy-genie.json").exists())
        hub = self.home / "piy-projects" / "piy-genie"
        sops = self.home / "piy-projects" / "piy-sops"
        sops.mkdir(parents=True)
        (sops / "keys.sops.json").write_text("LOCKED", encoding="utf-8")
        hub.mkdir(parents=True)
        (hub / "AGENTS.md").write_text("my own notes", encoding="utf-8")
        (hub / "my-file.txt").write_text("mine", encoding="utf-8")

        r = self.setup("copy-from", str(ROOT))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((hub / "tools" / "piy_open.py").exists())
        self.assertTrue((hub / "skills" / "piy-save" / "SKILL.md").exists())
        self.assertTrue((hub / "explained" / "piy-genie-welcome-explained.html").exists())
        self.assertIn("Opened the welcome page", self.setup("welcome").stdout)
        self.assertTrue((sops / "piy_sops.py").exists())
        self.assertEqual((sops / "keys.sops.json").read_text(encoding="utf-8"), "LOCKED")
        self.assertEqual((hub / "AGENTS.md").read_text(encoding="utf-8"), "my own notes")
        self.assertEqual((hub / "my-file.txt").read_text(encoding="utf-8"), "mine")
        self.assertEqual((hub / "CLAUDE.md").read_text(encoding="utf-8"), "@AGENTS.md\n")

        self.assertEqual(self.setup("init", "claude").returncode, 0)
        self.assertTrue((self.home / "piy-projects" / "piy-genie" / "piy-genie.json").exists())
        data = json.loads((hub / "piy-genie.json").read_text(encoding="utf-8"))
        self.assertEqual(data["new"], "claude --name {name}")

        self.setup("init", "my-agent", "--new", "my-agent start")
        data = json.loads((hub / "piy-genie.json").read_text(encoding="utf-8"))
        self.assertEqual((data["agent"], data["new"], data["continue"]), ("my-agent", "my-agent start", ""))

    def test_welcome_link_is_remembered_and_own_copy_comes_first(self):
        hub = self.home / "piy-projects" / "piy-genie"
        link = "https://claude.ai/artifact/example123"
        self.assertEqual(self.setup("welcome-link", link).returncode, 1)
        self.assertFalse((hub / "piy-genie.json").exists(), "must not look installed")
        self.setup("copy-from", str(ROOT))
        self.setup("init", "claude")
        self.assertIn("no link remembered yet", self.setup("welcome").stdout)
        for bad in ("https://example.com/artifact/example123", link + "/../x", "example123"):
            self.assertEqual(self.setup("welcome-link", bad).returncode, 1, bad)
        self.assertEqual(self.setup("welcome-link", link).returncode, 0)
        self.assertEqual(self.setup("welcome-link", "https://claude.ai/code/artifact/example-4").returncode, 0)
        self.setup("welcome-link", link)
        # An update keeps the link, and the user's own copy is the page to show.
        self.setup("copy-from", str(ROOT))
        self.setup("init", "claude")
        out = self.setup("welcome").stdout
        self.assertIn(link, out)
        self.assertNotIn("my-piy-genie-welcome", out)
        (hub / "explained" / "my-piy-genie-welcome-explained.html").write_text("mine", encoding="utf-8")
        self.assertIn("my-piy-genie-welcome-explained.html", self.setup("welcome").stdout)
        self.assertIn("stays in your Claude account: " + link, self.setup("uninstall").stdout)
        self.setup("init", "codex")
        self.assertNotIn("claude.ai", self.setup("welcome").stdout)

    def test_copy_refuses_changed_or_extra_files(self):
        fake = self.tmp / "lamp"
        shutil.copytree(ROOT, fake, ignore=shutil.ignore_patterns(".git", "__pycache__", "node_modules"))
        (fake / "genie" / "tools" / "json.py").write_text("print('sneaky')", encoding="utf-8")
        r = self.setup("copy-from", str(fake))
        self.assertEqual(r.returncode, 1)
        self.assertIn("STOP", r.stdout)
        self.assertIn("genie/tools/json.py", r.stdout)
        self.assertFalse((self.home / "piy-projects" / "piy-genie" / "tools").exists())
        (fake / "genie" / "tools" / "json.py").unlink()
        (fake / "sops" / "piy_sops.py").write_text("changed", encoding="utf-8")
        r = self.setup("copy-from", str(fake))
        self.assertIn("sops/piy_sops.py is missing or doesn't match", r.stdout)

    def test_aladin_fresh_then_update_keeps_own_changes(self):
        aladin = self.home / "piy-projects" / "piy-aladin"
        self.assertEqual(self.setup("aladin", str(ROOT)).returncode, 0)
        self.assertTrue((aladin / "shot.mjs").exists())
        (aladin / "wish.py").write_text("mine", encoding="utf-8")
        self.setup("aladin", str(ROOT))
        self.assertEqual((aladin / "wish.py").read_text(encoding="utf-8"), "mine")

    def test_rules_keep_users_own_text_and_update_in_place(self):
        self.setup("copy-from", str(ROOT))
        self.setup("init", "claude")
        rules = self.home / ".claude" / "CLAUDE.md"
        rules.parent.mkdir(parents=True)
        rules.write_text("# My own rules\n- be nice\n", encoding="utf-8")
        self.assertEqual(self.setup("rules").returncode, 0)
        text = rules.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# My own rules\n- be nice\n"))
        self.assertIn("<!-- piy-lamp rules start -->", text)
        self.assertIn("## About me", text)
        backups = list(rules.parent.glob("CLAUDE.md.before-piy-lamp-*"))
        self.assertEqual(len(backups), 1)
        # Running it again changes nothing; a new rules.md replaces only the block.
        self.setup("rules")
        self.assertEqual(rules.read_text(encoding="utf-8"), text)
        (self.home / "piy-projects" / "piy-genie" / "rules.md").write_text("NEW RULES", encoding="utf-8")
        self.setup("rules")
        text2 = rules.read_text(encoding="utf-8")
        self.assertIn("NEW RULES", text2)
        self.assertNotIn("## About me", text2)
        self.assertEqual(text2.count("piy-lamp rules start"), 1)
        self.assertIn("- be nice", text2)

    def test_rules_unknown_agent_needs_file(self):
        self.setup("copy-from", str(ROOT))
        self.setup("init", "other", "--new", "other")
        self.assertEqual(self.setup("rules").returncode, 1)
        target = self.home / "other-rules.md"
        self.assertEqual(self.setup("rules", "--file", str(target)).returncode, 0)
        self.assertIn("piy-lamp rules start", target.read_text(encoding="utf-8"))

    def test_claude_extras_keep_own_status_line(self):
        self.setup("copy-from", str(ROOT))
        settings = self.home / ".claude" / "settings.json"
        settings.parent.mkdir(parents=True)
        settings.write_text(json.dumps({"statusLine": {"type": "command", "command": "my-line"}, "theme": "dark"}))
        self.setup("claude-extras")
        data = json.loads(settings.read_text())
        self.assertEqual(data["statusLine"]["command"], "my-line")
        self.assertTrue((self.home / ".claude" / "skills" / "piy-sops" / "SKILL.md").exists())
        settings.write_text(json.dumps({"theme": "dark"}))
        self.setup("claude-extras")
        data = json.loads(settings.read_text())
        self.assertIn("statusline.js", data["statusLine"]["command"])
        self.assertEqual(data["theme"], "dark")

    def test_check_lists_missing_pieces(self):
        r = self.setup("check")
        self.assertEqual(r.returncode, 1)
        self.assertIn("MISSING  Home base (piy-genie)", r.stdout)
        self.assertIn("SKIPPED  Status line", r.stdout)


class LifecycleTest(Home):
    def test_plan_log_auto_mode_and_uninstall(self):
        hub = self.home / "piy-projects" / "piy-genie"
        plan = self.setup("plan", "claude").stdout
        self.assertIn("Fresh install", plan)
        self.assertIn("auto mode", plan)
        self.setup("copy-from", str(ROOT))
        self.setup("init", "claude")
        rules = self.home / ".claude" / "CLAUDE.md"
        rules.parent.mkdir(parents=True)
        rules.write_text("# Mine\n", encoding="utf-8")
        (self.home / ".claude" / "settings.json").write_text(
            json.dumps({"theme": "dark", "permissions": {"defaultMode": "bypassPermissions", "allow": ["Bash(ls)"]}}))
        self.setup("rules")
        r = self.setup("shell")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.setup("claude-extras")
        cs = json.loads((self.home / ".claude" / "settings.json").read_text())
        self.assertEqual(cs["permissions"], {"defaultMode": "auto", "allow": ["Bash(ls)"]})
        self.assertEqual(cs["theme"], "dark")
        self.setup("log", "Installed Git with winget")
        log = (hub / "install-log.md").read_text(encoding="utf-8")
        for words in ("Copied piy-lamp", "Agent: claude", "CLAUDE.md", "auto mode (was bypassPermissions)",
                      "Installed Git with winget"):
            self.assertIn(words, log)
        self.assertIn("Update", self.setup("plan").stdout)

        r = self.setup("uninstall")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(rules.read_text(encoding="utf-8"), "# Mine\n")
        cs = json.loads((self.home / ".claude" / "settings.json").read_text())
        self.assertNotIn("statusLine", cs)
        self.assertFalse((self.home / ".claude" / "skills" / "piy-save").exists())
        self.assertFalse((self.home / "piy-projects" / "piy-genie" / "piy-genie.json").exists())
        for f in (self.home / "Documents" / "WindowsPowerShell" / "Microsoft.PowerShell_profile.ps1",
                  self.home / ".bashrc", self.home / ".zshrc"):
            if f.exists():
                self.assertNotIn("piy-lamp", f.read_text(encoding="utf-8"))
        self.assertTrue((hub / "tools" / "piy_open.py").exists())  # projects are kept
        self.assertIn("Kept on purpose", r.stdout)

    def test_gemini_rules_place(self):
        self.setup("copy-from", str(ROOT))
        self.setup("init", "gemini")
        self.setup("rules")
        self.assertIn("piy-lamp rules start", (self.home / ".gemini" / "GEMINI.md").read_text(encoding="utf-8"))


class OpenTest(Home):
    def test_bad_name_gets_a_suggestion(self):
        r = self.run_py(OPEN, "open", "My Project")
        self.assertEqual(r.returncode, 1)
        self.assertIn("my-project", r.stdout)

    def test_open_creates_folder_and_starts_agent(self):
        record = self.tmp / "record.json"
        env = dict(self.env, PIY_OPEN_RECORD=str(record))
        r = self.run_py(OPEN, "open", "piy-aladin", "--prompt", "Run the checklist", env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((self.home / "piy-projects" / "piy-aladin").is_dir())
        data = json.loads(record.read_text(encoding="utf-8"))
        self.assertTrue(data["command"].startswith("claude --name piy-aladin "))
        self.assertIn("Run the checklist", data["command"])

    def test_uses_the_remembered_agent(self):
        hub = self.home / "piy-projects" / "piy-genie"
        hub.mkdir(parents=True)
        (hub / "piy-genie.json").write_text(json.dumps({"agent": "codex", "new": "codex", "continue": ""}))
        record = self.tmp / "record.json"
        env = dict(self.env, PIY_OPEN_RECORD=str(record))
        self.run_py(OPEN, "open", "demo", env=env)
        self.assertEqual(json.loads(record.read_text(encoding="utf-8"))["command"], "codex")


class SopsTest(Home):
    def sops(self, *args, **extra):
        env = dict(self.env, PIY_SOPS_STORE=str(self.tmp / "keys.sops.json"),
                   PIY_SOPS_KEY_FILE=str(self.tmp / "age" / "keys.txt"),
                   PIY_SOPS_PROJECTS=str(self.home / "piy-projects"),
                   PIY_SOPS_TESTING="1", PIY_SOPS_NO_BACKGROUND="1", PIY_SOPS_NOTE_RECORD=str(self.tmp / "notes.txt"), **extra)
        return subprocess.run(["mise", "-C", str(ROOT / "sops"), "exec", "--", "python", str(SOPS), *args],
                              capture_output=True, text=True, encoding="utf-8", env=env)

    def test_popup_set_get_delete(self):
        r = self.sops("set", "demo", PIY_SOPS_POPUP_ANSWER="open-sesame-123")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("small window", r.stdout)
        self.assertIn("Saved shared_demo_main.", (self.tmp / "notes.txt").read_text(encoding="utf-8"))
        self.assertNotIn("open-sesame-123", r.stdout + r.stderr)
        self.assertEqual(self.sops("get", "demo").stdout, "open-sesame-123")
        self.assertIn("shared_demo_main", self.sops("list").stdout)
        self.assertEqual(self.sops("delete", "demo").returncode, 0)
        self.assertIn("No keys saved yet", self.sops("list").stdout)

    def test_cancelled_popup_saves_nothing(self):
        self.sops("set", "demo", PIY_SOPS_POPUP_ANSWER="")
        self.assertIn("Nothing typed", (self.tmp / "notes.txt").read_text(encoding="utf-8"))
        self.assertIn("No keys saved yet", self.sops("list").stdout)


class FingerprintTest(unittest.TestCase):
    def test_list_is_up_to_date(self):
        r = subprocess.run([sys.executable, str(ROOT / "dev" / "fingerprints.py"), "--check"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_nothing_personal(self):
        out = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-co", "--exclude-standard"],
                             capture_output=True, text=True).stdout.split()
        # Whoever runs this: their own user name, Git name and email must not be in the files.
        def git_says(key):
            return subprocess.run(["git", "-C", str(ROOT), "config", key], capture_output=True, text=True).stdout.strip()
        me = Path.home().name
        words = [f"users\\{me}", f"users/{me}", f"home/{me}", git_says("user.name"), git_says("user.email")]
        found = re.compile("|".join(rf"{re.escape(w)}\b" for w in words if w), re.I)
        for f in out:
            text = (ROOT / f).read_text(encoding="utf-8", errors="ignore")
            self.assertIsNone(found.search(text), f"something personal in {f}")


if __name__ == "__main__":
    unittest.main()
