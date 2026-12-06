#!/usr/bin/env python3
"""Build the PUCK site into docs/.

    make html        (or: python3 bin/build.py)

For now the site is a single landing page in the manner of a 1960s
San Francisco dance-hall poster (Kelley/Mouse, Wes Wilson, Moscoso):
flat inks, vibrating complementary colours, Secession-style lettering, a
mandala emblem whose centre is a live kaleidoscopic fractal (trip.js).

The novel's text lives in text/ (written once by bin/import.py) as raw
material for the maze; it is deliberately not published as chapter pages.
"""
import hashlib
import html
import json
import math
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs"
STATIC = ["style.css", "trip.js"]
TEXT = ROOT / "text"

# The home page is divided into len(REGIONS) wedges radiating from the mandala's
# centre, clockwise from twelve o'clock; clicking in a wedge opens its fragment.
# Add entries to add regions. Each fragment is a run of paragraphs:
#   text: (unit slug, section, first paragraph, last paragraph or None for end of section)
#         counted as in structure/scenes.json (body paragraphs only, from 0)
#   bg:   background image in graphics/bg/ (credited in graphics/bg/SOURCES.md)
#   mood: CSS filter applied to the image, and a tint laid over it
REGIONS = [
    {"text": ("prologue", "1", 1, None),       # the San Francisco crash: "Puck you all!"
     "bg": None, "mood": "", "tint": "transparent"},
    {"text": ("i-the-tower", "1", 0, 2),       # Hartomes captive in Solyp Tower
     "bg": None, "mood": "", "tint": "transparent"},
    {"text": ("intermission", "2", 0, 5),      # "you" wake in a body: "Welcome back"
     "bg": None, "mood": "", "tint": "transparent"},
    {"text": ("epilogue", "2", 0, None),       # the Stella Blue ending
     "bg": None, "mood": "", "tint": "transparent"},
]

SITE_TITLE = "PUCK"
AUTHOR = "Gene Callahan"
AUTHOR_URL = "https://gcallah.github.io/"   # the author's name always links home
FONTS_URL = ("https://fonts.googleapis.com/css2?family=Federant&family=Metamorphous"
             "&family=IM+Fell+English:ital@0;1&display=swap")
PRESENTER = "The Parallel Universal Consciousness Kompany presents"
HOME_EPIGRAPH = (
    "I have had a dream, past the wit of man to say what dream it was. Man is but "
    "an ass, if he go about to expound this dream.",
    "A Midsummer Night’s Dream",
)
RING_TEXT = "gate gate pāragate pārasaṃgate bodhi svāhā om ✦ " * 2
FOOTER = f"PUCK © 1990 {AUTHOR}. All rights reserved."  # plain text; linked in billing


def petal(r1, r2, w, curl):
    """An Art Nouveau whiplash petal pointing up (−y), base at radius r1, tip at r2."""
    mid = (r1 + r2) / 2
    return (f"M {-w:.1f},{-r1:.1f} "
            f"C {-w * 2.1:.1f},{-mid:.1f} {-curl:.1f},{-r2 + 40:.1f} 0,{-r2:.1f} "
            f"C {curl:.1f},{-r2 + 40:.1f} {w * 2.1:.1f},{-mid:.1f} {w:.1f},{-r1:.1f} Z")


def ring_of(n, shape, cls, offset=0.0):
    return "".join(f'<path class="{cls}" d="{shape}" transform="rotate({offset + i * 360 / n:.3f})"/>'
                   for i in range(n))


def dots(n, r, size, cls):
    return "".join(
        f'<circle class="{cls}" cx="{r * math.cos(2 * math.pi * i / n):.1f}" '
        f'cy="{r * math.sin(2 * math.pi * i / n):.1f}" r="{size}"/>' for i in range(n))


def scallops(n, r, depth, cls):
    pts = []
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        am = (a0 + a1) / 2
        pts.append(f"M {r * math.cos(a0):.1f},{r * math.sin(a0):.1f} "
                   f"Q {(r + depth) * math.cos(am):.1f},{(r + depth) * math.sin(am):.1f} "
                   f"{r * math.cos(a1):.1f},{r * math.sin(a1):.1f}")
    return f'<path class="{cls}" d="{" ".join(pts)}"/>'


