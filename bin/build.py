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
import html
import json
import math
import random
import re
import unicodedata
import shutil
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs"
STATIC = ["style.css", "trip.js", "puck-u.js", "visit.js", "web.js"]
# a fingerprint of the static files, added to their links (style.css?v=...), so that
# browsers (iPads especially) fetch fresh copies whenever they change
import hashlib
ASSET_V = hashlib.sha1(b"".join((Path(__file__).resolve().parent.parent / f).read_bytes()
                                for f in STATIC)).hexdigest()[:8]
SEARCH_V = ""       # the same for search.js: a fingerprint of the fragments, set by main()
TEXT = ROOT / "text"

PAGES = ROOT / "pages"

# The pages form one web of fragments, linked by shared signs, that can be entered
# anywhere. The home page's clickable surface is a ROWS x COLS grid of ways in; cells
# are numbered row by row from 1, and on every visit cell n opens a page chosen at
# random from chapter n's pages (those with at least MIN_EXITS links, so no way in is
# a dead end). Raise ROWS/COLS to make more, smaller cells.
ROWS, COLS = 6, 3
MIN_EXITS = 2

# Pages live in pages/ as chCC-sS-pAAA-BBB.md: chapter CC, section S, body paragraphs
# AAA..BBB (counted from 0 as in structure/scenes.json). Make one with
#   python3 bin/new_page.py <unit slug> <section> <first> <last>
# Header lines (source:, link:..., optional bg:, mood:, tint:, pos:) then '---' then the text.
# bg is an image in graphics/bg/ (credited in graphics/bg/SOURCES.md); mood is a CSS
# filter for it, tint a colour multiplied over it, pos its CSS background-position.
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X",
         "XI", "XII", "XIII", "XIV", "XV", "XVI", "XVII", "XVIII"]

SITE_TITLE = "PUCK"
AUTHOR = "Gene Callahan"
AUTHOR_URL = "https://gcallah.github.io/"   # the author's name always links home
FONTS_URL = ("https://fonts.googleapis.com/css2?family=Federant&family=Metamorphous"
             "&family=Atkinson+Hyperlegible:ital,wght@0,400;0,700;1,400;1,700&display=swap")
PRESENTER = "The Parallel Universal Consciousness Kompany presents"
HOME_EPIGRAPH = (
    "I have had a dream, past the wit of man to say what dream it was. Man is but "
    "an ass, if he go about to expound this dream.",
    "A Midsummer Night’s Dream",
)
RING_TEXT = "gate gate pāragate pārasaṃgate bodhi svāhā om ✦ " * 2
FOOTER = f"PUCK © 2003 {AUTHOR}. All rights reserved."  # plain text; linked in billing
# the author's other fiction, linked from the title page's colophon (HTML)
OTHER_FICTION = ('Other fiction by Gene Callahan: '
                 '<a href="https://gcallah.github.io/ASongOfThePast/"><i>A Song of the Past</i></a> &middot; '
                 '<a href="https://gcallah.github.io/ModelWarsPublic/"><i>Let Us Make Us a Name</i></a> &middot; '
                 '<a href="https://gcallah.github.io/hambone/"><i>A Stiff-Necked People</i></a>')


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


# The PUCK title, drawn once by bin/make_yarn_title.py as a Huichol yarn painting
# (nierika): rows of yarn following each letter's outline on a purple ground.
YARN_TITLE = (ROOT / "graphics" / "yarn-title.svg").read_text(encoding="utf-8")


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
<link rel="stylesheet" href="style.css?v={ASSET_V}">
</head>
<body>
<main class="poster">
  {corners}
  <p class="presenter">{esc(PRESENTER)}</p>
  <svg class="title" viewBox="0 10 1000 395" role="img" aria-label="PUCK">
    {YARN_TITLE}
  </svg>
  <div class="emblem">
    <canvas class="fractal" aria-hidden="true"></canvas>
    {mandala_svg()}
  </div>
  <blockquote class="epigraph">{esc(quote)}<cite>{esc(cite)}</cite></blockquote>
  <p class="billing"><span>a semiotic web by</span> <a href="{AUTHOR_URL}">{esc(AUTHOR)}</a></p>
  <p class="begin">Click anywhere above to begin</p>
  <p class="puck-u"><span class="star">✦</span><a href="puck-u.html">PUCK U</a><span class="star">✦</span><a href="quiz.html">Take the Quiz</a><span class="star">✦</span><a href="net.html">Your Net</a><span class="star">✦</span></p>
</main>
<footer class="colophon">{esc(FOOTER)}<br>{OTHER_FICTION}</footer>
<div class="cell-glow" aria-hidden="true"></div>
<script src="regions.js?v={SEARCH_V}"></script>
<script src="trip.js?v={ASSET_V}"></script>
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


def unit_file(slug):
    return next(TEXT.glob(f"[0-9][0-9]-{slug}.md"))


def chapter_number(slug):
    """1..18 for chapters I..XVIII, 0 for anything else (prologue, intermission...)."""
    head = unit_file(slug).read_text(encoding="utf-8").split("\n---\n", 1)[0]
    m = re.search(r"^number: (\w+)$", head, re.M)
    return ROMAN.index(m.group(1)) + 1 if m and m.group(1) in ROMAN else 0


# file-name prefixes for units that are not numbered chapters (chapters are ch01..ch18)
UNIT_CODES = {"prologue": "pr", "intermission": "in", "epilogue": "ep"}


def unit_slugs():
    return {re.sub(r"^\d+-", "", p.stem) for p in TEXT.glob("*.md")}


def page_name(slug, section, first, last):
    n = chapter_number(slug)
    unit = f"ch{n:02d}" if n else UNIT_CODES[slug]
    return f"{unit}-s{section}-p{first:03d}-{last:03d}"


