# piy-aladin checklist

Run every check in order, in this folder. After each one, tell the user one short line:
the check's name and "works" or what went wrong. Fix what you can. A check that fails
twice: note it and go on. Ask the user one thing at a time and wait for the answer before the
next check. Commands are written for any terminal; `$HOME` is the home folder.

1. **Tools for this project.** Run `mise trust` and `mise install` here.

2. **Tests.** Run `mise exec -- python -m unittest -v`. Both tests must pass.

3. **Code checkers** (Claude Code only; skip this check in other agents and say "skipped").
   Create `oops.py` containing exactly:
   `count: int = "three"`
   You should get a warning about it from the Python checker by itself, right after
   writing the file. Then create `oops.ts` containing `const count: number = "three";`
   and look for the TypeScript warning. Say which checkers warned, then delete both files.

4. **Browser tester.** Run `mise exec -- npm install --save-dev playwright`, then
   `mise exec -- npx playwright install chromium` (on Linux add `--with-deps`: the user types
   their computer password once), then `mise exec -- node shot.mjs`. Look at `screenshot.png`
   yourself and tell the user what it shows.

5. **Status line** (Claude Code only; skip in other agents). Ask the user: "Do you see a line
   under the chat with this folder's name, piy-aladin?" A yes means it works.

6. **Key safe.** This uses a made-up key, never a real one.
   - Run `piy-sops set piy-aladin_demo` (it ends at once; the window stays open, so check nothing
     until the user answers) and tell the user: "A small window opened. Paste
     `open-sesame-123` (a made-up key, just for this test; pasting avoids typos). The window should count 15
     characters. Click Save, then tell me." (The count is on Windows only.) Show the key in a copyable block.
   - When they say done, run `piy-sops list`: `piy-aladin_demo_main` must be there with today's date.
   - Check it can be read without showing it: in a terminal, run a command that compares
     `piy-sops get piy-aladin_demo` with `open-sesame-123` and prints only "match" or
     "no match". Never print the value itself.
   - Run `piy-sops delete piy-aladin_demo`.

7. **Tab opener.** This tab was opened by the tab opener from piy-genie, so it works.
   Just tell the user: "Tab opener: works (it opened this tab)."

8. **Wrap-up.** Tell the user:
   "Everything is tested. Type **I'm done** here, in this tab: that's how you end every session. I'll tidy up,
   write a note for next time, and save piy-aladin to your private GitHub."
   When they do, follow `$HOME/piy-projects/piy-genie/skills/piy-save/SKILL.md`. That also
   makes piy-aladin's private GitHub copy, which is the GitHub check.

9. **Last message.** After piy-save's own message, add:
   "Your piy-genie is ready. From now on: open a terminal, type `piy-genie`, and tell it what
   you want to build."
