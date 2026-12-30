---
name: piy-save
description: End-of-session save for the user's projects. It leaves the project clean and honest, writes TODO.md for next time, keeps no keys, then saves and uploads to the private GitHub copy. Use ONLY when the user types /piy-save or piy-save, or says they are done or finished for now. Never on your own.
---

# /piy-save

The user is stopping work on this project. Leave it clean, honest and easy to pick up
next time, then save and upload it. (This skill is installed and updated by piy-lamp.)

## Rules for the whole run

- **Always do every step.** Only `status: nested` in step 1 stops the run. Everything
  being saved and uploaded already is never a reason to skip a step.
- **Ask nothing.** Every situation below has one fixed answer. Never ask the user a question.
- **Start no new work.** If the user asks for something during the save, don't do it:
  write it under "What's next" in TODO.md and say "Noted in TODO.md for next time."
- **Touch only this project**: the folder you are running in. Never edit another
  project, the hub, or your own settings folder (like `~/.claude` or `~/.codex`).
- **Say very little.** No step-by-step narration. Only the stop messages and the final
  message below.
- The helper does the fixed steps. Run it from the project folder:
  `python "$HOME/piy-projects/piy-genie/skills/piy-save/piy_save.py" <command>`. Below it is written as
  `helper <command>`. It never prints key values. Don't print them either.

## Steps, in this order

### 1. Check
Run `helper check`.
- `status: nested`: say "Not saved: this folder is inside another project (<that folder>).
  Move it to its own folder in piy-projects first." and **stop**.
- `status: already-saved`: **go on, do every step.** The work was saved and uploaded during
  the session, but the clean-up, notes, lists and TODO.md (steps 2 to 6) still need doing.
  Use its list "files saved since the last /piy-save" as this session's files for steps 2 and 8.
- `status: needs-save`: go on. Keep its list of changed and new files for steps 2 and 8.

### 2. Clean up leftovers
Delete test files, temporary files, scratch scripts and outputs that **you made in this
session** (also ones already saved and uploaded) and that nothing uses (no code, note or setting refers to them). The check
lists new and session-saved files with leftover-like names. Look them over, and also go through what you
made in this session.
- Unsure whether it's needed, or you didn't make it in this session: **keep it** and list
  it in TODO.md under "Clean-up still open".
- Never delete the user's own files, anything with save points (already in git) unless
  you added it in this session (deleting it is saved in step 7), or anything outside the project.

### 3. Keep the notes honest
Read CLAUDE.md, README.md and notes.md (if any), then run `helper notes`, which lists files the
notes mention but that don't exist.
- Every file, folder and command the notes mention must exist. A dropped idea must not
  be described as the plan. Where two notes disagree, fix the wrong one so it matches
  reality (the code and what was decided).
- Small fixes (a wrong name, a stale line, a removed file): fix them now.
- Bigger fixes (a section to rewrite, a doc to restructure): add them to TODO.md under
  "Clean-up still open".
- Ignore the reports about the header, TODO.md and the two lists here: steps 4 and 5 handle them.

### 4. Stop going in circles
CLAUDE.md keeps two short lists, exactly these headings (create them if missing, below
the header line):

```
## Decided
- <decision>: <reason> (<YYYY-MM-DD>)

## Tried, didn't work
- <what was tried>: <why it failed> (<YYYY-MM-DD>)
```

Add only what **really happened in this session**: decisions actually made, approaches
actually tried and dropped. One line each, with its reason. Don't repeat an item that
is already there. If a new decision replaces an old one, update the old line. Nothing
happened? Add nothing.

### 5. Leave a note for next time
Replace TODO.md completely with:

```
# TODO

## Where things got to
- ...

## What's next
- ...

## Clean-up still open
- ...
```

Plain language, short bullets. Keep an item from the old TODO.md only if it is still
true. Write "- Nothing." under an empty part. CLAUDE.md's first line must be exactly
`Read TODO.md first.` (create CLAUDE.md with that line and the two lists if it's missing).

### 6. Never save a key or password
Run `helper scan`. For every `KEY:` line, take the value out of the file: replace it in
code with a call to `piy-sops get <name>` (see the piy-sops skill), and in notes or
configs with `<removed>`. An `EXAMPLE?` line is a password on a line that says it's made up: look at
it yourself, and take it out if it could be real. In a made-up key, write "example" inside the key
itself, or the save stops. Never show the value. If the file is junk, delete it instead.
Run `helper scan` again until it is clean. The scan also asks `piy-sops` to look for the
user's saved keys by exact value: remove every `SAVED KEY:` hit the same way.
`SAVED KEY IN OLD SAVE POINTS`: nothing to do here, just report it (step 7 takes it out of save
points that were never uploaded). `SAVED KEYS: could not search`: go on; step 7 saves on this
computer but doesn't upload. Say so in the final message.
Note each key for the final message: "A key was in <file>: I took it out." Add "Replace
that key to be safe: piy-sops can help." when it was a saved key (`SAVED KEY`) or was
already on GitHub.

`KEY IN SAVE POINT` means a key is in a save point that is not uploaded yet. Fixed answer:
make sure the files themselves are clean (above), then go on. In step 7 the helper merges
the save points that were never uploaded into one, so the key is gone before anything is
uploaded. Every file stays as it is. Report it like any other key.

### 7. Save and upload
Run `helper save -m "<one plain sentence about what changed>"`. Add one more
`-m "<line>"` for each attribution line the session's commit instructions ask for
(like `Co-Authored-By: ...`). The helper:
- makes the save point (git commit), even for a project with no save points yet;
- searches for keys again itself, also the user's saved ones;
- uploads with a normal push, never forced, and only to a copy GitHub says is private;
- with no GitHub copy yet, makes a **private** one named after the folder and uploads.

Read its last line:
- `uploaded` or `made a private GitHub copy`: done.
- `upload failed: ...`: don't retry, don't force. Add one line to TODO.md under
  "Clean-up still open": `- Upload to GitHub didn't work (<date>): <reason in plain words>.
  Sort this out first.` If the reason is "GitHub has newer work", write instead: `- GitHub
  has newer work from somewhere else: bring it into this computer first, then upload.`
  Then run `helper save --local -m "Note that the upload didn't work."` (saves that note
  without trying again). Report it in one line in the final message.
- `not uploaded: the GitHub copy is public`: don't upload it another way. Say in one line: "Saved on
  this computer. The GitHub copy is public, so I didn't upload it: tell me if you want that."
- Any other `not saved`, `not uploaded` or `could not search`: report it in one line.

### 8. Last message
Short, plain, no technical words:

```
Saved.
<what works now that didn't before, one line>
<what was cleaned up, one line (skip if nothing)>
The note for next time is in TODO.md. To come back, open <project> from piy-genie: I'll read the note first.
```

If step 7 said `nothing new to save` (the housekeeping changed nothing and everything was
already on GitHub), write "Saved. Everything was already on GitHub and the notes were already
up to date." as the first line. The other lines stay.

Add the key line from step 6 and the upload problem line from step 7 if there are any.
Nothing else.
