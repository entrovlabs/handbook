"""Run: python test_install.py (no pytest needed)."""
import contextlib
import copy
import datetime
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
from pathlib import Path

from install import (ADD_CLI, ADD_PLUGINS, COPIED, HERE, REMOVED, add_tools, check_hooks, install, next_steps, not_ready, popup_help, prune_on_fetch,
                     signed_by_anthropic, uninstall)

IMPORT = "@" + (HERE / "CLAUDE.md").as_posix().replace(" ", "\\ ")


def printed(call, *args):
    """What the call prints."""
    with contextlib.redirect_stdout(io.StringIO()) as out:
        call(*args)
    return out.getvalue()


def write(home, name, text):
    (home / name).parent.mkdir(parents=True, exist_ok=True)
    (home / name).write_text(text, "utf-8")


def files_in(home):
    return {p.relative_to(home).as_posix(): p.read_bytes() for p in home.rglob("*") if p.is_file()}


@contextlib.contextmanager
def other_book(folder):
    """A copy of this Handbook to break or change. Inside the with, install() works from there."""
    for name in [*COPIED, "install.py", "settings.json"]:
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(HERE / name, folder / name)
    install.__globals__["HERE"] = folder
    try:
        yield
    finally:
        install.__globals__["HERE"] = HERE


def stopped(call, *args):
    """What the call says when it stops, or a failure when it doesn't."""
    try:
        call(*args)
    except SystemExit as stop:
        return str(stop)
    raise AssertionError(f"{call.__name__} must stop")


with tempfile.TemporaryDirectory() as tmp:
    # A new laptop: everything is created.
    home = Path(tmp, "new")
    home.mkdir()
    assert install(home)
    assert all((home / name).read_bytes() == (HERE / name).read_bytes() for name in COPIED)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=HERE, capture_output=True, text=True).stdout.strip()
    assert (home / "handbook-installed.txt").read_text("utf-8").split("\n") == [head, *COPIED]  # the hook compares the commit with the folder later
    assert "**Me:**" in (home / "CLAUDE.md").read_text("utf-8")
    assert (HERE / "CLAUDE.md").as_posix().replace(" ", "\\ ") in (home / "CLAUDE.md").read_text("utf-8")
    first = json.loads((home / "settings.json").read_text("utf-8"))
    assert first["autoMemoryEnabled"] is False and len(first["hooks"]["UserPromptSubmit"]) == 2 and len(first["hooks"]["SessionStart"]) == 1
    assert len(first["hooks"]["PreToolUse"]) == 1 and "ask_before_delete.py" in first["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
    # Rerun: no second hook, personal notes kept.
    (home / "CLAUDE.md").write_text((home / "CLAUDE.md").read_text("utf-8") + "\nMine.\n", "utf-8")
    assert install(home)
    assert json.loads((home / "settings.json").read_text("utf-8")) == first
    assert "Mine." in (home / "CLAUDE.md").read_text("utf-8")
    os.chmod(home / "settings.json", 0o444)  # with nothing to change it isn't even written, so the deny rules are never away for a moment
    assert install(home)
    os.chmod(home / "settings.json", 0o644)

    # Someone's existing setup: their settings stay, a backup is made, their CLAUDE.md is never overwritten.
    home = Path(tmp, "old")
    home.mkdir()
    (home / "settings.json").write_text('{"theme": "dark", "hooks": {"Stop": [{"hooks": []}]}}', "utf-8")
    (home / "CLAUDE.md").write_text("My own rules.\n", "utf-8")
    assert not install(home)
    done = json.loads((home / "settings.json").read_text("utf-8"))
    assert done["theme"] == "dark" and "Stop" in done["hooks"] and "UserPromptSubmit" in done["hooks"]
    assert (home / "settings.before-Handbook.json").exists()
    assert (home / "CLAUDE.md").read_text("utf-8") == "My own rules.\n"
    # An older Handbook install with every setting already in place: a new hook still gets added,
    # and files the Handbook no longer has are removed so they stop loading.
    home = Path(tmp, "upgrade")
    home.mkdir()
    old = {"autoMemoryEnabled": False, "hooks": {"UserPromptSubmit": [first["hooks"]["UserPromptSubmit"][0]]}}
    (home / "settings.json").write_text(json.dumps(old), "utf-8")
    (home / "CLAUDE.md").write_text("@" + (HERE / "CLAUDE.md").as_posix().replace(" ", "\\ ") + "\n", "utf-8")
    for name in REMOVED:
        (home / name).parent.mkdir(parents=True, exist_ok=True)
        (home / name).write_text("old", "utf-8")
    assert install(home)
    assert json.loads((home / "settings.json").read_text("utf-8")) == first
    assert not any((home / name).exists() for name in REMOVED)
    assert not set(REMOVED) & set(COPIED)

    # A Handbook hook whose settings changed (here its timeout): replaced in place, never added twice; theirs stays.
    home = Path(tmp, "changed")
    home.mkdir()
    old = copy.deepcopy(first)
    old["hooks"]["UserPromptSubmit"][0]["hooks"][0]["timeout"] = 5
    mine = {"hooks": [{"type": "command", "command": "python mine.py"}]}
    old["hooks"]["UserPromptSubmit"].append(mine)
    (home / "settings.json").write_text(json.dumps(old), "utf-8")
    (home / "CLAUDE.md").write_text("@" + (HERE / "CLAUDE.md").as_posix().replace(" ", "\\ ") + "\n", "utf-8")
    assert install(home)
    assert json.loads((home / "settings.json").read_text("utf-8"))["hooks"]["UserPromptSubmit"] == first["hooks"]["UserPromptSubmit"] + [mine]

    # A later change keeps the first backup: the settings from before the Handbook.
    home = Path(tmp, "old")
    (home / "settings.json").write_text('{"theme": "dark"}', "utf-8")
    install(home)
    assert json.loads((home / "settings.before-Handbook.json").read_text("utf-8")) == {"theme": "dark", "hooks": {"Stop": [{"hooks": []}]}}
    # Rule 70: git clears outdated origin/... entries at every fetch. Its own config file, never the person's.
    config = Path(tmp, "gitconfig")
    config.write_text("[user]\n\tname = Mine\n", "utf-8")
    os.environ["GIT_CONFIG_GLOBAL"] = str(config)
    for _ in range(2):  # a rerun adds no second line
        prune_on_fetch()
    read = subprocess.run(["git", "config", "--file", str(config), "--list"], capture_output=True, text=True, check=True).stdout
    assert read.splitlines() == ["user.name=Mine", "fetch.prune=true"]
# Uninstall: only what install.py added goes, the person's own settings and lines stay, and files move to a dated folder.
with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)
    mine = {"hooks": [{"type": "command", "command": "python mine.py"}]}
    (home / "settings.json").write_text(json.dumps({"theme": "dark", "hooks": {"UserPromptSubmit": [mine]}}), "utf-8")
    (home / "CLAUDE.md").write_text("@~/notes.md\n" + "@" + (HERE / "CLAUDE.md").as_posix().replace(" ", "\\ ") + "\nMy own rules.\n", "utf-8")
    (home / "hooks").mkdir()
    (home / "hooks" / "own.py").write_text("mine", "utf-8")
    install(home)
    before = {p: p.read_bytes() for p in home.rglob("*") if p.is_file()}
    asked = []
    assert not uninstall(home, lambda text: asked.append(text) or "n")  # a no changes nothing
    assert {p: p.read_bytes() for p in home.rglob("*") if p.is_file()} == before
    assert "settings.json" in asked[0] and "team.md" in asked[0] and "fetch.prune" in asked[0], asked
    assert uninstall(home, lambda text: "y")
    after = json.loads((home / "settings.json").read_text("utf-8"))
    assert after == {"theme": "dark", "hooks": {"UserPromptSubmit": [mine]}}, after  # autoMemoryEnabled was never theirs
    assert (home / "CLAUDE.md").read_text("utf-8") == "@~/notes.md\nMy own rules.\n"
    moved = home / f"handbook-removed-{datetime.date.today().isoformat()}"
    assert all(not (home / name).exists() and (moved / name).exists() for name in COPIED)
    assert (moved / "handbook-installed.txt").exists() and (moved / "settings.before-Handbook.json").exists()
    assert (home / "hooks" / "own.py").read_text("utf-8") == "mine"  # their own file in a Handbook folder stays
    assert not (home / "guides").exists()  # folders left empty go
    # A second run has nothing left to do, and a setting they had before the Handbook comes back as it was.
    assert uninstall(home, lambda text: "y")
    home = Path(tmp, "before")
    home.mkdir()
    (home / "settings.json").write_text('{"autoMemoryEnabled": true}', "utf-8")
    install(home)
    uninstall(home, lambda text: "y")
    assert json.loads((home / "settings.json").read_text("utf-8")) == {"autoMemoryEnabled": True}
