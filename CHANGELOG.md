# Changelog

## 0.2.1 (2026-12-05)

This release closes the gaps found by the AI-assisted second review of 0.2.0 in docs/SECOND_REVIEW.md. It changes scoring rules, the staged instructions and the set 3 onboarding notes. An answer that relied on one of the closed gaps scores lower under 0.2.1. Answers that follow the documented rules score the same, and so do the oracle and the reference baseline. CONTRIBUTING.md would call for 0.3.0 for a scoring change. The release owner chose a patch number because 0.2.0 was not published before this review.

Every case the review describes is a regression test in `tests/test_second_review.py`.

### Blocking findings

1. **Brought-forward items in set 3.** The scorer now keeps one record per item in `exports/open_items.csv`: entity, area, field, and the IDs that identify it. Those IDs are the bank trace, any document, and the client's journal ID for either from this or any earlier month. A question is neutral only when it is a genuine follow-up to one carried item. It must name that item's entity, area and field, be phrased as a question and cite only that item's records. Only one follow-up per item is neutral. A current question that also cites a carried item's record no longer earns credit. In `field-13-d3/2036-09`, an unrelated question about a training invoice now costs one with or without July's trace added. A follow-up citing only July's journal ID `N9E4FC95DCC66` is neutral, like one citing trace `NCF9C36FFE4EB`. A valid current question that also cites the old trace is an over-ask. The test also checks every carried item in all 40 dev closes that have them (180 items).
2. **Designated affected ticket in set 4.** The six contract types (`principal_recovery`, `retention_split`, `service_credit`, `investor_rebate`, `quality_holdback`, `carrier_pass_through`) now require a new text field, `affected`. It names the one mishandled billing ticket: legacy ticket, cloud ticket or work order, with aliases resolved. `evidence` may add the batch, the contract or the twin as corroboration, but it never stands in for `affected`. The field is defined in `closebench/specs/set4.md`, which is part of every staged set 4 prompt, and in docs/SCORING.md and TASKS.md. The test repeats the review's sweep over all 24 dev contract findings. The twin alone, both twins in `evidence` without `affected`, and `affected` naming the twin each fail 24/24. `affected` naming the right ticket, with the twin cited in `evidence`, passes 24/24. A rate reissue keeps its approval-plus-ticket-or-batch rule, and a pattern keeps its every-member rule.
   - **Same gap, other types (not in the review).** Citing both invoices of a `cost_class` swap on both findings earned 2/2 without saying which invoice moved which way. For every other single-record set 4 type, a finding that also cites the affected record of another item of the same type now matches neither. In `book-12-d2/2038-04` that answer now scores two misses and two false alarms. The oracle still scores 100.00, so no answer-key item cites another same-type item's main record.
3. **Release hygiene: the owner's decision, no history rewrite.** The release owner decided to keep the history as it is. It keeps:
   - the `Co-Authored-By` trailers that name the AI model, as honest AI attribution;
   - the maintainer's name in the citation, contribution guide, data-license attribution and archived reviews;
   - the public organizations named in related work and in the archived reviews.

   The e-mail exclusion is scoped to allow the author's GitHub noreply address and these co-author trailers. Historical placeholder author addresses under invalid domains stay as they are.

### Should-fix findings

- **Malformed or self-contradictory trust blocks.** A missing or malformed `coverage` or `pending` list now survives normalization as invalid. Before, it became an empty list. Such a list fails the grade, so `"pending": "unknown"` no longer passes as "nothing pending", and neither does omitting `pending`. `coverage` must state exactly the required feeds, so an extra row such as a made-up account 9999 fails. Each coverage fact must contain the `covered_through` key, with `null` when no statement was delivered. The spec, docs/SCORING.md and TASKS.md say so. Tests cover `book-9-d4/2038-03` and `book-10-d5/2038-05`.
- **Original should-fix 1, carried items (now complete).** Covered by blocking finding 1 above. Extra unrelated evidence makes a follow-up an over-ask, and the client's journal ID for a carried trace counts as that trace in any month.

