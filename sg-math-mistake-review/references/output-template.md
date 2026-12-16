# Output template — the review-sheet body

You write only the **body fragment**. `scripts/build_worksheet.py` checks it and wraps it in
`assets/template.html` (page title, Memphis theme, clickable section tabs, KaTeX maths rendering,
footer). The builder adds the tab bar and interaction; do not write `<html>`, `<head>`, `<style>`,
`<script>`, tab markup or event attributes. The existing section order and markup stay the same.

## Section order and rules

| # | Element | Required | What goes in it |
|---|---------|----------|-----------------|
| – | `<header class="sheet-meta">` | yes | 2–3 `<p class="tag">` chips: level (e.g. `Primary 5 · Standard Maths`, `Sec 3 · G3 Maths`, `Sec 4 · G3 A-Math`), strand · topic (`Real-world contexts · Compound interest` for the cross-strand finance/real-world section), and marks or paper type if known. Never the school name or a school-named paper title. |
| – | `<div class="check">` | only when needed | Starts with "⚠ For the adult:"; 1–3 short English sentences on what to check: unreadable parts, an assumption you made, the answer key disagreeing with your verified answer, level unclear, topic no longer in the syllabus. Never hide these. |
| 1 | `<section id="question">` | yes | The question restated in a `<div class="question-box">`, faithful to the photo (fix OCR slips, never change meaning or numbers). Marks as `<span class="marks">[3]</span>`. Diagram in `<figure class="diagram">` if the original has one or the question can't be followed without it. |
| 2 | `<section id="topic">` | yes | Syllabus strand → topic → sub-topic in MOE wording (the arrow format; the header chips use the short `Strand · Topic` format), then one line "Skill tested: …". |
| 3 | `<section id="diagnosis">` | yes | **What went wrong.** If the child's working is visible: quote their answer, point to the exact step, explain the misconception in plain words inside `<div class="oops">` (one `oops` box per separate error). When the child's answer can be put back into the question, do it in the `oops` box ("Test $48: …") so the contradiction shows itself; this convinces a child who thinks they were right. After the boxes, a plain `<p>` saying what the child did well, if anything — only steps visible in their working, never inferred intentions. Diagnose only from what they wrote: no invented reasons, no side-remarks that hint at a different explanation. If not visible: heading text "Common traps" and the 2 most likely mistakes for this question. Kind tone: never "careless", "silly", "lazy". |
| 4 | `<section id="insight">` | yes | `<p class="insight">` — 1–2 sentences: the one idea that unlocks the question. It must be true in general, not only for this question (state the condition if it needs one), and must not contradict the solution. |
| 5 | `<section id="solution">` | yes | Full worked solution in Singapore exam style (see `presentation.md`): model drawing first for primary word problems; `<ol class="working">`, one idea per line; geometry reasons in `<span class="reason">(…)</span>`; finish with `<p class="answer">`. Multi-part questions: an `<h3>(a)</h3>` + working + `<p class="answer">` per part. Word problems end with an answer sentence with units. If the answer key was wrong, end with one calm line saying so. |
| 6 | `<section id="practice">` | yes | Exactly 2 `<article class="practice-q">`, each: `<h3>`, question, marks, diagram if needed, and a `<details><summary>Show solution</summary> … <p class="answer">…</p></details>`. A practice question with parts gets one `<p class="answer">` per part (a "hence state…" follow-up counts as a part). If the original's solution used a model or number line, the practice solutions use one too. |
| 7 | `<section id="parent-note" lang="zh-Hans">` | optional | Chinese note for the parent (see SKILL.md). Never mixed into the child's sections. |

Check box markup (directly under the header, only when needed):

```text
<div class="check"><p>⚠ For the adult: The answer key gives $540. The verified answer is $180; the key seems to take 2/3 of the whole instead of the remainder.</p></div>
```

## Formatting rules

- Maths inline `\( ... \)`, display `\[ ... \]`. **Never `$...$` or `$$`** — `$` is Singapore dollars and stays plain text: `$45`, `$3.50`.
- Money: `$45`, `$3.50`, `$1 200` or `$1200` (follow the source). Units with a space: `15 cm`, `\(24\text{ cm}^2\)`, `3 ℓ` / `3 L` (follow the source), `60 km/h`.
- One idea per working line. Keep `=` chains short on phones (≤ 3 `=` per line); break long ones into lines.
- No tables wider than 4 columns (phones). No images other than inline SVG.
- Plain English for the child's level: P1–P4 short sentences; never use a word a child that age won't know without explaining it.

