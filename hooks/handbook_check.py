"""Claude Code hook: shows the user which Handbook a chat loaded, at its first message. When the Handbook changes after that, it gives
the chat the changed rules, the UI rules too if it has loaded them, and it warns when it can't or when no Handbook is loaded, with a
Windows pop-up for each. A changed guide is not announced: Claude reads it again before each job.
After a chat is compacted it tells Claude what to check again (rule 7). Runs on SessionStart and UserPromptSubmit, for every project.
It proves which Handbook text was loaded, not that Claude followed it. Standard library only; it never blocks a message."""
import hashlib
import json
import os
import re
import shutil
import tempfile
import time
from pathlib import Path

import notify

HOME = Path(__file__).resolve().parent.parent  # installed at ~/.claude/hooks/
# One tiny file per chat, and one copy of each Handbook version a chat loaded, to compare with later.
# shortcut: never cleaned up; sweep old ones if the folder ever grows large.
STATE = Path(tempfile.gettempdir()) / "claude-handbook-check"
INSTALLED = ("install.py", "settings.json", "hooks", "rules", "guides", "skills", "brand", "team.md")  # what install.py copies or reads
SETTINGS = "team-settings.md"  # beside the Handbook's CLAUDE.md, which imports it
VERSION = "VERSION"  # beside it too: the Handbook's number, such as 1.4.0
MOST = 8000  # characters of changed rules to hand over
LIMIT = 10000  # characters Claude Code passes on from one hook: anything longer becomes a file the chat isn't told to read


RULE = re.compile(r"^(?:- \*\*UI )?(\d+[a-z]?)\. ", re.M)  # "67. " in CLAUDE.md, "- **UI 17. " in rules/ui.md


def handbook_path(home):
    """The Handbook CLAUDE.md that the personal one imports, known by this hook beside it: another CLAUDE.md there is the person's own.
    Without one, an import that leads nowhere is taken for a Handbook that moved away."""
    personal, imported = home / "CLAUDE.md", []
    if not personal.exists():
        return None
    for line in personal.read_text("utf-8-sig").splitlines():  # Windows PowerShell 5.1 can put a byte-order mark first
        target = line[1:].strip()
        if line.startswith("@") and target.endswith("CLAUDE.md"):
            imported.append(home / os.path.expanduser(target.replace("\\ ", " ")))
    ours = [path for path in imported if (path.parent / "hooks" / "handbook_check.py").exists()]
    return next(iter(ours or [path for path in imported if not path.exists()]), None)


def loaded_text(book):
    """What a chat loads from the Handbook folder, in bytes: its CLAUDE.md and the team settings that file imports."""
    settings = book.parent / SETTINGS
    return book.read_bytes() + (b"\n" + settings.read_bytes() if settings.exists() else b"")


def parts(book):
    """(commit, branch, edited) of the Handbook folder, or None when it has no git or git can't say."""
    def git(*args):
        return notify.run(book.parent, "git", *args)

    commit = git("log", "-1", "--format=%h")
    status = None if commit is None else git("status", "--porcelain", "--", book.name, SETTINGS)
    branch = None if status is None else git("branch", "--show-current")
    return None if branch is None else (commit, branch or "detached HEAD", bool(status))


def no_answer(book, found):
    """True when the Handbook has git and git couldn't say which version this is, such as on a busy laptop. That is no approval."""
    return found is None and any((folder / ".git").exists() for folder in book.parents)


def number(book):
    """Such as "v1.4.0", or nothing when VERSION is missing or holds anything else."""
    try:
        said = (book.parent / VERSION).read_text("utf-8-sig").strip()
    except (OSError, ValueError):  # ValueError: not in UTF-8
        return ""
    return f"v{said}" if re.fullmatch(r"\d+\.\d+\.\d+", said) else ""


def version(book, found):
    """The in-chat version from number() and parts(). The commit stays, since it names the exact copy when someone forgot to raise the number."""
    named = number(book)
    if found is None:
        return f"{named} (no git info)" if named else "no git info"
    commit, branch, edited = found
    return (f"{named} ({commit})" if named else commit) + f" on {branch}" + (" + uncommitted edits" if edited else "")


def loaded_issue(book, found):
    """The pop-up's issue from number() and parts()."""
    commit, branch, edited = found or ("", "", False)
    said = ", ".join(filter(None, (number(book), commit, branch, "Edited" if edited else "")))
    return "Handbook Loaded" + (f" ({said})" if said else "")


