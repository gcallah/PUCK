#!/usr/bin/env python3
"""Rare links out of the maze into the Model Wars novel, *Let Us Make Us a Name*.

    python3 bin/model_wars.py [--rate R] [--layers 0,1] [--seed S] [--dry-run]

Sprinkles links onto existing pages: each page in the given layers that has an
indexed term not yet linked, with chance R (default 0.06), gets one extra link on an indexed term that the public Model Wars
site also uses. The link lands on a paragraph there containing the same term,
using a text-fragment URL (page.html#:~:text=...) so the browser scrolls to and
highlights the passage. Only the PUBLIC site (gcallah/ModelWarsPublic) is used.

link_pages.py imports far_link() from here for its --far option, so new layers
also occasionally wander off.
"""
import argparse
import html
import random
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import PAGES, ROOT, read_page  # noqa: E402
from build_index import search_all  # noqa: E402

MW_REPO = "https://github.com/gcallah/ModelWarsPublic.git"
MW_SITE = "https://gcallah.github.io/ModelWarsPublic/"
CACHE = ROOT / ".cache" / "ModelWarsPublic"
SNIPPET = 7                       # words in the text fragment the link lands on
WORD = re.compile(r"^[A-Za-z][A-Za-z]*[,.;:!?]?$")   # plain words only: safe to match in HTML


def ensure_clone():
    """A shallow local copy of the public site, refreshed once per run."""
    if (CACHE / ".git").exists():
        subprocess.run(["git", "-C", str(CACHE), "pull", "-q", "--ff-only"], check=False)
    else:
        CACHE.parent.mkdir(exist_ok=True)
        subprocess.run(["git", "clone", "-q", "--depth", "1", MW_REPO, str(CACHE)], check=True)


_PARAS = None


def mw_paragraphs():
    """(chapter html path, paragraph text, visible text of that chapter page)."""
    global _PARAS
    if _PARAS is None:
        ensure_clone()
        _PARAS = []
        for md in sorted((CACHE / "chapters").glob("*.md")):
            page = md.with_suffix(".html")
            if not page.exists():
                continue
            visible = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page.read_text(encoding="utf-8"))))
            for p in re.split(r"\n\s*\n", md.read_text(encoding="utf-8")):
                if len(p.split()) > 25 and not p.lstrip().startswith(("#", "<", "!", "|", ">", "[")):
                    _PARAS.append((f"chapters/{page.name}", p, visible))
    return _PARAS


def snippet(text, start, end):
    """A run of plain words around [start, end) to use as the landing text, or None."""
    words = [(m.start(), m.end(), m.group()) for m in re.finditer(r"\S+", text)]
    k = next((i for i, (a, b, _) in enumerate(words) if a <= start < b), None)
    if k is None:
        return None
    for lo in range(max(0, k - SNIPPET + 1), k + 1):
        run = words[lo:lo + SNIPPET]
        if len(run) == SNIPPET and all(WORD.match(w) for _, _, w in run):
            return " ".join(w for _, _, w in run)
    return None


def far_link(entry, terms, rng):
    """URL of a Model Wars passage that happens to contain the term, or None."""
    hits = []
    for path, p, visible in mw_paragraphs():
        for m in search_all(entry, p, terms):
            s = snippet(p, m.start(), m.end())
            if s and s in visible:
                hits.append((path, s))
                break
    if not hits:
        return None
    path, s = rng.choice(hits)
    return f"{MW_SITE}{path}#:~:text={quote(s, safe='')}"


def main():
    import json
    from link_pages import add_links
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--rate", type=float, default=0.06)
    ap.add_argument("--layers", default="0,1")
    ap.add_argument("--seed", type=int, default=2034)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    rng = random.Random(args.seed)
    terms = json.loads((ROOT / "index" / "terms.json").read_text(encoding="utf-8"))
    layers = {int(x) for x in args.layers.split(",")}
    n = 0
    for path in sorted(PAGES.glob("*.md")):
        page = read_page(path)
        if page["layer"] not in layers or any(t.startswith("http") for _, t in page["links"]):
            continue
        text = "\n\n".join(page["paras"])
        linked = {t for t, _ in page["links"]}
        found = [e for e in terms if e["term"] not in linked and search_all(e, text, terms)]
        if not found or rng.random() >= args.rate:     # the chance applies only where a way out exists
            continue
        rng.shuffle(found)
        for e in found:
            url = far_link(e, terms, rng)
            if url:
                print(f"{page['name']}: {e['term']} -> {url}")
                if not args.dry_run:
                    add_links(path, [(e["term"], url)])
                n += 1
                break
    print(f"{n} links out to Model Wars")


if __name__ == "__main__":
    main()
