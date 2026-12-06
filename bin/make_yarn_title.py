#!/usr/bin/env python3
"""One-off: draw the PUCK title as a Huichol (Wixárika) yarn painting, a nierika.

Writes graphics/yarn-title.svg (an SVG <g> fragment that bin/build.py inlines).

Needs fontTools and shapely (not needed for `make html`):
    python3 -m venv /tmp/v && /tmp/v/bin/pip install fonttools shapely
    /tmp/v/bin/python bin/make_yarn_title.py --font UncialAntiqua-Regular.ttf [--panel]

In a nierika, coloured yarn is pressed into beeswax in rows that follow each
figure's outline, so every shape is a set of nested bands (maroon, red,
orange, yellow, cream at the heart), and the dark ground's rows echo the
figures too. Here the letter skeletons come from Uncial Antiqua (SIL Open Font
License; see graphics/OFL-UncialAntiqua.txt), swollen into soft round bodies;
each is filled with concentric rows of yarn inside a dark maroon outline.
With --panel they are set on a deep purple ground whose rows ripple outward
from the letters, the spaces filled the way Huichol artists fill them: yellow
dots, eight-petalled peyote flowers, zigzag water. A fixed seed keeps the drawing stable between runs.
"""
import argparse
import math
import random
from pathlib import Path

from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parent.parent
WORD = "PUCK"
VIEW_W, BASELINE, TARGET_W, CAP_H = 1000, 262, 780, 200
SWELL = 20         # thicken the glyphs into soft, round bodies
ROW = 5.2          # one row of yarn
SEED = 1990
PANEL = box(14, 24, 986, 398)

# each letter's bands, outside in, like the creatures in the sample nierika
SCHEMES = [
    ["#2a0a10", "#7a1420", "#c8241c", "#ec6a1c", "#f6b21e", "#fbe26a", "#fff4c8"],   # P: fire
    ["#06261c", "#0f5a3a", "#2f9a4a", "#9cc63a", "#f0d23a", "#fbf0a8"],              # U: maize
    ["#07163a", "#123a8a", "#1f72c8", "#3fb0e6", "#9fe0f4", "#eafaff"],              # C: the blue birds
    ["#2a0a10", "#6e1030", "#b8282a", "#e85a2a", "#f39a2a", "#f8d040", "#fff0b0"],   # K: the deer
]
GROUND = ["#2a0f4e", "#331463", "#2a0f4e", "#3a1870"]     # tone-on-tone purple rows
BORDER = ["#f6b21e", "#c8241c", "#3fb0e6", "#7a1420"]
YELLOW, CREAM, MAROON, RED, BLUE = "#f8c823", "#fff4c8", "#5a0f18", "#d8301e", "#3fb0e6"


# ----------------------------------------------------------------- glyphs

class FlatPen(BasePen):
    def __init__(self, glyphset, steps=12):
        super().__init__(glyphset)
        self.contours, self.cur, self.steps = [], [], steps

    def _moveTo(self, p):
        self.cur = [p]

    def _lineTo(self, p):
        self.cur.append(p)

    def _curveToOne(self, p1, p2, p3):
        p0 = self.cur[-1]
        for i in range(1, self.steps + 1):
            t = i / self.steps
            mt = 1 - t
            self.cur.append(tuple(mt ** 3 * a + 3 * mt * mt * t * b + 3 * mt * t * t * c + t ** 3 * d
                                  for a, b, c, d in zip(p0, p1, p2, p3)))

    def _qCurveToOne(self, p1, p2):
        p0 = self.cur[-1]
        for i in range(1, self.steps + 1):
            t = i / self.steps
            mt = 1 - t
            self.cur.append(tuple(mt * mt * a + 2 * mt * t * b + t * t * c for a, b, c in zip(p0, p1, p2)))

    def _closePath(self):
        if len(self.cur) > 2:
            self.contours.append(self.cur)
        self.cur = []

    _endPath = _closePath


def open_k(scale, x0):
    """A k drawn from strokes, for the words (not the title): Uncial Antiqua's k has
    so short an ascender that, swollen into yarn, it reads as an r. This one has a
    tall stem and a clear, open arm and leg. Font units, y up, like the glyphs."""
    def stroke(pts, w):
        return LineString([(x0 + x * scale, BASELINE - y * scale) for x, y in pts]).buffer(w * scale / 2)
    shape = unary_union([stroke([(200, 0), (200, 1640)], 250),             # stem, rising well above c and i
                         stroke([(300, 500), (1080, 1060)], 210),           # arm, up to the x-height
                         stroke([(470, 620), (1180, 0)], 230)])              # leg, down to the baseline
    return shape, 1330 * scale


