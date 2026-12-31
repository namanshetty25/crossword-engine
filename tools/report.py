"""Optional one-page methods and results note for the bundled experiment."""

import json
from pathlib import Path

from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen.canvas import Canvas


def build(path, results=Path("output")):
    report = json.loads(Path("output/audit.json").read_bytes())
    final = json.loads((results / "comparison.json").read_bytes())
    log = json.loads((results / "improvement_log.json").read_bytes())
    c = Canvas(str(path), pagesize=(595, 842), invariant=1)
    c.setTitle("The Daily Crossing | Learning from the letters a reader earns")
    c.setAuthor("Naman V Shetty")
    ink, teal, muted = "#132f30", "#006453", "#395556"

    def label(x, y, text, size=10, bold=False, color=ink, font="Helvetica"):
        c.setFont(font + ("-Bold" if bold else ""), size)
        c.setFillColor(color)
        c.drawString(x, y, text)

    def rule(y):
        c.setStrokeColor("#93ada6")
        c.line(39, y, 556, y)

    label(39, 803, "THE DAILY CROSSING    /    DUBDUB", 9, True, teal)
    label(436, 803, "NAMAN V SHETTY", 9, True, teal)
    rule(792)
    label(38, 752, "What can one letter change?", 30, True, ink, "Times")
    label(
        40,
        730,
        "Five training days  /  9 x 9 grid  /  Eight news clues  /  Three readers aiming for five or six",
        10,
        False,
        muted,
    )
    c.setFillColor("#e2f1eb")
    c.roundRect(39, 639, 517, 73, 7, fill=1, stroke=0)
    label(53, 689, "28 DEC    /    STUDY    /    3 DOWN", 8, True, teal)
    label(53, 661, "_ _ _ S _ _ _", 17, True)
    for y, t in zip(
        [689, 673, 657],
        [
            "The current affairs reader had no guess for 3 Down until",
            "5 Across supplied an S. That narrowed the field to HEGSETH.",
            "Without shared letters the reader scored five instead of six.",
        ],
    ):
        label(206, y, t, 10.5)
    y = 611

    def section(title, body):
        nonlocal y
        label(39, y, title, 14, True, ink, "Times")
        y -= 17
        for line in simpleSplit(body, "Helvetica", 10.4, 513):
            label(39, y, line, 10.4)
            y -= 13.7
        y -= 9

    section(
        "What the creator learned",
        f"I fit one regularized logistic model to {log[-1]['after']['observations']} attempts over five days. The only player feedback is the sequence of submitted guesses. I check each guess against the grid, reconstruct the miss streak and count which letters earlier correct guesses supplied. I also measure how many competing spellings those letters eliminate. Unplayed entries receive no label. The strongest positive weight was whether the fact appeared in news available to that reader.",
    )
    section(
        "How play changed the next puzzle",
        "The first puzzle used three headline clues. The readers solved 4, 5 and 5. Given the same choices after training on those guesses, the creator would replace five clues. On day two it chose five headline clues and the scores rose to 6, 5 and 7. Seven is too easy. By the last two training days all readers were in range. An editor tracks wrong guesses and avoidable blanks by style. It rejects acronym expansions and bare job titles and trims secondary clauses.",
    )
    section(
        "Why plan a whole game?",
        "I rejected optimizing only the average. Scores of three and eight average 5.5 yet both miss the target. I enumerate hit and miss paths in estimated confidence order, stopping at each reader's miss limit. I reward both the average and the lowest chance of reaching five or six. Backtracking enforces valid crossings. I chose source-based wording rules over free generation so every clue can be traced to a passage.",
    )
    label(
        39,
        y,
        "What changed across 12 dates and 10 layout seeds?",
        14,
        True,
        ink,
        "Times",
    )
    y -= 17
    for x, t in [
        (39, "Creator or replay"),
        (285, "In range"),
        (365, "Rate"),
        (436, "All three in range"),
    ]:
        label(x, y, t, 9, True, teal)
    y -= 7
    rule(y)
    for name, k in [
        ("Initial mix", "initial"),
        ("Five headlines when feasible", "fixed"),
        ("Learned category counts", "bucket"),
        ("Learned model and editor", "learned"),
        ("Same puzzles, no shared letters", "no_letters"),
        ("Without editorial feedback", "no_editor"),
    ]:
        r = report["policies"][k]
        y -= 14
        for x, t in [
            (39, name),
            (285, f"{r['in_range']}/{r['total']}"),
            (365, f"{r['rate']:.1%}"),
            (436, f"{r['all_three_in_range']}/{r['puzzles']}"),
        ]:
            label(x, y, t, 10, k == "learned")
    y -= 7
    rule(y)
    y -= 19

    def hits(arm):
        return sum(5 <= n <= 6 for day in final for n in day[arm].values())

    delta, low, high = report["policies"]["fixed"][
        "learned_minus_arm_and_95pct_interval"
    ]
    section(
        "What I would keep and what I would test next",
        f"The final puzzles reached the target in {hits('learned')}/9 plays. The fixed rule reached it in {hits('fixed')}/9. Across the December study the gain was {100 * delta:.1f} percentage points per reader. The paired 95% bootstrap interval by date was {100 * low:+.1f} to {100 * high:+.1f} points, with only one extra in-range play over learned category counts. I dropped MiniLM after an earlier comparison favored lexical retrieval by one play. I would next ask human solvers which clues felt fair.",
    )
    section(
        "Limits",
        "The reader searches an index of headlines and its own section's articles. It has perfect recall of indexed terms, no outside knowledge and one attempt per entry. The seeds reuse news days. All 12 dates were excluded from fitting. I reviewed examples during development, so this is an exploratory benchmark. The small sample limits claims about readers and unseen topics.",
    )
    if y < 27:
        raise ValueError(f"Report needs more space ({y})")
    rule(32)
    label(
        39,
        18,
        "News from The Indian Express. Final editions on "
        + ", ".join(r["date"] for r in final)
        + ".",
        8,
        False,
        muted,
    )
    c.showPage()
    c.save()


if __name__ == "__main__":
    build(Path("docs/Crossword-Report.pdf"))
