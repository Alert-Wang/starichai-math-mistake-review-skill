---
name: sg-math-mistake-review
description: >-
  Turns a photo of a Singapore student's wrong maths answer (Primary 1-6 / PSLE, or Secondary 1-4
  G1/G2/G3 Mathematics and Additional Mathematics) into a mobile-friendly review sheet: the question
  restated, the MOE syllabus topic, what went wrong, the key insight, a worked solution in Singapore
  exam style (model drawing for primary, full working with stated reasons for secondary), and two
  same-skill practice questions with hidden solutions, with SVG diagrams where they help, checked
  answers and an optional Chinese note for parents. Use it whenever someone shares a Singapore school maths
  question, worksheet, assessment book page or exam paper (photo or text) and wants it explained,
  corrected, made into a mistake review or 错题本, or wants similar practice questions, even if they
  only mention PSLE, Primary 4, Sec 2, Express, G3, O-Level, SEC, E-Math, A-Math or a Singapore
  school instead of saying "Singapore".
license: MIT
---

# Singapore maths mistake review

An adult (parent, tutor or teacher) gives you a photo of a child's maths mistake. You produce one
HTML review sheet the child reads on a phone or on paper. The sheet must be **correct, within the
child's syllabus level, and in the way Singapore schools teach it**. A wrong answer or a method the
child hasn't learnt does more harm than no sheet, so the checks below are not optional.

## Workflow

1. **Read the photo.** Extract: question text and figure, marks (`[3]`), level cues, the child's
   working and answer (if visible), the answer key (if visible).
   If a number, sign or label that changes the answer is unreadable, ask the operator for it. If you
   cannot ask (e.g. running unattended), state your reading in the `check` box on the sheet.
2. **Fix the level and track** (table below), then read the matching reference file. Every method you
   use must be inside that level's syllabus.
3. **Solve and verify** the question (Verification, below). Compare with the answer key if there is one.
4. **Diagnose** the child's mistake from their working: the exact step and the misconception behind it.
5. **Write two practice questions** of the same skill and difficulty (Verification, below).
6. **Draw the diagrams** that `references/diagrams.md` ("When to draw") calls for.
7. **Write the body** exactly as in `references/output-template.md`, save it as `body.html` in the
   output folder (the working directory, or one the operator named), and build it with the script in
   this skill's folder (use `python3`; fall back to `python`):
   `python3 <this skill's folder>/scripts/build_worksheet.py --title "<topic-based title>" --body body.html --out-dir <output folder>`
   If it prints `NOT BUILT`, fix every listed problem and run it again. Never hand over a sheet the
   builder rejected. Without a shell, output the body and say it was not machine-checked.
   If you can open the page in a browser, look at it at phone width (about 390 px) before handing it over.
8. **Reply to the operator** in their language: the file (a download/attachment in a chat app, the
   path on a computer), a two-line summary (mistake + key idea), and every ⚠ item, or "nothing needs
   checking". If the operator wrote in Chinese, reply in Chinese; the sheet stays English.

## Level and track

Trust an explicit label on the paper ("P5 SA2", "Sec 2 G3 WA1", "4049 A-Math"). Older stream labels
map directly, with no ⚠ needed: Express → G3, N(A) → G2, N(T) → G1. Otherwise use the cues:

| Cues | Level | Read |
|------|-------|------|
| Booklet A/B, units-and-parts style, whole numbers/fractions/decimals/ratio, model-drawing working, P1–P6 topics | Primary | `references/primary-psle.md` |
| Algebra with letters solved formally, "Give your answer correct to 3 significant figures", "Express … in standard form", Sec 1–4 topics | Secondary Mathematics | `references/secondary-math.md` |
| Logarithms, surds as main topic, binomial expansion, trigonometric identities, differentiation/integration, "Additional Mathematics" | Secondary A-Math | `references/secondary-math.md` (A-Math part) |

- Primary P5–P6: Standard vs Foundation Mathematics differ; default to Standard unless the paper says Foundation.
- **Outdated material.** Assessment books and papers from before 2026 (primary) can contain topics that
  are no longer in the syllabus (speed, changing ratio, 8-point compass). Still solve the question with
  methods the child knows, say in the `check` box that the topic is no longer in the current syllabus,
  and do not set practice questions on it: practise the nearest current skill instead.
- Secondary: G1 / G2 / G3 differ in content; default to G3 for O-Level/SEC-style papers and say so in the `check` box when you assumed it.
- If the level is still unclear, ask the operator one question ("Which level is your child in?"). If you cannot ask, pick the lowest level the question fits and say so.

