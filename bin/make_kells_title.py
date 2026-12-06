#!/usr/bin/env python3
"""One-off: draw the PUCK title as a Book-of-Kells-style illuminated graphic.

Writes graphics/kells-title.svg (an SVG <g> fragment that bin/build.py inlines).

Needs fontTools and shapely (not needed for `make html`):
    python3 -m venv /tmp/v && /tmp/v/bin/pip install fonttools shapely
    /tmp/v/bin/python bin/make_kells_title.py --font UncialAntiqua-Regular.ttf

The letter skeletons come from Uncial Antiqua (SIL Open Font License; see
graphics/OFL-UncialAntiqua.txt), thickened into broad panels. Everything else
is generated: vine-scroll growing through each letter (stems, spiral
tendrils, leaves, berries) and Insular beasts — a serpent coiling round the
stem of the K, a long-necked bird perched on the P, a beast's head biting the
end of the C. Vines and serpent pass alternately over and under the letter
contours. A fixed seed keeps the drawing stable between runs.
"""
import argparse
import math
import random
from pathlib import Path

from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parent.parent
WORD = "PUCK"
VIEW_W, BASELINE, TARGET_W, CAP_H = 1000, 250, 800, 205
WEIGHT = 15        # thicken the glyphs into broad panels
OUTLINE = 5        # ink contour
SEED = 1990

INK, GOLD, PAPER, RED, PURPLE, GREEN = ("var(--ink)", "var(--gold)", "var(--paper)",
                                        "var(--red)", "var(--purple)", "var(--verdigris)")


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


def glyph_shape(font, ch, scale, x0):
    gs = font.getGlyphSet()
    pen = FlatPen(gs)
    g = gs[font.getBestCmap()[ord(ch)]]
    g.draw(pen)
    shape = None
    for c in pen.contours:
        poly = Polygon([(x0 + x * scale, BASELINE - y * scale) for x, y in c]).buffer(0)
        shape = poly if shape is None else shape.symmetric_difference(poly)
    return shape, g.width * scale


def letter_panels(font_path):
    font = TTFont(font_path)
    scale = CAP_H / (font["OS/2"].sCapHeight or font["head"].unitsPerEm * 0.7)
    shapes, x = [], 0.0
    for ch in WORD:
        g, adv = glyph_shape(font, ch, scale, x)
        shapes.append(g)
        x += adv * 1.06
    minx, _, maxx, _ = unary_union(shapes).bounds
    sx, left = TARGET_W / (maxx - minx), (VIEW_W - TARGET_W) / 2
    return [affinity.translate(affinity.scale(s, xfact=sx, yfact=1, origin=(minx, BASELINE)), left - minx)
            .buffer(WEIGHT, join_style=1) for s in shapes]


# ----------------------------------------------------------------- svg helpers

def d_poly(geom):
    out = []
    for p in getattr(geom, "geoms", [geom]):
        if p.is_empty:
            continue
        for ring in [p.exterior, *p.interiors]:
            out.append("M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in ring.coords) + "Z")
    return " ".join(out)


def d_line(pts):
    return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)


def stroke(pts, color, w, edge=1.6):
    """An ink-edged ribbon along pts."""
    d = d_line(pts)
    return (f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="{w + 2 * edge:.1f}" '
            f'stroke-linecap="round" stroke-linejoin="round"/>'
            f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{w:.1f}" '
            f'stroke-linecap="round" stroke-linejoin="round"/>')


def shape(d, fill, sw=1.8, extra=""):
    return f'<path d="{d}" fill="{fill}" stroke="{INK}" stroke-width="{sw}" stroke-linejoin="round" {extra}/>'


# ----------------------------------------------------------------- vine-scroll

