#!/usr/bin/env python3
"""One-off import of the novel from the old Word files into text/*.md.

Run once (macOS only: needs `textutil`):

    python3 bin/import.py --src ~/OldPCFiles/puck

After that, the files in text/ are the master copy: edit them directly and
run `make html`. Re-running this script overwrites any edits in text/.

Source survey (~/OldPCFiles/puck):
  part1.doc .. part4.doc   the novel (1990 text; part2.doc is the 1996 rev 43)  -> imported
  PART1 .. PART4           byte-identical copies / older rev of part2.doc         -> skipped
  PUK3_89.ZIP              1989 plain-text draft (prologue differs)               -> skipped
  QUIZZ.TXT / QUIZZ.HTM    duplicate of Appendix A at the end of part4.doc        -> skipped
  PUCK.TXT                 Midsummer epigraph, same as Part IV's                  -> skipped
  BOOKTTLS.TXT             joke book titles                                       -> not yet used
  WS_FTP.LOG, MrUgcallah.txt  backup/FTP leftovers                                -> skipped
The 1990 P.O. Box address and phone number on the copyright page are dropped.
"""
import argparse
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "text"

# Word 2.0 files come out of textutil as MacRoman-decoded cp1252; part2 (Word 6) is fine.
MOJIBAKE_PARTS = {1, 3, 4}
FOOTER = re.compile(r"^PUCK\t+\W*page ")
ROMAN = re.compile(r"^[IVXL]+$")
SECTION = re.compile(r"^(\d+)\.$")
ATTRIB = re.compile(r"^\s*—")
UNIT_HEADS = {"PROLOGUE", "INTERMISSION", "EPILOGUE", "Appendix A"}
PART_HEAD = re.compile(r"^PART [IV]+$")
DROP_LINES = re.compile(r"^(P\.O\. Box|Westport, Ct\.|\(203\))")


def doc_to_lines(path: Path, n: int) -> list[str]:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "out.txt"
        subprocess.run(["textutil", "-convert", "txt", str(path), "-output", str(out)], check=True)
        text = out.read_text(encoding="utf-8", errors="replace")
    if n in MOJIBAKE_PARTS:
        text = text.encode("mac_roman", errors="replace").decode("cp1252", errors="replace")
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "").replace("\x0c", "").replace("\x1f", "")
    lines = text.split("\n")
    # drop the binary preamble before the first real heading
    start = next(i for i, l in enumerate(lines)
                 if l.strip() in {"PUCK", "INTERMISSION"} or PART_HEAD.match(l.strip()))
    end = next(i for i, l in enumerate(lines) if FOOTER.match(l))
    return [l.rstrip() for l in lines[start:end]]


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


class Unit:
    def __init__(self, kind, number="", title="", part=""):
        self.kind, self.number, self.title, self.part = kind, number, title, part
        self.body: list[str] = []

    def slug(self):
        if self.kind == "chapter":
            return f"{self.number.lower()}-{slugify(self.title)}"
        return slugify(self.title)

    def render(self):
        head = [f"title: {self.title}", f"kind: {self.kind}"]
        if self.number:
            head.append(f"number: {self.number}")
        if self.part:
            head.append(f"part: {self.part}")
        body = "\n\n".join(self.body)
        body = re.sub(r"\n{3,}", "\n\n", body)
        # keep each epigraph's lines together in one quote block
        body = re.sub(r"^(>(?!—).*)\n\n(?=>)", r"\1\n", body, flags=re.M)
        body = re.sub(r"^(>(?!—).*)\n\n(?=>)", r"\1\n", body, flags=re.M)
        return "\n".join(head) + "\n---\n\n" + body.strip() + "\n"


def epigraph(lines):
    """Turn a run of epigraph lines into '> ' markdown, attributions as '>— '."""
    out = []
    for l in lines:
        s = l.strip()
        if not s:
            continue
        out.append(">— " + s.lstrip("—").strip() if ATTRIB.match(l) else "> " + s)
    # separate consecutive epigraphs by a blank line after each attribution
    blocks, cur = [], []
    for l in out:
        cur.append(l)
        if l.startswith(">—"):
            blocks.append("\n".join(cur))
            cur = []
    if cur:
        blocks.append("\n".join(cur))
    return blocks


