# TODO

## Where things got to
- The first real student-style install worked from start to first own project, in about 10 minutes
  (2026-12-26, fresh Windows user). Results are in tests/TESTCASES.md.
- The rough spots it showed are fixed and online. The fixes haven't been through a real install yet.
- The eight security findings of 2026-12-30 (tab opener, save helper, status line) are fixed, each with a
  test (tests/test_security_fixes.py). A computer without the old master key now gets a new one, and
  the user saves fresh API keys. Published on 2026-12-30, and in use on the owner's PC.
- In Claude Code the install now also saves the welcome page as a private page and pins it (2026-12-31). Saved on
  this computer only: publish it (push) after the user's yes. Making a new page and refreshing one are still
  untested (C8, E6 in tests/TESTCASES.md).
- Nothing else is known to be broken. The first two checks below come before showing it to students.

## What's next
- In the test account, say "update piy-genie": it tests the update, and the TypeScript checker fix.
- Try the README message in claude.ai and ChatGPT: do both open the link, read all of it, say safe,
  give the passphrase and check code, and guide well?
- Ask the user: close GitHub issue 2 with a short public note? It is still open (decided: no window to put the master key back).
- Fill the empty results in tests/TESTCASES.md, starting with S (saving) and F4 (new master key).
- The new way of opening a tab in Ubuntu inside Windows is tested only with a stand-in: try it for real.
- Test a student without administrator rights, and a computer without Git.
- After Windows: Ubuntu in WSL, then a Mac when one is available.
- Later: Codex test (needs an OpenAI plan); a rename job for piy-open.

## Clean-up still open
- After the tests: remove the test account and its shared log folder. Look inside first and ask:
  it holds real work from the test.
