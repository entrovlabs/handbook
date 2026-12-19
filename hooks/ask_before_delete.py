"""Claude Code hook: before Claude runs a command or tool that deletes something, Claude Code asks the user first (rule 67).
Runs on PreToolUse, for every project. It answers "ask" or stays quiet, and never blocks or approves anything itself. Standard library only.

It reads the command the way the shell would: split into commands and words, with quotes understood. So `rm x` asks, while a commit
message or a grep pattern that mentions rm does not. Deletes pass without asking only when every target is a full path inside this
chat's scratchpad, or a named item in the temp folder. Anything it can't work out (a variable, a relative path, a pipe) asks.

What it can't see, so rule 67 still has to be followed there:
- a delete inside a script file or program, such as `python cleanup.py`, `npm run clean` or a git hook
- a delete on a website or in an app, through the browser or computer-use tools
- a file overwritten or emptied, by Write, Edit, `>`, a move or a copy over it
- connector calls that delete as part of something else, such as an artifact publish with `remove`, or a Docs batch
- a command hidden on purpose, such as an alias or an encoded command, or a program this file doesn't know
- a chat where hooks are turned off, or where Python can't start: Claude Code then carries on without asking"""
import functools
import json
import os
import re
import tempfile
from pathlib import Path

import notify

DELETE = {"rm", "rmdir", "unlink", "del", "erase", "rd", "ri", "remove-item", "clear-recyclebin", "shred", "rimraf", "dropdb"}
WINDOWS = {"del", "erase", "rd", "rmdir"}  # these take /s and /q, which are not paths
POWERSHELL = {"powershell", "pwsh", "iex", "invoke-expression", "start-process", "saps"}
SHELLS = {"bash", "sh", "zsh", "cmd", "wsl", "eval", "trap", "ssh", "docker", "podman"} | POWERSHELL  # what they are given can be a command too
RUNS_TEXT = {"python", "python3", "py", "node", "deno", "bun", "perl", "ruby", "php", "psql", "mysql", "mariadb", "sqlite3", "sqlcmd", "duckdb", "docker", "podman"}
# words that come before the real command
PREFIX = {"if", "then", "else", "elif", "do", "while", "until", "!", "{", "time", "sudo", "env", "nohup", "command", "builtin", "exec", "xargs", "timeout", "nice", "npx"}
CODE = re.compile(r"\bos\.(?:remove|unlink|rmdir|removedirs)\b|\brmtree\b|\.(?:unlink|rmdir)\(|\b(?:unlink|rm|rmdir)Sync\b|\bfs\.(?:promises\.)?(?:rm|rmdir|unlink)\b"
                  r"|\bDelete(?:File|Directory)\b|\brm\s+-\w|\bRemove-Item\b", re.I)
SQL = re.compile(r"\bdrop\s+(?:table|database|schema|(?:materialized\s+)?view|index|sequence|type|function|owned|role|user|column|extension|trigger|constraint)\b"
                 r"|\btruncate\s+\w|\bdelete\s+from\b", re.I)
DOTNET = re.compile(r"(?:::|\.)Delete(?:File|Directory)?$", re.I)
# PowerShell parameters whose value is a setting, not something to delete
SETTING = {"-erroraction", "-ea", "-errorvariable", "-ev", "-filter", "-include", "-exclude", "-stream", "-credential"}


class Word(str):
    """One word of a command. quoted: some of it was in quotes. unsure: the shell fills part of it in, so its value isn't known here."""
    quoted = unsure = False


def closing(text, start, opener, closer):
    """Where the bracket opened just before start closes, skipping quoted text and heredoc bodies."""
    depth, i = 1, start
    while i < len(text):
        char = text[i]
        heredoc = HEREDOC.match(text, i) if char == "<" else None
        if heredoc:
            i = heredoc.end() + len(body_of(text, heredoc)[0])
            continue
        if char in "'\"":
            end = text.find(char, i + 1)
            i = len(text) if end < 0 else end
        elif char == opener:
            depth += 1
        elif char == closer:
            depth -= 1
            if not depth:
                return i
        i += 1
    raise ValueError("a bracket never closes")


HEREDOC = re.compile(r"<<(-?)[ \t]*(['\"]?)([\w.-]+)\2")


