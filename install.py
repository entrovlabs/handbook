"""Sets up the Handbook for this person. Rerun after every git pull. Standard library only.

Run: python install.py
Copies the rule, guide, hook and night mode files into ~/.claude, adds the hook and memory settings, takes out the files and settings that the Handbook
dropped since the last run, turns on git's fetch.prune (rule 70), offers the Claude CLI and the plugins of rule 31a, and makes sure the personal ~/.claude/CLAUDE.md imports the Handbook. It never
writes over a person's own files: any that has one of our names moves to a dated folder first, and a personal CLAUDE.md without the import gets
a line to add, never a change.
To stop using the Handbook: python install.py --uninstall"""
import argparse
import codecs
import contextlib
import copy
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
COPIED = ["rules/ui.md", "guides/documents.md", "guides/emails.md", "team.md", "guides/design-artifacts.md", "guides/decks.md",
          "guides/releasing.md", "guides/audits.md", "guides/rare-rules.md", "guides/backups.md", "guides/collaborations.md", "guides/collaborations/README.md", "guides/collaborations/ROADMAP.md",
          "guides/collaborations/AGENTS.md", "guides/collaborations/CLAUDE.md", "guides/tools/draw_artifact.py",
          "hooks/repo_status.py", "hooks/handbook_check.py", "hooks/notify.py", "hooks/ask_before_delete.py",
          "guides/project/CLAUDE.md", "guides/project/docs/project/roadmap.md", "guides/project/docs/project/risks.md",
          "guides/project/docs/project/security.md",
          "guides/project/docs/phases/phase-1-topic-plan.md",
          "skills/night-mode/.claude-plugin/plugin.json", "skills/night-mode/hooks/hooks.json", "skills/night-mode/hooks/register.tsx",
          "skills/night-mode/hooks/words.ts", "skills/night-mode/types/index.d.ts"]
# What an older Handbook installed and this one no longer has: moved out, or a rule file would keep loading in every chat.
REMOVED = []
RECORD = "handbook-installed.txt"  # the commit install.py last ran at, which hooks/handbook_check.py compares with the folder, then the files it put here
BACKUP = "settings.before-Handbook.json"
OLDEST_PYTHON = (3, 11)  # the oldest one the hooks are tested on, as the README says
# The Claude CLI and the two plugins every chat expects (rule 31a), from the makers' own lists. Step 7 of both READMEs shows the commands too.
ADD_CLI = "irm https://claude.ai/install.ps1 | iex"
ADD_PLUGINS = {"superpowers": "claude plugin install superpowers --marketplace obra/superpowers-marketplace",
               "ui-ux-pro-max": "claude plugin install ui-ux-pro-max --marketplace nextlevelbuilder/ui-ux-pro-max-skill"}
MAKERS = {"superpowers": "superpowers-marketplace", "ui-ux-pro-max": "ui-ux-pro-max-skill"}  # what Claude Code calls those lists
PERSONAL = """{imports}

# Personal preferences
- **Me:** [your name], [your role] in ~/.claude/team.md. Emails and covers sign as you.

Add your own below, such as your editor and how much explanation you like.
"""


def hooks_in(group):
    """The hooks of one group. A person's settings can hold null where a list belongs."""
    return (group or {}).get("hooks") or []


def merged(settings, wanted):
    """The person's settings plus the Handbook's; nothing of theirs is removed, and no hook is added twice."""
    out = copy.deepcopy(settings)  # a shallow copy shared the hooks lists, so a new hook looked like no change and was never saved
    out.update({k: v for k, v in wanted.items() if k not in ("hooks", "permissions")})
    permissions = out["permissions"] = out.get("permissions") or {}
    for kind, rules in wanted.get("permissions", {}).items():  # lists of rules, so ours join theirs
        theirs = permissions[kind] = permissions.get(kind) or []
        theirs += [rule for rule in rules if rule not in theirs]
    hooks = out["hooks"] = out.get("hooks") or {}
    for event, groups in wanted.get("hooks", {}).items():
        present = hooks[event] = hooks.get(event) or []
        for group in groups:
            ours = {h.get("command") for h in hooks_in(group)}
            # an older copy of this hook (same command, other settings) is replaced in place, never kept beside the new one
            old = next((i for i, g in enumerate(present) if ours & {h.get("command") for h in hooks_in(g)}), None)
            if old is None:
                present.append(group)
            else:  # a hook of their own in the same group keeps its place and its matcher
                rest = [h for h in hooks_in(present[old]) if h.get("command") not in ours]
                present[old:old + 1] = [group] + ([{**present[old], "hooks": rest}] if rest else [])
    return out


