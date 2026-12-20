"""Run: python test_install.py (no pytest needed)."""
import copy
import datetime
import json
import os
import subprocess
import sys
import tempfile
import types
from pathlib import Path

from install import COPIED, HERE, REMOVED, install, next_steps, popup_help, prune_on_fetch, uninstall

with tempfile.TemporaryDirectory() as tmp:
    # A new laptop: everything is created.
    home = Path(tmp, "new")
    home.mkdir()
    assert install(home)
    assert all((home / name).read_bytes() == (HERE / name).read_bytes() for name in COPIED)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=HERE, capture_output=True, text=True).stdout.strip()
    assert (home / "handbook-installed.txt").read_text("utf-8") == head  # the hook compares it with the folder later
    assert "**Me:**" in (home / "CLAUDE.md").read_text("utf-8")
    assert (HERE / "CLAUDE.md").as_posix().replace(" ", "\\ ") in (home / "CLAUDE.md").read_text("utf-8")
    first = json.loads((home / "settings.json").read_text("utf-8"))
    assert first["autoMemoryEnabled"] is False and len(first["hooks"]["UserPromptSubmit"]) == 2 and len(first["hooks"]["SessionStart"]) == 1
    assert len(first["hooks"]["PreToolUse"]) == 1 and "ask_before_delete.py" in first["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
    # Rerun: no second hook, personal notes kept.
    (home / "CLAUDE.md").write_text((home / "CLAUDE.md").read_text("utf-8") + "\nMine.\n", "utf-8")
    assert install(home)
    assert json.loads((home / "settings.json").read_text("utf-8")) == first
    assert "Mine." in (home / "CLAUDE.md").read_text("utf-8")

    # Someone's existing setup: their settings stay, a backup is made, their CLAUDE.md is never overwritten.
    home = Path(tmp, "old")
    home.mkdir()
    (home / "settings.json").write_text('{"theme": "dark", "hooks": {"Stop": [{"hooks": []}]}}', "utf-8")
    (home / "CLAUDE.md").write_text("My own rules.\n", "utf-8")
    assert not install(home)
    done = json.loads((home / "settings.json").read_text("utf-8"))
    assert done["theme"] == "dark" and "Stop" in done["hooks"] and "UserPromptSubmit" in done["hooks"]
    assert (home / "settings.before-Handbook.json").exists()
    assert (home / "CLAUDE.md").read_text("utf-8") == "My own rules.\n"
    # An older Handbook install with every setting already in place: a new hook still gets added,
    # and files the Handbook no longer has are removed so they stop loading.
    home = Path(tmp, "upgrade")
    home.mkdir()
    old = {"autoMemoryEnabled": False, "hooks": {"UserPromptSubmit": [first["hooks"]["UserPromptSubmit"][0]]}}
    (home / "settings.json").write_text(json.dumps(old), "utf-8")
    (home / "CLAUDE.md").write_text("@" + (HERE / "CLAUDE.md").as_posix().replace(" ", "\\ ") + "\n", "utf-8")
    for name in REMOVED:
        (home / name).parent.mkdir(parents=True, exist_ok=True)
        (home / name).write_text("old", "utf-8")
    assert install(home)
    assert json.loads((home / "settings.json").read_text("utf-8")) == first
    assert not any((home / name).exists() for name in REMOVED)
    assert not set(REMOVED) & set(COPIED)

    # A Handbook hook whose settings changed (here its timeout): replaced in place, never added twice; theirs stays.
    home = Path(tmp, "changed")
    home.mkdir()
    old = copy.deepcopy(first)
    old["hooks"]["UserPromptSubmit"][0]["hooks"][0]["timeout"] = 5
    mine = {"hooks": [{"type": "command", "command": "python mine.py"}]}
    old["hooks"]["UserPromptSubmit"].append(mine)
    (home / "settings.json").write_text(json.dumps(old), "utf-8")
    (home / "CLAUDE.md").write_text("@" + (HERE / "CLAUDE.md").as_posix().replace(" ", "\\ ") + "\n", "utf-8")
    assert install(home)
    assert json.loads((home / "settings.json").read_text("utf-8"))["hooks"]["UserPromptSubmit"] == first["hooks"]["UserPromptSubmit"] + [mine]

    # A later change keeps the first backup: the settings from before the Handbook.
    home = Path(tmp, "old")
    (home / "settings.json").write_text('{"theme": "dark"}', "utf-8")
    install(home)
    assert json.loads((home / "settings.before-Handbook.json").read_text("utf-8")) == {"theme": "dark", "hooks": {"Stop": [{"hooks": []}]}}
    # Rule 70: git clears outdated origin/... entries at every fetch. Its own config file, never the person's.
    config = Path(tmp, "gitconfig")
    config.write_text("[user]\n\tname = Mine\n", "utf-8")
    os.environ["GIT_CONFIG_GLOBAL"] = str(config)
    for _ in range(2):  # a rerun adds no second line
        prune_on_fetch()
    read = subprocess.run(["git", "config", "--file", str(config), "--list"], capture_output=True, text=True, check=True).stdout
    assert read.splitlines() == ["user.name=Mine", "fetch.prune=true"]
# Uninstall: only what install.py added goes, the person's own settings and lines stay, and files move to a dated folder.
with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)
    mine = {"hooks": [{"type": "command", "command": "python mine.py"}]}
    (home / "settings.json").write_text(json.dumps({"theme": "dark", "hooks": {"UserPromptSubmit": [mine]}}), "utf-8")
    (home / "CLAUDE.md").write_text("@~/notes.md\n" + "@" + (HERE / "CLAUDE.md").as_posix().replace(" ", "\\ ") + "\nMy own rules.\n", "utf-8")
    (home / "hooks").mkdir()
    (home / "hooks" / "own.py").write_text("mine", "utf-8")
    install(home)
    before = {p: p.read_bytes() for p in home.rglob("*") if p.is_file()}
    asked = []
    assert not uninstall(home, lambda text: asked.append(text) or "n")  # a no changes nothing
    assert {p: p.read_bytes() for p in home.rglob("*") if p.is_file()} == before
    assert "settings.json" in asked[0] and "team.md" in asked[0] and "fetch.prune" in asked[0], asked
    assert uninstall(home, lambda text: "y")
    after = json.loads((home / "settings.json").read_text("utf-8"))
    assert after == {"theme": "dark", "hooks": {"UserPromptSubmit": [mine]}}, after  # autoMemoryEnabled was never theirs
    assert (home / "CLAUDE.md").read_text("utf-8") == "@~/notes.md\nMy own rules.\n"
    moved = home / f"handbook-removed-{datetime.date.today().isoformat()}"
    assert all(not (home / name).exists() and (moved / name).exists() for name in COPIED)
    assert (moved / "handbook-installed.txt").exists() and (moved / "settings.before-Handbook.json").exists()
    assert (home / "hooks" / "own.py").read_text("utf-8") == "mine"  # their own file in a Handbook folder stays
    assert not (home / "guides").exists()  # folders left empty go
    # A second run has nothing left to do, and a setting they had before the Handbook comes back as it was.
    assert uninstall(home, lambda text: "y")
    home = Path(tmp, "before")
    home.mkdir()
    (home / "settings.json").write_text('{"autoMemoryEnabled": true}', "utf-8")
    install(home)
    uninstall(home, lambda text: "y")
    assert json.loads((home / "settings.json").read_text("utf-8")) == {"autoMemoryEnabled": True}