def glyph_shape(font, ch, scale, x0, plain_k=True):
    if ch == "k" and not plain_k:
        return open_k(scale, x0)
    gs = font.getGlyphSet()
    pen = FlatPen(gs)
    gs[font.getBestCmap()[ord(ch)]].draw(pen)
    shape = None
    for c in pen.contours:
        poly = Polygon([(x0 + x * scale, BASELINE - y * scale) for x, y in c]).buffer(0)
        shape = poly if shape is None else shape.symmetric_difference(poly)
    return shape, gs[font.getBestCmap()[ord(ch)]].width * scale


def letters(font_path, word=WORD, target_w=TARGET_W):
    """One swollen shape per character; target_w=None keeps the font's own widths."""
    font = TTFont(font_path)
    scale = CAP_H / (font["OS/2"].sCapHeight or font["head"].unitsPerEm * 0.7)
    shapes, x = [], 0.0
    for ch in word:
        g, adv = glyph_shape(font, ch, scale, x, plain_k=word == WORD)
        if g is not None:
            shapes.append(g)
        x += adv * 1.12
    minx, _, maxx, _ = unary_union(shapes).bounds
    target_w = target_w or (maxx - minx)
    sx, left = target_w / (maxx - minx), (VIEW_W - target_w) / 2
    return [affinity.translate(affinity.scale(s, xfact=sx, yfact=1, origin=(minx, BASELINE)), left - minx)
            .buffer(SWELL, join_style=1).buffer(-6, join_style=1).buffer(6, join_style=1)
            for s in shapes]


# ----------------------------------------------------------------- yarn

def rings(geom):
    for p in getattr(geom, "geoms", [geom]):
        if p.is_empty or p.geom_type != "Polygon":
            continue
        yield p.exterior
        yield from p.interiors


def d_rings(geom, tol=0.35):
    out = []
    for r in rings(geom.simplify(tol)):
        out.append("M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in r.coords) + "Z")
    return " ".join(out)


def yarn(d, color, w=ROW + 0.4):
    """One row of yarn along d: the strand, then the twist of its plies."""
    return (f'<path d="{d}" stroke="{color}" stroke-width="{w:.1f}"/>'
            f'<path class="ply" d="{d}" stroke-width="{w * .8:.1f}"/>')


def nested(shape, colors):
    """Fill a shape with rows of yarn following its outline, outer colours first."""
    # a solid underfill in the heart colour, so no ground shows between rows
    out, k, g = [f'<path d="{d_rings(shape)}" fill="{colors[-2]}"/>'], 0, shape.buffer(-ROW / 2)
    while not g.is_empty and g.area > 4:
        # one row for each colour inward, then the rows pulse back and forth
        # through the bright bands (never back to the dark outline)
        n = len(colors)
        span = n - 3
        c = colors[k] if k < n else colors[n - 1 - abs((k - n + 1 + span) % (2 * span) - span)]
        out.append(yarn(d_rings(g), c))
        g = g.buffer(-ROW, join_style=1)
        k += 1
    return "".join(out)


def ground(letter_union):
    """Purple rows rippling out from the letters to the edge of the panel."""
    inner = PANEL.buffer(-26)
    out, g, k = [], letter_union.buffer(ROW / 2, join_style=1), 0
    while k < 40:
        ring = g.intersection(inner)
        out.append(yarn(d_rings(ring), GROUND[k % len(GROUND)]))
        g = g.buffer(ROW, join_style=1)
        if g.contains(inner):
            break
        k += 1
    return "".join(out)


def border():
    out, g = [], PANEL.buffer(-ROW / 2, join_style=2)
    for i in range(5):
        out.append(yarn(d_rings(g), BORDER[i % len(BORDER)] if i < 4 else MAROON))
        g = g.buffer(-ROW, join_style=2)
    return "".join(out)


# ----------------------------------------------------------------- fillers

def dot(x, y, r=4.6, c=YELLOW):
    return (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r + 1.6:.1f}" fill="{MAROON}"/>'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{c}"/>'
            f'<circle class="ply" cx="{x:.1f}" cy="{y:.1f}" r="{r * .55:.1f}" stroke-width="2"/>')


def flower(x, y, r, petal=YELLOW, heart=RED):
    out = []
    for i in range(8):
        a = i * math.pi / 4
        px, py = x + r * .55 * math.cos(a), y + r * .55 * math.sin(a)
        out.append(f'<ellipse cx="{px:.1f}" cy="{py:.1f}" rx="{r * .45:.1f}" ry="{r * .2:.1f}" '
                   f'transform="rotate({math.degrees(a):.0f} {px:.1f} {py:.1f})" fill="{petal}" '
                   f'stroke="{MAROON}" stroke-width="1.4"/>')
    out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r * .22:.1f}" fill="{heart}" stroke="{MAROON}" stroke-width="1.2"/>')
    return "".join(out)