def spiral(cx, cy, r0, a0, turns, sense, n=26):
    pts = []
    for i in range(n + 1):
        t = i / n
        a = a0 + sense * turns * 2 * math.pi * t
        r = r0 * (1 - 0.8 * t)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def leaf(x, y, ang, length, width, fill):
    ca, sa = math.cos(ang), math.sin(ang)

    def P(u, v):
        return f"{x + u * ca - v * sa:.1f},{y + u * sa + v * ca:.1f}"
    d = (f"M {P(0, 0)} Q {P(length * .5, width)} {P(length, 0)} Q {P(length * .5, -width)} {P(0, 0)} Z")
    vein = f"M {P(length * .15, 0)} L {P(length * .8, 0)}"
    return shape(d, fill, 1.4) + f'<path d="{vein}" stroke="{INK}" stroke-width="0.9" fill="none"/>'


def centre_stem(region, start, heading, taken, step=4.0, max_steps=400):
    """Grow a stem along the middle of a stroke: at each step pick the heading
    (within ±60° of the current one) that keeps furthest from the letter's edge
    and from stems already drawn."""
    edge = region.boundary
    pts = [start]
    for _ in range(max_steps):
        x, y = pts[-1]
        best = None
        for k in range(-6, 7):
            h = heading + k * math.pi / 18
            nx, ny = x + step * math.cos(h), y + step * math.sin(h)
            p = Point(nx, ny)
            if not region.contains(p):
                continue
            d_edge = edge.distance(p)
            d_taken = min((math.dist((nx, ny), q) for q in taken), default=99)
            if d_edge < 6 or d_taken < 10:
                continue
            score = d_edge - 0.15 * abs(k) + min(d_taken, 30) * 0.4
            if best is None or score > best[0]:
                best = (score, h, (nx, ny))
        if best is None:
            break
        heading = best[1]
        pts.append(best[2])
        if len(pts) > 4:
            taken.append(pts[-4])
    taken.extend(pts[-4:])
    return pts


def scroll_along(rng, region, stem, taken_sp):
    """Pack spiral tendrils alternately either side of a stem, each sized to the
    room between stem and letter edge; leaves and berries between."""
    edge = region.boundary
    out = []
    side, i = 1, 3
    while i < len(stem) - 3:
        x, y = stem[i]
        tx, ty = stem[i + 1][0] - stem[i - 1][0], stem[i + 1][1] - stem[i - 1][1]
        L = math.hypot(tx, ty) or 1
        nx, ny = -ty / L * side, tx / L * side
        # room on this side
        room = 0
        for r in range(2, 40):
            p = Point(x + nx * r, y + ny * r)
            if not region.contains(p) or edge.distance(p) < 3:
                break
            room = r
        r = min((room - 3) / 2, 9.5)
        if r >= 3.2:
            cx, cy = x + nx * (r + 2.5), y + ny * (r + 2.5)
            if all(math.dist((cx, cy), q) > r + qr + 1.5 for q, qr in taken_sp):
                a0 = math.atan2(y - cy, x - cx)
                sense = 1 if side > 0 else -1
                out.append(("tendril", [(x, y)] + spiral(cx, cy, r, a0, 1.6, sense, 34)))
                if r > 6:   # a second, inner curl inside the larger spirals
                    out.append(("curl", spiral(cx, cy, r * .45, a0 + math.pi, 1.1, -sense, 18)))
                if r > 8 and rng.random() < .35:
                    out.append(("berries", (cx, cy)))
                taken_sp.append(((cx, cy), r))
                side = -side
                i += max(3, int((2 * r + 4) / 4.0 / 2))
                continue
        if rng.random() < 0.25 and room > 10:
            out.append(("leaf", (x, y, math.atan2(ny, nx) + rng.uniform(-.5, .5))))
        side = -side
        i += 2
    return out


