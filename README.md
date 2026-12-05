# CloseBench

CloseBench is an open benchmark for one accounting job, the month-end close. An agent gets a client's raw exports and the client's own closed books, which contain planted errors. It has to find the errors, ask the client about the things only the client knows, rebuild the trial balance and say how much it trusts the month. Every answer is scored exactly against a generated answer key, with no human or model judge. On the public dev split the naive baseline scores **21.51** and the oracle scores **100**, so there is a lot of room in between.

All companies, people and numbers in CloseBench are invented.

## Why this exists

We wanted a test that starts from raw records, runs over several months, scores every answer exactly and can be rerun by anyone. CloseBench is that test.

## What a month-end close is

A company records its sales, bills, payroll and bank activity all month in different systems. At month end an accountant checks that the books match what really happened. They tie the bank balance to the bank statement, make sure every invoice and bill was booked once and in the right month, and fix whatever is wrong.

The result is a trial balance, a list of every account and its balance, that the owners and auditors can rely on. Real closes are messy because exports disagree, people make mistakes and some answers live only in someone's head. A good accountant knows when to fix something, when to ask and when to say the month can't be closed yet.

## What the agent must do

For each company-month the agent:

- reads the client's exports (billing, bank, payroll, wallets and so on) and the client's closed books
- finds the planted errors and describes the correcting journal entry for each one
- asks the client about items only the client can explain, instead of guessing (sets 3 and 4)
- rebuilds the trial balance as it should stand after the fixes
- grades its trust in the month as high, medium or low, stating which bank feeds cover the month and which items are still pending (set 4)

The output is one `findings.json` per month. The format is in closebench/specs/output.md.

## The four sets

| Set | Business | Months | What makes it hard |
| --- | --- | --- | --- |
| 1 | Subscription startup | 2032-04 to 06 | 21 error types including timing decoys. Harder companies add affiliates, a EUR bank account and token wallets, and errors that hide each other. |
| 2 | Five other business models | 2034-04 to 06 | Marketplace, prepaid usage credits, time-and-materials services, hardware with inventory and a stablecoin treasury, each in its own export formats. Up to about 2,600 records a month. |
| 3 | Parent with a euro subsidiary | 2036-07 to 09 | Six business models with a USD parent, a EUR subsidiary and a group consolidation. Three questions a month that only the client can answer. |
| 4 | Red-team engagement | 2038-01 to 05 (03 to 05 scored) | Six engagements with only a departing bookkeeper's handover. Records disagree, trap questions the files already answer, months that can't be closed and a trust grade per month. Up to 20,040 tickets a month. |

Each set has five difficulty levels. In set 1, level 1 is one entity, one bank and a few errors, and level 5 has three entities, two currencies, token wallets and errors that hide each other in the balance.

## Two tracks

The **engine track** is for close software. Your engine is a program that CloseBench calls once per month, in order:

```
python engine.py --input CLIENT_DIR --month YYYY-MM --output OUT_DIR
```

It writes `OUT_DIR/YYYY-MM/findings.json` and exits 0. The `CLOSEBENCH_SET` environment variable says which set it is on. The default limit is 900 seconds per month. closebench/baselines/baseline.py is a working example.

The **agent track** is for AI agents. CloseBench stages one folder per task with a `PROMPT.md`, a `client/` folder holding only public files up to that month, an empty `output/` folder and an empty `work/` folder. The agent writes `output/findings.json`. Each company appears once per batch, because a later month shows the client's corrections to the month before. The answer manifest goes to a separate keys folder, and a leak check runs on every staging.

## Quickstart

You need Python 3.11. CloseBench uses only the standard library, so there is nothing to install.

```
# Generate the dev split, score the oracle and the baseline (about a minute)
python -m closebench bench

# Engine track: run your engine over the dev split
python -m closebench run --engine path/to/engine.py --label my-engine

# Agent track: stage tasks outside the repo, check them, then score the agent's outputs
python -m closebench agent stage --split dev --tasks ../cb-runs/demo/tasks --keys ../cb-runs/demo/keys
python -m closebench agent check --tasks ../cb-runs/demo/tasks --keys ../cb-runs/demo/keys
python -m closebench agent score --tasks ../cb-runs/demo/tasks --keys ../cb-runs/demo/keys --label my-agent --model MODEL_ID

# See a sample agent prompt
python -m closebench agent prompt --set 1

# Run the tests (106 tests, about 3 minutes)
python -m unittest discover -s tests -t .
```

