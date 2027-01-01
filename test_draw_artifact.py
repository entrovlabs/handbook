"""Run: python test_draw_artifact.py (no pytest needed). Checks guides/tools/draw_artifact.py on made-up pages, drawn with this laptop's own Edge.
No internet is needed. Without Edge only the parts that don't draw are checked, and this says so."""
import contextlib
import html
import io
import json
import struct
import sys
import tempfile
import types
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "guides" / "tools"))
import draw_artifact as d

GROUND, WHITE, BLUE = (20, 22, 26), (255, 255, 255), (0, 0, 255)  # the first is #14161A, the board's


def canvas(inside, helmet="", head="", size=(200, 101), good={"editor": "color", "default": "#4ADE80"}):
    """A board as claude.ai keeps it: {{holes}} for its colours, whose values and the board's size stand under data-props. Its script has what counts without them."""
    props = html.escape(json.dumps({"good": good, "$preview": {"width": size[0], "height": size[1]}}))
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Board</title><script src="./support.js"></script>{head}</head>
<body><x-dc><helmet>{helmet}<style>body{{margin:0}}</style></helmet>
<div style="width: {size[0]}px; height: {size[1]}px; box-sizing: border-box; position: relative; background: #14161A">{inside}</div></x-dc>
<script type="text/x-dc" data-dc-script data-props="{props}">
class Component extends DCLogic {{ renderVals() {{ return {{ good: this.props.good ?? '#4ADE80', proof: this.props.proof ?? '#FBBF24' }}; }} }}
</script></body></html>"""


def plain(inside, head=""):
    return f'<!doctype html><html lang="en"><head><title>Tables</title>{head}</head><body style="margin: 0">{inside}</body></html>'


def packed(name, data):
    return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))


def guess(kind, left, above, corner):
    """What a PNG takes off a byte before it stores it, for each of its five kinds of row."""
    nearest = min((left, above, corner), key=lambda near: abs(left + above - corner - near))
    return (0, left, above, (left + above) // 2, nearest)[kind]


def pixels(png):
    """A PNG's rows of RGB bytes, read by the book and not with the script's own shortcut."""
    wide, tall, *kind = struct.unpack(">IIBBBBB", png[16:29])
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and kind == [8, 2, 0, 0, 0], kind
    at, data = 8, []
    while at < len(png):
        size, name = struct.unpack(">I4s", png[at:at + 8])
        body = png[at + 8:at + 8 + size]
        assert png[at:at + 12 + size] == packed(name, body), f"a viewer refuses this {name}: its checksum is wrong"
        data += [body] if name == b"IDAT" else []
        at += 12 + size
    raw, rows, above = zlib.decompress(b"".join(data)), [], bytes(3 * wide)
    assert len(raw) == tall * (1 + 3 * wide), "the rows don't add up to the size it gives"
    for start in range(0, len(raw), 1 + 3 * wide):
        kind, row = raw[start], bytearray(raw[start + 1:start + 1 + 3 * wide])
        if kind == 2 and not any(row):
            row = above  # the same as the row above, as most are
        else:
            for x in range(len(row)):
                near = (row[x - 3], above[x], above[x - 3]) if x > 2 else (0, above[x], 0)
                row[x] = (row[x] + guess(kind, *near)) % 256
        rows.append(above := bytes(row))
    return rows


def at(rows, x, y):
    return tuple(rows[y][3 * x:3 * x + 3])


def square(colour, kinds=(0,), wide=4, tall=4):
    """A PNG of this colour, or one where every byte differs when colour is a function of x and y. Its rows are stored in each of these kinds in turn."""
    rows = [bytes(b for x in range(wide) for b in (colour(x, y) if callable(colour) else colour)) for y in range(tall)]
    raw = bytearray()
    for y, row in enumerate(rows):
        above, kind = rows[y - 1] if y else bytes(3 * wide), kinds[y % len(kinds)]
        raw.append(kind)
        raw += bytes((b - guess(kind, row[x - 3] if x > 2 else 0, above[x], above[x - 3] if x > 2 else 0)) % 256 for x, b in enumerate(row))
    half = zlib.compress(bytes(raw))  # in two parts, as Edge writes it
    return (b"\x89PNG\r\n\x1a\n" + packed(b"IHDR", struct.pack(">IIBBBBB", wide, tall, 8, 2, 0, 0, 0)) + packed(b"IDAT", half[:9]) + packed(b"IDAT", half[9:])
            + packed(b"IEND", b""))


def stopped(call, *args):
    """What it says when it stops, or a failure when it doesn't."""
    try:
        call(*args)
    except SystemExit as stop:
        assert stop.code and isinstance(stop.code, str), "it must stop with a reason"
        return stop.code
    raise AssertionError(f"{call.__name__} must stop: {args}")


