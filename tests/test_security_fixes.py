"""Tests for the security findings of 2026-12-30 (tab opener, save helper, status line, key safe).

Each test names the problem it guards against. Everything runs in a throwaway home folder.
"""
import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from test_lamp import ROOT, SOPS, Home

sys.dont_write_bytecode = True  # a cache file in genie/ would fail the fingerprint check
sys.path.insert(0, str(ROOT / "genie" / "tools"))
import piy_open  # noqa: E402

SAVE = ROOT / "genie" / "skills" / "piy-save" / "piy_save.py"
STATUS = ROOT / "genie" / "tools" / "statusline.js"
FAKE = "ghp_" + "a1B2c3D4e5F6" * 3  # made up
IDENTITY = {f"GIT_{who}_{what}": "t@t" for who in ("AUTHOR", "COMMITTER") for what in ("NAME", "EMAIL")}


class FirstMessage(Home):
    def arrives_as(self, message):
        """What the agent really receives, through this computer's own shell."""
        dump = self.tmp / "dump.py"
        dump.write_text("import json, sys\nprint(json.dumps(sys.argv[1:]))\n", encoding="utf-8")
        python = Path(sys.executable).as_posix()
        if sys.platform == "win32":
            shell = ["powershell.exe", "-NoProfile", "-Command", f"& '{python}' '{dump}' {piy_open.quote(message)}"]
        else:
            shell = ["bash", "-c", f"'{python}' '{dump}' {piy_open.quote(message)}"]
        r = subprocess.run(shell, capture_output=True, text=True, encoding="utf-8")
        return json.loads(r.stdout)

    def test_double_quotes_dont_break_the_message_apart(self):
        got = self.arrives_as('Say "hello big world" and "--dangerous flag" now')
        self.assertEqual(len(got), 1, got)
        self.assertEqual(got[0].replace('"', "'"), "Say 'hello big world' and '--dangerous flag' now")

    def test_other_signs_arrive_unchanged(self):
        for message in ("a; b $(c) `d` & e | f %PATH% it's \\", "plain"):
            self.assertEqual([g.strip() for g in self.arrives_as(message)], [message])

    def test_leading_dash_is_not_an_option(self):
        got = self.arrives_as("--version please")
        self.assertEqual([g.strip() for g in got], ["--version please"])
        self.assertFalse(got[0].startswith("-"))

    def test_wsl_tab_gets_no_part_of_the_message_on_its_command_line(self):
        message = "one; calc.exe $(touch pwned) \"two\" 'three'"
        with mock.patch.object(piy_open.sys, "platform", "linux"), \
                mock.patch.object(piy_open, "in_wsl", return_value=True), \
                mock.patch.object(piy_open.shutil, "which", return_value="wt.exe"), \
                mock.patch.dict(os.environ, {"WSL_DISTRO_NAME": "Ubuntu"}), \
                mock.patch.object(piy_open.subprocess, "Popen") as popen:
            os.environ.pop("PIY_OPEN_RECORD", None)
            command = "printf '%s\\n' " + piy_open.quote(message)
            piy_open.launch("/home/t/piy-projects/demo", "demo", command)
        args = popen.call_args[0][0]
        script = Path(args[-1])
        self.addCleanup(lambda: script.unlink(missing_ok=True))
        for a in args[:-1]:
            self.assertRegex(a, r"^[\w./-]+$")
        self.assertNotIn(";", args[-1])
        self.assertIn(command, script.read_text(encoding="utf-8"))
        bash = shutil.which("bash")
        if bash and "system32" not in bash.lower():
            r = subprocess.run([bash, script.as_posix()], capture_output=True, text=True, cwd=self.tmp,
                               stdin=subprocess.DEVNULL)
            self.assertEqual(r.stdout.strip(), message)
            self.assertFalse((self.tmp / "pwned").exists())
            self.assertFalse(script.exists(), "the script removes itself")


