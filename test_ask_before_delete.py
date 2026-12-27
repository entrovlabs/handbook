"""Run: python test_ask_before_delete.py (no pytest needed). Feeds the delete hook sample calls as text: no command here is ever run."""
import json
import os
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
    "git worktree remove ../wt", "git stash drop", "git stash clear", "git tag -d v1", "git tag --delete v1", "git rm a.py", "git -C ../myapp clean -fd",
    "git -c core.x=y reset --hard", "git.exe clean -f", "git clean -fdx -enode_modules", "git clean '-fd n'",
    # git: what drops commits from a branch, here or on GitHub
    "git push --force", "git push -f origin main", "git push -uf origin x", "git push -f -onotify origin main", "git push --force-with-lease", "git push origin +main", "git push origin +HEAD:main",
    "git branch -f main HEAD~3", "git branch --force main x", "git branch -M main", "git branch -C a b", "git checkout -B main", "git checkout -B main origin/x", "git switch -C main", "git switch -f main",
    "git switch --force-create main", "git push --mirror", "git push --prune origin", "git tag -f v1", "git reset --merge HEAD~1", "git fetch -f origin main:main",
    "git fetch origin +main:main", "git fetch origin main:main --force", "git pull origin +main:main", "git update-ref refs/heads/main HEAD~3", "git filter-branch --tree-filter x HEAD",
    "git filter-repo --path x --invert-paths", "git submodule deinit -f lib", "git checkout-index -f -a", "git read-tree -u --reset HEAD", "git notes remove HEAD",
    # git: what takes the way back away
    "git reflog expire --expire=now --all", "git reflog delete HEAD@{1}", "git gc --prune=now", "git prune",
    # git: a file by its name, without the --, and a folder whose name could be a branch's
    "git checkout -- notes", "git checkout main notes", "git checkout src/app.py", "git checkout README.md", "git checkout src/", "git checkout '*.py'", "git checkout package-lock.json",
    # GitHub and Docker data
    "gh repo delete a/b", "gh pr merge 3 --merge --delete-branch", "gh release delete v1", "docker volume rm pg", "docker compose down -v",
    "docker system prune -f", "docker rm -f db", "docker-compose down -v", "docker compose -f x.yml down --volumes",
    "gh release delete-asset v1 a.zip", "gh project item-delete 1 --id x", "gh repo deploy-key delete 5", "gh release -R a/b delete v1", "gh secret remove X",
    "gh pr merge 3 -d", "gh pr merge 3 -md", "gh pr close 5 -d", "gh pr close 5 --comment done -d", "gh pr close 5 --delete-branch", "gh repo autolink delete 5",
    "gh repo sync me/fork --force", "gh api repos/a/b/git/refs/heads/main -X PATCH -f sha=abc -F force=true",
    "gh api graphql -f query='mutation { removeStar(input: {starrableId: \"x\"}) { clientMutationId } }'",
    "gh pr merge 3 --merge --delete-branch=true",
    "gh api graphql -f query='mutation { updateRef(input: {refId: \"x\", oid: \"y\", force: true}) { clientMutationId } }'",
    "docker -H tcp://x volume prune", "docker --context x volume rm pg", "docker compose -p x rm -fsv", "docker compose down --rmi all", "podman system reset -f", "podman --log-level debug machine reset", "docker buildx prune", "docker rmi x", "docker volume remove pg",
    "docker sandbox rm x", "docker extension rm x", "docker mcp catalog rm x", "docker scout cache prune",  # docker's add-ons too: no list can name them all
    "gh api --method=DELETE repos/a/b/issues/comments/1", "gh api -XDELETE repos/a/b", "gh api graphql -f query='mutation { deleteRef(input: {refId: \"x\"}) { clientMutationId } }'",
    # a delete sent to a website or a service
    "curl -X DELETE https://api.example.com/x", "curl -sXDELETE https://api.example.com/x", "curl --request DELETE https://api.example.com/x",
    "curl https://api.example.com/x --request=delete", "wget --method=DELETE https://api.example.com/x",
    # SQL from the shell
    'psql -c "DROP TABLE plants"', 'psql -c "truncate plants"', 'docker exec db psql -U me -c "drop database myapp_demo"',
    'psql -c "DELETE FROM plants"', 'echo "DROP TABLE x" | psql', "dropdb myapp_demo", 'echo "DROP TABLE x" | docker exec -i db psql', 'psql -c "drop table \\"Plants\\""',
    *(f'psql -c "drop {what} x"' for what in ("schema", "view", "materialized view", "index", "sequence", "type", "function", "role", "user", "extension", "trigger")),
    'psql -c "drop owned by x"', 'psql -c "alter table a drop column b"', 'psql -c "alter table a drop constraint b"',
    # code passed on the command line
    "python -c \"import os; os.remove('a')\"", "python -c \"import shutil; shutil.rmtree('a')\"", "node -e \"fs.unlinkSync('a')\"",
    "python3.13 -c \"import os; os.remove('a')\"", "uv run python -c \"import os; os.remove('a')\"", "uv run --with requests python -c \"import os; os.remove('a')\"",
    "poetry run rm x", "conda run -n env python -c \"import os; os.remove('a')\"",
    "python -c \"from os import remove; remove('a')\"", "python -c \"import subprocess; subprocess.run(['rm', '-rf', 'a'])\"", "python -c \"import os; os.system('del a')\"",
    "node -e \"require('fs').rm('a', () => {})\"", "node -e \"const {unlink} = require('fs/promises'); unlink('a')\"", "node -e \"require('child_process').execSync('rimraf a')\"",
    "php -r \"unlink('a');\"", "ruby -e \"File.delete('a')\"", "ruby -e \"FileUtils.rm_rf('a')\"", "perl -e \"unlink 'a'\"", "deno eval \"Deno.removeSync('a')\"",
    # behind a program that starts another one, whatever flags it has
    "sudo -u postgres dropdb app", "sudo -u www-data rm -rf x", "sudo -n rm x", "env -u X rm x", "env -C build rm -rf out", "timeout -s KILL 10 rm x", "timeout -k 5 10 rm x",
    "ls | xargs -d '\\n' rm -f", "xargs -a list.txt rm", "ls | xargs -I @ rm @", "ls | xargs -P 4 -n 1 rm", "npx rimraf@5 dist", "npx --yes rimraf dist", "npm exec rimraf dist",
    "pnpm dlx rimraf dist", "uvx rimraf dist", "sudo -u postgres psql -c 'drop database app'", "docker exec -it web rm x", "docker run --rm -v a:/b -w /b node:20 rm -rf x",
    "docker compose exec -T web sh -c 'rm x'", "pnpm rimraf dist", "bun rimraf dist", "bun run rimraf dist",
    "bun x rimraf dist", "docker --context x exec db rm /y", "uv --directory x run rm y",
    # another shell inside this one
    'bash -c "rm -rf x"', 'powershell -NoProfile -Command "Remove-Item x"', "cmd /c del x", 'cmd /c "rd /s /q x"', 'echo "rm x" | bash',
    'cmd /c "if exist build rmdir /s /q build"', 'cmd /c "if not exist keep.txt del a.txt"', 'cmd /c "if defined CI del a.txt"', "wsl --unregister Ubuntu",
    "robocopy a b /MIR", "ssh host 'rm x'", "docker exec db rm /x", "gh api -X DELETE repos/a/b/git/refs/heads/x", "git update-ref -d refs/heads/x",
]
BASH_ASK = [
    "unlink x", "/usr/bin/rm x", "\\rm x", "sudo rm x", "X=1 rm x", "command rm x", "if true; then rm x; fi", "for f in *; do rm \"$f\"; done", "(cd a && rm b)",
    "{ rm x; }", "echo $(rm x)", 'echo "$(rm x)"', "echo `rm x`", "find . -name '*.tmp' -delete", "find . -exec rm {} \\;", "find . -type f -execdir rm {} +",
    "find . -name x -exec sh -c 'rm \"$1\"' _ {} \\;",
    "ls # it's fine\nrm x", "true \\\n  && rm x", "bash <<'EOF'\nrm x\nEOF", "python - <<'EOF'\nimport os\nos.unlink('a')\nEOF",
    "python - <<'E'\ndef rm(path):\n    Path(path).unlink()\nE",
    "psql <<SQL\nDROP TABLE x;\nSQL", "cat <<'EOF' > a.txt\nhello\nEOF\nrm x", "rsync -a --delete a/ b/", "rsync -a --del a/ b/", "rm \"unfinished", "eval 'rm x'", "trap 'rm x' EXIT",
    # a program in a variable or found on the way, which could be any of them
    "D=docker; $D volume rm pg", '"$D" exec db psql -c "drop database x"', "$D exec web rmdir /x", "$D system prune -f", "$SUDO rmdir build", "$(command -v docker) volume rm pg", "$A $B $C $D $E $F branch -D y", "timeout 60 $Q -c 'DROP TABLE x'",
    '"$PY" -c "import os; os.remove(\'a\')"', "$G push --force", '"${G}" -C repo clean -fdx', "$GH repo delete a/b --yes", "$C -sXDELETE https://api.example.com/x",
    "if $D volume rm pg; then ls; fi", "cat a.sql | $Q -c 'truncate users'", "echo 'DROP TABLE x' |& psql",
    "robocopy a b //mir", "robocopy a b //purge", "parallel 'rm {}' ::: a b", "function f { rm \"$1\"; }; f x", f"ls | xargs rm {PAD}/x", f"ls | parallel rm {PAD}/x", "git diff --name-only | xargs git checkout",
    "git diff --name-only | xargs -I{} git checkout {}",
    # a number moved to the left is no heredoc, and what can't be read asks
    "((x = 1 << 2))\nrm x", "SIZE=$((1 << 20))\nrm x", "((x = a << b))\nrm x", "echo $'it\\'s'; gh repo delete a/b --yes", "echo $'it\\'s'; docker system prune -af",
    'bash -c "echo \\$\'it\\\\\'s\'; gh repo delete a/b --yes"', "powershell -Command 'Get-ChildItem | & Remove-Item'",
    # looks temporary, but isn't clearly this chat's own
    "rm $TMPDIR/x", f"rm {PAD}/$x", "sudo $options rm x", f"rm {PAD}/../../999/scratchpad/x", f"rm {OTHER}/x", f"rm -rf {PAD}", f"rm -rf {TEMP}", f"rm -rf {TEMP}/*", f"rm -rf {TEMP}/claude",
    f"rm {PAD}/a C:/work/b", f"rm {PAD}/{{a,../../../x}}", f"cd {PAD} && rm x", "rm /tmp/claude/s/999/scratchpad/x", "rm ~/x",
    f"find {PAD} C:/work -delete", f"git -C {PAD}/repo push origin --delete x",
]
PS_ASK = [
    "Remove-Item x", "ri x", "del x", "erase x", "rd x", "remove-item -LiteralPath 'x' -Recurse -Force", "Get-ChildItem *.log | Remove-Item", "Get-ChildItem *.log | & Remove-Item", "$files | & rm",
    "Get-ChildItem | ForEach-Object { Remove-Item $_.FullName }", "if ($?) { Remove-Item x }", "$null = Remove-Item x", "Test-Path x && $null = git branch -D run", "$x=docker volume rm y", "$x= Remove-Item y", "$x =Remove-Item y",
    "[string]$x = git push --force", "Test-Path x && $x=Remove-Item y", "${x} = rm y", "$x['a b']=rm y", "$a, $b = rm y", "$x += rm y", "$x ??= rm y", "($a, $b) = rm y", "& $git -c a=b push --force", "Remove-Item (Join-Path $a 'b')",
    "Remove-Item `\n  x", "& 'rm' x", "Clear-RecycleBin -Force", "iex 'Remove-Item x'", "Invoke-Expression \"Remove-Item x\"",
    "[Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile('C:\\a','OnlyErrorDialogs','SendToRecycleBin')",
    "[Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory('C:\\a')", "[IO.File]::Delete('C:\\a')", "(Get-Item x).Delete()", "$f.Delete()",
    "\"$(Remove-Item x)\"", "Start-Process powershell -ArgumentList 'Remove-Item x'", "Remove-Item $env:TEMP\\x", "Remove-Item /tmp/x", "Write-Host 'it''s'; Remove-Item x", "@'\nDROP TABLE x;\n'@ | psql",
    f"Remove-Item {PAD}/a, C:/work/b", f"Remove-Item {PAD}/a -Recurse:$true, b",
    "Get-Item x | % Delete", "Get-ChildItem | ForEach-Object Delete", "git checkout src\\app.py",
    "& $docker volume rm pg", "$out = & $git reset --hard", '& $psql -c "DROP DATABASE x"', "Get-Content a.sql | & $psql -c 'truncate users'",
    "'DROP TABLE x' | & 'C:/Program Files/PostgreSQL/17/bin/psql.exe'", "'DROP TABLE x' |& $psql", "return & $git push --force", "Get-Date && & $git push --force", "Get-Date & Remove-Item x", "Get-Date&Remove-Item x",
    "Invoke-RestMethod -Method Delete -Uri https://api.example.com/x", "irm https://api.example.com/x -Method 'DELETE'", "Invoke-WebRequest https://api.example.com/x -Method:Delete",
]
BOTH_PASS = [
    "ls", "git status", "git log --oneline -5", "npm run build", "python test_hooks.py", "git add -A", "git push -u origin feat/x", "git push origin HEAD:main",
    'grep -rn "rm -rf" .', "grep rm notes.txt", 'git commit -m "rm the old hook; git clean -fd"', 'git commit -m "DROP TABLE is now asked about"', 'echo "Remove-Item x"',
    "git checkout main", "git checkout -b new origin/main", "git switch -c x", "git restore --staged a.py", "git reset HEAD a.py", "git reset --soft HEAD~1",
    "git clean -n", "git clean -fdn", "git clean --dry-run", "git branch --list", "git branch --show-current", "git worktree list", "git stash", "git stash pop",
    "git rm --cached a.py", "git tag v1", "gh pr merge 3 --merge", "gh pr list", 'psql -c "select 1"', "docker ps", "docker logs reset", "docker compose down", "docker compose up -d",
    "git push", "git push --follow-tags", "git branch new", "git branch -m new-name", "git branch -vv", "git switch main", "gh pr list --search delete", "gh search issues delete",
    "gh repo view a/delete-me", "gh repo edit a/b --delete-branch-on-merge", "gh release view v1", "gh api repos/a/b/pulls", "gh api graphql -f query='query { viewer { login } }'",
    "docker-compose up -d", "docker-compose down", "curl https://example.com/delete", "curl -X POST https://example.com -d x=delete", "uv run pytest -q", "uv remove requests",
    "poetry run python tool.py", 'uv run python -c "print(1)"', "python3.13 test_hooks.py",
    # a name, a message or a test that only sounds like a delete
    "uv run python -c \"d = {'a': 1}; del d['a']\"", "python -c \"x = 1; del x\"", "uv run git commit -m 'rm old'", "poetry run git commit -m 'rm old files'", "uv run pytest -k rm",
    "uv run --frozen pytest -k rm", "conda run -n a pytest -k rm", "poetry run black del", "uv run alembic revision -m 'drop column x'", "uv run python -c \"print('drop table')\"",
    "psql -c \"select 'drop table'\"", "gh repo clone remove-bg", "gh repo create remove-bg --private", "gh repo view delete-old", "gh repo sync remove-bg",
    "curl -d delete https://example.com", "curl -T delete https://example.com", "curl -F delete https://example.com", "wget -O delete https://example.com",
    "git push --dry-run --force", "gh pr merge 5 --merge -b '-done'", "gh pr close 5 -c done", "docker run --rm -it ubuntu ls", "docker run --rm -d -p 80:80 nginx",
    "docker run --rm -i node:20 node -e 'console.log(1)'", "docker compose run --rm -T web pytest", "docker exec web ls rm", "docker exec -it web ls rm", "docker sandbox ls",
    "bash deploy.sh \"it's done\"", "powershell -File a.ps1 -Message \"it's done\"", "ls | xargs -I{} git -C {} checkout main", "rsync -a --delay-updates a/ b/",
    "gh pr merge 3 --merge --delete-branch=0", "gh pr merge 3 --merge --delete-branch=false", "git clean -nfdx -e node_modules", "pnpm install", "pnpm run build", "bun run build", 'cmd /c "if exist build dir build"', "wsl --list",
    "ls | xargs grep rm", "sudo grep rm notes.txt", "timeout 10 grep rm notes.txt", "git checkout release-2.x", "git checkout v1.2.3", "git checkout feat/x.1", "git checkout -t origin/a.b",
    "git checkout -b fix/readme.md", "git fetch origin +refs/heads/*:refs/remotes/origin/*", "git fetch origin main:main", "git fetch --prune", "git reflog", "git gc", "git tag -a v1 -m 'x'",
    'python -c "print(1)"', "python tool.py --delete-old", "npm run clean", 'rg "DROP TABLE" docs', "Get-Command rm", "robocopy a b /E",
    f"rm {PAD}/x", f'rm -rf "{PAD}/a b" {PAD}/c/*', f"rm {TEMP}/mine.txt", f"rmdir {PAD}/x", f"git -C {PAD}/repo reset --hard", f"git worktree remove {PAD}/wt",
]
BASH_PASS = [
    "ssh host 'cat > notes.md' <<'EOF'\nIt's a note\nEOF",
    "which rm", "command -v rm", "cat <<'EOF' > a.md\nrm -rf x\nit's\nEOF", "git commit -F - <<'EOF'\nrm old\nDROP TABLE x\nEOF",
    "git commit -m \"$(cat <<'EOF'\nrm the hook\n\ngit clean isn't run\nEOF\n)\"", "ls 2>/dev/null # rm x", "echo rm", "echo $((1 + 2))", "find . -name rm",
    "find . -type f", f"rm {PAD}/x 2>/dev/null", f"rm {PAD}/x >/dev/null 2>&1", "rm -f /tmp/mine.txt", f"find {PAD}/a -name '*.tmp' -delete",
    '"$D" ps', '"$D" exec db psql -c "select 1"', '"$PY" test_all.py', "$G push origin main", "$G reset HEAD a.py", "echo $D volume rm x", '[[ $X == delete ]] && ls', '[ "$X" = "rm" ] && ls', "$X",
    "SIZE=$((1 << 20)); echo $SIZE", "((x = 1 << 2))\nls", "function f { ls \"$1\"; }; f x", "parallel 'echo {}' ::: a b", "X=$(wc -l <<<word)\necho $X", "ls | xargs git add",
    "cat a | grep -v rm | sort", "for rm in a b; do echo $rm; done", "python - <<'E'\ndef rm(text):\n    return text.strip()\nedit('a.md', rm)\nE",
]
PS_PASS = [
    "Get-ChildItem | Where-Object { $_.Name -like 'rm*' }", "git commit -m @'\nRemove-Item is asked about\nit's fine\n'@", "Remove-Item x -WhatIf",
    f"Remove-Item -LiteralPath '{PAD}/x' -Recurse -Force -ErrorAction SilentlyContinue", "Remove-Item \"" + PAD.replace("/", "\\") + "\\x\"", f"Remove-Item {PAD}/a, {PAD}/b",
    "Invoke-RestMethod https://example.com/delete", "Invoke-RestMethod -Method Post -Uri https://example.com",
    "& $py -m pytest", '$x -eq "delete"', '$names -contains "rm"', 'if ($x -ne "rm") { ls }', "$x.Count", "& $git status", "'select 1' | & 'C:/Program Files/PostgreSQL/17/bin/psql.exe'",
    "Write-Host \"say `\"rm x`\"\"", "Get-Help Remove-Item", "# Remove-Item x", "<# it's\nRemove-Item x #> Get-Date", "$x = 'Remove-Item y'", "$x='Remove-Item y'", "Write-Host $x = rm y",
    "a=rm y",
]
wrong = []
for tools, commands, expected in [(("Bash", "PowerShell"), BOTH_ASK, True), (("Bash", "Monitor"), BASH_ASK, True), (("PowerShell", "mcp__terminal__run_in_terminal"), PS_ASK, True),
                                  (("Bash", "PowerShell"), BOTH_PASS, False), (("Bash", "Monitor"), BASH_PASS, False), (("PowerShell", "mcp__terminal__run_in_terminal"), PS_PASS, False)]:
    wrong += [f"{tool} should {'ask' if expected else 'pass'}: {command!r}" for tool in tools for command in commands if asks(tool, command) != expected]
