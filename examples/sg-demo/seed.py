#!/usr/bin/env python3
"""Build the synthetic Singapore mistake-book demo used by the README screenshots.

    python3 examples/sg-demo/seed.py --db examples/sg-demo/demo.db

All content is fictional. It creates five student profiles, thirteen mistakes
spread over the last 14 days, review states, and one mock-model generated paper.
"""

import argparse
import datetime as _dt
import json
import sqlite3
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "sg-math-mistake-review" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import mistake_store as store  # noqa: E402


ENTRIES = [
    ("Demo P6", "Fraction of a remainder: choosing the right whole",
     "bodies/fraction-remainder.html", "needs_practice", 12),
    ("Demo P6", "Successive percentage: 20% off then 10% off",
     "bodies/successive-percentage.html", "needs_practice", 11),
    ("Demo P6", "Circle area: radius not diameter",
     "bodies/circle-area.html", "got_it", 12),
    ("Demo Sec 2", "Expanding (x + 4)²: don't lose the middle term",
     "bodies/algebra-expansion.html", None, 9),
    ("Demo Sec 2", "Pythagoras' theorem: finding a shorter side",
     "bodies/pythagoras.html", "needs_practice", 9),
    ("Demo Sec 3", "Cosine rule and triangle area",
     "bodies/cosine-rule.html", None, 7),
    ("Demo Sec 3", "Factorising x² - 5x - 6 = 0",
     "bodies/quadratic-factorisation.html", "needs_practice", 5),
    ("Demo Sec 4 A-Math", "Chain rule: differentiating (2x + 1)³",
     "bodies/chain-rule.html", "needs_practice", 4),
    ("Demo P5", "Rate: pages printed in one minute",
     "bodies/rate-pages.html", "needs_practice", 3),
    ("Demo P5", "Area of a triangle: half base times height",
     "bodies/triangle-area.html", "got_it", 2),
    ("Demo P6", "Average: finding the missing number",
     "bodies/average-missing-number.html", None, 2),
    ("Demo Sec 2", "Linear equations: expanding a bracket first",
     "bodies/linear-equation-bracket.html", None, 1),
    ("Demo Sec 4 A-Math", "Logarithms: solving a logarithmic equation",
     "bodies/logarithm-equation.html", "needs_practice", 0),
]

PAPER_FOCUS = [
    {
        "skill": "knowing which whole each fraction is taken of.",
        "topic": "Fractions",
        "needs_practice": 1,
        "unreviewed": 0,
        "total": 1,
    },
    {
        "skill": "taking a second percentage of the new price, not the usual price.",
        "topic": "Percentage",
        "needs_practice": 1,
        "unreviewed": 0,
        "total": 1,
    },
]


def main(argv=None):
    parser = argparse.ArgumentParser(description="Create the synthetic SG mistake-book demo.")
    parser.add_argument("--db", default=str(Path(__file__).resolve().parent / "demo.db"),
                        help="SQLite file to write (default: examples/sg-demo/demo.db)")
    parser.add_argument("--force", action="store_true", help="Overwrite an existing demo database")
    args = parser.parse_args(argv)

    base = Path(__file__).resolve().parent
    db = Path(args.db).expanduser().resolve()
    if db.exists() and not args.force:
        print("%s already exists; pass --force to rebuild it." % db, file=sys.stderr)
        return 1
    if db.exists():
        db.unlink()

    mistake_ids = {}
    for index, (student, title, relative, result, days_ago) in enumerate(ENTRIES, 1):
        body = (base / relative).read_text(encoding="utf-8")
        mistake_id = store.save_worksheet(title, body, student=student, db_path=db)
        mistake_ids[title] = (mistake_id, result, days_ago)
        if result:
            store.record_review(mistake_id, result, db_path=db)
        print("#%d  %-16s %s" % (index, student, title))

    local_now = _dt.datetime.now().astimezone()
    with sqlite3.connect(str(db)) as conn:
        for mistake_id, result, days_ago in mistake_ids.values():
            created_at = local_now - _dt.timedelta(days=days_ago)
            conn.execute(
                "UPDATE mistakes SET created_at = ? WHERE id = ?",
                (created_at.astimezone(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), mistake_id),
            )
            if result:
                reviewed_at = local_now - _dt.timedelta(days=max(days_ago - 1, 0))
                conn.execute(
                    "UPDATE reviews SET created_at = ? WHERE mistake_id = ?",
                    (reviewed_at.astimezone(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), mistake_id),
                )
        conn.commit()

    paper = json.loads((base / "mock-paper.json").read_text(encoding="utf-8"))
    paper.update({
        "focus": PAPER_FOCUS,
        "level": "Primary 6",
        "track": "Standard Maths",
        "duration_minutes": 30,
        "total_marks": 20,
        "model": "demo-mock-model",
    })
    p6_ids = [
        mistake_ids[title][0]
        for student, title, _, _, _ in ENTRIES
        if student == "Demo P6"
    ]
    paper_id = store.save_paper("Demo P6", paper, source_mistake_ids=p6_ids, db_path=db)
    print("\nCreated: %s" % db)
    print("Mock paper: #%d (%s)" % (paper_id, paper["title"]))
    print("\nOpen the dashboard with:")
    print("  python3 %s --db %s --open"
          % (ROOT / "sg-math-mistake-review" / "scripts" / "study_app.py", db))
    print("The mock paper is at /paper/%d; configure a real model in the 考卷 tab." % paper_id)
    return 0


if __name__ == "__main__":
    sys.exit(main())