def vines_for(rng, panel):
    """Fill a letter with vine-scroll: stems along its strokes, re-seeded at the
    emptiest remaining point until the letter is full."""
    out = []
    taken, taken_sp = [], []
    inner = panel.buffer(-8)
    for _ in range(24):
        # seed: the interior point furthest from everything drawn so far
        best = None
        minx, miny, maxx, maxy = inner.bounds
        for _ in range(500):
            p = (rng.uniform(minx, maxx), rng.uniform(miny, maxy))
            if not inner.contains(Point(p)):
                continue
            d = min([math.dist(p, q) for q in taken] + [math.dist(p, c) - r for c, r in taken_sp] + [99])
            if best is None or d > best[0]:
                best = (d, p)
        if best is None or best[0] < 11:
            break
        stem = centre_stem(panel, best[1], rng.uniform(0, 2 * math.pi), taken)
        if len(stem) < 6:
            taken.append(best[1])
            continue
        out.append(stroke(stem, GOLD, 2.4, 1.2))
        # a row of tiny red-lead dots beside each stem, as in the manuscript
        for j in range(4, len(stem) - 4, 4):
            (x0, y0), (x1, y1) = stem[j - 1], stem[j + 1]
            L = math.hypot(x1 - x0, y1 - y0) or 1
            out.append(f'<circle cx="{stem[j][0] + (y1 - y0) / L * 3.6:.1f}" '
                       f'cy="{stem[j][1] - (x1 - x0) / L * 3.6:.1f}" r="0.9" fill="{RED}"/>')
        for kind, data in scroll_along(rng, panel, stem, taken_sp):
            if kind == "tendril":
                out.append(stroke(data, GOLD, 1.7, 1.0))
            elif kind == "curl":
                out.append(stroke(data, PAPER, 1.0, 0.7))
            elif kind == "leaf":
                x, y, a = data
                out.append(leaf(x, y, a, 10, 3.6, GREEN if rng.random() < .6 else PAPER))
            elif kind == "berries":
                x, y = data
                for k in range(3):
                    a = k * 2.1 + rng.random()
                    out.append(f'<circle cx="{x + 2.6 * math.cos(a):.1f}" cy="{y + 2.6 * math.sin(a):.1f}" '
                               f'r="2" fill="{RED}" stroke="{INK}" stroke-width="0.8"/>')
    return out


def climbers(rng, panel, n):
    """Tendrils that climb out across the letter's edge and curl on the ground,
    alternately over and under the contour."""
    under, over = [], []
    ring = panel.exterior
    for k in range(n):
        t = (k + rng.random() * .6) / n
        p = ring.interpolate(t * ring.length)
        q = ring.interpolate((t * ring.length + 3) % ring.length)
        tx, ty = q.x - p.x, q.y - p.y
        L = math.hypot(tx, ty) or 1
        nx, ny = ty / L, -tx / L                      # outward normal (ring is CCW in y-down? test)
        if panel.contains(Point(p.x + nx * 6, p.y + ny * 6)):
            nx, ny = -nx, -ny
        r = rng.uniform(6, 9)
        cx, cy = p.x + nx * (r + 5), p.y + ny * (r + 5)
        a0 = math.atan2(p.y - cy, p.x - cx)
        inside = (p.x - nx * 10, p.y - ny * 10)
        pts = [inside, (p.x, p.y)] + spiral(cx, cy, r, a0, 1.2, rng.choice((-1, 1)))
        (over if k % 2 == 0 else under).append(stroke(pts, GOLD, 2.2, 1.3))
    return under, over


# ----------------------------------------------------------------- beasts