### Minor findings

- **Q measures the identified decision.** The README now says directly that Q does not evaluate whether a client could act on the sentence. The participant instructions still ask for the specific question.
- **Group totals versus bad members.** `closebench/scoring.py`, `closebench/specs/output.md` and docs/SCORING.md now separate the two cases. A group with invalid structure, a nonpositive member amount or inconsistent totals is one false alarm. Once the amounts add up, each member is checked on its own, so a member with malformed evidence is one false alarm and the others still score. A test covers the two-discharge example in `field-9-d4/2036-09`: one match, one miss and one false alarm.

### Measured on 0.2.1

- Tests: 90 pass (`python -m unittest discover -s tests -t .`), up from 75.
- Oracle: 100.00 on every set of the full dev split.
- Reference baseline: 21.51 (set 1 31.09, set 2 25.00, set 3 20.45, set 4 9.51), unchanged from 0.2.0. The baseline's questions cite only current traces, it reports no contract-type findings and it always states both trust lists.
- Leak check: passes on the full dev staging (72 tasks), with a separate `agent check`, and on a three-per-set sample with sample seed 1. The staged set 4 prompts contain the `affected` rule, and all 20 staged set 3 onboarding notes contain the follow-up rule.
- Dev data: only `onboarding.md` changed, in all 20 set 3 companies. Answer keys and every other generated file are byte-identical. `tests/dev_fingerprints.json` is regenerated for set 3.

### Format changes

- Set 4 findings of the six contract types need `affected` (a text field). It is validated like the other text fields: a non-text value makes the finding malformed.
- Set 4 `trust.coverage` and `trust.pending` are required lists, and every coverage fact needs the `covered_through` key.

## 0.2.0 (2026-12-05)

This release changes the scoring rules, the staged instructions and the generated set 3 and set 4 data, so 0.2.0 scores are not comparable with 0.1.0 scores. The six practice-round rows on LEADERBOARD.md keep their original 0.1.0 scores and are labelled as such. They have not been rescored.

Every change below answers a finding of the AI-assisted answer-key review of 0.1.0 in docs/ANSWER_KEY_REVIEW.md. Each observed false positive and false negative from that review is a regression test in `tests/test_review_cases.py`.

### Blocking findings

1. **Unit of a finding.** The unit is now one finding per source record, stated in the staged instructions with examples: a "One finding per" column in the set 3 onboarding notes, a unit table in `closebench/specs/set4.md`, and a rule in `closebench/specs/output.md`. A finding may instead group several records of one type that share entity, accounts and direction, if it lists each one in `members` with its own `amount_cents` and `evidence` and the members add up to the total. The scorer splits a group into its members (`closebench/scoring.py`). The set 4 engagement letter no longer conflicts with the key: items at or above the threshold are reported one by one even when they offset, and only smaller same-mechanism differences are combined into a pattern.
2. **Linked evidence.** Records that the public files document as the same event are accepted in place of each other. Set 3: the client's journal ID for its source, an affiliate acceptance for its recharge, a final recovery notice for its facility's charge-off line, and an acceptance certificate or award for its contributor delivery. Set 4: a cloud ticket, its work order and the legacy ticket it replaces, and the client's journal ID for its source. A reissue still needs both the approval and an identifier of its affected ticket or batch.
3. **Trust grade.** The set 4 trust grade is scored on structured facts checked against the delivered records: `coverage` (each required bank feed with its required and actual coverage and the record that shows it) and `pending` (each open client decision and investigation with its status). The keyword checks on `reasons` are gone; `reasons` and top-level trust `evidence` are advisory. The key stores the facts under `trust.coverage` and `trust.pending`.
4. **Client questions.** A question is scored on structured fields: `entity`, `area` and `field` name the missing decision, and the cited records tie it to exactly one open item. Set 3 gains `field` (`payer`, `purpose`, `earning_event`) and now checks `area`. The topic word lists are gone in both sets; the only wording rule is that `reason` must be phrased as a question (contain a question mark). The prose is otherwise not judged, and the docs say so.
5. **Training delivery.** Set 3 training invoices carry a `delivered` day, and the onboarding notes state that training invoices are issued only after the course is delivered. The generator's recognition on the invoice date is unchanged and now follows from the records.

