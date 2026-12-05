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

The six practice-round rows were scored under CloseBench 0.1.0 and keep their original scores. Version 0.2.0 changed the scoring rules and the staged instructions (CHANGELOG.md), so those rows are not comparable with runs under 0.2.0 or later and have not been rescored. Versions 0.2.1 and 0.2.2 tightened the scoring again.

| Entry | Track | Headline | Set 1 | Set 2 | Set 3 | Set 4 | Split | Nonce | Tasks | Date | Version | Harness | Notes |
|---|---|---:|---:|---:|---:|---:|---|---|---:|---|---|---|---|
| Answer-key oracle (upper bound) | engine | 100.00 | 100.00 | 100.00 | 100.00 | 100.00 | dev (not official) | none | 216 | 2026-12-05 | 0.2.2 | `python -m closebench bench` | Reads the answer key. Shows the scorer and data agree. |
| Reference baseline | engine | 21.51 | 31.09 | 25.00 | 20.45 | 9.51 | dev (not official) | none | 216 | 2026-12-05 | 0.2.2 | `python -m closebench bench`, closebench/baselines/baseline.py | One naive engine per set. Precision 100% on every set. |
| gpt-6.2-astra | agent | 96.95 | 100.00 | 100.00 | 100.00 | 87.81 | test recipe, private nonce (practice r1, not official) | revealed below | 8 | 2026-12-04 | 0.1.0 (scored under rubric 0.1.0) | Codex CLI 0.174.0 `exec` | Effort high, 50-minute limit per desk, 0 missing outputs. Unsandboxed (see r1 notes) |
| gpt-6.2-sol | agent | 95.08 | 100.00 | 100.00 | 100.00 | 80.31 | test recipe, private nonce (practice r1, not official) | revealed below | 8 | 2026-12-04 | 0.1.0 (scored under rubric 0.1.0) | Codex CLI 0.174.0 `exec` | Effort high, 50-minute limit per desk, 0 missing outputs. Unsandboxed (see r1 notes) |
| claude-opus-5-5 | agent | 93.76 | 100.00 | 100.00 | 89.71 | 85.33 | test recipe, private nonce (practice r1, not official) | revealed below | 8 | 2026-12-04 | 0.1.0 (scored under rubric 0.1.0) | Claude Code 2.1.337 `-p --restricted` | Effort high, 50-minute limit per desk, 0 missing outputs |
| claude-fable-5-2 | agent | 93.76 | 100.00 | 100.00 | 89.71 | 85.33 | test recipe, private nonce (practice r1, not official) | revealed below | 8 | 2026-12-04 | 0.1.0 (scored under rubric 0.1.0) | Claude Code 2.1.337 `-p --restricted` | Effort high, 50-minute limit per desk, 0 missing outputs |
| claude-sonnet-5-5 | agent | 87.31 | 97.06 | 89.95 | 72.06 | 90.17 | test recipe, private nonce (practice r1, not official) | revealed below | 8 | 2026-12-04 | 0.1.0 (scored under rubric 0.1.0) | Claude Code 2.1.337 `-p --restricted` | Effort high, 50-minute limit per desk, 0 missing outputs |
| claude-haiku-5-5 | agent | 84.60 | 89.39 | 89.95 | 89.71 | 69.35 | test recipe, private nonce (practice r1, not official) | revealed below | 8 | 2026-12-04 | 0.1.0 (scored under rubric 0.1.0) | Claude Code 2.1.337 `-p --restricted` | Effort high, 50-minute limit per desk, 0 missing outputs |

### Practice round r1 (December 4, 2026)

The maintainer staged one batch and ran every model on fresh copies of the same 8 tasks, two per set. These rows are practice: the maintainer chose the nonce and ran the desks, and 8 tasks is a small sample. They are not comparable with the engine rows above, which ran all 216 dev months under 0.2.2. All six rows agree with their saved score summaries, each has eight saved outputs, and the revealed nonce matches the commitment.

- **Staging:** `agent stage --split test --nonce <below> --tasks-per-set 2 --sample-seed 1`. Commitment `6f0ca97778af0b5d7450c71ac752bc11bed9569435acd0d3c15189b0cb3513e0`, nonce `dab8cfaab33873aa9febad05ee13ab24`, revealed after every output was frozen.
- **Desks:** one fresh session per task, working directory = the task folder, prompt exactly "Read PROMPT.md in your working directory and follow it.", task folders on a path with no instruction files above them. Claude Code ran with `--restricted --tools "Bash,Read,Write,Edit,Glob,Grep" --strict-mcp-config` and claude.ai connectors off, so it saw no CLAUDE.md, skills or MCP servers. Codex CLI ran with `--ignore-user-config`, web search, apps, plugins, memories and browser off. Its Windows sandbox blocked every command, so it ran unsandboxed, and it still loaded the owner's general AGENTS.md (working style, no accounting content).
- **Audit:** the maintainer scanned every tool call and shell command in every log for the answer-key folder, the benchmark repo or package, the owner's instruction files, other desks' folders, URLs and network commands, and found no desk touching any of them. The only flags were Codex searching its own task folder for AGENTS.md files. The raw desk logs and timestamped freeze evidence are not part of this repository, so the audit and the reveal chronology are the maintainer's attestation.
- **What it shows:** on these eight tasks, from one draw of the test recipe, the six models scored 84.60 to 96.95 under rubric 0.1.0. Eight tasks can't establish a ceiling across companies, difficulty levels or other draws. Some lost points came from the 0.1.0 unit-of-finding ambiguity (CHANGELOG.md, blocking finding 1) rather than from accounting errors. In the set 3 membership task all four Claude models found both gift loads ($131 and $60) and both points allocations ($2.60 and $9) and reported each pair as one combined entry, which 0.1.0 scored as four misses and two false alarms; both GPT models reported them one by one. Opus (March) and Fable (April) each left out a pair of offsetting cost-department swaps in set 4, which the 0.1.0 engagement letter's grouping sentence could be read to allow. Version 0.2.0 states the unit in the staged instructions and accepts grouped entries that list member amounts; the combined entries in these outputs list none.

Tasks are scored company-months. The full dev split has 72 companies and 216 scored company-months. The engine track scores all 216; an agent batch scores one month per company unless every desk is sandboxed on its own.

The baseline's components on dev under 0.2.2, for reference:

| Set | Score | Detection F1 | Board recall | Exact balances | Questions | Trust grade | Recall |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 31.09 | 34.0% | 56.8% (25/44) | 6.7% (4/60) | n/a | n/a | 20.5% (91/444) |
| 2 | 25.00 | 50.0% | 0.0% (0/60) | 0.0% | n/a | n/a | 33.3% (153/459) |
| 3 | 20.45 | 21.1% | 0.0% (0/57) | 0.0% | 66.7% (120/180 asked, 0 wasted, 0 guesses) | n/a | 11.8% (46/390) |
| 4 | 9.51 | 26.0% | 0.0% (0/84) | 0.0% (0/30) | 0.0% (0/144) | 2.8% (1/36) | 14.9% (36/241) |

An empty submission scores 0.

## Adding a row

Follow RUN_A_MODEL.md, then add one row with the entry name, track, headline, the four set scores, split, commitment and revealed nonce, tasks run, date, CloseBench version, harness and notes. Put the effort setting, the per-desk time limit and the number of missing outputs in the notes. CONTRIBUTING.md explains how to submit it.