def serpent(panel, rng):
    """A serpent coiling round the vertical stem of a letter (the K)."""
    minx, miny, maxx, maxy = panel.bounds
    # find the stem: the x where a vertical line inside the panel is longest
    xs = [minx + (maxx - minx) * (0.02 + 0.5 * i / 60) for i in range(61)]
    lens = [LineString([(x, miny - 1), (x, maxy + 1)]).intersection(panel).length for x in xs]
    top_len = max(lens)
    stem_xs = [x for x, L in zip(xs, lens) if L > top_len * 0.93]
    xc = (min(stem_xs) + max(stem_xs)) / 2
    half = (max(stem_xs) - min(stem_xs)) / 2 + 16
    top, bot = miny + 30, maxy - 22
    n = 160
    centre = []
    for i in range(n + 1):
        t = i / n
        y = top + (bot - top) * t
        x = xc + half * math.sin(t * 2 * math.pi * 2.25)
        centre.append((x, y))
    widths = [8 * (0.35 + 0.65 * math.sin(math.pi * min(1, (i / n) * 1.05)) ) for i in range(n + 1)]
    # split into runs that pass over / under the stem (by direction of travel)
    under, over = [], []
    run, run_over = [], None
    for i, (x, y) in enumerate(centre):
        going_left = i + 1 < len(centre) and centre[i + 1][0] < x
        if run_over is None:
            run_over = going_left
        if going_left != run_over and len(run) > 2:
            (over if run_over else under).append(ribbon(run, [widths[j] for j in range(i - len(run), i)]))
            run = run[-1:]
            run_over = going_left
        run.append((x, y))
    if len(run) > 2:
        (over if run_over else under).append(ribbon(run, widths[-len(run):]))
    # head at the top, looking right
    hx, hy = centre[0]
    head = (shape(f"M {hx - 8:.1f},{hy + 6:.1f} C {hx - 12:.1f},{hy - 14:.1f} {hx + 14:.1f},{hy - 20:.1f} "
                  f"{hx + 24:.1f},{hy - 6:.1f} C {hx + 18:.1f},{hy + 4:.1f} {hx + 4:.1f},{hy + 10:.1f} "
                  f"{hx - 8:.1f},{hy + 6:.1f} Z", PURPLE, 2.2)
            + f'<circle cx="{hx + 8:.1f}" cy="{hy - 6:.1f}" r="3.2" fill="{PAPER}" stroke="{INK}" stroke-width="1.2"/>'
            + f'<circle cx="{hx + 8.6:.1f}" cy="{hy - 6:.1f}" r="1.3" fill="{INK}"/>'
            + f'<path d="M {hx + 23:.1f},{hy - 6:.1f} l 9,-2 m -9,2 l 9,3" stroke="{RED}" stroke-width="1.6" fill="none"/>')
    over.append(head)
    return under, over


def triskele(cx, cy, R):
    """A Kells triple-spiral roundel."""
    out = [f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{R + 3:.1f}" fill="{INK}"/>',
           f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{R:.1f}" fill="{RED}" stroke="{GOLD}" stroke-width="1.6"/>']
    for k in range(3):
        a = k * 2 * math.pi / 3 - math.pi / 2
        sx, sy = cx + R * .48 * math.cos(a), cy + R * .48 * math.sin(a)
        pts = [(cx, cy)] + spiral(sx, sy, R * .45, a + math.pi, 1.7, 1, 40)
        out.append(stroke(pts, GOLD, 2.6, 1.3))
    out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="2.4" fill="{PAPER}" stroke="{INK}" stroke-width="1"/>')
    return "".join(out)


def ribbon(pts, widths):
    """A tapering ribbon body: filled polygon with ink edge and a spine of spots."""
    left, right = [], []
    for i, (x, y) in enumerate(pts):
        a = pts[min(i + 1, len(pts) - 1)]
        b = pts[max(i - 1, 0)]
        tx, ty = a[0] - b[0], a[1] - b[1]
        L = math.hypot(tx, ty) or 1
        nx, ny = -ty / L, tx / L
        w = widths[min(i, len(widths) - 1)]
        left.append((x + nx * w, y + ny * w))
        right.append((x - nx * w, y - ny * w))
    d = d_line(left + right[::-1]) + "Z"
    spots = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="1.6" fill="{RED}"/>'
                    for k, (x, y) in enumerate(pts) if k % 5 == 2)
    return shape(d, PURPLE, 2.0) + spots


