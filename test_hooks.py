"""Run: python test_hooks.py (no pytest needed). Covers the shared pop-up helper and the status hook's pop-ups."""
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HOOKS = Path(__file__).parent / "hooks"
sys.path.insert(0, str(HOOKS))  # as when Claude Code runs a hook: its own folder comes first


def load(name):
    spec = importlib.util.spec_from_file_location(name, HOOKS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


notify, rs = load("notify"), load("repo_status")

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    project = tmp / "MyApp"
    transcript = tmp / "chat.jsonl"

    # no transcript yet, or no name yet: the project and the start of the message
    assert notify.chat_name(None, project, "read the roadmap, continue") == 'MyApp: "read the roadmap, continue"'
    long = notify.chat_name(transcript, project, "x" * 100)
    assert long.startswith('MyApp: "xxx') and long.endswith('…"') and len(long) < 60, long
    assert notify.chat_name(transcript, project, "") == "MyApp"

    # named, then renamed: the latest name wins
    lines = [{"type": "user", "message": "custom-title in a message is not a title"},
             {"type": "custom-title", "customTitle": "Session overview", "sessionId": "s"},
             {"type": "assistant"},
             {"type": "custom-title", "customTitle": "Admin: Handbook Load Check", "sessionId": "s"}]
    transcript.write_text("\n".join(json.dumps(line) for line in lines) + "\n", "utf-8")
    assert notify.chat_name(transcript, project, "hi") == "Admin: Handbook Load Check"

    # a broken line doesn't stop it
    transcript.write_text(transcript.read_text("utf-8") + '{"type":"custom-title", broken\n', "utf-8")
    assert notify.chat_name(transcript, project, "hi") == "Admin: Handbook Load Check"

    # what Windows last said about these pop-ups: only a clear "blocked" counts
    notify.REPORT = tmp / "setting.txt"
    assert notify.blocked() is None
    for said, why in (("Enabled", None), ("", None), ("DisabledForApplication", "turned off for Windows PowerShell"),
                      ("DisabledForUser", "turned off for every app"), ("DisabledByGroupPolicy", "turned off by this laptop's administrator")):
        notify.REPORT.write_text(said, "utf-8")
        assert notify.blocked() == why, said

    # the short status shown in the pop-up: branch names keep their spelling, the rest is Title Case
    assert rs.short_status("main", "pushed", 0) == "main: Pushed, 0 Uncommitted"
    assert rs.short_status("feat/popup-chat-names", "not pushed", 9) == "feat/popup-chat-names: Not Pushed, 9 Uncommitted"
    assert rs.short_status("main", "2 unpushed", 1) == "main: 2 Unpushed, 1 Uncommitted"

    # status pop-ups: the first message of a chat, then only when the short status changes
    state = tmp / "state"
    assert rs.changed(state, "s1", "main: Pushed, 0 Uncommitted")
    assert not rs.changed(state, "s1", "main: Pushed, 0 Uncommitted")
    assert rs.changed(state, "s1", "main: Pushed, 1 Uncommitted")
    assert not rs.changed(state, "s1", "main: Pushed, 1 Uncommitted")
    assert rs.changed(state, "s2", "main: Pushed, 1 Uncommitted")  # each chat keeps its own

    # hook input arrives as UTF-8, though Windows Python reads pipes as cp1252; bad input gives {}
    def hook_input(raw):
        done = subprocess.run([sys.executable, "-c", "import notify; print(ascii(notify.hook_input()))"],
                              cwd=HOOKS, input=raw, capture_output=True)
        return done.stdout.decode().strip()
    assert hook_input('{"prompt": "café Łódź"}'.encode()) == ascii({"prompt": "café Łódź"})
    assert hook_input(b"not json") == "{}"

    # the status hook in a repo with no main, no upstream and no GitHub: says so, never "None"
    repo = tmp / "Repo"
    repo.mkdir()
    for args in (["init", "-q", "-b", "trunk"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "first"]):
        subprocess.run(["git", *args], cwd=repo, check=True)
    rs.ROOT, rs.STATE = repo, tmp / "rs-state"
    shown = []
    rs.notify.popup = lambda *args: shown.append(args)
    sys.stdin = io.TextIOWrapper(io.BytesIO(b'{"session_id": "t", "prompt": "hi"}'))
    sys.stdout = captured = io.TextIOWrapper(io.BytesIO())
    try:
        rs.main()
        captured.flush()
        line = captured.buffer.getvalue().decode()
    finally:
        sys.stdout, sys.stdin = sys.__stdout__, sys.__stdin__
    assert "trunk (not pushed)" in line and "main: unknown" in line and "PRs unknown" in line and "None" not in line, line
    # the status pop-up: the chat name as the title, then the short status, and no solution line
    assert shown == [('Repo: "hi"', "trunk: Not Pushed, 0 Uncommitted")], shown

    # PRs: the five newest by number, then every open one by title, with Dependabot's named
    def pr(number, state="MERGED", title="feat: x", login="someone", draft=False):
        return {"number": number, "state": state, "isDraft": draft, "headRefName": f"b{number}", "title": title, "author": {"login": login}}
    merged = [pr(n) for n in range(9, 3, -1)]
    real_run = rs.notify.run
    def answer(listed):
        rs.notify.run = lambda folder, *command, **kw: None if listed is None else json.dumps(listed)
        return rs.prs("b9")
    newest = "PRs: #9 merged (this branch), #8 merged, #7 merged, #6 merged, #5 merged"
    assert answer(merged) == newest  # nothing open: one line, as before
    old_open = merged + [pr(2, "OPEN", "chore(deps): Bump ws from 8.22.0 to 8.23.0", "app/dependabot"), pr(1, "OPEN", "Practice mode", draft=True)]
    assert answer(old_open) == newest + ('\nOpen PRs: #2 "chore(deps): Bump ws from 8.22.0 to 8.23.0" (Dependabot: tell the user once), '
                                         '#1 "Practice mode" (draft)'), answer(old_open)
    # a title is someone else's text: one line, cut short
    long = answer([pr(3, "OPEN", "a\nb " + "x" * 200)]).splitlines()
    assert len(long) == 2 and '#3 "a b xxx' in long[1] and len(long[1]) < 110 and long[1].endswith('…"'), long
    assert answer([pr(4, "OPEN") | {"author": None}]).endswith('#4 "feat: x"')  # a deleted account
    assert answer([]) == "PRs: none" and answer(None) == "PRs unknown"
    rs.notify.run = real_run

    # main against GitHub's, in a real repo: only the answer from GitHub is made up
    def commit(words):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", words], cwd=repo, check=True)
        return real_run(repo, "git", "rev-parse", "HEAD")
    def github_says(answer):
        rs.notify.run = lambda folder, *command, **kw: answer if command[0] == "gh" else real_run(folder, *command, **kw)
        return rs.main_now()
    assert github_says("0" * 40) == "unknown"  # no main or master here
    subprocess.run(["git", "switch", "-q", "-c", "master"], cwd=repo, check=True)
    first, second = real_run(repo, "git", "rev-parse", "HEAD"), commit("second")
    short = real_run(repo, "git", "log", "-1", "--format=%h")
    assert github_says(None) == short  # no remote: nothing to compare with
    subprocess.run(["git", "remote", "add", "origin", "https://github.com/someone/repo.git"], cwd=repo, check=True)
    assert github_says(second) == short and github_says(first) == short  # level, or ahead of GitHub
    assert github_says("0" * 40) == f"{short} (behind GitHub, pull first)"  # a commit this laptop doesn't have
    subprocess.run(["git", "reset", "-q", "--hard", first], cwd=repo, check=True)
    assert github_says(second).endswith("(behind GitHub, pull first)")  # fetched but not pulled
    assert github_says(None).endswith("(GitHub unknown)") and github_says("").endswith("(GitHub unknown)")  # offline, or no such branch there
    rs.notify.run = real_run

    # an upstream exists but counting unpushed commits fails
    rs.notify.run = lambda folder, *command, **kw: "origin/trunk" if "rev-parse" in command else None
    assert rs.pushed() == "push unknown"

print("ok")