def body_of(text, heredoc):
    """(everything from the heredoc's marker to the end of its body, the body alone)."""
    line_end = text.find("\n", heredoc.end())
    if line_end < 0:
        return "", ""
    end = re.compile(rf"^{'[ \t]*' if heredoc[1] else ''}{re.escape(heredoc[3])}[ \t]*\r?$", re.M).search(text, line_end + 1)
    stop = end.end() if end else len(text)
    return text[heredoc.end():stop], text[line_end + 1:end.start() if end else len(text)]


def read(text, powershell):
    """(pipelines, inner): each pipeline is a list of commands, each a list of Words, plus the commands found inside $( ) or backticks.
    Raises ValueError when quotes or brackets don't close."""
    escape = "`" if powershell else "\\"
    pipelines, inner, pending = [[[]]], [], []
    word, quoted, unsure, redirect = None, False, False, False
    i = 0

    def end_word():
        nonlocal word, quoted, unsure, redirect
        if word is not None:
            if redirect:
                redirect = False  # a file the output goes to, not an argument
            else:
                done = Word(word)
                done.quoted, done.unsure = quoted, unsure
                pipelines[-1][-1].append(done)
        word, quoted, unsure = None, False, False

    def end_pipeline():
        end_word()
        pipelines.append([[]])

    def substitution(at):
        """A $( ) at this position: keep its command for later and return where it ends."""
        end = closing(text, at + 2, "(", ")")
        inner.append(text[at + 2:end])
        return end + 1

    while i < len(text):
        char, two = text[i], text[i:i + 2]
        if powershell and two == "<#":
            i = text.index("#>", i) + 2
        elif powershell and two in ("@'", '@"') and re.match(r"[ \t]*\r?\n", text[i + 2:]):  # a here-string
            end = re.compile(r"^" + two[1] + "@", re.M).search(text, i + 2)
            if not end:
                raise ValueError("a here-string never closes")
            word, quoted = (word or "") + text[i + 2:end.start()], True
            i = end.end()
        elif char == escape:
            follows = text[i + 1:i + 3]
            if follows.startswith(("\n", "\r\n")):  # the line carries on
                end_word()
                i += 3 if follows == "\r\n" else 2
            else:
                word = (word or "") + text[i + 1:i + 2]
                i += 2
        elif char == "'":
            end = text.index("'", i + 1)
            word, quoted = (word or "") + text[i + 1:end], True
            i = end + 1
        elif char == '"':
            word, quoted = word or "", True
            i += 1
            while text[i:i + 1] != '"':
                if i >= len(text):
                    raise ValueError("a quote never closes")
                if text[i] == escape:
                    # in Bash "C:\dir" keeps its backslash: it only escapes these
                    word += text[i + 1:i + 2] if powershell or text[i + 1:i + 2] in ('"', "\\", "$", "`", "\n") else text[i:i + 2]
                    i += 2
                elif text[i:i + 2] == "$(":
                    i, unsure = substitution(i), True
                elif text[i] == "`":
                    end = text.index("`", i + 1)
                    inner.append(text[i + 1:end])
                    i, unsure = end + 1, True
                else:
                    unsure = unsure or text[i] == "$"
                    word += text[i]
                    i += 1
            i += 1
        elif two == "$(":
            word, unsure, i = word or "", True, substitution(i)
        elif two == "${":
            end = closing(text, i + 2, "{", "}")
            word, unsure, i = (word or "") + text[i:end + 1], True, end + 1
        elif char == "`":  # Bash only: PowerShell's is the escape above
            end = text.index("`", i + 1)
            inner.append(text[i + 1:end])
            word, unsure, i = word or "", True, end + 1
        elif char == "#" and word is None:
            end = text.find("\n", i)
            i = len(text) if end < 0 else end
        elif not powershell and text.startswith("<<<", i):
            end_word()
            i += 3
        elif not powershell and HEREDOC.match(text, i):
            end_word()
            heredoc = HEREDOC.match(text, i)
            pending.append((heredoc, pipelines[-1][-1]))
            i = heredoc.end()
        elif char in "<>":
            if word is not None and (word.isdigit() or word == "*"):  # the 2 of 2>
                word = None
            end_word()
            i += re.match(r"[<>]+[|&]?", text[i:]).end()
            if text[i:i + 1] != "(":  # <( ) runs a command
                redirect = True
        elif char == "&" and text[i + 1:i + 2] == ">":
            i += 1
        elif char == "|" and two != "||":
            end_word()
            pipelines[-1].append([])
            i += 2 if two == "|&" else 1
        elif char == "\n":
            end_pipeline()
            if pending:  # heredoc bodies start on the next line, and each is text handed to its own command
                stop = i
                for heredoc, command in pending:
                    whole, body = body_of(text[:heredoc.end()] + text[stop:], heredoc)
                    given = Word(body)
                    given.quoted = given.unsure = True
                    command.append(given)
                    stop += len(whole)
                i, pending = stop, []
            else:
                i += 1
        elif char in ";&|()" or (powershell and char in "{}"):
            end_pipeline()
            i += 1
        elif char.isspace() or (powershell and char == ","):
            end_word()
            i += 1
        else:
            unsure = unsure or char in "$~{"
            word = (word or "") + char
            i += 1
    end_word()
    return pipelines, inner


