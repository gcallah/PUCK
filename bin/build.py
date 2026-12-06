#!/usr/bin/env python3
"""Build the PUCK site into docs/.

    make html        (or: python3 bin/build.py)

For now the site is a single landing page. The novel's text lives in text/
(written once by bin/import.py) as raw material for the interactive site;
it is deliberately not published as chapter pages.
"""
import html
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs"
STATIC = ["style.css"]

SITE_TITLE = "PUCK"
AUTHOR = "Gene Callahan"
FONTS_URL = ("https://fonts.googleapis.com/css2?family=Shrikhand"
             "&family=Lora:ital,wght@0,400;0,600;1,400&display=swap")
HOME_EPIGRAPH = (
    "I have had a dream, past the wit of man to say what dream it was. Man is but "
    "an ass, if he go about to expound this dream. Methought I was—no man can tell "
    "what. Methought I was—and methought I had—but man is but a patched fool if he "
    "will offer to say what methought I had. The eye of man hath not heard, the ear "
    "of man hath not seen, man’s hand is not able to taste, his tongue to conceive, "
    "nor his heart to report, what my dream was.",
    "William Shakespeare, A Midsummer Night’s Dream",
)
FOOTER = f"PUCK © 1990 {AUTHOR}. All rights reserved."

# SVG filter that makes the title melt and ripple (used from style.css as url(#melt)).
MELT_SVG = """<svg class="defs" aria-hidden="true" width="0" height="0">
  <filter id="melt">
    <feTurbulence type="fractalNoise" baseFrequency="0.012 0.03" numOctaves="2" seed="7">
      <animate attributeName="baseFrequency" dur="18s" repeatCount="indefinite"
               values="0.012 0.03;0.02 0.05;0.012 0.03"/>
    </feTurbulence>
    <feDisplacementMap in="SourceGraphic" scale="9"/>
  </filter>
</svg>"""


def esc(s):
    return html.escape(s, quote=False)


def index_page():
    quote, cite = HOME_EPIGRAPH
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
{MELT_SVG}
<div class="trip" aria-hidden="true"></div>
<main class="home-main">
<h1 class="site-title">PUCK</h1>
<p class="byline">a novel by {esc(AUTHOR)}</p>
<blockquote class="epigraph">{esc(quote)}<cite>{esc(cite)}</cite></blockquote>
</main>
<footer class="colophon">{esc(FOOTER)}</footer>
</body>
</html>
"""


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    (OUT / "index.html").write_text(index_page(), encoding="utf-8")
    for f in STATIC:
        shutil.copy(ROOT / f, OUT / f)
    (OUT / ".nojekyll").write_text("")
    print(f"built {OUT.relative_to(ROOT)}/index.html")


if __name__ == "__main__":
    main()
