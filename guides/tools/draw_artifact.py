"""Draws a design page as the picture that is kept of it, so nobody has to export it (guides/design-artifacts.md). Standard library only.

Run: python draw_artifact.py <page> <picture.png>
The page is a board of a canvas (project/<Name>.dc.html) or a plain page (index.html), saved from its live version. Its pictures (/_blob/<id>) lie beside
it or one folder up, each named by its id, as Claude's connector saves them. When the script sees that something is missing, cut off or left for claude.ai
to fill in, it names that and draws nothing. Look at each picture all the same. It opens no port, changes no page and never writes over a picture.
Draw only pages of your own, since a plain page's scripts run.

It needs Microsoft Edge. When the page's font comes from the internet it needs that too. A canvas breaks its lines as at 125% display scaling. Then the page
itself is scaled back, so each letter is drawn once at its final size. Measured on 2027-01-01 against claude.ai's own exports of four canvases, that has
99.5% of their sharpness. Drawing larger and shrinking the picture afterwards left only 86 to 88%."""
import argparse
import base64
import html
import json
import math
import os
import re
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
SCALING = 1.25  # fixed, whatever the laptop's own display scaling is, so the pictures of one page break their lines alike whoever draws them
PLAIN_WIDTH = 1200  # a plain page is as tall as it is at this width
KINDS = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif", ".svg": "image/svg+xml", ".avif": "image/avif",
         ".woff2": "font/woff2", ".woff": "font/woff", ".ttf": "font/ttf", ".otf": "font/otf"}
# A page may load its own pictures and from the internet only fonts, styles and scripts, so no other file of the laptop gets into a picture by accident
POLICY = """<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data: blob:; font-src data: https:;
style-src 'unsafe-inline' https:; script-src 'unsafe-inline' 'unsafe-eval' https:">"""
# Stands first in a page and switches it to light mode. In Edge's outermost <html> tag it keeps how much room the page needs, which of its parts scroll by
# themselves and what went wrong, as long as the page is open. A font that fails raises no error, so its own status is read. A board can end within a pixel,
# where a light line would show. So its own colour goes under it, unless it has round corners.
HEAD = POLICY + """<script>{ const root = document.documentElement, gone = [], styleOf = e => getComputedStyle(e), hides = e => /hidden|clip/.test(styleOf(e).overflowX);
const note = what => { if (what && !/^ResizeObserver loop/.test(what)) gone.push(String(what.baseVal ?? what).slice(0, 200)); };
const scrolls = e => /auto|scroll/.test(styleOf(e).overflow) && (e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1)
&& e.checkVisibility({ visibilityProperty: true, opacityProperty: true });
const look = () => { const board = document.querySelector('[data-drawn-board]'), box = board?.firstElementChild, { scrollWidth, scrollHeight } = board ?? root;
const fills = box?.offsetWidth >= board?.offsetWidth && box.offsetHeight >= board.offsetHeight && styleOf(box).borderRadius === '0px';
if (fills) root.style.background = styleOf(box).backgroundColor;
parent.document.documentElement.dataset.look = JSON.stringify({ size: [!board && (hides(root) || hides(document.body)) ? innerWidth : scrollWidth, scrollHeight],
scrolls: [...document.querySelectorAll(styleOf(root).overflow === 'visible' ? 'body *' : 'body, body *')].filter(scrolls).map(e => e.localName),
gone: [...gone, ...[...document.fonts].filter(f => f.status === 'error').map(f => 'the font ' + f.family)] }); };
addEventListener('error', e => note(e.target === window ? e.message : e.target.src || e.target.href || `<${e.target.localName}>`), true);
addEventListener('unhandledrejection', e => note(e.reason));
addEventListener('securitypolicyviolation', e => note(e.effectiveDirective + ' ' + e.blockedURI));
addEventListener('pagehide', () => { delete parent.document.documentElement.dataset.look; });
addEventListener('load', () => document.fonts.ready.then(() => setInterval(look, 500)));
history.pushState = history.replaceState = () => {}; root.dataset.theme = 'light'; }</script>"""


