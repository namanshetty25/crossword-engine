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

1. Open **Creator log**. In round one the readers solved 4, 4 and 6. With that feedback the creator would replace six of the eight clues if given the same choices. It never plays the alternative. The next day it selected four headline clues, up from two. All three readers solved six.
2. Choose **30 Dec**, then **Reader replay** and **Find a rescue**. Before any letters appeared, no reader proposed an answer for 2 Down. Correct answers to 1 Across and 5 Across supplied the pattern `I···E·`. All three readers found ISRAEL. Without shared letters their scores on this grid fell from 6/5/5 to 5/4/4.
3. Inspect [the actual guesses](output/final-3.json), [the supporting passages and visible letters](output/traces/final-3.json) and [the controls](output/comparison.json). The replay displays recorded events. The button for finding a rescue searches all editions and readers.

## What happened

The five training dates were 14–18 December 2026. Only those dates supplied feedback. The default layout seed is 0.

| December 2026 | Sports | Entertainment | Current affairs |
|---|---:|---:|---:|
| [28 December](output/final-1.json) | 5 | 5 | 6 |
| [29 December](output/final-2.json) | 5 | 5 | 6 |
| [30 December](output/final-3.json) | 6 | 5 | 5 |

The starting policy reached the target in 2/9 plays. The learned creator, fixed five-headline rule and learned category counts each reached 9/9. Those three puzzles alone do little to separate the strongest approaches.

### A wider comparison

[The benchmark](output/benchmark.json) covers 19–30 December, ten layout seeds and three readers. Each adaptive method learns independently from its own five training puzzles per seed. The methods share the daily menu of feasible grids and wordings. The last two rows replay the selected puzzles with a single change to the reader. They leave the creator's training untouched.

| Method | Readers in range | Rate | All three in range |
|---|---:|---:|---:|
| Initial balanced mix | 38/360 | 10.6% | 0/120 |
| Random feasible board and wording | 205/360 | 56.9% | 46/120 |
| Fixed five headlines and one detail per topic | 325/360 | 90.3% | 90/120 |
| Learned category counts | 332/360 | 92.2% | 95/120 |
| First model only, no editor or crossing model | 336/360 | 93.3% | 97/120 |
| Without editorial feedback | 334/360 | 92.8% | 97/120 |
| Without crossing model | 336/360 | 93.3% | 97/120 |
| **Two models and editor** | **338/360** | **93.9%** | **100/120** |
| Replay without shared letters | 323/360 | 89.7% | 99/120 |
| Replay without semantic ranking | 339/360 | 94.2% | 101/120 |

**How much to trust this.** The measured lead over the fixed rule was 3.6 percentage points per reader. A paired 95% bootstrap interval from 4,000 resamples of whole dates spans −1.7 to +7.8 points. The all-three measure is a secondary summary with a similarly uncertain lead of 8.3 points (−3.3 to +18.3). Seeds reuse the same stories. There are only 12 distinct evaluation dates.

Earlier development had used 23, 24, 26, 27 and 30 December. The creator and reader were frozen before evaluating the remaining seven dates. On these seven dates the learned method reached 196/210, the fixed rule 195/210 and category counts 197/210. These comparisons support improvement over the starting mix. They leave superiority over strong simple rules unresolved. Semantic ranking also supplied no measured benefit here.

## How the agents work

1. **News and clues.** [Collection](tools/collect.py) checks free accessibility and publication dates on The Indian Express. [Preprocessing](tools/prepare.py) uses spaCy and extraction rules to save candidate answers and supporting text separately from a reading index. The [editor](crossword/editor.py) builds direct, compact, question and indirect alternatives when the source permits. Source spans allow a reviewer to check each clue. Some clues still read like headlines or depend on knowing an abbreviation.
2. **Construction.** [Bounded backtracking](crossword/grid.py) places intersecting entries and rejects conflicting letters, side contacts, repeated sources and simple duplicates. The [planner](crossword/planner.py) varies the headline count, the distribution of article details and clue wording. It filters clues that give away a grid answer. A date with insufficient compatible sources can fail construction.
3. **Fixed reader.** [Each reader](crossword/player.py) starts with all headlines plus an index of the full articles in its section. The referee passes only public clues, cell positions, permitted reading and matching text vectors. The player ranks candidates using term rarity, length normalization, adjacent names and binary MiniLM similarity. It attempts the strongest current guess, leaves uncertain answers blank and receives one correctness bit per attempt. Only confirmed guesses supply letters. Consecutive miss limits are 3, 4 and 6 respectively. The reader never learns between games. It has perfect recall of indexed terms, no outside knowledge and only one attempt per word.
4. **Feedback.** The [creator](crossword/learning.py) fits two regularized logistic models, sharing coefficients across readers because there are only 119 attempts. The first estimates unaided success using each reader's access to a fact, topic, wording, alternative spellings and game state. The second estimates recovery after an unaided miss given confirmed letters and the number of alternatives eliminated. There were 39 such training opportunities and three recoveries. Skipped entries supply no label. A separate editor tracks risky styles from wrong guesses and blanks on accessible facts.
5. **Decision.** For each reader the creator enumerates hit and miss paths in predicted order up to the miss limit. It scores the probability of finishing with five or six, weighting the average at 70% and the weakest reader at 30%. Smaller adjustments consider skipped clues, crossings, wording and editorial risk. The creator only sees actual feedback on selected training puzzles. Final play never updates the models or triggers a retry.

The [training log](output/improvement_log.json) records forecasts before and after each update, coefficient changes and a second selection on the same menu. [Tests](tests/test_learning.py) also hold the news, attempt order and scores constant, switch which clues succeeded, and check that the next puzzle changes. This distinguishes learning from a fixed schedule.

## Optional rebuild and fresh editions

The [main manifest](data/sources.json) covers 230 articles. The [additional manifest](data/audit/sources.json) covers 249 more. Snapshots contain indexed terms, name pairs, source spans and candidate clues. [MiniLM preprocessing](tools/embed.py) stores 384-bit signatures of normalized passages and questions, with the tokenizer and model pinned by revision and digest. Full articles and model weights stay out of the repository.

For a live rebuild, use a fresh Python 3.12 environment and network access. Publisher changes can break digest checks. The offline experiment remains reproducible.

```sh
python -m pip install -r requirements.txt
python -m tools.collect
python -m tools.prepare --out rebuilt
python -m tools.embed rebuilt --out cache/rebuilt-semantic
python engine.py --snapshot rebuilt --semantic cache/rebuilt-semantic --out replay
python -m tools.report
```

**Submission date.** The bundled third puzzle uses 30 December for a 31 December 2026 submission. For a later submission, run the following on the intended submission day in India. The example is for 3 January 2027 and uses 2 January news.

```sh
python -m tools.refresh --submit-on 2027-01-03
```

This preserves the five training days and first two final dates, collects the previous complete day, reruns the experiment, validates the grids, and writes the updated report, play page, inputs and outputs to `dist/2027-01-03/`. Existing exports are protected. The December benchmark remains a separate study. The dated export is local and ignored by Git. To replay it offline from the repository root, use `python engine.py --snapshot dist/2027-01-03/snapshot --semantic dist/2027-01-03/semantic --out replay`.

For optional desktop and mobile browser checks with Node.js and Chrome installed, run `npm install --prefix cache/browser playwright-core --ignore-scripts` followed by `node tests/play.cjs`.