# Rule 23: the deny rules for secrets files join the person's own permissions, never replace them, and only ours leave on uninstall.
deny = json.loads((HERE / "settings.json").read_text("utf-8")).get("permissions", {}).get("deny", [])
assert "Read(//**/.env)" in deny and "Read(//**/*-auth.json)" in deny, deny
assert not any(".env.*)" in rule or ".example" in rule for rule in deny)  # .env.example stays readable, and an allow can't undo a deny
with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp, "own")
    home.mkdir()
    own = {"permissions": {"allow": ["Bash(npm test)"], "deny": ["Read(//**/mine.txt)", deny[0]], "defaultMode": "acceptEdits"}}
    (home / "settings.json").write_text(json.dumps(own), "utf-8")
    for _ in range(2):  # a rerun adds nothing twice
        install(home)
        got = json.loads((home / "settings.json").read_text("utf-8"))["permissions"]
        assert got == {**own["permissions"], "deny": own["permissions"]["deny"] + deny[1:]}, got
    # A rule they added after the install stays too, and so does one of ours that they had before it.
    settings = json.loads((home / "settings.json").read_text("utf-8"))
    settings["permissions"]["allow"].append("Bash(git status)")
    (home / "settings.json").write_text(json.dumps(settings), "utf-8")
    uninstall(home, lambda text: "y")
    own["permissions"]["allow"].append("Bash(git status)")
    assert json.loads((home / "settings.json").read_text("utf-8")) == own
    # With no permissions before the Handbook, none are left behind.
    home = Path(tmp, "none")
    home.mkdir()
    (home / "settings.json").write_text('{"theme": "dark"}', "utf-8")
    install(home)
    assert json.loads((home / "settings.json").read_text("utf-8"))["permissions"] == {"deny": deny}
    uninstall(home, lambda text: "y")
    assert json.loads((home / "settings.json").read_text("utf-8")) == {"theme": "dark"}
