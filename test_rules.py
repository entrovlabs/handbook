"""Run: python test_rules.py (no pytest needed). Checks the rule files: rule IDs, citations, ~/.claude paths,
(user, date) markers, and what loads in every chat."""
import re
from pathlib import Path

from install import COPIED

HERE = Path(__file__).parent
BOOK = HERE / "CLAUDE.md"
SCANNED = [BOOK, HERE / "README.md", HERE / "team.md", *sorted((HERE / "guides").glob("*.md")),
           *sorted((HERE / "rules").glob("*.md")), *sorted((HERE / "hooks").glob("*.py"))]
ID = re.compile(r"^(\d+[a-z]?)\. ", re.M)
POINTER = re.compile(r"^(\d+[a-z]?)\. (?:Merged into rule (\d+[a-z]?)|Retired)\.$")
CITE = re.compile(r"\b[Rr]ules? (\d+[a-z]?(?:(?:, | and | to | or )\d+[a-z]?)*)")
INSTALLED = re.compile(r"~/\.claude/((?:rules|guides|brand|hooks)/[\w./-]+)")
MARKER = re.compile(r"\buser,? \d{4}-\d\d-\d\d|\(\d{4}-\d\d-\d\d\):")  # "(user, 2026-12-03)" or a dated title, not an example date

text = BOOK.read_text("utf-8")  # text mode, so CRLF reads as \n
ids = ID.findall(text)
assert len(ids) == len(set(ids)), f"an ID is used twice: {sorted({i for i in ids if ids.count(i) > 1})}"
numbers = {int(i) for i in ids if i.isdigit()}
missing = sorted(set(range(1, max(numbers) + 1)) - numbers)
assert not missing, f"numbers with no rule, merged or retired line: {missing}"
pointers = {}
for line in text.splitlines():
    found = POINTER.match(line)
    if found:
        pointers[found.group(1)] = found.group(2)
live = set(ids) - set(pointers)
assert all(target in live for target in pointers.values() if target), f"a merged rule points to a merged or retired one: {pointers}"

for path in SCANNED:
    body = path.read_text("utf-8")
    for line in body.splitlines():
        if POINTER.match(line):
            continue
        for group in CITE.findall(line):
            for cited in re.findall(r"\d+[a-z]?", group):
                assert cited in live, (f"{path.name} cites rule {cited}, which is "
                                       f"{'merged or retired' if cited in pointers else 'not a rule'}: {line.strip()}")
        for target in INSTALLED.findall(line):
            target = target.rstrip(".")
            assert target in COPIED or target.endswith("/"), f"{path.name} names ~/.claude/{target}, which install.py doesn't copy"
    found = MARKER.search(body)
    assert not found, f"{path.name} keeps a (user, date) marker, which belongs only in personal files: {found.group()}"

always = [p for p in sorted((HERE / "rules").glob("*.md")) if not p.read_text("utf-8").startswith("---\npaths:")]
assert not always, f"these load in every chat; give them a paths: line or move them to guides/: {[p.name for p in always]}"
print(f"ok, CLAUDE.md loads {len(text.split()):,} words in every chat")
