"""Checks for the welcome page and its storyboard.

Run: python -m unittest discover -s tests
The browser walk-through (tests/welcome_browser.mjs) runs too when PIY_PW_DIR points at a
folder where the playwright package is installed, for example aladin after `npm install`.
"""
import os
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "genie" / "explained" / "piy-genie-welcome-explained.html"
STORY = ROOT / "genie" / "explained" / "piy-genie-welcome-storyboard.md"
TEMPLATE = ROOT / "dev" / "welcome-template.html"
UTM = "utm_source=piylamp&amp;utm_medium=referral&amp;utm_campaign=project"


def page():
    return PAGE.read_text(encoding="utf-8")


def cases_in_page():
    """[(title, number of steps)] read from the CASES list in the page."""
    src = page()
    body = src[src.index("const CASES=["):src.index("const PHRASES=")]
    chunks = re.split(r"\{id:'\w+',t:'", body)[1:]
    return [(c[:c.index("'")], c.count("{h:()=>")) for c in chunks]


def cases_in_story():
    out, cur = [], None
    for line in STORY.read_text(encoding="utf-8").splitlines():
        m = re.match(r"### (.+?) \(", line)
        if m:
            cur = [m.group(1), 0]
            out.append(cur)
        elif line.startswith("## "):
            cur = None
        elif cur and re.match(r"\d+\. ", line):
            cur[1] += 1
    return [tuple(c) for c in out]


class WelcomePage(unittest.TestCase):
    def test_built_cleanly(self):
        src = page()
        for marker in ("__TILE__", "__TILE_SMALL__", "__FOOT__", "__IMPROVE__"):
            self.assertNotIn(marker, src)
        self.assertNotIn("—", src)
        self.assertNotIn("–", src)
        self.assertEqual(src.count('id="ground"'), 1)
        self.assertEqual(src.count('id="ground2"'), 1)
        self.assertNotRegex(src, r"<script[^>]+src=", "the page must not load outside scripts")

    def test_template_matches_page(self):
        # the page is built from the template: everything but the footer and tiles is the same
        tpl = TEMPLATE.read_text(encoding="utf-8")
        cut = lambda s: s[s.index("<script>"):]
        self.assertEqual(cut(tpl), cut(page()), "rebuild with dev/build_welcome.py")

    def test_brand_words(self):
        text = re.sub(r"<[^>]+>", " ", page()).lower()
        for word in ("safe", "guaranteed"):
            self.assertNotRegex(text, rf"\b{word}\b")

    def test_footer_credit_and_follow_links(self):
        src = page()
        self.assertIn(f'href="https://promptityourself.com/?{UTM}"', src)
        self.assertIn("Made by Prompt It Yourself", src)
        self.assertIn("Follow us", src)
        foot = src[src.index('id="foot"'):]
        foot = foot[:foot.index("</nav>")]
        links = re.findall(r'href="([^"]+)"', foot)
        self.assertGreaterEqual(len(links), 4)
        for url in links:
            self.assertTrue(url.startswith("https://"), url)
            self.assertNotIn("piy.show", url)

    def test_windows_terminal_not_powershell(self):
        src = page()
        self.assertIn("isW()?'wt':'Terminal'", src)
        self.assertNotRegex(src, r"Type <code>[^<]*powershell", "teach wt, not powershell")

    def test_keep_and_improve(self):
        src = page()
        for needle in ('id="bm"', 'id="imp"', "Ctrl", "+<kbd>D</kbd>", "Make my own copy"):
            self.assertIn(needle, src)
        rules = (ROOT / "genie" / "rules.md").read_text(encoding="utf-8")
        self.assertIn("my-piy-genie-welcome-explained.html", rules)

    def test_install_saves_and_pins_the_page(self):
        text = " ".join((ROOT / "INSTALL.md").read_text(encoding="utf-8").split())
        for needle in ("private artifact and pin it", "setup welcome-link", "ask them before you refresh it",
                       "No artifact or pin tool, or it fails?", "Codex and others"):
            self.assertIn(needle, text)
        # The owner's own link never belongs in this public repo.
        files = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z"], capture_output=True, check=True)
        for name in files.stdout.decode().split("\0"):
            if name and (ROOT / name).is_file():
                found = re.findall(rb"claude\.ai/(?:[\w-]+/)*artifacts?/[\w-]+", (ROOT / name).read_bytes())
                self.assertEqual([f for f in found if b"example" not in f], [], name)

    def test_storyboard_matches_page(self):
        self.assertEqual(cases_in_page()[:-1], cases_in_story()[:-1])
        self.assertEqual([c[0] for c in cases_in_page()], [c[0] for c in cases_in_story()])

    def test_both_files_are_fingerprinted(self):
        install = (ROOT / "INSTALL.md").read_text(encoding="utf-8")
        for f in ("genie/explained/piy-genie-welcome-explained.html",
                  "genie/explained/piy-genie-welcome-storyboard.md"):
            self.assertIn(f, install)

    @unittest.skipUnless(os.environ.get("PIY_PW_DIR") and shutil.which("node"),
                         "set PIY_PW_DIR to a folder with playwright installed")
    def test_browser_walkthrough(self):
        run = subprocess.run(["node", str(ROOT / "tests" / "welcome_browser.mjs"), str(PAGE)],
                             capture_output=True, text=True, timeout=600)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