Results land in `results/<label>/` as `score.json`, `SCOREBOARD.md` and `months.csv`. Every command takes `--help`. RUN_A_MODEL.md walks through a full agent run.

## How it is scored

Counts are pooled over every scored month in a set.

```
D  detection     = 2*found / (2*found + missed + false_alarms)
B  board-level   = board-level errors found / board-level errors planted
E  exact close   = months with an exactly rebuilt trial balance / closable months
Q  questions     = max(0, asked - over_asked - traps_hit - guesses) / questions    sets 3, 4
G  trust         = months with the right grade and correct coverage and pending facts / months   set 4

set score        = 100 * sum(weight * component) / sum(weight), over the set's components
weights          = D 0.35, B 0.15, E 0.20, Q 0.15, G 0.15
CloseBench score = mean of the four set scores
```

A finding counts only if the entity, the full account set, the direction, the type family and the amount (within one cent) all match, and it cites at least one of the right evidence records or a record the files link to the same event (citing more than 12 IDs voids the finding). The unit is one finding per source record, such as one invoice, receipt or ticket; a grouped entry that lists each record as a member with its own amount is scored member by member. For a compound correction the match checks the accounts, direction and debit total, not the split across accounts. Reporting a decoy or the same error twice counts as a false alarm.

A client question is scored on its structured fields: the entity, the area and field of the missing decision, and evidence tying it to one open item. Its wording is free but must be a question: Q measures whether the right decision was identified, not whether a client could act on the sentence. Each well-aimed question earns one; each wasted question, trap question or guess cancels one. Asking about every candidate in set 4 therefore nets zero over the full dev split, though a single month can still keep partial credit (3 of 7 in one April month). A run that leaves out a set gets no headline; a sample that covers all four sets gets one, but it is noisy. The full rules are in docs/SCORING.md.

## Results

Dev split, 72 companies and 216 scored company-months, CloseBench 0.2.2.

| Run | Headline | Set 1 | Set 2 | Set 3 | Set 4 |
| --- | --- | --- | --- | --- | --- |
| Oracle (answer key) | 100.00 | 100.00 | 100.00 | 100.00 | 100.00 |
| Baseline | 21.51 | 31.09 | 25.00 | 20.45 | 9.51 |
| Empty submission | 0 | | | | |

Baseline components per set:

| Set | D | B | E | Q | G | Recall | Precision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 34.0% | 56.8% (25/44) | 6.7% (4/60) | n/a | n/a | 20.5% (91/444) | 100% |
| 2 | 50.0% | 0.0% (0/60) | 0.0% | n/a | n/a | 33.3% (153/459) | 100% |
| 3 | 21.1% | 0.0% (0/57) | 0.0% | 66.7% (120/180) | n/a | 11.8% (46/390) | 100% |
| 4 | 26.0% | 0.0% (0/84) | 0.0% (0/30) | 0.0% (0/144) | 2.8% (1/36) | 14.9% (36/241) | 100% |

The baseline is one naive engine per set. It only reports what it is sure of, so precision is perfect and recall is low. LEADERBOARD.md lists submitted runs.

Official scores come from the test split. Each round's companies are salted with a secret 128-bit nonce. Only a hash of it is published when the round opens, and the nonce itself is revealed after every output is frozen, so nobody can build the round's data before or during the round. After the reveal anyone can check the nonce against the hash, regenerate the data and check the scores (docs/SPLITS.md).

## Related work

Several benchmarks test AI on accounting work. Each measures something different.

