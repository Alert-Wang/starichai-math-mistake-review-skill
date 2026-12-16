---
name: sg-math-mistake-review
description: >-
  Turns a photo of a Singapore student's wrong maths answer (Primary 1-6 / PSLE, or Secondary 1-4
  G1/G2/G3 Mathematics and Additional Mathematics) into an interactive, tabbed mobile-friendly review
  sheet: the question
  restated, the MOE syllabus topic, what went wrong, the key insight, a worked solution in Singapore
  exam style (model drawing for primary, full working with stated reasons for secondary), and two
  same-skill practice questions with hidden solutions, with SVG diagrams where they help, checked
  answers and an optional Chinese note for parents. It can save sheets into a local SQLite mistake book
  for offline progress summaries and generate one-click targeted practice papers through an
  OpenAI-compatible model API. Use it whenever someone shares a Singapore school maths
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
4. **Diagnose** the child's mistake from their working: the exact step and the one misconception behind
   it. Praise or credit only steps you can point to in the photo — never a belief inferred from the
   size or direction of the answer ("you were right that it is more than $40"). A step you reconstruct
   ("you divided by −5") gets "It looks like…" and, if there is one, the other likely reading. No side-remarks that suggest a
   different explanation for the same error (e.g. "that would be true in a parallelogram" when it
   would not be).
5. **Write two practice questions** of the same skill and difficulty (Verification, below).
6. **Draw the diagrams** that `references/diagrams.md` ("When to draw") calls for. The question figure
   reproduces the original exactly: no added "?", arcs or highlights (those go in solution figures).
