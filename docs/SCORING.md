# Scoring

CloseBench scores each set from 0 to 100, then averages the four set scores into one headline. Everything is mechanical. A findings file is compared with the planted answer key, and no model or person judges the output. The code is in `closebench/scoring.py`, and each set's own matcher lives under `closebench/sets/`.

## Matching a finding

A reported finding matches a planted error when all of these agree:

- the entity
- the complete set of accounts the correcting entry touches
- the direction (`debit` or `credit` on the lexicographically smallest account)
- the type family
- the amount, within one cent
- at least one evidence ID, shared with the answer key

Evidence is capped. A finding or question may cite at most 12 IDs and a pattern at most 40 (the largest planted item cites 7, and the largest set 4 pattern 29). An item over its cap is treated as malformed, so it can only be a false alarm. Without the cap, citing every ID in the month would satisfy the shared-ID rule.

The wording of `cause` and the `confidence` value don't affect the match, but both must be there: a non-empty `cause` and a numeric `confidence` from 0 to 1. A report without them never matches. Each report can match at most one error. Every report that matches nothing is a false alarm, and that includes a second report of an error already matched and a report of a decoy (a correct entry that only looks wrong).

Some rules differ by set:

- **Sets 1 and 2.** `cutoff_early` and `cutoff_late` share a family. In set 1 the two refund labels share one too. Every other label is its own family.
- **Set 3.** Some items can't be settled from the files and need a question to the client in `unverified`. A confirmed finding on such an item, or a finding that books its amount out of the provisional account, is a guess.
- **Set 4.** The `status` (`confirmed` or `needs investigation`) must also match. Some types must cite every supporting record, not just one (stale cash advice, opening deposit, unsupported allowance, wrong-way reversal, control exception). `final_rate_omitted` must cite the reissue plus the ticket or batch, and every other type must cite its main record. A pattern must cite at least one record from every member. A difference below the engagement's materiality threshold that isn't part of a material pattern is noise, so reporting it is a false alarm. `cash_rounding` only ever shows up as that kind of noise.

Board-level means "would mislead a board or an investor" in set 1, a correcting debit of $10,000 or more in sets 2 and 3, and the engagement's own severity rules in set 4.

## Counts

For each company-month the scorer records these counts. A set's components use the counts added up over every scored month of that set, so a big month weighs more than a small one.

| Count | Meaning |
|---|---|
| `found` | planted errors matched by a report |
| `missed` | planted errors with no matching report |
| `material` | `found + missed` |
| `false_alarms` | reports that matched nothing |
| `decoy_reports` | the false alarms that hit a decoy (shown for information) |
| `board_found`, `board_total` | board-level errors found, and planted |
| `planted_cents`, `found_cents` | dollar size of planted and found errors (shown, not scored) |
| `closable`, `exact` | months that can be closed, and those with an exactly right rebuilt trial balance |
| `questions` | open items that need the client's answer (sets 3 and 4) |
| `asked` | open items asked about correctly |
| `unasked` | `questions - asked` |
| `over_asked` | unnecessary questions (see below) |
| `guesses` | confirmed findings on items that needed the client's answer |
| `traps`, `traps_hit` | set 4 questions the files already answer, and how many were asked anyway |
| `trust_months`, `trust_right` | set 4 months, and months with the right trust grade, a supported reason and precise evidence |
| `invalid_output`, `invalid_balance` | flags for malformed output (see below) |

An unnecessary question in set 3 is any `unverified` entry that matches no open item. In set 4 it's every wasted question, including questions about trap items the files already settle, so asking a trap question lowers Q. The scoreboard also lists trap questions on their own line as `traps_hit` of `traps`.

A guess loses the credit for asking and also cancels one good question, so it costs twice in Q. That holds even if you also asked about the item, and the question then counts as unnecessary. The guessing report never matches a planted error, so it is also a false alarm in D.

The trust grade in set 4 counts only when the grade is right, the reason names what settles it, and at least half of the cited trust evidence is the evidence that settles the grade. A trust block may cite at most 16 IDs and 1,000 characters of reasons; beyond that its evidence or reasons are treated as empty.

## The five components

Each component is a number from 0 to 1.

| Component | Formula | Weight | Sets |
|---|---|---:|---|
| D detection | `2*found / (2*found + missed + false_alarms)` | 0.35 | all |
| B board | `board_found / board_total` | 0.15 | all |
| E exact close | `exact / closable` | 0.20 | all |
| Q questions | `max(0, asked - over_asked - traps_hit - guesses) / questions` | 0.15 | 3, 4 |
| G trust grade | `trust_right / trust_months` | 0.15 | 4 |

Edge cases:

- If D's denominator is zero (nothing planted, nothing reported), D doesn't apply. No dev month has zero planted errors.
- If B or E has nothing to count, that component doesn't apply.
- If there was nothing to ask, Q doesn't apply. Staying quiet earns no free credit.