# More secret files: the short spellings people use are denied too.
assert all(f"Read(//**/.env.{name})" in deny for name in ("dev", "prod", "test")), deny
# Rule 67: the person's own files with our names. The first install moves them aside, a rerun overwrites only ours, uninstall puts theirs back.
with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)
    own = ["rules/ui.md", "team.md", "hooks/notify.py", "hooks/repo_status.py", *REMOVED]
    for name in own:
        write(home, name, f"my own {name}")
    # a hook of their own with nearly our command doesn't make it an older Handbook
    write(home, "settings.json", json.dumps({"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "python ~/.claude/hooks/repo_status.py"}]}]}}))
    shutil.copyfile(HERE / "guides" / "audits.md", home / "same.md")
    write(home, "guides/audits.md", ""), shutil.move(home / "same.md", home / "guides" / "audits.md")  # already the same as ours: nothing to save
    said = printed(install, home)
    aside, = home.glob("before-handbook-*")
    assert str(aside) in said and "team.md" in said, said
    kept = {p.relative_to(aside).as_posix(): p.read_text("utf-8") for p in aside.rglob("*") if p.is_file()}
    assert kept == {name: f"my own {name}" for name in own}, kept
    assert all((home / name).read_bytes() == (HERE / name).read_bytes() for name in COPIED)
    assert "before-handbook" not in printed(install, home) and list(home.glob("before-handbook-*")) == [aside]  # what is there now is ours
    # a file they make later with a name the Handbook once had: moved with a word about it, never deleted
    for name in REMOVED:
        write(home, name, "made later")
    said = printed(install, home)
    assert len([p for p in home.rglob("*.md") if p.read_text("utf-8") == "made later"]) == len(REMOVED) and all(name in said for name in REMOVED), said
    asked = []
    uninstall(home, lambda text: asked.append(text) or "y")
    assert all((home / name).read_text("utf-8") == f"my own {name}" for name in own) and not aside.exists(), sorted(home.rglob("*"))
    assert "put back" in asked[0], asked
    # a second install and uninstall on the same day saves its own copies beside the first ones
    write(home, "team.md", "my second")
    first_day = {p: p.read_bytes() for folder in home.glob("handbook-removed-*") for p in folder.rglob("*") if p.is_file()}
    install(home), write(home, "guides/audits.md", "edited here"), uninstall(home, lambda text: "y")
    assert first_day and all(p.read_bytes() == data for p, data in first_day.items())
    assert any(p.read_text("utf-8") == "edited here" for p in home.glob("handbook-removed-*/guides/audits.md"))
    assert (home / "team.md").read_text("utf-8") == "my second"
# An update can bring a name that is new to us and not to the person: that file moves aside as well, and an uninstall puts it back.
# The record says which files are ours. An older one names only the commit, and when that can't be looked up either, everything is kept.
with tempfile.TemporaryDirectory() as tmp:
    book, late = Path(tmp, "book"), "guides/rare-rules.md"
    with other_book(book):
        def git(*args):
            return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=book, check=True, capture_output=True, text=True).stdout.strip()
        git("init", "-q"), git("add", "-A"), git("reset", "-q", "--", late), git("commit", "-qm", "before"), git("add", "-A")
        older = git("rev-parse", "HEAD")
        git("commit", "-qm", "after")
        for case in ("new record", "old record", "unknown commit"):
            home = Path(tmp, case)
            install(home)
            record = home / "handbook-installed.txt"
            assert record.read_text("utf-8").split("\n")[0] == git("rev-parse", "HEAD") and late in record.read_text("utf-8")
            record.write_text({"new record": record.read_text("utf-8").replace(late, ""), "old record": older, "unknown commit": "0" * 40}[case], "utf-8")
            write(home, late, "my own"), write(home, "guides/audits.md", "an older one of ours")
            said = printed(install, home)
            kept = {p.relative_to(home).parts[0].rsplit("-", 3)[0]: p for p in home.rglob("*") if p.is_file() and p.read_bytes() == b"my own"}
            assert (home / late).read_bytes() == (HERE / late).read_bytes() and late in said, (case, said)
            assert list(kept) == ["handbook-removed" if case == "unknown commit" else "before-handbook"], (case, kept)
            assert ("guides/audits.md" in said) == (case == "unknown commit"), (case, said)  # ours is written over, unless nothing says it is ours
            uninstall(home, lambda text: "y")
            assert (home / late).exists() == (case != "unknown commit") and not (home / "guides/audits.md").exists(), case
        # pulled, but not installed before the uninstall: a name that is new since then isn't ours to take along
        home = Path(tmp, "pulled")
        install(home)
        record = home / "handbook-installed.txt"
        record.write_text(record.read_text("utf-8").replace(late, ""), "utf-8"), write(home, late, "my own")
        uninstall(home, lambda text: "y")
        assert (home / late).read_text("utf-8") == "my own"
        # a version that is taken back goes again with all it brought, also when the uninstall comes first. Its hook leaves the settings before
        # the file moves: a hook without its file would block every command
        theirs, bad = {"theme": "dark", "hooks": {"Stop": [{"hooks": [{"command": "python mine.py"}]}]}}, json.loads((HERE / "settings.json").read_text("utf-8"))
        bad["hooks"]["PreToolUse"].append({"hooks": [{"type": "command", "command": 'python "$HOME/.claude/hooks/added.py"'}]})
        bad["hooks"]["PreCompact"] = bad["hooks"]["SessionStart"]  # one of ours that stays, on one more event
        bad["permissions"]["deny"].append("Read(//**/added.txt)")
        added = ["hooks/added.py", "rules/added.md"]
        for case in ("installed again", "uninstalled", "installed again, git can't say", "uninstalled, git can't say"):
            home = Path(tmp, case)
            write(home, "settings.json", json.dumps(theirs)), install(home)
            good = json.loads((home / "settings.json").read_text("utf-8"))
            write(book, "settings.json", json.dumps({**bad, "addedKey": True})), write(book, added[0], ""), write(book, added[1], "")
            COPIED.extend(added), git("add", "-A"), git("commit", "-qm", "a bad one"), install(home)
            assert all((home / name).exists() for name in added) and json.loads((home / "settings.json").read_text("utf-8"))["addedKey"]
            del COPIED[-2:]
            git("revert", "--no-edit", "HEAD")
            if "can't say" in case:  # such as a download without git, or another copy than the one installed from. They edited the hook as well
                write(home, "handbook-installed.txt", "\n".join(["0" * 40, *(home / "handbook-installed.txt").read_text("utf-8").split("\n")[1:]]))
                edited = json.loads((home / "settings.json").read_text("utf-8"))
                edited["hooks"]["Stop"].append({"hooks": [{"command": r"py C:\x\.claude\hooks\added.py"}]})
                write(home, "settings.json", json.dumps(edited))
            os.chmod(home / "settings.json", 0o444)
            for action in (install, lambda home: uninstall(home, lambda text: "y")):
                with contextlib.suppress(PermissionError):
                    action(home)
                    raise AssertionError("a settings file that can't be written must stop it")
                assert (home / added[0]).exists(), case
            os.chmod(home / "settings.json", 0o644)
            install(home) if case.startswith("installed again") else uninstall(home, lambda text: "y")
            got = json.loads((home / "settings.json").read_text("utf-8"))
            assert not any((home / name).exists() for name in added) and all(list(home.glob(f"handbook-removed-*/{name}")) for name in added), case
            if "can't say" in case:  # then its deny rule stays, but never a hook without its file
                assert "added.py" not in str(got) and got["hooks"]["Stop"] == theirs["hooks"]["Stop"], (case, got)
                continue
            assert got == (good if case == "installed again" else theirs), (case, got)
# A first install that is cut short isn't recorded as done, so the next one takes our own files for the person's. The uninstall gives back theirs.
with tempfile.TemporaryDirectory() as tmp:
    home, book = Path(tmp, "home"), Path(tmp, "book")
    write(home, "team.md", "my own"), write(home, "settings.json", "{}")
    os.chmod(home / "settings.json", 0o444)
    with other_book(book):
        try:
            install(home)
            raise AssertionError("a settings file that can't be written must stop it")
        except PermissionError:
            assert not (home / "handbook-installed.txt").exists()
        os.chmod(home / "settings.json", 0o644), write(book, "team.md", "a newer one of ours")
        install(home), uninstall(home, lambda text: "y")
    assert (home / "team.md").read_text("utf-8") == "my own"
    # after the uninstall, a file with one of our names is theirs: a second one leaves it, also when an older copy of theirs still waits
    write(home, "guides/audits.md", "made since"), write(home, "before-handbook-2020-01-01/guides/audits.md", "from before")
    uninstall(home, lambda text: "y")
    assert (home / "guides/audits.md").read_text("utf-8") == "made since"
# Their own hooks stay: one without a command, one that starts a file of our name in a project's folder and one that only mentions a file of ours
with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)
    install(home)
    settings = json.loads((home / "settings.json").read_text("utf-8"))
    settings["hooks"]["Stop"] = own = [{"hooks": [{"type": "prompt", "prompt": "x"}, *({"command": command} for command in (
        'python "$CLAUDE_PROJECT_DIR/.claude/hooks/notify.py"', '"$CLAUDE_PROJECT_DIR"/.claude/hooks/notify.py', "python .claude/hooks/notify.py",
        "python ~/.claude/hooks/mine.py ~/.claude/hooks/notify.py", "cat ~/.claude/rules/ui.md", "cat ~/.claude/rules/emails.md", "python ~/.claude/hooks/notify.py.old"))]}]
    write(home, "settings.json", json.dumps(settings)), install(home), uninstall(home, lambda text: "y")
    assert json.loads((home / "settings.json").read_text("utf-8")) == {"hooks": {"Stop": own}}, (home / "settings.json").read_text("utf-8")
# Their own hook that starts a file with one of our names stays, since an uninstall puts that file back
with tempfile.TemporaryDirectory() as tmp:
    home, own = Path(tmp), {"hooks": {"Stop": [{"hooks": [{"command": 'python "$HOME/.claude/hooks/notify.py"'}]}]}}
    write(home, "settings.json", json.dumps(own)), write(home, "hooks/notify.py", "mine")
    install(home), uninstall(home, lambda text: "y")
    assert json.loads((home / "settings.json").read_text("utf-8")) == own and (home / "hooks/notify.py").read_text("utf-8") == "mine"
# A rules folder that is a link into their own dotfiles stays a link, though moving their file aside empties it (rule 30).
with tempfile.TemporaryDirectory() as tmp:
    home, dotfiles = Path(tmp, "home"), Path(tmp, "dotfiles")
    write(dotfiles, "ui.md", "mine"), home.mkdir()
    link = home / "rules"
    if os.name == "nt":  # a junction needs no admin rights, a symlink does
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(dotfiles)], check=True, capture_output=True)
    else:
        link.symlink_to(dotfiles)
    install(home)
    assert link.resolve() == dotfiles.resolve() and (dotfiles / "ui.md").read_bytes() == (HERE / "rules" / "ui.md").read_bytes()
    uninstall(home, lambda text: "y")
    assert link.resolve() == dotfiles.resolve() and (dotfiles / "ui.md").read_text("utf-8") == "mine"
    link.rmdir() if os.name == "nt" else link.unlink()  # the link only, never its target
