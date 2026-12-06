#!/usr/bin/env python3
"""Mechanical structural extraction from text/*.md into structure/*.json.

    python3 bin/extract_structure.py

Writes:
  structure/fragments.json   every section of every unit: id, unit, section, paragraph
                             count, word count, narrative voice, frame guess, motif hits
  structure/epigraphs.json   every epigraph with its attribution and position
  structure/chapters.json    unit list with titles (many titles bend song titles)
  structure/footnotes.json   footnotes with the sentence that calls them
  structure/lexicon.json     capitalised tokens absent from a common-word list: the
                             invented names and places, with counts per unit
  structure/motifs.json      motif keyword counts per unit
"""
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEXT = ROOT / "text"
OUT = ROOT / "structure"

MOTIFS = {
    "tower": r"\btowers?\b",
    "dream": r"\bdream\w*",
    "eye/look": r"\b(eyes?|look\w*|see|seeing|seen|watch\w*)\b",
    "sea/water": r"\b(sea|seas|ocean|waves?|water|river|bay|pond)\b",
    "cloud/fog/snow": r"\b(clouds?|fog|mist|snow\w*)\b",
    "shadow": r"\bshadow\w*",
    "puck": r"\bpuck\b|robin goodfellow",
    "mind": r"\b(mind|minds|telepath\w*|thoughts?)\b",
    "drugs": r"\b(drugs?|acid|lsd|ether|smack|heroin|cocaine|pot|joint|stoned|high|trip\w*|mushrooms?)\b",
    "music": r"\b(song|songs|music|guitar|drums?|sing\w*|band|melody|rock)\b",
    "computing": r"\b(computer\w*|software|program\w*|code|ROM|algorithm\w*|bug|bugs)\b",
    "light": r"\b(light|lights|radiance|glow\w*|shining|shone|sun|moon\w*)\b",
    "death": r"\b(death|dead|die|dies|dying|kill\w*)\b",
    "sex": r"\b(sex\w*|lover|naked|kiss\w*|breasts?)\b",
    "money": r"\b(money|gold|dollars?|pay|paid|rich|cash)\b",
}

# Words that are capitalised only because they start sentences or are ordinary.
COMMON = set("""a an the and but or if then so as at by for from in into of on to with
i you he she it we they me him her us them my your his its our their this that these
those what which who whom whose where when why how there here not no yes all any each
every some one two three four five six seven eight nine ten first last after before
again also just only even still now then well oh ah ok okay mr mrs dr doc sir lord lady
god yeah hey good great little old new well maybe perhaps once soon later while though
although because since until unless until yet very too much many more most such
look see come go get let do did does don't i'm i'll i've it's that's he's she's you're
they're we're can't won't isn't wasn't didn't let's there's what's who's""".split())

MIN_RUN = 120  # words: shorter voice shifts stay inside the surrounding scene
VOICE_YOU = re.compile(r"\byou(r|rs|rself)?\b", re.I)


def load(path):
    head, body = path.read_text(encoding="utf-8").split("\n---\n", 1)
    meta = dict(l.split(": ", 1) for l in head.splitlines() if ": " in l)
    blocks = [b for b in re.split(r"\n\s*\n", body.strip()) if b.strip()]
    return meta, blocks


def is_quote(s):
    """Text inside dialogue quotes doesn't count toward narrative voice."""
    return re.sub(r"“[^”]*”|\"[^\"]*\"", " ", s)


def main():
    OUT.mkdir(exist_ok=True)
    fragments, epigraphs, chapters, footnotes = [], [], [], []
    motif_counts = {}
    cap_counts = defaultdict(Counter)
    lower_seen = Counter()
    for path in sorted(TEXT.glob("*.md")):
        meta, blocks = load(path)
        slug = re.sub(r"^\d+-", "", path.stem)
        chapters.append({"slug": slug, "file": path.name, "kind": meta.get("kind"),
                         "number": meta.get("number"), "title": meta["title"],
                         "part": meta.get("part")})
        section, paras = "0", []
        sections = []  # (section, [paragraphs])
        cur = []
        sections.append(("0", cur))
        for b in blocks:
            if m := re.match(r"^## (\d+)$", b):
                cur = []
                sections.append((m.group(1), cur))
            elif b.startswith(">"):
                lines = [l[1:].strip() for l in b.splitlines() if not l.startswith(">—")]
                cite = next((l[2:].strip() for l in b.splitlines() if l.startswith(">—")), None)
                epigraphs.append({"slug": slug, "before_section": sections[-1][0],
                                  "text": " / ".join(lines), "attribution": cite})
            elif m := re.match(r"^\[\^(\d+)\]: (.*)$", b, re.S):
                n = m.group(1)
                caller = next((p for _, ps in sections for p in ps if f"[^{n}]" in p), "")
                sent = next((s for s in re.split(r"(?<=[.!?])\s+", caller) if f"[^{n}]" in s), caller)
                footnotes.append({"slug": slug, "n": int(n), "called_from": sent.strip(),
                                  "note": re.sub(r"\n\s+", " / ", m.group(2))})
            elif b.startswith("part-heading: "):
                continue
            else:
                cur.append(b)
        text_all = "\n".join(p for _, ps in sections for p in ps)
        motif_counts[slug] = {k: len(re.findall(v, text_all, re.I)) for k, v in MOTIFS.items()}
        for tok in re.findall(r"\b[A-Za-z][a-z]+\b(?![’'][a-rt-z])", text_all):
            if tok[0].isupper():
                cap_counts[tok][slug] += 1
            else:
                lower_seen[tok] += 1
        for sec, ps in sections:
            if not ps:
                continue
            body = "\n".join(ps)
            narr = is_quote(body)
            words = len(body.split())
            you = len(VOICE_YOU.findall(narr))
            voice = "second-person" if you / max(words, 1) > 0.02 else "third-person"
            # paragraphs narrated to "you" (the visionary passages that open many sections)
            you_paras = [i for i, p in enumerate(ps)
                         if len(VOICE_YOU.findall(is_quote(p))) / max(len(p.split()), 1) > 0.03]
            fragments.append({
                "id": f"{slug}#{sec}", "slug": slug, "section": sec,
                "paragraphs": len(ps), "words": words, "voice": voice,
                "you_per_1000": round(1000 * you / max(words, 1), 1),
                "second_person_paragraphs": you_paras,
                "opening": ps[0][:140],
                "motifs": {k: n for k, v in MOTIFS.items() if (n := len(re.findall(v, body, re.I)))},
            })
    # invented lexicon: capitalised words never seen in lower case and not common
    lexicon = []
    for tok, by_unit in cap_counts.items():
        total = sum(by_unit.values())
        if tok.lower() in COMMON or lower_seen[tok.lower()] or total < 2:
            continue
        lexicon.append({"token": tok, "count": total, "units": len(by_unit),
                        "by_unit": dict(by_unit.most_common())})
    lexicon.sort(key=lambda d: -d["count"])

    def dump(name, data):
        (OUT / name).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"structure/{name}: {len(data)}")

    dump("fragments.json", fragments)
    dump("epigraphs.json", epigraphs)
    dump("chapters.json", chapters)
    dump("footnotes.json", footnotes)
    dump("lexicon.json", lexicon)
    dump("motifs.json", motif_counts)