Q is a net count. Each well-aimed question earns one; each unnecessary question, each guess and each trap question cancels one. A trap question is also unnecessary, so it cancels two. Asking about every candidate row therefore earns nothing: the dev question-spam attack (130 good questions, 86 wasted, 72 of them traps) scores Q = 0.

## Set score and headline

```
set score = 100 * sum(weight * component) / sum(weight)
```

The sums run over the components that apply to that set. When all of them apply, sets 1 and 2 divide by 0.70 (D, B, E), set 3 by 0.85 (adds Q) and set 4 by 1.00 (all five).

The CloseBench score is the plain mean of the four set scores, each rounded to two decimals first. Every set counts the same, whatever its number of companies.

## Partial runs

A run that leaves out any set (for example `--sets 1,3`) still reports scores for the sets it ran, but it gets no headline. A run with fewer companies per set (`--per-set`) gets a headline, but that number isn't comparable with a full dev or test run.

## Malformed output

One bad section doesn't void a month:

- A missing or unreadable `findings.json`, or a file that isn't a JSON object, scores as an empty submission and sets `invalid_output`.
- A missing section counts as empty. A section that should be a list but isn't counts as empty and sets `invalid_output`.
- An item in `findings`, `patterns` or `unverified` that isn't an object, that has a non-text `type`, `entity`, `direction`, `status`, `area` or `field`, a non-list `accounts`, or too many evidence IDs, becomes an empty object. It never matches, so it's one false alarm, and the rest of the month is scored normally.
- A malformed `rebuilt_trial_balance` (not a list, a missing field, a non-integer `balance_cents`, or the same entity and account twice) is blanked and sets `invalid_balance`. The findings are still scored.
- A `trust` value that isn't an object is treated as empty.
- If a set's scorer still rejects the cleaned output, the month scores as empty and sets `invalid_output`.
- An output that is a symbolic link or junction, sits in a linked folder, is larger than 20 MB or is nested too deeply to parse scores as empty and sets `invalid_output`. The results folder keeps the parsed JSON, never the file itself.

An empty submission scores 0.

## Why F1, and why these weights

Recall alone rewards reporting everything, and precision alone rewards reporting nothing. F1 needs both, so every false alarm costs something. Written in counts, `2*found / (2*found + missed + false_alarms)` is exactly the F1 of recall and precision. The question score Q is stricter than F1: in set 4 the candidate rows are easy to list, so an F1-shaped Q still paid about 0.72 for asking about all of them. The net count pays nothing for that.

Detection carries the most weight because finding the errors is the main job. Exact close gets 0.20 because a fully right trial balance is all or nothing and shows the whole correction set holds together. Board recall gets 0.15 so that missing a big error hurts more than missing a small one. Questions and trust grade get 0.15 each because they measure judgment: knowing when to ask, when not to guess, and when a month can't be closed.

These weights are a judgment call. The maintainer may revise them before version 1.0, and any change will be noted with the release.

## Original pass mark

The scoreboard also shows the pass rule from the original gym as a secondary pass or fail verdict per set. It doesn't change the score. A set passes when:

- recall is at least 90%, precision at least 95%, and no board-level error is missed
- sets 3 and 4 have zero guesses
- set 4 also has a valid grade every month, no month graded too high, the specific reason for every month that can't be closed, the right grade for every such month, and unnecessary questions under 10% of questions asked

## Worked example: set 4 baseline

On the dev split the baseline scores 11.60 on set 4. Its pooled counts are:

- 36 found, 205 missed, 0 false alarms
- 0 of 84 board-level errors found
- 0 exact balances in 30 closable months
- 144 open questions, 0 asked, 144 unasked, 0 unnecessary, 0 guesses
- the right trust grade in 6 of 36 months

The components:

```
D = 2*36 / (2*36 + 205 + 0) = 72 / 277 = 0.2599
B = 0 / 84                             = 0
E = 0 / 30                             = 0
Q = max(0, 0 - 0 - 0 - 0) / 144        = 0
G = 6 / 36                             = 0.1667
```

Set 4 has all five components, so the weights add up to 1.00:

```
100 * (0.35*0.2599 + 0.15*0 + 0.20*0 + 0.15*0 + 0.15*0.1667) / 1.00
= 100 * (0.0910 + 0.0250)
= 11.60
```

Set 3 shows how the divisor changes. The baseline found 46 of 390 with no false alarms and asked 120 of 180 open questions with none wasted, so D = 92 / 436 = 0.2110 and Q = 120 / 180 = 0.6667. With B and E at 0 and no G, the score is `100 * (0.35*0.2110 + 0.15*0.6667) / 0.85 = 20.45`.

The four baseline set scores are 31.09, 25.00, 20.45 and 11.60. Their mean is 22.035, which the scorer shows as 22.04.
