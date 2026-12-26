"""Sets up the Handbook for this person. Rerun after every git pull. Standard library only.

Run: python install.py
Copies the rule, guide and hook files into ~/.claude, removes ones the Handbook dropped, adds the hook and memory settings, turns on git's
fetch.prune (rule 70), and makes sure the personal ~/.claude/CLAUDE.md imports the Handbook. It never overwrites a personal file: if one exists without the import, it stops
at that step and says what to do.
To stop using the Handbook: python install.py --uninstall"""
import argparse
import copy
import datetime
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
COPIED = ["rules/ui.md", "guides/documents.md", "guides/emails.md", "team.md", "guides/design-artifacts.md", "guides/decks.md",
          "guides/releasing.md", "guides/audits.md", "guides/collaborations.md", "guides/collaborations/README.md", "guides/collaborations/ROADMAP.md",
          "guides/collaborations/AGENTS.md", "guides/collaborations/CLAUDE.md",
          "hooks/repo_status.py", "hooks/handbook_check.py", "hooks/notify.py", "hooks/ask_before_delete.py",
          "guides/project/CLAUDE.md", "guides/project/docs/project/roadmap.md", "guides/project/docs/project/risks.md",
          "guides/project/docs/phases/phase-1-topic-plan.md"]
# What an older Handbook installed and this one no longer has: removed, or a rule file would keep loading in every chat.
REMOVED = ["rules/documents.md", "rules/emails.md"]
PERSONAL = """{imports}

# Personal preferences
- **Me:** [your name], [your role] in ~/.claude/team.md; emails and covers sign as you.

Add your own below, such as your editor and how much explanation you like.
"""


def merged(settings, wanted):
    """The person's settings plus the Handbook's; nothing of theirs is removed, and no hook is added twice."""
    out = copy.deepcopy(settings)  # a shallow copy shared the hooks lists, so a new hook looked like no change and was never saved
    out.update({k: v for k, v in wanted.items() if k not in ("hooks", "permissions")})
    for kind, rules in wanted.get("permissions", {}).items():  # lists of rules, so ours join theirs
        theirs = out.setdefault("permissions", {}).setdefault(kind, [])
        theirs += [rule for rule in rules if rule not in theirs]
    hooks = out.setdefault("hooks", {})
    for event, groups in wanted.get("hooks", {}).items():
        present = hooks.setdefault(event, [])
        for group in groups:
            ours = {h.get("command") for h in group.get("hooks", [])}
            # an older copy of this hook (same command, other settings) is replaced in place, never kept beside the new one
            old = next((i for i, g in enumerate(present) if ours & {h.get("command") for h in g.get("hooks", [])}), None)
            if old is None:
                present.append(group)
            else:
                present[old] = group
    return out


def install(home):
    for name in COPIED:
        target = home / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(HERE / name, target)
    for name in REMOVED:
        (home / name).unlink(missing_ok=True)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=HERE, capture_output=True, text=True)
    if head.returncode == 0:  # hooks/handbook_check.py compares it with the folder, to notice a pull without an install
        (home / "handbook-installed.txt").write_text(head.stdout.strip(), "utf-8")

    path = home / "settings.json"
    raw = path.read_text("utf-8") if path.exists() else "{}"
    settings = json.loads(raw)  # a broken file stops here, untouched
    wanted = json.loads((HERE / "settings.json").read_text("utf-8"))
    new = merged(settings, wanted)
    if new != settings:
        backup = home / "settings.before-Handbook.json"
        if path.exists() and not backup.exists():  # keep the first one: the settings from before the Handbook
            shutil.copyfile(path, backup)
        path.write_text(json.dumps(new, indent=2, ensure_ascii=False) + "\n", "utf-8")

    line = "@" + (HERE / "CLAUDE.md").as_posix().replace(" ", "\\ ")  # Claude's imports need spaces escaped
    personal = home / "CLAUDE.md"
    if not personal.exists():
        personal.write_text(PERSONAL.format(imports=line), "utf-8")
    elif line not in personal.read_text("utf-8"):
        print(f"Add this line to the top of {personal}, and remove any rules now in the Handbook:\n{line}")
        return False
    print(f"Handbook installed in {home}. Start a new chat to load it.")
    return True


def unmerged(settings, wanted, before):
    """The person's settings without the Handbook's: its hooks go, found by command as merged() does, its permission rules go unless
    before (the settings from before the Handbook) had them, and its other keys go back to their value in before, or go if it had none."""
    out = copy.deepcopy(settings)
    ours = {h.get("command") for groups in wanted.get("hooks", {}).values() for g in groups for h in g.get("hooks", [])}
    hooks = out.get("hooks", {})
    for event in list(hooks):
        hooks[event] = [g for g in hooks[event] if not ours & {h.get("command") for h in g.get("hooks", [])}]
        if not hooks[event]:
            del hooks[event]
    if "hooks" in out and not out["hooks"]:
        del out["hooks"]
    permissions = out.get("permissions", {})
    for kind, rules in wanted.get("permissions", {}).items():
        had = before.get("permissions", {}).get(kind, [])
        permissions[kind] = [rule for rule in permissions.get(kind, []) if rule not in rules or rule in had]
        if not permissions[kind]:
            del permissions[kind]
    if "permissions" in out and not permissions:
        del out["permissions"]
    for key in wanted:
        if key not in ("hooks", "permissions"):
            out.pop(key, None)
            if key in before:
                out[key] = before[key]
    return out


