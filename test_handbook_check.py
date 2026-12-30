"""Run: python test_handbook_check.py (no pytest needed)."""
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from install import COPIED

sys.path.insert(0, str(Path(__file__).parent / "hooks"))  # as when Claude Code runs a hook

spec = importlib.util.spec_from_file_location("handbook_check", Path(__file__).parent / "hooks" / "handbook_check.py")
hc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hc)

# every place install.py copies from is watched, so a pull that changes only one of them says so too
assert {name.split("/")[0] for name in COPIED} <= set(hc.INSTALLED), hc.INSTALLED

def run_main(home, state, **given):
    """The hook's output and pop-ups, run as Claude Code would."""
    given = {"session_id": "m", "hook_event_name": "UserPromptSubmit", **given}
    hc.HOME, hc.STATE = home, state
    shown, real = [], hc.notify.popup
    hc.notify.popup = lambda *args: shown.append(args)
    sys.stdin = io.TextIOWrapper(io.BytesIO(json.dumps(given).encode()))
    sys.stdout = captured = io.TextIOWrapper(io.BytesIO())
    try:
        hc.main()
        captured.flush()
        return captured.buffer.getvalue().decode(), shown
    finally:
        sys.stdout, sys.stdin, hc.notify.popup, hc.notify.LATEST = sys.__stdout__, sys.__stdin__, real, float("inf")


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    home, book, project, state = tmp / "home", tmp / "Hand book", tmp / "project", tmp / "state"
    for d in (home, book, project):
        d.mkdir()
    (book / "CLAUDE.md").write_text("rules v1", "utf-8")
    (book / "hooks").mkdir(), (book / "hooks" / "handbook_check.py").touch()
    (home / "CLAUDE.md").write_text("@" + (book / "CLAUDE.md").as_posix().replace(" ", "\\ ") + "\n\n# Personal\n", "utf-8")

    def check(event="UserPromptSubmit", session="s1", root=project):
        """(the in-chat notice, the pop-up's issue, its solution or None), or None when quiet."""
        return hc.handbook_note(home, root, session, state, event)

    assert hc.handbook_path(home) == book / "CLAUDE.md"
    # another import before the Handbook's: the Handbook is still the one checked
    personal = (home / "CLAUDE.md").read_text("utf-8")
    (home / "CLAUDE.md").write_text("@~/notes.md\n" + personal, "utf-8")
    assert hc.handbook_path(home) == book / "CLAUDE.md"
    # their own CLAUDE.md imported as well: never taken for the Handbook, not when it is the only one either. A Handbook that moved away is still named
    (project / "CLAUDE.md").touch(), (home / "notes").mkdir(), (home / "notes" / "CLAUDE.md").touch()
    theirs = "@notes/CLAUDE.md\n@" + (project / "CLAUDE.md").as_posix() + "\n"
    for text, wanted in ((theirs + personal, book / "CLAUDE.md"), (theirs, None), (theirs + "@C:/Gone/CLAUDE.md\n", Path("C:/Gone/CLAUDE.md"))):
        (home / "CLAUDE.md").write_text(text, "utf-8")
        assert hc.handbook_path(home) == wanted, text
    (project / "CLAUDE.md").unlink()
    # saved by Windows PowerShell 5.1, which puts an invisible byte-order mark before the first line
    (home / "CLAUDE.md").write_text(personal, "utf-8-sig")
    assert hc.handbook_path(home) == book / "CLAUDE.md"
    (home / "CLAUDE.md").write_text(personal, "utf-8")

    # first message of a chat: shown once, then quiet; with no numbered rules the pop-up has no solution line
    notice, issue, solution = check()
    assert notice.startswith("Handbook: ") and "loaded at chat start" in notice, notice
    assert "project" not in notice, notice
    assert issue == "Handbook Loaded" and solution is None, (issue, solution)  # this test folder has no git
    assert check() is None

    # the Handbook changes mid-chat: the chat is given the changed rules once, whole, then it's quiet
    def write(words):
        (book / "CLAUDE.md").write_text(words, "utf-8")
    write("# Book\n1. **One:** a.\n    - sub a\n2. **Two:** b.\n3. **Three:** c.\n\n## End\nPlain line.\n")
    check("SessionStart"), check()
    write("# Book\n1. **One:** a.\n    - sub A\n3. **Three:** c.\n4. **Four:** d.\n\n## End\nPlain line.\n")
    notice, issue, solution = check()
    first, _, rest = notice.partition("\n")
    assert first == ("Handbook updated (now no git info). New: rule 4. Changed: rule 1. Removed: rule 2. "
                     "This chat now has every rule up to 4, no restart needed."), first
    assert "1. **One:** a.\n    - sub A\n4. **Four:** d." in rest and "Three" not in rest and "Plain line" not in rest, rest
    assert (issue, solution) == ("Handbook Updated (New: Rule 4. Changed: Rule 1. Removed: Rule 2.)", "This Chat Now Has Every Rule up to 4")
    assert check() is None
    # several rules read as a list in number order, letters included, and lines that aren't rules are only counted
    old = "Intro.\n70. a\n6a. a\n67. a\n9. a\n"
    assert hc.update(old, "Intro!\n70. b\n6a. b\n67. b\n9. a\n")[0] == "Changed: rules 6a, 67 and 70. Also 1 other line."
    assert hc.update(old, old + "## End\nBye.\n")[0] == "Also 2 other lines."
    assert hc.title_case("Changed: rules 6a, 67 and 70. Also 1 other line.") == "Changed: Rules 6a, 67 and 70. Also 1 Other Line."  # rule 40
    assert hc.top_rule(old) == " up to 70" and hc.top_rule("rules v1") == ""
    # only blank lines moved: nothing to say
    write((book / "CLAUDE.md").read_text("utf-8") + "\n\n")
    assert check() is None and check() is None
    # edits that aren't approved yet (uncommitted, or on a branch) are not handed out: the chat keeps what it loaded
    real_parts = hc.parts
    approved = (book / "CLAUDE.md").read_text("utf-8")
    write(approved + "5. **Draft:** e.\n")
    for draft in (("abc", "main", True), ("abc", "feat/x", False)):
        hc.parts = lambda book, draft=draft: draft
        assert check() is None
    hc.parts = lambda book: ("abc", "main", False)  # merged
    assert "(now abc on main). New: rule 5. This chat now has every rule up to 5," in check()[0]
    # git can't say, such as on a busy laptop: that is no approval. The chat keeps its rules, and the next message asks git again
    (book / ".git").mkdir()
    hc.parts = lambda book: None
    write(approved + "5. **Draft:** e.\n6. **Draft:** f.\n")
    notice, issue, _ = check()
    assert "git can't say" in notice and "**Draft:** f." not in notice and issue is None, notice
    # that isn't the chat's first message, so what belongs there stays out: with a slow git, the check would take too long for Claude Code
    real_setup, hc.setup_note = hc.setup_note, lambda home: ("Handbook behind GitHub.", "Handbook Behind GitHub", "Pull It")
    out, shown = run_main(home, state, session_id="s1", cwd=str(project))
    assert "git can't say" in out and "behind GitHub" not in out and shown == [], (out, shown)
    # nor at the first message when git needed long for that alone. Claude Code stops a check after 10 seconds and shows nothing of it. The chat says so
    real_note, hc.handbook_note = hc.handbook_note, lambda *args: time.sleep(2.1) or real_note(*args)
    out, shown = run_main(home, state, session_id="slow", cwd=str(project))
    assert "loaded at chat start | git is slow" in out and "behind GitHub" not in out and shown[0][1] == "Handbook Loaded", (out, shown)
    hc.handbook_note, hc.setup_note = real_note, real_setup

    def stopped(book):
        raise KeyboardInterrupt
    hc.parts = stopped
    try:
        check(session="stopped")
    except KeyboardInterrupt:
        pass
    hc.parts = lambda book: None
    assert "loaded at chat start" in check(session="stopped")[0]  # nobody saw it, so the next message says it
    assert check(session="unsure")[0].startswith("Handbook warning: git can't say whether these rules are merged. Handbook: ")
    (book / ".git").rmdir(), (tmp / ".git").mkdir()  # the same when the Handbook is a folder in a bigger repo
    assert "git can't say" in check()[0]
    hc.parts = lambda book: ("abc", "main", False)
    assert "New: rule 6." in check()[0]
    write(approved + "5. **Draft:** e.\n"), check(), (tmp / ".git").rmdir()
    # a new chat is told how far its rules go too
    notice, issue, solution = check(session="new")
    assert notice.startswith("Handbook: abc on main, every rule up to 5, loaded at chat start"), notice
    assert (issue, solution) == ("Handbook Loaded (abc, main)", "This Chat Has Every Rule up to 5"), (issue, solution)
    # with a VERSION file its number comes first and the commit stays beside it, since someone can forget to raise the number
    (book / "VERSION").write_text("1.4.0\n", "utf-8")
    notice, issue, _ = check(session="numbered")
    assert notice.startswith("Handbook: v1.4.0 (abc) on main, every rule up to 5, loaded at chat start"), notice
    assert issue == "Handbook Loaded (v1.4.0, abc, main)", issue
    for found, wanted in ((("abc", "main", True), "v1.4.0 (abc) on main + uncommitted edits"), (None, "v1.4.0 (no git info)")):
        hc.parts = lambda book, found=found: found
        assert f"Handbook: {wanted}, every rule" in check(session=f"numbered {wanted}")[0], wanted
    assert check(session="numbered, no git")[1] == "Handbook Loaded (v1.4.0)"
    # also when the rules change in an open chat, whether it is given them or only warned
    hc.parts = lambda book: ("abc", "main", False)
    kept = (book / "CLAUDE.md").read_text("utf-8")
    write(kept + "6. **More:** f.\n")
    assert check(session="numbered")[0].startswith("Handbook updated (now v1.4.0 (abc) on main). New: rule 6.")
    write(kept + "6. **More:** " + "x" * hc.MOST + "\n")
    assert "changed since this chat started (now v1.4.0 (abc) on main)" in check(session="numbered")[0]
    write(kept)
    # saved by Windows PowerShell 5.1 with a byte-order mark it still counts. Anything that isn't a number is left out and never stops the check
    (book / "VERSION").write_text("1.4.0\n", "utf-8-sig")
    assert hc.number(book / "CLAUDE.md") == "v1.4.0"
    for broken in (b"", b"next\n", b"1.4\n", b"1.4.0 beta\n", b"\xff\xfe1\x00"):
        (book / "VERSION").write_bytes(broken)
        assert hc.number(book / "CLAUDE.md") == "", broken
    assert check(session="broken")[0].startswith("Handbook: abc on main, every rule up to 5"), broken
    (book / "VERSION").unlink()
    hc.parts = real_parts
    # the team settings load with the Handbook, so a changed value is handed over too, on its own
    (book / "team-settings.md").write_text("| Time zone | A | 6 |\n| Port numbers | B | 21 |\n", "utf-8")
    check("SessionStart"), check()
    (book / "team-settings.md").write_text("| Time zone | C | 6 |\n| Port numbers | B | 21 |\n", "utf-8")
    notice = check()[0]
    assert "Also 1 other line." in notice and "| Time zone | C | 6 |" in notice and "Port numbers" not in notice, notice
    assert check() is None
    (book / "team-settings.md").unlink()
    check("SessionStart"), check()
    # too much to hand over, or a chat whose loaded text was never kept: warned on every message until it restarts
    write("\n".join(f"{n}. **Long:** {'x' * 200}" for n in range(1, 60)))
    for _ in range(2):
        notice, issue, solution = check()
        assert notice.startswith("Handbook warning: changed since this chat started") and "Fix: restart the chat" in notice
        assert (issue, solution) == ("Handbook Changed Since Chat Start", "Restart This Chat")
    (state / "before.txt").write_text("0" * 40 + " shown", "utf-8")
    assert check(session="before")[1] == "Handbook Changed Since Chat Start"

    # a restart (SessionStart) loads the new text: quiet at start, shown again at the first message
    assert check("SessionStart") is None
    assert "loaded at chat start" in check()[0]
    assert check() is None

    # a chat that started before this hook existed: first message counts as the start
    assert "loaded at chat start" in check(session="old")[0]

    # a project with its own CLAUDE.md: said in the chat, kept out of the pop-up
    (project / "CLAUDE.md").write_text("project rules", "utf-8")
    notice, issue, _ = check(session="s2")
    assert "this project's CLAUDE.md wins where it differs" in notice and issue == "Handbook Loaded"

    # the Handbook's own folder doesn't count as an overriding project
    assert "wins where it differs" not in check(session="s3", root=book)[0]

    # broken setups warn on every message; paths stay in the chat notice only
    (book / "CLAUDE.md").unlink()
    notice, issue, solution = check()
    assert str(book) in notice and "Fix: " in notice
    assert (issue, solution) == ("Handbook File Missing", "Restore the Folder, or Rerun install.py")
    (home / "CLAUDE.md").write_text("# Personal, no import\n", "utf-8")
    notice, issue, solution = check()
    assert "no Handbook import" in notice and "Fix: run python install.py" in notice
    assert (issue, solution) == ("Handbook Not Loaded", "Run install.py, Then Restart the Chat")
    (home / "CLAUDE.md").unlink()
    assert check()[1] == "Handbook Not Loaded"

