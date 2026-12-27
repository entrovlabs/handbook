"""Claude Code hook: tells a session what is really in git and on GitHub, each time the user sends it a message (rule 11), and reminds it to check the chat name (rule 6a).
Pops up a short status on Windows at a chat's first message and whenever it changes. Runs for every project, from user settings.
Reads only. Standard library only, so it also runs in a worktree with no .venv. It never blocks a message: anything it
cannot find out is reported as unknown."""
import json
import os
import re
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import notify

ROOT = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path.cwd())
# shortcut: one tiny file per chat, never cleaned up; sweep old ones if the folder ever grows large.
STATE = Path(tempfile.gettempdir()) / "claude-repo-status"


def workplace(cwd):
    """(the project's worktree that holds the chat's folder, else the project itself; whether that is where the chat works). It never goes into
    another repo, such as an unpacked download: the settings that one brings along can make git start a program."""
    ours, here, inside = notify.run(ROOT, "git", "rev-parse", "--path-format=absolute", "--git-common-dir"), Path(cwd).resolve(), True
    for folder in (here, *here.parents) if ours else ():
        named = ".git"
        if (folder / named).is_file():  # a linked worktree's: it names a folder in the project's own .git
            named = (folder / named).read_text("utf-8", errors="replace").replace("\0", "").removeprefix("gitdir:").strip()
        elif not (folder / named).exists():
            continue
        # a path on another computer is not looked at: that alone would connect to it, and can hand over the person's sign-in
        used = None if re.match(r"[\\/]{2}", named) else (folder / named).resolve()
        if used and used.is_dir() and (used == Path(ours).resolve() or used.parent == Path(ours).resolve() / "worktrees"):
            return folder, inside
        inside = False
    return ROOT, here == ROOT.resolve()


def pushed():
    if notify.run(ROOT, "git", "rev-parse", "--abbrev-ref", "@{u}", late="") is None:
        return "not pushed"
    ahead = notify.run(ROOT, "git", "rev-list", "--count", "@{u}..HEAD")
    if ahead is None:
        return "push unknown"
    return f"{ahead} unpushed" if ahead != "0" else "pushed"


def main_now():
    """The laptop's main commit, and whether GitHub has a newer one."""
    for name in ("main", "master"):
        commit = notify.run(ROOT, "git", "log", "-1", "--format=%h", name, "--")
        if commit:
            break
    else:
        return "unknown"
    if notify.run(ROOT, "git", "remote", "get-url", "origin", late="") is None:
        return commit
    return commit + {None: " (GitHub unknown)", True: " (behind GitHub, pull first)", False: ""}[notify.behind(ROOT, name)]


def prs(branch):
    """The five newest PRs by number, then a line with every open one, so an old one or Dependabot's stands out."""
    # shortcut: one call for the newest 100; an open PR older than that is missed. Ask for open ones separately if it happens.
    repo = notify.github_repo(ROOT)
    listed = notify.run(ROOT, "gh", "pr", "list", *(["--repo", repo] if repo else []), "--state", "all", "--limit", "100",
                        "--json", "number,state,isDraft,headRefName,title,author,isCrossRepository", timeout=5)
    if listed is None:
        return "PRs unknown"
    listed = json.loads(listed)
    words = [f"#{p['number']} {'draft' if p['isDraft'] else p['state'].lower()}" + (" (this branch)" if p["headRefName"] == branch and not p["isCrossRepository"] else "")
             for p in listed[:5]]
    still_open = ", ".join(open_pr(p) for p in listed if p["state"] == "OPEN")
    return "PRs: " + (", ".join(words) or "none") + (f"\nOpen PRs: {still_open}" if still_open else "")


def open_pr(p):
    if p["isCrossRepository"]:  # anyone can open one on a public repo, and Claude reads this line as a hook's own words
        return f"#{p['number']} (from outside this repo, title left out)"
    title = notify.one_line(p["title"])
    by_dependabot = (p["author"] or {}).get("login") == "app/dependabot"
    return f'#{p["number"]} "{title}"' + (" (draft)" if p["isDraft"] else "") + (" (Dependabot: tell the user once)" if by_dependabot else "")


def short_status(branch, push_state, uncommitted):
    """The pop-up's status: the branch keeps its spelling, the rest is Title Case."""
    return f"{branch}: {push_state.title()}, {uncommitted} Uncommitted"


def name_note(name):
    """The chat's name beside the reminder of rule 6a, since a name that isn't in sight is not compared with the task."""
    if not name:
        return "Chat name: none yet. Set one as rule 6a says."
    name = notify.one_line(name)
    if not re.match(r"[A-Z0-9][^:]*: \S", name):
        return f'Chat name: "{name}" doesn\'t fit rule 6a. Rename the chat in this reply.'
    return f'Chat name: "{name}". Rename the chat if the task changed (rule 6a).'


def changed(state, session, line):
    """True at a chat's first message and whenever its short status differs from the last one shown."""
    state.mkdir(parents=True, exist_ok=True)
    seen = state / f"{session}.txt"
    if seen.exists() and seen.read_text("utf-8", errors="replace") == line:
        return False
    seen.write_text(line, "utf-8")
    return True


def main():
    global ROOT
    given, project = notify.hook_input(), ROOT
    ROOT, inside = workplace(given.get("cwd") or ROOT)  # CLAUDE_PROJECT_DIR stays at the main folder when the chat works in a worktree
    print(name_note(given.get("session_title") or notify.title(given.get("transcript_path"))))  # older versions don't send the name

    def git(*args):
        return notify.run(ROOT, "git", *args)

    branch = git("branch", "--show-current")
    if branch is None:  # not a git project: nothing to report. Or git can't read it, or not in time
        if any((folder / ".git").exists() for folder in (ROOT, *ROOT.parents)):
            print("Repo now: unknown, since git gives no answer here. Look yourself before you act on it (rule 11).")
        return
    # its name and the last commit's words can be a stranger's, such as after gh pr checkout, and Claude reads this line as a hook's own words
    shown = re.sub(r"[^\w./+#@=-]", "?", branch or "")[:80] or "detached HEAD"
    # dirty: a download that was added with git add counts as a submodule, and git would start the program its settings name to look inside
    dirty = git("status", "--porcelain", "--ignore-submodules=dirty")
    uncommitted = "unknown" if dirty is None else len(dirty.splitlines())
    push_state, last = pushed(), git("log", "-1", "--format=%h") or "unknown"  # before GitHub, which can use up the time
    with ThreadPoolExecutor() as pool:  # both ask GitHub, so side by side
        main_commit, listed = pool.submit(main_now), pool.submit(prs, branch)
    where = "" if inside else " (this project, not the folder this chat works in)"
    print(f"Repo now{where}: {shown} ({push_state}) | last: {last} "
          f"| {uncommitted} uncommitted | main: {main_commit.result()} | {listed.result()}")
    try:
        status = short_status(shown, push_state, uncommitted)
        if changed(STATE, given.get("session_id", "unknown"), status):
            notify.popup(notify.chat_name(given.get("transcript_path"), project, given.get("prompt")), status)
    except OSError:
        pass  # the status line still reaches the chat


if __name__ == "__main__":
    main()
