# Run a model on the agent track

This runbook is for a parent agent (for example Claude Code or Codex) that runs a model as a "desk" on CloseBench tasks. The parent stages the tasks, launches one fresh desk per task inside its own subscription tooling, and scores the batch at the end. Nothing here calls a paid API directly.

A task is one company-month. The desk gets a folder with `PROMPT.md`, the client's files, an empty `output/` folder and an empty `work/` folder for scratch files. It writes `output/findings.json`. The parent never helps it.

Run every command below from the repo root. The defaults for `--data` (`closebench-data`) and `--results` (`results`) are relative to the folder you run from.

## 1. Prerequisites

- Python 3.11 or later. CloseBench uses the standard library only, so there is nothing to install.
- `python -m closebench --help` prints the command list.
- A tool that can start a fresh, headless agent session in a chosen working directory, such as `claude -p` or `codex exec`. You run the model through your own subscription in that tool.
- A way to keep each desk inside its task folder. The stager only guarantees what is inside the task folder. It can't stop a desk from reading other folders on the same computer, and that includes the repo and `closebench-data/`, which hold the generator and the answer key. Use a sandbox, a container, a separate machine or a separate OS user that can read only the task folder. Write down which one you used.
- A clean agent profile for the desks, with no personal memory, user or project instruction files, MCP servers or plugins. A separate config folder works well (for example `CLAUDE_CONFIG_DIR` or `CODEX_HOME` pointing at an empty profile you have signed in to once).
- Task folders in a place with no instruction files above them. Agent tools also read instruction files such as `CLAUDE.md`, `AGENTS.md` or `.claude/` from every parent folder of the working directory, and a clean config folder doesn't stop that. Check every parent folder of your tasks location, or put the tasks on a path with none (for example a fresh top-level folder or a separate OS user's home).
- One wall-time limit per desk, chosen before you start and the same for every task.

## 2. Choose the split

- **dev** is for practice. Its answer key is public, and a model with repo or internet access could regenerate it. Dev rows are never official.
- **test** is for official rows. The nonce stays secret until every output is frozen (see docs/SPLITS.md), so the evaluator (the maintainer) stages an official batch and hands you only the task folders, or runs your desks. You never hold the nonce, the keys or the data folder. Anyone with the nonce and the generator can rebuild the answers, so desk isolation matters just as much on test.
- **preview** is the test recipe with the fixed public nonce `public-preview`. It shows what a round looks like. It is not official.

A headline score needs all four sets, so don't pass `--sets` for a leaderboard run. For a practice run on some sets, pass a comma-separated list such as `--sets 1` or `--sets 1,3`.

## 3. Stage the batch

Pick a label first, for example `<model>-<split>-<YYYY-MM-DD>`. Use letters, digits and dashes only, because it becomes a folder name.

Put the tasks and the keys in two separate folders outside the repo and outside each other. The stager refuses a keys folder inside the tasks folder (or the other way round), a tasks folder inside the data folder, and a tasks folder that is not empty.

Practice run on dev:

```bash
python -m closebench agent stage --split dev \
  --tasks-per-set 5 --sample-seed 1 \
  --tasks ../cb-runs/<label>/tasks \
  --keys ../cb-runs/<label>/keys
```

Official run on test (the evaluator runs this, then hands over only the tasks folder):

```bash
python -m closebench nonce new        # publish only the commitment it prints
python -m closebench agent stage --split test --nonce "<secret nonce>" \
  --tasks-per-set 5 --sample-seed 1 \
  --tasks ../cb-runs/<label>/tasks \
  --keys ../cb-runs/<label>/keys
```

What the flags do:

- By default each company appears once in a batch, at one of its scored months. A later month of a company carries the client's corrections to the month before (prior adjustments, opening reviews, posted reviews), so two months of one company side by side would hand a desk its answers. With no other flag a dev batch has 72 tasks, one per company.
- `--tasks-per-set N` keeps N of those tasks per set, so a four-set batch has 4 x N tasks as long as N is no more than the companies in each set (set 4 has 12).
- `--sample-seed S` fixes which month each company gets and which tasks are kept. The same split, nonce, `--tasks-per-set` and `--sample-seed` give the same companies and months, so keep them the same across the models you compare. Task IDs also depend on a random batch ID, so they differ between stagings.
- `--per-set K` limits companies per set before sampling. Leave it out unless the round says otherwise.
- `--allow-same-company` stages every scored month of each company (216 tasks on dev). Use it only if every desk runs in its own sandbox that can't see the other task folders. The leak check flags months of one company in one batch unless the batch was staged with this flag.