def read_page(path):
    """A page file: header lines, '---', the text. Headers: source, optional
    bg/mood/tint/pos, and any number of 'link: <term> -> <page name or URL>' lines."""
    head, text = path.read_text(encoding="utf-8").split("\n---\n", 1)
    meta, links = {}, []
    for line in head.splitlines():
        if line.startswith("link: "):
            term, target = line[6:].rsplit(" -> ", 1)
            links.append((term.strip(), target.strip()))
        elif ": " in line:
            k, v = line.split(": ", 1)
            meta[k] = v
    meta["links"] = links
    meta["paras"] = [p for p in re.split(r"\n\s*\n", text.strip()) if p]
    meta["name"] = path.stem
    meta["chapter"] = int(path.stem[2:4]) if path.stem.startswith("ch") else 0
    return meta


def term_search(term):
    """The same matcher build_index.py uses, so a link lands on the word that was indexed."""
    from build_index import search_all
    global _TERMS
    if "_TERMS" not in globals():
        _TERMS = json.loads((ROOT / "index" / "terms.json").read_text(encoding="utf-8"))
    terms = _TERMS
    entry = next((e for e in terms if e["term"] == term), {"term": term, "kind": "motif"})
    return lambda text: list(search_all(entry, text, terms))


def link_spans(paras, links, avoid=None):
    """For each (term, target), the first place it occurs: {paragraph: [(start, end, target)]}.
    Places in `avoid` ({paragraph: [(start, end)]}, the glossed words) are passed over
    when the term occurs somewhere else as well."""
    spans = {i: [] for i in range(len(paras))}
    avoid = avoid or {}
    clash = lambda m, rs: any(a < m.end() and m.start() < b for a, b, *_ in rs)
    for term, target in links:
        find = term_search(term)
        free = [(i, m) for i, p in enumerate(paras) for m in find(p) if not clash(m, spans[i])]
        best = next(((i, m) for i, m in free if not clash(m, avoid.get(i, []))), free[0] if free else None)
        if best:
            i, m = best
            spans[i].append((m.start(), m.end(), target))
    return spans


def write_link_list(pages):
    """index/links.json and index/LINKS.md: every linked word or phrase, where it is and where it goes."""
    rows = []
    for page in pages:
        paras = [re.sub(r"\[\^\d+\]", "", p) for p in page["paras"]]
        spans = link_spans(paras, page["links"])
        shown = {t: paras[i][a:b] for i, sp in spans.items() for a, b, t in sp}
        for term, target in page["links"]:
            rows.append({"term": term, "word": shown.get(target, ""), "from": page["name"], "to": target})
    rows.sort(key=lambda r: (r["term"].lower(), r["from"]))
    idx = ROOT / "index"
    (idx / "links.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    lines = ["# PUCK — Linked words and phrases", "",
             "Generated by `bin/build.py` from the `link:` lines in `pages/`. "
             "Each row is a word in a page that leads to another page.", "",
             "Not listed: every mention of a major character is also a sign, chosen by the "
             "build (MAJOR_CHARACTERS in bin/build.py): " + ", ".join(MAJOR_CHARACTERS) + "; and so is "
             "every mention of " + ", ".join(SIGN_WORDS) + " (SIGN_WORDS).", ""]
    terms = sorted({r["term"] for r in rows}, key=str.lower)
    lines += [f"{len(rows)} links on {len(terms)} terms.", ""]
    for term in terms:
        rs = [r for r in rows if r["term"] == term]
        lines += [f"## {term} ({len(rs)})", "", "| word in text | on page | leads to |", "|---|---|---|"]
        lines += [f"| {r['word']} | {r['from']} | {r['to']} |" for r in rs]
        lines.append("")
    (idx / "LINKS.md").write_text("\n".join(lines), encoding="utf-8")
    return rows


# The major characters: every time one of their names appears in a fragment it is a
# sign, leading to some other fragment where they appear (chosen by the build, so
# new pages get them too). Repeated mentions on a page lead to different places.
MAJOR_CHARACTERS = ["Puck", "Morris", "Ann", "Isa", "Rudy", "Doc Block", "Stella", "Tom",
                    "Hartomes", "Costa", "Esiro", "Guanhumara", "Seth", "Artios", "Zehuti",
                    "Angra", "Aimota", "Syzvuravni"]
NAME_HOMES = {}     # character -> names of the pages they appear in; filled by main()
# Words that, like the major characters, are a sign wherever they occur:
# word -> (regex for the mentions that are linked, regex for the pages they may lead to)
SIGN_WORDS = {"Tuoathians": (r"\bTuoathians?\b", r"\bTuoath")}


def find_names(paras):
    """Every mention of a major character: (paragraph, start, end, character)."""
    from build_index import search_all
    term_search("")                                   # load _TERMS
    entries = [e for e in _TERMS if e["term"] in MAJOR_CHARACTERS]
    return ([(i, m.start(), m.end(), e["term"])
             for e in entries for i, p in enumerate(paras) for m in search_all(e, p, _TERMS)]
            + [(i, m.start(), m.end(), word)
               for word, (rx, _) in SIGN_WORDS.items() for i, p in enumerate(paras) for m in re.finditer(rx, p)])


def name_spans(paras, spans, page_name):
    """Add a sign on every mention of a major character not already a sign."""
    mentions = sorted(find_names(paras))
    seen = {}
    for i, a, b, who in mentions:
        if any(x < b and a < y for x, y, _ in spans[i]):
            continue
        if who not in seen:
            pool = [n for n in NAME_HOMES.get(who, []) if n != page_name]
            rng = random.Random(f"{page_name}|{who}")
            rng.shuffle(pool)
            if who == "Puck" and f"../{DRIP_PAGE}" in pool and rng.random() < .4:
                pool.remove(f"../{DRIP_PAGE}")      # Puck often leads to the drop of water
                pool.insert(0, f"../{DRIP_PAGE}")
            seen[who] = [pool, 0]
        pool, k = seen[who]
        if pool:
            spans[i].append((a, b, pool[k % len(pool)]))
            seen[who][1] = k + 1
    return spans


# Glosses: The Book of Night's coinages (portmanteaus, borrowings from other
# languages, allusions), each explained on a page of its own. Written in glosses.md:
# blocks separated by blank lines, the first line the word exactly as the novel has it
# (matched ignoring case), the rest what it is made of. In a fragment the word's first
# appearance links to its gloss, and the gloss leads only back to where the word is.
GLOSS_FILE = ROOT / "glosses.md"
GLOSSES = []        # [{"word", "text", "slug", "at": [page names]}]; filled by load_glosses()
COLLISIONS = []     # glossed words already a sign, so left unglossed there


