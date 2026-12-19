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

## Install
You need Python 3 and git.
Fork this repo first, so your team's own details live in your copy, then:

    git clone https://github.com/<you>/handbook
    cd handbook
    python install.py

Run `python install.py` again after every `git pull`, then start a new chat.
It never overwrites your own settings or your personal `~/.claude/CLAUDE.md`.
It does copy over `~/.claude/team.md` and `~/.claude/guides/` each time, so edit those in your fork, not in `~/.claude`.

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