def blocks(text):
    """Each rule, heading or line with the indented lines under it: a rule by its number, any other line by its own text."""
    found = {}
    for block in re.findall(r"^\S.*(?:\n[ \t]+\S.*)*", text.replace("\r\n", "\n"), re.M):
        number = RULE.match(block)
        found[number[1] if number else block] = block
    return found


def listed(word, numbers, one="rule", several="rules"):
    """Such as "Changed: rules 6a, 67 and 70. ", in number order, or nothing."""
    if not numbers:
        return ""
    *most, last = sorted(numbers, key=lambda n: (int(re.match(r"\d+", n)[0]), n))
    return f"{word}: {several + ' ' + ', '.join(most) + ' and' if most else one} {last}. "


def update(old, new, *names):
    """(what is new, changed and removed, the new and changed text in full). Both are empty when only blank lines moved."""
    old, new = blocks(old), blocks(new)
    differs = [name for name in new if old.get(name) != new[name]]
    rules = {name for name in (*old, *new) if RULE.match(f"{name}. ")}
    said = (listed("New", [n for n in differs if n in rules and n not in old], *names)
            + listed("Changed", [n for n in differs if n in rules and n in old], *names)
            + listed("Removed", [n for n in old if n in rules and n not in new], *names))
    others = len([n for n in differs if n not in rules]) or len([n for n in old if n not in rules and n not in new])
    if others:
        said += f"Also {others} other line{'s' if others > 1 else ''}."
    return said.strip(), "\n".join(new[name] for name in differs)


def title_case(said):
    return re.sub(r"\b(?!and\b)[a-z]+", lambda word: word[0].capitalize(), said)


def top_rule(text):
    """" up to 70", the highest rule number, or nothing when there are no numbered rules."""
    numbers = [int(re.match(r"\d+", n)[0]) for n in RULE.findall(text)]
    return f" up to {max(numbers)}" if numbers else ""


def handbook_note(home, root, session, state, event):
    """(the in-chat notice, the pop-up's issue, its solution or None), or None to stay quiet. The user is shown the notice's first line."""
    book = handbook_path(home)
    if book is None:
        return (f"Handbook warning: no Handbook import in {home / 'CLAUDE.md'}, so this chat has no Handbook rules. "
                "Fix: run python install.py in the Handbook folder, then restart the chat.",
                "Handbook Not Loaded", "Run install.py, Then Restart the Chat")
    if not book.exists():
        return (f"Handbook warning: Handbook file missing at {book}, so this chat has no Handbook rules. "
                "Fix: put the Handbook folder back, or run python install.py from where it is now, then restart the chat.",
                "Handbook File Missing", "Restore the Folder, or Rerun install.py")
    raw = loaded_text(book)
    digest = hashlib.sha1(raw).hexdigest()
    state.mkdir(parents=True, exist_ok=True)
    seen, kept = state / f"{session}.txt", state / f"{digest}.md"
    if not kept.exists():
        kept.write_bytes(raw)
    if event == "SessionStart":  # the chat (re)loads its rules now
        seen.write_text(digest, "utf-8")
        return None
    if not seen.exists():  # a chat that started before this hook was installed
        seen.write_text(digest, "utf-8")
    loaded, *shown = seen.read_text("utf-8").split()
    if loaded != digest:
        found, before = parts(book), state / f"{loaded}.md"
        if no_answer(book, found):
            return ("Handbook warning: its rules changed since this chat started, and git can't say whether that is approved. So this chat keeps the "
                    f"rules it loaded, and its next message asks git again. Fix if this repeats: run git status in {book.parent}.", None, None)
        if found and (found[2] or found[1] != "main"):
            return None  # someone's unapproved edit: this chat keeps the rules it loaded until it's merged
        said, rules = update(before.read_text("utf-8"), raw.decode("utf-8")) if before.exists() else ("", None)
        if rules is None or len(rules) > MOST:
            return (f"Handbook warning: changed since this chat started (now {version(book, found)}), so this chat has old rules. "
                    "Fix: restart the chat. Asking it to re-read the Handbook also works, but this warning stays until a restart.",
                    "Handbook Changed Since Chat Start", "Restart This Chat")
        seen.write_text(f"{digest} shown", "utf-8")
        if not said:
            return None
        upto = top_rule(raw.decode("utf-8"))
        return (f"Handbook updated (now {version(book, found)}). {said} This chat now has every rule{upto}, no restart needed.\n"
                f"These replace the same rules loaded earlier, and the rest of the Handbook is unchanged:\n{rules}",
                f"Handbook Updated ({title_case(said)})", f"This Chat Now Has Every Rule{upto}")
    if shown:
        return None
    own = (root / "CLAUDE.md").exists() and root.resolve() != book.parent.resolve()
    found = parts(book)  # git runs once, for both texts
    upto = top_rule(raw.decode("utf-8"))
    # on a branch or with edits, these rules can differ from the merged ones, and nobody has approved them yet. A plain git diff can write in the repo
    differs = "" if not found or not found[2] and found[1] == "main" else notify.run(
        book.parent, "git", "-c", "diff.autoRefreshIndex=false", "diff", "--numstat", "main", "--", book.name, SETTINGS, late="late")
    draft = differs not in ("", "late")
    notice = (("Handbook warning: this chat loaded draft rules that are not merged. " if draft
               else "Handbook warning: git can't say whether these rules are merged. " if differs or no_answer(book, found) else "") + f"Handbook: {version(book, found)}, "
              + (f"every rule{upto}, " if upto else "") + "loaded at chat start" + (" | this project's CLAUDE.md wins where it differs" if own else ""))
    seen.write_text(f"{digest} shown", "utf-8")  # not before git has answered: a check that is stopped by then shows it at the next message
    return notice, ("Draft " if draft else "") + loaded_issue(book, found), f"This Chat Has Every Rule{upto}" if upto else None


