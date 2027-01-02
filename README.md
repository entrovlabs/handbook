# EntrovLabs Handbook for Claude Code

The rules and safety hooks our two-person startup uses to run every project with Claude Code.
They load in every chat, so Claude works the same way in every repo.

## What Is Here

| File | What It Does |
|---|---|
| `CLAUDE.md` | The rules, loaded in every chat through an import in your `~/.claude/CLAUDE.md` |
| `team-settings.md` | Your team's settings: time zone, chat date format, Handbook owner, GitHub account and port numbers. Loaded with `CLAUDE.md` in every chat |
| `rules/ui.md` | UI rules, loaded only when Claude opens a UI file |
| `hooks/ask_before_delete.py` | Makes Claude Code ask you before it runs a delete command, a delete tool or a command it can't read (rule 67). The top of the file lists what it can't see |
| `hooks/handbook_check.py` | Shows which Handbook a chat loaded with its version, says when it is a draft and gives an open chat the rules that changed after a merge. After compacting it tells Claude what to check again |
| `hooks/repo_status.py` | Tells each chat what is really in git and on GitHub, the chat's own name and the open PRs. Anyone can write the title of a PR from outside your repo, so that one shows only its number |
| `hooks/notify.py` | Shared helpers and the Windows pop-ups |
| `skills/night-mode/` | Night mode: the bar above the message box and `/night` (see Night Mode). It runs inside Claude Code, reads no files, starts no programs, uses no network and sends nothing but the night text. `test_night_mode.py` checks it |
| `settings.json` | The hook and memory settings `install.py` merges into yours, and the deny rules that stop Claude's file tools opening `.env` and `*-auth.json` files (rule 23). A script can still read those files, so keep real keys out of them where you can |
| `install.py` | Copies the files into `~/.claude`, merges the settings and adds the import. `--uninstall` undoes it |
| `team.md` | Template: your team's names, roles and emails used in signatures and sign-offs (rule 59) |
| `TODO.md` | Template: reminders not tied to one project, each with its trigger (rule 56) |
| `guides/` | Templates: the look of your documents, emails and decks. Also how design artifacts are made (rules 17, 48 and 58) |
| `guides/tools/draw_artifact.py` | Draws a design page as the picture that goes to your cloud drive. It uses the Microsoft Edge that comes with Windows (rules 17 and 48) |
| `guides/project/` | Templates for a new project: its `CLAUDE.md`, roadmap, risk register, security doc and first phase plan (see Start a Project) |
| `guides/releasing.md` | The checklist before anything goes public or commercial: install, updates, opting out, leaving and support (rule 62) |
| `guides/backups.md` | How a backup is made and a restore is tried, read before building or changing either (rule 25) |
| `guides/rare-rules.md` | The full text of rules that matter only at one moment, so other chats load less: creating a repo, picking or training a model, old memory notes and blocked pop-ups (rules 70, 28a, 28b, 55 and 71) |
| `guides/audits.md` | When an audit is due, the 17 checks every project goes through, how to run an audit and what happens after (rule 75) |
| `guides/collaborations.md` | How Claude works on a project with outside teammates, such as a hackathon or group project. Read only by projects that opt in (rule 73) |
| `guides/collaborations/` | The README, ROADMAP, `AGENTS.md` and `CLAUDE.md` templates for that project's first commit |
| `VERSION` | The version of our Handbook that your copy has (see Versions) |
| `test_*.py` | The tests. Run any with `python test_rules.py` |

## Set Up a Laptop
Work through these steps in order on each Windows 11 laptop.

Want Claude to walk you through it? Install Git and the Claude desktop app (step 1) and clone this repo (the `git clone` line in step 4).
Then open a Claude Code chat in the cloned folder and type:

```text
Read README.md and help me set up this laptop, step by step.
```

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
The hooks need Python 3.11 or newer as the command `python`. `install.py` stops when it is missing or older.
LibreOffice and Poppler are for the document check in `guides/documents.md` on a laptop without Microsoft Office. Where Office is installed, the check uses Word, PowerPoint or Excel instead.
Skip them if you don't make documents.
Install the Claude desktop app from https://claude.com/download and sign in. You need Claude Code 2.1.295 or later (see Tested On).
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
The hooks and rules 13 and 70 use `gh` to read branches and PRs:

```powershell
gh auth login
```

Then tell git who you are. Otherwise your first commit fails. GitHub's private noreply email keeps your own out of any repo that goes public:

```powershell
git config --global user.name "<your name>"
```

```powershell
git config --global user.email "<id>+<username>@users.noreply.github.com"
```

GitHub shows your noreply address under Settings > Emails.

### 4. Install the Handbook
Does your team have its own copy already? Then do Another Laptop or Teammate below in place of this step.
Make your own private copy first, since it will hold your team's real names and emails.
A fork won't do: GitHub keeps a fork of a public repo public.
Create an empty private repo, then clone ours and push it there, so your copy keeps our history and can take our updates (see Get Updates):

```powershell
gh repo create <you>/handbook --private
```

```powershell
git clone https://github.com/entrovlabs/handbook
```

```powershell
cd handbook
```

```powershell
git remote rename origin upstream
```

```powershell
git remote add origin https://github.com/<you>/handbook
```

```powershell
git push -u origin main
```

```powershell
gh repo set-default <you>/handbook
```

```powershell
python install.py
```

The line with `set-default` makes `gh` work on your copy. Without it `gh pr create` aims at our public repo.
Run `python install.py` again after every `git pull`, then start a new chat.
Nothing of yours is lost:
- **Your files:** any with the same name as one of ours, such as `~/.claude/team.md`, move to a dated `~/.claude/before-handbook-<date>` folder, also when an update brings a new name. An uninstall puts them back.
- **Your settings:** they stay. The one change is that Claude's automatic memory is turned off, since notes go in each project's files (rule 42). An uninstall gives your own setting back.
- **Your personal `~/.claude/CLAUDE.md`:** it is never changed. If you already have one, `install.py` prints a line for you to add at its top. No chat loads the Handbook until you do.

On Windows it then looks for the Claude CLI and the two plugins of step 7. For each one that is missing it shows the command and asks before it runs it.
Only `y` or `yes` installs something. After a no it lists the command and the Handbook still counts as installed.
At each later run it also looks for a newer version of those two plugins and asks before it updates one (see step 7).
It doesn't add connectors or auto mode. The first run lists what is left of steps 6 to 9, and `python install.py --next-steps` lists them all again.
Your personal `~/.claude/CLAUDE.md` then starts with an import of this clone's `CLAUDE.md`, so the Handbook loads in every Claude Code chat (the desktop app's Code tab, the CLI and the IDE extensions).
Ordinary Claude chats don't read it.
Keep the clone where it is: if it moves, the import breaks and the hook warns you.
Each later run writes over `~/.claude/team.md`, `~/.claude/rules/` and `~/.claude/guides/`, so edit those in your copy of this repo and not in `~/.claude`.
It also turns on git's `fetch.prune` for all your repos, so outdated `origin/...` entries clear at every fetch (rule 70).

### 5. Check the Pop-Up
On Windows, the first run sends a test pop-up.
If you don't see it, turn off Do not disturb, allow notifications from Windows PowerShell (rule 71) and run `python install.py --test-popup`.

### 6. Fill In Your Personal File
Open `~/.claude/CLAUDE.md`.
If `install.py` made it, replace its placeholder `Me:` line with these two. If the file was yours already, add them.
Emails and covers then sign as you and Claude finds the document check tools:

```markdown
- **Me:** <your name>, <your role> in `~/.claude/team.md`
- **Document check tools:** `C:\Program Files\LibreOffice\program\soffice.exe` and Poppler's `pdftoppm.exe` (a new terminal finds it by name)
```

Your own preferences, such as how you like explanations, go in this file too.

