"""Run: python test_ask_before_delete.py (no pytest needed). Feeds the delete hook sample calls as text: no command here is ever run."""
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE / "hooks"))  # as when Claude Code runs a hook: its own folder comes first
import ask_before_delete as hook

TEMP = tempfile.tempdir = "C:/FakeTemp" if sys.platform == "win32" else "/faketemp"  # nothing is there, and it has no spaces to quote
PAD = f"{TEMP}/claude/s/123/scratchpad"  # this chat's scratchpad
OTHER = f"{TEMP}/claude/s/999/scratchpad"  # another chat's


def asks(tool, command):
    return hook.reason({"tool_name": tool, "tool_input": {"command": command}, "scratchpad_dir": PAD, "cwd": str(HERE)}) is not None


BOTH_ASK = [
    "rm notes.txt", "rmdir old", "rm -rf C:/work/data", "cd build; rm -r out", "ls && rm x", "RM x", "ls | xargs rm",
    # git: what throws away files, branches, worktrees, stashes or uncommitted work
    "git clean -fd", "git branch -D feat/x", "git branch -d feat/x", "git branch --delete x", "git push origin --delete x",
    "git push origin :x", "git push -d origin x", "git reset --hard", "git reset --hard HEAD~1", "git checkout -- a.py", "git checkout .",
    "git checkout HEAD a.py", "git checkout -f main", "git switch --discard-changes main", "git restore a.py", "git restore --staged --worktree a.py",
    "git worktree remove ../wt", "git stash drop", "git stash clear", "git tag -d v1", "git rm a.py", "git -C ../myapp clean -fd",
    "git -c core.x=y reset --hard", "git.exe clean -f",
    # GitHub and Docker data
    "gh repo delete a/b", "gh pr merge 3 --merge --delete-branch", "gh release delete v1", "docker volume rm pg", "docker compose down -v",
    "docker system prune -f", "docker rm -f db",
    # SQL from the shell
    'psql -c "DROP TABLE plants"', 'psql -c "truncate plants"', 'docker exec db psql -U me -c "drop database myapp_demo"',
    'psql -c "DELETE FROM plants"', 'echo "DROP TABLE x" | psql', "dropdb myapp_demo",
    # code passed on the command line
    "python -c \"import os; os.remove('a')\"", "python -c \"import shutil; shutil.rmtree('a')\"", "node -e \"fs.unlinkSync('a')\"",
    # another shell inside this one
    'bash -c "rm -rf x"', 'powershell -NoProfile -Command "Remove-Item x"', "cmd /c del x", 'cmd /c "rd /s /q x"', 'echo "rm x" | bash',
    "robocopy a b /MIR", "ssh host 'rm x'", "docker exec db rm /x", "gh api -X DELETE repos/a/b/git/refs/heads/x", "git update-ref -d refs/heads/x",
]
BASH_ASK = [
    "unlink x", "/usr/bin/rm x", "\\rm x", "sudo rm x", "X=1 rm x", "command rm x", "if true; then rm x; fi", "for f in *; do rm \"$f\"; done", "(cd a && rm b)",
    "{ rm x; }", "echo $(rm x)", 'echo "$(rm x)"', "echo `rm x`", "find . -name '*.tmp' -delete", "find . -exec rm {} \\;", "find . -type f -execdir rm {} +",
    "ls # it's fine\nrm x", "true \\\n  && rm x", "bash <<'EOF'\nrm x\nEOF", "python - <<'EOF'\nimport os\nos.unlink('a')\nEOF",
    "psql <<SQL\nDROP TABLE x;\nSQL", "cat <<'EOF' > a.txt\nhello\nEOF\nrm x", "rsync -a --delete a/ b/", "rm \"unfinished", "eval 'rm x'", "trap 'rm x' EXIT",
    # looks temporary, but isn't clearly this chat's own
    "rm $TMPDIR/x", f"rm {PAD}/../../999/scratchpad/x", f"rm {OTHER}/x", f"rm -rf {PAD}", f"rm -rf {TEMP}", f"rm -rf {TEMP}/*", f"rm -rf {TEMP}/claude",
    f"rm {PAD}/a C:/work/b", f"rm {PAD}/{{a,../../../x}}", f"cd {PAD} && rm x", "rm /tmp/claude/s/999/scratchpad/x", "rm ~/x",
    f"find {PAD} C:/work -delete", f"git -C {PAD}/repo push origin --delete x",
]
PS_ASK = [
    "Remove-Item x", "ri x", "del x", "erase x", "rd x", "remove-item -LiteralPath 'x' -Recurse -Force", "Get-ChildItem *.log | Remove-Item",
    "Get-ChildItem | ForEach-Object { Remove-Item $_.FullName }", "if ($?) { Remove-Item x }", "$null = Remove-Item x", "Remove-Item (Join-Path $a 'b')",
    "Remove-Item `\n  x", "& 'rm' x", "Clear-RecycleBin -Force", "iex 'Remove-Item x'", "Invoke-Expression \"Remove-Item x\"",
    "[Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile('C:\\a','OnlyErrorDialogs','SendToRecycleBin')",
    "[Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory('C:\\a')", "[IO.File]::Delete('C:\\a')", "(Get-Item x).Delete()", "$f.Delete()",
    "\"$(Remove-Item x)\"", "Start-Process powershell -ArgumentList 'Remove-Item x'", "Remove-Item $env:TEMP\\x", "Remove-Item /tmp/x", "Write-Host 'it''s'; Remove-Item x", "@'\nDROP TABLE x;\n'@ | psql",
    f"Remove-Item {PAD}/a, C:/work/b", f"Remove-Item {PAD}/a -Recurse:$true, b",
]
BOTH_PASS = [
    "ls", "git status", "git log --oneline -5", "npm run build", "python test_hooks.py", "git add -A", "git push -u origin feat/x", "git push origin HEAD:main",
    'grep -rn "rm -rf" .', "grep rm notes.txt", 'git commit -m "rm the old hook; git clean -fd"', 'git commit -m "DROP TABLE is now asked about"', 'echo "Remove-Item x"',
    "git checkout main", "git checkout -b new origin/main", "git switch -c x", "git restore --staged a.py", "git reset HEAD a.py", "git reset --soft HEAD~1",
    "git clean -n", "git clean -fdn", "git clean --dry-run", "git branch --list", "git branch --show-current", "git worktree list", "git stash", "git stash pop",
    "git rm --cached a.py", "git tag v1", "gh pr merge 3 --merge", "gh pr list", 'psql -c "select 1"', "docker ps", "docker compose down", "docker compose up -d",
    'python -c "print(1)"', "python tool.py --delete-old", "npm run clean", 'rg "DROP TABLE" docs', "Get-Command rm", "robocopy a b /E",
    f"rm {PAD}/x", f'rm -rf "{PAD}/a b" {PAD}/c/*', f"rm {TEMP}/mine.txt", f"rmdir {PAD}/x", f"git -C {PAD}/repo reset --hard", f"git worktree remove {PAD}/wt",
]
BASH_PASS = [
    "which rm", "command -v rm", "cat <<'EOF' > a.md\nrm -rf x\nit's\nEOF", "git commit -F - <<'EOF'\nrm old\nDROP TABLE x\nEOF",
    "git commit -m \"$(cat <<'EOF'\nrm the hook\n\ngit clean isn't run\nEOF\n)\"", "ls 2>/dev/null # rm x", "echo rm", "echo $((1 + 2))", "find . -name rm",
    "find . -type f", f"rm {PAD}/x 2>/dev/null", f"rm {PAD}/x >/dev/null 2>&1", "rm -f /tmp/mine.txt", f"find {PAD}/a -name '*.tmp' -delete",
    "cat a | grep -v rm | sort", "for rm in a b; do echo $rm; done",
]
PS_PASS = [
    "Get-ChildItem | Where-Object { $_.Name -like 'rm*' }", "git commit -m @'\nRemove-Item is asked about\nit's fine\n'@", "Remove-Item x -WhatIf",
    f"Remove-Item -LiteralPath '{PAD}/x' -Recurse -Force -ErrorAction SilentlyContinue", "Remove-Item \"" + PAD.replace("/", "\\") + "\\x\"", f"Remove-Item {PAD}/a, {PAD}/b",
    "Write-Host \"say `\"rm x`\"\"", "Get-Help Remove-Item", "# Remove-Item x", "<# it's\nRemove-Item x #> Get-Date", "$x = 'Remove-Item y'",
]
wrong = []
for tools, commands, expected in [(("Bash", "PowerShell"), BOTH_ASK, True), (("Bash", "Monitor"), BASH_ASK, True), (("PowerShell", "mcp__terminal__run_in_terminal"), PS_ASK, True),
                                  (("Bash", "PowerShell"), BOTH_PASS, False), (("Bash", "Monitor"), BASH_PASS, False), (("PowerShell", "mcp__terminal__run_in_terminal"), PS_PASS, False)]:
    wrong += [f"{tool} should {'ask' if expected else 'pass'}: {command!r}" for tool in tools for command in commands if asks(tool, command) != expected]