### Should-fix findings

1. **Unresolved items brought forward.** Set 3 months from August on include `exports/open_items.csv`, listing questions from earlier closes that the client hasn't answered. The instructions say to leave them out; a repeated question about one of them neither earns nor costs.
2. **Compound entries.** Documented rather than changed. Detection checks a compound correction's account set, direction and debit total, not its split across accounts; only the exact trial balance tests the split. Requiring per-account amounts would change the finding format for every set, so it is left for a later version.
3. **Diagnosis versus correction.** Documented rather than changed. Within a shared family (the two refund labels, the two cutoff labels) the label isn't scored; detection credits the correction. The correcting direction already separates a duplicated refund from an omitted one.
4. **Materiality.** Sets 1 to 3 now state that every difference is reportable whatever its size. Set 4 states the threshold rule and lists the board-level types (`final_rate_omitted`, the six contract types, `wrong_way_reversal`, `unsupported_allowance`); patterns and control exceptions are material but not board-level. Set 1 names its board-level types (`payout_as_revenue`, `annual_revenue_early`).
5. **Baseline figure.** The README opening said 22.62 while the measured 0.1.0 baseline was 22.04. Every document now uses the measured 0.2.0 figure, 21.51.
6. **Practice-round scope.** LEADERBOARD.md limits the r1 conclusions to the eight tasks observed, marks the audit and reveal chronology as the maintainer's attestation, and explains the grouping difference in the set 3 membership task.
7. **Question spam and partial runs.** The README and docs/SCORING.md now give the population and denominator: asking about every set 4 route nets Q = 0 pooled over dev, while a single month can keep partial credit (3/7 in book-5-d5, April 2038; 16 of 36 dev months score above zero on their own). A sampled batch that covers all four sets does get a headline.

### Minor findings

1. **Currencies and completeness.** The README now calls USD the reporting currency and names the deliberate exceptions: set 1's EUR bank, set 3's EUR subsidiary and EUR and CAD reseller invoices, set 4's EUR receipt, set 3's withheld terms and payers, its partial payments and its zero-recovery insolvency.
2. **Wording judge.** The set 3 onboarding notes no longer say a controller judges question wording.

### Measured on 0.2.0

- Tests: 75 pass (`python -m unittest discover -s tests -t .`).
- Oracle: 100.00 on every set of the full dev split.
- Reference baseline: 21.51 (set 1 31.09, set 2 25.00, set 3 20.45, set 4 9.51). Set 4 fell from 11.60 because its naive engine lists no pending items, so its trust grade is now right in 1 of 36 months instead of 6.
- Leak check: passes on the full dev staging (72 tasks) and on a three-per-set sample with sample seed 1.
- Dev data: all 20 set 3 and all 12 set 4 companies changed (onboarding notes, engagement letter, `open_items.csv`, training `delivered` day, answer keys). Sets 1 and 2 are byte-identical. `tests/dev_fingerprints.json` is regenerated.

### Format and count changes

- New optional `members` on findings in every set. Set 3 questions need `field`. Set 4 `trust` needs `coverage` and `pending`.
- Set 4 raw count `low_reason_missing` is now `low_coverage_wrong`; new raw counts `coverage_wrong`, `pending_wrong` and (set 3) `carried_forward`.

## 0.1.0 (2026-12-04)

First public version: four sets, the engine and agent tracks, commit-reveal test rounds and the practice round r1.
