"""Claude Code hook: tells a session what is really in git and on GitHub, each time the user sends it a message (rule 11), and reminds it to check the chat name (rule 6a).
Pops up a short status on Windows at a chat's first message and whenever it changes. Runs for every project, from user settings.
Reads only. Standard library only, so it also runs in a worktree with no .venv. It never blocks a message: anything it
cannot find out is reported as unknown."""
import json
import os
import tempfile
from pathlib import Path

import notify

ROOT = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path.cwd())
# shortcut: one tiny file per chat, never cleaned up; sweep old ones if the folder ever grows large.
STATE = Path(tempfile.gettempdir()) / "claude-repo-status"


def pushed():
    if notify.run(ROOT, "git", "rev-parse", "--abbrev-ref", "@{u}") is None:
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
    if notify.run(ROOT, "git", "remote", "get-url", "origin") is None:
        return commit
    return commit + {None: " (GitHub unknown)", True: " (behind GitHub, pull first)", False: ""}[notify.behind(ROOT, name)]


def prs(branch):
    """The five newest PRs by number, then a line with every open one, so an old one or Dependabot's stands out."""
    # shortcut: one call for the newest 100; an open PR older than that is missed. Ask for open ones separately if it happens.
    listed = notify.run(ROOT, "gh", "pr", "list", "--state", "all", "--limit", "100", "--json", "number,state,isDraft,headRefName,title,author", timeout=5)
    if listed is None:
        return "PRs unknown"
    listed = json.loads(listed)
    words = [f"#{p['number']} {'draft' if p['isDraft'] else p['state'].lower()}" + (" (this branch)" if p["headRefName"] == branch else "")
             for p in listed[:5]]
    still_open = ", ".join(open_pr(p) for p in listed if p["state"] == "OPEN")
    return "PRs: " + (", ".join(words) or "none") + (f"\nOpen PRs: {still_open}" if still_open else "")


def open_pr(p):
    title = " ".join(p["title"].split())  # someone else's text: kept to one short line
    title = title[:80] + "…" if len(title) > 80 else title
    by_dependabot = (p["author"] or {}).get("login") == "app/dependabot"
    return f'#{p["number"]} "{title}"' + (" (draft)" if p["isDraft"] else "") + (" (Dependabot: tell the user once)" if by_dependabot else "")


def short_status(branch, push_state, uncommitted):
    """The pop-up's status: the branch keeps its spelling, the rest is Title Case."""
    return f"{branch}: {push_state.title()}, {uncommitted} Uncommitted"


def changed(state, session, line):
    """True at a chat's first message and whenever its short status differs from the last one shown."""
    state.mkdir(parents=True, exist_ok=True)
    seen = state / f"{session}.txt"
    if seen.exists() and seen.read_text("utf-8") == line:
        return False
    seen.write_text(line, "utf-8")
    return True


def main():
    given = notify.hook_input()
    print("Chat name: check it against rule 6a and rename the chat if the task changed.")
    def git(*args):
        return notify.run(ROOT, "git", *args)

    branch = git("branch", "--show-current")
    if not branch and git("rev-parse", "--git-dir") is None:
        return  # not a git project: nothing to report
    if not branch:
        branch = "detached HEAD"
    dirty = git("status", "--porcelain")
    uncommitted = len(dirty.splitlines()) if dirty else 0
    push_state = pushed()
    line = (f"Repo now: {branch} ({push_state}) | last: {git('log', '-1', '--format=%h %s') or 'unknown'} "
            f"| {uncommitted} uncommitted | main: {main_now()} | {prs(branch)}")
    print(line)
    try:
        status = short_status(branch, push_state, uncommitted)
        if changed(STATE, given.get("session_id", "unknown"), status):
            notify.popup(notify.chat_name(given.get("transcript_path"), ROOT, given.get("prompt")), status)
    except OSError:
        pass  # the status line still reaches the chat


if __name__ == "__main__":
    main()
