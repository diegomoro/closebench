# Splits

CloseBench has three splits. They use the same generators and the same scoring. They differ in which seeds they use and whether anyone can see the answers ahead of time. The code is in `closebench/splits.py`.

| Split | Seeds | Nonce | Answer key | Official |
|---|---|---|---|---|
| `dev` | fixed public seeds | none | readable | no |
| `test` | drawn from 1000 to 9999 | fresh and secret per round, revealed after outputs are frozen | can't be built without the nonce | yes |
| `preview` | drawn like test | fixed: `public-preview` | readable | no |

## Dev

Dev uses exactly the seeds and difficulties of the original gym runs:

- sets 1 to 3 use seeds 1 to 20, and set 4 uses seeds 1 to 12
- difficulty is `(seed - 1) % 5 + 1` for sets 1, 3 and 4
- set 2 uses `1 + (seed - 1 + (seed - 1) // 5) % 5`

That makes 72 companies and 216 scored company-months. Dev is for building and debugging. Anyone can generate it and read its answer key, so a dev score shows progress but it isn't an official result. `tests/dev_fingerprints.json` pins the dev bytes, so a change to the generated dev data makes a test fail.

## Test

Test is the official split. For each set the seeds come from `sha256("closebench-test|{nonce}|set{k}|{i}")`, mapped into the reserved range 1000 to 9999 that dev never uses. Repeats are skipped and difficulty cycles 1 to 5. By default a round has 20 companies each in sets 1 to 3 and 12 in set 4, the same size as dev.

The nonce is also mixed into every company's random stream as a salt. Everything structural is drawn from the salted stream: amounts, which errors are planted, which months can't be closed, and the row-ID prefixes. A test company's files show neither its seed nor anything the seed alone would predict. `tests/test_generators.py` checks that two rounds which happen to draw the same seed share no more than a handful of fixed-economics items.

## Preview

Preview is the test recipe with the fixed nonce `public-preview`. It shows what a test round looks like, including the new seed range. It's public, so its scores aren't official.

## Why a secret nonce, revealed late

The generator is public. Without a salt, anyone could generate every seed in the test range, read the answer keys and build a lookup table. Picking seeds secretly wouldn't help either, because the full range is only 9,000 seeds.

Salting with the nonce fixes that, but only while the nonce stays secret. The generator plus the nonce rebuilds the answer key in seconds. If the nonce were published when a round opens, an agent with internet access could fetch it mid-run and read its own answers. So a round uses commit-reveal:

- the nonce is 128 random bits (`python -m closebench nonce new`), so it can't be guessed or brute-forced
- when the round opens, only its commitment (a SHA-256 hash) is published
- the nonce is revealed after every entry's outputs are frozen
- anyone can then check it with `python -m closebench nonce verify --nonce N --commitment H`

The CLI refuses a test nonce shorter than 32 characters.

## Running a round

1. Participants freeze their engine or agent setup before the round opens.
2. The evaluator (the maintainer) runs `python -m closebench nonce new` and publishes only the commitment, with the round's CloseBench version.
3. The evaluator generates the split and runs each entry, keeping the nonce and the generated data private:

   ```
   python -m closebench split --split test --nonce NONCE
   python -m closebench run --engine path/to/engine.py --split test --nonce NONCE --label my-engine
   ```

   For the agent track, the evaluator stages the tasks with `python -m closebench agent stage --split test --nonce NONCE ...` and keeps `--keys` and the data folder private. The agent, or the entrant running it, gets only the task folders.
4. Once every output is frozen, the evaluator scores the entries and publishes the nonce and each entry's `results/<label>/` folder, which includes every month's `findings.json`.

The split's `split.json` file holds the nonce and the company paths. It belongs with the evaluator and never goes into an agent's task folder.

## Checking a published round

With the revealed nonce and the same CloseBench version, anyone can:

- regenerate the round with `python -m closebench split --split test --nonce NONCE`
- rerun an engine with `python -m closebench run ... --split test --nonce NONCE`
- check the nonce against the commitment published at the start
- rescore any saved month with `python -m closebench score --set N --month PATH/TO/company/YYYY-MM --findings FILE`

The test data lands under `closebench-data/test-<slug>/`, where the slug is built from the nonce.

## Limits

- **The generator is public.** Each set has a fixed list of finding types and mechanisms, and the difficulty plan is known. Salting stops an engine from memorizing answers. It doesn't stop an engine from learning the generator's structure.
- **A few generator constants survive salting.** For example, one set 2 loan amount recurs in most companies. Submitting that one finding every month scores 10.02 on set 2, below the baseline, so it is listed here rather than changed.
- **The engine track can be overfit.** An engine written for these generators can score high without being able to close real books. Read engine-track scores with that in mind.
- **Agent-track dev scores aren't official.** A model with access to this repo or the internet could regenerate dev and read its answers.
- **The test seed range is limited to 1000 to 9999** because set 4 amounts scale with the seed.
- **Official rows need a trusted evaluator.** Whoever holds the nonce during the round could leak it. Commit-reveal makes the nonce checkable afterwards, not secret by itself.
- **Isolation is the runner's job.** The stager only guarantees what's in the task folder. Keeping an agent away from the keys folder, the repo and the generator is up to whoever runs it.
