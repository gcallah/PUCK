#!/usr/bin/env python3
"""One-off: draw the PUCK title as Book-of-Kells-style Insular majuscules.

Writes graphics/kells-title.svg (an SVG <g> fragment that bin/build.py inlines).

Needs fontTools and shapely (not needed for `make html`):
    python3 -m venv /tmp/v && /tmp/v/bin/pip install fonttools shapely
    /tmp/v/bin/python bin/make_kells_title.py --font UncialAntiqua-Regular.ttf

The letterforms come from Uncial Antiqua (SIL Open Font License; see
graphics/OFL-UncialAntiqua.txt). Each glyph is thickened, given an ink
contour, and ringed with red-lead dots set a fixed distance outside the
contour, as on the initials of the Book of Kells. Fills (interlace on
pigment grounds) are applied in style.css via classes k1..k4.
"""
import argparse
from pathlib import Path

from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont
from shapely.geometry import Polygon
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parent.parent
WORD = "PUCK"
VIEW_W, BASELINE, TARGET_W, CAP_H = 1000, 250, 800, 210   # SVG units
WEIGHT = 9        # extra stroke weight added to each glyph
OUTLINE = 6       # ink contour width outside that
DOT_GAP = 13      # distance from contour to dot centres
DOT_R = 4.2
DOT_STEP = 15     # spacing of dots along the contour


class FlatPen(BasePen):
    """Collect glyph contours as flattened point lists."""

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
    name = font.getBestCmap()[ord(ch)]
    pen = FlatPen(gs)
    gs[name].draw(pen)
    shape = None
    for c in pen.contours:
        poly = Polygon([(x0 + x * scale, BASELINE - y * scale) for x, y in c]).buffer(0)
        shape = poly if shape is None else shape.symmetric_difference(poly)
    return shape, gs[name].width * scale


def path_d(geom):
    polys = getattr(geom, "geoms", [geom])
    out = []
    for p in polys:
        for ring in [p.exterior, *p.interiors]:
            pts = list(ring.coords)
            out.append("M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + "Z")
    return " ".join(out)


def dots_along(geom, gap, step, r):
    ring_geom = geom.buffer(gap, join_style=1)
    polys = getattr(ring_geom, "geoms", [ring_geom])
    out = []
    for p in polys:
        for ring in [p.exterior, *[i for i in p.interiors if Polygon(i).area > 1500]]:
            n = max(int(ring.length // step), 3)
            for k in range(n):
                pt = ring.interpolate(k * ring.length / n)
                out.append(f'<circle cx="{pt.x:.1f}" cy="{pt.y:.1f}" r="{r}"/>')
    return "".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--font", required=True)
    args = ap.parse_args()
    font = TTFont(args.font)
    cap = font["OS/2"].sCapHeight or font["head"].unitsPerEm * 0.7
    scale = CAP_H / cap
    # lay out at natural advances, then rescale horizontally to TARGET_W
    shapes, x = [], 0.0
    for ch in WORD:
        g, adv = glyph_shape(font, ch, scale, x)
        shapes.append(g)
        x += adv
    union = unary_union(shapes)
    minx, _, maxx, _ = union.bounds
    sx = TARGET_W / (maxx - minx)
    from shapely import affinity
    left = (VIEW_W - TARGET_W) / 2
    shapes = [affinity.translate(affinity.scale(s, xfact=sx, yfact=1, origin=(minx, BASELINE)), left - minx)
              for s in shapes]

    parts = ['<g class="kells">']
    parts.append('<g class="kells-dots">' + "".join(
        dots_along(s.buffer(WEIGHT, join_style=1), OUTLINE + DOT_GAP, DOT_STEP, DOT_R) for s in shapes) + "</g>")
    for i, s in enumerate(shapes, 1):
        body = s.buffer(WEIGHT, join_style=1)
        parts.append(f'<path class="kells-ink" d="{path_d(body.buffer(OUTLINE, join_style=1))}"/>')
        parts.append(f'<path class="kells-body k{i}" d="{path_d(body)}"/>')
        inner = body.buffer(-7, join_style=1)
        if not inner.is_empty:
            parts.append(f'<path class="kells-inline" d="{path_d(inner)}"/>')
    parts.append("</g>")
    out = ROOT / "graphics" / "kells-title.svg"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(parts) + "\n", encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT)} ({out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
