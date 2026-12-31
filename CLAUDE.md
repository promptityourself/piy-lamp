Read TODO.md first.

# piy-lamp: the public piy-genie installer

PUBLIC repo: github.com/promptityourself/piy-lamp. Never put anything personal here: no names,
emails, keys, paths with a username, or the owner's own projects.

- `INSTALL.md` is what a student's agent follows. Written for any agent (Claude Code, Codex...),
  any computer (Windows, Mac, Linux). Same file installs and updates. No version numbers.
- `genie/` goes into the student's `~/piy-projects/piy-genie`, `sops/` into `~/piy-projects/piy-sops`,
  `aladin/` into `~/piy-projects/piy-aladin` (the test drive).
- `genie/tools/piy_setup.py` does the mechanical steps; `genie/tools/piy_open.py` opens tabs; `sops/piy_sops.py`
  is the key safe (popups for typing keys). piy_sops.py and the two skills started as copies of the
  owner's piy-sops and piy-save projects, made generic.
- After every change to genie/, sops/ or aladin/: run `mise exec -- python dev/fingerprints.py`, then
  the tests: `mise exec -- python -m unittest discover -s tests -v`.
- `.gitattributes` turns off line-ending changes, so fingerprints match GitHub's download.
- The design page lives in the hub: piy-genie/pages/piy-genie-install-spec.html.

## Decided

- piy-lamp is a simple baseline, and it stays lean. The student's agent is smart: it may fix things and
  make its own judgment calls. Add a rule, step or special case only when safety needs it (2026-12-30)

- piy-genie never updates itself: only when the user asks, and only after the web-chat check
  (passphrase). The agent downloads the raw INSTALL.md to a file and follows that copy;
  `copy-from --expect-install-sha` ties the download to it.
- Tests must not write cache files into genie/, sops/ or aladin/ (the fingerprint check refuses
  them): set `sys.dont_write_bytecode = True` before importing piy-lamp's scripts.

- The welcome page is built, never edited by hand: change `dev/welcome-template.html`, then run
  `python dev/build_welcome.py` (reads the footer and follow links fresh from
  https://promptityourself.com/api/brand.json) and `python dev/fingerprints.py`.
- On Windows, students open Windows Terminal (Win + R, `wt`), never the plain PowerShell window.
  On Mac, each project opens in its own Terminal window.
- Name piy-lamp (the student's own hub is piy-genie): no clash, fits piy-aladin (2026-12-26)
- Public repo under the promptityourself organization (2026-12-26)
- Guardrail: web-chat check gives passphrase; agent asks it plus "I agree"; its location in INSTALL.md is never told (2026-12-26)
- No versions: always the latest main; fingerprints tie downloaded files to the reviewed INSTALL.md (2026-12-26)
- A starter, not a skill: leaves only one rules line on how to update (2026-12-26)
- Core pieces for every agent; extras (status line, plugins) only where the agent supports them, skipped without asking (2026-12-26)
- Keys are typed into the computer's own small popup window, terminal only as fallback (2026-12-26)
- Every skill's SKILL.md must contain the word "piy-lamp": that is how an update knows the copy in
  Claude Code is ours and may be replaced (2026-12-26)
- The README is only the entry point: one message for a web chat, which checks the file, asks which
  computer they have and guides them step by step ("For a web chat" part of INSTALL.md). The agent
  makes every folder itself; students never do (2026-12-26)
- The "nothing personal" test looks up the user's own names when it runs; never write them in a
  test (2026-12-26)

- No window to put the master key back (GitHub issue 2). On a computer without the old one, the agent makes
  a new master key and the user saves fresh API keys; the old locked file is moved aside, never
  deleted (2026-12-30)
- piy-save uploads only to a copy that GitHub says is private. For a public project like this one, the
  agent uploads by hand, after the user's yes (2026-12-30)

- In Claude Code the welcome page is also a private, pinned artifact, titled "piy-genie START HERE". Its link
  lives only in the student's own `piy-genie.json`, never here. The student's own copy (`my-...`) goes
  first; a page they shared is refreshed only after their yes (2026-12-31)
- Codex keeps the browser page. Its closest feature, Sites, makes a hosted website: made and managed in the
  ChatGPT app or website and not in the terminal, counts toward plan use, and its docs describe no
  pinning (learn.chatgpt.com/docs/sites, checked 2026-12-31)

## Tried, didn't work

- Installing TypeScript and its checker as two separate mise tools: mise keeps each one apart, so the
  checker can't find TypeScript. Both go in with one `npm install -g` instead (2026-12-27)
- Letting GitHub's tool judge any upload address in piy-save: another site could call itself private. Only
  a strict GitHub address is asked about (2026-12-30)
- Letting a line marked "example" excuse a password: real ones slipped through. A made-up key says
  "example" inside the key itself (2026-12-30)