assert not wrong, "\n" + "\n".join(wrong)

# what another shell is given can't always be read, such as plain text with an apostrophe. Only one that holds a word of a delete asks
for text in ("rm x", "docker compose down -v", "git reset --hard", "gh pr merge 3 -d", "find . -delete", "$D system prune -f", "robocopy a b /MIR", "robocopy a b /purge",
             "wsl --unregister x", "python -c 'shutil.rmtree(1)'", "psql -c 'drop table x'"):
    assert asks("Bash", f'bash -c "{text}; echo it\'s"') and asks("Bash", f"{text}; echo it's"), text
assert not asks("Bash", 'bash -c "ls; echo it\'s"') and asks("Bash", "ls; echo it's")

# a very long command is still answered well inside the hook's 10 seconds: past that, Claude Code stops the command without asking.
# shells nested too deep to follow count as unsure, so they ask
hook.SECONDS, real = 60, hook.SECONDS  # its own limit goes by the clock and would ask too early on a busy laptop
started = time.process_time()  # what this program itself took, so a busy laptop doesn't fail it
assert not asks("Bash", "bash " + "x " * 5000) and asks("Bash", "bash " * 200) and not asks("Bash", "echo " + "a $(ls) " * 5000)
assert not asks("Bash", "sudo -u " * 40 + "ls") and asks("Bash", "sudo -u " * 40 + "me rm x")
assert not asks("Bash", "find . -exec " * 24 + "ls") and asks("Bash", "find . -exec " * 500 + "rm x")
# many places where a program can start, with many words behind each: nobody writes that. It asks too
assert not asks("Bash", "$x " * 80) and all(asks("Bash", text) for text in ("$x " * 11600, "! " * 17000 + "ls", "$x " * 90 + "a " * 17000)) and asks("PowerShell", "& " + "$x " * 11000)
assert asks("Bash", "git clean -" + "n" * 34700 + "!") and not asks("Bash", "'" + "@" * 34900 + "\nx'") and not asks("PowerShell", "a = " * 8700)
assert time.process_time() - started < 5
hook.SECONDS = real
# shells beside shells, each with many such places, take longer than any limit on the words can tell. What isn't read in time asks
hook.SECONDS, real = 0.5, hook.SECONDS
started = time.monotonic()
assert asks("Bash", "; ".join("bash " * 5 + "$x " * 60 + f"a{i} " * 250 for i in range(3))) and time.monotonic() - started < 8
hook.SECONDS = real

