"""Claude Code hook: before Claude runs a command or tool that deletes something, Claude Code asks the user first (rule 67).
Runs on PreToolUse, for every project. It answers "ask" or stays quiet, and never blocks or approves anything itself. Standard library only.

It reads the command the way the shell would: split into commands and words, with quotes understood. So `rm x` asks, while a commit
message or a grep pattern that mentions rm does not. Deletes pass without asking only when every target is a full path inside this
chat's scratchpad, or a named item in the temp folder. Anything it can't work out (a variable, a relative path, a pipe) asks.

What it can't see, so rule 67 still has to be followed there:
- a delete inside a script file or program, such as `python cleanup.py`, `npm run clean` or a git hook, or written in code in a rare way
- a delete on a website or in an app, through the browser or computer-use tools
- a file overwritten or emptied, by Write, Edit, `>`, a move or a copy over it
- connector calls that delete as part of something else, such as an artifact publish with `remove`, or a Docs batch
- a commit replaced by `git commit --amend`, `git rebase` or `git reset --keep`: git keeps the old one for a while (`git reflog`)
- work given up with `git merge --abort` or `git rebase --abort`, or by `git checkout <name>` where the name looks like a branch, such as `src`
- a command hidden on purpose, such as an alias or an encoded command, or a program this file doesn't know or that PowerShell looks up first, such
  as `& (Get-Command docker) volume rm x`. One in a variable is tried as each of the programs in UNKNOWN
- a command that git runs for you, such as with `git submodule foreach` or `git rebase --exec`, or a `$( )` in the text of an unquoted heredoc
- text for another shell that can't be split into words, such as with a single apostrophe in it, unless it holds a word like git or delete
- a few rare spellings: `if errorlevel 1 del x` in cmd, `npm x rimraf x` and a delete inside PowerShell's `@{ }`
- a chat where hooks are turned off

When this check can't run, such as with no Python, `onFailure` in settings.json stops the command. Claude Code before 2.1.295 doesn't
know that setting and carries on without asking."""
import functools
import json
import os
import re
import tempfile
import time
from pathlib import Path

import notify

SECONDS = 4  # what isn't read by then asks. Claude Code waits 10 for an answer and then stops the command without a question
DELETE = {"rm", "rmdir", "unlink", "del", "erase", "rd", "ri", "remove-item", "clear-recyclebin", "shred", "rimraf", "dropdb"}
WINDOWS = {"del", "erase", "rd", "rmdir"}  # these take /s and /q, which are not paths
POWERSHELL = {"powershell", "pwsh", "iex", "invoke-expression", "start-process", "saps"}
SHELLS = {"bash", "sh", "zsh", "cmd", "wsl", "eval", "trap", "ssh", "su", "parallel"} | POWERSHELL  # what they are given can be a command too
RUNS_TEXT = {"python", "py", "node", "deno", "bun", "perl", "ruby", "php", "psql", "mysql", "mariadb", "sqlite3", "sqlcmd", "duckdb"}
WEB = {"curl", "wget", "invoke-restmethod", "irm", "invoke-webrequest", "iwr"}
# words that come before the real command. & is PowerShell's way to call a program, and $ stands for one in a variable, such as $D volume rm x
PREFIX = {"if", "then", "else", "elif", "do", "while", "until", "!", "{", "not", "exist", "defined", "function", "&", "$", "time", "sudo", "doas", "env", "nohup", "command", "builtin",
          "exec", "xargs", "parallel", "timeout", "nice", "setsid", "stdbuf", "busybox", "npx", "bunx", "uvx", "yarn", "pnpm", "bun", "x"}
DOCKER = {"docker", "podman", "docker-compose"}
# programs that start another command after one of these words, such as `uv run python -c ...` or `docker exec db psql`
RUNNERS = DOCKER | {"uv", "poetry", "pipenv", "pdm", "hatch", "conda", "npm", "pnpm", "yarn", "bun", "$"}
RUN = {"run", "exec", "dlx"}
NAMED = DOCKER | {"exist", "defined", "function", "$"}  # these name something else first, such as a container or a file
UNKNOWN = ("docker", "git", "gh", "curl", "python")  # what a program in a variable is tried as
CODE = re.compile(r"\bos\.(?:remove|unlink|rmdir|removedirs)\b|\bfrom\s+os\s+import\b.*\bremove\b|\brmtree\b|(?<!def )\b(?:unlink|rm|rmdir)(?:Sync\b|\s*\()"
                  r"|\bfs\.(?:promises\.)?(?:rm|rmdir|unlink)\b|\b(?:File|Dir|FileUtils|Deno)\.(?:delete|rm|remove|unlink)|\bunlink\s+(?:['\"$@<]|glob\b)"
                  r"|\bDelete(?:File|Directory)\b|(?<!-)\brm\s+-\w|\bRemove-Item\b"
                  # a command that the code starts: os.system('del a'), subprocess.run(['rm', 'a'])
                  r"|\b(?:system|popen|run|call|check_\w+|exec\w*|spawn\w*|passthru)\s*\(\s*\[?[\\'\"`]+(?:" + "|".join(DELETE) + r")\b", re.I)
