# The Daily Crossing

A news crossword creator that learns from three simulated readers. Each puzzle has eight connected words on a 9×9 grid. The aim is for **each reader to solve five or six**. Built by Naman V Shetty.

**[Play online](https://namanshetty25.github.io/crossword-engine/)** · [Offline page](Play.html) · [One-page report](docs/Crossword-Report.pdf) · [Improvement log](output/improvement_log.json) · [Benchmark](output/audit.json)

## Run it

Extract the repository and run this from its root using Python 3.12. The default experiment needs no network access, API keys or third-party packages.

```sh
python engine.py
```

This starts the creator from scratch, runs five training rounds, plans all three final grids before any final play, then plays and validates them. The supplied [checker](check_puzzle.py) runs inside the referee. Use `python engine.py --out replay` for a separate output directory.

```sh
python check_puzzle.py output/final-1.json output/final-2.json output/final-3.json
python -m unittest -v
python -m tools.build_preview
python -m tools.audit --seeds 10 --workers 3
```

The last command runs the longer benchmark separately. The tests can run from the bundled files. One extra verification of the raw articles runs when the original downloads are present.

## A two-minute walkthrough

Open **Play.html** locally in a browser. The page works offline and contains spoilers behind the replay and source controls.

1. Open **Creator log**. After the first day’s scores of 4, 5 and 5, the creator would change five clues on the same menu. The next day it used five headline clues, up from three. Scores rose to 6, 5 and 7. Seven overshoots the target, so improvement here is uneven.
2. Choose **28 Dec**, then **Reader replay** and **Find a rescue**. The current affairs reader initially had no guess for 3 Down. The S in SEN gave it the pattern `···S···` and it submitted HEGSETH. With shared letters disabled it solved five words instead of six.
3. Compare [submitted guesses](output/final-1.json), [replay details](output/traces/final-1.json) and [the controls](output/comparison.json). Only the guesses enter the learning step. The replay includes the reader’s provisional guess for illustration. The creator never receives this diagnostic.

## What happened

The five training dates were 14–18 December 2026. Only those dates supplied feedback. The default layout seed is 0.

| December 2026 | Sports | Entertainment | Current affairs |
|---|---:|---:|---:|
| [28 December](output/final-1.json) | 5 | 5 | 6 |
| [29 December](output/final-2.json) | 6 | 5 | 5 |
| [30 December](output/final-3.json) | 5 | 5 | 6 |

The starting policy reached the target in 2/9 plays. The learned creator, fixed five-headline rule and learned category counts each reached 9/9. Those three puzzles alone do little to separate the strongest approaches.

### A wider comparison

[The benchmark](output/benchmark.json) covers 19–30 December, ten layout seeds and three readers. Each adaptive method learns independently from its own five training puzzles per seed. The methods share the daily menu of feasible grids and wordings. The last row replays the selected puzzles with shared letters disabled. It leaves the creator's training untouched.

| Method | Readers in range | Rate | All three in range |
|---|---:|---:|---:|
| Nearest feasible balanced mix | 113/360 | 31.4% | 11/120 |
| Random feasible board and wording | 164/360 | 45.6% | 32/120 |
| Five headlines when feasible | 264/360 | 73.3% | 61/120 |
| Learned category counts | 295/360 | 81.9% | 72/120 |
| Without editor or crossing features | 290/360 | 80.6% | 73/120 |
| Without editorial feedback | 296/360 | 82.2% | 75/120 |
| Without crossing features | 294/360 | 81.7% | 75/120 |
| **Learned model and editor** | **296/360** | **82.2%** | **75/120** |
| Replay without shared letters | 302/360 | 83.9% | 81/120 |

**What the comparison supports.** The measured lead over the fixed rule was 8.9 percentage points per reader. The paired 95% bootstrap interval from 4,000 resamples of whole dates was +2.2 to +16.4 points. The lead over learned category counts was just one play (interval −4.7 to +5.6 points). Removing editorial feedback tied the full system. Sharing letters can push a reader past six, so a useful crossing can lower the target score.

**Scope.** Seeds reuse the same 12 news dates. All were excluded from fitting, and examples were reviewed during development. These results are exploratory. The fixed rule requests five headlines and one article detail per topic. Of 120 grids, 100 matched exactly, 10 redistributed the three details and 10 needed six headlines because the editor left too few usable facts. Every actual mix is recorded in the benchmark.

**Simplification.** In the earlier [MiniLM experiment](https://github.com/namanshetty25/crossword-engine/blob/f8c7eef/output/audit.json), lexical replay reached 339/360 versus 338/360 with MiniLM. I removed the embedding step. The new benchmark also changes the clue pool and feedback model, so its lower rate cannot be attributed to any one change. Human testing is still needed to measure enjoyment.

## How the agents work

1. **News and clues.** [Collection](tools/collect.py) checks free accessibility and publication dates on The Indian Express. [Preprocessing](tools/prepare.py) uses spaCy and extraction rules to save candidate answers and supporting text separately from a reading index. The [editor](crossword/editor.py) builds direct, compact, question and indirect alternatives when the source permits. Source spans allow a reviewer to check each clue. Acronym-letter clues and standalone role fragments are excluded. Rules shorten clauses and can restore a named event from the source headline. Some clues still rely heavily on names or headline phrasing.
2. **Construction.** [Bounded backtracking](crossword/grid.py) places intersecting entries and rejects conflicting letters, side contacts, repeated sources and simple duplicates. The [planner](crossword/planner.py) varies the headline count, the distribution of article details and clue wording. It filters clues that give away a grid answer. A date with insufficient compatible sources can fail construction.
3. **Fixed reader.** [Each reader](crossword/player.py) starts with all headlines plus an index of the full articles in its section. The referee passes only public clues, cell positions, and permitted reading. The player ranks candidates using term rarity, length normalization, and adjacent names. It attempts the strongest current guess, leaves uncertain answers blank and receives one correctness bit per attempt. Only confirmed guesses supply letters. Consecutive miss limits are 3, 4 and 6 respectively. The reader never learns between games. It has perfect recall of indexed terms, no outside knowledge and only one attempt per word.
4. **Feedback.** The [creator](crossword/learning.py) fits one regularized logistic model with 18 features shared across readers. For each public attempt, it compares the submitted guess with its own grid, reconstructs the miss streak and derives all confirmed letters from earlier correct submissions. The model uses the reader’s access to a fact, wording, alternative spellings, fraction revealed, and how many spellings the crossings eliminate. Skipped entries supply no label. The editor tracks wrong answers and blanks on accessible facts. The tests reconstruct every training update from puzzle files without giving the creator any trace data.
5. **Decision.** For each reader the creator enumerates hit and miss paths in predicted order up to the miss limit. It scores the probability of finishing with five or six, weighting the average at 70% and the weakest reader at 30%. Smaller adjustments consider skipped clues, crossings, wording and editorial risk. The creator only sees actual feedback on selected training puzzles. Final play never updates the models or triggers a retry.

The [training log](output/improvement_log.json) records forecasts before and after each update, coefficient changes and a second selection on the same menu. [Tests](tests/test_learning.py) also hold the news, attempt order and scores constant, switch which clues succeeded, and check that future puzzle choices change. This distinguishes learning from a fixed schedule.

## Optional rebuild and fresh editions

The [main manifest](data/sources.json) covers 230 articles. The [additional manifest](data/audit/sources.json) covers 249 more. Snapshots contain indexed terms, name pairs, source spans and candidate clues. Raw articles stay out of the repository. The reader runs entirely on the bundled lexical indexes.

For a live rebuild, use a fresh Python 3.12 environment and network access. Publisher changes can break digest checks. The offline experiment remains reproducible.

```sh
python -m pip install -r requirements.txt
python -m tools.collect
python -m tools.prepare --out rebuilt
python engine.py --snapshot rebuilt --out replay
python -m tools.report
```

**Submission date.** The bundled third puzzle uses 30 December for a 31 December 2026 submission. For a later submission, run the following on the intended submission day in India. The example is for 3 January 2027 and uses 2 January news.

```sh
python -m tools.refresh --submit-on 2027-01-03
```

This preserves the five training days and first two final dates, collects the previous complete day, reruns the experiment, validates the grids, and writes the updated report, play page, inputs and outputs to `dist/2027-01-03/`. Existing exports are protected. The December benchmark remains a separate study. The dated export is local and ignored by Git. To replay it offline from the repository root, use `python engine.py --snapshot dist/2027-01-03/snapshot --out replay`.

For optional desktop and mobile browser checks with Node.js and Chrome installed, run `npm install --prefix cache/browser playwright-core --ignore-scripts` followed by `node tests/play.cjs`.