# A Handbook older than the install record is known by its hooks: its files are ours, so none are kept as the person's own.
with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)
    write(home, "settings.json", (HERE / "settings.json").read_text("utf-8")), write(home, "team.md", "an older Handbook's")
    install(home)
    assert not list(home.glob("before-handbook-*")) and (home / "team.md").read_bytes() == (HERE / "team.md").read_bytes()
    # uninstalled without installing this version first: taken along too, though nothing says which files were ours
    edited = json.loads((home / "settings.json").read_text("utf-8"))
    edited["hooks"]["PreToolUse"][0]["hooks"][0]["command"] = r"py C:\x\.claude\hooks\ask_before_delete.py"  # by hand
    write(home, "settings.json", json.dumps(edited)), (home / "handbook-installed.txt").unlink(), write(home, "team.md", "another older one")
    uninstall(home, lambda text: "y")
    assert "ask_before_delete" not in (home / "settings.json").read_text("utf-8")  # without its file it would block every command
    assert not (home / "team.md").exists() and any(p.read_text("utf-8") == "another older one" for p in home.glob("handbook-removed-*/team.md"))
# With no settings before the Handbook, a later version's install doesn't save ours as theirs. A copy like that from an older install.py counts for nothing.
with tempfile.TemporaryDirectory() as tmp:
    older = {"autoMemoryEnabled": False, "permissions": {"deny": deny[:3]}, "hooks": {"UserPromptSubmit": first["hooks"]["UserPromptSubmit"]}}
    for saved in (False, True):
        home = Path(tmp, str(saved))
        for name in ("settings.json", "settings.before-Handbook.json")[:1 + saved]:
            write(home, name, json.dumps(older))
        install(home), uninstall(home, lambda text: "y")
        assert json.loads((home / "settings.json").read_text("utf-8")) == {}, (saved, (home / "settings.json").read_text("utf-8"))
    install(Path(tmp, "none")), install(Path(tmp, "none"))
    assert not Path(tmp, "none", "settings.before-Handbook.json").exists()
    # a copy that is there already is never written over: only that one can say what was there before the Handbook
    home = Path(tmp, "kept")
    write(home, "settings.json", '{"theme": "now"}'), write(home, "settings.before-Handbook.json", '{"theme": "before"}'), install(home)
    assert (home / "settings.before-Handbook.json").read_text("utf-8") == '{"theme": "before"}'
