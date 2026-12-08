#!/usr/bin/env python3
"""Grow the web of fragments: give links to pages that need them.

    python3 bin/link_pages.py [--limit N] [--per-page K] [--seed S] [--dry-run] [pages...]

The site is one web of textual fragments, entered anywhere and followed anywhere.
Every page in pages/ with fewer links than its quota (--per-page, fewer on short
pages, at least 2) gets more: find terms from index/terms.json in its text, and for
each pick another place in the novel that *happens* to contain the same term.
Chance decides whether that place is far away, in the same chapter (--near), or the
next paragraph; sometimes (--loop) it is a page already in the web, so links run
back on themselves and form loops; very rarely (--far) it leaves for a passage in
the Model Wars novel. A place not yet on a page becomes a new page, which gets its
own links on a later run. Each link is a line

    link: <term> -> <page name or URL>

in the page's header; build.py turns the first occurrence of the term into a link.
Name pages on the command line to link only those; --limit caps how many pages one
run links. Every page also leads back to the mandala, so no loop is ever a trap.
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
        if not m:
            continue                  # a new fragment, never in the book ("source: new")
        slug, sec, a, b = m.group(1), m.group(2), int(m.group(3)), int(m.group(4))
        for i in range(a, b + 1):
            out[(slug, sec, i)] = p["name"]
    return out


def write_page(slug, sec, first, last):
    paras = section_paragraphs(slug, sec)[first:last + 1]
    name = page_name(slug, sec, first, last)
    head = f"source: {slug}#{sec}:{first}-{last}\n"
    (PAGES / f"{name}.md").write_text(head + "---\n" + "\n\n".join(paras) + "\n", encoding="utf-8")
    return name


def add_links(path, links):
    head, text = path.read_text(encoding="utf-8").split("\n---\n", 1)
    head += "".join(f"\nlink: {t} -> {n}" for t, n in links)
    path.write_text(head + "\n---\n" + text, encoding="utf-8")


def quota(page, per_page, density):
    """How many links a page should carry: per_page, fewer on short pages, never under 2."""
    return max(2, min(per_page, words(page["paras"]) // density))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--per-page", type=int, default=8, help="most links on one page")
    ap.add_argument("--density", type=int, default=30, help="at most one link per this many words")
    ap.add_argument("--loop", type=float, default=0.3,
                    help="chance a link goes to a page that already exists (back links, loops)")
    ap.add_argument("--near", type=float, default=0.25,
                    help="chance a link stays within the same chapter")
    ap.add_argument("--far", type=float, default=0.02,
                    help="chance a link leaves the maze for a passage in the Model Wars novel")
    ap.add_argument("--seed", type=int, default=1990)
    ap.add_argument("--limit", type=int, help="link at most this many pages in one run")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("pages", nargs="*", help="only link these pages (names without .md)")
    args = ap.parse_args()
    rng = random.Random(args.seed)

    pages = [read_page(p) for p in sorted(PAGES.glob("*.md"))]
    sources = [p for p in pages if len(p["links"]) < quota(p, args.per_page, args.density)
               and (not args.pages or p["name"] in args.pages)]
    if args.limit:
        sources = sources[:args.limit]
    if not sources:
        sys.exit("every page has its links")
    held = covered(pages)
    slugs = unit_slugs()
    made = 0

    for page in sources:
        text = "\n\n".join(page["paras"])
        have_terms = {t for t, _ in page["links"]}
        have_targets = {n for _, n in page["links"]}
        found = [e for e in TERMS if e["term"] not in have_terms and search_all(e, text, TERMS)]
        # prefer motifs and coined words over names, then rarer terms; vary the rest by chance
        found.sort(key=lambda e: (KIND_RANK.get(e["kind"], 3), len(OCC[e["term"]]), rng.random()))
        m = re.match(r"(.+)#(\d+):(\d+)-(\d+)$", page["source"])
        own_unit = m.group(1) if m else None
        own = {(own_unit, m.group(2), i) for i in range(int(m.group(3)), int(m.group(4)) + 1)} if m else set()
        want = quota(page, args.per_page, args.density) - len(page["links"])
        links = []
        for e in found:
            if len(links) == want:
                break
            if args.far and rng.random() < args.far and not any(t.startswith("http") for _, t in page["links"] + links):
                from model_wars import far_link
                url = far_link(e, TERMS, rng)
                if url:
                    links.append((e["term"], url))
                    continue
            places = []
            for loc in OCC[e["term"]]:
                lm = re.match(r"(.+)#(\d+):(\d+)$", loc)
                if not lm or lm.group(1) in SKIP_UNITS or lm.group(1) not in slugs:
                    continue
                key = (lm.group(1), lm.group(2), int(lm.group(3)))
                if key not in own and held.get(key) not in have_targets:
                    places.append(key)
            if not places:
                continue
            existing = [k for k in places if k in held and held[k] != page["name"]]
            near = [k for k in places if k[0] == own_unit]
            r = rng.random()
            if existing and r < args.loop:
                pool = existing
            elif near and r < args.loop + args.near:
                pool = near
            else:
                pool = places
            slug, sec, i = rng.choice(pool)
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
                    write_page(slug, sec, i, last)
                for j in range(i, last + 1):
                    held[(slug, sec, j)] = target
                made += 1
            if target != page["name"] and target not in have_targets:
                links.append((e["term"], target))
                have_targets.add(target)
        print(f"{page['name']}: +{len(links)} " + "; ".join(f"{t} -> {n}" for t, n in links))
        page["links"] += links
        if links and not args.dry_run:
            add_links(PAGES / f"{page['name']}.md", links)
    unlinked = sum(1 for p in pages if not p["links"]) + made
    thin = [p["name"] for p in sources if len(p["links"]) < 2]
    print(f"linked {len(sources)} pages; {made} new pages; {unlinked} pages still without links"
          + (f"; fewer than 2 ways on from: {', '.join(thin)}" if thin else ""))


if __name__ == "__main__":
    main()
