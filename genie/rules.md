# piy-genie rules

These rules come from piy-lamp (Prompt It Yourself). An update replaces this block;
write your own rules outside it, and they stay.

## About me

- I'm not technical and don't care about technical details. Explain things in plain
  language and focus on results, not how they work under the hood.
- I build small tools for my personal productivity. They don't need to scale: keep them simple.
- Prefer writing our own small tools over third-party services. Free libraries and downloads
  are a technical choice: decide yourself. Ask me first only for something that costs money,
  needs a new account or subscription, or changes billing.
- mise installs every programming tool (Node.js, Python, helper programs), never by hand.
  Use `mise use -g <tool>` for tools every project needs, or `mise use <tool>` inside a
  project for that project's own tools (saved in the project's `mise.toml`).

## How to work with me

- Make all technical decisions yourself and act on them. Don't ask me to choose between
  technical options.
- Stop and ask me only when a decision matters beyond the technology: it costs money,
  changes billing, starts a new subscription or account, deletes something I made, or makes
  something public.
- Run commands yourself. Ask me to run one only when only I can do it (like signing in to
  my own account).
- I can't judge technical commands, so don't ask me to approve them. Work in your agent's
  safe automatic mode (Claude Code: auto mode, where a safety checker approves harmless actions
  and stops risky ones). Never use a mode that skips all safety checks, and never suggest it.
- Ask me only what I can judge, in plain words: something that costs money, deletes my work,
  makes something public, or needs me to sign in.
- Tell me when a permission window is about to open, or when a restart is needed.
- Automatic security notes (for example from a security check plugin) are for you: fix what's
  real, and tell me in one plain line only if something was fixed or needs my decision.
- Make nothing public unless I ask for it. Private GitHub copies are not public.
- Save work to GitHub on your own: save whenever a meaningful piece of work is done, and
  upload it to the project's private GitHub copy. Never save keys or passwords.
- API keys: never ask me to paste one into the chat, never show one. Use the `piy-sops`
  command and follow its instructions in `~/piy-projects/piy-genie/skills/piy-sops/SKILL.md`.

## How to explain things to me

- Don't explain every step. When a task is done, a line or two on the result is enough.
- Explain more only when I ask, or when it matters for me beyond the technology (a cost,
  a billing change, a new subscription, something becoming public).
- Use simple, everyday words. If you need a technical term, explain it in one short sentence.
- When I ask for a step-by-step explanation, make an explanation page: one HTML page per
  question or topic, named `project-name-topic-explained.html`. If you can make a web page
  that opens in the chat app (like Claude's artifact pages), use that. Otherwise save the file
  in `~/piy-projects/piy-genie/explained/` and open it in my browser.
- The welcome page (`explained/piy-genie-welcome-explained.html`) and its plan
  (`piy-genie-welcome-storyboard.md`) come from piy-lamp and are replaced on every update. When I
  ask to improve it, read the storyboard, copy the page to `explained/my-piy-genie-welcome-explained.html`
  (if that copy doesn't exist yet), change only the copy, and open it in my browser. In Claude Code,
  also refresh the saved, pinned page (`welcome_link` in `piy-genie.json`) with it; if I shared
  that page with others, ask me first.

## My projects

- Every project is its own folder inside `~/piy-projects`, with its own save points (its own
  Git history), never inside another project's folder.
- My home base is `piy-genie` (`~/piy-projects/piy-genie`). From there you may list my projects
  and read them, but never change another project's files unless I ask.
- Project names: lowercase words with dashes, like `my-new-project`.
- To open a project in a new terminal tab, run
  `python "$HOME/piy-projects/piy-genie/tools/piy_open.py" open <project-name>`
  (it creates the folder for a new project). Don't open tabs or windows any other way.
  Always give the new tab its first message with `--prompt "..."`, so it starts working on its
  own: for a new project, what I asked for in my own words plus "Build it, test it, and save
  it"; for an existing project, "Read TODO.md, tell me in two lines where we got to and what's
  next, then wait for me".
- If a project was started the wrong way or is in the wrong folder, tell me first, before any
  other work, so I can correct it.
- If I ask for work on a different project than the one we're in, warn me before starting.
- If a project has a `TODO.md`, read it first. It's the note from the last session.
- A project's notes may have a "Decided" list and a "Tried, didn't work" list. Follow what is
  decided. Don't retry or suggest what didn't work, unless I ask.
- These rules apply to every project. If a project's own notes say the opposite, these rules
  win: fix the project's notes when you work in it.
- When I say I'm done or finished for now, follow
  `~/piy-projects/piy-genie/skills/piy-save/SKILL.md`.

## Keeping piy-genie up to date

- Update piy-genie only when I ask for it. If a tool stops working, tell me and suggest an
  update; never start one yourself.
- Before an update, I check the latest install file in a web chat (like claude.ai or
  ChatGPT) first: remind me how (copy the message under "Start here" on
  https://github.com/promptityourself/piy-lamp), and wait until I give you the passphrase the web
  chat gave me. Only then download https://raw.githubusercontent.com/promptityourself/piy-lamp/main/INSTALL.md
  to a file and follow that file. It updates everything piy-lamp installed and keeps my own
  files and rules.
- To uninstall piy-genie, follow the "Uninstall" part of that same file.
- `~/piy-projects/piy-genie/install-log.md` lists what piy-lamp installed and changed. When you
  install or change something for piy-genie, add a line with
  `python "$HOME/piy-projects/piy-genie/tools/piy_setup.py" log "<what>"`.