# A Handbook without git, unpacked inside another repo: that repo's own settings.json is never read as an older one of ours.
with tempfile.TemporaryDirectory() as tmp:
    home, repo = Path(tmp, "home"), Path(tmp, "repo")
    theirs = [{"hooks": [{"type": "command", "command": "python mine.py"}]}]
    write(home, "settings.json", json.dumps({"hooks": {"Stop": theirs}})), write(repo, "settings.json", json.dumps({"hooks": {"Stop": theirs}}))
    for command in (["init", "-q"], ["add", "-A"], ["-c", "user.name=x", "-c", "user.email=x@example.com", "commit", "-qm", "x"]):
        subprocess.run(["git", *command], cwd=repo, check=True, capture_output=True)
    with other_book(repo / "Handbook"):
        install(home), install(home)
    assert json.loads((home / "settings.json").read_text("utf-8"))["hooks"]["Stop"] == theirs
# Hooks switched off, such as while one was broken: each install says so, since nothing asks before a delete until that line goes.
with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)
    assert "disableAllHooks" not in printed(install, home)
    write(home, "settings.json", json.dumps({**first, "disableAllHooks": True}))
    assert '"disableAllHooks"' in printed(install, home)
    write(home, "settings.json", json.dumps({**first, "disableAllHooks": False}))
    assert "disableAllHooks" not in printed(install, home)
# Their own hook in one group with ours stays, with its matcher, through the install, a rerun and the uninstall.
with tempfile.TemporaryDirectory() as tmp:
    home, ours = Path(tmp), json.loads((HERE / "settings.json").read_text("utf-8"))["hooks"]
    theirs = {"type": "command", "command": "python mine.py"}
    shared = copy.deepcopy(ours)
    shared["PreToolUse"][0]["hooks"].append(theirs)
    write(home, "settings.json", json.dumps({"hooks": shared}))
    apart = {"matcher": ours["PreToolUse"][0]["matcher"], "hooks": [theirs]}
    for _ in range(2):
        install(home)
        assert json.loads((home / "settings.json").read_text("utf-8"))["hooks"]["PreToolUse"] == ours["PreToolUse"] + [apart]
    settings = json.loads((home / "settings.json").read_text("utf-8"))
    settings["hooks"]["PreToolUse"] = shared["PreToolUse"]  # they put it back beside ours
    write(home, "settings.json", json.dumps(settings))
    uninstall(home, lambda text: "y")
    assert json.loads((home / "settings.json").read_text("utf-8"))["hooks"] == {"PreToolUse": [apart]}
    # one of ours that they put under another event as well goes too: its file moves away, and a hook without its file can block every message
    by_hand = [{"hooks": [{"command": "(python ~/.claude/hooks/repo_status.py); exit 0"}]}]
    write(home, "settings.json", json.dumps({"hooks": {**ours, "Stop": ours["SessionStart"], "Notification": by_hand}}))
    install(home), uninstall(home, lambda text: "y")
    assert "hooks" not in json.loads((home / "settings.json").read_text("utf-8"))
# A second uninstall finds nothing of ours, so their own .env rule and memory setting stay.
with tempfile.TemporaryDirectory() as tmp:
    home, mine = Path(tmp), {"autoMemoryEnabled": False, "permissions": {"deny": [deny[0]]}}
    write(home, "settings.json", json.dumps(mine))
    install(home)
    for _ in range(2):
        said = printed(uninstall, home, lambda text: "y")
        assert json.loads((home / "settings.json").read_text("utf-8")) == mine
    assert "Nothing of the Handbook is left" in said, said
# Settings with null or nothing where a list belongs: an install and an uninstall leave them as they were.
with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)
    odd = {"hooks": {"Stop": None, "Notification": [None], "SessionEnd": [{"hooks": None}], "PreCompact": [], "SubagentStop": [{"hooks": []}],
                     "UserPromptSubmit": [{"hooks": []}]}}
    write(home, "settings.json", json.dumps(odd))
    install(home), uninstall(home, lambda text: "y")
    assert json.loads((home / "settings.json").read_text("utf-8")) == odd, (home / "settings.json").read_text("utf-8")
    write(home, "settings.json", '{"hooks": null, "permissions": null}')
    install(home)
    assert json.loads((home / "settings.json").read_text("utf-8"))["hooks"] == json.loads((HERE / "settings.json").read_text("utf-8"))["hooks"]
# Windows PowerShell 5.1 writes a byte-order mark: read all the same. A broken settings file stops the install before anything changes.
with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)
    (home / "settings.json").write_text('{"theme": "dark"}', "utf-8-sig"), (home / "CLAUDE.md").write_text(f"{IMPORT}\nMine.\n", "utf-8-sig")
    assert install(home) and json.loads((home / "settings.json").read_text("utf-8"))["theme"] == "dark"
    uninstall(home, lambda text: "y")
    assert (home / "CLAUDE.md").read_text("utf-8-sig") == "Mine.\n" and json.loads((home / "settings.json").read_text("utf-8")) == {"theme": "dark"}
with tempfile.TemporaryDirectory() as tmp:
    for case in ("first install", "a later one"):
        home = Path(tmp, case)
        if case == "a later one":
            install(home)
        write(home, "settings.json", '{"theme": '), write(home, "team.md", "mine")
        before = files_in(home)
        for action in (install, uninstall):
            said = stopped(action, home)
            assert "settings.json" in said and "Nothing was changed" in said and files_in(home) == before, (case, said)