def gloss_slug(word, taken):
    base = re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", word).encode("ascii", "ignore")
                  .decode().lower()).strip("-")[:40].strip("-") or "word"
    slug, n = base, 2
    while slug in taken:
        slug, n = f"{base}-{n}", n + 1
    taken.add(slug)
    return slug


def gloss_finder(word):
    """The word as a whole word (or phrase), ignoring case."""
    return re.compile(r"(?<![\w’'])" + re.escape(word) + r"(?![\w’'])", re.I)


def load_glosses(pages):
    if not GLOSS_FILE.exists():
        return
    body = GLOSS_FILE.read_text(encoding="utf-8").split("\n---\n", 1)[1]
    taken = set()
    for block in re.split(r"\n\s*\n", body.strip()):
        word, _, text = block.strip().partition("\n")
        word = word.strip()
        find = gloss_finder(word)
        at = [p["name"] for p in pages
              if any(find.search(re.sub(r"\[\^\d+\]", "", x)) for x in p["paras"])]
        if not at:
            sys.exit(f"glosses.md: not found in any fragment: {word}")
        GLOSSES.append({"word": word, "text": " ".join(text.split()), "slug": gloss_slug(word, taken), "at": at})


def gloss_places(paras, page_name):
    """Where this page's glossed words are: {paragraph: [(start, end)]}."""
    places = {}
    for g in GLOSSES:
        if page_name in g["at"]:
            find = gloss_finder(g["word"])
            for i, p in enumerate(paras):
                if m := find.search(p):
                    places.setdefault(i, []).append((m.start(), m.end()))
                    break
    return places


def gloss_spans(paras, spans, page_name):
    """Link the first appearance on this page of every glossed word that is not already a sign."""
    for g in GLOSSES:
        if page_name not in g["at"]:
            continue
        find = gloss_finder(g["word"])
        for i, p in enumerate(paras):
            m = find.search(p)
            if not m:
                continue
            # where a sign already sits inside the phrase, the gloss takes the rest of it
            pieces, a = [], m.start()
            for x, y, *_ in sorted(spans[i]):
                if x < m.end() and a < y:
                    pieces.append((a, x))
                    a = max(a, y)
            pieces.append((a, m.end()))
            pieces = [(x, y) for x, y in pieces if p[x:y].strip(" ,.’'-")]
            if not pieces:
                COLLISIONS.append((page_name, g["word"]))
            for k, (x, y) in enumerate(pieces):
                while p[x] == " ": x += 1
                while p[y - 1] == " ": y -= 1
                spans[i].append((x, y, f"gloss-{g['slug']}", *([f"g-{g['slug']}"] if k == 0 else [])))
            break
    return spans


def soften(text):
    """Soft hyphens every 8 letters in very long words (the thunderword and other run-ons),
    so a narrow screen can break them, with a hyphen, instead of running off the edge."""
    return re.sub(r"[^\W\d_]{20,}", lambda m: "\u00ad".join(re.findall(r".{1,8}", m.group())), text)


def render_paragraphs(paras, links, page_name=None):
    """Paragraphs to HTML, turning the first occurrence of each linked term into a link,
    every mention of a major character into one too, and glossed words into links to
    their glosses."""
    paras = [re.sub(r"\[\^\d+\]", "", p) for p in paras]
    spans = link_spans(paras, links, gloss_places(paras, page_name) if page_name else None)
    if page_name:
        name_spans(paras, spans, page_name)
        gloss_spans(paras, spans, page_name)
        EDGES.extend((page_name, t) for sp in spans.values() for _, _, t, *_ in sp)
    out = []
    for i, p in enumerate(paras):
        html_, pos = "", 0
        for a, b, target, *anchor in sorted(spans[i]):
            # a URL is a way out into one of the author's other projects (PUCK is the hub
            # they all hang from; Model Wars links stay rare); it looks like any other
            # sign and opens in the same tab, so the reader never knows they have left PUCK
            href = html.escape(target) if target.startswith("http") else f"{target}.html"
            id_ = f' id="{anchor[0]}"' if anchor else ""
            html_ += soften(esc(p[pos:a])) + f'<a class="sign" href="{href}"{id_}>{soften(esc(p[a:b]))}</a>'
            pos = b
        html_ += soften(esc(p[pos:]))
        out.append("<p>" + html_.replace("\n", "<br>\n") + "</p>")
    return "\n".join(out)


EDGES = []          # (page, where one of its signs leads), as rendered; for the web page


SITE_URL = "https://gcallah.github.io/PUCK/"
SHARE_BLURB = ("A semiotic web by Gene Callahan: fragments of a novel, linked by signs, "
               "that can be entered anywhere.")


CARD_ALT = ("PUCK, a semiotic web by Gene Callahan: "
            "the rainbow title beside a flaming mandala on psychedelic ripples")
NET_BLURB = ("Indra's net of PUCK: every jewel of the semiotic web, and every sign between "
             "them. Wherever you wander, your path lights up.")
NET_ALT = "Your Net: a web of glinting jewels, with one reader's path through PUCK lit in gold"


def share_tags(doc, path, desc=SHARE_BLURB, image="og-card.png", alt=CARD_ALT):
    """Add Open Graph and Twitter card tags, so a shared link shows the poster card.
    The title is taken from the page's own <title>."""
    title = re.search(r"<title>(.*?)</title>", doc).group(1)
    desc = " ".join(desc.split())
    if len(desc) > 200:
        desc = desc[:197].rsplit(" ", 1)[0] + "…"
    desc = html.escape(desc)
    title = title.replace('"', "&quot;")
    tags = (f'<meta name="description" content="{desc}">\n'
            f'<meta property="og:type" content="website">\n'
            f'<meta property="og:site_name" content="PUCK">\n'
            f'<meta property="og:title" content="{title}">\n'
            f'<meta property="og:description" content="{desc}">\n'
            f'<meta property="og:url" content="{SITE_URL}{path}">\n'
            f'<meta property="og:image" content="{SITE_URL}{image}">\n'
            f'<meta property="og:image:width" content="1200">\n'
            f'<meta property="og:image:height" content="630">\n'
            f'<meta property="og:image:alt" content="{html.escape(alt)}">\n'
            f'<meta name="twitter:card" content="summary_large_image">\n')
    return doc.replace("</title>\n", "</title>\n" + tags, 1)