def settings_in(path):
    """The settings in this file, {} without one. utf-8-sig skips the byte-order mark that Windows PowerShell 5.1 adds."""
    try:
        return json.loads(path.read_text("utf-8-sig")) if path.exists() else {}
    except ValueError as error:
        raise SystemExit(f"{path} is not valid JSON ({error}). Nothing was changed. Fix that file, then run this again.")


def save(path, settings):
    path.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n", "utf-8")


def commands(settings, event=None):
    """The command of every hook in these settings, or only of those for one event."""
    hooks = settings.get("hooks") or {}
    return {h.get("command") for groups in ([hooks.get(event)] if event else hooks.values()) for g in groups or [] for h in hooks_in(g)}


def installed(home):
    """True when this laptop has the Handbook already. An install from before the record existed is known by its hooks."""
    return (home / RECORD).exists() or bool(commands(settings_in(home / "settings.json")) & commands(settings_in(HERE / "settings.json")))


def put_here(home):
    """The files the last install put in home, or None when nothing says which. A record from before it listed them has only the commit."""
    if not (home / RECORD).exists():
        return None
    commit, *names = (home / RECORD).read_text("utf-8").split("\n")
    if names:
        return names
    then = subprocess.run(["git", "ls-tree", "-r", "--name-only", commit], cwd=HERE, capture_output=True, text=True)
    return [name for name in COPIED + REMOVED if name in then.stdout.splitlines()] if then.returncode == 0 else None


def names_of_ours(ours):
    """Every file name to look for: today's, the dropped ones and what the last install put here, such as from a version that was taken back."""
    return list(dict.fromkeys([*COPIED, *REMOVED, *(ours or ())]))


def settings_then(home, gone, theirs=()):
    """The Handbook's settings at the last install, as far as git can say. Always with the hooks in home that start a file in gone, since one left
    behind without its file blocks every command. The commands in theirs are the person's own."""
    then, now = {}, settings_in(home / "settings.json")
    with contextlib.suppress(OSError, ValueError):  # no record, no git, or a commit it doesn't know. ./ is this folder, also inside another repo
        commit = (home / RECORD).read_text("utf-8").split("\n")[0]
        then = json.loads(subprocess.run(["git", "show", f"{commit}:./settings.json"], cwd=HERE, capture_output=True, text=True, encoding="utf-8").stdout)
    for event in now.get("hooks") or {}:
        for command in commands(now, event) - set(theirs):
            starts = re.search(r"/\.claude/(hooks/[\w.-]+)", str(command).replace("\\", "/"))
            if starts and starts[1] in gone and "CLAUDE_PROJECT_DIR" not in command:  # that one is in a project's own .claude
                then.setdefault("hooks", {}).setdefault(event, []).append({"hooks": [{"command": command}]})
    return then


def settings_before(home):
    """The person's settings from before the Handbook, {} without any. A copy with our hooks isn't theirs: an older install.py could save ours."""
    found = settings_in(home / BACKUP)
    return {} if commands(found) & commands(settings_in(HERE / "settings.json")) else found


def unchanged(home, name):
    """True when this file in home is exactly the Handbook's."""
    return name in COPIED and (home / name).is_file() and (home / name).read_bytes() == (HERE / name).read_bytes()


def dated(home, name):
    """A folder that isn't there yet: name with today's date, then -2 and on, so a second run that day never writes over the first one's files."""
    folder, n = home / f"{name}-{datetime.date.today().isoformat()}", 1
    while folder.exists():
        n += 1
        folder = home / f"{name}-{datetime.date.today().isoformat()}-{n}"
    return folder