def parse(all_lines):
    units: list[Unit] = []
    pending_part = ""
    pending_epi: list[str] = []
    mode = None  # 'epi' while collecting epigraphs after a PART/unit heading
    in_code = False
    i = 0
    front = Unit("front", title="Front Matter")
    units.append(front)
    cur = front
    while i < len(all_lines):
        raw = all_lines[i]
        s = raw.strip()
        nxt = next((all_lines[j].strip() for j in range(i + 1, len(all_lines)) if all_lines[j].strip()), "")
        if PART_HEAD.match(s):
            pending_part = "Part " + s.split()[1]
            mode = "epi"
            pending_epi = []
        elif s in UNIT_HEADS:
            cur = Unit("interlude" if s != "Appendix A" else "appendix", title=s.title() if s.isupper() else s)
            units.append(cur)
            mode = "epi" if cur.kind == "interlude" else None
            pending_epi = []
        elif ROMAN.match(s) and nxt and not SECTION.match(nxt):
            # chapter heading: roman numeral then title on next non-blank line
            j = i + 1
            while not all_lines[j].strip():
                j += 1
            cur = Unit("chapter", number=s, title=all_lines[j].strip(), part=pending_part)
            if pending_part:
                cur.body.append(f"part-heading: {pending_part}")
                cur.body.extend(epigraph(pending_epi))
            pending_part, pending_epi, mode = "", [], None
            units.append(cur)
            i = j
        elif SECTION.match(s):
            if mode == "epi" and pending_epi:
                cur.body.extend(epigraph(pending_epi))
            pending_epi, mode = [], None
            cur.body.append(f"## {SECTION.match(s).group(1)}")
        elif mode == "epi":
            pending_epi.append(raw)
        elif s:
            if s.startswith("#include"):
                in_code = True
                cur.body.append("```\n" + s)
            elif in_code:
                cur.body[-1] += "\n" + raw.replace("\t", "    ")
                if s == "}":
                    cur.body[-1] += "\n```"
                    in_code = False
            elif cur.kind == "front" and DROP_LINES.match(s):
                pass
            elif cur.kind == "front" and ATTRIB.match(raw):
                cur.body.append(">— " + s.lstrip("—").strip())
                # turn the preceding verse lines into the epigraph block
                k = len(cur.body) - 2
                while k >= 0 and not cur.body[k].startswith(("Christmas", ">")):
                    cur.body[k] = "> " + cur.body[k]
                    k -= 1
            else:
                indent = "    " if raw.startswith("    ") and cur.kind == "appendix" else ""
                cur.body.append(indent + s)
        i += 1
    return units


FN = "\x02"


def footnotes(units):
    """Word footnotes arrive as \\x02: inline at the reference, and at the start of
    each note's text (all notes for a .doc sit at its end). Pair the k-th
    reference with the k-th note and move the note into the referring unit."""
    refs = []   # (unit, index-in-body) for each inline marker, in order
    notes = []  # list of paragraph lists
    for u in units:
        keep, in_notes = [], False
        for para in u.body:
            if para.startswith(FN):
                notes.append([para[1:]])
                in_notes = True
            elif in_notes:
                notes[-1].append(para)
            else:
                keep.append(para)
        u.body = keep
        for idx, para in enumerate(u.body):
            for _ in range(para.count(FN)):
                refs.append(u)
    assert len(refs) == len(notes), (len(refs), len(notes))
    counters = {}
    for u, note in zip(refs, notes):
        n = counters[id(u)] = counters.get(id(u), 0) + 1
        for idx, para in enumerate(u.body):
            if FN in para:
                u.body[idx] = para.replace(FN, f"[^{n}]", 1)
                break
        u.body.append(f"[^{n}]: " + "\n    ".join(note))
    for u in units:
        # Word cell marks (\x07) in chapter VI's word-play passage: keep as line breaks
        u.body = [re.sub(r"\s*\x07+\s*", "\n", p).strip() for p in u.body]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=str(Path.home() / "OldPCFiles/puck"))
    args = ap.parse_args()
    src = Path(args.src)
    lines = []
    for n in range(1, 5):
        lines += doc_to_lines(src / f"part{n}.doc", n)
    units = parse(lines)
    footnotes(units)
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("*.md"):
        old.unlink()
    for k, u in enumerate(units):
        (OUT / f"{k:02d}-{u.slug()}.md").write_text(u.render(), encoding="utf-8")
        print(f"{k:02d}-{u.slug()}.md  {sum(len(b.split()) for b in u.body)} words")


if __name__ == "__main__":
    main()