def excerpt(paras):
    """The opening words of a fragment, plain, for a shared link's description."""
    text = re.sub(r"\[\^\d+\]", "", " ".join(paras))
    text = re.sub(r"[*_]", "", text)
    return text


GLOSS_LIST_PAGE = "all-glosses"   # every gloss on one page, for the author: linked from nowhere


def gloss_list_page():
    """All the glosses, alphabetically, each word leading to its gloss page and each
    'in' link to where the word appears. Not linked from anywhere, and kept out of search engines."""
    def key(g):
        w = unicodedata.normalize("NFKD", g["word"]).encode("ascii", "ignore").decode().lower()
        return re.sub(r"[^a-z]", "", w)
    rows = []
    for g in sorted(GLOSSES, key=key):
        where = " ".join(f'<a href="pages/{n}.html#g-{g["slug"]}">{n}</a>' for n in g["at"])
        rows.append(f'<dt><a class="sign" href="pages/gloss-{g["slug"]}.html">{soften(esc(g["word"]))}</a></dt>\n'
                    f'<dd>{gloss_inline(g["text"])}<span class="gloss-in">in {where}</span></dd>')
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{SITE_TITLE}: all the glosses</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS_URL}">
<link rel="stylesheet" href="style.css?v={ASSET_V}">
<style>
  .gloss-list {{ font-size: 1.15rem; line-height: 1.5; }}
  .gloss-list h1 {{ font: 2.2rem var(--font-billing); color: var(--gold); margin: 0 0 1rem; text-align: center; }}
  .gloss-list dt {{ font: 1.5rem var(--font-billing); margin-top: 1.1rem; }}
  .gloss-list dd {{ margin: .2rem 0 0 1.5rem; }}
  .gloss-in {{ display: block; font-size: .85rem; opacity: .75; }}
  .gloss-in a {{ margin-right: .5em; color: var(--gold); text-decoration: none; }}
</style>
</head>
<body class="fragment-page gloss-page">
<main class="poster fragment">
  {"".join(frame_corner(c) for c in ("tl", "tr", "bl", "br"))}
  <article class="fragment-text gloss-list">
<h1>All the glosses ({len(GLOSSES)})</h1>
<dl>
{chr(10).join(rows)}
</dl>
  </article>
  <p class="return"><span class="star">✦</span><a href="index.html">Home</a><span class="star">✦</span><a href="puck-u.html">PUCK U</a><span class="star">✦</span></p>
</main>
</body>
</html>
"""


def fragment_page(page):
    backdrop = ""
    if page.get("bg"):
        backdrop = (f'<div class="backdrop" aria-hidden="true" style="background-image: url(../bg/{page["bg"]}); '
                    f'filter: {page.get("mood") or "none"}; background-position: {page.get("pos") or "center"};"></div>'
                    f'<div class="backdrop-tint" aria-hidden="true" style="background: {page.get("tint", "transparent")};"></div>')
    body = render_paragraphs(page["paras"], page["links"], page["name"])
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{SITE_TITLE}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS_URL}">
<link rel="stylesheet" href="../style.css?v={ASSET_V}">
</head>
<body class="fragment-page{" has-backdrop" if backdrop else ""}" data-page="{page["name"]}">
{backdrop}
<main class="poster fragment">
  {"".join(frame_corner(c) for c in ("tl", "tr", "bl", "br"))}
  <article class="fragment-text">
{body}
  </article>
  <p class="return"><span class="star">✦</span><a href="../index.html">Home</a><span class="star">✦</span><a href="../puck-u.html">PUCK U</a><span class="star">✦</span><a href="../net.html">Your Net</a><span class="star">✦</span></p>
</main>
<script src="../visit.js?v={ASSET_V}"></script>
</body>
</html>
"""


GLOSS_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")


def gloss_inline(text):
    """A gloss's text: HTML-escaped, with *italics* and [words](url) as signs out
    to the author's other projects."""
    out = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", esc(text))
    return GLOSS_LINK.sub(r'<a class="sign" href="\2">\1</a>', out)


def gloss_plain(text):
    """A gloss's text with no markup, for share previews."""
    return GLOSS_LINK.sub(r"\1", text).replace("*", "")


def gloss_page(g):
    """One gloss: the word, leading back to where it appears, and what it is made of."""
    back = [f'<a class="sign" href="{n}.html#g-{g["slug"]}">{soften(esc(g["word"]))}</a>' for n in g["at"]]
    again = ""
    if len(back) > 1:
        again = ('\n<p class="gloss-again">' + "It turns up again "
                 + ", ".join(f'<a class="sign" href="{n}.html#g-{g["slug"]}">here</a>' for n in g["at"][1:])
                 + ".</p>")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{SITE_TITLE}: {esc(g["word"])}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS_URL}">
<link rel="stylesheet" href="../style.css?v={ASSET_V}">
</head>
<body class="fragment-page gloss-page" data-page="gloss-{g["slug"]}">
<main class="poster fragment">
  {"".join(frame_corner(c) for c in ("tl", "tr", "bl", "br"))}
  <article class="fragment-text gloss">
<p class="gloss-word">{back[0]}</p>
<p class="gloss-text">{gloss_inline(g["text"])}</p>{again}
  </article>
  <p class="return"><span class="star">✦</span><a href="../index.html">Home</a><span class="star">✦</span><a href="../puck-u.html">PUCK U</a><span class="star">✦</span><a href="../net.html">Your Net</a><span class="star">✦</span></p>
