"""Shared by the hooks: reading their input, running a command, and Windows pop-ups titled with the chat they are about,
then the issue, then its solution. Standard library only."""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

# Otherwise Windows starts a git.exe, gh.exe or powershell.exe lying in the project's folder before the real one.
os.environ["NoDefaultCurrentDirectoryInExePath"] = "1"
# Otherwise a git status that is stopped halfway, by its time limit, leaves .git/index.lock behind. That blocks the person's next commit.
os.environ["GIT_OPTIONAL_LOCKS"] = "0"
# Claude Code stops a hook after 10 seconds and then shows nothing of it. So after 6 run() asks nothing more: the rest is for starting and ending.
SECONDS, LATEST = 6, float("inf")
# Where the last pop-up wrote whether Windows allows them.
REPORT = Path(tempfile.gettempdir()) / "claude-popup-setting.txt"
BLOCKED = {"DisabledForApplication": "turned off for Windows PowerShell", "DisabledForUser": "turned off for every app",
           "DisabledByGroupPolicy": "turned off by this laptop's administrator"}
# Windows' own notification, borrowing PowerShell's registered app name; the text comes in through environment variables.
TOAST = r"""$null = [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
$xml = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::$(if ($env:HOOK_TOAST_SOLUTION) { 'ToastText04' } else { 'ToastText02' }))
$t = $xml.GetElementsByTagName('text')
$null = $t.Item(0).AppendChild($xml.CreateTextNode($env:HOOK_TOAST_CHAT_NAME))
$null = $t.Item(1).AppendChild($xml.CreateTextNode($env:HOOK_TOAST_ISSUE))
if ($env:HOOK_TOAST_SOLUTION) { $null = $t.Item(2).AppendChild($xml.CreateTextNode($env:HOOK_TOAST_SOLUTION)) }
$notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe')
try { [IO.File]::WriteAllText($env:HOOK_TOAST_REPORT, [string]$notifier.Setting) } catch {}
$notifier.Show([Windows.UI.Notifications.ToastNotification]::new($xml))"""


def hook_input():
    """What Claude Code sends the hook, or {} if it isn't JSON. It sends UTF-8, but Windows Python reads pipes as cp1252. The hook's time starts here."""
    global LATEST
    LATEST = time.monotonic() + SECONDS
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # half an emoji in a chat's name must not cost the whole line
    try:
        return json.load(sys.stdin)
    except ValueError:
        return {}


def run(folder, *command, timeout=3, late=None):
    """The command's output in that folder, or None when it fails or isn't installed. late: what to return when it doesn't answer in time, for
    a caller that takes None for a no."""
    timeout = min(timeout, LATEST - time.monotonic())
    if timeout <= 0:
        return late
    try:
        started = subprocess.Popen(command, cwd=folder, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace")
    except OSError:
        return None
    try:
        out, _ = started.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:  # subprocess.run would now wait for a program that this one started, such as the real git behind Windows' git.exe
        started.kill()
        return late
    return out.strip() if started.returncode == 0 else None


def one_line(text, most=80):
    """A name or someone else's words, on one short line."""
    text = " ".join(str(text).split())
    return text[:most] + "…" if len(text) > most else text


def github_repo(folder, remote="origin"):
    """owner/repo of this remote, or None when its address doesn't say. gh by itself asks the remote named upstream, which in a team's own copy
    of the public edition is our repo and not theirs."""
    found = re.search(r"github\.com[:/]([^/]+/[^/]+?)(?:\.git)?/?$", run(folder, "git", "remote", "get-url", remote) or "")
    return found[1] if found else None


def behind(folder, branch, remote="origin"):
    """True when this remote's branch on GitHub has commits that the folder's branch lacks, None when GitHub can't say. It never fetches: chats
    can share a folder."""
    repo = github_repo(folder, remote) or "{owner}/{repo}"  # filled in by gh, such as for an SSH alias
    latest = run(folder, "gh", "api", f"repos/{repo}/commits/{branch}", "--jq", ".sha")
    if not latest:
        return None
    # fails when the branch lacks GitHub's commit, and also when that commit was never fetched: behind either way
    lacks = run(folder, "git", "merge-base", "--is-ancestor", latest, branch, late="late")
    return None if lacks else lacks is None


def title(transcript):
    """The chat's latest name from its transcript, or None before it has one."""
    name = None
    try:
        with open(transcript, encoding="utf-8") as lines:
            for line in lines:
                if '"custom-title"' in line:
                    try:
                        record = json.loads(line)
                    except ValueError:
                        continue
                    if record.get("type") == "custom-title" and record.get("customTitle"):
                        name = record["customTitle"]
    except (OSError, TypeError):
        pass
    return name


def chat_name(transcript, cwd, prompt):
    """The chat's name; before it has one, the project and the start of the message."""
    name = title(transcript)
    if name:
        return one_line(name)
    words = one_line(prompt or "", 40)
    return f'{Path(cwd).name}: "{words}"' if words else Path(cwd).name


def blocked():
    """Why Windows doesn't allow these pop-ups, as the last one reported, or None. Do not disturb can hide one without showing up here."""
    try:
        return BLOCKED.get(REPORT.read_text("utf-8").strip())
    except (OSError, ValueError):
        return None


def popup(chat, issue, solution=None):
    """Shows a Windows notification: the chat name, the issue, then the solution if there is one.
    It doesn't wait for it, so the message isn't delayed. Other systems skip it."""
    if os.name != "nt":
        return
    try:
        subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", TOAST],
                         env={**os.environ, "HOOK_TOAST_CHAT_NAME": chat, "HOOK_TOAST_ISSUE": issue, "HOOK_TOAST_SOLUTION": solution or "",
                              "HOOK_TOAST_REPORT": str(REPORT)},
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    except (OSError, ValueError):  # ValueError: a name that can't be handed over
        pass  # the notice in the chat still shows it