### 7. Add the Plugins
`install.py` offers these in step 4 and skips what you already have, so this step is for what you said no to or what failed.
Every chat expects the Superpowers and UI/UX Pro Max plugins (rule 31a) and says so in its first reply if one is missing.
They install with the Claude CLI, Claude Code's own command for the terminal. The desktop app doesn't add that command.
Run this in PowerShell. It is Anthropic's own installer, checks its download and keeps the CLI up to date by itself:

```powershell
irm https://claude.ai/install.ps1 | iex
```

If a new terminal doesn't know the command `claude`, run this once and open another one:

```powershell
[Environment]::SetEnvironmentVariable('PATH', [Environment]::GetEnvironmentVariable('PATH', 'User') + ";$env:USERPROFILE\.local\bin", 'User')
```

Then add the plugins:

```powershell
claude plugin install superpowers --marketplace obra/superpowers-marketplace
```

```powershell
claude plugin install ui-ux-pro-max --marketplace nextlevelbuilder/ui-ux-pro-max-skill
```

They work in the terminal, the desktop app's Code tab and VS Code. Start a new chat to load them.
Both come from their makers' own lists, so you get the newest version. Claude Code doesn't update those by itself, so `install.py` asks when there is a newer one.
It leaves other copies alone. Superpowers from Anthropic's list updates itself. One synced from your Claude account is updated in the app: open **Customize > Plugins** and use the update option in its marketplace's menu.
If you don't want them, change rule 31a and take them out of `ADD_PLUGINS` in `install.py` in your copy.

### 8. Connect Google Drive
Skip this if your team doesn't use Drive.
Add the Google Drive connector in the Claude app and share each project's Drive folder with everyone who needs it.
Name the folder in that project's `CLAUDE.md`, since Claude touches only those (rule 18).

### 9. Set Up Auto Mode
Run `/auto-mode-setup` in Claude Code. It teaches auto mode what is safe on your laptop.
If the desktop app doesn't offer it, run `claude` in a terminal and type it there.
Don't copy someone else's `autoMode` settings, since they hold that person's folder paths.
Tell it your team's facts, such as:
- **Workspace:** the folder that holds your projects is trusted. The rest of your home folder is not.
- **Repos:** your trusted remotes (`<owner>/<repo>`) and which are private. Copying into a public repo or copying secrets anywhere is not covered.
- **Protected branch:** `main` in every repo is never force-pushed or rewritten (rule 12).
- **Secrets:** `.env` files and the secret files each project's `CLAUDE.md` names stay on the laptop and are never printed, committed or copied (rule 23).

Run it again whenever rule 27 says to.

### 10. Start a Chat
Start a new chat to load everything.
Its first reply says which Handbook it loaded.

### Another Laptop or Teammate
Your team makes its own copy only once. On every other laptop do steps 1 to 3, then the lines below, then steps 5 to 10.
A teammate needs access first: add them in your private repo under Settings > Collaborators. They accept the invite from the email.

```powershell
git clone https://github.com/<you>/handbook
```

```powershell
cd handbook
```

```powershell
git remote add upstream https://github.com/entrovlabs/handbook
```

```powershell
gh repo set-default <you>/handbook
```

```powershell
python install.py
```

### When You Create a Repo
Ask Claude to make it or run the lines under Creating a Repo in `guides/rare-rules.md` yourself.
They turn on the automatic branch cleanup (rule 70), leave the normal merge commit as the only way to merge (rule 12) and turn on Dependabot (rule 68).

## Make It Yours
Work through this list in your copy:
1. **`team-settings.md`:** set your time zone, chat date format, Handbook owner, GitHub account and port numbers. It works as it is, so change only what doesn't fit.
2. **`team.md`:** replace the example row with your team.
3. **Your personal file:** set the `- **Me:** <your name>, <your role>` line in `~/.claude/CLAUDE.md`, so documents and emails sign as you.
4. **`guides/`:** fill in each `[fill in]` or delete a guide you don't need and its name from `COPIED` in `install.py` and from rule 58.
5. **`CLAUDE.md`:** read every rule. Change what doesn't fit your team.
6. **`TODO.md`:** replace the example reminder or keep the table empty.
7. Run every `test_*.py` and fix what they report.
8. Save it to your private copy, so your other laptops and teammates get it. Then install it:

```powershell
git add -A
```

```powershell
git commit -m "Make the Handbook ours"
```

```powershell
git push
```

```powershell
python install.py
```

## Start a Project
The rules expect a project to have its own `CLAUDE.md`, a roadmap, a risk register, a security doc and a plan per phase.
`install.py` puts templates for them in `~/.claude/guides/project/`. Copy what the project needs into its repo with the same paths. Fill in each `[fill in]`:
- `CLAUDE.md`: the project's setup, direction, safety, ports and secrets (rules 21, 53 and 23).
- `docs/project/roadmap.md`: its Now, Queue, Later, On Hold and Done sections (rules 2, 56 and 61).
- `docs/project/risks.md`: the risk register that plans cite and the Safety line needs (rule 4).
- `docs/project/security.md`: who can open what, how known flaws are handled and what stays open (rules 24 and 68).
- `docs/phases/phase-1-topic-plan.md`: the first plan, renamed to its topic (rules 4 and 31).

Add `docs/project/licences.md` once the project uses outside data or services (rule 62).
A small experiment may need only the `CLAUDE.md`. Add the rest when the project grows into them.
Then start a chat in the project's folder with "read the roadmap, continue" (rule 2).

## Night Mode
A question that nobody answers stops a chat until the morning.
So while night mode is on, every permission question and question card gets a no and goes on a list.
The chat carries on with its other work.
The bar above the message box shows it in the desktop app, the terminal and VS Code.

1. Press **Set Up**, type the time you are back or press **No End** and switch on what the chat may do alone.
2. Press **Start**. That sends the night text for you: one line in the chat, your yes for what the switches name until the end (rule 13). Night mode gives Claude its rules beside it. They only limit. While Claude is answering it waits for the end of that answer. In a new chat it goes out with your first message, so Claude knows the task.
3. Press **Edit** to change a night that runs. It opens the same settings. **Save** sends the new text and the old one ends with it. **Cancel** changes nothing.

`/night 13:00`, `/night on` for no end and `/night off` do the same as **Start** and **Stop**. While a night runs the first two change it.
A night started this way takes the switches you used last.

- **What it can't approve:** deletes and [ACTUAL] data have no switch. No question gets a yes.
- **Merge, for busy nights:** it is off each time until you switch it on and never carries over to the next night or to a copy of the chat. With **Start Next Chats** on too, the chats that this one starts may merge as well. The ones that those start may not. Each chat merges only its own PRs of that night and only after the tests. PRs that touch sign-in, secrets, input, files, updates, payments, the Handbook's rules or hooks, a public repo or a release stay open for you. The summary lists each merge with the command that reverts it.
- **The version** stands in the bar, such as v1.3.0. It is night mode's own number and not the Handbook's.
- **Only your own press sends the text:** where Claude Code doesn't take it, the text goes into the message box or stands in the bar with **Copy**. Then nothing is approved before you send it yourself.
- **No End:** it runs until you press **Stop**, in its own chat or in one that it started. All of them end within a minute. Until then your yes also covers each new task that you give, even when the phase before it is complete. Claude doesn't look for more work by itself. **Save** ends it in the other chats too, since their text would be the old one.
- **Auto mode only:** it starts when Auto is chosen below the message box. It changes no settings. What auto mode decides by itself goes on as by day.
- **In the morning:** the amber **Skipped** opens the list of what got a no. **×** removes a line, **Clear All** removes them all and **Undo** brings them back until your next message.
- **New chats at night:** with **Start Next Chats** on auto mode's own check decides on each start, as by day. If it becomes a question that nobody answers within half a minute, it gets a no. The desktop app itself starts one only while Claude works on a message of your own. It refuses in a turn that **Start** or a finished background job opened. So send what comes next yourself after **Start**. For several chats one after another, ask for all of them in that message and have each one stay nested. Then the report of one lets the next one start. A start right after a background job can still wait until the morning. While you are on Remote Control, a chat that another chat started or that was forked can't start new ones, by day or by night. Then ask in a chat that you opened yourself or do it at the laptop.
- **Each chat by itself:** a chat that it starts at night gets the same end. When that is a time, **Stop** ends only the chat you press it in. With **Merge** on it ends them all, as with No End. Night mode lasts through a restart. `/clear` ends it in that chat only.
- **The figures:** what this chat and its last turn would cost at Anthropic's list price. That is an estimate and not a bill. The 5-hour limit of your plan stands beside it and turns amber at 80%, since that limit can still stop a chat at night.
- **On your phone:** the bar doesn't show there. `/night` is untested there, so start it on the laptop.
- **What it needs:** Claude Code 2.1.346 or later, the oldest one it was tested on. With a Team or Enterprise account some questions can still wait, since Claude Code leaves out part of a person's own add-ons there.
- **To do without it:** run `claude plugin disable night-mode@skills-dir` in a terminal.