# A Handbook with a broken settings file isn't installed, and neither is one whose delete check doesn't work: it would block every command Claude
# gives, or let every delete through. So the check is tried before anything changes, not only read.
with tempfile.TemporaryDirectory() as tmp:
    home, book = Path(tmp, "home"), Path(tmp, "book")
    install(home)
    before = files_in(home)
    with other_book(book):
        check_hooks()
        (book / "team.md").write_text("newer", "utf-8"), (book / "settings.json").write_text("<<<<<<< HEAD\n", "utf-8")
        said = stopped(install, home)
        assert "settings.json" in said and "Nothing was changed" in said and files_in(home) == before, said
        hook, shared, status = "hooks/ask_before_delete.py", "hooks/notify.py", "hooks/repo_status.py"
        for name, old, new in ((shared, '"""Shared', '<<<<<<< HEAD\n"""Shared'), (status, "def pushed():", "def pushed(:"),  # an unfinished merge
                               (hook, "import notify\n", "import notfy\n"), (shared, "def hook_input", "def hook_inputs"),  # a wrong name, a lost helper
                               (hook, "WINDOWS = {", "WINDOW = {"), (hook, "DOTNET = re.compile(r\"", "DOTNET = re.compile(r\"("),  # a lost constant, a broken pattern
                               (hook, 'DELETE = {"rm", ', "DELETE = {"), (hook, "    if found:\n        print", "    if not found:\n        print"),  # it lets a delete through
                               (hook, "    if depth > 5 or", "    if depth >= 0 or")):  # it asks about every command
            good = (book / name).read_text("utf-8")
            assert good.count(old) == 1, (name, old)
            write(book, name, good.replace(old, new))
            said = stopped(check_hooks)
            assert "hooks" in said and "Nothing was changed" in said, (new, said)
            write(book, name, good)
# The Handbook's folder moved: its old import line is named, so it doesn't stay behind unnoticed. Another import that works is not.
with tempfile.TemporaryDirectory() as tmp:
    home, old = Path(tmp), "@C:/Gone/Hand\\ book/CLAUDE.md"
    write(home, "other/CLAUDE.md", "mine"), write(home, "CLAUDE.md", f"@{(home / 'other' / 'CLAUDE.md').as_posix()}\n{old}\nMine.\n")
    said = printed(install, home)
    assert IMPORT in said and old in said and "other/CLAUDE.md" not in said, said
    write(home, "CLAUDE.md", f"{IMPORT}\n{old}\nMine.\n")
    assert old in printed(install, home) and old in printed(uninstall, home, lambda text: "y")
    assert (home / "CLAUDE.md").read_text("utf-8") == f"{old}\nMine.\n"  # theirs to take out
# What must be there first is checked before anything changes: Git, and the command python the hooks start with.
assert not_ready(lambda name: {"git": "git", "python": sys.executable}[name]) is None
assert "Git" in not_ready(lambda name: None if name == "git" else sys.executable)
assert "python" in not_ready(lambda name: "git" if name == "git" else None)
with tempfile.TemporaryDirectory() as tmp:
    old = Path(tmp, "python.cmd" if os.name == "nt" else "python")
    old.write_text("@echo Python 3.9.13\n" if os.name == "nt" else "#!/bin/sh\necho Python 3.9.13\n", "utf-8")
    old.chmod(0o755)
    assert "Python 3.9.13" in not_ready(lambda name: str(old)) and "3.11" in not_ready(lambda name: str(old))
# The whole script, for someone who already has a personal file: the line to add and steps 6 to 9 the first time, only what is needed after.
# This PATH has no PowerShell, so no test pop-up shows.
with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp, "home")
    write(home, "CLAUDE.md", "My own rules.\n")
    path = os.pathsep.join(str(Path(shutil.which(name)).parent) for name in ("git", "python"))

    def run(*flags, book=HERE, path=path):
        done = subprocess.run([sys.executable, str(book / "install.py"), "--home", str(home), *flags], capture_output=True, text=True, encoding="utf-8",
                              stdin=subprocess.DEVNULL, env={**os.environ, "PATH": path, "GIT_CONFIG_GLOBAL": str(Path(tmp, "gitconfig")),
                                   "USERPROFILE": tmp, "HOME": tmp})
        return done.returncode, done.stdout + done.stderr
    # what is missing or broken stops it before anything changes, git's own settings included
    with other_book(Path(tmp, "book")):
        write(Path(tmp, "book"), "hooks/notify.py", "")
    for code, said in (run(path=str(Path(shutil.which("git")).parent)), run(book=Path(tmp, "book"))):
        assert code == 1 and "Nothing was changed" in said and "Traceback" not in said, said
        assert list(files_in(home)) == ["CLAUDE.md"] and not Path(tmp, "gitconfig").exists(), said
    code, said = run()
    assert "prune = true" in Path(tmp, "gitconfig").read_text("utf-8")
    assert code == 1 and IMPORT in said and "step 6" in said and "step 9" in said, said
    # nobody there to answer is a no: nothing is installed and each command is listed once
    assert "Traceback" not in said and all(said.count(command) == 1 for command in ADD_PLUGINS.values()), said
    assert (home / "CLAUDE.md").read_text("utf-8") == "My own rules.\n"
    write(home, "CLAUDE.md", f"{IMPORT}\nMy own rules.\n")
    code, said = run()
    assert code == 0 and "step 6" not in said and "Handbook installed" in said, said
    if os.name == "nt":  # a later run still offers what is missing, and a no never makes it a failed install
        assert all(command in said for command in (ADD_CLI, *ADD_PLUGINS.values())), said
    before = files_in(home)
    code, said = run("--uninstall")  # nobody there to answer, such as when Claude runs it: that is a no
    assert code == 1 and "Nothing changed" in said and "Traceback" not in said and files_in(home) == before, said
# The README steps install.py can't do, each named with its step number, in order.
steps = next_steps()
for words in ("step 6", "Me:", "step 7", "the Superpowers and UI/UX Pro Max plugins", "step 8", "Google Drive", "step 9", "/auto-mode-setup"):
    assert words in steps, words
assert steps.index("step 6") < steps.index("step 7") < steps.index("step 8") < steps.index("step 9")
assert ADD_CLI in steps and all(command in steps for command in ADD_PLUGINS.values()), steps
assert "step 7" not in next_steps([]) and "step 6" in next_steps([]) and "step 8" in next_steps([])  # nothing is missing
only = next_steps([ADD_PLUGINS["superpowers"]])
assert "add or update" in only  # a declined update is listed there too
assert ADD_PLUGINS["superpowers"] in only and ADD_CLI not in only and ADD_PLUGINS["ui-ux-pro-max"] not in only, only
# Here: README.md and public/README.md. In the public copy the public one is README.md and there is no public/ folder.
readmes = [p.read_text("utf-8") for p in (HERE / "README.md", HERE / "public" / "README.md") if p.exists()]
for n, title in ((6, "Fill In Your Personal File"), (7, "Add the Plugins"), (8, "Connect Google Drive"), (9, "Set Up Auto Mode")):
    assert all(f"### {n}. {title}" in text for text in readmes), title  # the numbers it prints still match both READMEs