assert not wrong, "\n" + "\n".join(wrong)

# a very long command is still answered well inside the hook's 10 seconds: past that, Claude Code carries on without asking.
# shells nested too deep to follow count as unsure, so they ask
started = time.perf_counter()
assert not asks("Bash", "bash " + "x " * 5000) and asks("Bash", "bash " * 200) and not asks("Bash", "echo " + "a $(ls) " * 5000)
assert time.perf_counter() - started < 5

# no scratchpad in the input: the temp folder still counts, a relative path never does
assert hook.reason({"tool_name": "Bash", "tool_input": {"command": f"rm {TEMP}/mine.txt"}}) is None
assert hook.reason({"tool_name": "Bash", "tool_input": {"command": "rm mine.txt"}})

# a link inside the scratchpad that leads out of it is not inside it
tempfile.tempdir = None  # back to the real one
with tempfile.TemporaryDirectory() as tmp:
    tempfile.tempdir = tmp
    outside = Path(tmp, "claude", "another-chat")
    outside.mkdir(parents=True)
    pad = Path(tmp, "claude", "pad")
    pad.mkdir()
    link = pad / "link"
    if sys.platform == "win32":  # a junction needs no admin rights, a symlink does
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(outside)], check=True, capture_output=True)
    else:
        link.symlink_to(outside)
    call = {"tool_name": "Bash", "tool_input": {"command": f"rm '{link.as_posix()}/a.txt'"}, "scratchpad_dir": str(pad)}
    assert hook.reason(call)
    call["tool_input"]["command"] = f"rm '{pad.as_posix()}/a.txt'"
    assert hook.reason(call) is None
    link.rmdir() if sys.platform == "win32" else link.unlink()  # the link only, never its target (rule 30)