def ui_note(home, session, state, transcript, room):
    """Like handbook_note, for the UI rules: the installed copy, since that is the one chats load. room: characters left for it."""
    ui = home / "rules" / "ui.md"
    if not ui.exists():
        return None
    raw = ui.read_bytes()
    digest = hashlib.sha1(raw).hexdigest()
    state.mkdir(parents=True, exist_ok=True)
    seen, kept = state / f"{session}.ui.txt", state / f"{digest}.md"
    if not kept.exists():
        kept.write_bytes(raw)
    # not reset when a chat restarts: the UI rules it loaded before are still in it
    before = seen.read_text("utf-8").strip() if seen.exists() else digest
    if before == digest and seen.exists():
        return None
    seen.write_text(digest, "utf-8")
    if before == digest or not has_loaded(transcript, ui):
        return None
    old = state / f"{before}.md"
    said, rules = update(old.read_text("utf-8"), raw.decode("utf-8"), "UI", "UI") if old.exists() else ("", None)
    if rules is not None and not said:
        return None
    upto = top_rule(raw.decode("utf-8"))
    notice = (f"Handbook UI rules updated. {said} This chat now has every UI rule{upto}, no restart needed.\n"
              f"These replace the same UI rules loaded earlier, and the rest are unchanged:\n{rules}")
    if rules is None or len(notice) > room:
        return (f"Handbook UI rules updated, too much to show here. Claude: read {ui} again before any more screen work.",
                "UI Rules Updated", "Claude Will Read Them Again")
    return notice, f"UI Rules Updated ({title_case(said)})", f"This Chat Now Has Every UI Rule{upto}"


def has_loaded(transcript, ui):
    """True when the chat's transcript names this file by its full path, as it does once a rule file is loaded or read.
    True as well when there is no transcript to check: being told twice does no harm."""
    path = json.dumps(str(ui), ensure_ascii=False)[1:-1]
    try:
        with open(transcript, encoding="utf-8") as lines:
            return any(path in line for line in lines)
    except (OSError, TypeError):
        return True