# The README steps install.py can't do, each named with its step number, in order.
steps = next_steps()
for words in ("step 6", "Me:", "step 7", "Superpowers", "UI/UX Pro Max", "Ponytail", "step 8", "Google Drive", "step 9", "/auto-mode-setup"):
    assert words in steps, words
assert steps.index("step 6") < steps.index("step 7") < steps.index("step 8") < steps.index("step 9")
# Here: README.md and public/README.md. In the public copy the public one is README.md and there is no public/ folder.
readmes = [p.read_text("utf-8") for p in (HERE / "README.md", HERE / "public" / "README.md") if p.exists()]
for n, title in ((6, "Fill In Your Personal File"), (7, "Add the Plugins"), (8, "Connect Google Drive"), (9, "Set Up Auto Mode")):
    assert all(f"### {n}. {title}" in text for text in readmes), title  # the numbers it prints still match both READMEs
# Rule 71: the test pop-up. A stand-in catches it, so running the tests never shows one.
sent = []
sys.modules["notify"] = types.SimpleNamespace(popup=lambda *args: sent.append(args))
assert "Did you see it?" in popup_help(True) and "Do not disturb" in popup_help(True) and len(sent) == 2, sent
assert "--test-popup" in popup_help(False) and len(sent) == 2
print("ok")