## Get Updates
Step 4 named this repo `upstream` and your own copy `origin`.
Whenever you want our changes, pull them from `upstream`, save them to your copy and install:

```powershell
git pull --no-rebase upstream main
```

```powershell
git push
```

```powershell
python install.py
```

Your other laptops then need only `git pull` and `python install.py`, since the changes are in your copy by then.
Each version has a number and notes at https://github.com/entrovlabs/handbook/releases.
A change that needs more from you than the lines above comes first in its notes.
A version we take back leaves your laptop the same way. The files and hooks it brought go with it. So do its settings when git still knows that version.
To hear of new versions by email, choose Watch > Custom > Releases on our repo.

Your edits stay and ours are added. Where you changed a line that we changed too, git stops and marks both versions in the file. Keep the one you want, then commit.
This happens most in `CLAUDE.md` rules you edited. It is rare in `team-settings.md`, `team.md` and the guides, since we seldom change them.

Rule numbers are IDs that your projects cite, so never renumber one.
Retire a rule by leaving its number with one line, such as `26. Retired.` Then `test_rules.py` keeps the numbers consistent.
Number your own rules from 500 up, UI rules too, each in the topic it belongs to. Then our next number never takes one of yours.

Nothing pulls changes by itself.
At each chat's first message the hook asks GitHub through `gh` whether our repo (`upstream`) or your own copy (`origin`) has changed.
If one has, the hook says which to pull. That way a rule a teammate merged reaches every laptop.
If `gh` is missing or signed out, it says so instead of staying quiet.
It stays quiet while the Handbook folder is on another branch or has uncommitted edits, so it never interrupts your own rule changes.

### Versions
Each chat's first message shows the number your copy has, such as `Handbook: v1.4.0 (1a1fa05) on main`. The code beside it is git's name for your exact commit, your own changes included.
The first part of the number goes up when an update needs more from you than a pull and `python install.py`. The second goes up for a new or changed rule, guide or hook and the third for a fix or clearer wording.
Numbers can skip, since we don't publish every version. Leave `VERSION` as it is in your copy, so it keeps saying which of ours you have.

### Stop Getting Updates
To keep your copy as it is and never take our changes again, remove the link to our repo:

```powershell
git remote remove upstream
```

Your copy and all its history stay.
You own its rules from then on (rule 54).
The hook then checks only your own copy on GitHub.
To rejoin later, add the link back and pull as above:

```powershell
git remote add upstream https://github.com/entrovlabs/handbook
```

## If Claude Can't Run Any Command
When the delete check itself is broken, Claude Code stops every command instead of skipping the check.
Run `python install.py` yourself in a terminal. It tries the hooks before it copies them and says what is wrong.
To switch every hook off until that is fixed, put `"disableAllHooks": true` in `~/.claude/settings.json`.
That switches night mode off too.
Take that line out again afterwards, since nothing asks before a delete until then.
`install.py` says so at each run while the line is there.

## Stop Using the Handbook
To undo the install on a laptop:

```powershell
python install.py --uninstall
```