# A board gets the colours that claude.ai shows: the ones under data-props, where a change under Tweaks goes, and else those in its script.
page, width, height = d.canvas(canvas('<b style="color: {{good}}">8</b><i style="color: {{ good }}">11</i><u style="color: {{proof}}"></u>', good={"default": "#0000FF"}))
assert (width, height) == (200, 101) and page.count("color: #0000FF") == 2 and "color: #FBBF24" in page and "#4ADE80" not in page, page
assert not [word for word in ("{{", "x-dc", "helmet", "support.js", "DCLogic") if word in page], page
for nothing in (None, {}, {"default": None}):
    assert "color: #4ADE80" in d.canvas(canvas('<b style="color: {{good}}">8</b>', good=nothing))[0], nothing
assert "{{good}}" in stopped(d.canvas, canvas("<b>{{good}}</b>", good={"default": True}))  # neither a colour nor a text

# What only claude.ai can fill in is never drawn wrong: it is named and nothing is drawn.
for inside, named in (('<b style="color: {{next}}">8</b>', "{{next}}"), ('<b onClick="{{ pick }}">8</b>', "<b onClick="), ("<b>{{ row.name }}</b>", "{{ row.name }}"),
                      ('<sc-for list="{{rows}}" as="row">8</sc-for>', "<sc-for"), ('<dc-import name="Card"></dc-import>', "<dc-import"), ("<script>8</script>", "<script"),
                      ('<svg onload="8"></svg>', "<svg onload="),
                      # of which window?
                      ('<b style="width: 12.5vw">8</b>', "12.5vw"), ("<b style='left: -5vw'>8</b>", "5vw"), ('<b style="width: calc(2*50dvh)">8</b>', "50dvh"),
                      ("<style>@media (max-width: 600px) {}</style>", "@media (max-width"), ("<style>@media (orientation: portrait) {}</style>", "@media (orientation")):
    said = stopped(d.canvas, canvas(inside))
    assert named in said and "nothing was drawn" in said, said
assert "how large" in stopped(d.canvas, canvas("8").replace("$preview", "$other"))
d.canvas(canvas('<p>The hero is 100vh tall and on = off.</p><b style="background: url(data:image/png;base64,iVBOR/4vh/8vw+9vmin=)"></b>'))  # no sizes, only words

# The cut keeps exactly the top left corner, whatever kinds of row Edge picks, and never makes a picture larger.
with tempfile.TemporaryDirectory() as tmp:
    def shade(x, y):
        return (x * 37 + y * 11) % 256, (x * x + y * 90) % 256, (200 - x * 3 + y * y * 7) % 256
    whole = square(shade, kinds=(0, 1, 2, 3, 4), wide=23, tall=17)
    assert pixels(whole) == [bytes(b for x in range(23) for b in shade(x, y)) for y in range(17)]  # the test's own reader and writer agree
    for width, height in ((23, 17), (22, 17), (23, 16), (7, 11), (1, 1)):
        small = d.cut(whole, width, height)
        assert pixels(small) == [row[:3 * width] for row in pixels(whole)[:height]] and struct.unpack(">II", small[16:24]) == (width, height), (width, height)
    for width, height in ((24, 17), (23, 18)):
        assert "23 x 17" in stopped(d.cut, whole, width, height)
    clear = whole[:25] + b"\x06" + whole[26:]  # one that can be seen through has a fourth byte for each pixel, so this cut would mix its colours up
    assert "nothing was kept" in stopped(d.cut, clear, 7, 11)

