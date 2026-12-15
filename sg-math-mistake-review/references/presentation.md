# Singapore presentation conventions

How a Singapore teacher expects maths to be written. Use these in the worked solution and the
practice solutions. Level-specific scope lives in `primary-psle.md` and `secondary-math.md`.

## Tone and reading level (the child reads this)

- Talk to the child as "you". Short sentences. P1–P3: ≤ 12 words a sentence where possible.
- Name the mistake precisely and kindly: "You took \(\frac{2}{3}\) of the whole, but the question says
  \(\frac{2}{3}\) of the remainder." Never "careless", "silly", "lazy", "easy", "obviously".
- Praise what was right when it was, quoting the written step: "Your first line, 7 − 2x > 3x − 8 →
  −5x > −15, is correct." Not what they "knew" or "thought".
- Diagnose only from what the child actually wrote. If they gave no reason, do not credit or assume
  one: "It looks like you…" / "You may have thought…". If the working allows two readings, name the
  more likely one with "It looks like…" and make sure the correction fixes both.
- If the answer key agrees with you and the child has seen it, you may point to it ("the answer key's
  −2 < k < 6 has an upper end because…").
- No emojis in the child's sections except ✓ in checks.

## Working layout (both levels)

- Show every step that would earn a method mark; one idea per line in `<ol class="working">`.
- Write the operation and the result: `4 units = 4 × $45 = $180`, not just `$180`.
- Equals signs only between equal things. Never chain unrelated results
  (wrong: `45 ÷ 3 = 15 × 4 = 60`; right: two lines).
- Units on every quantity in word problems; final answer with units.
- Word problems end with an **answer sentence** that answers the question asked:
  "She had $180 at first." / "Mei had $72 more than Raj."
- Show a **check** line when it is quick (substitute the answer back into the story). A check must not
  show rounded in-between values the child might re-key (they drift: a chain of 2-d.p. amounts can end
  1 cent off). Describe the keystrokes instead ("press × 1.015 four times") and show only the end value.

### Primary-only rules (school handbooks, `primary-psle.md` §5)

- Order: model → equation → working → **answer statement** ("Model, Equation, Working, Answer, Statement").
- **Never write a fraction equal to a quantity.** Wrong: `2/5 = $12` (2/5 is 0.4). Right: `2 units = $12`
  or `2/5 of the money → $12`.
- Percentages work like fractions: `80% → $40`, then `10% → $5`, `100% → $50`, or with units
  (`4 units = $40`).
- Units-and-parts lines: `6 units = 282` → `1 unit = 282 ÷ 6 = 47` → `4 units = 4 × 47 = 188`. Write
  "units" in full (not "u"/"p"). Use `=` between units and amounts; use `→` only to link a description
  or fraction to an amount (`Ali → 3 units`, `2/5 of the money → $12`).
- Algebra only at P6 Standard and only as an optional check (one unknown, whole-number coefficients).
- Reasons in primary geometry: short, plain words in `<span class="reason">`, naming the property, not
  a secondary theorem [unverified as house style; consistent with the syllabus wording]:
  `(angles on a straight line)`, `(angles at a point)`, `(vertically opposite angles)`,
  `(angle sum of triangle)`, `(isosceles triangle: BC = BD)`, `(equilateral triangle)`,
  `(trapezium, AB // DC: ∠ABC + ∠BCD = 180°)`, `(parallelogram: opposite angles are equal)`,
  `(parallelogram: ∠A + ∠B = 180°)`, `(rhombus: all sides equal)`. Never "alternate/corresponding/
  co-interior angles" at primary.
- Name the heuristic when it helps the child: "draw a model", "work backwards", "make a supposition",
  "guess and check", "make a list", "look for a pattern".

## Money, units, numbers

| Item | Singapore style |
|------|-----------------|
| Money | `$45`, `$3.50`, `$0.75` (not `75¢` unless the source uses cents), `$1200` or `$1 200` as in the source; nearest cent = 2 decimal places |
| Length / area / volume | `cm`, `m`, `km`; `\(\text{cm}^2\)`, `\(\text{m}^3\)`; `ℓ`/`L` and `ml`/`mL` exactly as in the source |
| Mass | `g`, `kg` |
| Time | 12-hour clock with a.m./p.m. (`2.45 p.m.`); 24-hour clock as the source writes it (primary/PSLE style `0815 h`; secondary syllabus style `15 15`) |
| π | Primary: the value the question gives ("Take π = 3.14" or "22/7"); answers are numbers, not "in terms of π". Secondary: calculator value or 3.142 unless "in terms of π" is asked; never 3.14 |
| Speed | `km/h`, `m/s`, `m/min` |
| Large numbers | as in the source; do not add commas the source does not use |
| Decimal point | `.`; never a comma |

## Maths in the HTML

- Inline `\( ... \)`, display `\[ ... \]`. `$` is money, never a delimiter.
- Primary: prefer words and simple symbols (`×`, `÷`, `=`) as plain text; use LaTeX only for fractions
  (`\(\frac{3}{4}\)`) and mixed numbers (`\(2\frac{1}{3}\)`). Keep `units`/`parts` in words.
- Secondary: LaTeX for algebra, surds, indices, trigonometry, vectors (`\(\overrightarrow{AB}\)`,
  `\(\begin{pmatrix}3\\-2\end{pmatrix}\)`), and units in `\text{}`.
- Degrees `°`, angles `\(\angle ABC\)` or "angle ABC" (source style); triangle `\(\triangle ABC\)`.
- Use "minus" sign `−` in text and `-` inside LaTeX.
- Geometry working may use plain Unicode instead of LaTeX (`∠ACB = 55°`, `△OAB`, `AB // CD`); it reads
  well and works offline. Use LaTeX where it is needed: fractions, algebra, indices, surds.
- Inside LaTeX, `%` starts a comment and silently cuts the formula: write `\%`, or keep the
  percentage outside the maths (`2.5% ÷ 2 = 1.25%` as plain text). The builder rejects a bare `%` in maths.
- Inequality signs inside maths: write `\lt` / `\gt` / `\leqslant` / `\geqslant` (slanted ⩽ ⩾, the
  Singapore/Cambridge print style; `\le` `\ge` are acceptable), or `&lt;` `&gt;`; never a raw
  `<` or `>` — in the HTML source `\(a<b\)` makes `<b` an HTML tag. The builder rejects raw `<` in maths.
- Keep inline maths short and wrap it in braces so phones don't break it in the middle:
  `\({b^2 - 4ac \lt 0}\)`. Anything longer than about 25 characters goes in display maths `\[ … \]`.
  Short plain-text comparisons break too ("17 − 18 = −1"): put them in `\({…}\)` or join with `&nbsp;`,
  and attach ticks with `&nbsp;✓`.
- Money inside LaTeX: write the number only (`\(2400(1.015)^4\)`) and put `$` in the surrounding
  text, or use `\$` inside the maths. Never a bare `$` inside `\( \)`.

## Secondary: official answer rules, notation, marking, geometric reasons

From the 2027 SEC syllabuses K310/K341 (sources in `secondary-math.md` §8).

### Official answer rules (same wording in K310 and K341)
1. "**Omission of essential working will result in loss of marks.**"
2. "Give non-exact numerical answers correct to **3 significant figures**, or **1 decimal place in the case of angles in degrees**, unless a different level of accuracy is specified in the question."
3. "In questions which explicitly require an answer to be shown to be correct to a specific accuracy, the answer must be first shown to a **higher degree of accuracy**." For "show that x = 2.37 to 2 d.p.", first write 2.3714… then 2.37.
4. "Unless the question requires the answer in terms of π, the **calculator value for π or π = 3.142** should be used." Do **not** use 3.14.
5. SI units. 12-hour or 24-hour clock; 24-hour times are written "**03 15**" and "**15 15**" (space, no colon).
6. Solidus compound units: 5 cm/s, 13.6 g/cm³.
7. Relevant formulae are provided (see `secondary-math.md` §5).

### Official notation (the Cambridge notation list appended to K310 and K341)
- **Inequalities:** ⩽ and ⩾ (slanted).
- **Congruence:** "≡ is identical to **or is congruent to**". So the SG congruence symbol is **≡**, not ≌. No symbol is listed for "similar"; write "is similar to" in words. Using "~" is **[unverified]**.
- **Sets:** A′ (complement), ℰ (universal set), n(A), ⊂ (proper) vs ⊆; intervals use [a, b) notation.
- **Vectors:** **a** bold (underlined **a̲** when handwritten **[unverified]**), AB with arrow, \|**a**\|, column vectors.
- **Logs:** lg x = log₁₀ x; ln x.
- **Functions:** f⁻¹, gf = g∘f, f′(x), dy/dx, ẋ for time derivatives.
- **Statistics:** σ for SD. SG calculator/statistics practice uses the **population SD** (÷Σf), matching the formula given.

### How marks are awarded
- **SEAB does not publish SG mark schemes.** Singapore-Cambridge papers are set and marked with Cambridge. The convention below comes from Cambridge O-Level mark schemes; that SEAB uses it for SG is **[unverified]**. SG school prelim mark schemes visibly use M1/A1/B1 too **[unverified]**.
- **Mark types** [CIE-MS]:
  - **M** = method mark, for a valid method applied to the problem.
  - **A** = accuracy mark, for an accurate answer or step that follows a correct method (depends on M).
  - **B** = independent mark for a correct result or statement.
- **Abbreviations:** cao (correct answer only), dep (dependent), FT (follow through after error), isw (ignore subsequent working), oe (or equivalent), SC (special case), nfww (not from wrong working), soi (seen or implied) [CIE-MS].
- **Principles** [CIE-MS]:
  - Any correct method earns full marks unless the method is specified.
  - **No marks for scale drawing when a calculation is required.**
  - Marks once gained are not lost (isw).
  - A misread number used consistently loses 1 A or B mark.
  - Whole marks only.
- **Implications for the solver** [unverified practice, consistent with the rules above]:
  - Show the method line that earns M1 before the numerical answer. For a bare final answer in a multi-mark question, M1 is lost if the answer is wrong.
  - Avoid premature rounding: keep full calculator values (at least 5 s.f., and enough digits to fix the last required place, e.g. cents on amounts in the thousands) and round only at the end. Show intermediate values as `2547.272…`. Rounding mid-way typically costs the A mark.
  - "Show that" or "prove" questions require every step, ending exactly at the given result; a calculator-only check gets 0.
  - "Explain" or "justify" (AO3) needs a sentence with numbers, e.g. "Since 0.35 > 0.3, Plan A is cheaper."
  - Money: give 2 d.p. (cents), or to the nearest dollar if asked. Exact forms (fractions, surds, π) are generally acceptable unless a decimal accuracy is asked for.

### Geometric reasoning: statement plus reason in brackets
- **Format:** each step is written as **statement (reason)**. Example: `∠BCD = 180° − 68° = 112°  (int. ∠s, AB // DC)`.
- **Parallel lines must be named** in reasons that depend on them.
- **No formal two-column tables are required.** A-Math "proofs in plane geometry" are written as sequential statement-(reason) lines. Congruence/similarity proofs list three matched pairs and then state the test: `∴ △ABC ≡ △DEF (SAS)`.
- **∴ vs ∵:** "∴" is used; "∵" is uncommon. Writing "Since …" in words is the norm.
- **Status:** the official syllabus words are given in `secondary-math.md` §3.2. The abbreviations below are common SG textbook/school usage and are **[unverified]**. A subset is attested on an SG exam-prep sheet [EP].

| Fact | Typical SG reason text |
|---|---|
| Angles on a straight line | `adj. ∠s on a str. line` / `∠s on a str. line` |
| Vertically opposite | `vert. opp. ∠s` |
| Angles at a point | `∠s at a point` |
| Angle sum of triangle | `∠ sum of △` |
| Exterior angle | `ext. ∠ of △` |
| Isosceles base angles | `base ∠s of isos. △` / `isos. △` |
| Corresponding / alternate / interior (co-interior) | `corr. ∠s, AB // CD` / `alt. ∠s, AB // CD` / `int. ∠s, AB // CD` |
| Polygon angle sums | `∠ sum of polygon`, `ext. ∠s of polygon` / `sum of ext. ∠s = 360°` |
| Parallelogram properties | `opp. ∠s of // gram`, `opp. sides of // gram` |
| Angle at centre | `∠ at centre = 2∠ at circumference` |
| Angle in semicircle | `∠ in semicircle` (= 90°) |
| Same segment | `∠s in same segment` |
| Cyclic quadrilateral | `∠s in opp. segments` / `opp. ∠s of cyclic quad.` |
| Tangent and radius | `tangent ⊥ radius` / `rad. ⊥ tan.` |
| Tangents from an external point | `tangents from ext. pt.` (equal lengths, bisected angle) |
| Chord bisector | `⊥ bisector of chord passes through centre` / `⊥ from centre bisects chord` |
| Equal chords | `equal chords, equidistant from centre` |
| Alternate segment (A-Math) | `alt. segment thm` / `tangent-chord thm` |
| Midpoint theorem (A-Math) | `midpoint thm` |
| Congruence tests | `SSS`, `SAS`, `ASA`/`AAS`, `RHS` (China's HL) |
| Similarity tests | `AA` (2 pairs of equal ∠s), `SSS` (3 sides in the same ratio), `SAS` (2 sides in ratio + included ∠) |
| Pythagoras | `Pythagoras' thm`; converse: `converse of Pythagoras' thm` |