SQL = re.compile(r"\bdrop\s+(?:table|database|schema|(?:materialized\s+)?view|index|sequence|type|function|owned|role|user|column|extension|trigger|constraint)\s+\S"
                 r"|\btruncate\s+[\w\"]|\bdelete\s+from\b", re.I)
HINT = re.compile(r"\b(?:" + "|".join([*DELETE, *DOCKER, "git", "gh", "delete", "prune", "mir", "purge", "unregister"]) + r")\b", re.I)
DOTNET = re.compile(r"(?:::|\.)Delete(?:File|Directory)?$", re.I)
METHOD = re.compile(r"(?:-\w*x|--?(?:custom)?(?:method|request))[ =:]*delete", re.I)  # -X DELETE, -sXDELETE, --request=delete, -Method Delete
PATH = re.compile(r"^\.|[*?]|\{\}|[\\/]$|\.(?!x$)[a-z]\w*$", re.I)  # a word that is a file and not a branch: .env, *.py, src/, app.py, xargs' {}, but not release-2.x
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


HEREDOC = re.compile(r"(?<!<)<<(-?)[ \t]*(['\"]?)([^\W\d][\w.-]*)\2")  # not <<<word, and no number, since 1 << 2 is a sum


def body_of(text, heredoc):
    """(everything from the heredoc's marker to the end of its body, the body alone)."""
    line_end = text.find("\n", heredoc.end())
    if line_end < 0:
        return "", ""
    indent = r"[ \t]*" if heredoc[1] else ""
    end = re.compile("^" + indent + re.escape(heredoc[3]) + r"[ \t]*\r?$", re.M).search(text, line_end + 1)
    if not end:
        raise ValueError("a heredoc never ends")
    return text[heredoc.end():end.end()], text[line_end + 1:end.start()]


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

    def assigns():
        """True when all that PowerShell has read of this command is $x, [string]$x or $a, $b. What follows the = is a command of its own."""
        # without the & of a && $x = ... and the operators of += and ??=. Five words are plenty, since a long text can hold thousands of =
        return {w[:1] for w in (*pipelines[-1][-1][:5], word or "") if w.strip("&+?")} <= {"$", "["}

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
            i += 1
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
            if char != "&" or word is not None or pipelines[-1][-1]:  # in PowerShell x | & 'C:/a b.exe' is one pipeline
                end_pipeline()
            if char == "&":
                pipelines[-1][-1].append(Word(char))
            i += 1
        elif char.isspace() or (powershell and char == ","):
            end_word()
            i += 1
        elif powershell and char == "=" and assigns():
            end_pipeline()
            i += 1
        else:
            unsure = unsure or char in "$~{"
            word = (word or "") + char
            i += 1
    end_word()
    return pipelines, inner


def name_of(word):
    """The program's name, without its folder, .exe or version: python for C:/Python/python3.13.exe, rimraf for rimraf@5."""
    name = re.sub(r"(?:@.*|\.(?:exe|cmd|bat))$", "", re.split(r"[\\/]", word)[-1].lower(), flags=re.S)
    return re.sub(r"^(python|perl|ruby|php)[\d.]+$", r"\1", name)


def places(words):
    """Where the first word that isn't a flag, a number or X=1 can be. The word after a flag can be that flag's value, so then the next one counts too."""
    for i, word in enumerate(words):
        if not re.match(r"-|\w+=|[\d.]+[smhd]?$", word):
            yield i
            if not word.unsure and not (i and re.fullmatch(r"-[\w-]*[a-z]", words[i - 1], re.I)):  # -n1, -0 and --with=x hold their value
                return