# UI rules: a chat that has loaded them is given the changed ones once, from the installed copy
with tempfile.TemporaryDirectory() as tmp:
    home, state = Path(tmp, "home"), Path(tmp, "state")
    (home / "rules").mkdir(parents=True), state.mkdir()
    ui, loaded, not_loaded = home / "rules" / "ui.md", Path(tmp, "loaded.jsonl"), Path(tmp, "not.jsonl")
    loaded.write_text(json.dumps({"type": "attachment", "attachment": {"type": "nested_memory", "path": str(ui)}}) + "\n", "utf-8")
    not_loaded.write_text(json.dumps({"type": "user", "message": "rule 39 names ~/.claude/rules/ui.md"}) + "\n", "utf-8")

    def ui_check(session, transcript=loaded, room=9000):
        return hc.ui_note(home, session, state, transcript, room)

    assert ui_check("u1") is None  # no UI rules installed
    ui.write_text("---\npaths: x\n---\n\n# UI Rules\n- **UI 1. One:** a.\n  - sub a\n- **UI 2. Two:** b.\n- **UI 3. Three:** c.\n", "utf-8")
    for session in ("u1", "u2", "u3", "u4"):
        assert ui_check(session) is None  # the first look only remembers the version
    ui.write_text("---\npaths: x\n---\n\n# UI Rules\n- **UI 1. One:** a.\n  - sub A\n- **UI 2. Two:** B.\n- **UI 3. Three:** c.\n- **UI 4. Four:** d.\n", "utf-8")
    notice, issue, solution = ui_check("u1")
    first, _, rest = notice.partition("\n")
    assert first == "Handbook UI rules updated. New: UI 4. Changed: UI 1 and 2. This chat now has every UI rule up to 4, no restart needed.", first
    assert "- **UI 1. One:** a.\n  - sub A\n- **UI 2. Two:** B.\n- **UI 4. Four:** d." in rest and "Three" not in rest, rest
    assert (issue, solution) == ("UI Rules Updated (New: UI 4. Changed: UI 1 and 2.)", "This Chat Now Has Every UI Rule up to 4")
    assert ui_check("u1") is None
    # a chat that never loaded them stays quiet, since it will load the new ones; with no transcript to check, it's told
    assert ui_check("u2", not_loaded) is None and ui_check("u2") is None
    assert ui_check("u3", Path(tmp, "missing.jsonl")) and ui_check("u3", None) is None
    # no room for the text: told to read the file again
    notice, issue, solution = ui_check("u4", room=50)
    assert str(ui) in notice and "Four" not in notice and solution == "Claude Will Read Them Again", notice

