# Engine track

An engine is any program that reads one client's files and writes one `findings.json` per month. The harness runs it month by month, scores each month and writes a scoreboard. The code is in `closebench/harness.py`.

## The contract

The harness calls your engine once per scored month, in order:

```
python engine.py --input CLIENT_DIR --month YYYY-MM --output OUT_DIR
```

- **Set.** The environment variable `CLOSEBENCH_SET` is `1`, `2`, `3` or `4`. The harness also sets `PYTHONDONTWRITEBYTECODE=1`. The rest of the environment is passed through unchanged.
- **Input.** `CLIENT_DIR` holds the set's public root files and a folder for every month up to and including the current one, each with `exports/` and `client_close/`. Root files are `profile.json` in every set, plus `onboarding.md` in set 3 and the `handover/` folder in set 4. Later months and the answer key are never there.
- **Output.** Write `OUT_DIR/YYYY-MM/findings.json`, creating the month folder yourself. The format is in `closebench/specs/output.md`, with set extras in `closebench/specs/set1.md` to `set4.md`. `OUT_DIR` stays the same for all months of one company, so your earlier months' files are still there.
- **Working folder.** The engine runs inside a temporary folder that's deleted after each company.
- **Timeout.** 900 seconds per company-month by default. Change it with `--timeout`.
- **Exit code.** Exit 0. A nonzero exit or a timeout is logged in `score.json` under `errors`, with the end of stderr. Whatever `findings.json` exists at that point is still scored. If there's none, the month scores as empty.

Scored months are April to June 2032 for set 1, April to June 2034 for set 2 and July to September 2036 for set 3. Set 4 scores March to May 2038, and its input also carries January and February as accepted history.

If `--engine` is a path ending in `.py`, the harness runs it with the same Python interpreter that runs CloseBench. Anything else is treated as a command line and split with shell rules, and the arguments are added to the end.

## Running an engine

```
python -m closebench run --engine path/to/engine.py --label my-engine
```

This uses the dev split by default and generates any missing companies first. Some useful options:

- `--sets 1 --per-set 2` for a quick check on a few companies (no headline, see `docs/SCORING.md`)
- `--split test --nonce NONCE` to run a test round; official rounds are run by the evaluator, who keeps the nonce secret until outputs are frozen (see `docs/SPLITS.md`)
- `--engine "node engine.js"` for an engine that isn't Python
- `--engine baseline` or `--engine oracle` for the reference runs

To score one month by hand:

```
python -m closebench score --set 1 --month closebench-data/dev/set1/COMPANY/2032-04 --findings path/to/findings.json
```

## The baseline

`closebench/baselines/baseline.py` reads `CLOSEBENCH_SET` and hands the call to `set1.py` to `set4.py` next to it. Each one runs on its own with no imports from the package, and each is naive on purpose:

- set 1 ties the bank to the processor payouts and looks for duplicates
- set 2 runs a few document-to-ledger checks
- set 3 looks for duplicate supplier invoices and unexplained bank lines
- set 4 only compares estimated wire advices to the bank trace

It scores 21.51 on dev (CloseBench 0.2.0), with no false alarms. It's there to show the file contract and set a starting line. The oracle reads the answer key directly and scores 100, which checks that scoring works.

## Results

Each run writes to `results/<label>/` and replaces anything already there under that label:

- `score.json` with the split, per-set components, pooled counts, the headline and any engine errors
- `SCOREBOARD.md` with the readable summary, the original pass mark and counts by type
- `months.csv` with one row of counts per company-month
- `set<k>/<company>/<month>/findings.json` with a copy of every output the engine wrote

## Minimal engine

This engine writes an empty, valid `findings.json`. It scores 0, but it runs cleanly and is a fine place to start.

```python
"""Minimal CloseBench engine: writes an empty findings.json for the month."""
import argparse
import json
import os
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--month", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    set_id = os.environ.get("CLOSEBENCH_SET")
    month_dir = args.input / args.month          # exports/ and client_close/ for this month

    result = {
        "findings": [],
        "patterns": [],                # used in set 4
        "unverified": [],
        "rebuilt_trial_balance": [],
        "trust": {},                   # used in set 4
    }

    out = args.output / args.month / "findings.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
```

Save it as `engine.py` and run `python -m closebench run --engine engine.py --sets 1 --per-set 1` to check the wiring.
