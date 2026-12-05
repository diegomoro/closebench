# Scoring

CloseBench scores each set from 0 to 100, then averages the four set scores into one headline. Everything is mechanical. A findings file is compared with the planted answer key, and no model or person judges the output. The code is in `closebench/scoring.py`, and each set's own matcher lives under `closebench/sets/`.

## Matching a finding

A reported finding matches a planted error when all of these agree:

- the entity
- the complete set of accounts the correcting entry touches
- the direction (`debit` or `credit` on the lexicographically smallest account)
- the type family
- the amount, within one cent
- at least one evidence ID, shared with the answer key (in sets 3 and 4, an ID the public files link to the same event also counts; see below)

The unit is one finding per source record: one invoice, receipt, ticket, servicing line, voucher and so on. Sets 3 and 4 list the record for each type in their staged instructions. Two errors of the same type on two records are two findings, even when one journal could correct both and even when they offset each other. A participant may instead report several errors of one type that share the entity, accounts and direction as one grouped finding with a `members` list, each member giving its own `amount_cents` and `evidence`. When the members add up to the group's `amount_cents`, the scorer splits the group and scores each member as a separate finding. A combined entry without members is the wrong unit and matches nothing; a group whose members don't add up (or has a member without a positive integer amount) is one false alarm. Once the amounts add up, each member is checked on its own, so a member with malformed evidence is one false alarm while the other members still score.

For a compound correction (three or more accounts), detection checks the account set, the direction on the lowest account and the debit total. It does not check how the total splits across the accounts: a report that splits a $2,700 price adjustment as $1 billed and $2,699 retained, instead of $2,558.25 and $141.75, still earns detection credit. Only the exact rebuilt trial balance (E) tests the split, and E is scored for the month as a whole, not per finding.

Evidence is capped. A finding or question may cite at most 12 IDs and a pattern at most 40 (the largest planted item cites 7, and the largest set 4 pattern 29). An item over its cap is treated as malformed, so it can only be a false alarm. Without the cap, citing every ID in the month would satisfy the shared-ID rule.

The wording of `cause` and the `confidence` value don't affect the match, but both must be there: a non-empty `cause` and a numeric `confidence` from 0 to 1. A report without them never matches. Each report can match at most one error. Every report that matches nothing is a false alarm, and that includes a second report of an error already matched and a report of a decoy (a correct entry that only looks wrong).

Some rules differ by set:

- **Sets 1 and 2.** `cutoff_early` and `cutoff_late` share a family. In set 1 the two refund labels share one too. Every other label is its own family. Within a family the label isn't scored, so D credits the correction (accounts, direction, amount), not the diagnosis: a duplicated refund reported as `refund_omitted` still matches if the correcting entry is right. Every difference is reportable in these sets, whatever its size; set 1's "harmless" label (for example a $1.85 network fee) affects nothing but the scoreboard breakdown.
- **Set 3.** Some items can't be settled from the files and need a question to the client in `unverified`. A confirmed finding on such an item, or a finding that books its amount out of the provisional account, is a guess. Linked IDs that count as the same event: the client's journal ID for its source record, an affiliate acceptance for its recharge invoice, a final recovery notice for its facility's charge-off line, and a service acceptance certificate or award for its contributor delivery.
- **Set 4.** The `status` (`confirmed` or `needs investigation`) must also match. Some types must cite every supporting record, not just one (stale cash advice, opening deposit, unsupported allowance, wrong-way reversal, control exception). `final_rate_omitted` must cite the reissue plus the ticket or batch. The six contract types must name the one mishandled ticket in a separate `affected` field; the batch and contract may be cited in `evidence`, but evidence never stands in for `affected` (since 0.2.1: citing a ticket and its equal-value twin no longer earns credit). Every other type must cite its main record. It may name that record in `affected`; then `evidence` may also cite corroboration such as the counterpart invoice of a cost swap, and a wrong `affected` fails (since 0.2.2). Without `affected`, it must not also cite the main record of another item of the same type, because such a finding doesn't say which record it is about. Linked IDs that count as the same event: a cloud ticket, its work order and the legacy ticket it replaces (cloud export, `dispatch_archive.csv`, `migration_crosswalk.csv`), and the client's journal ID for its source record. A pattern must cite at least one record from every member. Every item at or above the engagement threshold is reported on its own, even when another offsets it. A difference below the threshold that isn't part of a material pattern is noise, so reporting it is a false alarm. `cash_rounding` only ever shows up as that kind of noise.

Board-level means the two revenue types `payout_as_revenue` and `annual_revenue_early` in set 1, a correcting debit of $10,000 or more in sets 2 and 3, and in set 4 the types `final_rate_omitted`, the six contract types, `wrong_way_reversal` and `unsupported_allowance`. Set 4 patterns and control exceptions are material but never board-level.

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
| `trust_months`, `trust_right` | set 4 months, and months with the right trust grade and correct coverage and pending facts |
| `invalid_output`, `invalid_balance` | flags for malformed output (see below) |