def setup_note(home):
    """Like handbook_note: this laptop's Handbook is behind GitHub, or was pulled without running install.py. Quiet while someone works on it."""
    book = handbook_path(home)
    found = parts(book)
    if not found or found[2] or found[1] != "main":
        return None
    where = f"\nThe Handbook folder is {book.parent}."
    remotes = {"origin": ("Handbook behind GitHub: pull it", "Handbook Behind GitHub")}
    if notify.github_repo(book.parent, "upstream"):  # a team's own copy of the public edition: origin is theirs and upstream is ours
        # theirs first: once a teammate took our update, pulling it from us again would only repeat the same merge
        remotes = {"origin": ("Handbook behind your team's own copy on GitHub: pull it (git pull)", "Handbook Behind Your Team's Copy"),
                   "upstream": ("Handbook behind GitHub: pull it from upstream (git pull --no-rebase upstream main)", "Handbook Behind GitHub")}
        if not notify.github_repo(book.parent):  # theirs isn't on GitHub, so gh can't be asked about it
            del remotes["origin"]
    for remote, (said, issue) in remotes.items():
        behind = notify.behind(book.parent, "main", remote)
        if behind:
            return f"{said}, then run install.py.{where}", issue, "Pull It, Then Run install.py"
    record = home / "handbook-installed.txt"  # its first line is the commit install.py last ran at
    installed = record.read_text("utf-8").partition("\n")[0].strip() if record.exists() else None
    if installed and notify.run(book.parent, "git", "diff", "--name-only", installed, "HEAD", "--", *INSTALLED):
        return f"Handbook pulled but not installed: run install.py.{where}", "Handbook Pulled but Not Installed", "Run install.py"
    problem = gh_problem() if behind is None else None  # without this, updates go unnoticed and nothing says why
    if problem:
        return (f"Can't check for Handbook updates: {problem}. Fix: install the GitHub CLI (gh), then run gh auth login.{where}",
                "Can't Check for Handbook Updates", "Install gh, Then Run gh auth login")
    return None


def gh_problem():
    """Why gh can't ask GitHub, or None when it is installed and signed in. gh auth token reads only the saved token, so being
    offline never counts as signed out."""
    if shutil.which("gh") is None:
        return "gh is not installed"
    if notify.run(Path.home(), "gh", "auth", "token", late="") is None:
        return "gh is not signed in"
    return None


def blocked_note(session, state):
    """Once per chat, in the chat only: Windows doesn't allow the pop-ups."""
    told, why = state / f"{session}.blocked", notify.blocked()
    if not why or told.exists():
        return None
    told.write_text(why, "utf-8")
    return (f"Windows is blocking the Handbook's pop-ups: {why}. Claude: ask the user to check the settings in rule 71.", None, None)


def failed(error):
    return (f"Handbook warning: the check itself failed ({error}). "
            "Fix: rerun python install.py. If it repeats, ask Claude to look at hooks/handbook_check.py.",
            "Handbook Check Failed", "Rerun install.py")


def main():
    given, started = notify.hook_input(), time.monotonic()
    event = given.get("hook_event_name", "UserPromptSubmit")
    root = Path(given.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or Path.cwd())
    try:
        session, transcript = given.get("session_id", "unknown"), given.get("transcript_path")
        found = [handbook_note(HOME, root, session, STATE, event)]
        if found[0] and "loaded at chat start" in found[0][0]:  # the chat's first message
            # up to twelve more calls, so not when git is slow: Claude Code stops a check after 10 seconds and then shows nothing of it
            slow = time.monotonic() - started > 2
            old = ("git is slow, so nobody checked whether it is up to date", *found[0][1:]) if slow else setup_note(HOME)
            if old:  # its pop-up takes the place of "Handbook Loaded"
                found[0] = (f"{found[0][0]} | {old[0]}", *old[1:])
        if given.get("source") == "compact":
            found.append(("Handbook: this chat was just compacted, maybe mid-task. Claude: before going on, check the branch, the last commit "
                          "and the ports and read the plan section again. The summary can be wrong about them (rule 7).", None, None))
        if event != "SessionStart":
            found.append(ui_note(HOME, session, STATE, transcript, LIMIT - 500 - len(found[0][0] if found[0] else "")))
            if not (found[0] and "loaded at chat start" in found[0][0]):  # not at the first message: its pop-up is what asks Windows
                found.append(blocked_note(session, STATE))
    except (OSError, ValueError) as error:  # ValueError: a file not in UTF-8, or an empty state file
        found = [failed(error)]
    found = [note for note in found if note]
    if found:
        for _, issue, solution in found:
            if issue:
                notify.popup(notify.chat_name(given.get("transcript_path"), root, given.get("prompt")), issue, solution)
        print(json.dumps({"systemMessage": " ".join(note[0].split("\n")[0] for note in found),
                          "hookSpecificOutput": {"hookEventName": event, "additionalContext": "\n\n".join(note[0] for note in found)}}))


if __name__ == "__main__":
    main()