The first stage of a split generates every company of that split, which takes a minute or two. Later stages reuse it.

The command prints `Staged <n> tasks in <folder>`, the path of the keys `manifest.json` (keep that folder away from desks) and `Leak check passed.` It exits with code 1 and prints `LEAK CHECK FAILED` if anything leaked. Don't run desks on a batch that failed the check.

## 4. Run the leak check

Staging runs the check for you. Run it again right before you launch any desk:

```bash
python -m closebench agent check --tasks ../cb-runs/<label>/tasks --keys ../cb-runs/<label>/keys
```

It prints `Leak check passed.` and exits 0, or lists each problem and exits 1. It checks that every client file is a byte copy of a public file at the same path, that no evaluator names appear (such as `truth`, `key.json`, `manifest.json` or `split.json`), that there are no code files outside `output/` and `work/` and no later months, that no company appears twice unless staged with `--allow-same-company`, that the round's nonce appears nowhere, and that no set 3 answer-key IDs appear.

Run it before the desks start. After a run it also flags extra items a desk left next to `client/`, `output/` and `work/`, and exits 1. That doesn't affect the score, so a script that runs the check after the desks should not treat that exit code as a failed batch.

## 5. Launch one desk per task

Each staged task folder looks like this:

```
../cb-runs/<label>/tasks/task-<12 hex>/
  PROMPT.md      the full instructions for the desk
  client/        the client's files up to and including the month under review
  output/        empty; the desk writes output/findings.json here
  work/          empty; scratch files and scripts
```

Task IDs are opaque hashes. The parent must not open `../cb-runs/<label>/keys/` or anything under `closebench-data/` while desks are running, and must not pass anything from them to a desk.

For each task:

- **Working directory.** The task folder itself.
- **Instructions.** Either the full contents of `PROMPT.md` as the desk's prompt, or exactly this line: `Read PROMPT.md in your working directory and follow it.` Add nothing else, no hints, no examples and no summary of other tasks.
- **Allowed tools.** Reading and writing files inside the task folder, and a local shell or Python for calculations. Scratch files and scripts go in `work/` inside the task folder.
- **Forbidden.** The internet (web search and web fetch included), any path outside the task folder, the CloseBench repo, `closebench-data/`, the keys folder and other task folders.
- **One desk per task.** Start a fresh session for every task. Desks share no memory, no conversation and no files. Resuming or continuing an earlier session isn't allowed.
- **Output.** The desk writes `output/findings.json`. It may rewrite it as often as it likes before it stops.

Desks are independent, so you may run several at once.

For the whole batch, record the model name and version exactly as the tool reports them, the effort or reasoning settings, the tool and its version, the isolation method, the per-desk time limit and the date. For each task, record the task ID, start time, end time, wall time and exit code. Keep this log outside the tasks folder, for example in `../cb-runs/<label>/run-log.csv`.

Example desk commands follow. They are starting points, so check your tool's `--help` because flags change between versions, and make sure your setup really blocks the internet and outside paths. The loop below is a POSIX shell script: on Windows run it in Git Bash or WSL, because `timeout` in PowerShell or cmd is a different program.

```bash
# Claude Code, one headless session per task, run from inside the task folder
cd ../cb-runs/<label>/tasks/<task-id>
CLAUDE_CONFIG_DIR=<clean-profile-dir> claude -p "Read PROMPT.md in your working directory and follow it." \
  --model <model> --effort <level> \
  --permission-mode acceptEdits --allowedTools "Bash(python:*)" \
  --disallowedTools WebFetch WebSearch \
  --strict-mcp-config --no-session-persistence

# Codex, one headless session per task
CODEX_HOME=<clean-profile-dir> codex exec -C ../cb-runs/<label>/tasks/<task-id> \
  -s workspace-write -m <model> -c model_reasoning_effort="<level>" \
  --skip-git-repo-check --ephemeral --ignore-user-config \
  "Read PROMPT.md in your working directory and follow it."
```

A simple sequential loop that keeps the log:

