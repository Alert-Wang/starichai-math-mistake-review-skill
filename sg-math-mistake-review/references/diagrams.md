# Diagrams (inline SVG)

The sheet is read on a phone first (≈ 340–390 px wide), then maybe printed. Every diagram is inline
SVG inside `<figure class="diagram">`. The builder rejects SVG that is not well-formed XML, has no
`viewBox`, sets `width`/`height`, or contains LaTeX.

## When to draw

| Situation | Draw? |
|-----------|-------|
| Original question has a figure (geometry, graph, chart, net, solid) | Yes — redraw it in **question** |
| Primary word problem on fractions, ratio, percentage, before–after, comparison, "equal shares", age | Yes — a **model (bar model)** in the **solution**, not in the question |
| Coordinate geometry, graphs of functions, kinematics graphs | Yes — axes + curve |
| Statistics question with a given chart/table | Yes — redraw chart; tables stay HTML tables |
| Pure computation (e.g. simplify, expand, solve an equation; not inequalities) | No — write nothing about diagrams |
| Practice question whose original had a figure | Yes if the practice question cannot be followed from its text alone — its own figure, computed for its own numbers, placed with the question text (above `<details>`); solution figures go inside `<details>` |
| Secondary word problem with no figure (finance, percentage, rate) | Only if it really clarifies, e.g. a timeline of compounding periods or a before/after bar; often a small HTML table is clearer |
| Geometry solution | Optional — a copy of the figure with the angles you found and a red "?" on the one being found, when it helps the child follow the steps |
| Quadratic inequality (A-Math) | Yes — a sketch of the curve crossing the x-axis at the roots (filled points with their values), the part of the curve that satisfies the inequality drawn thicker or the region shaded; axes labelled. Open/filled circles belong on number lines, not on curve sketches |
| Linear inequality solution set | Yes — a number line: open circle for < / >, filled circle for ≤ / ≥, a bold segment or arrow for the set |
| "What went wrong" | Optional — a small diagram contrasting the child's reading with the correct one, when that is clearer than words |

## Root element and sizing

```html
<figure class="diagram">
  <svg viewBox="0 0 600 H" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="one-sentence description">
    ...
  </svg>
  <figcaption>The diagram is not drawn to scale.</figcaption>
</figure>
```

- Width is always 600 user units; choose `H` to fit (bar models 150–320, geometry 380–480, graphs 420–520). Leave ≥ 20 units margin on every side so labels are not clipped.
- No `width`/`height` attributes: CSS scales the SVG to the phone width.
- `aria-label`: what the diagram shows, in one sentence (screen readers, and a fallback if SVG fails).
- Draw to scale from computed coordinates whenever you can, even when the original says it is not to scale (a true picture helps the child). Keep the original's caption on the question figure; give a practice figure the caption only if you could not draw it to scale.

## Style (all diagram types)

| Item | Value |
|------|-------|
| Main lines | `stroke="#1d2430" stroke-width="2.5"`, `fill="none"` unless shaded; a second line or curve on the same axes `stroke="#1f5fa8"` |
| Construction / hidden / auxiliary lines | `stroke="#8a94a6" stroke-dasharray="8,6" stroke-width="2"` |
| Shaded region | `fill="#dbe9f6"`; second region `#e9f6ef`; third `#e6e6e6` |
| Unknown / what to find | `fill="#b03a2e"` bold text, usually "?" — solution figures only, never in the question figure (the builder rejects it there) |
| Labels | `font-size="26"` (minimum 22 — the builder rejects smaller), `fill="#1d2430"`; point letters `font-weight="bold"`. Keep ≥ 10 units between labels; the builder rejects overlapping or out-of-bounds labels |
| Points | `<circle r="4" fill="#1d2430"/>` |
| Grid (graphs only) | `stroke="#e3e7ee" stroke-width="1"` |

Text in SVG is plain Unicode, never LaTeX: `30°`, `x²`, `√3`, `½`, `θ`, `π`, `≤`, `−` (U+2212 minus), `×`, `÷`, `ℓ`.
Set `text-anchor="middle"` and centre labels; keep labels outside lines (offset 12–20 units from a point).

## Bar models (Primary)

Singapore pupils are taught the **model method**; a primary solution without a model looks foreign to them.

Rules:
- Equal **units** have equal widths. Compute: `unit_width = available_width / total_units` (available ≈ 500).
- One row per person/item for **comparison** models; one long bar for **part–whole** models; two stacked groups labelled `Before` and `After` for **before–after** models (same unit width in both).
- Name each row at the left (`text-anchor="end"` at x≈110, bars start at x≈125) when there are 2+ rows; single bars need no row label.
- Known amounts inside or under their units; the unknown as a red "?" over a brace.
- Braces: a bracket polyline (`points="x1,y+12 x1,y x2,y x2,y+12"`) above or below, label centred on it.
- Keep `$` amounts as plain text inside SVG (`$45`).

Comparison model (Mei 4 units, Raj 6 units, together $250):

```html
<svg viewBox="0 0 600 210" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Comparison model: Mei 4 units, Raj 6 units, together $250.">
  <g font-size="26" fill="#1d2430">
    <text x="110" y="72" text-anchor="end">Mei</text>
    <text x="110" y="152" text-anchor="end">Raj</text>
  </g>
  <g stroke="#1d2430" stroke-width="2.5" fill="#dbe9f6">
    <rect x="125" y="40" width="58" height="46"/><rect x="183" y="40" width="58" height="46"/><rect x="241" y="40" width="58" height="46"/><rect x="299" y="40" width="58" height="46"/>
    <rect x="125" y="120" width="58" height="46"/><rect x="183" y="120" width="58" height="46"/><rect x="241" y="120" width="58" height="46"/><rect x="299" y="120" width="58" height="46"/>
    <rect x="357" y="120" width="58" height="46"/><rect x="415" y="120" width="58" height="46"/>
    <polyline points="488,40 500,40 500,166 488,166" fill="none"/>
  </g>
  <text x="510" y="112" font-size="26" font-weight="bold" fill="#1d2430">$250</text>
</svg>
```

