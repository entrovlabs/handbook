"""Run: python test_night_mode.py (no pytest needed). Checks the night mode mod: what it can touch, that install.py puts it in place and
takes it out again, and its own tests. Those run inside Claude Code, so without it here they are skipped, and this says so."""
import contextlib
import io
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from install import COPIED, HERE, install, uninstall

MOD = HERE / "skills" / "night-mode"
OLDEST = (2, 1, 346)  # the oldest Claude Code it was tested on, as the README says
code = "".join(p.read_text("utf-8") for p in sorted((MOD / "hooks").glob("*.ts*")))

# It draws its bar, keeps its own values, sends the night text on the person's own press and says no. It has no way to a file, a program or the
# network, and no question gets a yes. Whoever adds a new kind of call has to add it here too, so none comes in by accident.
MAY = {"clock.after", "clock.every", "clock.now", "clock.sleep", "command.register", "env.get", "prompt.fill", "prompt.read", "prompt.submit", "session.append",
       "session.id", "session.info", "session.messages", "session.usage", "state.get", "state.set", "store.delete", "store.get", "store.set", "ui.copy", "ui.resolve"}
used = set(re.findall(r"\$\.(\w+\.\w+)", code))
assert used == MAY, f"only here or only there: {used ^ MAY}"
assert re.findall(r"env\.get\((.+?)\)", code) == ["'CLAUDE_CODE_HOST_SESSION_ID'", "'CLAUDE_CODE_CHILD_SESSION'"]
# One place sends, and as the person's own message. Claude Code counts it as theirs only inside their own press or typed command.
assert re.findall(r"prompt\.submit\((.+?)\)", code) == ["{ text, asUser: true, consent: 'Started night mode' }"]
assert re.findall(r"(?:decision|behavior): '(\w+)'", code) == ["deny", "deny"] and "'allow'" not in code

# The bar names the version that the manifest has. A mod can't read its own manifest, so the number stands in both.
assert re.findall(r"VERSION = '(.+?)'", code) == re.findall(r'"version": "(.+?)"', (MOD / ".claude-plugin/plugin.json").read_text("utf-8"))

# install.py copies every file of it except the tests, and nothing else from skills/.
there = {p.relative_to(HERE).as_posix() for p in MOD.rglob("*") if p.is_file()}
needed = {name for name in there if "/tests/" not in name}
assert needed == {name for name in COPIED if name.startswith("skills/")}, needed

# It lands where Claude Code looks for it. An uninstall takes it out again and leaves the person's own skill beside it alone.
with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)
    mine = home / "skills" / "mine" / "SKILL.md"
    mine.parent.mkdir(parents=True)
    mine.write_text("mine", "utf-8")
    with contextlib.redirect_stdout(io.StringIO()):
        install(home)
        assert (home / "skills/night-mode/.claude-plugin/plugin.json").is_file() and not (home / "skills/night-mode/tests").exists()
        uninstall(home, lambda text: "y")
    assert [p.name for p in (home / "skills").iterdir()] == ["mine"] and mine.read_text("utf-8") == "mine"

# The mod's own tests, and Claude Code's check of its types and hooks.
claude = shutil.which("claude") or os.environ.get("CLAUDE_CODE_EXECPATH")
found = re.match(r"(\d+)\.(\d+)\.(\d+)", subprocess.run([claude, "--version"], capture_output=True, text=True).stdout) if claude else None
if found is None or tuple(map(int, found.groups())) < OLDEST:
    print(f"Skipped night mode's own tests: they need Claude Code {'.'.join(map(str, OLDEST))} or later, here is {found[0] if found else 'none'}.")
else:
    runs = [subprocess.Popen([claude, "plugin", what, str(MOD)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
            for what in ("validate", "test")]
    for run, good in zip(runs, ("Validation passed\n", "\n 0 fail\n")):  # "passed with warnings" is not enough: a wrong type is only a warning
        said = run.communicate(timeout=300)[0]  # a busy laptop takes over a minute
        assert run.returncode == 0 and good in said, said
print("ok")