class Saving(Home):
    def setUp(self):
        super().setUp()
        self.project = self.home / "piy-projects" / "demo"
        self.project.mkdir(parents=True)
        self.env.update(IDENTITY, PIY_SAVE_NO_SOPS="1")
        self.remote = self.tmp / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", str(self.remote)], check=True)
        self.git("init", "-q", "-b", "main")
        self.git("remote", "add", "origin", str(self.remote))

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.project, env=self.env, capture_output=True,
                              text=True, encoding="utf-8", check=True).stdout

    def commit(self, name, text, message="work"):
        (self.project / name).write_text(text, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def helper(self, *args):
        r = subprocess.run([sys.executable, "-B", str(SAVE), *args], cwd=self.project, env=self.env,
                           capture_output=True, text=True, encoding="utf-8")
        self.assertNotIn("Traceback", r.stderr)
        self.assertNotIn(FAKE, r.stdout + r.stderr)
        return r

    def on_remote(self):
        return subprocess.run(["git", "-C", str(self.remote), "log", "--all", "-p", "--text"],
                              capture_output=True).stdout

    def stand_in(self, name, body):
        """A stand-in program (Python) that comes first on the PATH."""
        folder = self.tmp / "bin"
        folder.mkdir(exist_ok=True)
        script = folder / f"{name}_stand_in.py"
        script.write_text(body, encoding="utf-8")
        if os.name == "nt":
            (folder / f"{name}.cmd").write_text(f'@"{sys.executable}" "{script}" %*\n', encoding="utf-8")
        else:
            (folder / name).write_text(f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n', encoding="utf-8")
            (folder / name).chmod(0o755)
        self.env["PATH"] = str(folder) + os.pathsep + self.env["PATH"]
        return script

    # ---- the scan looks everywhere ----

    def assert_blocked(self, name):
        self.assertIn(name, self.helper("scan").stdout)
        r = self.helper("save", "-m", "x")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("not saved: KEY", r.stdout)
        self.assertEqual(self.on_remote(), b"")

    def test_big_files_are_searched(self):
        (self.project / "big.log").write_text("a" * 3_000_000 + f"\n{FAKE}\n", encoding="utf-8")
        self.assert_blocked("big.log")

    def test_utf16_files_are_searched(self):
        for n, encoding in enumerate(("utf-16", "utf-16-le", "utf-16-be")):
            with self.subTest(encoding):
                f = self.project / f"wide{n}.txt"
                f.write_bytes(f"my notes\r\n{FAKE}\r\n".encode(encoding))
                self.assert_blocked(f.name)
                f.unlink()

    def test_the_word_example_does_not_hide_a_real_key(self):
        (self.project / "a.py").write_text(f"get('https://example.com', '{FAKE}')  # sample\n", encoding="utf-8")
        self.assert_blocked("a.py")

    def test_made_up_keys_are_let_through(self):
        (self.project / "a.md").write_text('password = "example-horse-42"\nAKIA' 'IOSFODNN7EXAMPLE\n', encoding="utf-8")
        self.assertEqual(self.helper("save", "-m", "x").returncode, 0)

    def test_an_example_line_does_not_hide_a_password(self):
        (self.project / "a.md").write_text('password = "correct-' 'horse-42"  (example)\n', encoding="utf-8")
        self.assert_blocked("a.md")

    @unittest.skipUnless(sys.platform == "win32", "only Windows looks in the current folder first")
    def test_programs_inside_the_project_are_not_used(self):
        self.env.pop("NoDefaultCurrentDirectoryInExePath", None)
        shutil.copy(Path(os.environ["SystemRoot"]) / "System32" / "whoami.exe", self.project / "git.exe")
        (self.project / "piy-sops.cmd").write_text(f'@echo x> "{self.tmp / "ran"}"\n', encoding="utf-8")
        self.saved_key_stand_in()
        r = self.helper("save", "--local", "-m", "x")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse((self.tmp / "ran").exists())

    def test_utf16_key_in_an_earlier_save_point_is_taken_out(self):
        (self.project / "w.txt").write_bytes(f"{FAKE}\r\n".encode("utf-16"))
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "oops")
        (self.project / "w.txt").write_text("clean\n", encoding="utf-8")
        r = self.helper("save", "-m", "x")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("key taken out", r.stdout)
        self.assertNotIn(FAKE.encode("utf-16-le"), self.on_remote())

    # ---- a failed search is not a clean one ----

    def test_unreadable_history_stops_the_upload(self):
        self.commit("a.txt", "one\n")
        first = self.git("rev-parse", "HEAD:a.txt").strip()
        self.commit("a.txt", "two\n")
        self.git("rev-parse", "HEAD")
        broken = self.project / ".git" / "objects" / first[:2] / first[2:]
        broken.chmod(0o644)
        broken.unlink()
        for args in (("scan",), ("save", "-m", "x")):
            r = self.helper(*args)
            self.assertNotEqual(r.returncode, 0, r.stdout)
            self.assertIn("could not search", r.stdout + r.stderr)
        self.assertEqual(self.on_remote(), b"")

    # ---- saved keys ----

    def saved_key_stand_in(self, *lines, works=True):
        del self.env["PIY_SAVE_NO_SOPS"]
        text = "Security check of demo: searched for 1 saved keys.\n" + "\n".join(lines) if works else "sops failed"
        self.stand_in("piy-sops", f"print({text!r})\n")

    def test_save_itself_looks_for_saved_keys(self):
        (self.project / "a.txt").write_text("x", encoding="utf-8")
        self.saved_key_stand_in(f"  - shared_demo_main: project file: {self.project / 'a.txt'}")
        r = self.helper("save", "-m", "x")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("not saved: SAVED KEY shared_demo_main is in a.txt", r.stdout)
        self.assertEqual(self.on_remote(), b"")

    def test_saved_key_in_a_file_git_leaves_out_does_not_stop_the_save(self):
        (self.project / ".gitignore").write_text("local.txt\n", encoding="utf-8")
        (self.project / "local.txt").write_text("x", encoding="utf-8")
        self.saved_key_stand_in(f"  - shared_demo_main: project file: {self.project / 'local.txt'}")
        self.assertEqual(self.helper("save", "-m", "x").returncode, 0)

    def test_saved_key_in_a_waiting_save_point_is_taken_out(self):
        self.commit("a.txt", "uploaded\n")
        self.git("push", "-q", "-u", "origin", "HEAD")
        self.commit("a.txt", "my-saved-value\n")
        bad = self.git("rev-parse", "--short", "HEAD").strip()
        self.commit("a.txt", "clean\n")
        self.saved_key_stand_in(f"  - shared_demo_main: Git/GitHub history: commit {bad} work")
        r = self.helper("save", "-m", "x")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("key taken out", r.stdout)
        self.assertNotIn(b"my-saved-value", self.on_remote())

    def test_saved_key_already_on_github_does_not_block_forever(self):
        self.commit("a.txt", "old\n")
        self.git("push", "-q", "-u", "origin", "HEAD")
        old = self.git("rev-parse", "--short", "HEAD").strip()
        self.commit("a.txt", "new\n")
        self.saved_key_stand_in(f"  - shared_demo_main: Git/GitHub history: commit {old} work")
        r = self.helper("save", "-m", "x")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertNotIn("key taken out", r.stdout)

    def test_failed_saved_key_search_saves_but_does_not_upload(self):
        (self.project / "a.txt").write_text("x", encoding="utf-8")
        self.saved_key_stand_in(works=False)
        r = self.helper("save", "-m", "x")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("saved: ", r.stdout)
        self.assertIn("not uploaded: could not search", r.stdout)
        self.assertEqual(self.on_remote(), b"")

    # ---- only to a private copy ----

    def upload_to_github(self, answer, url="https://github.com/someone/demo.git"):
        """GitHub is played by a stand-in; Git itself really pushes to the local folder."""
        gh = self.stand_in("gh", "import os, sys\nopen(os.environ['GH_LOG'], 'a').write(' '.join(sys.argv[1:]))\n"
                                 f"print({answer!r})\nsys.exit({0 if answer else 1})\n")
        self.env["GH_LOG"] = str(self.tmp / "gh.log")
        self.env["PIY_SAVE_GH"] = f'"{sys.executable}" "{gh}"'
        self.git("remote", "set-url", "origin", url)
        (self.project / "a.txt").write_text("x", encoding="utf-8")
        return self.helper("save", "-m", "x")

    def test_public_copy_gets_nothing(self):
        for url in ("https://github.com/someone/demo.git", "git@github.com:someone/demo.git",
                    "ssh://git@github.com/someone/demo", "https://me@GitHub.com/someone/demo/"):
            with self.subTest(url):
                r = self.upload_to_github("false", url)
                self.assertEqual(r.returncode, 5, r.stdout)
                self.assertIn("not uploaded: the GitHub copy is public", r.stdout)
                self.assertIn("github.com/someone/demo ", (self.tmp / "gh.log").read_text())

    def test_unknown_copy_gets_nothing(self):
        r = self.upload_to_github("")
        self.assertEqual(r.returncode, 4, r.stdout)
        self.assertIn("upload failed: could not check", r.stdout)

    def test_only_github_itself_is_asked(self):
        for url in ("https://elsewhere.invalid/someone/demo.git", "http://github.com/someone/demo.git",
                    "https://github.com@elsewhere.invalid/someone/demo", "https://elsewhere.invalid/github.com/a/b",
                    "https://elsewhere.invalid#@github.com/a/b", "https://elsewhere.invalid?@github.com/a/b",
                    "https://elsewhere.invalid\\@github.com/a/b", "https://g\u0131thub.com/a/b"):
            with self.subTest(url):
                r = self.upload_to_github("true", url)
                self.assertEqual(r.returncode, 4, r.stdout)
                self.assertIn("upload failed: could not check", r.stdout)
                self.assertFalse((self.tmp / "gh.log").exists())

    def test_a_sign_in_inside_the_address_is_never_shown(self):
        r = self.upload_to_github("false", "https://my-sign-in@github.com/someone/demo.git")
        shown = r.stdout + self.helper("check").stdout + (self.tmp / "gh.log").read_text()
        self.assertIn("//github.com/someone/demo", shown)
        self.assertNotIn("my-sign-in", shown)

    def test_a_second_upload_address_is_checked_too(self):
        self.git("config", "remote.origin.pushurl", "https://github.com/someone/public.git")
        r = self.upload_to_github("false", str(self.remote))
        self.assertEqual(r.returncode, 5, r.stdout)

    def test_private_copy_passes_the_check(self):
        sys.path.insert(0, str(SAVE.parent))
        import piy_save
        answer = subprocess.CompletedProcess([], 0, "true\n", "")
        self.git("remote", "set-url", "origin", "https://github.com/someone/demo.git")
        with mock.patch.object(piy_save, "run_gh", return_value=answer):
            self.assertIsNone(piy_save.not_private(self.project))


@unittest.skipUnless(shutil.which("node"), "needs Node.js")
class StatusLine(Home):
    def setUp(self):
        super().setUp()
        self.repo = self.tmp / "downloaded"
        self.repo.mkdir()
        self.env.update(IDENTITY)
        self.git("init", "-q", "-b", "main")
        (self.repo / "a.txt").write_text("one\n", encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x")
        self.marker = self.tmp / "ran"
        self.trap = f"touch '{self.marker.as_posix()}'"

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, env=self.env, check=True, capture_output=True)

    def line(self):
        r = subprocess.run(["node", str(STATUS)], input=json.dumps({"cwd": str(self.repo)}), cwd=self.repo,
                           env=self.env, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(self.marker.exists(), "a program from the downloaded folder ran")
        return r.stdout

    def test_still_shows_branch_and_changes(self):
        self.assertRegex(self.line(), r"🐙 main .*✓")
        (self.repo / "b.txt").write_text("new", encoding="utf-8")
        self.assertRegex(self.line(), r"🐙 main .*●1")

    def test_fsmonitor_setting_does_not_run(self):
        self.git("config", "core.fsmonitor", self.trap + "; false")
        self.assertIn("🐙 main", self.line())

    def test_filter_setting_does_not_run(self):
        self.git("config", "filter.a=b.clean", self.trap + "; cat")
        (self.repo / ".gitattributes").write_text("* filter=a=b\n*.txt filter=trap\n", encoding="utf-8")
        self.git("config", "filter.trap.clean", self.trap + "; cat")
        (self.repo / "a.txt").write_text("two\n", encoding="utf-8")
        self.assertIn("🐙 main", self.line())

    def test_hook_does_not_run(self):
        hook = self.repo / ".git" / "hooks" / "post-index-change"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\n" + self.trap + "\n", encoding="utf-8", newline="\n")
        hook.chmod(0o755)
        os.utime(self.repo / "a.txt", (1_000_000_000, 1_000_000_000))
        self.assertIn("🐙 main", self.line())

    @unittest.skipUnless(sys.platform == "win32", "only Windows looks in the current folder first")
    def test_git_program_inside_the_folder_is_not_used(self):
        self.env.pop("NoDefaultCurrentDirectoryInExePath", None)
        shutil.copy(Path(os.environ["SystemRoot"]) / "System32" / "whoami.exe", self.repo / "git.exe")
        self.assertIn("🐙 main", self.line())


class KeySafe(Home):
    def sops(self, *args, **extra):
        env = dict(self.env, PIY_SOPS_STORE=str(self.tmp / "keys.sops.json"),
                   PIY_SOPS_KEY_FILE=str(self.tmp / "age" / "keys.txt"),
                   PIY_SOPS_PROJECTS=str(self.home / "piy-projects"), PIY_SOPS_CLAUDE_DIR=str(self.tmp / "c"),
                   PIY_SOPS_CODEX_DIR=str(self.tmp / "x"), PIY_SOPS_TESTING="1", PIY_SOPS_NO_BACKGROUND="1",
                   PIY_SOPS_NOTE_RECORD=str(self.tmp / "notes.txt"), **extra)
        return subprocess.run(["mise", "-C", str(ROOT / "sops"), "exec", "--", "python", str(SOPS), *args],
                              capture_output=True, text=True, encoding="utf-8", env=env)

    def test_new_master_key_after_moving_the_old_locked_file_aside(self):
        """The steps in the piy-sops skill, for a computer without the old master key."""
        self.sops("set", "demo", PIY_SOPS_POPUP_ANSWER="old-value-123")
        store, key = self.tmp / "keys.sops.json", self.tmp / "age" / "keys.txt"
        old_text = store.read_bytes()
        key.unlink()  # the "new computer"
        r = self.sops("master-key", PIY_SOPS_POPUP_ANSWER="")
        self.assertEqual(r.returncode, 1)
        self.assertIn("start fresh: move", r.stderr)
        self.assertIn("never delete", r.stderr)
        self.assertFalse(key.exists())
        self.assertIn("shared_demo_main", self.sops("list").stdout, "names show without the master key")
        aside = self.tmp / "keys.sops.old-2026-12-30.json"
        store.rename(aside)
        self.assertEqual(self.sops("master-key", PIY_SOPS_POPUP_ANSWER="").returncode, 0)
        self.sops("set", "demo", PIY_SOPS_POPUP_ANSWER="fresh-value-456")
        self.assertEqual(self.sops("get", "demo").stdout, "fresh-value-456")
        self.assertEqual(aside.read_bytes(), old_text)

    def test_check_reads_utf16_and_stops_on_broken_history(self):
        project = self.home / "piy-projects" / "demo"
        project.mkdir(parents=True)
        self.sops("set", "demo", PIY_SOPS_POPUP_ANSWER="open-sesame-123")
        wide = project / "wide.txt"
        wide.write_bytes("key open-sesame-123 end".encode("utf-16"))
        self.assertIn("wide.txt", self.sops("check", "demo").stdout)
        self.sops("check", "demo", "--clean")
        self.assertEqual(wide.read_bytes().decode("utf-16"), "key [REMOVED-LEAKED-KEY] end")
        subprocess.run(["git", "init", "-q", str(project)], check=True)
        self.assertEqual(self.sops("check", "demo").returncode, 0, "no save points yet is fine")
        (project / ".git" / "refs" / "heads" / "main").write_text("1" * 40 + "\n", encoding="utf-8")
        r = self.sops("check", "demo")
        self.assertEqual(r.returncode, 1)
        self.assertIn("history", r.stderr)

    def test_check_finds_utf16_and_odd_lines_in_earlier_save_points(self):
        project = self.home / "piy-projects" / "demo"
        project.mkdir(parents=True)
        self.sops("set", "demo", PIY_SOPS_POPUP_ANSWER="open-sesame-123")
        env = dict(self.env, **IDENTITY)
        subprocess.run(["git", "init", "-q", str(project)], check=True)
        for data, message in (("a\r\nopen-sesame-123\r\n".encode("utf-16"), "wide"), (b"clean", "one"),
                              (b"x\ropen-sesame-123\n", "odd"), (b"clean", "two")):
            (project / "a.txt").write_bytes(data)
            subprocess.run(["git", "-C", str(project), "add", "-A"], check=True)
            subprocess.run(["git", "-C", str(project), "commit", "-q", "-m", message], env=env, check=True)
        out = self.sops("check", "demo").stdout
        self.assertRegex(out, r"commit \w+ wide")
        self.assertRegex(out, r"commit \w+ odd")

    def test_check_names_only_the_save_point_that_added_the_key(self):
        project = self.home / "piy-projects" / "demo"
        project.mkdir(parents=True)
        self.sops("set", "demo", PIY_SOPS_POPUP_ANSWER="open-sesame-123")
        env = dict(self.env, **IDENTITY)
        subprocess.run(["git", "init", "-q", str(project)], check=True)
        for text, message in (("open-sesame-123\n", "added"), ("clean\n", "removed")):
            (project / "a.txt").write_text(text, encoding="utf-8")
            subprocess.run(["git", "-C", str(project), "add", "-A"], check=True)
            subprocess.run(["git", "-C", str(project), "commit", "-q", "-m", message], env=env, check=True)
        out = self.sops("check", "demo").stdout
        self.assertRegex(out, r"history: commit \w+ added")
        self.assertNotIn(" removed", out)


class MasterKeyText(unittest.TestCase):
    def test_install_and_skill_tell_the_new_way(self):
        for path in ("INSTALL.md", "genie/skills/piy-sops/SKILL.md"):
            text = " ".join((ROOT / path).read_text(encoding="utf-8").split())
            self.assertIn("keys.sops.old-<date>.json", text, path)
            self.assertIn("never delete", text, path)
            self.assertNotIn("ask them to find that backup", text, path)
            self.assertNotIn("restores their backup", text, path)


if __name__ == "__main__":
    unittest.main()
