#!/usr/bin/env python3
"""Grow the semiotic maze by one layer.

    python3 bin/link_pages.py [--layer N] [--per-page K] [--seed S] [--dry-run]

For every page in pages/ at layer N (default: the deepest layer that has no links
yet) that has no links, find terms from index/terms.json that occur in its text.
For up to K of them (default 4), pick another place in the novel that *happens* to
contain the same term (chance decides: it may be far away, or the next paragraph),
excerpt it as a new page at layer N+1 (no links of its own yet), and add a line

    link: <term> -> <page name>

to the source page's header. build.py turns the first occurrence of the term in
the page into a link. Run it again to grow the next layer.
"""
import argparse
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import PAGES, ROOT, page_name, read_page, section_paragraphs, unit_slugs  # noqa: E402
from build_index import search_all  # noqa: E402

TERMS = json.loads((ROOT / "index" / "terms.json").read_text(encoding="utf-8"))
OCC = json.loads((ROOT / "index" / "occurrences.json").read_text(encoding="utf-8"))
SKIP_UNITS = {"front-matter", "appendix-a"}
KIND_RANK = {"motif": 0, "lexicon": 0, "place": 1, "people": 1, "name": 2}
MIN_WORDS = 110          # a new page grows paragraph by paragraph until this long...
MAX_PARAS = 5            # ...or this many paragraphs


def words(paras):
    return sum(len(p.split()) for p in paras)


def covered(pages):
    """(slug, section, paragraph) -> page name, for every paragraph some page holds."""
    out = {}
    for p in pages:
        m = re.match(r"(.+)#(\d+):(\d+)-(\d+)$", p["source"])
        slug, sec, a, b = m.group(1), m.group(2), int(m.group(3)), int(m.group(4))
        for i in range(a, b + 1):
            out[(slug, sec, i)] = p["name"]
    return out


def write_page(slug, sec, first, last, layer):
    paras = section_paragraphs(slug, sec)[first:last + 1]
    name = page_name(slug, sec, first, last)
    head = f"source: {slug}#{sec}:{first}-{last}\nlayer: {layer}\n"
    (PAGES / f"{name}.md").write_text(head + "---\n" + "\n\n".join(paras) + "\n", encoding="utf-8")
    return name


def add_links(path, links):
    head, text = path.read_text(encoding="utf-8").split("\n---\n", 1)
    head += "".join(f"\nlink: {t} -> {n}" for t, n in links)
    path.write_text(head + "\n---\n" + text, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--layer", type=int)
    ap.add_argument("--per-page", type=int, default=4)
    ap.add_argument("--seed", type=int, default=1990)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    rng = random.Random(args.seed)

    pages = [read_page(p) for p in sorted(PAGES.glob("*.md"))]
    todo_layers = sorted({p["layer"] for p in pages if not p["links"]})
    layer = args.layer if args.layer is not None else (todo_layers[0] if todo_layers else None)
    sources = [p for p in pages if p["layer"] == layer and not p["links"]]
    if not sources:
        sys.exit("nothing to link")
    held = covered(pages)
    slugs = unit_slugs()
    made = 0

    for page in sources:
        text = "\n\n".join(page["paras"])
        found = [e for e in TERMS if search_all(e, text, TERMS)]
        # prefer motifs and coined words over names, then rarer terms; vary the rest by chance
        found.sort(key=lambda e: (KIND_RANK.get(e["kind"], 3), len(OCC[e["term"]]), rng.random()))
        m = re.match(r"(.+)#(\d+):(\d+)-(\d+)$", page["source"])
        own = {(m.group(1), m.group(2), i) for i in range(int(m.group(3)), int(m.group(4)) + 1)}
        links = []
        for e in found:
            if len(links) == args.per_page:
                break
            places = []
            for loc in OCC[e["term"]]:
                lm = re.match(r"(.+)#(\d+):(\d+)$", loc)
                if not lm or lm.group(1) in SKIP_UNITS or lm.group(1) not in slugs:
                    continue
                key = (lm.group(1), lm.group(2), int(lm.group(3)))
                if key not in own:
                    places.append(key)
            if not places:
                continue
            slug, sec, i = rng.choice(places)
            if (slug, sec, i) in held:                      # already on a page: link to it
                target = held[(slug, sec, i)]
            else:
                paras = section_paragraphs(slug, sec)
                last = i
                while (last + 1 < len(paras) and last - i + 1 < MAX_PARAS
                       and words(paras[i:last + 1]) < MIN_WORDS
                       and (slug, sec, last + 1) not in held):
                    last += 1
                target = page_name(slug, sec, i, last)
                if not args.dry_run:
                    write_page(slug, sec, i, last, layer + 1)
                for j in range(i, last + 1):
                    held[(slug, sec, j)] = target
                made += 1
            if target != page["name"] and target not in [t for _, t in links]:
                links.append((e["term"], target))
        print(f"{page['name']}: " + "; ".join(f"{t} -> {n}" for t, n in links))
        if links and not args.dry_run:
            add_links(PAGES / f"{page['name']}.md", links)
    print(f"layer {layer} -> {layer + 1}: {made} new pages")


if __name__ == "__main__":
    main()