def say_gone(home, text):
    """Names each import of a CLAUDE.md that isn't there any more, such as the Handbook's own line after its folder moved."""
    for line in text.splitlines():
        if line.startswith("@") and line.strip().endswith("CLAUDE.md") and not (home / os.path.expanduser(line[1:].strip().replace("\\ ", " "))).exists():
            print(f"This line in {home / 'CLAUDE.md'} leads nowhere. If it was the Handbook's old place, take it out yourself:\n{line.strip()}")


def install(home):
    path = home / "settings.json"
    settings, wanted = settings_in(path), settings_in(HERE / "settings.json")  # first: a broken file stops here, before anything changes
    first, ours = not installed(home), put_here(home)
    gone = [name for name in names_of_ours(ours) if name not in COPIED]
    lean = unmerged(settings, settings_then(home, gone), settings_before(home), wanted)  # without what the Handbook has taken back
    new = merged(lean, wanted)
    if first and path.exists() and not (home / BACKUP).exists():
        shutil.copyfile(path, home / BACKUP)
    if lean != settings:  # before any file moves: a hook without its file would block every command
        save(path, lean)
    there = [name for name in names_of_ours(ours) if (home / name).is_file() and not unchanged(home, name)]
    # rule 67: a file with one of our names that we never put there is the person's own. One that the Handbook dropped, or that nothing
    # says anything about, is moved as well but not put back
    own = there if first else [name for name in there if name in COPIED and ours is not None and name not in ours]
    unsure = [name for name in there if name not in own and (name not in COPIED or ours is None)]
    for names, kind, after in ((own, "before-handbook", " An uninstall puts them back."), (unsure, "handbook-removed", "")):
        folder = dated(home, kind)
        for name in names:
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(home / name), folder / name)
        if names:
            print(f"Moved out of the Handbook's way, to {folder}: {', '.join(names)}.{after}")
    for name in COPIED:
        target = home / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(HERE / name, target)
    if new != lean:
        save(path, new)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=HERE, capture_output=True, text=True)
    # after the files and settings, so an install cut short is never recorded as done. A download without git has no commit: an empty first line
    (home / RECORD).write_text("\n".join([head.stdout.strip(), *COPIED]), "utf-8")
    if new.get("disableAllHooks"):
        print(f'Every hook is switched off: {path} has "disableAllHooks": true. Nothing asks before a delete until you take that line out.')

    line = "@" + (HERE / "CLAUDE.md").as_posix().replace(" ", "\\ ")  # Claude's imports need spaces escaped
    personal = home / "CLAUDE.md"
    if not personal.exists():
        personal.write_text(PERSONAL.format(imports=line), "utf-8")
    text = personal.read_text("utf-8-sig", errors="replace")
    say_gone(home, text)
    if line not in text:
        print(f"One step is left. Your own {personal} is never changed, so add this line at its top and remove any rules now in the Handbook. "
              f"Until then no chat loads the Handbook:\n{line}")
        return False
    print(f"Handbook installed in {home}. Start a new chat to load it.")
    return True


def unmerged(settings, wanted, before, still={}):
    """The person's settings without the Handbook's: its hooks go, found by command as merged() does, its permission rules go unless
    before (the settings from before the Handbook) had them, and its other keys go back to their value in before, or go if it had none.
    With still, a newer Handbook's settings, only what that no longer has goes."""
    out = copy.deepcopy(settings)
    hooks = out.get("hooks") or {}
    for event in list(hooks):
        ours = commands(wanted, event) - commands(still, event)
        if not ours & commands(out, event):
            continue  # one without ours stays exactly as it is
        left = [(g, [h for h in hooks_in(g) if h.get("command") not in ours]) for g in hooks[event]]
        hooks[event] = [{**g, "hooks": rest} if rest else g for g, rest in left if rest or not hooks_in(g)]  # an empty group was theirs already
        if not hooks[event]:
            del hooks[event]
    if "hooks" in out and not out["hooks"]:
        del out["hooks"]
    permissions = out.get("permissions") or {}
    for kind, rules in wanted.get("permissions", {}).items():
        stays = [rule for known in (before, still) for rule in (known.get("permissions") or {}).get(kind) or []]
        permissions[kind] = [rule for rule in permissions.get(kind) or [] if rule not in rules or rule in stays]
        if not permissions[kind]:
            del permissions[kind]
    if "permissions" in out and not permissions:
        del out["permissions"]
    for key in wanted:
        if key not in ("hooks", "permissions", *still):
            out.pop(key, None)
            if key in before:
                out[key] = before[key]
    return out


