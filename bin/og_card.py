#!/usr/bin/env python3
"""Make graphics/og-card.png (copied into docs/ by build.py), the 1200x630 picture shown when a link to the site is shared.

    python3 bin/og_card.py          (needs Google Chrome and the site already built)
    python3 bin/og_card.py --plain  makes graphics/puck-link.png instead: only the
                                    word and the emblem, no presenter or byline,
                                    for use as a link button anywhere

It lays the poster's title, emblem and billing out side by side in a landscape
card, built from the same SVG and style.css as the home page, and has headless
Chrome photograph it.
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build as b

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
CARD = b.OUT / "_og-card.html"
PLAIN = "--plain" in sys.argv
PNG = b.ROOT / "graphics" / ("puck-link.png" if PLAIN else "og-card.png")
PRESENTER = "" if PLAIN else f'<p class="presenter">{b.esc(b.PRESENTER)}</p>'
BILLING = "" if PLAIN else f'<p class="billing"><span>a semiotic web by</span> {b.esc(b.AUTHOR)}</p>'

PAGE = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<link rel="stylesheet" href="{b.FONTS_URL}">
<link rel="stylesheet" href="style.css?v={b.ASSET_V}">
<style>
  html, body {{ margin: 0; width: 1200px; height: 630px; overflow: hidden; }}
  .poster.card {{ box-sizing: border-box; width: 1200px; height: 630px; max-width: none; margin: 0;
    padding: 0 3rem; display: grid; grid-template-columns: 1fr 560px; align-items: center;
    animation: none; background-position: center; }}
  .card .left {{ display: flex; flex-direction: column; justify-content: center; gap: .6rem; }}
  .card .presenter {{ margin: 0 1rem; font-size: 1.05rem; }}
  .card .title {{ margin: 0; }}
  .card .billing {{ margin: 0; font-size: 2.6rem; }}
  .card .billing span {{ font-size: 1.05rem; }}
  .card .emblem {{ width: 530px; justify-self: center; }}
</style></head>
<body>
<main class="poster card">
  {"".join(b.frame_corner(c) for c in ("tl", "tr", "bl", "br"))}
  <div class="left">
    {PRESENTER}
    <svg class="title" viewBox="0 10 1000 395" role="img" aria-label="PUCK">{b.YARN_TITLE}</svg>
    {BILLING}
  </div>
  <div class="emblem">
    <canvas class="fractal" aria-hidden="true"></canvas>
    {b.mandala_svg()}
  </div>
</main>
<script src="trip.js?v={b.ASSET_V}"></script>
</body></html>
"""

def main():
    CARD.write_text(PAGE, encoding="utf-8")
    try:
        subprocess.run([CHROME, "--headless", "--hide-scrollbars", "--use-angle=swiftshader",
                        "--enable-unsafe-swiftshader", "--virtual-time-budget=4000",
                        "--window-size=1200,630", f"--screenshot={PNG}", CARD.as_uri()],
                       check=True, timeout=60, capture_output=True)
    finally:
        CARD.unlink()
    print(f"wrote {PNG.relative_to(b.ROOT)}")

if __name__ == "__main__":
    main()
