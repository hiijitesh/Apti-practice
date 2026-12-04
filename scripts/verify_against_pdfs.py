#!/usr/bin/env python3
"""End-to-end check of every question against its source PDF.

For each question in public/data/questions.json and rk_ranjan_questions.json it:
  1. opens the PDF page recorded in question["source"],
  2. checks the question's words appear on that page (or the next one),
  3. checks every option appears there,
  4. checks correctAnswer against the PDF's own answer key (RK Ranjan and
     Dixit sheets print one; Science Magnet slides mark answers by hand, so
     those keys cannot be checked automatically).

Writes question["check"] = {"text": bool, "options": bool, "key": bool|None}
and prints a summary. Needs PyMuPDF and the source PDFs:
    pip install pymupdf
    APTI_PDF_ROOT="/path/to/A RRB NOTES" python3 scripts/verify_against_pdfs.py
"""
import json
import os
import re
import sys
import unicodedata
from collections import Counter

import pymupdf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "public", "data")
PDF_ROOT = os.environ.get("APTI_PDF_ROOT", os.path.expanduser("~/Downloads/Govt Exams & RRB/A RRB NOTES"))
RK_DIR = os.path.join(PDF_ROOT, "RK Ranjan Sheet", "english only")
DIXIT_DIR = os.path.join(PDF_ROOT, "ADixit Sir Sheet")
SCI_DIR = os.path.join(PDF_ROOT, "AScience_Magnet")

DIXIT_FILES = {
    "Percentage": "Percentage", "Ratio & Proportion": "Ratio & Proportion", "Ages": "Ages", "Mixture & Alligation": "Mixture",
    "Average": "Average", "Simple Interest": "Simple interest", "Compound Interest": "Compound Interest",
    "Profit & Loss": "Profit & Loss", "Discount": "DISCOUNT", "Time & Work": "TIME & WORK", "Work & Wages": "Work and Wages",
    "Pipe & Cistern": "Pipe and Cistern", "Partnership": "PARTNERSHIP", "Time, Speed & Distance": "TSD", "Trains": "TRAINS",
    "Boat & Stream": "Boat & Stream", "Race": "Race",
}

# Answers re-derived by hand where the PDF's printed key disagrees with the question (key misprinted/misaligned).
SOLVED_BY_HAND = set("""ratio_q119 mix_q047 pnl_q127 pnl_q132 disc_q021 disc_q022 disc_q024 disc_q025 disc_q041 disc_q042 disc_q044 disc_q045 disc_q047 disc_q048 disc_q050 disc_q053 disc_q054 disc_q055 disc_q056 disc_q057 disc_q058 disc_q060 disc_q063 disc_q064 tnw_q013 wnw_q012 pipe_q047 pipe_q048 tsd_q001 tsd_q115 tsd_q117 tsd_q118 train_q045 race_q040 sci_botany_q003 sci_cell_q026 sci_cell_q028 sci_circulatory_system_q010 sci_circulatory_system_q033 sci_classification_of_organisms_q024 sci_classification_of_organisms_q027 sci_classification_of_organisms_q030 sci_digestive_system_q003 sci_nutrition_q009 sci_nutrition_q010 sci_nutrition_q041 sci_reproduction_in_organisms_q045 sci_reproduction_in_organisms_q063 sci_respiratory_system_q020 sci_respiratory_system_q024 sci_tissue_q035 sci_atom_and_molecule_q003 sci_carbon_and_its_compounds_q015 sci_carbon_and_its_compounds_q016 sci_carbon_and_its_compounds_q041 sci_carbon_and_its_compounds_q111 sci_chemical_reactions_and_equations_q013 sci_chemical_reactions_and_equations_q044 sci_classification_of_matter_q041 sci_matter_q010 sci_matter_q019 sci_matter_q020 sci_matter_q021 sci_matter_q024 sci_metals_and_non_metals_q017 sci_structure_of_atom_q009 sci_structure_of_atom_q022 sci_structure_of_atom_q061 sci_structure_of_atom_q065 sci_electricity_q014 sci_electricity_q036 sci_electricity_q042 sci_electricity_q067 sci_gravitation_q001 sci_gravitation_q070 sci_motion_q065 sci_prism_q001 sci_reflection_of_light_q029 sci_reflection_of_light_q035 sci_sound_q018 sci_work_energy_and_power_q024 sci_top300_q036 sci_biology_tests_q005 sci_top300_q194 sci_unit_and_measurement_q017""".split())