</main>
<script src="../visit.js?v={ASSET_V}"></script>
</body>
</html>
"""


def puck_u_page():
    """PUCK U (Puck University): an optional orientation, from puck-u.md, linked
    from the home page under "Click anywhere above to begin"."""
    head, body = (ROOT / "puck-u.md").read_text(encoding="utf-8").split("\n---\n", 1)
    meta = dict(line.split(": ", 1) for line in head.splitlines() if ": " in line)
    out = []
    for b in re.split(r"\n\s*\n", body.strip()):
        if b.startswith("## "):
            out.append(f"<h2>{esc(b[3:])}</h2>")
        else:
            t = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", esc(b))
            t = GLOSS_LINK.sub(r'<a class="sign" href="\2">\1</a>', t)   # [words](url) out to other projects
            t = t.replace(AUTHOR, f'<a class="author" href="{AUTHOR_URL}">{AUTHOR}</a>')
            out.append(f"<p>{t}</p>")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(meta["title"])}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS_URL}">
<link rel="stylesheet" href="style.css?v={ASSET_V}">
</head>
<body class="fragment-page puck-u-page">
<main class="poster fragment">
  {"".join(frame_corner(c) for c in ("tl", "tr", "bl", "br"))}
  <article class="fragment-text puck-u-text">
    <h1>{esc(meta["title"])}</h1>
    <p class="subtitle">{esc(meta["subtitle"])}</p>
    <form class="find" role="search">
      <label for="find-q">Find a fragment</label>
      <input id="find-q" type="search" placeholder="a word, a name, or a &quot;phrase&quot;" autocomplete="off">
      <p class="find-count" aria-live="polite"></p>
      <ol class="find-results"></ol>
    </form>
    {chr(10).join(out)}
  </article>
  <p class="return"><span class="star">✦</span><a href="index.html">Home</a><span class="star">✦</span></p>
</main>
<script src="search.js?v={SEARCH_V}"></script>
<script src="puck-u.js?v={ASSET_V}"></script>
</body>
</html>
"""


# Hubs: places in the web that gather the signs around one thinker whose books left
# their marks on PUCK (hubs/<name>.md -> pages/hub-<name>.html). A hub leads out to the
# fragments and glosses that carry those marks and to the author's other work on the
# same thinker; the fragments lead back with ordinary link: lines (target hub-<name>).
HUB_DIR = ROOT / "hubs"
HUBS = []           # {"name", "title", "subtitle", "paras", "targets"}; filled by load_hubs()
HUB_LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")


# Works: pages of the author's other works, drawn into the net as places of their own
# (works.md -> nodes of kind "w", named "w:<url>"). Each hangs from its whole work
# ("out:<project>") and is tied by signs to the fragments, glosses, hubs and other
# works' pages it shares something specific with; every tie carries its reason in
# works.md. A sign in a fragment that names one of these pages leads to that page's
# place rather than only to its work.
WORKS_FILE = ROOT / "works.md"
WORKS = []          # {"url", "title", "links": [(target, reason)]}; filled by load_works()


def canon(url):
    """One spelling per page: no #anchor, and a folder rather than its index.html."""
    url = url.split("#", 1)[0]
    return url[:-len("index.html")] if url.endswith("/index.html") else url


def load_works(pages):
    if not WORKS_FILE.exists():
        return
    body = WORKS_FILE.read_text(encoding="utf-8").split("\n---\n", 1)[1]
    blocks = [b.strip().splitlines() for b in re.split(r"\n\s*\n", body.strip())]
    urls = {canon(b[0].strip()) for b in blocks}
    known = {p["name"] for p in pages} | {f"gloss-{g['slug']}" for g in GLOSSES} | {h["name"] for h in HUBS}
    for b in blocks:
        url, title, links = canon(b[0].strip()), b[1].strip(), []
        for line in b[2:]:
            target, _, reason = line.lstrip("- ").partition(" : ")
            target = target.strip()
            target = canon(target) if target.startswith("http") else target
            if not (target in known or target in urls):
                sys.exit(f"works.md: {url}: no such fragment, gloss, hub or work page: {target}")
            links.append((target, reason.strip()))
        WORKS.append({"url": url, "title": title, "links": links})


def load_hubs(pages):
    known = {p["name"] for p in pages} | {f"gloss-{g['slug']}" for g in GLOSSES}
    for f in sorted(HUB_DIR.glob("*.md")) if HUB_DIR.exists() else []:
        head, body = f.read_text(encoding="utf-8").split("\n---\n", 1)
        meta = dict(line.split(": ", 1) for line in head.splitlines() if ": " in line)
        paras = [" ".join(b.split()) for b in re.split(r"\n\s*\n", body.strip())]
        targets = [u for b in paras for _, u in HUB_LINK.findall(b)]
        for u in targets:
            if not (u.startswith("http") or u.startswith("../") or u in known):
                sys.exit(f"{f.relative_to(ROOT)}: no such fragment or gloss: {u}")
        HUBS.append({"name": f"hub-{f.stem}", "title": meta["title"], "subtitle": meta.get("subtitle", ""),
                     "paras": paras, "targets": targets})


def hub_href(u):
    if u.startswith("http"):
        return html.escape(u)
    return f"{u}.html" if not u.endswith(".html") else u


def hub_page(h):
    def para(b):
        t = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", esc(b))
        return "<p>" + HUB_LINK.sub(lambda m: f'<a class="sign" href="{hub_href(html.unescape(m.group(2)))}">{m.group(1)}</a>', t) + "</p>"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{SITE_TITLE}: {esc(h["title"])}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS_URL}">
<link rel="stylesheet" href="../style.css?v={ASSET_V}">
</head>
<body class="fragment-page hub-page" data-page="{h["name"]}">
<main class="poster fragment">
  {"".join(frame_corner(c) for c in ("tl", "tr", "bl", "br"))}
  <article class="fragment-text puck-u-text hub">
    <h1>{esc(h["title"])}</h1>
    <p class="subtitle">{esc(h["subtitle"])}</p>
    {chr(10).join(para(b) for b in h["paras"])}
  </article>
  <p class="return"><span class="star">✦</span><a href="../index.html">Home</a><span class="star">✦</span><a href="../puck-u.html">PUCK U</a><span class="star">✦</span><a href="../net.html">Your Net</a><span class="star">✦</span></p>