7. **Write the body** exactly as in `references/output-template.md`, save it as `body.html` in the
   output folder (the working directory, or one the operator named), and build it with the script in
   this skill's folder (use `python3`; fall back to `python`):
   `python3 <this skill's folder>/scripts/build_worksheet.py --title "<topic-based title>" --body body.html --out-dir <output folder> --forbid "<name>,<class>,<school>"`
   (`--forbid` lists the personal details you saw in the photo, written with their context so they
   cannot match maths, e.g. `Lim Jia Hui (21),Lim Jia Hui,5 Kindness,Index No: 17`; never a bare
   short number, class code or surname on its own ("Tan" would block tan θ); the build fails if any
   appears on the sheet. The paper's own label is not needed on the sheet).
   On a normal local machine, also append `--record-student "<alias>"` (for example `"default"` or a
   short nickname such as `"Child A"`) so the sheet is saved in the local SQLite mistake book too.
   Ask the operator once for the alias if it is not known; if you cannot ask, use `"default"`. Never
   put the alias or any personal detail on the sheet. If you are in a sandbox without local storage,
   omit the flag and continue with the standalone HTML.
   If it prints `NOT BUILT`, fix every listed problem and run it again. Never hand over a sheet the
   builder rejected. It also prints `TEST THESE GENERAL STATEMENTS`: go through every line (Verification,
   below), fix or delete what fails, and rebuild. Without a shell, output the body and say it was not machine-checked.
   If you can open the page in a browser, add `--preview` and look at the `.preview.html` copy (390 px
   wide, every solution open) before handing the sheet over. Headless: Chrome `--headless=new
   --window-size=500,6000 --screenshot=… <preview file>` (tall enough for the whole page; needs internet
   for the maths).
8. **Reply to the operator** in their language: the file (a download/attachment in a chat app, the
   path on a computer), a short summary (the mistake per part + the key idea), and every ⚠ item, or "nothing needs
   checking". If the operator wrote in Chinese, reply in Chinese; the sheet stays English.
   If the sheet was recorded, also give the student alias and mention the local dashboard command
   `python3 <this skill's folder>/scripts/study_app.py --open` (or the server URL if the operator
   already has it running).

## Level and track

Trust an explicit label on the paper ("P5 SA2", "Sec 2 G3 WA1", "4049 A-Math"). Older stream labels
map directly, with no ⚠ needed: Express → G3, N(A) → G2, N(T) → G1. Otherwise use the cues:

| Cues | Level | Read |
|------|-------|------|
| Booklet A/B, units-and-parts style, whole numbers/fractions/decimals/ratio, model-drawing working, P1–P6 topics | Primary | `references/primary-psle.md` |
| Algebra with letters solved formally, "Give your answer correct to 3 significant figures", "Express … in standard form", Sec 1–4 topics | Secondary Mathematics | `references/secondary-math.md` |
| Logarithms, surds as main topic, binomial expansion, trigonometric identities, differentiation/integration, "Additional Mathematics" | Secondary A-Math | `references/secondary-math.md` (A-Math part) |

- Primary P5–P6: Standard vs Foundation Mathematics differ; default to Standard unless the paper says
  Foundation (mention the assumption in the chat reply only).
- **Outdated material.** Older assessment books and papers (primary, before 2026) can contain topics
  that are no longer in the syllabus: speed (distance–time–speed), changing ratio, 8-point compass.
  "Changing ratio" means a ratio is given before a change **and a different ratio is given after it**
  ("…the ratio became 4 : 3"). A question whose after-state is only "the same amount" or a stated
  difference is ratio + difference, which is current: do not flag it.
  For a truly outdated topic: solve it with methods the child knows; in the `check` box write softly,
  e.g. "⚠ For the adult: this type of question (speed) seems to be from older material; it is no longer
  in the current P6 syllabus, so the school may not test it."; and base the practice questions on the
  nearest current skill that keeps the same trap (e.g. a rate question instead of a speed question).
- Secondary: G1 / G2 / G3 differ in content. "Sec 4 Additional Mathematics" or "Sec 3 Express" is an explicit
  label. With no level shown, assume G3 silently; add a ⚠ only when the level would change the method or
  whether the topic is examined (e.g. a G2-B-only topic for a possible G2 student); otherwise mention the
  assumption in the chat reply only, not on the sheet. Students who started
  Sec 1 before 2024 are still in streams, so most Sec 3–4 papers in 2026 show Express/N(A)/N(T), not G-levels.
- If the level is still unclear, ask the operator one question ("Which level is your child in?"). If you cannot ask, pick the lowest level the question fits and say so.

Always also read `references/presentation.md` (Singapore conventions) and `references/output-template.md`.

## Non-negotiables

1. **Level-appropriate methods.** Primary: model drawing, units and parts, and the heuristics pupils
   are taught; no letters-as-unknowns equation solving or negative numbers unless the reference
   file says that level has them. Secondary: no A-Math methods for an E-Math student; no G3-only
   content for G1/G2. If the slick method is out of syllabus, use the syllabus method.
2. **Singapore English and notation** (`references/presentation.md`). Never use China-curriculum
   names in the child's sections (垂径定理 → "the perpendicular bisector of a chord passes through the
   centre"; 同旁内角 → at primary, a trapezium/parallelogram property). The Chinese parent note may give
   the Chinese name as a bridge for the parent.
3. **Maths delimiters `\( … \)` and `\[ … \]` only.** `$` means Singapore dollars and is plain text.
4. **Every number verified** (below). Never present an unverified answer as correct.
5. **The answer key can be wrong.** If your verified answer differs from the key, show your answer,
   say so in the `check` box, and add one calm line at the end of the worked solution for the child:
   "Your answer key says 36. That comes from adding the 12 instead of taking it away, so it is not right."
   The builder refuses a sheet whose `check` box mentions the key when the solution does not.
   The child has probably seen the key; leaving it unexplained confuses them.
6. **Child-safe and kind.** Encouraging, specific, never "careless", "silly" or "lazy". No personal
   data on the sheet: leave out the child's name, class, school, index number and school-named paper
   titles even if the photo shows them (pass them to `--forbid`). Using the child's first name in the
   chat reply to the operator is fine.

## Verification

Do all of this before writing the sheet.

- **With code execution:** write a short Python check for the original and both practice questions:
  exact arithmetic with `fractions.Fraction` (use `sympy` if it imports) for algebra, and a
  coordinate/angle check for geometry. Print each answer and compare with what you will write.
- **Without code execution:** solve each question a second time by a different route (e.g. model
  method and then checking by substituting the answer back into the story) and compare.
- **Practice questions.** Practice 1 is a close twin: same structure and the same trap, new numbers
  and story. Practice 2 tests the same skill with one twist (asks for a different quantity, or runs
  the other way, e.g. given the total find one part instead of given one part find the total), never harder.
  Design backwards where the answer should be "nice": pick the answer first (whole numbers or simple
  fractions in primary, whole-degree angles or simple values in secondary), build the question, then
  solve it again from the question text alone. Where the original rounds (money to the cent, 3 s.f.),
  design forwards and verify. Check that the data are consistent, the answer is unique, the context
  is realistic in Singapore (prices in $, metric units, local names and places) and every number is
  inside the level's limits. Primary: unless the original is clearly a Paper 2 (calculator) question,
  keep practice arithmetic inside the no-calculator limits of `primary-psle.md` §2.9.
- **Check every general statement, not just the numbers.** Any sentence that does not use a number
  from this question is a general claim: the key insight, tips ("If you get x > …, check…"),
  definitions ("A discount is…"), "always/never/means/so…". For each, (1) try a case where it fails:
  another sign, a negative leading coefficient, a "smallest integer" question, a right angle, zero,
  GST after a discount, a different shape; (2) test it against both practice questions and every other
  sentence on the sheet. If anything breaks it, add the condition ("with the x² term positive, < 0
  means between the roots"; "a percentage discount is worked out on the usual price") or delete it.
  Code can test many rules quickly; do so when you have it.
- **Every word must match the model.** Say "of" / "out of" only for a part inside that whole ("the
  discount is 1 unit and she paid 4 units", not "1 unit out of the 4 units she paid").
- **"Another way" methods** must say when they work, explain any change of symbol (reading 3 > x as
  x < 3 is not a reversal), and must not let both practice questions avoid the skill being tested.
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
   bullets (at most 5) on the cause of the error, how to practise at home the Singapore way, the key
   English terms with Chinese glosses (`references/terminology.md`), and the ⚠ points in Chinese if any.
   Say 孩子, not 他/她 guessed from the child's name; state Singapore practice only as the references
   support it.
   Never put Chinese in the child's sections.

The ⚠ `check` box (only when needed) sits under the header. It is for the adult but printed on the
child's sheet: start it with "⚠ For the adult:", keep it to 1–3 short English sentences, and repeat
the same points in your chat reply in the operator's language.

Title: name the skill, not the child or the paper, e.g. "Fraction of a remainder (before and after)",
"Angles in the same segment", "Compound interest: finding the rate".

## Local mistake book

The built page has clickable section tabs and a Memphis-inspired interactive style. When the builder
is run with `--record-student "<alias>"`, it also stores the sheet in a local SQLite database. The
default file is `~/.sg-math-mistake-review/mistakes.db`; set `--db PATH` on the command or the
`SG_MISTAKE_DB` environment variable to use another file. The database contains the sheet body, the
extracted question, diagnosis, insight, answer and practice questions, level/topic/skill metadata,
timestamps and review results. Use a local nickname, not a full legal name; the sheet itself remains
anonymous.

- `python3 <this skill's folder>/scripts/study_app.py --open` — local dashboard with a compact
  three-column mistake grid, a 14-day mistake time chart, topic/skill summaries, downloadable
  JSON/Markdown briefs, a "手机上传" queue and a "考卷" tab. It listens on `127.0.0.1:8765` by
  default. The dashboard itself does not call a model until the operator clicks a button.
- `python3 <this skill's folder>/scripts/capture_server.py --host 0.0.0.0 --port 8766` — a separate
  phone-facing capture service. A phone browser pairs with the local pairing code, then uploads a
  photo (native camera or library); the file is stored under `~/.sg-math-mistake-review/uploads/`
  and a row is added to the `uploads` table. The pairing code itself is displayed in the dashboard's
  "手机上传" tab. Only this capture service should be exposed through a Cloudflare Tunnel; never
  expose `study_app.py`'s port 8765 to the public internet.
- `python3 <this skill's folder>/scripts/mistake_store.py list --student "<alias>"` — list saved mistakes.
- `python3 <this skill's folder>/scripts/mistake_store.py brief --student "<alias>" --out brief.md` —
  Markdown brief with totals, weak topics/skills, every mistake and a suggested LLM prompt.
- `python3 <this skill's folder>/scripts/mistake_store.py export --student "<alias>" --out mistakes.json`
  — structured JSON for offline analysis.
- `python3 <this skill's folder>/scripts/mistake_store.py review --id N --result needs_practice` — save a
  review result from the terminal; the "Got it" / "Needs practice" buttons on a sheet served by the
  local app save the same kind of result.

Phone uploads can be turned into review-sheet drafts with a vision model. Configure an
OpenAI-compatible model that accepts images in the dashboard's "手机上传" tab, or with:

- `SG_MISTAKE_VISION_BASE_URL`
- `SG_MISTAKE_VISION_MODEL`
- `SG_MISTAKE_VISION_API_KEY`

Do not use a text-only model such as `deepseek-chat` as the vision model. When configured, the
capture server generates a draft after upload; if not configured, the upload stays pending and the
operator can click generate/retry in the "手机上传" tab after configuring it. Drafts always carry a
⚠ check box for an adult because automatic reading and solving can be wrong. The upload/vision path
is optional; the normal agent-generated review sheet workflow is unchanged.

The "考卷" tab can generate a targeted practice paper for the selected student with one click. It
sends a sanitised brief (no student alias and no local database path) to an OpenAI-compatible chat
API. Set it up in the dashboard's model settings, or with:

- `SG_MISTAKE_LLM_BASE_URL` (default `https://api.deepseek.com`)
- `SG_MISTAKE_LLM_MODEL` (default `deepseek-chat`)
- `SG_MISTAKE_LLM_API_KEY` or `DEEPSEEK_API_KEY`

The API key can also be saved locally from the settings form in `~/.sg-math-mistake-review/llm.json`
(permission 0600). Environment variables take priority. Localhost endpoints can run without a key.
Generated papers are stored in SQLite and open at `/paper/<id>` as a separate paper-styled page: a
printed question sheet on a desk, and a handwritten blue-ink answer key. The two views have separate
print buttons. If the model is not configured, the button is disabled and the UI says so; never
pretend a generated paper came from a live model in that state.

If the operator asks you to analyse the book and produce targeted practice, use the exported brief as
the source of truth: rank weak topics/skills from `needs_practice` and unreviewed records, keep to the
student's level and Singapore methods, and include answers. Do not invent mistakes that are not in the
database. For a targeted paper, use the dashboard's 考卷 tab (one-click model generation) or build one
from the exported brief. The builder's strict one-mistake sheet format (exactly two practice questions)
is not the right tool for a multi-question paper.

## Files

- `references/primary-psle.md` — P1–P6 syllabus scope by level, PSLE format, model method, heuristics.
- `references/secondary-math.md` — G1/G2/G3 Mathematics and A-Math scope, SEC format, marking conventions.
- `references/presentation.md` — Singapore working, notation, accuracy, geometry reasons, tone.
- `references/terminology.md` — Chinese → Singapore English maths terms (for the parent note and Chinese-speaking operators).
- `references/diagrams.md` — SVG rules and ready-made bar model, geometry and graph patterns.
- `references/output-template.md` — the body structure and a complete example.
- `scripts/build_worksheet.py` — checks the body, builds the interactive HTML page and optionally records it in SQLite.
- `scripts/mistake_store.py` — SQLite schema, parsing, summaries, briefs and JSON export.
- `scripts/study_app.py` — local dashboard/server with review buttons, mistake time chart and briefs.
- `scripts/capture_server.py` — separate phone capture server (pairing page, camera upload, SQLite queue).
- `scripts/capture_auth.py` — pairing code, signed device cookie and rotation.
- `scripts/vision_generator.py` — OpenAI-compatible vision model → review-sheet draft with builder checks.
- `scripts/upload_processor.py` — claims an upload, calls the vision model, saves the draft sheet and links the upload.
- `scripts/paper_generator.py` — OpenAI-compatible model config, targeted-paper prompt, API call and validation.
- `assets/template.html`, `assets/memphis.css` — page shell, tab/keyboard/print behaviour and Memphis theme.
- `assets/dashboard.html`, `assets/app.css` — local dashboard markup, filtering, time chart and its styles.
- `assets/capture.html`, `assets/capture_pair.html` — phone-facing upload and pairing pages.
- `assets/paper.html`, `assets/paper.css` — paper-styled targeted exam sheet, handwritten ink answer key and print actions.
