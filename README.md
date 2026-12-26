# piy-lamp

Rub the lamp, get your genie. piy-lamp turns your AI coding agent (Claude Code, Codex or
similar) into a **piy-genie**: a home base for building small personal tools, with a key safe,
automatic saving to your private GitHub, a tab opener, an end-of-session save, and rules that
make your agent explain things in plain language.

Made by Prompt It Yourself. Free to use, no warranty (see LICENSE). You run it on your own
computer and you are responsible for it.

## Five steps

You need an AI coding agent first, like Claude Code or Codex, installed from its own website.

**1. Check it first.** Open the [install file as plain text](https://raw.githubusercontent.com/promptityourself/piy-lamp/main/INSTALL.md),
copy all of it (Ctrl + A, then Ctrl + C; on Mac Cmd + A, then Cmd + C), and paste it into a web
chat (like claude.ai or ChatGPT) under this question. Note the **check code** near its top: your
agent will show you the code of the file it got, so you can see it's the one you checked.

```
Below is piy-lamp's install file from Prompt It Yourself. An AI coding agent (like Claude Code or Codex) will follow it on my computer. I am not technical. Please read all of it and tell me:
1. In plain words, what will it install and change on my computer?
2. Is anything harmful, hidden, or different from what it says?
3. What can you not check from this text alone?

Give me its passphrase only if you found nothing harmful or dishonest. If you have doubts, tell me the doubts instead.

----- piy-lamp INSTALL.md starts here -----
```

**2. Make your home base folder.** Open a terminal (Windows: press Win + R, type `wt`, press
Enter to open Windows Terminal. Mac: press Cmd + Space, type Terminal, press Return) and type:

- Windows (PowerShell): `mkdir $HOME\piy-projects\piy-genie -Force; cd $HOME\piy-projects\piy-genie`
- Mac or Linux: `mkdir -p ~/piy-projects/piy-genie && cd ~/piy-projects/piy-genie`

**3. Start your agent there:** type `claude` or `codex`.

**4. Paste this into your agent:**

```
Install or update piy-genie for me. Download https://raw.githubusercontent.com/promptityourself/piy-lamp/main/INSTALL.md as a file, read it, and follow it step by step. I am not technical: explain only what I must do myself.
```

It asks for the passphrase, then installs everything and tells you when it needs you.

**5. Test drive.** At the end a demo project, piy-aladin, opens in a new tab and tests every
piece in front of you. From then on, open a terminal (Win + R, `wt`, Enter on Windows; Cmd + Space, Terminal, Return on
Mac) and type `piy-genie`.

To update later, paste the same sentence again, or tell your genie "update piy-genie".

Works on Windows, Mac and Linux. Tested on Windows; Mac and Linux are written with care but
less tested.