# Windows blocks the pop-ups: said once per chat, in the chat only
with tempfile.TemporaryDirectory() as tmp:
    real_blocked, hc.notify.blocked = hc.notify.blocked, lambda: None
    assert hc.blocked_note("b1", Path(tmp)) is None
    hc.notify.blocked = lambda: "turned off for every app"
    notice, issue, _ = hc.blocked_note("b1", Path(tmp))
    assert "turned off for every app" in notice and "rule 71" in notice and issue is None, notice
    assert hc.blocked_note("b1", Path(tmp)) is None and hc.blocked_note("b2", Path(tmp))
    hc.notify.blocked = real_blocked

# an old Handbook on this laptop: behind GitHub, or pulled but not installed
with tempfile.TemporaryDirectory() as tmp:
    home, folder = Path(tmp, "home"), Path(tmp, "book")
    home.mkdir(), (folder / "hooks").mkdir(parents=True)
    (folder / "CLAUDE.md").write_text("rules", "utf-8"), (folder / "hooks" / "a.py").write_text("1", "utf-8"), (folder / "hooks" / "handbook_check.py").touch()
    (home / "CLAUDE.md").write_text("@" + (folder / "CLAUDE.md").as_posix().replace(" ", "\\ ") + "\n", "utf-8")

    def git(*args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=folder, check=True, capture_output=True, text=True).stdout.strip()

    def commit():
        git("add", "-A"), git("commit", "-qm", "x")
        return git("rev-parse", "HEAD")

    git("init", "-q", "-b", "main")
    installed = commit()
    real_behind, real_gh, answer = hc.notify.behind, hc.gh_problem, None
    hc.notify.behind, hc.gh_problem = lambda *args: answer, lambda: None  # not this laptop's own gh, which can be missing or signed out
    assert hc.setup_note(home) is None  # GitHub can't be reached, and no record of an install: nothing to say
    (home / "handbook-installed.txt").write_text(f"{installed}\nhooks/a.py", "utf-8")  # the commit, then the files
    (folder / "CLAUDE.md").write_text("2. **Two:** b.\n", "utf-8"), (folder / "TODO.md").write_text("later", "utf-8")
    commit()
    assert hc.setup_note(home) is None  # CLAUDE.md is read from the folder itself, so it needs no install
    (folder / "hooks" / "a.py").write_text("2", "utf-8")
    commit()
    notice, issue, solution = hc.setup_note(home)
    assert notice.startswith("Handbook pulled but not installed: run install.py.") and str(folder) in notice, notice
    assert (issue, solution) == ("Handbook Pulled but Not Installed", "Run install.py")
    answer = True  # behind as well: that comes first, since its fix covers both
    notice, issue, solution = hc.setup_note(home)
    assert notice.startswith("Handbook behind GitHub: pull it, then run install.py."), notice
    assert (issue, solution) == ("Handbook Behind GitHub", "Pull It, Then Run install.py")
    # at a chat's first message it takes the place of the usual pop-up, and later messages don't repeat it
    out, shown = run_main(home, Path(tmp, "state"))
    said = json.loads(out)["systemMessage"]
    assert "loaded at chat start" in said and "Handbook behind GitHub: pull it" in said, said
    assert len(shown) == 1 and shown[0][1:] == ("Handbook Behind GitHub", "Pull It, Then Run install.py"), shown
    # known by its words, so its pop-up can get a solution line without losing this
    real_note, hc.handbook_note = hc.handbook_note, lambda *args: ("Handbook: loaded at chat start", "Handbook Loaded", "Every Rule up to 5")
    assert "Handbook behind GitHub" in run_main(home, Path(tmp, "state"))[0]
    hc.handbook_note = real_note
    assert run_main(home, Path(tmp, "state")) == ("", [])
    # someone is working on the Handbook here: quiet
    git("switch", "-qc", "feat/x")
    assert hc.setup_note(home) is None

    # a chat that starts on rules that aren't merged is told, whether they are only edited or already committed on a branch
    def start(session):
        return hc.handbook_note(home, home, session, Path(tmp, "drafts"), "UserPromptSubmit")
    os.utime(folder / "CLAUDE.md", (1, 1))  # saved again with nothing changed. A plain git diff would write that into its index
    before = (folder / ".git" / "index").read_bytes()
    notice, issue, _ = start("d1")
    assert notice.startswith("Handbook: ") and issue.startswith("Handbook Loaded"), notice  # a branch, but its rules are still main's
    assert (folder / ".git" / "index").read_bytes() == before
    (folder / "CLAUDE.md").write_text("draft on a branch", "utf-8")
    for session in ("d2", "d3"):
        notice, issue, _ = start(session)
        assert notice.startswith("Handbook warning: this chat loaded draft rules that are not merged") and "feat/x" in notice, notice
        assert issue.startswith("Draft Handbook Loaded ("), issue
        git("commit", "-qam", "x", "--allow-empty")
    # any one git call that fails, such as by its time limit, never makes a draft look approved
    real_run = hc.notify.run

    def start_without(failing, session, slow=False):
        hc.notify.run = lambda folder, *command, **kw: (kw.get("late") if slow else None) if failing in command else real_run(folder, *command, **kw)
        notice, _, _ = start(session)
        hc.notify.run = real_run
        return notice
    for failing in ("log", "status", "branch", "diff"):
        assert all(start_without(failing, f"no {failing} {slow}", slow).startswith("Handbook warning: ") for slow in (False, True)), failing
    git("switch", "-q", "main")
    assert start("d4")[0].startswith("Handbook: ")
    for failing in ("log", "status", "branch"):
        assert start_without(failing, f"main, no {failing}").startswith("Handbook warning: git can't say"), failing
    git("switch", "-qc", "feat/same")  # these rules are main's, so when git is too slow to say so they aren't called a draft
    assert start_without("diff", "same", slow=True).startswith("Handbook warning: git can't say")
    git("switch", "-q", "main")
    (folder / "CLAUDE.md").write_text("draft", "utf-8")
    assert start("d5")[0].startswith("Handbook warning: this chat loaded draft rules")
    assert start_without("status", "d6").startswith("Handbook warning: ")
    assert hc.setup_note(home) is None
    # GitHub can't say because gh is missing or signed out: say how to fix it, since otherwise updates go unnoticed
    git("checkout", "-q", "--", "CLAUDE.md"), (home / "handbook-installed.txt").write_text(git("rev-parse", "HEAD"), "utf-8")
    answer = None
    for problem in ("gh is not installed", "gh is not signed in"):
        hc.gh_problem = lambda: problem
        notice, issue, solution = hc.setup_note(home)
        assert notice.startswith(f"Can't check for Handbook updates: {problem}.") and "gh auth login" in notice, notice
        assert (issue, solution) == ("Can't Check for Handbook Updates", "Install gh, Then Run gh auth login")
    hc.gh_problem = lambda: None  # gh is fine and GitHub is only out of reach, such as offline: quiet
    assert hc.setup_note(home) is None
    answer = False  # GitHub answered: gh is never asked about
    hc.gh_problem = lambda: "gh is not installed"
    assert hc.setup_note(home) is None
    # a team's own copy of the public edition has two repos to hear from: theirs (origin) and ours (upstream)
    git("remote", "add", "origin", "https://github.com/team/handbook.git")
    asked = []
    hc.notify.behind = lambda folder, branch, remote: asked.append(remote) or remote in late
    late = ()
    assert hc.setup_note(home) is None and asked == ["origin"]  # no upstream: one repo, asked once
    git("remote", "add", "upstream", "https://github.com/entrovlabs/handbook")
    assert hc.setup_note(home) is None and asked == ["origin", "origin", "upstream"], asked
    late = ("upstream",)
    assert hc.setup_note(home)[0].startswith("Handbook behind GitHub: pull it from upstream (git pull --no-rebase upstream main), then run install.py.")
    # theirs comes first: a teammate may have taken our update already, and pulling it from us again would repeat the same conflicts
    for late in (("origin",), ("origin", "upstream")):
        notice, issue, solution = hc.setup_note(home)
        assert notice.startswith("Handbook behind your team's own copy on GitHub: pull it (git pull), then run install.py."), notice
        assert (issue, solution) == ("Handbook Behind Your Team's Copy", "Pull It, Then Run install.py")
    git("remote", "set-url", "origin", "https://example.com/team/book")  # their copy isn't on GitHub: only ours can be asked about
    asked.clear()
    assert "from upstream" in hc.setup_note(home)[0] and asked == ["upstream"], asked
    hc.gh_problem, hc.notify.behind = real_gh, real_behind