if __name__ == "__main__":
    main()


# ---------------------------------------------------------------------------
# Scene-level fragments: the units of the maze.
# A section is cut at scene breaks ('*  *  *') and wherever narration switches
# between the visionary second person ("you") and ordinary third person.

def scenes():
    import sys
    sys.path.insert(0, str(ROOT / "bin"))
    from build_index import pattern
    names = [e for e in json.loads((ROOT / "index/terms.json").read_text(encoding="utf-8"))
             if e["kind"] in {"name", "place", "people"}]
    rx = {e["term"]: pattern(e) for e in names}
    out = []
    for path in sorted(TEXT.glob("*.md")):
        meta, blocks = load(path)
        slug = re.sub(r"^\d+-", "", path.stem)
        sec, i, cur = "0", 0, None

        def close():
            if cur and cur["paras"]:
                body = "\n".join(cur.pop("paras"))
                cur["words"] = len(body.split())
                cur["names"] = [t for t, r in rx.items() if r.search(body)]
                cur["motifs"] = {k: n for k, v in MOTIFS.items() if (n := len(re.findall(v, body, re.I)))}
                cur["id"] = f"{slug}#{cur['section']}.{cur['k']}"
                out.append(cur)

        # 1. cut into raw scenes at section headings and scene breaks
        raw, cur_paras = [], []
        for b in blocks:
            if m := re.match(r"^## (\d+)$", b):
                raw.append((sec, cur_paras)); sec, cur_paras = m.group(1), []
            elif re.match(r"^\*[\s*]+$", b):
                raw.append((sec, cur_paras)); cur_paras = []
            elif not b.startswith((">", "part-heading: ", "[^")):
                cur_paras.append(b)
        raw.append((sec, cur_paras))
        # 2. within each, split on voice runs; runs under MIN_RUN words fold into the previous run
        k_by_sec, para_by_sec = {}, {}
        for sec_, ps in raw:
            if not ps:
                continue
            runs = []
            for p in ps:
                v = "you" if len(VOICE_YOU.findall(is_quote(p))) / max(len(p.split()), 1) > 0.03 else "third"
                if runs and runs[-1][0] == v:
                    runs[-1][1].append(p)
                else:
                    runs.append([v, [p]])
            merged = []
            for v, rp in runs:
                if merged and (sum(len(x.split()) for x in rp) < MIN_RUN or merged[-1][0] == v):
                    merged[-1][1].extend(rp)
                else:
                    merged.append([v, rp])
            if len(merged) > 1 and sum(len(x.split()) for x in merged[0][1]) < MIN_RUN:
                merged[1][1][:0] = merged[0][1]; merged.pop(0)
            for v, rp in merged:
                k_by_sec[sec_] = k_by_sec.get(sec_, 0) + 1
                first = para_by_sec.get(sec_, 0)
                para_by_sec[sec_] = first + len(rp)
                cur = {"slug": slug, "section": sec_, "k": k_by_sec[sec_], "voice": v,
                       "first_para": first, "last_para": first + len(rp) - 1,
                       "paras": rp, "opening": rp[0][:160]}
                close()
        cur = None
        close()
    # merge tiny 'you' blips (a single short line of dialogue-like narration) back is left
    # to curation; flag them instead
    for s in out:
        s["tiny"] = s["words"] < 40
    (OUT / "scenes.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"structure/scenes.json: {len(out)}")


if __name__ == "__main__" and True:
    scenes()