tempfile.tempdir = None

# the delete tools of connected services and the app, and leaving a worktree
assert hook.reason({"tool_name": "ExitWorktree", "tool_input": {"action": "remove"}})
assert hook.reason({"tool_name": "ExitWorktree", "tool_input": {"action": "keep"}}) is None
matcher = json.loads((HERE / "settings.json").read_text("utf-8"))["hooks"]["PreToolUse"][0]["matcher"]
COVERED = ["Bash", "PowerShell", "Monitor", "ExitWorktree", "mcp__terminal__run_in_terminal", "mcp__50c246fd__trash_file", "mcp__1a59c906__delete",
           "mcp__claude-artifacts__delete_artifact", "mcp__claude-artifacts__delete_asset", "mcp__ccd_session_mgmt__delete_session", "mcp__ccd_session_mgmt__clear_session",
           "mcp__ccd_host__clean_up_worktrees", "mcp__ccd_host__discard_kept_worktree", "mcp__scheduled-tasks__delete_scheduled_task", "mcp__x__remove_file"]
LEFT_ALONE = ["Read", "Edit", "Write", "BashOutput", "mcp__50c246fd__read_file_content", "mcp__026ac8fb__remove-background", "mcp__claude-artifacts__publish_files",
              "mcp__Claude_Browser__computer", "mcp__ccd_session_mgmt__archive_session"]
assert all(re.search(matcher, name) for name in COVERED), [name for name in COVERED if not re.search(matcher, name)]
assert not any(re.search(matcher, name) for name in LEFT_ALONE), [name for name in LEFT_ALONE if re.search(matcher, name)]
for name in COVERED[5:]:
    assert hook.reason({"tool_name": name, "tool_input": {"fileId": "1"}}), name


# the whole hook, as Claude Code runs it
def run(raw):
    done = subprocess.run([sys.executable, str(HERE / "hooks" / "ask_before_delete.py")], input=raw, capture_output=True)
    assert done.returncode == 0, done.stderr.decode()
    return done.stdout.decode("utf-8").strip()


out = json.loads(run(json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "rm café.txt"}}, ensure_ascii=False).encode()))["hookSpecificOutput"]
assert out["hookEventName"] == "PreToolUse" and out["permissionDecision"] == "ask"
assert "rm café.txt" in out["permissionDecisionReason"] and "rule 67" in out["permissionDecisionReason"], out
assert run(b'{"tool_name": "Bash", "tool_input": {"command": "git status"}}') == ""  # no decision: the normal permission flow
# input it can't read: asks, never waves it through
for broken in (b"not json", b'{"tool_name": "Bash", "tool_input": {"command": 5}}', b'{"tool_name": "Bash"}', b"[]"):
    assert json.loads(run(broken))["hookSpecificOutput"]["permissionDecision"] == "ask", broken
print("ok")
