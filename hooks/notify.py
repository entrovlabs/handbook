"""Shared by the hooks: reading their input, running a command, and Windows pop-ups titled with the chat they are about,
then the issue, then its solution. Standard library only."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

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
    """What Claude Code sends the hook, or {} if it isn't JSON. It sends UTF-8, but Windows Python reads pipes as cp1252."""
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        return json.load(sys.stdin)
    except ValueError:
        return {}


def run(folder, *command, timeout=3):
    """The command's output in that folder, or None when it fails, times out or isn't installed."""
    try:
        done = subprocess.run(command, cwd=folder, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def behind(folder, branch):
    """True when GitHub's branch has commits this folder's branch lacks, None when GitHub can't say. It never fetches: chats can share a folder."""
    latest = run(folder, "gh", "api", f"repos/{{owner}}/{{repo}}/commits/{branch}", "--jq", ".sha")
    if not latest:
        return None
    # fails when the branch lacks GitHub's commit, and also when that commit was never fetched: behind either way
    return run(folder, "git", "merge-base", "--is-ancestor", latest, branch) is None


def chat_name(transcript, cwd, prompt):
    """The chat's latest name from its transcript; before it has one, the project and the start of the message."""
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
    if name:
        return name
    words = " ".join((prompt or "").split())
    if not words:
        return Path(cwd).name
    return f'{Path(cwd).name}: "{words[:40] + "…" if len(words) > 40 else words}"'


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
    except OSError:
        pass  # the notice in the chat still shows it