</main>
<script src="../visit.js?v={ASSET_V}"></script>
</body>
</html>
"""


def hub_plain(h):
    """A hub's opening, with no markup, for share previews."""
    return re.sub(r"[*]", "", HUB_LINK.sub(r"\1", h["paras"][0]))


# Pick, pack, pock, puck: a drop falling into still water, and four words in yarn,
# each leading to a fragment chosen at random. Puck's name sometimes leads here.
DRIP_PAGE = "pick-pack-pock-puck"
DRIP_WORDS = ["pick", "pack", "pock", "puck"]


def drip_page(pages):
    words = "".join(
        f'<a class="drip-word w{i}" href="pages/{pages[i]["name"]}.html" aria-label="{w}">'
        + (ROOT / "graphics" / "drip" / f"{w}.svg").read_text(encoding="utf-8").replace(
            '<svg class="yarn-word" xmlns="http://www.w3.org/2000/svg" ', '<svg class="yarn-word" aria-hidden="true" ')
        + "</a>" for i, w in enumerate(DRIP_WORDS))
    names = json.dumps([p["name"] for p in pages], separators=(",", ":"))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Pick, pack, pock, puck</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS_URL}">
<link rel="stylesheet" href="style.css?v={ASSET_V}">
</head>
<body class="drip-page" data-page="{DRIP_PAGE}">
<div class="drip-photo" aria-hidden="true"></div>
<main class="drip">
  <h1 class="drip-words">{words}</h1>
  <blockquote class="drip-quote">Check my pulse<br>It don’t change<br>Stays seventy-two<br>Come shine or rain<cite>Robert Hunter</cite></blockquote>
  <p class="return"><span class="star">✦</span><a href="index.html">Home</a><span class="star">✦</span><a href="puck-u.html">PUCK U</a><span class="star">✦</span></p>
</main>
<script src="visit.js?v={ASSET_V}"></script>
<script>
// each word falls into a fragment chosen at random, fresh on every click
const PAGES = {names};
document.querySelectorAll(".drip-word").forEach(a => a.addEventListener("click", () => {{
  a.href = "pages/" + PAGES[Math.floor(Math.random() * PAGES.length)] + ".html";
}}));
</script>
</body>
</html>
"""


# The web: every place in PUCK (fragments, glosses, the drop of water, and the author's
# other projects that signs lead out to) and every sign between them, drawn by web.js.
# Each reader's visits are kept in their own browser (visit.js) and light up there;
# nothing is sent anywhere. Nodes carry no chapter, and are not placed or coloured by
# chapter, so the picture never becomes a table of contents.
WEB_PAGE = "net"   # "Your Net", after Indra's net


def project_of(url):
    """Which of the author's projects (or which site) a URL leads out to; visit.js does the same."""
    host, _, path = url.split("://", 1)[1].partition("/")
    parts = [x for x in path.split("/") if x]
    if host == "gcallah.github.io":
        return parts[0] if parts else "home"
    if host == "github.com" and len(parts) > 1:
        return parts[1]
    return host


def web_data(pages):
    nodes = [[p["name"], "f", excerpt(p["paras"])[:110]] for p in pages]
    nodes += [[f"gloss-{g['slug']}", "g", g["word"]] for g in GLOSSES]
    nodes.append([DRIP_PAGE, "d", "pick, pack, pock, puck"])
    nodes += [[h["name"], "h", h["title"]] for h in HUBS]
    edges = [(a, b) for a, b in EDGES] + [(f"gloss-{g['slug']}", n) for g in GLOSSES for n in g["at"]]
    edges += [(f"gloss-{g['slug']}", u) for g in GLOSSES for _, u in GLOSS_LINK.findall(g["text"])]
    edges += [(h["name"], u) for h in HUBS for u in h["targets"]]
    # a way out is clicked through to the front door of its project, not to the page
    # some sign happened to lead to
    door = {}
    for t in (t for e in edges for t in e if t.startswith("http")):
        host, _, path = t.split("://", 1)[1].partition("/")
        keep = 1 if host.endswith("github.io") else 2 if host == "github.com" else 0
        first = [x for x in path.split("/") if x][:keep]
        door.setdefault("out:" + project_of(t),   # someone else's site: the very page the sign named
                        f"https://{host}/" + "".join(x + "/" for x in first) if keep else t)
    # the works' own pages: each hangs from its work, and is tied to what it shares
    work_urls = {w["url"] for w in WORKS}
    edges += [("w:" + w["url"], "out:" + project_of(w["url"])) for w in WORKS]
    edges += [("w:" + w["url"], ("w:" + t) if t in work_urls else t) for w in WORKS for t, _ in w["links"]]

    def norm(t):
        if t.startswith("http"):
            return ("w:" + canon(t)) if canon(t) in work_urls else "out:" + project_of(t)
        return t.removeprefix("../")
    edges = [(norm(a), norm(b)) for a, b in edges]
    outs = sorted({x for e in edges for x in e if x.startswith("out:")})
    for w in WORKS:                                   # a work named only in works.md: its front door
        host, _, path = w["url"].split("://", 1)[1].partition("/")
        first = [x for x in path.split("/") if x][:1]
        door.setdefault("out:" + project_of(w["url"]), f"https://{host}/" + "".join(x + "/" for x in first))
    nodes += [[o, "o", door.get(o, "")] for o in outs]
    nodes += [["w:" + w["url"], "w", w["title"], "out:" + project_of(w["url"])] for w in WORKS]
    at = {n[0]: i for i, n in enumerate(nodes)}
    pairs = sorted({tuple(sorted((at[a], at[b]))) for a, b in edges if a in at and b in at and a != b})
    data = {"nodes": nodes, "edges": pairs}
    data["v"] = hashlib.sha1(json.dumps(data).encode()).hexdigest()[:8]
    return data


def web_page(data):
    corners = "".join(frame_corner(c) for c in ("tl", "tr", "bl", "br"))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{SITE_TITLE}: Your Net</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS_URL}">
