# News crossword engine

A deterministic Python creator learns a mix of headline and article clues from three fixed readers. The included run uses 150 Guardian articles. No model key is needed.

## Run

Use Python 3.12 from the project root. On a fresh checkout, install the two collection dependencies and fetch the articles once. The download requires access to the Guardian.

    python -m pip install -r requirements.txt
    python collect.py

Run all five training days, freeze the learned policy, generate three final puzzles and evaluate the unchanged baseline with one command.

    python engine.py

The engine works offline with the populated cache. It overwrites the JSON files in output. To inspect the supplied results without fetching articles, run these checks directly.

    python -m unittest -v
    python check_puzzle.py output/final-1.json output/final-2.json output/final-3.json

The tests also replay all persona guesses and verify the clue text against its source when the cache is present. The supplied checker is unchanged.

## Inspect the run

- [Improvement log](output/improvement_log.json) records scores, per-entry types, cumulative hits over attempts and the mix before and after each round. A stable mix can hide updated rates.
- [Same-date comparison](output/comparison.json) compares initial and frozen policies. Both use identical placement and player code. Changing the mix can also change which articles and answers fit.
- [Final 1](output/final-1.json), [Final 2](output/final-2.json) and [Final 3](output/final-3.json) include grids, sources and all attempts. The answers are visible in these files.
- [One-page report](Crossword-Report.pdf) covers design, evidence and limitations. The final dates were excluded from learning. A draft review informed the general clue filters, so this is not a blind study.

## Design

1. **Collection.** sources.json pins URLs, titles, section-derived topics, publication dates and text digests. collect.py checks the article metadata and extracts paragraph text. Missing articles or changed titles stop collection. Edited bodies produce warnings and may change results. Full articles stay local. The dates follow the publisher timestamp's date prefix.
2. **Creation.** engine.py extracts single-word fills from short headlines and sentences. A detail fill must be absent from its own headline. grid.py searches across matching letters, allowing translation until the grid is centered. It uses each article once, enforces boundaries and numbers shared starts once. A 5,000-node budget bounds search. Sparse inputs can fail explicitly.
3. **Play.** Each call to player.play receives only masked clues, coordinates, permitted text, a miss limit and a yes/no grader. It rebuilds a word index, compares up to five tokens on either side, filters by confirmed letters and tries the highest-confidence slot first. A unique match with at least two known letters can also be guessed. Ambiguity leads to a blank. There is one attempt per entry, no retries and no state across plays.
4. **Learning.** For each persona and clue type the estimated hit rate is (hits + 0.5) / (attempts + 1). The next mix minimizes the sum across readers of squared differences between expected solves and 5.5. Each type gets at least one entry. Only attempted guesses contribute to the estimates. This simple model ignores dependencies from crossings and stopping early.

For another eight-day run, use a separate checkout and supply eight cache/YYYY-MM-DD.json files. Each is a list of objects with title, body, url, published_date and topic (sports, entertainment or current_affairs). Include enough distinct articles and short sentences in each topic. Sorted dates 1-5 train and 6-8 evaluate. Update the source manifest for provenance tests.
