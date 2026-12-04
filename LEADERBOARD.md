# Leaderboard

CloseBench has two tracks, and both use the same scorer and the same answer keys.

- **Engine track.** A program runs over every company-month with `python -m closebench run --engine ...`. It reads the client's files and writes `findings.json` for each month. The oracle and the baseline below are engines.
- **Agent track.** A model works as a "desk" on staged task folders, one company-month per folder, and writes `output/findings.json`. `python -m closebench agent score` scores the batch. RUN_A_MODEL.md has the exact steps.

The headline is the mean of the four set scores, out of 100. A run that skips a set gets no headline.

## Official rows and dev rows

A row is **official** only when the evaluator ran it on the `test` split of an evaluation round, it covers all four sets and it passed the leak check before any desk started. The round's nonce salts every test company. Only its commitment is public while the round runs, and the nonce is revealed after every output is frozen, so nobody can generate or study the test data before or during the round (docs/SPLITS.md).

**Dev** rows are for practice and reference. The dev answer key is public, and a model with repo or internet access could regenerate it, so a dev score says little about a model. **Preview** rows (the fixed public nonce `public-preview`) aren't official either.

An agent batch stages one month per company by default (72 tasks on the full dev split). Rows that ran a sample (`--tasks-per-set N`) are noisier. Compare rows only when they share the split, the nonce, the task count and the sample seed.

## Results

| Entry | Track | Headline | Set 1 | Set 2 | Set 3 | Set 4 | Split | Nonce | Tasks | Date | Version | Harness | Notes |
|---|---|---:|---:|---:|---:|---:|---|---|---:|---|---|---|---|
| Answer-key oracle (upper bound) | engine | 100.00 | 100.00 | 100.00 | 100.00 | 100.00 | dev (not official) | none | 216 | 2026-12-04 | 0.1.0 | `python -m closebench bench` | Reads the answer key. Shows the scorer and data agree. |
| Reference baseline | engine | 22.04 | 31.09 | 25.00 | 20.45 | 11.60 | dev (not official) | none | 216 | 2026-12-04 | 0.1.0 | `python -m closebench bench`, closebench/baselines/baseline.py | One naive engine per set. Precision 100% on every set. |
| Closed-weights model | agent | not run yet | | | | | | | | | | | |
| Open-weights model | agent | not run yet | | | | | | | | | | | |

Tasks are scored company-months. The full dev split has 72 companies and 216 scored company-months. The engine track scores all 216; an agent batch scores one month per company unless every desk is sandboxed on its own.

The baseline's components on dev, for reference:

| Set | Score | Detection F1 | Board recall | Exact balances | Questions | Trust grade | Recall |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 31.09 | 34.0% | 56.8% (25/44) | 6.7% (4/60) | n/a | n/a | 20.5% (91/444) |
| 2 | 25.00 | 50.0% | 0.0% (0/60) | 0.0% | n/a | n/a | 33.3% (153/459) |
| 3 | 20.45 | 21.1% | 0.0% (0/57) | 0.0% | 66.7% (120/180 asked, 0 wasted, 0 guesses) | n/a | 11.8% (46/390) |
| 4 | 11.60 | 26.0% | 0.0% (0/84) | 0.0% (0/30) | 0.0% (0/144) | 16.7% (6/36) | 14.9% (36/241) |

An empty submission scores 0.

## Adding a row

Follow RUN_A_MODEL.md, then add one row with the entry name, track, headline, the four set scores, split, commitment and revealed nonce, tasks run, date, CloseBench version, harness and notes. Put the effort setting, the per-desk time limit and the number of missing outputs in the notes. CONTRIBUTING.md explains how to submit it.