def bird(x, y, s, flip=False):
    """An Insular long-necked bird, feet at (x, y), scale s (≈100 units tall at s=1)."""
    tf = f'transform="translate({x:.1f} {y:.1f}) scale({-s if flip else s:.3f} {s:.3f})"'
    parts = [
        # tail curling down behind
        f'<path d="M -18,-22 C -52,-22 -66,8 -44,16 C -30,21 -24,4 -36,0" fill="none" stroke="{INK}" stroke-width="11" stroke-linecap="round"/>',
        f'<path d="M -18,-22 C -52,-22 -66,8 -44,16 C -30,21 -24,4 -36,0" fill="none" stroke="{RED}" stroke-width="7" stroke-linecap="round"/>',
        # legs
        f'<path d="M -2,-10 L -5,0 M -5,0 l -5,1 M -5,0 l 4,1 M 9,-10 L 9,0 M 9,0 l -4,1 M 9,0 l 5,1" stroke="{INK}" stroke-width="2.4" fill="none" stroke-linecap="round"/>',
        # body
        shape("M -22,-20 C -32,-48 8,-62 26,-46 C 36,-36 32,-16 10,-9 C -6,-4 -16,-8 -22,-20 Z", PURPLE, 2.4),
        # wing with feather scallops
        shape("M -12,-38 C 2,-56 24,-52 25,-38 C 12,-34 -2,-28 -12,-38 Z", GOLD, 2),
        f'<path d="M -4,-39 q 4,-4 8,0 q 4,-4 8,0 q 4,-4 8,0" fill="none" stroke="{INK}" stroke-width="1.3"/>',
        # neck and head
        shape("M 14,-44 C 6,-66 18,-90 36,-95 C 46,-97 50,-88 44,-81 C 32,-78 27,-64 29,-44 Z", PURPLE, 2.4),
        shape("M 46,-90 L 62,-85 L 45,-80 Z", GOLD, 1.8),
        f'<circle cx="39" cy="-88" r="4" fill="{PAPER}" stroke="{INK}" stroke-width="1.4"/><circle cx="40" cy="-88" r="1.6" fill="{INK}"/>',
        # crest curl
        f'<path d="M 32,-96 C 26,-110 42,-114 40,-103 C 39,-98 34,-100 35,-103" fill="none" stroke="{INK}" stroke-width="4.5" stroke-linecap="round"/>',
        f'<path d="M 32,-96 C 26,-110 42,-114 40,-103 C 39,-98 34,-100 35,-103" fill="none" stroke="{GOLD}" stroke-width="2" stroke-linecap="round"/>',
        # breast spots
        "".join(f'<circle cx="{cx}" cy="{cy}" r="1.8" fill="{GOLD}"/>' for cx, cy in [(0, -22), (8, -26), (-8, -28), (2, -32)]),
    ]
    return f'<g {tf}>{"".join(parts)}</g>'


