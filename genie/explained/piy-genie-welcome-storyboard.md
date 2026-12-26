# piy-genie welcome page: storyboard

This is the plan behind `piy-genie-welcome-explained.html`, the page that opens in the
student's browser when the install finishes. It lists what the page teaches and why, so an
agent can explain it, adapt it, or rebuild it from these ideas without reading the code.

## Who it is for

Someone who has never used a terminal and doesn't code. They learn by watching, not reading.
Every step shows the real screen they will see, the keys to press, and what happens next.

## Principles

1. **A real computer screen.** Show a Windows or Mac desktop (a switch at the top picks one;
   the page guesses from the computer). Taskbar or dock, real-looking windows, a mouse pointer
   that moves and clicks.
2. **The screen never changes size.** It fills the browser window and stays the same size on
   every step. Only resizing the browser or Full screen changes it.
3. **Notes sit on the screen.** Each step's title, one or two plain sentences and a yellow
   "Do this" box (keys to press or words to type) sit on a label along the bottom of the
   screen. Buttons (back, play again, step dots, next) sit in a fixed bar underneath.
4. **One short animation per step.** It plays when the step opens and again on "Play again".
   Keys flash big on the screen when pressed. Typing appears letter by letter. People who
   prefer less motion get the end state straight away.
5. **The right terminal.** Windows: Windows Terminal, opened with Win + R, `wt`, Enter (it has
   tabs, and projects open as new tabs). Never send students to the plain PowerShell window.
   Mac: Cmd + Space, `Terminal`, Return; each project opens in its own Terminal window.
6. **It looks like the real agent.** The terminal shows a Claude Code session the way it
   really prints: the welcome box with the folder, `> what you typed`, `● Write(index.html)`
   with `⎿ Wrote 46 lines` under it, `● Bash(...)`, `● Skill(piy-save)`, the input box, the
   "auto mode on" line and the status line. A footnote says other agents look a little
   different but work the same way.
7. **Usage is honest.** Starting a session already uses a little (the agent reads its rules
   and the note from last time), so the status line starts below 100% and goes down as work
   goes on, while the 5-hour and weekly numbers go up.
8. **Keys never go in the chat.** The key story always shows the separate little window, the
   dots, and the warning: never paste a key into the chat; if it happens, tell the genie.
9. **Plain words only.** No jargon without a one-line explanation. No em or en dashes. Never
   the words "safe" or "guaranteed".
10. **Credit from the brand API.** The footer (tile, "Made by Prompt It Yourself" link with
    UTM tags, the one-line tagline and the follow links) is read fresh from
    https://promptityourself.com/api/brand.json every time the page is built, so it always
    carries the latest version. Browsers can't read that API directly, so the build does.

11. **Keep it and improve it.** The header has a Bookmark button (browsers don't let a page
    bookmark itself, so it shows the keys: Ctrl + D, or Cmd + D on Mac) and an "Improve this
    page" button with a prompt to copy. The student's genie then makes their own copy
    (`my-piy-genie-welcome-explained.html`) and changes only that, because piy-lamp updates
    replace the original page and this storyboard.

## The use cases

Each use case is a short slideshow. "Next" on its last step goes straight into the next one.

### Open your genie (every time you start)
1. Open the Run box / Spotlight search: Win + R or Cmd + Space; the box pops up.
2. Type `wt` to open Terminal (Mac: type `Terminal`): the word is typed, Enter flashes, the
   terminal opens.
3. Type piy-genie: typed at the prompt, Enter flashes.
4. Your genie is listening: the welcome box; it waits for the student, who types "Where were
   we?"; `Read(TODO.md)` and the answer. (The piy-genie command starts the agent without a
   first message, so the page never shows it talking first.)

### Start a new project (build something new)
1. Say what you want to build: one sentence with a short name.
2. It makes a folder for it: a file window shows the new folder appear in piy-projects.
3. A new tab opens for it (Mac: a new window): the genie passes the request along as the new
   tab's first message (rules.md tells it to), so the agent there starts right away.
4. It builds and checks its work: `Write(...)` lines, files appear, "Works in the browser".
5. Have a look, ask for changes: the page opens; "Make the title green" turns it green.
6. It saves to your private GitHub: `Bash(git commit && git push)`, a private repo page.

### Open a project you made (carry on where you stopped)
1. Forgot the name? Ask: "List my projects" gets a list with one line each.
2. Open it: "Open my-recipes" runs `piy-open` and a new tab (Mac: window) appears.
3. It remembers where you were: the genie's first message asks the new tab to read TODO.md;
   `Read(TODO.md)` and the note from last time.
4. Carry on: "Yes, add photos" and the page gets photos.

### Save a key (when a service gives you one)
1. Copy the key from the website: the pointer clicks Copy.
2. Tell your genie: "Save my Replicate key" runs `piy-sops set ...`.
3. Paste it in the little window: Ctrl + V / Cmd + V, dots fill the box, the pointer clicks Save.
   The window copies the real one ("piy-sops: shared_replicate_main") and stays on screen.
4. Saved and locked away: the real "Saved shared_replicate_main." window with OK, "I never saw
   it", plus the never-paste-in-chat warning.

### Ask it to explain (get a picture page)
1. Ask for a page: "Explain how my-recipes works. Make me a page."
2. A page opens: numbered steps with arrows, named after the project and topic.

### Finish for today (save everything and stop)
1. Say I'm done: runs `Skill(piy-save)`.
2. It writes a note for next time: `Write(TODO.md)` and the note card.
3. It saves everything: `Bash(git commit && git push)`, "Saved to GitHub".
4. Close the window: the pointer clicks the close button and the terminal goes away. If
   Terminal asks, click Close all (Mac: Terminate).

### Copy-ready phrases (things you can say)
Phrases to tap and copy (start something new, open old work, see everything, change something,
understand it, add a key, something looks wrong, stop for today, improve this page), then the
courses box.

## Reviewed

December 2026: an outside review checked every step on Windows and Mac against what the tools
really do. Fixed from it: steps that showed the agent acting before the student typed, the key
window vanishing, the pointer missing buttons, small terminal text, and screen readers reading
the fake screen letter by letter.

## Is this the right track?

Checked against what piy-genie really does (see `genie/rules.md`, `genie/tools/`):

- The steps match the real commands: `piy-genie`, `piy-open`, `piy-sops set`, `/piy-save`,
  the TODO.md note and private GitHub copies.
- Windows Terminal is what `piy-open` uses for new tabs, so teaching `wt` keeps one window
  with all projects in tabs. On Mac `piy-open` opens a new Terminal window, and the page shows
  exactly that.
- Codex and Gemini students see Claude Code screens. The ideas are the same, the look differs;
  the footnote says so. A version per agent can come later if students get confused.
- Not shown yet, worth adding when they come up: what to do when the agent asks a question
  (money, deleting, going public, signing in), and how to update piy-genie.
