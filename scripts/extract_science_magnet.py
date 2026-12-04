#!/usr/bin/env python3
"""
Draft-extract Science Magnet slide MCQs (English only) for chapters missing from questions.json.

Answers on these slides are handwritten ticks, not text, so this script only drafts
question/options + the slide page. Every draft is then reviewed against the slide image
and solved by hand before it goes into public/data/questions.json (see add_science_magnet.py).

Usage: python3.14 scripts/extract_science_magnet.py <pdf> [<pdf> ...] > drafts.json
"""
import json
import re
import sys

import pymupdf

DEVA = re.compile(r"[ऀ-ॿ]")
LABEL = re.compile(r"^\(?([A-D])[.)]?$")
EXAM = re.compile(r"^(RRB|ALP)\b.*(20\d\d|Shift)", re.I)
NOISE = re.compile(
    r"^(Previous Years? Questions?|Expected Questions|Biology Live Test|Group D \| ALP|TECHNICIAN & JE|"
    r"SCIENCE TOP 300.*|RRB .*|\d{1,3})$", re.I)


def hindi_rects(page):
    """Boxes of spans printed in the Hindi translation colour (yellow / dark red on these slides).
    Latin text inside them ("4 Ω", "2F₂", "UV") is part of the translation, not the English question."""
    spans = [s for b in page.get_text("dict")["blocks"] for l in b.get("lines", []) for s in l["spans"]]
    deva = {s["color"] for s in spans if DEVA.search(s["text"])}
    latin = {}
    for s in spans:
        if not DEVA.search(s["text"]):
            latin[s["color"]] = latin.get(s["color"], 0) + len(s["text"].strip())
    english = max(latin, key=latin.get) if latin else None
    deva.discard(english)  # never drop the main English colour
    return [pymupdf.Rect(s["bbox"]) for s in spans if s["color"] in deva]


def lines(page):
    """English-only lines: (y0, x0, x1, words). Hindi-coloured words are dropped, then a line is cut at its first Devanagari word."""
    out = {}
    hr = hindi_rects(page)
    for w in page.get_text("words"):
        c = pymupdf.Point((w[0] + w[2]) / 2, (w[1] + w[3]) / 2)
        if any(c in r for r in hr):
            continue
        x0, y0, x1, y1, t, b, l, _ = w
        out.setdefault((b, l), []).append(w)
    res = []
    for ws in out.values():
        ws.sort(key=lambda w: w[0])
        keep = []
        for w in ws:
            if DEVA.search(w[4]):
                break
            keep.append(w)
        if keep:
            res.append((min(w[1] for w in keep), keep[0][0], max(w[2] for w in keep), keep))
    return sorted(res, key=lambda r: (round(r[0] / 4), r[1]))


def labels(page):
    """The four option labels: single-letter words A-D; if a letter repeats, take the left-most column one."""
    found, per_line = {}, {}
    words = page.get_text("words")
    for w in words:
        per_line[(w[5], w[6])] = per_line.get((w[5], w[6]), 0) + 1
    for w in words:
        m = LABEL.match(w[4])
        # a label sits alone on its text line ("A scientist..." is a stem word, not a label)
        if m and w[1] > 90 and per_line[(w[5], w[6])] == 1:
            found.setdefault(m.group(1), []).append(w)
    if len(found) < 4:  # fallback: labels share a line with other words
        found = {}
        for w in words:
            m = LABEL.match(w[4])
            if m and w[1] > 90:
                found.setdefault(m.group(1), []).append(w)
    if len(found) < 4:
        return None
    pick = {}
    for k, ws in found.items():
        pick[k] = min(ws, key=lambda w: (w[0], w[1]))
    return pick


def parse(page):
    lab = labels(page)
    if not lab:
        return None
    yc = lambda w: (w[1] + w[3]) / 2
    top = min(w[1] for w in lab.values()) + 2  # option text can sit up to ~half a line above its label
    H = page.rect.height
    body = [ln for ln in lines(page) if ln[0] < H * 0.9]
    stem_parts, opts, exam = [], {k: [] for k in "ABCD"}, ""
    for y, x0, x1, ws in body:
        y1 = max(w[3] for w in ws)
        ws = [w for w in ws if not (LABEL.match(w[4]) and any(abs(w[0] - v[0]) < 1 and abs(w[1] - v[1]) < 1 for v in lab.values()))]
        if not ws:
            continue
        text = " ".join(w[4] for w in ws).strip()
        if EXAM.search(text):
            exam = (exam + " " + text).strip()
            continue
        if y1 <= top:
            if not NOISE.match(text) and y > 40:
                stem_parts.append((y, ws[0][0], text))
            continue
        # option: nearest label to the left whose row band contains this line
        cx = ws[0][0]
        best = None
        for k, v in lab.items():
            if v[0] - 5 <= cx:
                d = abs((y + y1) / 2 - yc(v)) * 3 + (cx - v[0]) * 0.3
                if best is None or d < best[0]:
                    best = (d, k)
        if best and not NOISE.match(text):
            opts[best[1]].append(text)
        elif not NOISE.match(text):
            stem_parts.append((y, ws[0][0], text))
    clean = lambda s: re.sub(r"[ \t]+", " ", s).strip(" ,:-")
    return {"question": format_stem(stem_parts, page.rect.width), "options": [clean(" ".join(opts[k])) for k in "ABCD"], "exam": exam}


