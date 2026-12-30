---
name: piy-sops
description: How to store, use and protect API keys (Replicate, Cloudflare, OpenAI, any service) with the user's own `piy-sops` command. Use whenever a project needs an API key, token or secret, whenever the user mentions a key, wants to add or replace one, back up the master key, or asks for a security check or leak check of a project.
---

# piy-sops: the user's API key manager

The user keeps every API key in one locked file, managed by the `piy-sops` command
(project: `~/piy-projects/piy-sops`). It works from any folder.

## The golden rule

**Never show a real key value in the chat, in a file, or in any log.** Not even part of it.
When you need a key, pass it straight into the command that uses it, so it never appears
in your output.

## Key names

`project_service_postfix`, all lowercase:

- **project**: `shared` (the default; every project may use these) or a project's folder
  name (safer: only that project uses it).
- **service**: what the key is for: `replicate`, `cloudflare`, `openai`...
- **postfix**: `main` (the default) or something else for a second key, like `backup`.

Examples: `shared_replicate_main`, `shared_cloudflare_main`, `my-app_replicate_backup`.

Short names fill in the defaults: `replicate` = `shared_replicate_main`,
`replicate_backup` = `shared_replicate_backup`, `my-app_replicate` = `my-app_replicate_main`.

By default projects use `shared` keys. That's the user's choice. Suggest a project's own key
only when the user asks for more safety.

## Commands

| Command | What it does |
|---|---|
| `piy-sops get <name>` | Gives the key to the code that asks for it. |
| `piy-sops set <name>` | Opens a small window where the user types the key, hidden. |
| `piy-sops list` | Shows key names and the date each was saved. Never values. |
| `piy-sops delete <name>` | Removes a key. |
| `piy-sops master-key` | Opens a small window that shows the master key, for a backup. |
| `piy-sops check <project>` | Security check: searches for leaked keys. |
| `piy-sops check <project> --clean` | Same, and removes leaked copies from local files and chat history. |

Every save is committed and pushed to the private GitHub repo automatically.

## Using a key in code

Code asks `piy-sops get` when it runs. Never write a key into code, `.env` files or settings.

- Node.js: `const token = require("child_process").execSync("piy-sops get replicate").toString();`
- Python: `token = subprocess.run(["piy-sops.cmd" if os.name == "nt" else "piy-sops", "get", "replicate"], capture_output=True, text=True, check=True).stdout`
- PowerShell: `$token = piy-sops get replicate`
- If a tool insists on an environment variable, set it only for that one run:
  Mac, Linux, Git Bash: `REPLICATE_API_TOKEN="$(piy-sops get replicate)" node app.js`
  PowerShell: `$env:REPLICATE_API_TOKEN = piy-sops get replicate; node app.js`

## Using a key yourself (the agent)

- Always inside the command that needs it, for example:
  `curl -s -H "Authorization: Bearer $(piy-sops get replicate)" https://api.replicate.com/v1/account`
- **Never** run `piy-sops get` on its own, never `echo` / print / log its output, never save
  it to a file, never put it in a command whose output would repeat it (like `env`, `set -x`,
  verbose curl `-v`).
- If a command's output might contain the key, don't run it that way.

## Adding or replacing a key

- **Never ask the user to paste a key into the chat.** Run `piy-sops set <name>`, then tell
  them: "A small window opened: paste or type your key there, click Save, then come back."
- If it says no window can open, give the user the `piy-sops type-key <name>` line it prints,
  to type in a terminal of their own.
- When they say it's done, run `piy-sops list` to confirm the name and today's date.
- If the user pastes a key into the chat anyway: tell them it is now in the chat history,
  so it should be replaced (new key on the service's website, then `piy-sops set`).

## The master key

- It unlocks everything. It lives at `%APPDATA%\sops\age\keys.txt` on Windows and `~/.config/sops/age/keys.txt`
  on Mac and Linux, outside every project,
  and must never go into a project folder or GitHub.
- The user must keep a backup. To show it: `piy-sops master-key` (opens a small window; the key
  never shows in the chat). Remind them to back it up if they haven't.
- Never ask for the master key or its backup in the chat.

### A computer without the old master key

If piy-sops says the master key is missing, or can't open the locked file, the old keys can't be
opened on this computer. Don't try to put the old master key back: make a new one, and the user
saves fresh API keys. In this order:

1. Run `piy-sops list` and remember the names (it works without the master key).
2. Tell the user: "Your saved API keys can't be opened on this computer. I'll make a new master key,
   and you save fresh API keys. The old locked file stays here, just under another name."
3. In `~/piy-projects/piy-sops`, rename `keys.sops.json` to `keys.sops.old-<date>.json` (add a number
   if that name is taken). Move it aside, never delete it. If a master key file exists but doesn't fit,
   rename that one too, in its own folder (`keys.old-<date>.txt`), and never delete it or move it
   into a project.
4. Run `piy-sops master-key`: it makes the new master key and shows it in a small window, for a backup.
5. For each name from step 1 they still use: the user makes a new key on that service's website, then
   you run `piy-sops set <name>`. One at a time.
6. Save and upload piy-sops, with the old file under its new name. If the user still uses another
   computer with the old master key, tell them in one line: it keeps working there, but keys saved
   there can't be uploaded to the same GitHub copy any more.

## Security check ("review this project", "check for leaked keys")

1. Run `piy-sops check <project>` (the project's folder name). It searches, for the exact
   values of every saved key (and old replaced values): the project's files and logs,
   its Git history on this computer (it does not download from GitHub; if work was pushed from another computer, pull it first), Claude's local chat history for that project, Claude's
   pasted-text folder, Claude's file backups and prompt history, and Codex's chat history.
2. Report only **where** a key was found and its **name**, never the value.
3. For each leaked key: tell the user to replace it, where to make the new one (the check
   prints the website, like the Replicate or Cloudflare API tokens page), to delete the old
   one there, then save the new one with `piy-sops set <name>`.
4. **Offer** to clean the leaked copies out of local files and chat history. Only if the user
   says yes, run `piy-sops check <project> --clean`. Git/GitHub history is not cleaned:
   replacing the key makes those copies useless. If a code file had the key written in,
   change that code to use `piy-sops get` instead.
5. Keys saved more than a year ago are listed as old: suggest replacing them too.

## Where things are

- Tool: `~/piy-projects/piy-sops` (installed and updated by piy-lamp)
- Locked file: `~/piy-projects/piy-sops/keys.sops.json`, saved to the user's private GitHub copy
- Changes to piy-sops itself are made only from the piy-sops project.