def name_of(word):
    return re.split(r"[\\/]", word)[-1].lower().removesuffix(".exe")


def without_prefix(words):
    """The command itself, after what comes before it: X=1, sudo, then, xargs -0, $x = ..."""
    if len(words) > 2 and words[1] == "=" and words[0].startswith("$"):
        words = words[2:]
    while words:
        if re.match(r"\w+=", words[0]):
            words = words[1:]
        elif name_of(words[0]) in PREFIX:
            if name_of(words[0]) == "command" and words[1:2] and words[1].lower() == "-v":
                return []  # only asks where a command is
            words = words[1:]
            while words and re.match(r"-|\d+[smhd]?$|[{%]\}?$", words[0]) and words[0] != "{":
                words = words[1:]
        else:
            break
    return words


def ours(target, scratchpad, powershell):
    """True when this target is clearly temporary: a full path inside this chat's scratchpad, or a named item in the temp folder."""
    if target.unsure:
        return False
    path = str(target)
    temp = Path(tempfile.gettempdir()).resolve()
    if os.name == "nt" and not powershell:  # Git Bash spells C:/ as /c/, and its /tmp is the temp folder
        path = re.sub(r"^/([a-zA-Z])/", r"\1:/", path)
        path = re.sub(r"^/tmp/", lambda _: temp.as_posix() + "/", path)
    if not Path(path).is_absolute():
        return False
    real = Path(os.path.realpath(path))  # follows links and .., so a path that leads out is seen as out
    if scratchpad and Path(scratchpad).resolve() in real.parents:
        return True
    if temp not in real.parents:
        return False
    first = real.relative_to(temp).parts[0]
    return first.lower() != "claude" and not set(first) & set("*?[")  # Temp\claude holds every chat's scratchpad


def targets_of(command, args, powershell):
    found, skip = [], False
    for arg in args:
        if skip:
            skip = False
        elif not arg.quoted and arg.startswith("-"):
            skip = powershell and arg.lower() in SETTING
        elif not (name_of(command) in WINDOWS and powershell and re.match(r"/[a-zA-Z]$", arg)):
            found.append(arg)
    return found


def git_deletes(args, ok):
    """True when this git command throws work away. ok(targets) says whether they are all temporary."""
    folder = None
    while args and args[0].startswith("-"):
        if args[0] in ("-C", "-c", "--git-dir", "--work-tree") and len(args) > 1:
            folder = args[1] if args[0] == "-C" else folder
            args = args[1:]
        args = args[1:]
    if not args:
        return False
    action, args = args[0], args[1:]
    short = "".join(a[1:] for a in args if re.match(r"-\w+$", a))
    plain = [a for a in args if not a.startswith("-")]
    if action == "push":
        return "d" in short or any(a in ("--delete", "--mirror", "--prune") or re.match(r"\+?:.", a) for a in args)
    if action == "worktree":
        return plain[:1] == ["remove"] and not ok(plain[1:])
    if folder is not None and ok([folder]):
        return False  # a repo made in the scratchpad
    if action == "clean":
        return "n" not in short and "--dry-run" not in args
    if action == "branch":
        return "d" in short.lower() or "--delete" in args
    if action == "tag":
        return "d" in short or "--delete" in args
    if action == "reset":
        return "--hard" in args
    if action == "checkout":
        return "f" in short or "--force" in args or "--" in args or "." in args or (len(plain) > 1 and "b" not in short.lower() and "--orphan" not in args)
    if action == "switch":
        return "f" in short or "--force" in args or "--discard-changes" in args
    if action == "restore":
        return not ("--staged" in args or "S" in short) or "--worktree" in args or "W" in short
    if action == "update-ref":
        return "-d" in args
    if action == "stash":
        return plain[:1] in (["drop"], ["clear"])
    if action == "rm":
        return "--cached" not in args
    return False