def uninstall(home, ask=input):
    """Undoes install(): asks first, then takes the Handbook's settings and import line out and moves its files to a dated folder,
    so nothing is deleted (rule 67). Returns False when the person says no."""
    path, backup = home / "settings.json", home / "settings.before-Handbook.json"
    settings = json.loads(path.read_text("utf-8")) if path.exists() else {}
    before = json.loads(backup.read_text("utf-8")) if backup.exists() else {}
    new = unmerged(settings, json.loads((HERE / "settings.json").read_text("utf-8")), before)
    line = "@" + (HERE / "CLAUDE.md").as_posix().replace(" ", "\\ ")
    personal = home / "CLAUDE.md"
    lines = personal.read_text("utf-8").splitlines(keepends=True) if personal.exists() else []
    kept = [x for x in lines if x.strip() != line]
    files = [n for n in COPIED + REMOVED + ["handbook-installed.txt", backup.name] if (home / n).is_file()]
    moved = home / f"handbook-removed-{datetime.date.today().isoformat()}"
    plan = []
    if new != settings:
        plan.append(f"- {path}: remove the Handbook's hooks and settings")
    if kept != lines:
        plan.append(f"- {personal}: remove the line {line}")
    if files:
        plan.append(f"- move to {moved}: " + ", ".join(files))
    if not plan:
        print(f"Nothing of the Handbook is left in {home}.")
        return True
    leave = ("Left as they are: git's fetch.prune setting (undo: git config --global --unset fetch.prune), your own lines in "
             f"{personal}, and the Handbook folder {HERE}. Delete that folder yourself if you want it gone.")
    if ask("This will:\n" + "\n".join(plan) + f"\n{leave}\nGo ahead? [y/N] ").strip().lower() not in ("y", "yes"):
        print("Nothing changed.")
        return False
    if new != settings:  # first, so the hooks stop running before their files move
        path.write_text(json.dumps(new, indent=2, ensure_ascii=False) + "\n", "utf-8")
    if kept != lines:
        personal.write_text("".join(kept), "utf-8")
    for name in files:
        target = moved / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(home / name), target)
        folder = (home / name).parent
        while folder != home and not any(folder.iterdir()):  # a folder install.py made and left empty
            folder.rmdir()
            folder = folder.parent
    print(f"Handbook removed. Its files are in {moved}. Start a new chat to stop loading it.")
    return True


def prune_on_fetch():
    """Every fetch clears origin/... entries whose branch is gone from GitHub (rule 70). Local branches stay."""
    subprocess.run(["git", "config", "--global", "fetch.prune", "true"], check=True)


def next_steps():
    """The README's laptop steps that only the person can do, printed after the first install. Reprint: python install.py --next-steps"""
    return ("Still to do yourself, from the README's Set Up a Laptop section:\n"
            "- step 6: replace the Me: line in ~/.claude/CLAUDE.md with your name and role\n"
            "- step 7: add the Superpowers, UI/UX Pro Max and Ponytail plugins in Claude\n"
            "- step 8: add the Google Drive connector in the Claude app\n"
            "- step 9: run /auto-mode-setup in Claude Code and give it the facts the README lists\n"
            "Then start a new chat. To see this list again: python install.py --next-steps")


def popup_help(send):
    """What to print about the Windows pop-ups (rule 71), after sending a test one if asked. It never waits for an answer."""
    if not send:
        return "Missing the Handbook's pop-ups? Run: python install.py --test-popup"
    sys.path.insert(0, str(HERE / "hooks"))
    import notify
    notify.popup("Handbook Test", "Did This Pop-Up Show?", "If So, Nothing More to Do")
    return ("A test pop-up was just sent. Did you see it? If not, open Settings > System > Notifications, turn off Do not disturb and "
            "allow Windows PowerShell (rule 71), then run: python install.py --test-popup")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=Path.home() / ".claude", help="where Claude's settings live")
    parser.add_argument("--test-popup", action="store_true", help="also send a test pop-up, as the first install does")
    parser.add_argument("--uninstall", action="store_true", help="stop using the Handbook: undo this install, after asking")
    parser.add_argument("--yes", action="store_true", help="with --uninstall: don't ask first")
    parser.add_argument("--next-steps", action="store_true", help="only list the setup steps you do yourself")
    args = parser.parse_args()
    if args.next_steps:
        raise SystemExit(print(next_steps()))
    if args.uninstall:
        raise SystemExit(0 if uninstall(args.home, (lambda text: print(text) or "y") if args.yes else input) else 1)
    home, first = args.home, not (args.home / "hooks" / "notify.py").exists()
    prune_on_fetch()
    done = install(home)
    if os.name == "nt":
        print(popup_help(first or args.test_popup))
    if first and done:
        print(next_steps())
    raise SystemExit(0 if done else 1)