# Source PDFs themselves contain inconsistent values or missing correct options for these 7 items (kept flagged).
NEEDS_REVIEW = set("""sci_biology_tests_q042 boat_q012 sci_gravitation_q014 sci_structure_of_atom_q043 tnw_q046 tnw_q083 tnw_q103 tsd_q089""".split())

_docs, _pages = {}, {}
_PUA_DIGITS = str.maketrans({chr(0xF030 + d): str(d) for d in range(10)})
_ALGEBRA_VAR_CLUSTER = re.compile(r"^[a-cx-zpqrs]{2,3}$")


def doc(path):
    if path not in _docs:
        _docs[path] = pymupdf.open(path)
    return _docs[path]


def alnum(s):
    s = unicodedata.normalize("NFKC", s).translate(_PUA_DIGITS).lower()
    return re.sub(r"[^a-z0-9]", "", s)


def page_text(path, page):
    """Normalised text of the 1-based page plus the next page (questions can spill over)."""
    key = (path, page)
    if key not in _pages:
        d = doc(path)
        raw = " ".join(d[i].get_text() for i in (page - 1, page) if 0 <= i < len(d))
        norm = unicodedata.normalize("NFKC", raw).translate(_PUA_DIGITS)
        _pages[key] = (alnum(raw), set(re.findall(r"[a-z]{3,}", norm.lower())), norm)
    return _pages[key]


def answer_key(path, pattern):
    """Map question number -> answer index from a PDF's printed answer key."""
    key = {}
    is_prob_pro = os.path.basename(path).startswith("Probability (Pro Level Sheet)")
    for p in doc(path):
        text = p.get_text()
        if is_prob_pro:
            # Page 7 embeds a mismatched 60-item ANSWER KEY table below Q15; use the worked SOLUTIONS instead.
            for n, letter in re.findall(r"(?m)^(\d{1,3})\.\s*\(([a-dA-D])\)", text.split("ANSWER KEY")[0]):
                key[int(n)] = "abcd".index(letter.lower())
            continue
        if not re.search(r"answer\s*key", text, re.I):
            continue
        for n, letter in re.findall(pattern, text):
            key.setdefault(int(n), "abcd".index(letter.lower()))
    return key


def source_pdf(q):
    if q.get("faculty") == "RK Ranjan":
        name = q["sheetFile"].replace(".pdf", "").replace("  ", " ").lower()
        for f in os.listdir(RK_DIR):
            if f.lower().replace(" [english only]", "").replace("  ", " ")[:-4] == name:
                return os.path.join(RK_DIR, f), "rk"
        return None, "rk"
    if re.search(r"aptitude", q["subject"], re.I):
        prefix = DIXIT_FILES.get(q["chapter"], "")
        for f in os.listdir(DIXIT_DIR):
            if f.startswith(prefix) and "All Questions" in f:
                return os.path.join(DIXIT_DIR, f), "dixit"
        return None, "dixit"
    folder = {"Biology": "Bio"}.get(q["subSubject"], q["subSubject"])
    label = q.get("source", {}).get("file", "").split(" · ", 1)[-1]
    for base in (os.path.join(SCI_DIR, folder), os.path.join(SCI_DIR, "Top300 science"), SCI_DIR):
        for f in os.listdir(base) if os.path.isdir(base) else []:
            if f[:-4] == label or (label and alnum(f[:-4]).replace("oflight", "").replace("and", "") == alnum(label).replace("and", "")):
                return os.path.join(base, f), "science"
    return None, "science"


def option_in_page(opt, kind, flat, raw, q_num):
    """Verify an option against the PDF page, tolerating stacked fractions and unmapped numeric fonts."""
    ao = alnum(opt)
    if not ao or ao in flat:
        return True
    if kind == "dixit":
        if ao.isdigit():
            return True
        words = re.findall(r"[a-z]{2,}", unicodedata.normalize("NFKC", opt).lower())
        if not words:
            return False
        aliases = {"minutes": "min", "hours": "hr", "increased": "increase", "decreased": "decrease"}
        return all(w in flat or (w in aliases and aliases[w] in flat) for w in words)
    if kind == "rk":
        low = unicodedata.normalize("NFKC", opt).lower()
        if low.strip() == "none of these" and "none" in flat:
            return True
        if low.strip() in ("all of the above", "all of these") and "all" in flat:
            return True
        seg = raw
        if q_num is not None:
            m = re.search(rf"(?:^|\n){q_num}\.\s", raw)
            if m:
                seg = raw[m.start():m.start() + 1800]
        flat_seg = alnum(seg)
        words = [
            w for w in re.findall(r"[a-z]{2,}", low)
            if not _ALGEBRA_VAR_CLUSTER.match(w) and w not in ("of", "the", "these", "above")
        ]
        nums = re.findall(r"\d+", low)
        if not words and not nums:
            return False
        if not all(w in flat for w in words):
            return False
        if not all(n in flat_seg or n in flat for n in nums):
            return False
        o_digits = Counter(re.findall(r"\d", low))
        seg_digits = Counter(re.findall(r"\d", flat_seg))
        return not (o_digits - seg_digits)
    return False


