# The Daily Crossing

A news crossword generator that adjusts difficulty from three simulated readers' attempts. Built by Naman V Shetty.

**Try a puzzle first.** Open [Play.html](Play.html) locally in a browser. Choose a date and click a clue to type. The JSON files contain solutions. [One-page report](docs/Crossword-Report.pdf)

## Repository layout

| Path | Contents |
|---|---|
| [engine.py](engine.py) | Runs training, generates the final puzzles and compares policies |
| [crossword/](crossword/) | Creator, grid builder and simulated players |
| [data/](data/) | Article manifests and offline inputs for the experiment and independent check |
| [output/](output/) | Final puzzles, training rounds, improvement log and comparisons |
| [tools/](tools/) | Collection, preprocessing, audit and preview commands |
| [tests/](tests/) | Experiment and player tests |
| [docs/](docs/) | One-page report |

## Reproduce the experiment

From the extracted folder, run **Python 3.12**. The bundled run needs no packages, credentials, model download or internet access.

    python engine.py

This rebuilds five training puzzles, three final puzzles, their plays, the improvement log and two same-day comparisons in `output/`. Use `python engine.py --out replay` to keep the original outputs intact.

    python check_puzzle.py output/final-1.json output/final-2.json output/final-3.json
    python -m unittest -v
    python -m tools.audit
    python -m tools.build_preview

The checker is the original supplied file. The tests replay all eight puzzles, reconstruct the training state, check reader access and stopping, and exercise crossings and feedback sensitivity. Original-page verification is skipped when the optional full articles are absent. The last two commands reproduce the separate evaluation and the standalone playable page.

## Results

Scores are words solved out of eight on **each** final date, 23, 24 and 30 December 2026.

| Creator | Sports | Entertainment | Current affairs | Plays in target |
|---|---:|---:|---:|---:|
| Initial, two clues per family | 4 | 4 | 4 | 0/9 |
| Fixed, five headlines and three details | 6 | 6 | 6 | 9/9 |
| Learned, four headlines and four details | 6 | 5 | 5 | 9/9 |

The learned policy improved over its starting point and tied the stronger heuristic. The target treats five and six equally. The simulation is good at retrieving answers from visible text. Identical scores across days reflect the sharp difference between visible and unseen details. They do not establish human difficulty or statistical superiority.

- [Round-by-round decisions](output/improvement_log.json) include the observed attempts, predictions under the updated rates and next plan. The full guess histories are in the [training rounds](output/training/).
- [Same-day comparisons](output/comparison.json) use identical preprocessing, placement and players across policies. A different mix can also change the selected articles, clues and crossings.
- [Final 1](output/final-1.json), [Final 2](output/final-2.json), [Final 3](output/final-3.json) contain source URLs, grids and complete plays.
- [Independent check](output/audit.json) covers 48 more articles from 26 and 27 December. It reconstructs the model from the five training plays and never updates on the extra dates.

The main experiment uses 232 articles from The Indian Express. Only 14–18 December update the creator. A first evaluation was followed by a general editorial review of the extraction rules. In particular a publisher typo survived the checker, and a film title was tagged as a location. I tightened the filters and ran the whole experiment again. The initial and learned scores were unchanged. The three final dates are held out of training, but they are not blind to editorial development. The two independent dates were processed only after those changes. No individual puzzle, answer or guess was hand-edited.

## How it works

1. **Article processing.** `tools/collect.py` reads public articles marked accessible for free and checks the publisher's local datePublished field. Section paths determine topics. Sports and entertainment have their own sections. Business, technology, international news and political reporting go to current affairs. `data/sources.json` records the URLs and hashes of normalized titles and bodies.
2. **Two views of the news.** `tools/prepare.py` applies a small English spaCy pipeline and deterministic rules to extract candidate clues with supporting spans. It also independently indexes every headline and full article using `crossword.player.reading`. Each snapshot file is gzip-compressed JSON of these two views. It contains no selected grid, player results or learned parameters. The player receives term sets and adjacent name pairs from permitted text only. It gets no candidate list, evidence, source mapping or filled grid.
3. **Grid.** `crossword/grid.py` tries up to 14 starting choices with 75 search nodes per start. It compares up to six layouts, rewarding crossings, topic coverage and clue variety. Each new word crosses an existing word. Illegal side contacts, repeated sources, answer giveaways and simple singular/plural pairs are rejected. If a mix is infeasible the creator tries the next ranked mix before anyone plays. A shortage of usable news can still prevent construction.
4. **Player.** Every play builds a fresh index. Inverse document frequency weights shared terms. Name pairs, abbreviations and confirmed letters help resolve ambiguity. The next slot is chosen by confidence and the gap between competing guesses. Weak matches produce an empty guess. The only feedback during play is a yes/no response to a single attempt per word. The three consecutive-miss limits are 3, 4 and 6.
5. **Learning.** `crossword/creator.py` tracks correct guesses and attempts by persona and clue family. The four families are headline, sports detail, entertainment detail and current affairs detail. A Beta(0.5, 0.5) prior gives an estimated rate of (hits + 0.5) / (attempts + 1). Unattempted entries contribute nothing. The creator enumerates all 35 positive integer mixes totaling eight, minimizing the sum across personas of squared deviations from 5.5 expected solves. The estimate ignores crossing dependencies and early stopping. All final grids are built before any final plays and there is no retry based on results.

## Optional live rebuild or new dates

Use a fresh Python 3.12 virtual environment with network access. Only collection and preprocessing need the dependencies below.

    python -m pip install -r requirements.txt
    python -m tools.collect
    python -m tools.prepare --out rebuilt
    python engine.py --snapshot rebuilt --out replay

The publisher can edit or remove articles. Pinned collection fails on a digest mismatch to keep the original experiment reproducible. The compact snapshot stays usable offline. Full source pages and the local article cache are excluded from the repository.

To try eight different dates, use new folders and replace the example dates below. The first five dates in chronological order train the creator. The final three are evaluated with the frozen state. The collector writes the new sources.json inside the specified raw directory.

    python -m tools.collect --root cache/new 2026-12-14 2026-12-15 2026-12-16 2026-12-17 2026-12-18 2026-12-23 2026-12-24 2026-12-30
    python -m tools.prepare --root cache/new --out new-snapshot
    python engine.py --snapshot new-snapshot --out new-results