It lists what it will change and asks first.
It takes the Handbook's hooks and settings out of `~/.claude/settings.json`.
Your own permission rules stay.
Any setting you had there before the Handbook comes back.
It takes the import line out of `~/.claude/CLAUDE.md` and keeps your own lines.
It moves the files it copied into a dated `~/.claude/handbook-removed-<date>` folder, so nothing is deleted.
It puts your own files from before the Handbook back in their place.
It leaves git's `fetch.prune` setting and the Handbook folder alone.
What night mode keeps for all chats, such as its last time and switches, stays in `~/.claude/plugins/store/`, a folder of Claude Code's own.
It prints the command that undoes `fetch.prune`.
Delete the Handbook folder yourself if you want it gone, then start a new chat.

## What It Costs
The Handbook adds a small, fixed amount to each chat.
The sizes were measured on 2027-01-02 with Claude Opus 5.6, by sending the same short message with and without each file.
Models before Claude 4.7 need fewer tokens for the same text.

| What Loads | When | Size |
|---|---|---|
| `CLAUDE.md` and `team-settings.md` | Every chat | About 12,700 tokens (37,014 characters) |
| `rules/ui.md` | Only once a UI file is opened | About 2,600 tokens (7,253 characters) |
| Hook lines | Each message | Two or three lines |

- **Against a whole chat:** in twelve of our chats, looked at on 2026-12-27, Claude Code's first request was about 90,000 tokens, the first message included. The Handbook is about 14% of that.
- **As the chat grows:** each step Claude takes rereads the whole conversation from the prompt cache. The conversation grows while the Handbook stays the same size, so its share shrinks. In those twelve chats, each 78 to 96 steps long, it was about 1 to 2% of the cost.
- **On the API:** at Claude Opus 5.6 list prices on 2027-01-02, the Handbook costs about $0.10 when a chat first writes it to the cache. After that it costs about $0.0025 per step, so a chat of 50 steps pays about $0.23 for it. A pause longer than the cache lasts makes the next step write it again.
- **On a subscription:** there is no per-token bill. The Handbook takes about the same small share of your plan's usage.
- **Night mode:** nothing by day. The night text has about 220 characters (280 with Merge), its rules about 1,800 (2,400 with Merge) and each no about 300. A compaction sends the rules once more.

To check on your own laptop, Claude Code records each request's usage in the chat files under `~/.claude/projects/`.

### Keep Long Chats Cheaper
When a chat gets long, Claude Code compacts it: it replaces the older messages with a summary.
On current models with a 1M context window this happens near 400K tokens by default (checked on 2026-12-24).
A smaller size uses fewer tokens in a long chat. A bigger one keeps more detail but costs more per message.
Type these in any chat:
- `/autocompact` shows the size this chat uses.
- `/autocompact 300k` changes it for the current model, in this chat and later ones.
- `/autocompact auto` goes back to the default.

We stay at 400K and start a new chat every 3-4 tasks instead of raising it (rule 1).

## Tested On
Windows 11 with the Claude Code desktop app and Python 3.13. The hooks are also tested on Python 3.11, the oldest one they run on.
Use Claude Code 2.1.295 or later. From that version on, a delete check that can't run stops the command instead of letting it through (`onFailure` in `settings.json`).
The pop-ups are Windows only. Other systems are untested.
Some rules use tools only the desktop app's Code tab has: rules 3, 5 and 60 and the "Other projects" line start and detach chats with `start_session` and `detach_session`. In the CLI or an IDE extension, do those steps by hand.
Rules 17 and 48 need Claude artifacts and a cloud drive. Skip them if you don't make design artifacts.

## Report a Problem
Open an issue at https://github.com/entrovlabs/handbook/issues. The Handbook's owner at EntrovLabs reads and answers them.
Found a security hole? Report it privately at https://github.com/entrovlabs/handbook/security/advisories/new, so it can be fixed before everyone reads about it.

## Licence
MIT. See `LICENSE`.
Not affiliated with or endorsed by Anthropic. Claude is a trademark of Anthropic, PBC.

Made by EntrovLabs.