def uninstall(home, ask=input):
    """Undoes install(): asks first, then takes the Handbook's settings and import line out, moves its files to a dated folder, so nothing is
    deleted (rule 67), and puts back the files the first install moved aside. Returns False when the person says no."""
    path = home / "settings.json"
    settings, wanted, before = settings_in(path), settings_in(HERE / "settings.json"), settings_before(home)
    here, ours = installed(home), put_here(home)  # after an uninstall what is left is the person's own, even where it looks like ours
    gone = COPIED + REMOVED if ours is None else ours
    new = unmerged(unmerged(settings, settings_then(home, gone, commands(before)), before), wanted, before) if here else settings
    line = "@" + (HERE / "CLAUDE.md").as_posix().replace(" ", "\\ ")
    personal = home / "CLAUDE.md"
    lines = personal.read_bytes().splitlines(keepends=True) if personal.exists() else []  # bytes, so their own lines stay exactly as they are
    kept = [x for x in lines if x.removeprefix(codecs.BOM_UTF8).strip() != line.encode()]
    files = [n for n in names_of_ours(ours) if (home / n).is_file() and (here and (ours is None or n in ours) or unchanged(home, n))]
    files += [n for n in (RECORD, BACKUP) if (home / n).is_file()]
    moved = dated(home, "handbook-removed")
    # an install that was cut short leaves files of ours, which the next one takes for the person's: so the oldest copy of a name is theirs
    # shortcut: sorted by name, so a tenth folder of one day comes before the second. Each copy stays in its folder, so nothing is lost
    folders = sorted(home.glob("before-handbook-*"), reverse=True)
    oldest = {old.relative_to(folder).as_posix(): old for folder in folders for old in folder.rglob("*") if old.is_file()}
    back = [(old, name) for name, old in oldest.items() if name in files or not (home / name).exists()]
    plan = []
    if new != settings:
        plan.append(f"- {path}: remove the Handbook's hooks and settings")
    if kept != lines:
        plan.append(f"- {personal}: remove the line {line}")
    if files:
        plan.append(f"- move to {moved}: " + ", ".join(files))
    if back:
        plan.append("- put back your own files from before the Handbook: " + ", ".join(name for _, name in back))
    say_gone(home, b"".join(kept).decode("utf-8-sig", errors="replace"))
    if not plan:
        print(f"Nothing of the Handbook is left in {home}.")
        return True
    leave = ("Left as they are: git's fetch.prune setting (undo: git config --global --unset fetch.prune), your own lines in "
             f"{personal}, and the Handbook folder {HERE}. Delete that folder yourself if you want it gone.")
    try:
        yes = ask("This will:\n" + "\n".join(plan) + f"\n{leave}\nGo ahead? [y/N] ").strip().lower() in ("y", "yes")
    except EOFError:  # nobody is there, such as when Claude runs this
        yes = print("\nNobody answered. Run this yourself in a terminal.")
    if not yes:
        print("Nothing changed.")
        return False
    if new != settings:  # first, so the hooks stop running before their files move
        save(path, new)
    if kept != lines:
        personal.write_bytes(b"".join(kept))
    for source, target in [(home / name, moved / name) for name in files] + [(old, home / name) for old, name in back]:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(source), target)
        folder = source.parent
        # a folder left empty goes, but never a link to one of theirs. Python calls a Windows junction no symlink, so compare where it leads
        while folder != home and folder.resolve() == folder.parent.resolve() / folder.name and not any(folder.iterdir()):
            folder.rmdir()
            folder = folder.parent
    print(f"Handbook removed. Its files are in {moved}. Start a new chat to stop loading it.")
    return True


