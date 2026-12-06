#!/usr/bin/env python3
"""Excerpt a run of paragraphs from text/ into a new page in pages/.

    python3 bin/new_page.py <unit slug> <section> <first> <last>
    e.g. python3 bin/new_page.py i-the-tower 1 0 2   ->  pages/ch01-s1-p000-002.md

Paragraphs are body paragraphs counted from 0 within the '## n' section, as in
structure/scenes.json. The page file is then yours to edit (add bg:, mood:, tint:).
"""
import sys
from build import PAGES, page_name, section_paragraphs, chapter_number


def main(slug, section, first, last):
    first, last = int(first), int(last)
    paras = section_paragraphs(slug, section)
    if not 0 <= first <= last < len(paras):
        sys.exit(f"{slug} section {section} has paragraphs 0..{len(paras) - 1}")
    out = PAGES / f"{page_name(slug, section, first, last)}.md"
    if out.exists():
        sys.exit(f"{out.name} exists; edit it instead")
    PAGES.mkdir(exist_ok=True)
    head = f"source: {slug}#{section}:{first}-{last}\nchapter: {chapter_number(slug)}\n"
    out.write_text(head + "---\n" + "\n\n".join(paras[first:last + 1]) + "\n", encoding="utf-8")
    print(out.relative_to(PAGES.parent))


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    main(*sys.argv[1:])