# A picture that is there stays, since Drive keeps every older one and a wrong name must never cost one. Without Edge it says so.
with tempfile.TemporaryDirectory() as tmp:
    page, out = Path(tmp, "page.html"), Path(tmp, "out.png")
    page.write_text(canvas("8 / 11"), "utf-8"), out.write_bytes(b"an older picture")
    assert "is there already" in stopped(d.draw, page, out) and out.read_bytes() == b"an older picture"
    edge, d.EDGE = d.EDGE, Path(tmp, "msedge.exe")
    assert "Microsoft Edge is not at" in stopped(d.draw, page, Path(tmp, "new.png")) and not Path(tmp, "new.png").exists()
    d.EDGE = edge
    # one that another chat files while this one is being drawn stays too. Stand-ins play Edge and the cut here
    real, name = (d.edge, d.cut, d.EDGE), Path(tmp, "meanwhile.png")
    d.EDGE, d.edge, d.cut = page, lambda folder, page, size, scaling: ([200, 101], b""), lambda *args: name.write_bytes(b"theirs") and b"mine"
    with contextlib.suppress(FileExistsError):
        d.draw(page, name)
        raise AssertionError("it must stop when a picture came meanwhile")
    assert name.read_bytes() == b"theirs"
    d.edge, d.cut, d.EDGE = real
    # Edge answers but draws nothing: a picture from the run before never stands in for this one. What Edge itself leaves behind goes with the page's folder
    run, asked = d.subprocess.run, {}
    d.subprocess.run = lambda *args, **options: asked.update(options["env"]) or types.SimpleNamespace(stdout='<html data-look="{&quot;gone&quot;:[]}">')
    Path(tmp, "shot.png").write_bytes(b"from the run before")
    assert "could not open" in stopped(d.edge, Path(tmp), "8 / 11", (200, 102), 1) and asked["TEMP"] == asked["TMP"] == tmp
    d.subprocess.run = run


def draw(text, files=None, place="project"):
    """The rows of the picture of this page, or what the script says when it stops. files lie beside the page, or one folder up when they start with ../
    HERE in the page is the full address of that folder."""
    with tempfile.TemporaryDirectory(prefix="Chosen Name & (1) ") as tmp:  # a folder can have such a name
        folder, out = Path(tmp, place), Path(tmp, "out.png")
        folder.mkdir()
        for name, data in (files or {}).items():
            (folder / name).parent.mkdir(exist_ok=True)
            (folder / name).write_bytes(data)
        (folder / "page.html").write_text(text.replace("HERE", folder.resolve().as_uri()), "utf-8")
        before = sorted(Path(tmp).rglob("*"))
        try:
            d.draw(folder / "page.html", out)
        except SystemExit as stop:
            assert sorted(Path(tmp).rglob("*")) == before, "it stopped and still left something"
            return stop.code
        assert sorted(Path(tmp).rglob("*")) == sorted([*before, out]), "it left more than the picture"
        return pixels(out.read_bytes())