# A seated Buddha in meditation: ushnisha, head, shoulders and arms, hands in lap,
# legs in lotus. Drawn in a 100 x 120 box, head up.
BUDDHA_SYMBOL = """<symbol id="buddha" viewBox="0 0 100 120">
    <circle cx="50" cy="9" r="7"/>
    <ellipse cx="50" cy="26" rx="13" ry="15"/>
    <path d="M 34,46 Q 50,39 66,46 Q 81,52 79,70 Q 77,84 70,89 L 30,89 Q 23,84 21,70 Q 19,52 34,46 Z"/>
    <path d="M 4,106 Q 8,86 32,86 L 68,86 Q 92,86 96,106 Q 50,121 4,106 Z"/>
  </symbol>"""


def ring_of_use(n, cls, width, seat, offset=0.0):
    """n Buddhas of the given width on each flame's axis, base seated at radius `seat`."""
    h = width * 1.2
    return "".join(
        f'<use class="{cls}" href="#buddha" x="{-width / 2:.1f}" y="{-seat - h:.1f}" '
        f'width="{width}" height="{h:.1f}" transform="rotate({offset + i * 360 / n:.3f})"/>'
        for i in range(n))


def mandala_svg():
    outer = ring_of(16, petal(318, 488, 30, 8), "petal-a")
    vein = ring_of(16, petal(318, 462, 24, 4), "vein-a")
    outer2 = ring_of(16, petal(318, 430, 18, 5), "petal-b", 360 / 32)
    vein2 = ring_of(16, petal(318, 414, 15, 3), "vein-b", 360 / 32)
    # a Buddha seated in each inner flame, scaled to the flame, his lotus base
    # resting on the outer rim of the ring of words (r = 318)
    buddhas = (ring_of_use(16, "buddha-a", 34, 319) +
               ring_of_use(16, "buddha-b", 22, 319, 360 / 32))
    inner = ring_of(32, petal(242, 276, 8, 2), "petal-c")
    return f"""<svg class="mandala" viewBox="-500 -500 1000 1000" aria-hidden="true">
  <defs>{BUDDHA_SYMBOL}<path id="ring-path" d="M 0,-291 A 291,291 0 1 1 -0.1,-291"/></defs>
  <g class="spin-slow">{outer}{vein}{outer2}{vein2}
    {scallops(48, 318, 16, "scallop")}{buddhas}</g>
  <circle class="band" r="277"/>
  <circle class="rim-thin" r="313"/>
  <g class="spin-back">{inner}</g>
  <text class="ring-text"><textPath href="#ring-path" textLength="1805" lengthAdjust="spacing">{esc(RING_TEXT)}</textPath></text>
  <circle class="rim-thin" r="280"/>
  <circle class="ring-red" r="226"/>
  {dots(60, 226, 3.2, "dot")}
  <circle class="rim" r="208"/>
</svg>"""


def interlace(pid, ground, band, size=14):
    """A faint woven ground: thin tone-on-tone diagonal threads, over and under."""
    t = size
    diag = [(-2, -2, t + 2, t + 2), (-2, t - 2, 2, t + 2), (t - 2, -2, t + 2, 2)]
    anti = [(-2, t / 2 + 2, t / 2 + 2, -2), (t / 2 - 2, t + 2, t + 2, t / 2 - 2)]
    over = [(t * .75 - 2.5, t * .75 + 2.5, t * .75 + 2.5, t * .75 - 2.5)]

    def rib(segs):
        return "".join(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{ground}" stroke-width="3"/>'
                       f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{band}" stroke-width="1.4" '
                       f'stroke-opacity=".28"/>' for x1, y1, x2, y2 in segs)
    return (f'<pattern id="{pid}" width="{t}" height="{t}" patternUnits="userSpaceOnUse">'
            f'<rect width="{t}" height="{t}" fill="{ground}"/>{rib(anti)}{rib(diag)}{rib(over)}</pattern>')


# The PUCK title, drawn once by bin/make_kells_title.py (Insular majuscules with
# ink contour and red-lead dots); fills come from the interlace patterns below.
KELLS_TITLE = (ROOT / "graphics" / "kells-title.svg").read_text(encoding="utf-8")

# Book of Kells pigments: each letter woven on its own ground
KELLS_PATTERNS = (interlace("kells-1", "var(--ink)", "var(--gold)") +
                  interlace("kells-2", "var(--red)", "var(--paper)") +
                  interlace("kells-3", "var(--ink)", "var(--gold)") +
                  interlace("kells-4", "var(--red)", "var(--paper)"))


def frame_corner(cls):
    return f"""<svg class="corner {cls}" viewBox="0 0 100 100" aria-hidden="true">
  <path d="M4,96 V40 C4,18 18,4 40,4 H96 M16,96 V46 C16,28 28,16 46,16 H96
           M30,60 C30,40 40,30 60,30 C48,38 40,48 40,62 C40,74 50,80 58,74"/>
  <circle cx="58" cy="58" r="5"/>
</svg>"""