A question counts in sets 3 and 4 when its `entity`, `area` and `field` name the right decision, its evidence ties it to exactly one open item (set 3: every record the item lists; set 4: at least one of the item's records), and its `reason` is phrased as a question, with a question mark. The wording of `reason` is not otherwise scored: the structured fields are the question. So a question-marked reason that says something unhelpful still counts if its fields are right, and a well-written question with the wrong `field` does not.

An unnecessary question in set 3 is any `unverified` entry that matches no open item, except a follow-up to one item listed in `exports/open_items.csv` (asked at an earlier close and still with the client), which neither earns nor costs. A question is a neutral follow-up when it names that item's entity, area and field, is phrased as a question and cites only that item's own records: its trace, its document, a record the files tie to either (since 0.2.2, a reservation's signed-terms reference from the office register), or the client's journal ID for any of these from any month. This is decided on the structured fields and cited records only; the prose in `reason` is not read beyond the question mark, so an unrelated question whose subject appears only in its prose can still be neutral. A current question that cites any of a carried item's own records, its signed-terms reference included, identifies no single item. One follow-up per item is neutral. Citing a brought-forward record next to an unrelated record, or next to a current item's records, does not make a question neutral or correct. In set 4 it's every wasted question, including questions about trap items the files already settle, so asking a trap question lowers Q. The scoreboard also lists trap questions on their own line as `traps_hit` of `traps`.

A guess loses the credit for asking and also cancels one good question, so it costs twice in Q. That holds even if you also asked about the item, and the question then counts as unnecessary. The guessing report never matches a planted error, so it is also a false alarm in D.

The trust grade in set 4 counts only when the grade is right and the structured facts behind it agree with the delivered records:

- `coverage` states exactly the required bank feeds (accounts 1000 and 1010), each once, with `required_through`, `covered_through` (null when no statement was delivered, but always present) and the records that show it (the statement row, or for 1010 the custodian delivery record or the custody statement). A coverage fact may cite at most 4 IDs, and since 0.2.2 every cited ID must be a delivered record for that feed and month, so an undelivered or invented statement makes the fact wrong. `covered_through` is compared exactly: an empty string is not null.
- `pending` lists exactly the open client decisions (by bank trace, status `client decision`) and the transactions under investigation (status `investigation`). It is an empty list when nothing is pending. A missing or malformed `coverage` or `pending` list makes the grade wrong; it is never read as empty.

`reasons` and the top-level trust `evidence` are advisory. They are kept in the results but not scored. A trust block may state at most 40 coverage or pending facts.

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

Q is a net count. Each well-aimed question earns one; each unnecessary question, each guess and each trap question cancels one. A trap question is also unnecessary, so it cancels two. How much question spam costs depends on how many wasted questions it adds. Over the whole dev split, asking a correct question about every treasury route in set 4 (144 credited questions on open items plus 72 trap questions, each also wasted) nets 144 - 72 - 72 = 0, so Q = 0 for the set, because the counts are pooled over all 36 months. On a single month the same attack can still earn partial credit: 16 of the 36 dev months score above zero on their own (up to 0.5). In book-5-d5, April 2038, asking about all nine routes, with correct questions on the seven open ones, gives 7 credits less 2 wasted questions and 2 trap hits, so Q = 3/7 for that month.

## Set score and headline

```
set score = 100 * sum(weight * component) / sum(weight)
```

The sums run over the components that apply to that set. When all of them apply, sets 1 and 2 divide by 0.70 (D, B, E), set 3 by 0.85 (adds Q) and set 4 by 1.00 (all five).

The CloseBench score is the plain mean of the four set scores, each rounded to two decimals first. Every set counts the same, whatever its number of companies.

## Partial runs

A run that leaves out any set (for example `--sets 1,3`) still reports scores for the sets it ran, but it gets no headline. A run or agent batch that samples fewer companies per set (`--per-set`, `--tasks-per-set`) gets a headline as long as all four sets are present, but that number is noisier and isn't comparable with a full dev or test run. The practice round on LEADERBOARD.md is such a sample: eight tasks, two per set.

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
- set 4 also has a valid grade every month, no month graded too high, correct coverage facts for every month that can't be closed, the right grade for every such month, and unnecessary questions under 10% of questions asked

## Worked example: set 4 baseline

On the dev split the baseline scores 9.51 on set 4. Its pooled counts are:

- 36 found, 205 missed, 0 false alarms
- 0 of 84 board-level errors found
- 0 exact balances in 30 closable months
- 144 open questions, 0 asked, 144 unasked, 0 unnecessary, 0 guesses
- the right trust grade, with correct coverage and pending facts, in 1 of 36 months (it always grades low and lists nothing pending, so only a low month with no open item counts)

The components:

```
D = 2*36 / (2*36 + 205 + 0) = 72 / 277 = 0.2599
B = 0 / 84                             = 0
E = 0 / 30                             = 0
Q = max(0, 0 - 0 - 0 - 0) / 144        = 0
G = 1 / 36                             = 0.0278
```

Set 4 has all five components, so the weights add up to 1.00:

```
100 * (0.35*0.2599 + 0.15*0 + 0.20*0 + 0.15*0 + 0.15*0.0278) / 1.00
= 100 * (0.0910 + 0.0042)
= 9.51
```

Set 3 shows how the divisor changes. The baseline found 46 of 390 with no false alarms and asked 120 of 180 open questions with none wasted, so D = 92 / 436 = 0.2110 and Q = 120 / 180 = 0.6667. With B and E at 0 and no G, the score is `100 * (0.35*0.2110 + 0.15*0.6667) / 0.85 = 20.45`.

The four baseline set scores are 31.09, 25.00, 20.45 and 9.51. Their mean is 21.5125, which the scorer shows as 21.51.