def canvas(text):
    """(the page, its width, its height) of a board, with the values that claude.ai shows: those under data-props, where a change under Tweaks goes, and else
    those in the board's own script."""
    props = re.search(r"""\bdata-props=(["'])(.*?)\1""", text, re.S)
    props = json.loads(html.unescape(props[2])) if props else {}
    head, inside = text[:text.index("</x-dc>")].replace('<script src="./support.js"></script>', "").split("<x-dc>", 1)
    helmet, _, board = inside.replace("<helmet>", "").rpartition("</helmet>")
    size = props.get("$preview") or {}
    if not {"width", "height"} <= set(size):
        sys.exit("this canvas doesn't say how large it is, so nothing was drawn: give it a $preview with a width and a height")
    box = f"width: {size['width']}px; height: {size['height']}px; transform: scale({1 / SCALING}); transform-origin: 0 0"
    page = f'{head}{helmet}<style>body{{margin:0}}</style><div data-drawn-board style="{box}">{board}</div>'
    for hole, prop, own in re.findall(r"""(\w+): this\.props\.(\w+) \?\? ['"]([^'"\\]*)['"]""", text):
        value = (props.get(prop) or {}).get("default")
        value = own if value is None else value
        if isinstance(value, str):  # a colour or a text
            page = re.sub(r"{{\s*%s\s*}}" % hole, lambda _: html.escape(value), page)
    styles = " ".join(map("".join, re.findall(r"""\bstyle="([^"]*)"|\bstyle='([^']*)'|<style\b[^>]*>(.*?)</style>""", page, re.S)))
    windows = r"[\d.]+[sld]?v(?:w|h|min|max)\b|@media[^{]*(?:width|height|orientation|ratio|resolution)"  # a size that depends on the window, and Edge's is another one
    if only := re.search(r"<(?:sc|dc|x)-\w+|<script\b|<[^<>]*\son\w+=|{{.*?}}", page, re.S) or re.search(windows, re.sub(r"data:[^\"')]*", "", styles)):
        sys.exit(f"only claude.ai can fill in {only[0]} of this canvas, so nothing was drawn: write it out in the canvas, sizes in px")
    return page, size["width"], size["height"]


def with_pictures(page, folder):
    """The page with each /_blob/ picture put into it, from this folder or the one above it."""
    def saved(found):
        for file in (file for place in (folder, folder.parent) for file in place.glob(found[1] + ".*")):
            if kind := KINDS.get(file.suffix.lower()):
                return f"data:{kind};name={found[1]};base64,{base64.b64encode(file.read_bytes()).decode()}"
        sys.exit(f"the picture {found[1]} isn't here, so nothing was drawn: save it beside the page, named by that id")
    return re.sub(r"/_blob/([\w-]+)", saved, page)


def edge(folder, page, size, scaling):
    """Opens the page in Edge, without showing its window, and returns how much room the page needs and the picture of that window."""
    file, shot = folder / "page.html", folder / "shot.png"
    file.write_text(page, "utf-8"), shot.unlink(missing_ok=True)  # the picture before never counts for this one
    look = re.search(r'data-look="(.*?)"', subprocess.run(
        [EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--virtual-time-budget=10000", f"--user-data-dir={folder / 'edge'}",
         "--disable-lcd-text", "--force-color-profile=srgb", "--blink-settings=preferredColorScheme=1",  # no coloured edges, the same colours everywhere, light mode
         f"--force-device-scale-factor={scaling}", "--window-size=%d,%d" % size, "--dump-dom", f"--screenshot={shot}", file.as_uri()],
        capture_output=True, encoding="utf-8", errors="replace", timeout=180, env={**os.environ, "TEMP": str(folder), "TMP": str(folder)}).stdout)
    if not look or not shot.exists():
        sys.exit("Edge could not open this page, so nothing was drawn")
    look = json.loads(html.unescape(look[1]))
    if gone := ", ".join(look["gone"]):
        sys.exit(f"this page isn't complete, so nothing was drawn: {gone}{' (is there internet?)' if 'https:' in gone else ''}")
    if look["scrolls"]:
        sys.exit(f"a part of this page would be missing, so nothing was drawn: its <{look['scrolls'][0]}> scrolls by itself")
    return look["size"], shot.read_bytes()