assert all(command in text for text in readmes for command in (ADD_CLI, *ADD_PLUGINS.values()))  # and so do the commands


# The offers of the Claude CLI and the plugins. A stand-in laptop plays Claude Code and PowerShell, so nothing is downloaded or installed here.
class Laptop:
    def __init__(self, home, cli=True, plugins=(), fails=(), signature="Valid", on_path=True, listed=None, newest="7.1.0"):
        self.home, self.plugins, self.fails, self.signature, self.on_path, self.listed = home, list(plugins), fails, signature, on_path, listed
        self.newest, self.refreshed = newest, []
        self.ran, self.asked, self.cli = [], [], home / ".local" / "bin" / "claude.exe"
        if cli:
            write(home, ".local/bin/claude.exe", "")

    def which(self, name):
        return name if name == "powershell" else str(self.cli) if self.on_path and self.cli.exists() else None

    def run(self, command, **options):
        done = types.SimpleNamespace(returncode=0, stdout="", stderr="")
        if command[0] == "powershell":  # PowerShell 7's module folders break Windows PowerShell
            assert "PSMODULEPATH" not in {name.upper() for name in options["env"]}, command
            if "powershell" in self.fails:
                raise FileNotFoundError("powershell")
        if "Get-AuthenticodeSignature" in command[-1]:
            assert options["env"]["CLAUDE_EXE"] == str(self.cli)
            done.stdout = self.signature + "\nCN=\"Anthropic, PBC\", O=\"Anthropic, PBC\", C=US\n"
        elif command[1:3] == ["plugin", "list"]:
            rows = [{"id": name, "scope": scope, "version": (more or ["7.1.0"])[0], "enabled": "off" not in more} for name, scope, *more in self.plugins]
            done.stdout = json.dumps(rows) if self.listed is None else self.listed
        elif command[1:4] == ["plugin", "marketplace", "update"]:
            self.refreshed.append(command[4])
            if "slow" in self.fails:
                raise subprocess.TimeoutExpired(command, 60)
            done.returncode = int("refresh" in self.fails)
            write(self.home, f"lists/{command[4]}/.claude-plugin/marketplace.json",
                  self.newest if str(self.newest).startswith("[[") else json.dumps(
                      {"plugins": [{"name": "other", "version": "99.0"}, *({"name": name, "version": self.newest} for name in ADD_PLUGINS)]}))
        elif command[1:4] == ["plugin", "marketplace", "list"]:
            done.stdout = json.dumps([{"name": name, "installLocation": str(self.home / "lists" / name)} for name in ("other", *self.refreshed)])
        elif command[1:3] == ["plugin", "update"]:
            assert command[4:] == ["--scope", "user"] and f"  claude {' '.join(command[1:])}\n" in self.asked[-1], command
            self.ran.append(f"update {command[3]}")
            done.returncode = int("update" in self.fails)
        else:
            name = "cli" if command[-1] == ADD_CLI else command[3]
            assert name == "cli" or command == [str(self.cli), *ADD_PLUGINS[name].split()[1:]], command
            self.ran.append(name)
            done.returncode = int(name in self.fails)
            if name == "cli" and not done.returncode:
                write(self.home, ".local/bin/claude.exe", "")
        return done

    def offer(self, answer="y"):
        """What is left to do by hand and what was printed."""
        def ask(text):
            self.asked.append(text)
            if answer in (EOFError, KeyboardInterrupt):
                raise answer
            return answer
        with contextlib.redirect_stdout(io.StringIO()) as out:
            left = add_tools(ask, self.which, self.run, self.home)
        return left, out.getvalue()


BOTH = [("superpowers@synced", "synced"), ("ui-ux-pro-max@ui-ux-pro-max-skill", "user")]
SP, UX = ADD_PLUGINS.values()
for case, laptop, answer, ran, asked, left in (
        ("all there, also when synced from a Claude account", dict(plugins=BOTH), "y", [], 0, []),
        ("one is missing", dict(plugins=BOTH[:1]), "y", ["ui-ux-pro-max"], 1, []),
        ("one that only another project has doesn't count", dict(plugins=[BOTH[0], ("ui-ux-pro-max@x", "project")]), "y", ["ui-ux-pro-max"], 1, []),
        ("a similar name doesn't count", dict(plugins=[BOTH[1], ("superpowers-lab@x", "user")]), "y", ["superpowers"], 1, []),
        ("everything is missing", dict(cli=False), "y", ["cli", "superpowers", "ui-ux-pro-max"], 3, []),
        ("a no", dict(), "n", [], 2, [SP, UX]),
        ("only Enter is a no", dict(), "", [], 2, [SP, UX]),
        ("nobody is there", dict(), EOFError, [], 2, [SP, UX]),
        ("Ctrl+C is a no", dict(), KeyboardInterrupt, [], 2, [SP, UX]),
        ("anything unclear is a no", dict(), "maybe", [], 2, [SP, UX]),
        ("PowerShell is missing", dict(cli=False, fails=("powershell",)), "y", [], 1, [ADD_CLI, SP, UX]),
        ("a rerun doesn't start one that isn't signed either", dict(signature="HashMismatch"), "y", [], 0, [ADD_CLI, SP, UX]),
        ("no CLI and a no: the plugins need it, so they aren't asked about", dict(cli=False), "n", [], 1, [ADD_CLI, SP, UX]),
        ("the CLI fails", dict(cli=False, fails=("cli",)), "y", ["cli"], 1, [ADD_CLI, SP, UX]),
        ("a plugin fails: the other is still offered", dict(fails=("superpowers",)), "y", ["superpowers", "ui-ux-pro-max"], 2, [SP]),
        ("not signed by Anthropic: it is never started", dict(cli=False, signature="HashMismatch"), "y", ["cli"], 1, [ADD_CLI, SP, UX]),
        ("the list can't be read: nothing is guessed", dict(listed="Error"), "y", [], 0, [SP, UX]),
        ("the list has another shape", dict(listed='{"plugins": 1}'), "y", [], 0, [SP, UX]),
        ("a plugin without a name", dict(listed='[{"id": 5}]'), "y", [], 0, [SP, UX])):
    with tempfile.TemporaryDirectory() as tmp:
        pc = Laptop(Path(tmp), **laptop)
        got, said = pc.offer(answer)
        assert (pc.ran, len(pc.asked), got) == (ran, asked, left), (case, pc.ran, pc.asked, got)
        if laptop.get("signature"):
            assert "can't confirm that Anthropic signed" in said and str(pc.cli) in said, said
        for text in [text for text in pc.asked if "Update it" not in text]:  # each question shows the exact command that a yes runs, and no other
            name = next((name for name in ADD_PLUGINS if f"The plugin {name} " in text), "cli")
            assert [c for c in (ADD_CLI, SP, UX) if c in text] == [ADD_PLUGINS.get(name, ADD_CLI)] and "[y/N]" in text, text