# a file on another computer is asked about without looking at it: only looking would connect there, and can hand over the person's sign-in
looked, real = [], hook.os.path.realpath
hook.os.path.realpath = lambda path, **kw: looked.append(str(path)) or real(path, **kw)
for tool, command in (("Bash", "rm //server.invalid/share/x"), ("Bash", r"rm '\\server.invalid\share\x'"), ("PowerShell", r"Remove-Item \\server.invalid\share\x"),
                      ("Bash", "find //server.invalid/share -delete"), ("Bash", "git -C //server.invalid/share clean -f")):
    assert asks(tool, command) and not [path for path in looked if "server.invalid" in path], (command, looked)
hook.os.path.realpath = real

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
    # a relative path never counts as temporary, also when the chat works in its scratchpad: the command can have gone elsewhere first
    call["tool_input"]["command"], here = "cd elsewhere; rm a.txt", os.getcwd()
    os.chdir(pad)
    assert hook.reason(call)
    os.chdir(here)
    link.rmdir() if sys.platform == "win32" else link.unlink()  # the link only, never its target (rule 30)
tempfile.tempdir = None

# the delete tools of connected services and the app, and leaving a worktree
assert hook.reason({"tool_name": "ExitWorktree", "tool_input": {"action": "remove"}})
assert hook.reason({"tool_name": "ExitWorktree", "tool_input": {"action": "keep"}}) is None
before_tools = json.loads((HERE / "settings.json").read_text("utf-8"))["hooks"]["PreToolUse"][0]
matcher = before_tools["matcher"]
# without this, Claude Code runs the command when the check itself can't run, such as with no Python (2.1.295 or later)
assert before_tools["hooks"][0]["onFailure"] == "block"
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