LEFT = re.compile(r"^\(?([a-d]|[p-s]|IV|I{1,3})[.)]\s")
RIGHT = re.compile(r"^\(?(iv|i{1,3}|[1-4]|[A-D])[.)]")
HEAD = re.compile(r"^(List ?I{1,2}|Column ?I{1,2}|Location|Mode of Nutrition|Organism|Epithelial Tissue)\b", re.I)


def format_stem(parts, width):
    """Join stem lines; a match table is rebuilt row by row ("(a) X (i) Y"), statements go on their own lines."""
    parts.sort(key=lambda p: (round(p[0] / 4), p[1]))
    text = " ".join(t for _, _, t in parts)
    rights = [x for y, x, t in parts if x > width * 0.12 and (RIGHT.match(t) or re.match(r"^(List ?II|Column ?II|Location|Mode of Nutrition)", t, re.I))]
    if rights and re.search(r"match|list i|column", text, re.I):
        bound = min(rights) - 3
        items = [p for p in parts if LEFT.match(p[2]) or (p[1] >= bound and RIGHT.match(p[2]))]
        heads = [p for p in parts if HEAD.match(p[2])]
        top = min(p[0] for p in items + heads) - 2
        sel = [p for p in parts if re.match(r"^Select the correct", p[2], re.I)]
        bottom = sel[0][0] if sel else 1e9
        intro = [p for p in parts if p[0] < top]
        outro = [p for p in parts if p[0] >= bottom]
        table = [p for p in parts if top <= p[0] < bottom]
        cols = {"L": [], "R": []}
        head = {"L": [], "R": []}
        for y, x, t in sorted(table, key=lambda p: (p[0], p[1])):
            side = "R" if x >= bound else "L"
            marker = LEFT if side == "L" else RIGHT
            if HEAD.match(t) and not cols[side]:
                head[side].append(t)
            elif marker.match(t) or not cols[side]:
                cols[side].append(t)
            else:
                cols[side][-1] += " " + t
        order = lambda t: (["a", "b", "c", "d", "p", "q", "r", "s", "I", "II", "III", "IV", "i", "ii", "iii", "iv", "1", "2", "3", "4", "A", "B", "C", "D"] + [t]).index(
            (re.match(r"^\(?([A-Za-z0-9]+)", t) or re.match("(.*)", t)).group(1))
        cols = {k: sorted(v, key=order) for k, v in cols.items()}  # rows sometimes come out of y-order
        rows = [f"{l} {r}".strip() for l, r in zip(cols["L"] + [""] * 4, cols["R"] + [""] * 4) if l or r]
        hdr = " | ".join(" ".join(head[k]) for k in "LR") if head["L"] or head["R"] else "List I | List II"
        out = [" ".join(t for _, _, t in intro), hdr] + rows + [" ".join(t for _, _, t in outro)]
        return "\n".join(re.sub(r"\s+", " ", o).strip() for o in out if o.strip())
    text = re.sub(r"\s+", " ", text).strip(" ,-")
    # statements / assertion-reason on separate lines, like existing questions
    text = re.sub(r"\s+(?=(?:[1-4]\.|\([1-4]\))\s)", "\n", text)
    text = re.sub(r"\s+(?=(?:Which of the statements|Reason \(R\)))", "\n", text)
    text = re.sub(r"(?<!Reason)\s+(?=\(R\):)", "\n", text)
    return text


def main():
    out = []
    for path in sys.argv[1:]:
        doc = pymupdf.open(path)
        for i, page in enumerate(doc):
            q = parse(page)
            if q:
                out.append({"pdf": path.rsplit("/", 1)[-1][:-4], "page": i + 1, **q})
    json.dump(out, sys.stdout, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