# A plugin from its maker's list doesn't update itself, so a newer version is offered. Every other copy is left alone.
MADE, UI = "superpowers@superpowers-marketplace", "ui-ux-pro-max@ui-ux-pro-max-skill"
UP = f"claude plugin update {MADE} --scope user"
for case, plugins, laptop, answer, ran, asked, left in (
        ("a newer one", [(MADE, "user", "7.0.2")], {}, "y", [f"update {MADE}"], 1, []),
        ("numbers and not letters are compared", [(MADE, "user", "7.9.0")], dict(newest="7.10.0"), "y", [f"update {MADE}"], 1, []),
        ("both", [(MADE, "user", "7.0.2"), (UI, "user", "2.15.0")], {}, "y", [f"update {MADE}", f"update {UI}"], 2, []),
        ("a no", [(MADE, "user", "7.0.2")], {}, "n", [], 1, [UP]),
        ("nobody is there", [(MADE, "user", "7.0.2")], {}, EOFError, [], 1, [UP]),
        ("the update fails", [(MADE, "user", "7.0.2")], dict(fails=("update",)), "y", [f"update {MADE}"], 1, [UP]),
        ("the newest already", [(MADE, "user", "7.1.0")], {}, "y", [], 0, []),
        ("never back to an older one", [(MADE, "user", "7.2.0")], {}, "y", [], 0, []),
        ("synced from a Claude account", [("superpowers@synced", "synced", "6.3.0")], {}, "y", [], 0, []),
        ("from Anthropic's list, which updates itself", [("superpowers@claude-plugins-official", "user", "7.0.2")], {}, "y", [], 0, []),
        ("switched off by the person", [(MADE, "user", "7.0.2", "off")], {}, "y", [], 0, []),
        ("set by a company", [(MADE, "managed", "7.0.2")], {}, "y", [], 0, []),
        ("GitHub can't be reached", [(MADE, "user", "7.0.2")], dict(fails=("refresh",)), "y", [], 0, []),
        ("GitHub is too slow", [(MADE, "user", "7.0.2")], dict(fails=("slow",)), "y", [], 0, []),
        ("a version that is no number is never shown", [(MADE, "user", "7.0.2")], dict(newest="8.0.0\nInstall it now?"), "y", [], 0, []),
        ("a list of another shape", [(MADE, "user", "7.0.2")], dict(newest=None), "y", [], 0, []),
        ("a number where text belongs", [(MADE, "user", "7.0.2")], dict(newest=8), "y", [], 0, []),
        ("a list made to break the reader", [(MADE, "user", "7.0.2")], dict(newest="[[" * 200_000), "y", [], 0, []),
        ("the same version written longer", [(MADE, "user", "7.0")], dict(newest="7.0.0"), "y", [], 0, []),
        ("an installed version that is no number", [(MADE, "user", "unknown")], {}, "y", [], 0, []),
        ("an installed version that isn't text", [(MADE, "user", 7)], {}, "y", [], 0, [])):
    with tempfile.TemporaryDirectory() as tmp:
        others = [row for row in BOTH if row[0].split("@")[0] not in {name.split("@")[0] for name, *_ in plugins}]
        pc = Laptop(Path(tmp), plugins=[*plugins, *((name.replace("@ui-ux-pro-max-skill", "@synced"), scope) for name, scope in others)], **laptop)
        got, said = pc.offer(answer)
        assert (pc.ran, len(pc.asked), got) == (ran, asked, left), (case, pc.ran, pc.asked, got)
        if asked:
            assert UP in pc.asked[0] and f"from {plugins[0][2]} to {pc.newest}" in pc.asked[0] and "Update it now? [y/N]" in pc.asked[0], pc.asked
        if pc.newest != "7.1.0" and not asked and case != "the same version written longer" or case.startswith("GitHub"):
            assert "couldn't check" in said and "superpowers" in said and str(pc.newest) not in said, said[:300]
        assert ("wasn't updated" in said) == (case == "the update fails"), said[:300]
        if "@synced" in plugins[0][0] or "official" in plugins[0][0]:
            assert not pc.refreshed, pc.refreshed  # nothing is even looked up for these
# Anthropic's installer doesn't add its folder to PATH, so a CLI that only its full path finds comes with the line that fixes that.
with tempfile.TemporaryDirectory() as tmp:
    assert "SetEnvironmentVariable" in Laptop(Path(tmp), plugins=BOTH, on_path=False).offer()[1]
    assert Laptop(Path(tmp), plugins=BOTH).offer()[1] == ""
# The real signature check, on a file nobody signed and on Python, which somebody else did.
if os.name == "nt":
    assert not signed_by_anthropic(HERE / "install.py") and not signed_by_anthropic(Path(sys.executable))
# Rule 71: the test pop-up. A stand-in catches it, so running the tests never shows one.
sent = []
sys.modules["notify"] = types.SimpleNamespace(popup=lambda *args: sent.append(args))
assert "Did you see it?" in popup_help(True) and "Do not disturb" in popup_help(True) and len(sent) == 2, sent
assert "--test-popup" in popup_help(False) and len(sent) == 2
print("ok")