## Full example (Primary, fraction of a remainder, child's working visible)

The child wrote `1 − 1/4 − 2/3 = 1/12`, `$45 × 12 = $540`.

```html
<header class="sheet-meta">
  <p class="tag">Primary 5–6 · Standard Maths</p>
  <p class="tag">Number &amp; Algebra · Fractions</p>
  <p class="tag">Booklet B · 3 marks</p>
</header>

<section id="question">
  <h2>1. The question</h2>
  <div class="question-box">
    <p>Mrs Tan had some money. She spent \(\frac{1}{4}\) of it on a bag and \(\frac{2}{3}\) of the remainder on a pair of shoes. She had $45 left. How much money did she have at first? <span class="marks">[3]</span></p>
  </div>
</section>

<section id="topic">
  <h2>2. Topic</h2>
  <p>Number and Algebra → Fractions → fraction of a set; fraction of a remainder (word problem).</p>
  <p>Skill tested: knowing <em>which whole</em> each fraction is taken of.</p>
</section>

<section id="diagnosis">
  <h2>3. What went wrong</h2>
  <div class="oops">
    <p>You wrote \(1 - \frac{1}{4} - \frac{2}{3} = \frac{1}{12}\), then $45 × 12 = $540.</p>
    <p>The \(\frac{2}{3}\) is <strong>of the remainder</strong>, not of all her money. So you cannot take \(\frac{2}{3}\) away from the whole. Check: with $540, the bag costs $135, the remainder is $405, the shoes cost $270, and $135 is left — not $45.</p>
  </div>
</section>

<section id="insight">
  <h2>4. Key insight</h2>
  <p class="insight">"Of the remainder" means a new whole. Draw the remainder as equal units first, then split it.</p>
</section>

<section id="solution">
  <h2>5. Worked solution</h2>
  <figure class="diagram">
    <svg viewBox="0 0 600 190" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Model: the whole is 4 units. 1 unit for the bag, 2 units for the shoes, 1 unit of $45 left.">
      <g stroke="#1d2430" stroke-width="2.5">
        <rect x="40" y="62" width="130" height="50" fill="#e6e6e6"/>
        <rect x="170" y="62" width="130" height="50" fill="#dbe9f6"/>
        <rect x="300" y="62" width="130" height="50" fill="#dbe9f6"/>
        <rect x="430" y="62" width="130" height="50" fill="#e9f6ef"/>
        <polyline points="40,50 40,38 560,38 560,50" fill="none"/>
        <polyline points="170,124 170,136 560,136 560,124" fill="none"/>
      </g>
      <g font-size="26" text-anchor="middle" fill="#1d2430">
        <text x="300" y="28" font-weight="bold" fill="#b03a2e">?</text>
        <text x="105" y="95">bag</text>
        <text x="235" y="95">shoes</text>
        <text x="365" y="95">shoes</text>
        <text x="495" y="95" font-weight="bold">$45</text>
        <text x="365" y="166">remainder</text>
      </g>
    </svg>
    <figcaption>Bag = 1 unit. The remainder (3 units) is split into 3 equal parts: 2 for shoes, 1 left.</figcaption>
  </figure>
  <ol class="working">
    <li>Remainder after the bag \(= 1 - \frac{1}{4} = \frac{3}{4}\) of her money → 3 units.</li>
    <li>Shoes \(= \frac{2}{3}\) of 3 units = 2 units. Left = 3 units − 2 units = 1 unit.</li>
    <li>1 unit = $45</li>
    <li>4 units = 4 × $45 = $180</li>
  </ol>
  <p>Check: bag \(\frac{1}{4}\) of $180 = $45, remainder $135, shoes \(\frac{2}{3}\) of $135 = $90, left $135 − $90 = $45 ✓</p>
  <p class="answer">She had $180 at first.</p>
</section>

<section id="practice">
  <h2>6. Try these</h2>

  <article class="practice-q">
    <h3>Practice 1</h3>
    <p>Ravi had some stickers. He gave \(\frac{1}{3}\) of them to his brother and \(\frac{3}{4}\) of the remainder to his friends. He had 40 stickers left. How many stickers did he have at first? <span class="marks">[3]</span></p>
    <details>
      <summary>Show solution</summary>
      <figure class="diagram">
        <svg viewBox="0 0 600 180" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Model: the whole is 6 units. 2 units to his brother, 3 units to friends, 1 unit of 40 left.">
          <g stroke="#1d2430" stroke-width="2.5">
            <rect x="45" y="50" width="85" height="50" fill="#e6e6e6"/>
            <rect x="130" y="50" width="85" height="50" fill="#e6e6e6"/>
            <rect x="215" y="50" width="85" height="50" fill="#dbe9f6"/>
            <rect x="300" y="50" width="85" height="50" fill="#dbe9f6"/>
            <rect x="385" y="50" width="85" height="50" fill="#dbe9f6"/>
            <rect x="470" y="50" width="85" height="50" fill="#e9f6ef"/>
            <polyline points="45,40 45,28 555,28 555,40" fill="none"/>
            <polyline points="45,112 45,124 211,124 211,112" fill="none"/>
            <polyline points="219,112 219,124 466,124 466,112" fill="none"/>
            <polyline points="474,112 474,124 555,124 555,112" fill="none"/>
          </g>
          <g font-size="26" text-anchor="middle" fill="#1d2430">
            <text x="300" y="20" font-weight="bold" fill="#b03a2e">?</text>
            <text x="128" y="154">brother</text>
            <text x="342" y="154">friends</text>
            <text x="514" y="154" font-weight="bold">40</text>
          </g>
        </svg>
      </figure>
      <ol class="working">
        <li>Use 6 units so that both \(\frac{1}{3}\) of the whole and \(\frac{3}{4}\) of the remainder are whole units.</li>
        <li>Brother: \(\frac{1}{3}\) of 6 units = 2 units. Remainder = 4 units.</li>
        <li>Friends: \(\frac{3}{4}\) of 4 units = 3 units. Left = 1 unit.</li>
        <li>1 unit = 40, so 6 units = 6 × 40 = 240</li>
      </ol>
      <p class="answer">He had 240 stickers at first.</p>
    </details>
  </article>

  <article class="practice-q">
    <h3>Practice 2</h3>
    <p>A baker made some buns. She sold \(\frac{2}{5}\) of them in the morning and \(\frac{1}{2}\) of the remainder in the afternoon. She had 54 buns left. How many buns did she sell altogether? <span class="marks">[3]</span></p>
    <details>
      <summary>Show solution</summary>
      <ol class="working">
        <li>Use 10 units. Morning: \(\frac{2}{5}\) of 10 units = 4 units. Remainder = 6 units.</li>
        <li>Afternoon: \(\frac{1}{2}\) of 6 units = 3 units. Left = 3 units.</li>
        <li>3 units = 54, so 1 unit = 54 ÷ 3 = 18</li>
        <li>Sold altogether = 4 units + 3 units = 7 units = 7 × 18 = 126</li>
      </ol>
      <p class="answer">She sold 126 buns altogether.</p>
    </details>
  </article>
</section>

<section id="parent-note" lang="zh-Hans">
  <h2>家长笔记</h2>
  <ul>
    <li>错因：把"剩下的 \(\frac{2}{3}\)"当成"全部的 \(\frac{2}{3}\)"。这是 P5–P6 分数应用题最常见的错误。</li>
    <li>在家怎么练：让孩子先画线段图（model），把"剩下的部分"重新分成相等的份数，再列式。新加坡老师按画图和步骤给分。</li>
    <li>关键词：remainder（剩下的部分），fraction of a set（一个量的几分之几），unit（份）。</li>
  </ul>
</section>
```

