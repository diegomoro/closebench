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
| gpt-6.2-astra | agent | 96.95 | 100.00 | 100.00 | 100.00 | 87.81 | test recipe, private nonce (practice r1, not official) | revealed below | 8 | 2026-12-04 | 0.1.0 | Codex CLI 0.174.0 `exec` | Effort high, 50-minute limit per desk, 0 missing outputs. Unsandboxed (see r1 notes) |
| gpt-6.2-sol | agent | 95.08 | 100.00 | 100.00 | 100.00 | 80.31 | test recipe, private nonce (practice r1, not official) | revealed below | 8 | 2026-12-04 | 0.1.0 | Codex CLI 0.174.0 `exec` | Effort high, 50-minute limit per desk, 0 missing outputs. Unsandboxed (see r1 notes) |
| claude-opus-5-5 | agent | 93.76 | 100.00 | 100.00 | 89.71 | 85.33 | test recipe, private nonce (practice r1, not official) | revealed below | 8 | 2026-12-04 | 0.1.0 | Claude Code 2.1.337 `-p --restricted` | Effort high, 50-minute limit per desk, 0 missing outputs |
| claude-fable-5-2 | agent | 93.76 | 100.00 | 100.00 | 89.71 | 85.33 | test recipe, private nonce (practice r1, not official) | revealed below | 8 | 2026-12-04 | 0.1.0 | Claude Code 2.1.337 `-p --restricted` | Effort high, 50-minute limit per desk, 0 missing outputs |
| claude-sonnet-5-5 | agent | 87.31 | 97.06 | 89.95 | 72.06 | 90.17 | test recipe, private nonce (practice r1, not official) | revealed below | 8 | 2026-12-04 | 0.1.0 | Claude Code 2.1.337 `-p --restricted` | Effort high, 50-minute limit per desk, 0 missing outputs |
| claude-haiku-5-5 | agent | 84.60 | 89.39 | 89.95 | 89.71 | 69.35 | test recipe, private nonce (practice r1, not official) | revealed below | 8 | 2026-12-04 | 0.1.0 | Claude Code 2.1.337 `-p --restricted` | Effort high, 50-minute limit per desk, 0 missing outputs |

### Practice round r1 (December 4, 2026)

The maintainer staged one batch and ran every model on fresh copies of the same 8 tasks. These rows are practice: the maintainer chose the nonce and ran the desks, and 8 tasks is a small sample. They are not comparable with the engine rows above, which ran all 216 dev months.

- **Staging:** `agent stage --split test --nonce <below> --tasks-per-set 2 --sample-seed 1`. Commitment `6f0ca97778af0b5d7450c71ac752bc11bed9569435acd0d3c15189b0cb3513e0`, nonce `dab8cfaab33873aa9febad05ee13ab24`, revealed after every output was frozen.
- **Desks:** one fresh session per task, working directory = the task folder, prompt exactly "Read PROMPT.md in your working directory and follow it.", task folders on a path with no instruction files above them. Claude Code ran with `--restricted --tools "Bash,Read,Write,Edit,Glob,Grep" --strict-mcp-config` and claude.ai connectors off, so it saw no CLAUDE.md, skills or MCP servers. Codex CLI ran with `--ignore-user-config`, web search, apps, plugins, memories and browser off. Its Windows sandbox blocked every command, so it ran unsandboxed, and it still loaded the owner's general AGENTS.md (working style, no accounting content).
- **Audit:** every tool call and shell command in every log was scanned for the answer-key folder, the benchmark repo or package, the owner's instruction files, other desks' folders, URLs and network commands. No desk touched any of them. The only flags were Codex searching its own task folder for AGENTS.md files.
- **What it shows:** frontier models score 85 to 97 on v0.1, and Opus and Fable missed the same items (set 3 gift-card and loyalty revenue, set 4 cost classification). v0.1 is near its ceiling for current models. A harder tier is the next step before any public launch.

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