def not_ready(which=shutil.which):
    """What is missing here, in plain words, or None. The hooks start with the command python, which can be another one than the Python running this."""
    oldest = ".".join(map(str, OLDEST_PYTHON))
    if which("git") is None:
        return "Git is missing."
    said = ""
    with contextlib.suppress(OSError, TypeError):  # there is no python, or only Windows' link to its Store
        said = subprocess.run([which("python"), "--version"], capture_output=True, text=True).stdout.strip()
    found = re.match(r"Python (\d+)\.(\d+)", said)
    if found is None:
        return f"The hooks start with the command python, which doesn't start Python here. They need Python {oldest} or newer."
    if (int(found[1]), int(found[2])) < OLDEST_PYTHON:
        return f"The hooks start with the command python, which starts {said} here. They need Python {oldest} or newer."
    return None


def check_hooks():
    """Stops when a hook in this folder doesn't work. Installed, a broken delete check would block every command Claude gives, or let every
    delete through, so it is tried on both kinds, started as Claude Code does."""
    for name in [name for name in COPIED if name.endswith(".py")]:
        try:
            compile((HERE / name).read_bytes(), name, "exec")
        except SyntaxError as error:  # such as a merge that isn't finished
            raise SystemExit(f"{HERE / name} can't run (line {error.lineno}: {error.msg}). Nothing was changed. Fix that file, then run this again.")
    hook = HERE / "hooks" / "ask_before_delete.py"
    harmless = 'git status; gh pr list; docker ps; curl x; find . -name x; bash -c "psql -c 1"'
    for command, wanted in ((harmless, ""), (f"{harmless}; rm x", "This may delete something")):
        given = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})
        done = subprocess.run([shutil.which("python"), str(hook)], input=given, capture_output=True, text=True)
        if done.returncode or bool(done.stdout) != bool(wanted) or wanted not in done.stdout:
            said = (done.stderr or done.stdout or "it lets a delete through").strip().splitlines()[-1]
            raise SystemExit(f"{hook} doesn't work ({said}). Nothing was changed. Fix it or the notify.py beside it, then run this again.")


def prune_on_fetch():
    """Every fetch clears origin/... entries whose branch is gone from GitHub (rule 70). Local branches stay."""
    subprocess.run(["git", "config", "--global", "fetch.prune", "true"], check=True)


def powershell(command, run=subprocess.run, exe="", **options):
    """Runs this in Windows PowerShell. PowerShell 7's module folders would break it there, so they stay out. The path of a program goes in as a
    variable, so nothing in it is read as a command."""
    env = {**{k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}, "CLAUDE_EXE": str(exe)}
    return run(["powershell", "-NoProfile", "-Command", command], env=env, **options)


def signed_by_anthropic(exe, run=subprocess.run):
    """True when Windows finds Anthropic's signature on this program and the program unchanged since."""
    look = "$s = Get-AuthenticodeSignature -LiteralPath $env:CLAUDE_EXE; $s.Status; $s.SignerCertificate.Subject"
    try:
        said = powershell(look, run, exe, capture_output=True, text=True, errors="replace").stdout.splitlines()
    except OSError:  # no PowerShell, so nothing is confirmed
        return False
    return said[:1] == ["Valid"] and 'O="Anthropic, PBC"' in "".join(said[1:2])


def plugins_there(claude, run=subprocess.run):
    """The plugins this person has in every project, each id with what Claude Code says of it, or None when it can't say. Those synced from a
    Claude account count, and so does one that they switched off themselves."""
    try:
        rows = json.loads(run([claude, "plugin", "list", "--json"], capture_output=True, text=True, encoding="utf-8", timeout=60).stdout)
        return {row["id"]: row for row in rows if row["id"].split("@") and row.get("scope") not in ("project", "local")}  # those are for one project only
    except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.TimeoutExpired):
        return None