def started(words, powershell):
    """Every command that these words can start: their own, and the one behind X=1, sudo, then, xargs -0, uv run, docker exec db and the like."""
    found, starts = {}, [0]
    for at in starts:  # the list grows on the way: sudo env rm x
        while at < len(words) and re.match(r"\w+=", words[at]):
            at += 1
        if at >= len(words) or at in found:
            continue
        name, after = name_of(words[at]), at + 1
        if name[:1] in ("", "$") and (at or not powershell):  # PowerShell starts $x only after &
            name = "$"
        if name in DELETE and at and after == len(words) and words[at - 1] != "&" and not {"xargs", "parallel"} & set(found.values()):
            continue  # with nothing to delete it is another command's word, as in command -v rm or pytest -k rm. xargs hands it something
        found[at] = name
        if len(found) * len(words) > 20000:  # each place looks at all the words behind it. A real command reaches about 200
            raise ValueError("too many places where a program can start")
        if name == "find":
            starts += [i + 1 for i in range(after, len(words)) if words[i] in ("-exec", "-execdir", "-ok", "-okdir")]
        if name in RUNNERS and RUN & set(words[after:]):
            after = next(i for i in range(after, len(words)) if words[i] in RUN) + 1
        elif name not in PREFIX:
            continue
        for place in places(words[after:]):
            starts += [after + place, after + place + 1] if name in NAMED else [after + place]
    adds = {"xargs", "parallel"} & set(found.values()) and not any("{}" in word for word in words)
    unseen = [Word("./*")] if adds else []  # what these add at the end: files nobody sees here
    return [[program, *words[at + 1:], *unseen] for at, name in found.items() for program in (map(Word, UNKNOWN) if name == "$" else [words[at]])]


def ours(target, scratchpad, powershell):
    """True when this target is clearly temporary: a full path inside this chat's scratchpad, or a named item in the temp folder."""
    if target.unsure or re.match(r"[\\/]{2}", target):  # \\server\x is on another computer. Only looking there would connect to it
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
    """True when this git command throws work away, commits that only one branch holds included. ok(targets) says whether they are all temporary."""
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
    force, dry = "f" in short or "--force" in args, any(re.fullmatch(r"-[^\Weon]*n\w*", a) for a in args) or "--dry-run" in args  # not the n of -enode_modules
    if action == "push":
        return not dry and ("d" in short or "f" in short or any(a in ("--delete", "--mirror", "--prune") or a.startswith("--force") or re.match(r"\+|:.", a) for a in args))
    if action == "worktree":
        return plain[:1] == ["remove"] and not ok(plain[1:])
    if folder is not None and ok([folder]):
        return False  # a repo made in the scratchpad
    new_branch = bool(set(short) & set("bt")) or "--track" in args or "--orphan" in args
    fetches = any(re.match(r"\+?[^:]+:(?!//|refs/remotes/)", a) and (force or a.startswith("+")) for a in plain)  # +main:main moves a branch of ours
    return {
        "branch": force or bool(set(short) & set("dDMC")) or "--delete" in args,
        "checkout": force or "B" in short or "--" in args or (not new_branch and (len(plain) > 1 or any(map(PATH.search, plain)))),
        "checkout-index": force,
        "clean": not dry,
        "fetch": fetches,
        "filter-branch": True,
        "filter-repo": True,
        "gc": any(a.startswith("--prune=") for a in args),  # with prune and reflog: what takes the way back away
        "notes": plain[:1] in (["remove"], ["prune"]),
        "prune": not dry,
        "pull": fetches,
        "read-tree": "--reset" in args,
        "reflog": plain[:1] in (["expire"], ["delete"]),
        "reset": "--hard" in args or "--merge" in args,
        "restore": not ("--staged" in args or "S" in short) or "--worktree" in args or "W" in short,
        "rm": "--cached" not in args and not dry,
        "stash": plain[:1] in (["drop"], ["clear"]),
        "submodule": plain[:1] == ["deinit"] and force,
        "switch": force or "C" in short or "--force-create" in args or "--discard-changes" in args,
        "tag": force or "d" in short or "--delete" in args,
        "update-ref": True,
    }.get(action, False)


def web_deletes(args):
    """True when a request's method is DELETE, as one word (-XDELETE) or two (-X DELETE)."""
    return any(METHOD.fullmatch(part) for part in [*args, *map(" ".join, zip(args, args[1:]))])


