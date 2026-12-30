"""Run: python test_rules.py (no pytest needed). Checks the rule files: rule IDs, citations, ~/.claude paths,
(user, date) markers, and what loads in every chat."""
import re
from pathlib import Path

from install import COPIED

HERE = Path(__file__).parent
BOOK = HERE / "CLAUDE.md"
SETTINGS = HERE / "team-settings.md"
SCANNED = [BOOK, SETTINGS, HERE / "README.md", HERE / "team.md", HERE / "TODO.md", *sorted((HERE / "guides").rglob("*.md")),
           HERE / "CHANGELOG.md", *sorted((HERE / "rules").glob("*.md")), *sorted((HERE / "hooks").glob("*.py")), *sorted((HERE / "public").rglob("*.md"))]
SCANNED = [p for p in SCANNED if p.exists()]  # the public edition has no public/ or TODO.md of its own here
# Phase plans are a record: they quote old rule text and markers, so only their citations of live rules are checked.
HISTORY = sorted((HERE / "docs" / "phases").glob("*.md"))
ID = re.compile(r"^(\d+[a-z]?)\. ", re.M)
POINTER = re.compile(r"^(\d+[a-z]?)\. (?:Merged into rule (\d+[a-z]?)|Retired)\.$")
CITE = re.compile(r"\b[Rr]ules? (\d+[a-z]?(?:(?:, | and | to | or )\d+[a-z]?)*)")
INSTALLED = re.compile(r"~/\.claude/((?:rules|guides|brand|hooks)/[\w./-]+)")
MARKER = re.compile(r"\buser,? \d{4}-\d\d-\d\d|\(\d{4}-\d\d-\d\d\):")  # "(user, 2026-12-03)" or a dated title, not an example date

text = BOOK.read_text("utf-8")  # text mode, so CRLF reads as \n
ids = ID.findall(text)
assert len(ids) == len(set(ids)), f"an ID is used twice: {sorted({i for i in ids if ids.count(i) > 1})}"
numbers = {int(i) for i in ids if i.isdigit() and int(i) < 500}  # from 500 up are a team's own (public README, Get Updates)
missing = sorted(set(range(1, max(numbers) + 1)) - numbers)
assert not missing, f"numbers with no rule, merged or retired line: {missing}"
pointers = {}
for line in text.splitlines():
    found = POINTER.match(line)
    if found:
        pointers[found.group(1)] = found.group(2)
live = set(ids) - set(pointers)
assert all(target in live for target in pointers.values() if target), f"a merged rule points to a merged or retired one: {pointers}"

for path in SCANNED + HISTORY:
    body = path.read_text("utf-8")
    for line in body.splitlines():
        if POINTER.match(line):
            continue
        for group in CITE.findall(line):
            for cited in re.findall(r"\d+[a-z]?", group):
                assert cited in (ids if path in HISTORY else live), (f"{path.name} cites rule {cited}, which is "
                                       f"{'merged or retired' if cited in pointers else 'not a rule'}: {line.strip()}")
        for target in [] if path in HISTORY else INSTALLED.findall(line):
            target = target.rstrip(".")
            assert target in COPIED or target.endswith("/"), f"{path.name} names ~/.claude/{target}, which install.py doesn't copy"
    found = None if path in HISTORY else MARKER.search(body)
    assert not found, f"{path.name} keeps a (user, date) marker, which belongs only in personal files: {found.group()}"

# Rule 64, while the Handbook has it. Code and quoted names in backticks don't count.
if "64. **No semicolons:**" in text:
    for path in [p for p in SCANNED if p.suffix == ".md"]:
        prose = re.sub(r"^```.*?^```|`[^`\n]*`", "", path.read_text("utf-8"), flags=re.M | re.S)
        slips = [line for line in prose.splitlines() if ";" in line]
        assert not slips, f"{path.relative_to(HERE)} has a semicolon (rule 64): {slips[0]}"

# The number is stored in VERSION only, and the last entry in CHANGELOG.md says what it brought. The public edition has no changelog: its release notes say it.
number = (HERE / "VERSION").read_text("utf-8").strip()
assert re.fullmatch(r"\d+\.\d+\.\d+", number), f"VERSION must hold one number such as 1.4.0: {number!r}"
if (HERE / "CHANGELOG.md").exists():
    entries = re.findall(r"^## v(\d+)\.(\d+)\.(\d+) \(\d{4}-\d\d-\d\d\)$", (HERE / "CHANGELOG.md").read_text("utf-8"), flags=re.M)
    assert entries and ".".join(entries[-1]) == number, f"the last entry in CHANGELOG.md must be for VERSION's {number}: {entries[-1:]}"
    order = [tuple(map(int, entry)) for entry in entries]
    assert order == sorted(set(order)), f"CHANGELOG.md: each entry goes at the end with a higher number: {entries}"

always = [p for p in sorted((HERE / "rules").glob("*.md")) if not p.read_text("utf-8").startswith("---\npaths:")]
assert not always, f"these load in every chat; give them a paths: line or move them to guides/: {[p.name for p in always]}"
# A mistyped import loads nothing and says nothing. One in backticks is only a mention.
imports = re.findall(r"(?<![`\w])@([\w./~-]+)", text)
assert SETTINGS.name in imports and SETTINGS.exists(), f"CLAUDE.md must import {SETTINGS.name}, which must exist: {imports}"
# Claude Code drops an HTML comment before loading CLAUDE.md, such as a public: line, but only one that starts its line. An indented one loads.
indented = re.findall(r"^[ \t]+<!--.*", text, flags=re.M)
assert not indented, f"this comment would load in every chat, so start it at the edge: {indented[0][:80]}"
loaded = re.sub(r"^<!--.*?-->[ \t]*$\n?", "", text, flags=re.M) + SETTINGS.read_text("utf-8")
print(f"ok, CLAUDE.md and the team settings load {len(loaded.split()):,} words in every chat")