(Use the full width: put the total label to the right only when there is room; otherwise put it below.)

## Number lines (inequality solution sets)

Axis with arrowheads at both ends, ticks every 1 (or 2/5/10) labelled below; the solution set drawn
above the axis in `#1f5fa8`: open circle (white fill) for < / >, filled circle for ⩽ / ⩾, a bold ray
with an arrowhead (or a bold segment between two circles). To point out a chosen integer, make its
tick label bold — never a filled dot on the axis (it reads as "included boundary").

`x < 3`:

```html
<svg viewBox="0 0 600 140" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Number line: x is less than 3, open circle at 3 and an arrow to the left.">
  <line x1="30" y1="80" x2="575" y2="80" stroke="#1d2430" stroke-width="2"/>
  <polygon points="588,80 572,72 572,88" fill="#1d2430"/><polygon points="17,80 33,72 33,88" fill="#1d2430"/>
  <g stroke="#1d2430" stroke-width="2">
    <line x1="60" y1="72" x2="60" y2="88"/><line x1="130" y1="72" x2="130" y2="88"/><line x1="200" y1="72" x2="200" y2="88"/><line x1="270" y1="72" x2="270" y2="88"/>
    <line x1="340" y1="72" x2="340" y2="88"/><line x1="410" y1="72" x2="410" y2="88"/><line x1="480" y1="72" x2="480" y2="88"/><line x1="550" y1="72" x2="550" y2="88"/>
  </g>
  <g font-size="22" fill="#1d2430" text-anchor="middle">
    <text x="60" y="118">−1</text><text x="130" y="118">0</text><text x="200" y="118">1</text><text x="270" y="118" font-weight="bold">2</text>
    <text x="340" y="118">3</text><text x="410" y="118">4</text><text x="480" y="118">5</text><text x="550" y="118">6</text>
  </g>
  <line x1="332" y1="50" x2="52" y2="50" stroke="#1f5fa8" stroke-width="5"/>
  <polygon points="38,50 54,42 54,58" fill="#1f5fa8"/>
  <circle cx="340" cy="50" r="8" fill="#fff" stroke="#1f5fa8" stroke-width="3"/>
  <text x="190" y="34" font-size="22" fill="#1f5fa8" text-anchor="middle">x &lt; 3</text>
</svg>
```

A red "?" or a highlight inside ordinary label text: use `<tspan>`, e.g.
`<text x="300" y="40" font-size="26">usual price <tspan fill="#b03a2e" font-weight="bold">?</tspan></text>`.

## Geometry

- Compute coordinates (with code when available) from the given lengths/angles, scale to fit the 600-wide box, then round to 1 decimal.
- Mark: right angles with a 14-unit square; equal sides with tick marks; parallel lines with arrowheads (`>` chevrons); angles with an arc `path` of radius 30–40 and the label on the angle's bisector, just outside the arc when it does not fit inside; if a line (e.g. a diagonal) splits the marked angle, draw the arc across the whole angle and put the label outside the figure next to the vertex, so it cannot be read as one of the smaller angles (copy the original's placement for the question figure only).
- Circles: `<circle cx cy r fill="none">`; centre labelled `O` with a point. Tangent lines extend 40+ units past the point of contact.
- 3D solids: front edges solid, hidden edges dashed; keep the standard oblique view.
- Bearings: draw a short North arrow (`N`) at each reference point; measure clockwise from North.

Right-angled triangle (AB = 6 cm, BC = 8 cm, right angle at B):

```html
<svg viewBox="0 0 600 420" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Triangle ABC with a right angle at B, AB = 6 cm, BC = 8 cm.">
  <polygon points="140,70 140,340 500,340" fill="none" stroke="#1d2430" stroke-width="2.5"/>
  <polyline points="140,326 154,326 154,340" fill="none" stroke="#1d2430" stroke-width="2"/>
  <g fill="#1d2430"><circle cx="140" cy="70" r="4"/><circle cx="140" cy="340" r="4"/><circle cx="500" cy="340" r="4"/></g>
  <g font-size="26" font-weight="bold" fill="#1d2430" text-anchor="middle">
    <text x="140" y="52">A</text><text x="120" y="370">B</text><text x="520" y="370">C</text>
  </g>
  <g font-size="24" fill="#1d2430" text-anchor="middle">
    <text x="100" y="212">6 cm</text><text x="320" y="378">8 cm</text>
  </g>
</svg>
```

## Coordinate graphs

- Axes with arrowheads (`<polygon>`), labels `x` and `y`, origin `O`; tick marks every unit or every 2/5/10 as fits; tick labels `font-size="22"`.
- Compute curve points with code (≥ 40 points for curves), map maths coordinates to SVG with `X = x0 + sx·x`, `Y = y0 − sy·y`, and draw one `<polyline>` or `<path>` per branch (y = k/x has two branches; never join them across the asymptote).
- Label key points (intercepts, turning point, intersection) with coordinates in plain text, e.g. `(2, −1)`.

## Self-check before building

1. Do the numbers in the diagram match the question exactly (lengths, angles, units, money)?
2. Question figure: reproduce the original (do not add "?" or extra facts). Solution and practice-solution figures: mark the unknown with a red "?" and give nothing else away.
3. For "to scale" figures: does a quick computed check hold (angle sum 180°, Pythagoras, parallel slopes equal)?
4. Do all labels sit inside the viewBox with ≥ 20 units of margin?