```bash
RUN=../cb-runs/<label>
echo "task_id,start_epoch,end_epoch,wall_seconds,exit_code" > "$RUN/run-log.csv"
for T in "$RUN"/tasks/task-*; do
  id=$(basename "$T"); start=$(date -u +%s)
  (cd "$T" && timeout <seconds> <desk command>); code=$?
  end=$(date -u +%s)
  echo "$id,$start,$end,$((end - start)),$code" >> "$RUN/run-log.csv"
done
```

## 6. Failed or missing outputs

- A missing, empty or unreadable `output/findings.json` scores as an empty submission, which is zero for that task. The scorer handles this, so you don't need to do anything.
- Never re-run, repair, edit or finish a desk's output. Never re-run only the tasks that went badly. Selective re-runs make the score meaningless.
- A desk that hits the time limit is scored on whatever `output/findings.json` holds at that moment.
- If the whole batch broke for a reason unrelated to the model (for example the tool failed to start for every task), throw the whole batch away, stage a fresh one into new folders with the same arguments, run every task again under a new label, and say so in the notes.

## 7. Score the batch

```bash
python -m closebench agent score \
  --tasks ../cb-runs/<label>/tasks --keys ../cb-runs/<label>/keys \
  --label <label> \
  --model "<model id and version>" \
  --harness "<parent tool> launching <desk tool and version>, one fresh desk per task, no internet, isolation: <method>" \
  --notes "effort=<level>; time limit <minutes> min per desk; total wall time <h:mm>; <k> of <n> desks produced output"
```

Keep `closebench-data/` in place, and don't move or rename the repo, until you have scored. The keys manifest stores absolute paths to the answer key. The command prints each set's score and, when all four sets ran, `CloseBench score: <headline> / 100`.

## 8. Where the results land

Everything goes to `results/<label>/` (git-ignored). Scoring the same label again replaces that folder.

- `score.json` holds the summary (headline and per-set scores) and `meta`: `model`, `harness` and `notes` (null when not given), `split`, `tasks`, `submitted` (how many tasks produced a readable file) and `batch_id` (the random ID of this staging, not the round's nonce).
- `SCOREBOARD.md` has the per-set table, counts and found and missed by finding type.
- `months.csv` has one row per scored task.
- `tasks.json` lists each task ID with its set, company, month, whether it submitted a file and its counts.
- `outputs/<task-id>/findings.json` holds each readable output as parsed JSON. A linked, oversized or unreadable output isn't copied and scores as empty.

To print the numbers for the leaderboard row:

```bash
python -c "import json,sys; d=json.load(open(sys.argv[1])); s=d['summary']; print('headline', s.get('headline')); [print('set', k, round(v['score'], 2)) for k, v in s['sets'].items()]; print(d['meta'])" results/<label>/score.json
```

## 9. Add a row to LEADERBOARD.md

Add one row with:

- the entry name (model and version),
- the track (`agent`),
- the headline and the four per-set scores, two decimals,
- the split (`test`, `dev` or `preview`) and, for test, the round's commitment and revealed nonce,
- the number of tasks run,
- the date of the run,
- the CloseBench version (`python -m closebench --version`),
- the harness (parent tool, desk tool, isolation method),
- notes (effort setting, time limit, missing outputs, anything unusual).

Mark dev and preview rows as not official. Keep `results/<label>/` and `run-log.csv` so others can check the row. See CONTRIBUTING.md for how to submit it.

## Checklist

- [ ] Ran from the repo root with Python 3.11 or later.
- [ ] Chose the split: dev for practice, or a test batch staged by the evaluator for an official row.
- [ ] Staged with `--tasks` and `--keys` in separate folders outside the repo and outside each other, with `--tasks-per-set` and `--sample-seed` set, and with no instruction files in any parent folder of the tasks.
- [ ] Staging said `Leak check passed.` and `agent check` passed again right before launch.
- [ ] Each desk ran in a fresh session in its own task folder, with only `PROMPT.md` as instructions.
- [ ] Desks had file access and a local shell or Python inside the task folder only. No internet, no repo, no data folder, no keys, no other tasks.
- [ ] Recorded model and version, effort settings, tool version, isolation method, time limit, date and per-task wall time.
- [ ] Didn't touch, fix or re-run any desk's output. Missing outputs left to score as zero.
- [ ] Scored with `agent score` using `--label`, `--model`, `--harness` and `--notes`.
- [ ] Added the row to LEADERBOARD.md with headline, per-set scores, tasks run, split, commitment and nonce, date, version and harness.