## Full example (Secondary, G3 Maths, two parts, no parent note)

The child wrote (a) `BC² = 8² + 11² = 185`, `BC = 13.6 cm`; (b) `½ × 8 × 11 = 44 cm²`.

```html
<header class="sheet-meta">
  <p class="tag">Sec 3 · G3 Maths</p>
  <p class="tag">Geometry &amp; Measurement · Trigonometry</p>
  <p class="tag">4 marks</p>
</header>

<section id="question">
  <h2>1. The question</h2>
  <div class="question-box">
    <p>In triangle ABC, AB = 8 cm, AC = 11 cm and angle BAC = 52°.</p>
    <figure class="diagram">
      <svg viewBox="0 0 600 420" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Triangle ABC with AB = 8 cm, AC = 11 cm and angle A = 52 degrees.">
        <polygon points="80,360 368,360 323.8,47.9" fill="none" stroke="#1d2430" stroke-width="2.5"/>
        <path d="M120,360 A40,40 0 0 0 104.6,328.5" fill="none" stroke="#1d2430" stroke-width="2"/>
        <g fill="#1d2430"><circle cx="80" cy="360" r="4"/><circle cx="368" cy="360" r="4"/><circle cx="323.8" cy="47.9" r="4"/></g>
        <g font-size="26" font-weight="bold" fill="#1d2430" text-anchor="middle">
          <text x="62" y="390">A</text><text x="388" y="390">B</text><text x="324" y="34">C</text>
        </g>
        <g font-size="24" fill="#1d2430" text-anchor="middle">
          <text x="224" y="394">8 cm</text><text x="170" y="196">11 cm</text><text x="146" y="340">52°</text>
        </g>
      </svg>
    </figure>
    <p>(a) Find BC. <span class="marks">[2]</span></p>
    <p>(b) Find the area of triangle ABC. <span class="marks">[2]</span></p>
  </div>
</section>

<section id="topic">
  <h2>2. Topic</h2>
  <p>Geometry and Measurement → Pythagoras' theorem and trigonometry → cosine rule; area = ½ab sin C.</p>
  <p>Skill tested: choosing the right tool when a triangle has no right angle.</p>
</section>

<section id="diagnosis">
  <h2>3. What went wrong</h2>
  <div class="oops">
    <p>(a) You used Pythagoras' theorem: BC² = 8² + 11². Pythagoras only works when the angle between the two sides is 90°. Here angle A is 52°.</p>
  </div>
  <div class="oops">
    <p>(b) ½ × 8 × 11 uses AC as the height, but AC is not perpendicular to AB. You need the height, or the formula ½ab sin C.</p>
  </div>
</section>

<section id="insight">
  <h2>4. Key insight</h2>
  <p class="insight">Two sides and the angle between them (SAS), no right angle: use the cosine rule for the third side and ½ab sin C for the area.</p>
</section>

<section id="solution">
  <h2>5. Worked solution</h2>
  <h3>(a)</h3>
  <ol class="working">
    <li>\(BC^2 = AB^2 + AC^2 - 2(AB)(AC)\cos \angle BAC\) <span class="reason">(cosine rule)</span></li>
    <li>\(BC^2 = 8^2 + 11^2 - 2(8)(11)\cos 52^\circ = 76.643\ldots\)</li>
    <li>\(BC = \sqrt{76.643\ldots} = 8.7546\ldots\)</li>
  </ol>
  <p class="answer">BC = 8.75 cm (3 s.f.)</p>
  <h3>(b)</h3>
  <ol class="working">
    <li>Area \(= \tfrac{1}{2}(AB)(AC)\sin \angle BAC = \tfrac{1}{2}(8)(11)\sin 52^\circ = 34.672\ldots\)</li>
  </ol>
  <p class="answer">Area = 34.7 cm² (3 s.f.)</p>
</section>

<section id="practice">
  <h2>6. Try these</h2>

  <article class="practice-q">
    <h3>Practice 1</h3>
    <p>In triangle PQR, PQ = 9 cm, PR = 13 cm and angle QPR = 47°.</p>
    <p>(a) Find QR. <span class="marks">[2]</span> (b) Find the area of triangle PQR. <span class="marks">[2]</span></p>
    <details>
      <summary>Show solution</summary>
      <p>(a) \(QR^2 = 9^2 + 13^2 - 2(9)(13)\cos 47^\circ = 90.412\ldots\), so \(QR = 9.5085\ldots\) <span class="reason">(cosine rule)</span></p>
      <p class="answer">QR = 9.51 cm (3 s.f.)</p>
      <p>(b) Area \(= \tfrac{1}{2}(9)(13)\sin 47^\circ = 42.784\ldots\)</p>
      <p class="answer">Area = 42.8 cm² (3 s.f.)</p>
    </details>
  </article>

  <article class="practice-q">
    <h3>Practice 2</h3>
    <p>A triangle has sides 7 cm, 10 cm and 12 cm. Find its largest angle. <span class="marks">[3]</span></p>
    <details>
      <summary>Show solution</summary>
      <ol class="working">
        <li>The largest angle is opposite the longest side, 12 cm.</li>
        <li>\(\cos\theta = \dfrac{7^2 + 10^2 - 12^2}{2(7)(10)} = \dfrac{5}{140}\) <span class="reason">(cosine rule)</span></li>
        <li>\(\theta = 87.953\ldots^\circ\)</li>
      </ol>
      <p class="answer">Largest angle = 88.0° (1 d.p.)</p>
    </details>
  </article>
</section>
```
