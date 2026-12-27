# Rare Rules

The full text of rules that matter only at one moment, so every other chat loads less.
Each keeps its number and one line in the Handbook's `CLAUDE.md`, which says when to read it here.
They count as much as the rules there and change the same way (rule 54).

## Creating a Repo (Rule 70)
Once per repo, with the GitHub account in the team settings:

```powershell
gh repo create <account>/<repo> --private
gh repo edit <account>/<repo> --delete-branch-on-merge --enable-squash-merge=false --enable-rebase-merge=false
gh api -X PUT repos/<account>/<repo>/vulnerability-alerts
gh api -X PUT repos/<account>/<repo>/automated-security-fixes
```

- **The second line** clears merged branches on GitHub (rule 70) and leaves the normal merge commit as the only way to merge (rule 12).
- **The last two** turn on Dependabot (rule 68).
- **Then** remind the user to rerun `/auto-mode-setup` (rule 27). For a project's first repo also do check 4 in `~/.claude/guides/audits.md` (rule 75).
- **A new project** also copies the templates in `~/.claude/guides/project/` (rule 61).

## Training Data (Rule 28a)
Before a project trains a model or measures one:
- **Match the data to what it teaches.** Learn how something looks from labelled data on that subject, from any source.
- **Measure against data from the real setting.** Accuracy on open data isn't proof on a real system.

## Model Choice (Rule 28b)
Before a project picks a model:
- **Choose the most accurate one** that still runs sustainably on the target hardware. State the speed cost.
- **Prefer still photos** to video frames when quality matters.

## Old Project Memory (Rule 55)
Before other work, the first time a project with old memory notes is active again:
1. **Look under its former folder names too.** A project that was moved or renamed leaves its notes in the old folder under `~/.claude/projects/`.
2. **Read the notes and show the user a sorted list:** rules for its `CLAUDE.md`, status for its roadmap's Now section, findings for its phase docs and what is stale.
3. **On a yes that names the notes to be removed** (rule 67), move them. Then back up and remove the notes and remove any project setting or hook the universal files now cover.
4. **Drop from its `CLAUDE.md`** any rule the Handbook has since removed, such as laptop only.

## Notifications (Rule 71)
The hooks' pop-ups are sent by Windows PowerShell.
- **Did it show?** The first `install.py` run sends a test pop-up and `python install.py --test-popup` sends another. Ask the person whether they saw it.
- **When it didn't,** when a hook says pop-ups are blocked or when someone says they missed one, ask them to check Settings > System > Notifications. Claude never changes these settings itself.
- **Do not disturb:** off, with every box under "Turn on do not disturb automatically" unticked. Those boxes include full-screen apps and games. A Focus session can turn it on too.
- **Windows PowerShell:** on under "Notifications from apps and other senders", with banners on.
- **Someone who needs do not disturb:** they can add Windows PowerShell under "Set priority notifications" instead, so these pop-ups still show.