# gh_problem: missing, signed out, or fine. It only reads the local token, so being offline is never "signed out".
real_which, real_run = hc.shutil.which, hc.notify.run
hc.shutil.which, hc.notify.run = lambda name: None, lambda *args, **kw: "token"
assert hc.gh_problem() == "gh is not installed"
hc.shutil.which = lambda name: "gh"
assert hc.gh_problem() is None
hc.notify.run = lambda *args, **kw: None
assert hc.gh_problem() == "gh is not signed in"
hc.notify.run = lambda *args, **kw: kw.get("late")  # no answer in time says nothing about being signed in
assert hc.gh_problem() is None
hc.shutil.which, hc.notify.run = real_which, real_run

# the check failing still gives a short pop-up
notice, issue, solution = hc.failed("disk full")
assert "disk full" in notice and "Fix: " in notice and (issue, solution) == ("Handbook Check Failed", "Rerun install.py")


# unreadable files still warn, never crash: a personal CLAUDE.md saved as ANSI (PowerShell 5.1's Add-Content), an empty state file
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    home, book, state = tmp / "home", tmp / "book", tmp / "state"
    home.mkdir(), (book / "hooks").mkdir(parents=True), state.mkdir()
    (book / "CLAUDE.md").write_text("rules", "utf-8"), (book / "hooks" / "handbook_check.py").touch()
    (home / "CLAUDE.md").write_bytes(("@" + (book / "CLAUDE.md").as_posix() + "\nPrefer caf\xe9\n").encode("cp1252"))
    out, shown = run_main(home, state)
    assert "the check itself failed" in out and shown[0][1] == "Handbook Check Failed", (out, shown)

    (home / "CLAUDE.md").write_text("@" + (book / "CLAUDE.md").as_posix() + "\n", "utf-8")
    # blocked pop-ups are said from the second message on: the first one's pop-up is what asks Windows
    hc.notify.blocked = lambda: "turned off for every app"
    out, shown = run_main(home, state)
    assert "turned off" not in out and len(shown) == 1, (out, shown)
    out, shown = run_main(home, state)
    assert "turned off for every app" in json.loads(out)["systemMessage"] and not shown, (out, shown)
    assert run_main(home, state) == ("", [])
    hc.notify.blocked = lambda: None
    (state / "m.txt").unlink()
    # changed rules: the user sees the first line, Claude gets all of it
    run_main(home, state)
    (book / "CLAUDE.md").write_text("rules\n9. **New:** n.\n", "utf-8")
    out, shown = run_main(home, state)
    out = json.loads(out)
    assert "9. **New:** n." in out["hookSpecificOutput"]["additionalContext"] and "**New:**" not in out["systemMessage"], out
    assert "rule 9" in out["systemMessage"] and shown[0][1:] == ("Handbook Updated (New: Rule 9.)", "This Chat Now Has Every Rule up to 9"), (out, shown)

    # compacting replaces the chat with a summary, often mid-task: right after it the chat is told what to look at again (rule 7).
    # the other ways to start say nothing, since the first message does
    for source, told in (("compact", True), ("startup", False), ("resume", False)):
        out, shown = run_main(home, state, hook_event_name="SessionStart", source=source)
        assert ("just compacted" in out and "rule 7" in out) == told and not shown, (source, out, shown)
    run_main(home, state)

    # both files changed: one message in the chat, a pop-up for each, and never over the 10,000 characters a hook may say
    (home / "rules").mkdir()
    (home / "rules" / "ui.md").write_text("- **UI 1. One:** a.\n", "utf-8")
    run_main(home, state)
    (book / "CLAUDE.md").write_text("rules\n9. **New:** n.\n10. **Long:** " + "x" * 7000 + "\n", "utf-8")
    (home / "rules" / "ui.md").write_text("- **UI 1. One:** a.\n- **UI 2. Two:** " + "y" * 4000 + "\n", "utf-8")
    out, shown = run_main(home, state)
    out = json.loads(out)
    assert "New: rule 10." in out["systemMessage"] and "Handbook UI rules updated" in out["systemMessage"] and len(shown) == 2, (out, shown)
    assert "xxx" in out["hookSpecificOutput"]["additionalContext"] and len(out["hookSpecificOutput"]["additionalContext"]) < 10000

    (state / "m.txt").write_text("", "utf-8")
    out, shown = run_main(home, state)
    assert "the check itself failed" in out and shown[0][1] == "Handbook Check Failed", (out, shown)
print("ok")