def deletes(words, powershell, scratchpad, depth):
    """True when this one command deletes something that isn't clearly temporary."""
    def ok(targets):
        return bool(targets) and all(ours(t, scratchpad, powershell) for t in targets)

    if any(not w.quoted and DOTNET.search(w) for w in words):  # [IO.File]::Delete(...), $file.Delete()
        return True
    words = without_prefix(words)
    if not words:
        return False
    name, args = name_of(words[0]), words[1:]
    flags = {a.lower() for a in args}
    if name in DELETE:
        return "-whatif" not in flags and not ok(targets_of(words[0], args, powershell))
    if name == "git":
        return git_deletes(args, ok)
    if name == "find":
        starts = []
        for arg in args:
            if arg.startswith(("-", "(", "!")):
                break
            starts.append(arg)
        runs = any(a in ("-exec", "-execdir", "-ok", "-okdir") and args[i + 1:] and deletes(args[i + 1:], powershell, None, depth) for i, a in enumerate(args))
        return runs or ("-delete" in args and not ok(starts))
    if name == "gh":
        return "delete" in args[:2] or (args[:1] == ["api"] and "delete" in flags) or "--delete-branch" in args or (args[:2] == ["pr", "merge"] and "-d" in args)
    if name in ("docker", "podman"):
        return any(a in ("rm", "rmi", "prune") for a in args[:2]) or ("down" in args and bool(flags & {"-v", "--volumes"}))
    if name in ("robocopy", "rsync"):
        return bool(flags & {"/mir", "/purge"}) or any(f.startswith("--delete") for f in flags)
    return False


@functools.lru_cache(maxsize=None)
def finds(text, powershell, scratchpad, depth=0):
    """True when running this text would delete something that isn't clearly temporary."""
    if depth > 5:
        return True
    try:
        pipelines, inner = read(text, powershell)
    except ValueError:  # this reader can't follow it, so ask only if it mentions a delete at all
        return bool(re.search(r"\b(?:" + "|".join(DELETE) + r")\b|\bgit\b|-delete\b", text, re.I) or CODE.search(text) or SQL.search(text))
    if any(finds(part, powershell, scratchpad, depth + 1) for part in inner):
        return True
    for pipeline in pipelines:
        if any(deletes(words, powershell, scratchpad, depth) for words in pipeline):
            return True
        names = {name_of(w[0]) for w in map(without_prefix, pipeline) if w}
        everything = [w for words in pipeline for w in words]
        if names & RUNS_TEXT and (CODE.search(" ".join(everything)) or SQL.search(" ".join(everything))):
            return True
        if names & SHELLS:  # a command handed to another shell, as an argument or through the pipe
            other = bool(names & POWERSHELL) or "cmd" in names
            handed = [w for w in everything if w.quoted]
            handed += [" ".join(words[i:]) for words in map(without_prefix, pipeline) if words and name_of(words[0]) in SHELLS for i in range(1, min(len(words), 40))]
            if any(finds(part, other, scratchpad, depth + 1) for part in handed):
                return True
    return False


def reason(given):
    """What to tell the user, or None when nothing is deleted."""
    tool, args = given["tool_name"], given.get("tool_input") or {}
    if tool == "ExitWorktree":
        return "This removes a worktree folder and its branch (rule 67)." if args.get("action") == "remove" else None
    if tool == "Monitor" and "command" not in args:
        return None  # it watches a socket
    if tool in ("Bash", "PowerShell", "Monitor", "mcp__terminal__run_in_terminal"):
        command = args["command"]
        if not finds(command, tool in ("PowerShell", "mcp__terminal__run_in_terminal"), given.get("scratchpad_dir")):
            return None
        return f"This may delete something (rule 67). Allow it only if you asked for it: {command[:300]}{'…' if len(command) > 300 else ''}"
    return f"This tool deletes or clears something (rule 67). Allow it only if you asked for it: {tool}"  # settings.json's matcher sends only delete tools here


def main():
    given = notify.hook_input()
    try:
        found = reason(given)
    except Exception as error:  # a check that breaks must ask, never wave a delete through
        found = f"The delete check could not read this call ({type(error).__name__}: {error}), so it asks to be safe (rule 67)."
    if found:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask", "permissionDecisionReason": found}}))


if __name__ == "__main__":
    main()