def cut(png, width, height):
    """The top left width x height px of a picture from Edge. A PNG stores each byte as the difference to its neighbours on the left and above, so what
    lies to the right and below can go without reading the rest."""
    wide, tall, *kind = struct.unpack(">IIBBBBB", png[16:29])
    if wide < width or tall < height or kind != [8, 2, 0, 0, 0]:  # 8 bits each of red, green and blue, as Edge writes it
        sys.exit(f"Edge drew {wide} x {tall} px of the kind {kind} where {width} x {height} are needed, so nothing was kept")
    at, parts = 8, []
    while at < len(png):
        size, name = struct.unpack(">I4s", png[at:at + 8])
        parts += [png[at + 8:at + 8 + size]] if name == b"IDAT" else []
        at += 12 + size
    rows, line = zlib.decompress(b"".join(parts)), 1 + 3 * wide
    kept = b"".join(rows[y * line:y * line + 1 + 3 * width] for y in range(height))

    def part(name, data):
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))
    return png[:8] + part(b"IHDR", struct.pack(">II", width, height) + png[24:29]) + part(b"IDAT", zlib.compress(kept, 9)) + part(b"IEND", b"")


def draw(src, out):
    """The picture out of the page src, which is a board of a canvas or a plain page."""
    src, out = Path(src).resolve(), Path(out)
    if out.exists():
        sys.exit(f"{out} is there already: give the new picture a name of its own")
    if not EDGE.exists():
        sys.exit(f"Microsoft Edge is not at {EDGE}, so nothing was drawn")
    text = src.read_text("utf-8")
    if re.search(r"\bclaude\??\.use\b", text):
        sys.exit("only claude.ai can fill in what this page gets with claude.use, so nothing was drawn")
    plain = "<x-dc>" not in text
    page, width, height = (text, PLAIN_WIDTH, 900) if plain else canvas(text)
    page = f"<!doctype html>{HEAD}{with_pictures(page, src.parent)}"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:  # Edge lets go of its own files a moment later
        def opened(tall):
            """Edge's own window is a little smaller while a page loads, so a plain page stands in a frame that has its full size from the start. A board has its
            size in px and needs none, and a frame that is scaled doesn't come out the same each time."""
            frame = f'<iframe srcdoc="{html.escape(page)}" style="display: block; border: 0; width: {width}px; height: {tall}px" sandbox="allow-scripts allow-same-origin">'
            framed = f'<!doctype html>{POLICY}<body style="margin: 0">{frame}</iframe>'
            scaling = 1 if plain else SCALING
            return edge(Path(folder).resolve(), framed if plain else page, (math.ceil(width / scaling), math.ceil(tall / scaling) + 1), scaling)
        if plain:
            height = opened(height)[0][1]
        (across, down), picture = opened(height)
        if across > width + 1 or down > height + 1:
            sys.exit(f"this page needs {across} x {down} px and its picture has {width} x {height}, so a part would be missing and nothing was drawn"
                     f"{' (a height in vh or % grows with the picture)' if plain else ''}")
        picture = cut(picture, width, height)
    with out.open("xb") as f:  # never over a picture that came meanwhile
        f.write(picture)
    print(f"Drawn, {width} x {height} px")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("page", type=Path, help="a canvas's project/<Name>.dc.html or a plain page's index.html")
    parser.add_argument("picture", type=Path, help="the new PNG")
    args = parser.parse_args()
    try:
        draw(args.page, args.picture)
    except subprocess.TimeoutExpired:
        sys.exit("Edge didn't finish this page in time, so nothing was drawn")
    except (OSError, ValueError) as error:
        sys.exit(f"nothing was drawn: {error}")
