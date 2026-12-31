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
    label(38, 752, "What can two letters change?", 30, True, ink, "Times")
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
    label(53, 689, "30 DEC    /    STUDY    /    2 DOWN", 8, True, teal)
    label(53, 661, "I _ _ _ E _", 17, True)
    for y, t in zip(
        [689, 673, 657],
        [
            "No reader had a first guess for ISRAEL. Once 1 Across and",
            "5 Across supplied I and E, each solved it. Without shared letters,",
            "their scores fell from 6/5/5 to 5/4/4 on the same grid.",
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
        f"I used {log[-1]['after']['observations']} attempts from five puzzles to fit two regularized logistic models. The first predicts a correct guess before crossings. Its strongest positive signal was whether the answer appeared in the reader's permitted news. The second estimates whether confirmed letters can rescue a miss, using the fraction revealed and the number of rival spellings eliminated. Just 3 of 39 opportunities turned into rescues. Regularization keeps this small sample from driving extreme predictions. Skipped clues get no label.",
    )
    section(
        "How play changed the next puzzle",
        "The first puzzle used two headline clues. The readers solved 4, 4 and 6 words. After learning from those attempts, the creator would replace six clues if offered the same choices again. It used four headline clues on day two, when all three readers solved six. An editor also tracks wrong guesses and blanks on accessible facts, so it can favor clearer wording without treating every unfamiliar fact as a writing problem.",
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
        ("Fixed five-headline rule", "fixed"),
        ("Learned category counts", "bucket"),
        ("Two models and editor", "learned"),
        ("Same puzzles, no shared letters", "no_letters"),
        ("Same puzzles, no semantic ranking", "lexical"),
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
        f"The final puzzles reached the target in {hits('learned')}/9 plays. The fixed rule reached it in {hits('fixed')}/9. Across the December study the gain was {100 * delta:.1f} percentage points per reader. The paired 95% bootstrap interval by date was {100 * low:+.1f} to {100 * high:+.1f} points, so the lead is uncertain. Removing MiniLM added one in-range play. I'd keep the simpler reader as a baseline and ask human solvers which clues they found fair.",
    )
    section(
        "Limits",
        "The reader searches an index of headlines and its own section's articles. It has perfect recall of indexed terms, no outside knowledge and one attempt per entry. The seeds reuse news days. All 12 dates were excluded from learning, but five had been used in earlier development. The small sample limits claims about readers and unseen topics.",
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
