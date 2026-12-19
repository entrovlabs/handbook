# EntrovLabs Handbook for Claude Code

The rules and safety hooks our two-person startup uses to run every project with Claude Code.
They load in every chat, so Claude works the same way in every repo.

## What Is Here

| File | What It Does |
|---|---|
| `CLAUDE.md` | The rules, loaded in every chat through an import in your `~/.claude/CLAUDE.md` |
| `rules/ui.md` | UI rules, loaded only when Claude opens a UI file |
| `hooks/ask_before_delete.py` | Makes Claude Code ask you before it runs a delete command or delete tool (rule 67). The top of the file lists what it can't see |
| `hooks/handbook_check.py` | Shows which Handbook a chat loaded and gives an open chat the rules that changed after a merge |
| `hooks/repo_status.py` | Tells each chat what is really in git and on GitHub, and lists open PRs |
| `hooks/notify.py` | Shared helpers and the Windows pop-ups |
| `settings.json` | The hook settings `install.py` merges into yours |
| `install.py` | Copies the files into `~/.claude`, merges the settings and adds the import |
| `team.md` | Template: your team's names, roles and emails, for signatures and sign-offs (rule 59) |
| `TODO.md` | Template: reminders not tied to one project, each with its trigger (rule 56) |
| `guides/` | Templates: the look of your documents, emails and decks, and how design artifacts are made (rules 17, 48 and 58) |
| `test_*.py` | The tests. Run any with `python test_rules.py` |

## Set Up a Laptop
Work through these steps in order on each Windows 11 laptop.

### 1. Install the Tools
Run these in PowerShell. `winget` comes with Windows 11.

```powershell
winget install Git.Git
winget install GitHub.cli
winget install Python.Python.3.13
winget install Microsoft.VisualStudioCode
winget install TheDocumentFoundation.LibreOffice
winget install oschwartz10612.Poppler
```

Then open a new terminal so it finds the new tools.
LibreOffice and Poppler are for the document check in `guides/documents.md` on a laptop without Microsoft Office. Where Office is installed, the check uses Word, PowerPoint or Excel instead.
Skip them if you don't make documents.
Install the Claude desktop app from https://claude.com/download and sign in.
Install Docker Desktop (`winget install Docker.DockerDesktop`) only when a project needs a local database (rules 21 and 27).

### 2. Set Up VS Code
Install the Todo Tree extension:

```powershell
code --install-extension Gruntfuggly.todo-tree
```

Add `ATTENTION` to its tags in your VS Code settings, so it lists the comments of rule 51:

```json
"todo-tree.general.tags": ["BUG", "HACK", "FIXME", "TODO", "XXX", "[ ]", "[x]", "ATTENTION"]
```

### 3. Sign In to GitHub
The hooks and rules 12, 13 and 70 use `gh` to read branches and PRs:

```powershell
gh auth login
```

### 4. Install the Handbook
Fork this repo first, so your team's own details live in your copy.
Keep your fork private if it will hold real names and emails.
Then clone it and install:

```powershell
git clone https://github.com/<you>/handbook
cd handbook
python install.py
```

Run `python install.py` again after every `git pull`, then start a new chat.
It never overwrites your own settings or your personal `~/.claude/CLAUDE.md`.
Your personal `~/.claude/CLAUDE.md` starts with an import of this clone's `CLAUDE.md`, so the Handbook loads in every Claude Code chat (the desktop app's Code tab, the CLI and the IDE extensions).
Ordinary Claude chats don't read it.
Keep the clone where it is: if it moves, the import breaks and the hook warns you.
`install.py` does copy over `~/.claude/team.md` and `~/.claude/guides/` each time, so edit those in your fork, not in `~/.claude`.
It also turns on git's `fetch.prune` for all your repos, so outdated `origin/...` entries clear at every fetch (rule 70).

### 5. Check the Pop-Up
On Windows, the first run sends a test pop-up.
If you don't see it, turn off Do not disturb, allow notifications from Windows PowerShell (rule 71) and run `python install.py --test-popup`.

### 6. Fill In Your Personal File
`install.py` created `~/.claude/CLAUDE.md` with a placeholder `Me:` line.
Replace it with these lines, so emails and covers sign as you and Claude finds the document check tools:

```markdown
- **Me:** <your name>, <your role> in `~/.claude/team.md`
- **Document check tools:** `C:\Program Files\LibreOffice\program\soffice.exe`, and Poppler's `pdftoppm.exe`, which a new terminal finds by name
```

Your own preferences, such as how you like explanations, go in this file too.

### 7. Add the Plugins
Install the Superpowers, UI/UX Pro Max and Ponytail plugins in Claude (rule 31a).
Every chat expects them and says so in its first reply if one is missing.
If you don't want them, change rule 31a in your fork.

### 8. Connect Google Drive
Skip this if your team doesn't use Drive.
Add the Google Drive connector in the Claude app and share each project's Drive folder with everyone who needs it.
Name the folder in that project's `CLAUDE.md`, since Claude touches only those (rule 18).

### 9. Set Up Auto Mode
Run `/auto-mode-setup` in Claude Code, which teaches auto mode what is safe on your laptop.
If the desktop app doesn't offer it, run `claude` in a terminal and type it there.
Don't copy someone else's `autoMode` settings, since they hold that person's folder paths.
Tell it your team's facts, such as:
- **Workspace:** the folder that holds your projects is trusted, and the rest of your home folder is not.
- **Repos:** your trusted remotes (`<owner>/<repo>`) and which are private. Copying into a public repo or copying secrets anywhere is not covered.
- **Protected branch:** `main` in every repo is never force-pushed or rewritten (rule 12).
- **Secrets:** `.env` files and the secret files each project's `CLAUDE.md` names stay on the laptop and are never printed, committed or copied (rule 23).

Run it again whenever rule 27 says to.

### 10. Start a Chat
Start a new chat to load everything.
Its first reply says which Handbook it loaded.

### When You Create a Repo
Turn on the automatic branch cleanup (rule 70) and Dependabot (rule 68) once per repo:

```powershell
gh repo edit <owner>/<repo> --delete-branch-on-merge
gh api -X PUT repos/<owner>/<repo>/vulnerability-alerts
gh api -X PUT repos/<owner>/<repo>/automated-security-fixes
```

## Make It Yours
Work through this list in your fork, then run `python install.py`:
1. **`team.md`:** replace the example row with your team.
2. **Your personal file:** set the `- **Me:** <your name>, <your role>` line in `~/.claude/CLAUDE.md`, so documents and emails sign as you.
3. **`guides/`:** fill in each `[fill in]`, or delete a guide you don't need and its name from `COPIED` in `install.py` and from rule 58.
4. **`CLAUDE.md`:** read every rule. Change what doesn't fit your team, such as the port block in rule 21 and the owner in rule 54.
5. **`TODO.md`:** replace the example reminder, or keep the table empty.
6. Run every `test_*.py` and fix what they report.

Rule numbers are IDs that your projects cite, so never renumber one.
Retire a rule by leaving its number with one line, such as `26. Retired.`, and `test_rules.py` keeps the numbers consistent.
Add a rule with the next free number in its topic.

## Tested On
Windows 11 with the Claude Code desktop app and Python 3.
The pop-ups are Windows only. Other systems are untested, and reports are welcome.

## Licence
MIT. See `LICENSE`.
Not affiliated with or endorsed by Anthropic. Claude is a trademark of Anthropic, PBC.

Made by EntrovLabs. Newsletter and more at https://entrovlabs.com.