def newest(claude, name, run=subprocess.run):
    """The version of this plugin in its maker's list, fetched just now, or None when that can't be read."""
    try:
        # no pipes: with them the time limit would still wait for a git that hangs behind Claude Code
        if run([claude, "plugin", "marketplace", "update", MAKERS[name]], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60).returncode:
            return None
        lists = json.loads(run([claude, "plugin", "marketplace", "list", "--json"], capture_output=True, text=True, encoding="utf-8", timeout=60).stdout)
        folder = next(row["installLocation"] for row in lists if row["name"] == MAKERS[name])
        rows = json.loads(Path(folder, ".claude-plugin", "marketplace.json").read_text("utf-8"))["plugins"]
        return next(row["version"] for row in rows if row["name"] == name)
    except (OSError, ValueError, TypeError, KeyError, StopIteration, RecursionError, subprocess.TimeoutExpired):
        return None


def numbers(version):
    """7.10.0 as [7, 10, 0, 0], so it comes after 7.9.0 and is the same as 7.10. Nothing for anything else, which then is never shown or compared."""
    if not isinstance(version, str) or not re.fullmatch(r"[0-9]{1,9}(\.[0-9]{1,9}){0,3}", version):
        return []
    return [*map(int, version.split(".")), 0, 0, 0][:4]


def add_tools(ask=input, which=shutil.which, run=subprocess.run, home=None):
    """Offers the Claude CLI and the plugins that aren't here yet, and a newer version of a plugin from its maker's list, since Claude Code
    doesn't update those by itself. Each runs only after a yes to its exact command (rule 68). Returns the commands still to run by hand.
    None of this can make the Handbook's own install fail."""
    def agreed(what, command, verb="Install"):
        try:
            return ask(f"{what} This {verb.lower()}s it:\n  {command}\n{verb} it now? [y/N] ").strip().lower() in ("y", "yes")
        except (EOFError, KeyboardInterrupt):  # nobody is there, such as when Claude runs this, or they pressed Ctrl+C
            print()
            return False

    def works(start):
        with contextlib.suppress(OSError):  # such as no PowerShell
            return start().returncode == 0
        return False

    everything = [ADD_CLI, *ADD_PLUGINS.values()]
    own = (home or Path.home()) / ".local" / "bin" / "claude.exe"  # where Anthropic's installer puts it, without adding that folder to PATH
    claude = which("claude") or (str(own) if own.exists() else None)
    if claude is None:
        if not agreed("The Claude CLI isn't on this laptop.", ADD_CLI):
            return everything
        if not works(lambda: powershell(ADD_CLI, run)) or not own.exists():
            print("The Claude CLI wasn't installed. Any error it gave stands above.")
            return everything
        claude = str(own)
    # at every run, or a rerun would start one that failed this. npm's claude.cmd is a script, which nobody signs
    if claude.lower().endswith(".exe") and not signed_by_anthropic(claude, run):
        print(f"Windows can't confirm that Anthropic signed {claude}, so it wasn't used. Don't start it. Ask the Handbook's owner first.")
        return everything
    if which("claude") is None:
        print("If a new terminal doesn't know the command claude, run this once in PowerShell, then open another one:\n"
              "  [Environment]::SetEnvironmentVariable('PATH', [Environment]::GetEnvironmentVariable('PATH', 'User') + "
              "\";$env:USERPROFILE\\.local\\bin\", 'User')")
    there = plugins_there(claude, run)
    if there is None:
        print("The Claude CLI couldn't list its plugins, so nothing was added. It may be too old: run claude update, then this again.")
        return list(ADD_PLUGINS.values())
    left = []
    for name, command in ADD_PLUGINS.items():
        if name in {plugin.split("@")[0] for plugin in there}:
            made = f"{name}@{MAKERS[name]}"
            has = there.get(made, {})
            if has.get("scope") != "user" or has.get("enabled") is False:
                continue  # synced from a Claude account, from Anthropic's list, set by a company or switched off: not ours to update
            new, command = newest(claude, name, run), f"claude plugin update {made} --scope user"
            if not numbers(new):
                print(f"install.py couldn't check for a newer version of the plugin {name}. That is no problem now. The next run tries again.")
            elif [] < numbers(has.get("version")) < numbers(new):
                if not agreed(f"The plugin {name} can go from {has['version']} to {new}.", command, "Update"):
                    left.append(command)
                elif not works(lambda: run([claude, *command.split()[1:]])):
                    print(f"The plugin {name} wasn't updated. Any error it gave stands above.")
                    left.append(command)
            continue
        if not agreed(f"The plugin {name} isn't on this laptop.", command):
            left.append(command)
        elif not works(lambda: run([claude, *command.split()[1:]])):
            print(f"The plugin {name} wasn't installed. Any error it gave stands above. An old Claude CLI can be the reason: run claude update.")
            left.append(command)
    return left