def esc(s):
    return html.escape(s, quote=False)


def index_page():
    quote, cite = HOME_EPIGRAPH
    corners = "".join(frame_corner(c) for c in ("tl", "tr", "bl", "br"))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{SITE_TITLE}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS_URL}">
<link rel="stylesheet" href="style.css">
</head>
<body>
<main class="poster">
  {corners}
  <p class="presenter">{esc(PRESENTER)}</p>
  <svg class="title" viewBox="0 10 1000 395" role="img" aria-label="PUCK">
    <defs>{KELLS_PATTERNS}</defs>
    {KELLS_TITLE}
  </svg>
  <div class="emblem">
    <canvas class="fractal" aria-hidden="true"></canvas>
    {mandala_svg()}
  </div>
  <blockquote class="epigraph">{esc(quote)}<cite>{esc(cite)}</cite></blockquote>
  <p class="billing"><span>an interactive novel by</span> <a href="{AUTHOR_URL}">{esc(AUTHOR)}</a></p>
  <p class="begin">Click anywhere to begin</p>
</main>
<footer class="colophon">{esc(FOOTER)}</footer>
<div class="wedge" aria-hidden="true"></div>
<script src="regions.js"></script>
<script src="trip.js"></script>
</body>
</html>
"""


def section_paragraphs(slug, section):
    """Body paragraphs of one '## n' section of text/NN-slug.md (same rule as scenes.json)."""
    path = next(TEXT.glob(f"[0-9][0-9]-{slug}.md"))
    body = path.read_text(encoding="utf-8").split("\n---\n", 1)[1]
    sec, paras = "0", {}
    for b in re.split(r"\n\s*\n", body.strip()):
        if m := re.match(r"^## (\d+)$", b):
            sec = m.group(1)
        elif b.startswith((">", "part-heading: ", "[^")) or re.match(r"^\*[\s*]+$", b):
            continue
        else:
            paras.setdefault(sec, []).append(b)
    return paras.get(section, [])


def fragment_href(region):
    """Opaque file name, so nothing in the URL gives away the book's order."""
    key = "{}#{}:{}-{}".format(*region["text"])
    return "f/" + hashlib.sha1(key.encode()).hexdigest()[:10] + ".html"


def fragment_page(region):
    slug, section, first, last = region["text"]
    backdrop = ""
    if region.get("bg"):
        backdrop = (f'<div class="backdrop" aria-hidden="true" style="background-image: url(../bg/{region["bg"]}); '
                    f'filter: {region.get("mood") or "none"};"></div>'
                    f'<div class="backdrop-tint" aria-hidden="true" style="background: {region.get("tint", "transparent")};"></div>')
    paras = section_paragraphs(slug, section)[first:None if last is None else last + 1]
    body = "\n".join(
        "<p>" + esc(re.sub(r"\[\^\d+\]", "", p)).replace("\n", "<br>\n") + "</p>" for p in paras)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{SITE_TITLE}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS_URL}">
<link rel="stylesheet" href="../style.css">
</head>
<body class="fragment-page">
{backdrop}
<main class="poster fragment">
  {"".join(frame_corner(c) for c in ("tl", "tr", "bl", "br"))}
  <article class="fragment-text">
{body}
  </article>
  <p class="return"><a href="../index.html">✦ return to the mandala ✦</a></p>
</main>
</body>
</html>
"""


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    (OUT / "f").mkdir()
    for region in REGIONS:
        (OUT / fragment_href(region)).write_text(fragment_page(region), encoding="utf-8")
    if (ROOT / "graphics" / "bg").exists():
        shutil.copytree(ROOT / "graphics" / "bg", OUT / "bg",
                        ignore=shutil.ignore_patterns("*.md", "originals"))
    (OUT / "regions.js").write_text(
        "// generated by bin/build.py from REGIONS: one fragment per wedge, clockwise from 12 o'clock\n"
        f"window.PUCK_REGIONS = {json.dumps([fragment_href(r) for r in REGIONS])};\n", encoding="utf-8")
    (OUT / "index.html").write_text(index_page(), encoding="utf-8")
    for f in STATIC:
        shutil.copy(ROOT / f, OUT / f)
    (OUT / ".nojekyll").write_text("")
    print(f"built {OUT.relative_to(ROOT)}/index.html and {len(REGIONS)} fragments")


if __name__ == "__main__":
    main()
