#!/usr/bin/env python3
"""
Add the Science Magnet questions that were missing from public/data/questions.json:
  Physics/Earth.pdf, Bio/Biology Tests.pdf, Top300 science/300 Questions Part 10-17.pdf,
  Unit & Measurement Parts 1-3 and Force and Laws of Motion Parts 1-3 (each merged into one chapter)

Text comes from scripts/extract_science_magnet.py (English-only, colour-filtered).
Answers are NOT in the PDFs as text (handwritten ticks), so ANSWERS below was built by
reading every slide image and solving each question independently; where the teacher's
tick and the worked answer disagree, the worked answer is used and noted.

Idempotent: re-running replaces the questions it added. Run with python3.14 (has pymupdf):
  python3.14 scripts/add_science_magnet.py
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pymupdf  # noqa: E402
from extract_science_magnet import parse  # noqa: E402
import verify_against_pdfs as V  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QFILE = os.path.join(ROOT, "public", "data", "questions.json")
SCI = V.SCI_DIR
TOP_LABEL = "Exam: RRB Science Top 300 Series (Group D / ALP / Tech / JE)."

SOURCES = [  # (folder, file, chapter, id slug, subSubject or None for per-question)
    ("Physics", "Earth", "Earth", "earth", "Physics"),
    ("Bio", "Biology Tests", "Biology Tests", "biology_tests", "Biology"),
] + [("Top300 science", f"300 Questions {'part' if n == 11 else 'Part'} {n}", "Top 300 Questions", "top300", None)
     for n in range(10, 18)] + [
    # Each merged from its three part PDFs (parts start at pages 1, 24, 50 and 1, 29, 64).
    ("Physics", "Unit & Measurement", "Unit & Measurement", "unit_and_measurement", "Physics"),
    ("Physics", "Force and Laws of Motion", "Force and Laws of Motion", "force_and_laws_of_motion", "Physics"),
]

# Identical to a question already in the bank (same stem; the source PDFs repeat them).
SKIP = {("Biology Tests", 3), ("Biology Tests", 17), ("Biology Tests", 51), ("Biology Tests", 59),
        ("300 Questions Part 13", 12), ("300 Questions Part 13", 36),
        ("Force and Laws of Motion", 40), ("Force and Laws of Motion", 80)}

# Questions from these files that were already in the bank before this script (moved into other chapters).
KEEP_EXISTING = {"sci_botany_q007", "sci_cell_q060"}

# One line per question in extraction order: <answer letter> [P|C|B for Top 300] | <reason (Top 300 only)>
ANSWERS = """
C | Sound is a mechanical wave and needs a medium.
D | Radio waves have the longest wavelength in the EM spectrum.
B | Most solar energy is in the UV, visible and infrared bands.
A | Microwaves and radio waves carry very little energy.
B | Chlorophyll absorbs visible light for photosynthesis.
D | The ozone layer absorbs most solar UV.
C | Greenhouse gases (CO2, CH4, water vapour) trap outgoing heat.
A | UV has more energy than visible light; IR is not absorbed by ozone.
C | UV spans roughly 100 nm to 400 nm.
A | UV kills germs, but long exposure raises cancer risk.
A
D
A
A
B
D
B
A
A
B
A
A
B
D
D
A
A
C
B
D
D
B
C
C
C
C
D
C
D
B
B
A
C
D
D
D
A
C
A
A
B
B | Teacher's key; yeast and anaerobic plants both give ethanol (alcohol) + CO2, so A reads equally true.
A
C
D
B
C
D
A
D
A P | V = 0.5 x 12 = 6 V; I = 6/4 + 6/6 + 0.5 = 1.5 + 1 + 0.5 = 3 A.
C P | With no net force, velocity stays constant (Newton's first law): 3 m/s east.
B C | Human body works in pH 7.0-7.8, so 1 is false; 2 and 3 are true.
D P | Displacement = area under v-t graph = 12 x 8 = 96 m.
B P | Field at the centre is proportional to the number of turns (B ∝ nI).
C C | Iron displaces copper (iron is more reactive), so R is false.
D P | In a flute, the air column inside the pipe vibrates.
A B | Panthera tigris = tiger, Panthera leo = lion, Mangifera indica = mango.
D B | Rhizobium in root nodules, Azotobacter free-living, Nitrosomonas NH3 to nitrite, Nitrobacter nitrite to nitrate.
B C | Chromatography: components move up the paper at different speeds.
A C | Water is denser, forms the lower layer and drains first.
D P | All three statements about a solenoid are correct.
A C | Indigestion-milk of magnesia, bee sting-baking soda, nettle-dock leaf, tooth decay-toothpaste.
C P | 1/v = 1/15 - 1/20 = 1/60, v = 60 cm; m = v/u = 60/(-20) = -3.
B P | v = 20 m/s; KE = 1/2 x 1500 x 20^2 = 300000 J.
C B | Shoulder ball-and-socket, elbow hinge, skull-backbone pivot, tendon joins muscle to bone.
B C | Butane has chain/branched isomers, cyclohexane is a ring, ethene has C=C, propane is C3H8.
B B | Mother always gives X; the father's X or Y decides the sex.
D C | Lead is more reactive only than copper, so it displaces copper.
C B | Herbivores, not carnivores, have the longer small intestine; 1 and 3 are true.
D C | Brass = copper + zinc; bronze = copper + tin.
B P | P = 3.5 - 1.5 = +2 D; f = 1/2 m = 50 cm, convex.
D B | Bending a branch and burying it to root is layering.
B B | CNS = brain and spinal cord, PNS = cranial and spinal nerves, fore-brain = thinking, motor areas = voluntary muscles.
A C | Combining atoms lower the total energy, so 3 is false.
A B | Ammonification by decomposers, denitrification by Pseudomonas, lightning makes nitrogen oxides, Haber-Bosch makes ammonia.
B P | s = ut + 1/2 at^2 = 10 x 20 + 1/2 x 0.5 x 400 = 300 m.
C P | Air particles only vibrate about their mean positions; the disturbance travels.
D C | All three statements on occurrence of metals are correct.
B C | Mg loses 2 electrons: Mg2+ is 2, 8.
C B | Schleiden-plants, Schwann-animals, Virchow-cells from pre-existing cells, Haberlandt-totipotency.
D B | Amoeba any plane, Leishmania definite orientation, Plasmodium multiple fission, Spirogyra fragmentation.
C B | Humans have 12 pairs (24) ribs, so 2 is false.
B P | Force is zero (not largest) when current is parallel to the field; 2 and 3 are true.
C C | They differ by 3 CH2 units: 3 x 14 = 42 u.
A P | F = 2 x 6 = 12 N; a = 12/3 = 4 m/s^2.
A B | Energy flow is one-way; it does not return to autotrophs.
C P | H = I^2 R t = 9 x 5 x 60 = 2700 J.
A C | Lead is above copper in the reactivity series and displaces it.
B B | Woese three domains, Sahni fossil plants, phumdis in Loktak lake, purple frog named after Sahyadri.
A C | Venus has thick clouds of sulphuric acid.
B B | 10% law: 12 kJ x 10 x 10 x 10 = 12,000 kJ.
B B | Ribs are joined to the breastbone by flexible cartilage.
D P | v^2 = u^2 + 2as: 0 = 400 - s, s = 400 m.
B C | BaSO4 precipitates from Ba2+ and SO4^2-.
D B | All three statements on biodiversity are correct.
C P | Rustling a few dB, conversation about 60 dB, firecrackers over 100 dB, hearing limit 20 kHz.
D C | Mg fastest bubbling, Cu no reaction, Zn with nitric acid gives nitrogen oxides, gold dissolves in aqua regia.
B P | Work is a scalar, so 1 is false; 2 and 3 are true.
B P | f = R/2 = 16 cm, behind a convex mirror.
B C | H2 one pair, O2 two pairs, N2 three pairs, CH4 four single bonds.
B P | No net force and moving means constant non-zero velocity: a horizontal line above the time axis. (The teacher ticked A after editing its wording to this.)
C B | About 90% of energy at each level is lost as heat.
D C | Fe3+ with OH- gives Fe(OH)3.
C P | t = H/(I^2 R) = 6000/(0.25 x 40) = 600 s = 10 minutes.
A B | Yeast is unicellular, so 3 is false.
A P | Solenoid is a coil, electromagnet is magnetised material, field inside is uniform, n turns give n times the field.
C C | In anodising the aluminium article is the anode, not the cathode.
C P | Work-joule, force-newton, displacement-metre, joule = kg m^2 s^-2.
A B | The large food-stored egg supplies energy for developing complex tissues.
C B | Scrotum keeps testes cool, vas deferens carries sperm, urethra common passage, prostate adds fluid.
C B | Tall plants are TT:Tt = 1:2, so 2/3 x 900 = 600 are Tt.
A C | Absorbed CO2 makes sea water acidic, threatening plankton and corals.
A P | Pole-centre of surface, centre of curvature-centre of sphere, principal axis-line through both, aperture-diameter.
B B | Aristotle habitat, two kingdoms Plantae/Animalia, Protista unicellular eukaryotes, Fungi absorb nutrients.
C P | Average velocity = (110 - 20)/(4 - 1) = 30 m/s.
C P | t = 2d/v = 2 x 2100/1500 = 2.8 s.
C B | Mycelium filaments, thallus simple body, lichen alga + fungus, chitin fungal cell wall.
A C | C-12/C-14 isotopes, Ar-40/Ca-40 isobars, STM surfaces, TEM thin samples.
D P | Stopping in a very short time means a very large force (F = change in momentum / time).
A P | W = change in KE = 1/2 x 1200 x (15^2 - 5^2) = 120000 J = 120 kJ.
C P | Most filament power is given out as heat, so 2 is false.
D C | C4H8 = 4 x 12 + 8 = 56 u.
B P | Speed = 2πr/t = 132/44 = 3 m/s; displacement zero, so velocity 0.
A B | Plants store starch; humans store glycogen.
D P | A convex mirror has a wider field of view.
B B | Cuscuta parasite, bread mould saprotroph, Amoeba pseudopodia, Paramoecium cilia.
C B | Apical-length, lateral-girth, intercalary-regrowth after mowing, rings-age of tree.
C C | Wöhler made urea from ammonium cyanate.
B P | v = λ/T = 1.7/0.005 = 340 m/s.
A P | Action and reaction act on different bodies, so they never cancel.
A B | Phloem is mostly living cells, so 2 is false.
A B | Gastric glands-pepsin/HCl/mucus, liver-bile, pancreas-trypsin/lipase, salivary-amylase.
C P | Presbyopia: weakening ciliary muscles and reduced lens flexibility.
D P | A single fixed pulley only changes the effort's direction; MA = 1.
C C | Cold cream is a water-in-oil emulsion.
B P | PE at that point = 450 - 150 = 300 J = 3 x 10 x h, h = 10 m.
B P | Myopia (elongated eyeball, concave lens) and hypermetropia (small eyeball, convex lens).
C C | Thermit welding, impure copper anode, molten NaCl electrolysed, ZnO reduced by carbon.
A B | Annelids are segmented and not flattened, so 3 is false.
C B | Gonorrhoea and syphilis are bacterial, so 2 is false.
D P | Average speed = distance/time = 400/50 = 8 m/s.
C P | Concrete walls re-radiate more heat at night, so R is false.
D B | RER protein synthesis, SER fats and hormones, lysosome enzymes in sperm, leucoplast storage.
D C | Mass conservation: 11.1 + 1.8 + 4.4 - 7.3 = 10.0 g.
D C | Coal and petroleum contain nitrogen and sulphur.
B C | Warmth means a change in temperature.
A B | Losing the ability to divide and specialising is differentiation.
C C | Chadwick neutron, Dalton pictorial symbols, Berzelius Latin names, IUPAC approves names.
B C | Chloropropane haloalkane, propanal aldehyde, propanone ketone, propyne alkyne.
B P | The angle between emergent and incident rays is the angle of deviation.
C C | Kalium K, natrium Na, plumbum Pb, argentum Ag.
D B | Exchange-lungs and vessels, protection-skin, secretion-glands, absorption-intestine.
A P | Infinity: at F2; 2F1: at 2F2; between F1 and 2F1: beyond 2F2; inside F1: virtual.
D B | Genus is inside family, so they share the same family.
B C | Turmeric and litmus are natural indicators, so 1 is false.
D C | Atoms are conserved; Mg atoms combine with O atoms.
B P | 150 x 40 = F x 10, F = 600 N.
B B | Amoeba any plane, Leishmania definite orientation, Plasmodium multiple fission, Spirogyra fragmentation.
B C | H2 single bond, O2 double bond, HCl single bond between different atoms, H2O two single bonds.
C P | UV wavelengths are about 100 nm to 400 nm.
D B | Cartilage rings keep the air passage from collapsing.
A C | Protons and neutrons (not electrons) are nucleons, so 3 is false.
A P | a = (6 - 18)/4 = -3 m/s^2.
B P | P = 1/0.25 - 1/0.5 = 4 - 2 = +2 D.
D P | I = 10/20 + 10/5 = 0.5 + 2 = 2.5 A.
C P | The field of a straight wire decreases with distance.
B C | 24 + 2 x 35.5 = 95 u.
C B | The skeleton is about 12-15 per cent of body weight.
B P | The upward force of a liquid is the buoyant force (upthrust).
A C | 'Potenz' means power.
C P | 1.5 kW x (2/3) h x 30 = 30 kWh; 30 x 6 = ₹180.
A C | Ethanoic acid is a weak acid, so 3 is false.
A C | Protium no neutron, deuterium one, tritium two, chlorine-35 has 17 p and 18 n.
D B | Angiosperms are the most diverse plant group.
D P | All three statements on position-time graphs are correct.
B P | Load between fulcrum and effort: class II lever.
D B | Mosses and liverworts are bryophytes.
C P | v = 15 m/s; P = (1/2 x 800 x 225)/9 = 10000 W = 10 kW.
C P | m = v/u: -2 = 40/u, u = -20 cm; with u = -X, X = +20 cm.
C
C
C
C
C
D
D
B
D
A
A
D
D
D
D
D
A
B
B
C
B
B
C
B
B | 5 µs = 5 × 10⁻⁶ s (the slide's working; the tick strays onto C).
C
A | 2.4 × 10⁶ mm × 10⁻³ = 2.4 × 10³ m (the slide's working; the tick strays onto B).
B
A
A
B
A | 6 × 10⁹ m = 6 × 10³ × 10⁶ m = 6 × 10³ Mm (the slide's working; the tick strays onto B).
B
B
D
C
C
C
B
D
C
A
D
B
C
D
C
D
B
B
D
C
C
C
D
B | F = ma, so with the same force a = F/m: the smaller mass gets the greater acceleration.
A | a = 4/2 = 2 m/s²; v = 10 + 2 × 5 = 20 m/s.
C | a = 10/2 = 5 m/s²; X = 50 × 5 = 250 N.
C | a = (7 - 4)/2 = 1.5 m/s²; F = 5 × 1.5 = 7.5 N.
B
B
A | a = (8 - 2)/2 = 3 m/s²; in 4 s: v = 2 + 3 × 4 = 14 m/s.
B | 180 km/h = 50 m/s; a = -50/5 = -10 m/s²; F = 4200 × (-10) = -42,000 N.
A
C | F = 10 × 2.5 = 25 N.
A | a = (15 - 5)/20 = 0.5 m/s²; F = 10 × 0.5 = 5 N.
A | F1 = 5 × 10 = 50 N, F2 = 10 × 12 = 120 N, so F2 > F1.
D | m1 = 2/8 = 1/4 kg, m2 = 2/15 kg; total = 15/60 + 8/60 = 23/60 kg.
A | a = 4/2 = 2 m/s²; v = 2 + 2 × 2 = 6 m/s.
C | a = (12 - 8)/4 = 1 m/s²; F = 2 × 1 = 2 N.
C
C | a = (9 - 4)/2 = 2.5 m/s²; F = 8 × 2.5 = 20 N.
A
B
C
A
A | At rest the push is balanced by static friction; when it starts to slide the force is unbalanced; at constant velocity it is balanced again.
B | Without friction a = (F1 - F2)/M; with friction a/2 = (F1 - F2 - Ff)/M, so Ff = (F1 - F2)/2.
B
A | Recoil v = (0.03 × 150)/2 = 2.25 m/s, opposite to the bullet.
B | Recoil v = (0.02 × 150)/3 = 1.0 m/s, opposite to the bullet.
C
C | 2000 × 10 = (2000 + m) × 8, so m = 500 kg.
A
A
"""

# Fixes to the extracted text, by (pdf, page); None keeps the extracted value.
FIX = {
    ("Biology Tests", 4): {"exam": "RRB JE, 19 February 2026, SHIFT - 2",
                           "question": "A scientist is developing an artificial multicellular organism. To ensure that all cells receive nutrients and can effectively remove wastes, what should be included?"},
    ("Biology Tests", 12): {"question": "Read the given assertion (A) and reason (R) and select the most appropriate option.\n(A): Oral contraceptive pills are a permanent method of contraception.\n(R): They change hormone levels and prevent ovulation."},
    ("Biology Tests", 16): {"question": "Match the following statements about respiration with their correct features.\nList I | List II\na. Aerobic respiration i. Does not require oxygen\nb. Anaerobic respiration ii. Mitochondria\nc. Pyruvate breakdown in the presence of oxygen takes place in the iii. Cytoplasm\nd. Glucose breakdown in the absence of oxygen takes place in the iv. Requires oxygen"},
    ("Biology Tests", 40): {"options": ["Cylindrical, branched and multinucleate", "Spindle-shaped, unbranched and multinucleate", "Spindle-shaped, unbranched and uninucleate", "Cylindrical, unbranched and multinucleate"]},
    ("Biology Tests", 44): {"question": "Which combination correctly matches organism → mode of nutrition?\nOrganism | Mode of Nutrition\np. Lichen 1. Holozoic\nq. Amoeba 2. Parasitic\nr. Cuscuta 3. Saprotrophic\ns. Mushroom 4. Symbiotic"},
    ("Biology Tests", 45): {"question": "The cork has a chemical called:"},
    ("Biology Tests", 47): {"options": ["1", "3", "2", "4"]},
    ("Biology Tests", 49): {"question": "Match the organism with the main products of respiration.\nColumn I (Organism) | Column II (Product of Respiration)\np. Humans 1. Carbon dioxide + Water + Energy\nq. Yeast 2. Alcohol + CO₂ + Energy\nr. Muscle cells during heavy exercise 3. Lactic acid + Energy\ns. Plants in anaerobic condition 4. Ethanol + CO₂ + Energy"},
    ("Biology Tests", 58): {"options": ["Adrenal gland", "Pituitary gland", "Thyroid gland", "Salivary gland"]},
    ("300 Questions Part 13", 4): {"options": ["300", "450", "600", "900"]},
    ("300 Questions Part 14", 4): {"options": ["Only 1", "None", "Only 2", "Both of 1, 2"]},
    ("300 Questions Part 17", 8): {"options": ["−80 cm", "−20 cm", "+20 cm", "+80 cm"]},
    ("Force and Laws of Motion", 19): {"options": ["The coin moves because the card pushes it", "The coin remains at rest due to inertia when the card moves away", "The flick applies a force directly to the coin", "The coin and card both move away due to inertia"]},
    ("Force and Laws of Motion", 32): {"options": ["Both objects will have the same acceleration", "The object with smaller mass will have greater acceleration", "The object with greater mass will have greater acceleration", "Acceleration does not depend on mass"]},
    ("Force and Laws of Motion", 34): {"options": ["25 N", "100 N", "250 N", "10 N"]},
    ("Force and Laws of Motion", 59): {"options": ["The rate of change of momentum of an object is independent of the applied unbalanced force.", "Applied force on a body is inversely proportional to the acceleration of the body.", "If an object is in motion, applied force is directly proportional to the acceleration.", "An object at rest will remain at rest when external force is not applied."]},
    ("Force and Laws of Motion", 60): {"options": ["Unbalanced force", "An equal amount of perpendicular forces on the object in both upward and downward directions", "Balanced force", "Only a single force perpendicular to the object"]},
    ("Force and Laws of Motion", 61): {"question": "A heavy wooden block is pushed across a rough floor. The applied force is gradually increased. At first, the block does not move. Then, at a certain force, the block just begins to slide. Finally, when the block is sliding, it moves with constant velocity. Which of the following correctly describes the force situation in these three stages?"},
    ("Force and Laws of Motion", 62): {"options": ["Ff = (F₁ + F₂)/2", "Ff = (F₁ − F₂)/2", "Ff = (F₁ − F₂)", "Ff = 2(F₁ − F₂)"]},
    ("Force and Laws of Motion", 74): {"options": ["−2.25 m/s", "−1.5 m/s", "−1.25 m/s", "−1.0 m/s"]},
    ("Force and Laws of Motion", 75): {"options": ["−1.25 m/s", "−1.0 m/s", "−1.5 m/s", "−2.0 m/s"]},
    ("Force and Laws of Motion", 79): {"options": ["Newton's third law of motion", "Newton's first law of motion", "Newton's second law of motion", "Law of inertia"]},
    ("Unit & Measurement", 8): {"exam": "RRB NTPC Stage II 28.04.2016 (Shift-I)"},
    ("Unit & Measurement", 13): {"question": "Which of the following is not a fundamental quantity?", "exam": "Railway ALP/ Tech 2018",
                                         "options": ["Mass", "Temperature", "Speed", "Length"]},
    ("Unit & Measurement", 14): {"question": "Which of the following statements is/are correct?\nI) The mass of an object is the same as its weight.\nII) The mass of an object is not the same as its weight.\nIII) Mass is a scalar quantity, whereas weight is a vector quantity.",
                                         "options": ["Statements I and III", "Statements III", "Statements I and II", "Statements II and III"]},
    ("Unit & Measurement", 28): {"options": ["10", "5", "4", "7"]},
    ("Unit & Measurement", 30): {"question": "What are the SI units of mass and weight of a body respectively?", "exam": "RRB Technician Grade III 27-12-2024 (Shift-1)"},
    ("Unit & Measurement", 32): {"question": "What is the unit of pressure?", "exam": "RRB Technician Grade III 24-12-2024 (Shift-1)"},
    ("Unit & Measurement", 43): {"question": "'Gallon' is commonly used for:", "options": ["Speed", "A container", "As a measure of volume", "To express containers in terms of barrels"]},
    ("Unit & Measurement", 44): {"question": "One micron = ___________ cm."},
}
# Answers that disagree with the source's own key/tick, or a key that is ambiguous: keep flagged for review.
REVIEW = {("Biology Tests", 49)}


def drafts():
    for folder, name, chapter, slug, sub in SOURCES:
        path = os.path.join(SCI, folder, name + ".pdf")
        for i, page in enumerate(pymupdf.open(path)):
            q = parse(page)
            if q:
                yield path, name, chapter, slug, sub, i + 1, q


def main():
    rows = [l for l in ANSWERS.strip().split("\n")]
    items = list(drafts())
    assert len(items) == len(rows) == 275, (len(items), len(rows))
    data = json.load(open(QFILE, encoding="utf-8"))
    ours = {f"Science Magnet · {name}" for _, name, *_ in SOURCES}
    ours |= {f"Science Magnet · {n}" for n in ("Unit & Measurement-Part-1", "Unit & Measurement-Nirman Batch 2026 Part 2",
                                                "Unit & MeasurementNirman Batch 2026 Part 3", "Force and Laws of Motion Part-1",
                                                "Force and Laws of Motion Part 2", "Force and Laws of Motion Part 3")}  # pre-merge names
    data = [q for q in data if q.get("source", {}).get("file") not in ours or q["id"] in KEEP_EXISTING]  # idempotent re-run
    bank = {re.sub(r"[^a-z0-9]", "", q["question"].lower())[:80] for q in data}
    added, review, counters = [], [], {}
    for (path, name, chapter, slug, sub, page, q), row in zip(items, rows):
        head, _, reason = row.partition("|")
        letter, *subj = head.split()
        q = {**q, **FIX.get((name, page), {})}
        top = slug == "top300"
        counters[slug] = counters.get(slug, 0) + 1
        if (name, page) in SKIP:
            continue
        assert all(q["options"]) and len(q["options"]) == 4 and q["question"], (name, page, q)
        assert re.sub(r"[^a-z0-9]", "", q["question"].lower())[:80] not in bank, ("duplicate", name, page)
        ans = "ABCD".index(letter)
        num = 170 + counters[slug] if top else counters[slug]  # Top 300 ids follow the slide's printed number
        qid = f"sci_{slug}_q{num:03d}"
        if top:
            expl = f"Correct Answer: Option {letter} | ({q['options'][ans]}) | {TOP_LABEL} {reason.strip()}"
        else:
            expl = " | ".join(x for x in (q["exam"], f"Slide: Page {page}", reason.strip()) if x)
        entry = {
            "id": qid, "subject": "General Science",
            "subSubject": {"P": "Physics", "C": "Chemistry", "B": "Biology"}[subj[0]] if top else sub,
            "chapter": chapter, "question": q["question"], "options": q["options"], "correctAnswer": ans,
            "explanation": expl,
        }
        if not top:
            entry["slidePage"] = page
        entry["source"] = {"file": f"Science Magnet · {name}", "page": page}
        if (name, page) in REVIEW:
            review.append(qid)
        added.append(entry)

    V.NEEDS_REVIEW.update(review)
    keys = {}
    for e in added:
        c = V.check(e, keys)
        e["check"] = {k: v for k, v in c.items() if k != "reason"}
    # Top 300 continues after the last Top 300 question; new chapters go after the last science question.
    last_top = max(i for i, q in enumerate(data) if q["chapter"] == "Top 300 Questions")
    new_top = [e for e in added if e["chapter"] == "Top 300 Questions"]
    data[last_top + 1:last_top + 1] = new_top
    last_sci = max(i for i, q in enumerate(data) if q["subject"] == "General Science")
    data[last_sci + 1:last_sci + 1] = [e for e in added if e["chapter"] != "Top 300 Questions"]
    with open(QFILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    by = {}
    for e in added:
        by[e["chapter"]] = by.get(e["chapter"], 0) + 1
    print("added", len(added), by, "flagged for review:", review)
    print("text ok", sum(e["check"]["text"] for e in added), "options ok", sum(e["check"]["options"] for e in added),
          "key checked", sum(e["check"]["key"] is not None for e in added),
          "key mismatch", [e["id"] for e in added if e["check"]["key"] is False])


if __name__ == "__main__":
    main()