def zigzag(x, y, length, amp=5, step=9, c=YELLOW):
    pts = [(x + i * step / 2, y + (amp if i % 2 else -amp)) for i in range(int(length / (step / 2)) + 1)]
    d = "M" + " L".join(f"{a:.1f},{b:.1f}" for a, b in pts)
    return (f'<path d="{d}" fill="none" stroke="{MAROON}" stroke-width="5.4" stroke-linejoin="round" stroke-linecap="round"/>'
            f'<path d="{d}" fill="none" stroke="{c}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>')


def fillers(letter_union, rng):
    """Dots, flowers and zigzag water strewn in the open ground, never touching a letter."""
    inner = PANEL.buffer(-34)
    taken = letter_union.buffer(10)
    out = []
    for kind, n, size, tries in (("flower", 9, 17, 900), ("zig", 6, 0, 900), ("dot", 70, 7, 6000)):
        placed = 0
        for _ in range(tries):
            if placed == n:
                break
            x, y = rng.uniform(*inner.bounds[0::2]), rng.uniform(*inner.bounds[1::2])
            if kind == "zig":
                L = rng.uniform(46, 80)
                foot = box(x - 6, y - 9, x + L + 6, y + 9)
            else:
                foot = Point(x, y).buffer(size + 3)
            if not inner.contains(foot) or foot.intersects(taken):
                continue
            if kind == "flower":
                out.append(flower(x, y, size, YELLOW if rng.random() < .7 else BLUE,
                                  RED if rng.random() < .6 else YELLOW))
            elif kind == "zig":
                out.append(zigzag(x, y, L, c=YELLOW if rng.random() < .6 else "#ec6a1c"))
            else:
                out.append(dot(x, y, rng.uniform(3.8, 5.6), YELLOW if rng.random() < .85 else CREAM))
            taken = taken.union(foot.buffer(4))
            placed += 1
    return "".join(out)


def eye(x, y, r):
    """The round staring eye every Huichol creature has."""
    return (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r + 3:.1f}" fill="{MAROON}"/>'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{CREAM}"/>'
            f'<circle cx="{x + r * .25:.1f}" cy="{y:.1f}" r="{r * .5:.1f}" fill="#1a0a10"/>')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--font", required=True)
    ap.add_argument("--word", help="draw this word instead of the title, at the font's own widths")
    ap.add_argument("--colors", type=int, default=0, help="start the letters' colour schemes here")
    ap.add_argument("--out", help="write a standalone <svg> here (with --word)")
    ap.add_argument("--panel", action="store_true",
                    help="set the letters on a purple yarn ground with border, dots and flowers")
    args = ap.parse_args()
    rng = random.Random(SEED)
    shapes = letters(args.font, args.word, None) if args.word else letters(args.font)
    union = unary_union(shapes)
    body = "".join(f'<g class="yarn-letter">{nested(s, SCHEMES[(i + args.colors) % len(SCHEMES)])}</g>'
                   for i, s in enumerate(shapes))
    # dark outline under each letter, the maroon line that rings every figure
    halo = "".join(yarn(d_rings(s.buffer(ROW, join_style=1)), MAROON) for s in shapes)
    parts = [halo, body]
    if args.panel:      # the purple yarn ground, border and fillers behind the letters
        parts = [f'<path d="{d_rings(PANEL)}" fill="{GROUND[0]}"/>',
                 ground(union), fillers(union, rng), border()] + parts
    svg = f'<g class="yarn" fill="none" stroke-linejoin="round">{"".join(parts)}</g>\n'
    out = ROOT / "graphics" / "yarn-title.svg"
    if args.word:       # a standalone picture of the word, cropped to its outline
        x0, _, x1, _ = union.buffer(ROW + 2).bounds
        y0, y1 = 50, 370      # the same height for every word, so a row of them shares a baseline
        svg = (f'<svg class="yarn-word" xmlns="http://www.w3.org/2000/svg" '
               f'viewBox="{x0:.0f} {y0:.0f} {x1 - x0:.0f} {y1 - y0:.0f}">{svg}</svg>\n')
        out = Path(args.out).resolve()
    try:
        shown = out.relative_to(ROOT)
    except ValueError:
        shown = out
    out.write_text(svg, encoding="utf-8")
    print(f"wrote {shown} ({len(svg) // 1024} KB)")


if __name__ == "__main__":
    main()