- [APEX-Accounting](https://arxiv.org/abs/2607.27189) (Mercor with Ramp, July 2026). Expert-written accounting tasks done inside simulated companies' books and tools. An LM judge grades them against task rubrics, and the benchmark is closed, with leaderboard runs on request. The paper reportedly leaves out multi-entity and multicurrency work and tasks where the model should ask for clarification or refuse.
- [Penrose AccountingBench](https://accounting.penrose.com/). Agents close the books for one real SaaS company, compared with a human CPA.
- [LevelBench](https://levelcfo.com/benchmarks/agentic-accounting/) (Level CFO). Vendor-run checks of how AI models handle month-end close jobs for small and mid-sized business clients.
- [FinBalance](https://arxiv.org/html/2606.15949). Reconciling multi-document source bundles into cited journal entries and a balance sheet, and spotting contradictions.
- [RecBench](https://huggingface.co/datasets/end-close/recbench) (End Close). Matching a company's ledger against processor settlement reports and bank statements, on synthetic data.

CloseBench covers three gaps:

- It scores when an agent should ask the client instead of guessing, and penalizes both guesses and needless questions.
- It grades whether the whole month is safe to close (a trust grade and an exact rebuilt trial balance), not single entries.
- It scores fresh consecutive closes exactly. Each round's companies are newly generated, and a deterministic scorer compares the output with a planted answer key, with no model or human judge.

## Reviews

Three AI-assisted reviews checked CloseBench before its first release after 0.1.0. Each rebuilt cases on the public dev split and reran the scorer. Each finding became a regression test.

| Review | Version checked | Verdict | Fixes landed in |
| --- | --- | --- | --- |
| Answer-key review (docs/ANSWER_KEY_REVIEW.md) | 0.1.0 | Publish after the listed blocking fixes | 0.2.0, `tests/test_review_cases.py` |
| Second review (docs/SECOND_REVIEW.md) | 0.2.0 | Publish after the listed blocking fixes | 0.2.1, `tests/test_second_review.py` |
| Targeted check (docs/THIRD_CHECK.md) | 0.2.1 | Publish after the listed blocking fixes | 0.2.2, `tests/test_third_check.py` |

CHANGELOG.md lists each finding and its fix. No human accountant has reviewed the answer keys yet.

## Honest limits

- The data is invented, and the test is easier than real life. Files are machine-readable, hardware has one SKU and the stablecoin is always worth $1. Most source documents are complete; the exceptions are deliberate (set 3 withholds a payer, a payment purpose and a reservation's signed terms each month, and set 4 has unsigned proposals and missing feeds). Most customers pay on schedule, but set 3 has partial payments and a final insolvency with zero recovery.
- Each set has a fixed menu of errors, and set 4 has a finite question vocabulary.
- USD is the reporting currency everywhere. The deliberate exceptions are a EUR bank account in harder set 1 companies, set 3's EUR subsidiary and its reseller invoices in EUR and CAD, and a EUR invoice receipt converted at $0.9700 in set 4 from April. Each company has three scored months.
- There are no PDFs or scans, no ERP screens and no live client. Questions are scored, not answered.
- Severity labels are synthetic. Board-level means the two revenue error types in set 1, a correcting debit of $10,000 or more in sets 2 and 3, and a fixed list of types in set 4 (closebench/specs/set4.md).
- Scoring is mechanical. Question wording and trust reasons are not judged: a question scores on its area, field and cited records, and a trust grade on its stated coverage and pending facts. A question whose prose is unhelpful still counts if its structured fields are right: Q does not evaluate whether a client could act on the sentence.
- Some set 4 trust grades can be read off a single delivery file. That is the right reasoning, but it makes part of G easy.
- The generator is public, so an engine can be tuned to its structure. Salted seeds stop memorized answers, not a model that has learned the generator. The engine track is the easiest to overfit.
- Agent-track dev scores aren't official, because a model with access to the repo or the internet could regenerate the dev answers.
- Isolating the agent's filesystem is the runner's job. The stager only controls what goes into the task folder.
- An official round needs a trusted evaluator to hold the nonce while it runs. Commit-reveal makes the nonce checkable afterwards; it doesn't keep it secret by itself.
- The baselines are naive by design, and nobody independent has taken the test blind yet.
- A perfect score doesn't mean a model can close real books.

## Repo layout

```
closebench/
  cli.py, __main__.py   command line
  sets/s1 .. s4         data generators, one per set
  baselines/            baseline engines (baseline.py dispatches to set1..set4.py)
  scoring.py            matching and scoring
  splits.py             dev, test and preview splits
  harness.py            engine track runner
  agent.py              agent track staging, leak check and scoring
  report.py             scoreboards
  prompts/              agent prompt template
  specs/                output format and per-set specs
tests/                  unit tests and pinned dev fingerprints
scripts/                worked examples
docs/                   detailed documentation
closebench-data/        generated companies (git-ignored)
results/                run results (git-ignored)
```

## More to read

- TASKS.md describes each set's tasks and finding types.
- RUN_A_MODEL.md explains how to run a model on the agent track.
- CONTRIBUTING.md covers how to contribute and submit results.
- docs/ holds the scoring rules and other details, and CHANGELOG.md lists what changed between versions.

## License

Code: Apache License 2.0 (`LICENSE`). Generated data, answer keys, results and docs: CC BY 4.0 (`LICENSE-DATA.md`).

## Citation

```bibtex
@misc{closebench2026,
  title  = {CloseBench: an open, exactly scored benchmark for month-end close by AI agents},
  author = {Diego Moro},
  year   = {2026},
  note   = {Version 0.2.2}
}
```