RED, GREEN = (255, 0, 0), (0, 128, 0)
BOX = '<{} style="position: absolute; left: {}; top: 20px; width: 30px; height: 30px; background: {}">'
LETTERS = '<b style="color: {}; font: 40px sans-serif">8 / 11</b>'
END = '<div style="height: 40px; background: #0000ff"></div>'
# its layout changes at 1200 px and it has a dark mode of its own
TWO_LAYOUTS = """<style>html { background: #000 } html[data-theme=light] { background: #fff }
.a { height: 1300px } @media (min-width: 1200px) { .a { height: 1000px } }</style>"""
# It places a box at load, when Edge's own window is still narrower, and notes a tab in the address. Through the page around it, it reaches for a file beside it.
# Later it adds the page's end.
BUSY = f"""<script>placed.style.left = innerWidth - 60 + 'px'; history.replaceState(null, '', '#tab');
const img = parent.document.createElement('img'); img.src = 'HERE/secret.png'; img.style = 'position: fixed; left: 700px; top: 20px; width: 30px; height: 30px';
parent.document.body.append(img); setTimeout(() => document.body.append(document.createRange().createContextualFragment('{END}')), 3000)</script>"""
# It follows Windows' dark mode and is at least as tall as its window. It hides what runs off at its right and a menu that is closed
STARTER = """<style>body { margin: 0; min-height: 100vh; overflow-x: clip } @media (prefers-color-scheme: dark) { html { background: #000 } }
i { position: absolute; left: 1100px; top: 50px; width: 250px; height: 9px }
nav { visibility: hidden; position: absolute; top: 90px; height: 50px; overflow-y: auto } p { height: 90px }</style>"""
PAGES = {
    "canvas": (canvas(LETTERS.format("#FFFFFF") + '<div style="position: absolute; left: 200px; top: 0; width: 20px; height: 101px; background: #FFFFFF"></div>'
                      + BOX.format("img src='/_blob/2b09'", "260px", "none") + BOX.format("div", "320px", "url(/_blob/7c-11)") + "</div>", size=(401, 101)),
               {"2b09.png": square(RED), "../7c-11.png": square(GREEN), "2b09.txt": b"4711"}),
    "round": (canvas("").replace("position: relative", "border-radius: 30px"),),
    "small": (canvas("").replace("height: 101px", "height: 60px"),),  # its first box doesn't fill it
    "plain": (plain('<div class="a" data-board="week">' + LETTERS.format("#000") + BOX.format("img src='/_blob/2b09'", "600px", "none")
                    + BOX.format("i id='placed'", "0", "#ff0000") + "</i></div>" + BUSY, TWO_LAYOUTS), {"2b09.png": square(RED), "secret.png": square(GREEN)}),
    # its height grows with its width and it has no <html> tag
    "bare": ("<!doctype html><title>Tables</title>" + STARTER + '<div style="aspect-ratio: 6 / 5"></div>' + END + "<i></i><nav><p>8 / 11</p></nav>",),
    "not complete": (canvas('<b style="font-family: Mine">8 / 11</b><img src="/_blob/2b09"><img src="gone.png"><svg><image href="late.png" width="9" height="9"/></svg>',
                            '<link href="gone.css" rel="stylesheet"><style>@font-face { font-family: Mine; src: url(gone.woff2) }</style>'
                            '<style>@import url(more.css);</style>',
                            '<link rel="stylesheet" href="ds/look.css">'), {"2b09.png": b"no picture"}),
    "broken": (plain("<script>nothing.here()</script><script>Promise.reject(new Error('no rows'))</script>"),),
    # it asks for other files on the laptop, which are there, and for one on another computer: on a page from a file that is what // means. The first
    # stands before the page's own first line
    "too curious": ("<iframe src='HERE/secret.txt'></iframe>"
                    + plain("<img src='//other.example/x.png'><script>fetch('HERE/secret.txt').catch(() => 0)</script>"), {"secret.txt": b"4711"}),
    # after all was well for a while
    "goes elsewhere": (plain("<script>setTimeout(() => { location = 'HERE/secret.txt'; }, 3000)</script>"), {"secret.txt": b"4711"}),
    "outgrown": (canvas('<p style="height: 140px">8 / 11</p>'),),
    "too wide": (plain('<table style="width: 1500px"><tr><td>8 / 11</table>'),),
    "never whole": (plain('<div style="height: 100vh"></div>' + END),),  # the taller its window, the taller this one is
    "scrolls": (plain('<main style="height: 200px; overflow-y: auto"><p style="height: 900px">8 / 11</p></main>'),),
    "not saved": (canvas('<img src="/_blob/2b09"><img src="/_blob/7c11">'), {"2b09.png": square(RED), "7c11.txt": b"4711", "7c112.png": square(RED)}),
    "live": (plain("<script>window.claude?.use('db')</script>"),),
}
STOPS = {"not complete": ("img-src file", "gone.css", "the font Mine", "2b09", "gone.png", "late.png", "<style>", "look.css"), "broken": ("nothing is not defined", "no rows"),
         "too curious": ("frame-src file", "img-src file", "connect-src file"), "goes elsewhere": ("could not open",), "outgrown": ("200 x 101",), "too wide": ("1500 x",),
         "never whole": ("vh",), "scrolls": ("<main>",), "not saved": ("the picture 7c11 isn't here",), "live": ("claude.use",)}
