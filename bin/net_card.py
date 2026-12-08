#!/usr/bin/env python3
"""Make graphics/net-card.png (copied into docs/ by build.py), the 1200x630 picture
shown when a link to Your Net (net.html) is shared.

    python3 bin/net_card.py      (needs Google Chrome and the site already built)

It photographs the built net.html in headless Chrome, after giving it a made-up
reader's path (a seeded wander along the signs) so that some of the net is lit,
and with the count, the tip and the footer links hidden.
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build as b

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
CARD = b.OUT / "_net-card.html"
PNG = b.ROOT / "graphics" / "net-card.png"

# A wander of STEPS signs from a fragment, with a fixed seed, written where visit.js
# would have written a real reader's path.
WANDER = """<script>
(function () {
  const W = window.PUCK_WEB, STEPS = 70;
  let s = 20031;
  const rnd = () => (s = (s * 16807) % 2147483647) / 2147483647;
  const next = new Map();
  W.edges.forEach(([a, b]) => {
    const A = W.nodes[a][0], B = W.nodes[b][0];
    (next.get(A) || next.set(A, []).get(A)).push(B);
    (next.get(B) || next.set(B, []).get(B)).push(A);
  });
  const ok = n => /^(ch|ep|gloss-)/.test(n);
  let at = "ch01-s1-p001-001";
  const v = [at], t = [];
  for (let i = 0; i < STEPS; i++) {
    const outs = (next.get(at) || []).filter(ok);
    if (!outs.length) break;
    const to = outs[Math.floor(rnd() * outs.length)];
    t.push([at, to]); if (!v.includes(to)) v.push(to); at = to;
  }
  localStorage.setItem("puck-web", JSON.stringify({ v, t }));
})();
</script>
"""

HIDE = """<style>
  .web-count, .web-tip, .web-return { visibility: hidden !important; }
</style>
"""


def main():
    page = (b.OUT / f"{b.WEB_PAGE}.html").read_text(encoding="utf-8")
    page = page.replace("</head>", HIDE + "</head>", 1)
    page = page.replace('<script src="web.js', WANDER + '<script src="web.js', 1)
    CARD.write_text(page, encoding="utf-8")
    try:
        subprocess.run([CHROME, "--headless", "--hide-scrollbars", "--use-angle=swiftshader",
                        "--enable-unsafe-swiftshader", "--force-prefers-reduced-motion",
                        "--virtual-time-budget=8000", "--window-size=1200,630",
                        f"--screenshot={PNG}", CARD.as_uri()],
                       check=True, timeout=90, capture_output=True)
    finally:
        CARD.unlink()
    print(f"wrote {PNG.relative_to(b.ROOT)}")


if __name__ == "__main__":
    main()