def by_hand(left):
    """The commands still to run, one per line. The plugins need the CLI, so its line comes first."""
    return "".join(f"\n    {command}" for command in left)


def next_steps(left=(ADD_CLI, *ADD_PLUGINS.values())):
    """The README's laptop steps that only the person can do, printed after the first install. Step 7 only names what is left of it.
    Reprint: python install.py --next-steps"""
    plugins = ("- step 7: add or update the Superpowers and UI/UX Pro Max plugins and the Claude CLI they install with, in PowerShell:"
               f"{by_hand(left)}\n") if left else ""
    return ("Still to do yourself, from the README's Set Up a Laptop section:\n"
            "- step 6: put your name and role in the Me: line of ~/.claude/CLAUDE.md, or add that line\n"
            f"{plugins}"
            "- step 8: add the Google Drive connector in the Claude app\n"
            "- step 9: run /auto-mode-setup in Claude Code and give it the facts the README lists\n"
            "Then start a new chat. To see this list again: python install.py --next-steps")


def popup_help(send):
    """What to print about the Windows pop-ups (rule 71), after sending a test one if asked. It never waits for an answer."""
    if not send:
        return "Missing the Handbook's pop-ups? Run: python install.py --test-popup"
    sys.path.insert(0, str(HERE / "hooks"))
    import notify
    notify.popup("Handbook Test", "Did This Pop-Up Show?", "If So, Nothing More to Do")
    return ("A test pop-up was just sent. Did you see it? If not, open Settings > System > Notifications, turn off Do not disturb and "
            "allow Windows PowerShell (rule 71), then run: python install.py --test-popup")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=Path.home() / ".claude", help="where Claude's settings live")
    parser.add_argument("--test-popup", action="store_true", help="also send a test pop-up, as the first install does")
    parser.add_argument("--uninstall", action="store_true", help="stop using the Handbook: undo this install, after asking")
    parser.add_argument("--yes", action="store_true", help="with --uninstall: don't ask first")
    parser.add_argument("--next-steps", action="store_true", help="only list the setup steps you do yourself")
    args = parser.parse_args()
    if args.next_steps:
        raise SystemExit(print(next_steps()))
    if args.uninstall:
        raise SystemExit(0 if uninstall(args.home, (lambda text: print(text) or "y") if args.yes else input) else 1)
    problem = not_ready()
    if problem:
        raise SystemExit(f"{problem} Nothing was changed. Do step 1 of the README's Set Up a Laptop section, then run this again in a new terminal.")
    check_hooks()
    home, first = args.home, not installed(args.home)
    done = install(home)
    prune_on_fetch()
    if os.name == "nt":
        print(popup_help(first or args.test_popup))
    left = add_tools() if os.name == "nt" else [*ADD_PLUGINS.values()]  # ADD_CLI is for Windows PowerShell
    if first:  # also when the import line is still to add, since a rerun doesn't list them
        print(next_steps(left))
    elif left:
        print(f"Still to add or update, in PowerShell (step 7 of the README):{by_hand(left)}")
    raise SystemExit(0 if done else 1)