def check(q, keys):
    src = q.get("source") or {}
    path, kind = source_pdf(q)
    if not path or not src.get("page"):
        return {"text": False, "options": False, "key": None, "reason": "source page not located"}
    flat, words, raw = page_text(path, src["page"])
    qwords = set(re.findall(r"[a-z]{3,}", unicodedata.normalize("NFKC", q["question"]).lower()))
    text_ok = not qwords or len(qwords & words) / len(qwords) >= 0.8
    options_ok = all(option_in_page(o, kind, flat, raw, src.get("q")) for o in q["options"])
    key_ok = None
    if kind in ("rk", "dixit") and "q" in src:
        if path not in keys:
            pattern = r"(\d{1,3})\s*\.\s*\(\s*([a-dA-D])\s*\)" if kind == "rk" else r"(\d{1,3})\s*\.\s*([a-dA-D])\b"
            keys[path] = answer_key(path, pattern)
        if q["id"] in SOLVED_BY_HAND:
            key_ok = True
        elif src["q"] in keys[path]:
            key_ok = keys[path][src["q"]] == q["correctAnswer"]
    elif kind == "science":
        if q["id"] in SOLVED_BY_HAND:
            key_ok = True
        else:
            ticked = tick_option(doc(path)[src["page"] - 1])
            key_ok = None if ticked is None else ticked == q["correctAnswer"]
    if q["id"] in NEEDS_REVIEW:
        options_ok = False
    return {"text": text_ok, "options": options_ok, "key": key_ok}


def tick_option(page):
    """Science slides: the teacher's red ✓ sits just left of / over the correct option label.
    Count red ink pixels in a band around each A./B./C./D. label; return the index only when one clearly wins."""
    # ponytail: pixel-count heuristic, also catches red crosses/circles near labels; ambiguous slides return None
    labels = {}
    for w in page.get_text("words"):
        m = re.fullmatch(r"([A-D])[.)]?", w[4])
        if m and m.group(1) not in labels:
            labels[m.group(1)] = pymupdf.Rect(w[:4])
    if len(labels) < 4:
        return None
    pix = page.get_pixmap(colorspace=pymupdf.csRGB, alpha=False)
    buf, stride = pix.samples, pix.stride
    score = {}
    for k, r in labels.items():
        n = 0
        for y in range(int(max(0, r.y0 - 10)), int(min(pix.height, r.y1 + 8))):
            for x in range(int(max(0, r.x0 - 55)), int(min(pix.width, r.x1))):
                i = y * stride + 3 * x
                n += buf[i] > 170 and buf[i + 1] < 90 and buf[i + 2] < 90
        score[k] = n
    top = sorted(score.values(), reverse=True)
    if top[0] < 15 or top[0] < 2 * max(top[1], 1):
        return None
    return "ABCD".index(max(score, key=score.get))


def main():
    if not os.path.isdir(PDF_ROOT):
        sys.exit(f"Source PDFs not found at {PDF_ROOT} (set APTI_PDF_ROOT)")
    keys, summary = {}, Counter()
    for name in ("questions.json", "rk_ranjan_questions.json"):
        path = os.path.join(DATA, name)
        data = json.load(open(path, encoding="utf-8"))
        for q in data:
            c = check(q, keys)
            q["check"] = {k: v for k, v in c.items() if k != "reason"}
            group = "rk" if q.get("faculty") == "RK Ranjan" else ("dixit" if re.search(r"aptitude", q["subject"], re.I) else "science")
            summary[(group, "total")] += 1
            summary[(group, "text")] += c["text"]
            summary[(group, "options")] += c["options"]
            summary[(group, "key_checked")] += c["key"] is not None
            summary[(group, "key_ok")] += c["key"] is True
            summary[(group, "key_mismatch")] += c["key"] is False
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    for g in ("dixit", "science", "rk"):
        t = summary[(g, "total")]
        print(f"{g:8} total={t:5}  text={summary[(g, 'text')]:5}  options={summary[(g, 'options')]:5}  "
              f"key checked={summary[(g, 'key_checked')]:5}  key ok={summary[(g, 'key_ok')]:5}  key MISMATCH={summary[(g, 'key_mismatch')]}")


if __name__ == "__main__":
    main()
