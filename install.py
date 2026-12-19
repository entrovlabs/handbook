"""Sets up the Handbook for this person. Rerun after every git pull. Standard library only.

Run: python install.py
Copies the rule, guide and hook files into ~/.claude, removes ones the Handbook dropped, adds the hook and memory settings, turns on git's
fetch.prune (rule 70), and makes sure the personal ~/.claude/CLAUDE.md imports the Handbook. It never overwrites a personal file: if one exists without the import, it stops
at that step and says what to do."""
import argparse
import copy
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
COPIED = ["rules/ui.md", "guides/documents.md", "guides/emails.md", "team.md", "guides/design-artifacts.md", "guides/decks.md",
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
    out.update({k: v for k, v in wanted.items() if k != "hooks"})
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


def prune_on_fetch():
    """Every fetch clears origin/... entries whose branch is gone from GitHub (rule 70). Local branches stay."""
    subprocess.run(["git", "config", "--global", "fetch.prune", "true"], check=True)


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
    args = parser.parse_args()
    home, first = args.home, not (args.home / "hooks" / "notify.py").exists()
    prune_on_fetch()
    done = install(home)
    if os.name == "nt":
        print(popup_help(first or args.test_popup))
    raise SystemExit(0 if done else 1)