<link rel="stylesheet" href="style.css?v={ASSET_V}">
</head>
<body class="web-page">
<canvas class="web" aria-label="The net of PUCK, with the places you have visited lit up"></canvas>
<header class="web-head">
  <h1>Your Net</h1>
  <p class="web-count" aria-live="polite"></p>
</header>
<p class="web-tip" hidden></p>
<p class="return web-return"><span class="star">✦</span><a href="index.html">Home</a><span class="star">✦</span><a href="puck-u.html">PUCK U</a><span class="star">✦</span><span class="web-forget-wrap" hidden><button type="button" class="web-forget">Forget my path</button><span class="star">✦</span></span></p>
<script src="web-data.js?v={data["v"]}"></script>
<script src="web.js?v={ASSET_V}"></script>
</body>
</html>
"""


# The quiz at the end of the book (Appendix A), as a page of its own: the reader may
# answer every question and hand it in, and is told "How you did:" with a quotation
# from The Book of Night (book-of-night.md), drawn at random, cycling through them all.
QUIZ_PAGE = "quiz"


def book_of_night_quotes(pages):
    """The quotations, each checked word for word against the novel, with the fragment
    page that holds it (if one does) so the verdict can lead back into the web."""
    body = (ROOT / "book-of-night.md").read_text(encoding="utf-8").split("\n---\n", 1)[1]
    flat = lambda t: re.sub(r"\s+", " ", re.sub(r"\[\^\d+\]", "", t)).strip()
    novel = flat(" ".join(f.read_text(encoding="utf-8") for f in sorted(TEXT.glob("*.md"))))
    held = {p["name"]: flat(" ".join(p["paras"])) for p in pages}
    quotes = []
    for block in re.split(r"\n\s*\n", body.strip()):
        core = flat(block).strip("…")
        if core not in novel:
            sys.exit(f"book-of-night.md: not found in the novel: {block[:60]}")
        page = next((n for n, t in held.items() if core in t), None)
        quotes.append({"text": block.strip(), "page": page})
    return quotes


def quiz_page(pages):
    head, body = unit_file("appendix-a").read_text(encoding="utf-8").split("\n---\n", 1)
    body, _, notes = body.partition("\n[^1]:")
    notes = "[^1]:" + notes

    def inline(t):
        t = esc(t)
        # [text](https://...) links, e.g. to the author's other sites
        t = re.sub(r"\[([^\]^][^\]]*)\]\((https?://[^)\s]+)\)", r'<a href="\2">\1</a>', t)
        return re.sub(r"\[\^(\d+)\]", r'<sup><a href="#note-\1" id="ref-\1">\1</a></sup>', t)

    # paragraphs, keeping a fenced code block whole
    blocks, code = [], None
    for chunk in re.split(r"\n\s*\n", body.strip()):
        if code is not None:
            code += "\n\n" + chunk
            if chunk.rstrip().endswith("```"):
                blocks.append(code); code = None
        elif chunk.startswith("```") and not chunk.rstrip().endswith("```", 3):
            code = chunk
        else:
            blocks.append(chunk)
    # group into the intro and the questions; a question runs until the next one starts
    intro, items = [], []
    for b in blocks:
        if re.match(r"^(\d+|[a-e])\)", b):
            items.append([b])
        elif items:
            items[-1].append(b)
        else:
            intro.append(b)

    def render(b):
        if b.startswith("```"):
            return f'<pre><code>{esc(b.strip("`").strip())}</code></pre>'
        return f"<p>{inline(b)}</p>"
    qs = []
    for k, item in enumerate(items):
        label = re.match(r"^(\d+|[a-e])\)", item[0]).group(1)
        sub = " sub" if label.isalpha() else ""
        qs.append(f'<li class="q{sub}">' + "".join(render(b) for b in item)
                  + f'<textarea name="a{k}" rows="3" aria-label="Your answer to {label})"></textarea></li>')
    footnotes = []
    for m in re.finditer(r"\[\^(\d+)\]:(.*?)(?=\n\[\^\d+\]:|\Z)", notes, re.S):
        n, text = m.group(1), m.group(2).strip()
        lines = [esc(l.strip()) for l in text.splitlines() if l.strip()]
        footnotes.append(f'<li id="note-{n}">' + "<br>".join(lines) + f' <a href="#ref-{n}" aria-label="back">↩</a></li>')
    quotes = json.dumps(book_of_night_quotes(pages), ensure_ascii=False)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Quiz</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS_URL}">
<link rel="stylesheet" href="style.css?v={ASSET_V}">
</head>
<body class="fragment-page quiz-page">
<main class="poster fragment">
  {"".join(frame_corner(c) for c in ("tl", "tr", "bl", "br"))}
  <article class="fragment-text puck-u-text quiz-text">
    <h1>The Quiz</h1>
    <p class="subtitle">a little spotty test of your gullahbility</p>
    {"".join(render(b) for b in intro)}
    <form class="quiz">
      <ol class="questions">{"".join(qs)}</ol>
      <p class="hand-in"><button type="submit">Hand it in</button></p>
    </form>
    <section class="verdict" hidden aria-live="polite">
      <h2>How you did:</h2>
      <blockquote class="verdict-quote"></blockquote>
      <p class="verdict-again"><button type="button">Try again</button></p>
    </section>
    <ol class="footnotes">{"".join(footnotes)}</ol>
  </article>
  <p class="return"><span class="star">✦</span><a href="index.html">Home</a><span class="star">✦</span><a href="puck-u.html">PUCK U</a><span class="star">✦</span></p>
</main>
<script>
// The verdict: a quotation from The Book of Night, dealt from a shuffled deck kept
// between visits, so every one comes round before any repeats.
const QUOTES = {quotes};
function deal() {{
  let deck = [];
  try {{ deck = JSON.parse(localStorage.getItem("puck-quiz-deck") || "[]"); }} catch (e) {{}}
  deck = deck.filter(i => i < QUOTES.length);
  if (!deck.length) {{
    deck = QUOTES.map((_, i) => i);
    for (let i = deck.length - 1; i > 0; i--) {{ const j = Math.floor(Math.random() * (i + 1)); [deck[i], deck[j]] = [deck[j], deck[i]]; }}
  }}
  const i = deck.pop();
  try {{ localStorage.setItem("puck-quiz-deck", JSON.stringify(deck)); }} catch (e) {{}}
  return QUOTES[i];
}}
const form = document.querySelector(".quiz"), verdict = document.querySelector(".verdict");
form.addEventListener("submit", e => {{
  e.preventDefault();
  const q = deal(), box = verdict.querySelector(".verdict-quote");
  const text = q.text.split("\\n").map(l => l.replace(/[&<>]/g, c => ({{"&": "&amp;", "<": "&lt;", ">": "&gt;"}})[c])).join("<br>");
  box.innerHTML = q.page ? `<a class="sign" href="pages/${{q.page}}.html">${{text}}</a>` : text;
  form.hidden = true; verdict.hidden = false;
  verdict.scrollIntoView({{ behavior: "smooth", block: "start" }});
}});
verdict.querySelector("button").addEventListener("click", () => {{
  verdict.hidden = true; form.hidden = false; form.scrollIntoView({{ behavior: "smooth" }});
}});
</script>
</body>
</html>
"""


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    (OUT / "pages").mkdir()
    pages = [read_page(p) for p in sorted(PAGES.glob("*.md"))]
    for page in pages:
        paras = [re.sub(r"\[\^\d+\]", "", x) for x in page["paras"]]
        for who in {w for *_, w in find_names(paras)}:
            NAME_HOMES.setdefault(who, []).append(page["name"])
        for word, (_, home) in SIGN_WORDS.items():
            if word not in {w for *_, w in find_names(paras)} and any(re.search(home, x) for x in paras):
                NAME_HOMES.setdefault(word, []).append(page["name"])
    NAME_HOMES.setdefault("Puck", []).append(f"../{DRIP_PAGE}")   # Puck's name sometimes leads there
    load_glosses(pages)
    load_hubs(pages)
    load_works(pages)
    for page in pages:
        (OUT / "pages" / f"{page['name']}.html").write_text(share_tags(fragment_page(page), f"pages/{page['name']}.html", excerpt(page["paras"])), encoding="utf-8")
    for g in GLOSSES:
        (OUT / "pages" / f"gloss-{g['slug']}.html").write_text(share_tags(gloss_page(g), f"pages/gloss-{g['slug']}.html", f"{g['word']}: {gloss_plain(g['text'])}"), encoding="utf-8")
    for h in HUBS:
        (OUT / "pages" / f"{h['name']}.html").write_text(share_tags(hub_page(h), f"pages/{h['name']}.html", hub_plain(h)), encoding="utf-8")
    for page, word in COLLISIONS:
        print(f"gloss not linked (already a sign) on {page}: {word}")
    if (ROOT / "graphics" / "bg").exists():
        shutil.copytree(ROOT / "graphics" / "bg", OUT / "bg",
                        ignore=shutil.ignore_patterns("*.md", "originals"))
    links = write_link_list(pages)
    cells = []
    for n in range(1, ROWS * COLS + 1):
        chapter = [p for p in pages if p["chapter"] == n]
        ways_in = [p for p in chapter if len(p["links"]) >= MIN_EXITS] or chapter
        cells.append([f"pages/{p['name']}.html" for p in ways_in])
    (OUT / "regions.js").write_text(
        "// generated by bin/build.py: the home page grid, cells row by row; cell n lists\n"
        "// chapter n's ways in, and trip.js picks one at random on each visit\n"
        f"window.PUCK_GRID = {json.dumps({'rows': ROWS, 'cols': COLS, 'cells': cells})};\n", encoding="utf-8")
    global SEARCH_V
    SEARCH_V = hashlib.sha1(json.dumps([[p["name"], p["paras"]] for p in pages]).encode()).hexdigest()[:8]
    (OUT / "index.html").write_text(share_tags(index_page(), ""), encoding="utf-8")
    (OUT / "puck-u.html").write_text(share_tags(puck_u_page(), "puck-u.html"), encoding="utf-8")
    (OUT / f"{DRIP_PAGE}.html").write_text(share_tags(drip_page(pages), f"{DRIP_PAGE}.html"), encoding="utf-8")
    (OUT / f"{QUIZ_PAGE}.html").write_text(share_tags(quiz_page(pages), f"{QUIZ_PAGE}.html"), encoding="utf-8")
    (OUT / "search.js").write_text(
        "// generated by bin/build.py: the text of every fragment, for PUCK U's search\n"
        "window.PUCK_SEARCH = " + json.dumps(
            [[p["name"], " ".join(re.sub(r"\[\^\d+\]", "", x).replace("\n", " ") for x in p["paras"])]
             for p in pages], ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
    for f in STATIC:
        shutil.copy(ROOT / f, OUT / f)
    web = web_data(pages)
    (OUT / "web-data.js").write_text(
        "// generated by bin/build.py: every place in PUCK and every sign between them, for web.js\n"
        "window.PUCK_WEB = " + json.dumps(web, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
    (OUT / f"{WEB_PAGE}.html").write_text(share_tags(web_page(web), f"{WEB_PAGE}.html", NET_BLURB, "net-card.png", NET_ALT), encoding="utf-8")
    (OUT / f"{GLOSS_LIST_PAGE}.html").write_text(gloss_list_page(), encoding="utf-8")
    shutil.copy(ROOT / "graphics" / "og-card.png", OUT / "og-card.png")
    shutil.copy(ROOT / "graphics" / "net-card.png", OUT / "net-card.png")
    shutil.copy(ROOT / "graphics" / "puck-link.png", OUT / "puck-link.png")
    (OUT / ".nojekyll").write_text("")
    print(f"built {OUT.relative_to(ROOT)}/index.html, {len(pages)} pages, "
          f"{sum(bool(c) for c in cells)}/{ROWS * COLS} grid cells, "
          f"{sum(map(len, cells))} ways in; "
          f"{len(links)} sign links listed in index/LINKS.md; {len(GLOSSES)} glosses")


if __name__ == "__main__":
    main()