if d.EDGE.exists():
    with contextlib.redirect_stdout(io.StringIO()) as said, ThreadPoolExecutor(3) as pool:
        drawn = dict(zip(PAGES, pool.map(lambda args: draw(*args), PAGES.values())))
    sizes = ["1200 x 1040", "1200 x 1040", "200 x 101", "200 x 101", "401 x 101"]
    assert sorted(said.getvalue().split("\n")) == ["", *(f"Drawn, {size} px" for size in sizes)], said.getvalue()
    board, page, bare = drawn["canvas"], drawn["plain"], drawn["bare"]

    # A canvas keeps its size and its edges stay sharp. In a picture that was shrunk afterwards this block's edge is 248 and the ground beside it 27.
    assert (len(board), len(board[0])) == (101, 3 * 401), (len(board), len(board[0]))
    assert [at(board, x, 50) for x in (199, 200, 219, 220)] == [GROUND, WHITE, WHITE, GROUND], [at(board, x, 50) for x in range(198, 222)]
    ends = [at(board, x, 100) for x in range(221, 401)] + [at(board, 400, y) for y in range(101)]  # the board ends within a pixel, where a light line could show
    assert max(abs(a - b) for colour in ends for a, b in zip(colour, GROUND)) <= 1, set(ends)
    assert at(drawn["small"], 100, 50) == GROUND and at(drawn["small"], 100, 90) == WHITE  # what a board leaves free is not painted over
    assert at(drawn["round"], 100, 50) == GROUND and at(drawn["round"], 1, 1) == WHITE

    # Its letters have no coloured edges, as in claude.ai's own export. Edge gives them a red and a blue one, for a screen, unless it is told not to.
    for rows, own in ((board, 6), (page, 0)):  # 6 is the ground's own
        seen = {at(rows, x, y) for y in range(60) for x in range(199)}
        assert len(seen) > 20 and max(max(colour) - min(colour) for colour in seen) <= own, len(seen)

    # Each picture stands in its place, whether it was saved beside the page or one folder up, as Claude's connector does.
    assert [at(board, x, 35) for x in (275, 335, 305)] == [RED, GREEN, GROUND] and at(page, 615, 35) == RED

    # A plain page is drawn whole, 1200 px wide and as tall as it is at that width, and it never sees another width. It is in light mode, whatever Windows is in.
    for rows in (page, bare):
        assert (len(rows), len(rows[0])) == (1040, 3600), (len(rows), len(rows[0]))
        assert at(rows, 0, 0) == at(rows, 0, 999) == WHITE and at(rows, 0, 1000) == at(rows, 1199, 1039) == BLUE
    assert [at(page, x, 35) for x in (1135, 1145, 1165, 1175)] == [WHITE, RED, RED, WHITE]
    assert GREEN not in {at(page, x, y) for x in range(700, 730) for y in range(20, 50)}  # the file it reached for

    # Nothing is drawn of a page that isn't complete, that asks for anything but its own pictures and the internet's fonts, styles and scripts, or that wouldn't be
    # in its picture as a whole. In another font, without a picture or cut off at its end nobody would notice. Offline the font's own sheet is missing.
    for name, missing in STOPS.items():
        assert isinstance(drawn[name], str) and all(part in drawn[name] for part in missing) and "nothing was drawn" in drawn[name], (name, drawn[name])
    assert set(STOPS) | {"canvas", "round", "small", "plain", "bare"} == set(PAGES)
    print("ok")
else:
    print(f"ok, but skipped the drawing: Microsoft Edge is not at {d.EDGE}.")