def beast_head(x, y, s, ang):
    """A Kells beast's head with open jaws at (x, y) (jaws open toward +x before rotation)."""
    tf = f'transform="translate({x:.1f} {y:.1f}) rotate({math.degrees(ang):.1f}) scale({s:.3f})"'
    parts = [
        # ear lappet curling back into a spiral
        f'<path d="M -26,-14 C -46,-34 -70,-22 -62,-6 C -56,4 -46,-6 -52,-12" fill="none" stroke="{INK}" stroke-width="9" stroke-linecap="round"/>',
        f'<path d="M -26,-14 C -46,-34 -70,-22 -62,-6 C -56,4 -46,-6 -52,-12" fill="none" stroke="{GOLD}" stroke-width="5" stroke-linecap="round"/>',
        # skull and upper jaw
        shape("M -34,4 C -40,-20 -14,-30 4,-24 C 18,-20 28,-14 34,-6 L 14,-4 C 6,-4 -2,0 -6,6 Z", PURPLE, 2.4),
        # lower jaw
        shape("M -30,10 C -20,20 4,22 26,12 L 10,6 C 2,8 -6,8 -12,6 Z", PURPLE, 2.2),
        # teeth
        f'<path d="M 30,-6 l -3,5 l -3,-5 l -3,5 l -3,-5 M 22,11 l -3,-5 l -3,5 l -3,-5" fill="{PAPER}" stroke="{INK}" stroke-width="1"/>',
        # tongue
        f'<path d="M -4,7 C 10,6 24,4 40,0 C 34,6 36,10 42,12" fill="none" stroke="{RED}" stroke-width="3" stroke-linecap="round"/>',
        # eye: almond with spiral pupil
        shape("M -14,-12 Q -6,-20 4,-12 Q -6,-6 -14,-12 Z", PAPER, 1.4),
        f'<circle cx="-5" cy="-12" r="2.2" fill="{INK}"/>',
        # mane ribbon running back along the letter
        f'<path d="M -34,4 C -50,14 -66,10 -80,4" fill="none" stroke="{INK}" stroke-width="12" stroke-linecap="round"/>',
        f'<path d="M -34,4 C -50,14 -66,10 -80,4" fill="none" stroke="{PURPLE}" stroke-width="8" stroke-linecap="round"/>',
    ]
    return f'<g {tf}>{"".join(parts)}</g>'


# ----------------------------------------------------------------- compose

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--font", required=True)
    args = ap.parse_args()
    rng = random.Random(SEED)
    panels = letter_panels(args.font)
    P, U, C, K = panels

    under, over = [], []
    for panel in panels:
        over += vines_for(rng, panel)
        u, o = climbers(rng, panel, 6)
        under += u
        over += o

    su, so = serpent(K, rng)
    under += su
    over += so

    # bird perched on the top of the P's bowl
    pminx, pminy, pmaxx, _ = P.bounds
    top = min((pt for pt in P.exterior.coords if pt[0] > pminx + (pmaxx - pminx) * .45), key=lambda q: q[1])
    over.append(bird(top[0], top[1] + 4, 0.8))

    # beast's head biting the foot of the P's descender, looking up
    foot = max(P.exterior.coords, key=lambda q: q[1])
    over.append(beast_head(foot[0] + 4, foot[1] + 16, 0.8, -math.pi / 2 - 0.35))

    # triskele roundel in the bowl of the P
    for hole in P.interiors:
        hp = Polygon(hole)
        if hp.area > 1500:
            c = hp.representative_point() if not hp.centroid.within(hp) else hp.centroid
            R = hp.exterior.distance(c) - 3
            over.append(triskele(c.x, c.y, R))
    # small birds perched on the tops of U and K, pecking at the vines
    for panel, frac, flip in ((U, .12, False), (C, .5, True)):
        minx, miny, maxx, _ = panel.bounds
        cand = [pt for pt in panel.exterior.coords if minx + (maxx - minx) * (frac - .1) < pt[0] < minx + (maxx - minx) * (frac + .1)]
        if cand:
            t = min(cand, key=lambda q: q[1])
            over.append(bird(t[0], t[1] + 3, 0.42, flip))

    parts = ['<g class="kells">']
    parts += under
    for i, panel in enumerate(panels, 1):
        parts.append(f'<path class="kells-ink" d="{d_poly(panel.buffer(OUTLINE, join_style=1))}"/>')
        parts.append(f'<path class="kells-body k{i}" d="{d_poly(panel)}"/>')
        parts.append(f'<path class="kells-inline" d="{d_poly(panel.buffer(-3.5, join_style=1))}"/>')
        parts.append(f'<path class="kells-rule" d="{d_poly(panel.buffer(-6.5, join_style=1))}"/>')
    parts += over
    parts.append("</g>")
    out = ROOT / "graphics" / "kells-title.svg"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(parts) + "\n", encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT)} ({out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