def gh_deletes(args):
    """True when this GitHub command deletes something there, or moves a branch with force."""
    words = [a.lower() for before, a in zip(["", *args], args) if not a.startswith("-") and before not in ("-R", "--repo")]
    if words[:1] == ["api"]:
        return web_deletes(args) or any(a.endswith("force=true") or re.search(r"\bmutation\b.*\b(?:(?:delete|remove|clear|unlink)[A-Z]|force:\s*true)", a, re.S) for a in args)
    if words[:2] == ["repo", "sync"]:
        return "--force" in args
    if words[:2] in (["pr", "merge"], ["pr", "close"]) and any(re.match(r"-\w*d", a) and not a.quoted for a in args):
        return True
    level = 3 if words[:2] in (["repo", "deploy-key"], ["repo", "autolink"]) else 2  # gh release delete, gh project item-delete, gh repo deploy-key delete
    if any(re.match(r"--delete-branch(?!-|=[0f])", a) for a in args):  # =false keeps the branch
        return True
    return any(re.search(r"(?:^|-)(?:delete|remove)(?:$|-)", w) for w in words[:level])


def docker_deletes(args):
    """True for docker rm, docker volume rm, docker system prune and the like, for docker compose down with its volumes or images and for
    podman system reset, which empties everything."""
    own = set(args[:next((i for i, a in enumerate(args) if a in RUN), len(args))])  # after these come another program's words
    if {"rm", "rmi", "remove", "prune"} & own or "reset" in own and {"system", "machine"} & own:
        return True
    return "down" in args and any(a in ("-v", "--volumes") or a.startswith("--rmi") for a in args)


def deletes(words, powershell, scratchpad):
    """True when this one command deletes something that isn't clearly temporary."""
    def ok(targets):
        return bool(targets) and all(ours(t, scratchpad, powershell) for t in targets)

    if any(not w.quoted and DOTNET.search(w) for w in words):  # [IO.File]::Delete(...), $file.Delete()
        return True
    name, args = name_of(words[0]), words[1:]
    flags = {a.lower() for a in args}
    if name in DELETE:
        return "-whatif" not in flags and not ok(targets_of(words[0], args, powershell))
    if name in ("%", "foreach-object"):  # Get-Item x | % Delete
        return "delete" in flags
    if name == "git":
        return git_deletes(args, ok)
    if name == "find":
        starts = []
        for arg in args:
            if arg.startswith(("-", "(", "!")):
                break
            starts.append(arg)
        return "-delete" in args and not ok(starts)
    if name == "gh":
        return gh_deletes(args)
    if name in WEB:
        return web_deletes(args)
    if name in DOCKER:
        return docker_deletes(args)
    if name == "wsl":
        return "--unregister" in flags
    if name in ("robocopy", "rsync"):
        return bool(flags & {"/mir", "/purge", "//mir", "//purge"}) or any(re.match(r"--del(?:ete|$)", f) for f in flags)
    return False


def any_deletes(pipeline, powershell, scratchpad, depth):
    """True when a command in this pipeline, or one that it starts, deletes something that isn't clearly temporary."""
    commands = [command for words in pipeline for command in started(words, powershell)]
    if any(deletes(command, powershell, scratchpad) for command in commands):
        return True
    names, everything = {name_of(command[0]) for command in commands}, [w for words in pipeline for w in words]
    if names & RUNS_TEXT and (CODE.search(" ".join(everything)) or SQL.search(" ".join(everything))):
        return True
    if not names & SHELLS:
        return False
    # a command handed to another shell, as an argument or through the pipe
    other = bool(names & POWERSHELL) or "cmd" in names
    handed = [w for w in everything if w.quoted]
    handed += [" ".join(command[i:]) for command in commands if name_of(command[0]) in SHELLS for i in range(1, min(len(command), 40))]
    return any(finds(part, other, scratchpad, depth + 1) for part in handed)


@functools.lru_cache(maxsize=None)
def finds(text, powershell, scratchpad, depth=0):
    """True when running this text would delete something that isn't clearly temporary, and when it is too deep or too long to follow."""
    if depth > 5 or time.monotonic() > LATEST:
        return True
    try:
        pipelines, inner = read(text, powershell)
        return any(finds(part, powershell, scratchpad, depth + 1) for part in inner) or any(any_deletes(pipeline, powershell, scratchpad, depth) for pipeline in pipelines)
    except ValueError:  # this check can't follow it. What another shell is given can also be plain text, such as "it's done"
        return not depth or bool(HINT.search(text) or CODE.search(text) or SQL.search(text))


def reason(given):
    """What to tell the user, or None when nothing is deleted."""
    global LATEST
    LATEST = time.monotonic() + SECONDS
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