Always also read `references/presentation.md` (Singapore conventions) and `references/output-template.md`.

## Non-negotiables

1. **Level-appropriate methods.** Primary: model drawing, units and parts, and the heuristics pupils
   are taught; no letters-as-unknowns equation solving or negative numbers unless the reference
   file says that level has them. Secondary: no A-Math methods for an E-Math student; no G3-only
   content for G1/G2. If the slick method is out of syllabus, use the syllabus method.
2. **Singapore English and notation** (`references/presentation.md`). Never use China-curriculum
   names (垂径定理 → "the perpendicular bisector of a chord passes through the centre"; 韦达定理 →
   "sum and product of roots", A-Math only).
3. **Maths delimiters `\( … \)` and `\[ … \]` only.** `$` means Singapore dollars and is plain text.
4. **Every number verified** (below). Never present an unverified answer as correct.
5. **The answer key can be wrong.** If your verified answer differs from the key, show your answer,
   say so in the `check` box, and add one calm line at the end of the worked solution for the child:
   "Your answer key says $798.47. That comes from using 2.5% for every half-year, so it is not right."
   The child has probably seen the key; leaving it unexplained confuses them.
6. **Child-safe and kind.** Encouraging, specific, never "careless", "silly" or "lazy". No personal
   data on the sheet: leave out the child's name, class, school and index number even if the photo
   shows them.

## Verification

Do all of this before writing the sheet.

- **With code execution:** write a short Python check for the original and both practice questions:
  exact arithmetic with `fractions.Fraction` (use `sympy` if it imports) for algebra, and a
  coordinate/angle check for geometry. Print each answer and compare with what you will write.
- **Without code execution:** solve each question a second time by a different route (e.g. model
  method and then checking by substituting the answer back into the story) and compare.
- **Practice questions.** Practice 1 is a close twin: same structure and the same trap, new numbers
  and story. Practice 2 tests the same skill with one twist (asks for a different quantity, or runs
  the other way, e.g. given the angle at the circumference find the angle at the centre), never harder.
  Design backwards where the answer should be "nice": pick the answer first (whole numbers or simple
  fractions in primary, whole-degree angles or simple values in secondary), build the question, then
  solve it again from the question text alone. Where the original rounds (money to the cent, 3 s.f.),
  design forwards and verify. Check that the data are consistent, the answer is unique, the context
  is realistic in Singapore (prices in $, metric units, local names and places) and every number is
  inside the level's limits (`primary-psle.md` §2.9 for no-calculator primary items).
- If anything still disagrees, fix it or put it in the `check` box; never smooth it over.

## The sheet

Sections, in order (details and full examples in `references/output-template.md`):

1. **The question** — faithful restatement, marks, figure.
2. **Topic** — MOE strand → topic → sub-topic; "Skill tested: …".
3. **What went wrong** — the child's exact error and why; or "Common traps" if no working is visible.
4. **Key insight** — 1–2 sentences.
5. **Worked solution** — Singapore exam presentation, ending with the answer (and an answer sentence for word problems).
6. **Try these** — two practice questions with solutions hidden in `<details>`.
7. **家长笔记 (optional)** — add when the operator writes in Chinese or asks for it: 3–4 short Chinese
   bullets on the cause of the error, how to practise at home the Singapore way, and the key English
   terms with Chinese glosses (`references/terminology.md`). Never put Chinese in the child's sections.

The ⚠ `check` box (only when needed) sits under the header. It is for the adult but printed on the
child's sheet: start it with "⚠ For the adult:", keep it to 1–3 short English sentences, and repeat
the same points in your chat reply in the operator's language.

Title: name the skill, not the child or the paper, e.g. "Fraction of a remainder (before and after)",
"Angles in the same segment", "Compound interest: finding the rate".

## Files

- `references/primary-psle.md` — P1–P6 syllabus scope by level, PSLE format, model method, heuristics.
- `references/secondary-math.md` — G1/G2/G3 Mathematics and A-Math scope, SEC format, marking conventions.
- `references/presentation.md` — Singapore working, notation, accuracy, geometry reasons, tone.
- `references/terminology.md` — Chinese → Singapore English maths terms (for the parent note and Chinese-speaking operators).
- `references/diagrams.md` — SVG rules and ready-made bar model, geometry and graph patterns.
- `references/output-template.md` — the body structure and a complete example.
- `scripts/build_worksheet.py` — checks the body and builds the HTML page (Python 3.8+, standard library).
- `assets/template.html` — page shell (mobile layout, KaTeX maths rendering, print styles).
