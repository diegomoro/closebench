> AI-assisted targeted check of CloseBench 0.2.1 (commit 8a7c710), kept as written.
> The fixes landed in 0.2.2: see CHANGELOG.md for each finding and tests/test_third_check.py for the regression cases.

# CloseBench 0.2.1 third check

**Verdict — publish after the listed blocking fixes.**

Offline review of local master at `8a7c710`, December 5, 2026. All 90 tests passed. The oracle scored 100.00 in each set across 216 fresh dev company-months, with zero engine errors. Full dev staging and a separate `agent check` both passed for 72 tasks. The three scoring blockers below were reproduced by changing copies of the fresh oracle submissions and running the normal prediction loader and month scorer. All other sections of each submission retained their oracle values.

## Blocking

1. **Set 3 penalizes a follow-up for citing the exact signed terms the client needs to send.** In `field-13-d3/2036-09`, July reservation `NF39C4629F4A6` has bank trace `NAA46F5E2A48F`. Its July public office register names `N3CF1967144BD` as its `terms_reference` and shows the attachment is missing. I asked for those signed terms to determine when the $3,110 fee was earned. Citing the reservation and trace left Q at 3/3. Adding the terms reference to the same evidence list cost one over-ask and reduced Q to 2/3. In the reverse test, adding July's terms reference to September's current reservation question kept Q at 3/3. Adding July's reservation ID instead correctly reduced Q to 1/3. Across all 40 dev closes with carried items, the scorer penalized **60 of 60** carried reservation follow-ups with their own terms references. It accepted the current question with earlier reservations' terms references in **40 of 40** closes. Extend the identifiers for each reservation in `closebench/sets/s3/score.py` using the as-of-close office register. Keep the current requirement for the reservation and bank trace. Test both directions.

2. **Set 4 rejects two correct invoice corrections when the controller cites the counterpart to explain the swap.** In `book-12-d2/2038-04`, signed invoice `012-04-V0` is $764.52 of office supplies posted to 6100. Invoice `012-04-V1` is $764.52 of field service posted to 6200. The first correction credits 6100 and debits 6200. The second reverses that direction. I reported two findings, each naming its own invoice and correction in the cause. With one invoice in each evidence list, detection was 6/6. Adding the counterpart invoice to each list produced 4/6, two misses and two false alarms. Even explicitly setting each finding's `affected` to its own invoice yielded the same penalty. This rejected **54 of 54** separately designated corrections across 27 dev closes. Conversely, swapping the two `affected` values while citing only the correct invoice in each evidence list still earned 6/6 in the example.

   **Change the unrequested rule.** For these single-record findings, honor a supplied `affected` ID or its public alias and allow the counterpart as corroboration. Keep the existing single-invoice form valid when it identifies one record. Two undifferentiated invoices without a designation should still fail, as should an explicitly wrong designation. This preserves the protection against guessing both sides and lets a controller document why the total expense still ties.

3. **Set 4 makes the mishandled contract ticket predictable from its identifier.** In all **24 of 24** dev contract findings, across all six contract types, selecting the lower of the two distinct ticket IDs in the public `client_close/enterprise_allocations.csv` earned the board point. Selecting the higher ID lost it in 24/24. Both variants cited both IDs. The selection used no account or amount. This test isolates ticket identification with the rest of the finding held correct. For example, the April holdback in `book-5-d5` actually has different receivable postings of 880,000 and 825,000 cents. A controller can use those allocations to distinguish the tickets. The generator always applies the error to ticket index zero in `closebench/sets/s4/operations.py`, so the identifier gives away the same decision. Keep the required `affected` field for the six contract types. Vary which twin is mishandled independently of its identifier and row order, keep both public allocation records accurate, and test that both positions occur and only the misbooked one earns credit.

## Should fix

- **Trust can cite a custody statement that was never delivered.** In `book-10-d5/2038-05`, delivery record `010-05-PKT` says no pages arrived and the public custody statement is absent. With the correct low grade and null coverage date, citing only the nonexistent statement `010-05-CUST` failed G. Citing it alongside the delivery record earned G = 1. In the high month `book-9-d4/2038-03`, adding an invented statement ID to the correct coverage evidence likewise earned G = 1. The coverage checker accepts any matching ID among up to four. Require each ID submitted as proof for a feed to be a supported record for that feed and period, while allowing multiple genuine sources.

## Minor and documented limits

- **An empty string passes for an explicitly missing coverage date.** In the missing-feed case above, `"covered_through": ""` earned G = 1. Omitting the key or supplying a wrong date earned G = 0. Compare the value directly with the expected date or JSON null in `coverage_right` to enforce the published schema.
- **Q can score an unrelated question when the contradiction appears only in prose.** In the September Set 3 example, the training-invoice question with its invoice and the old receipt trace in `evidence` correctly cost one. Moving the invoice ID into `reason` alone and leaving just the old trace in `evidence` made it neutral. This is the published limit of checking the structured decision and a question mark. Describe neutral follow-ups in those terms wherever the release claims to recognize a “genuine” question.
- The README quickstart still says 75 tests. This revision ran 90.

## Prior fixes that held

| Check | Observed result |
|---|---|
| Set 3 carried receipt | The prior trace, its July journal ID, and the pair were each neutral for one follow-up. A duplicate follow-up or a prior journal plus an unrelated invoice cost one. Adding the old journal to a current receipt question cost the match and one over-ask. |
| Set 4 contract designation | In the April holdback, both twins without a designation, the wrong twin designated, and an array naming both each reduced board recall from 3/3 to 2/3. Correct designation with both cited kept 3/3. A sole correct ticket in evidence without the required field failed as specified. In all eight applicable May dev closes, the cloud ticket, work order and original legacy ticket each earned full board credit in separate submissions. |
| Set 4 trust lists | An extra fabricated feed, omitted pending list, string pending list and list with a non-object each lost G in a high month. A duplicate pending item or wrong status lost G in a low month. Reordering valid rows and citing the genuine delivery notice alone retained G. |

## Release hygiene

The two commits in `86f017c..8a7c710` changed 20 distinct paths. I checked the paths, added content, commit messages, authors and committers. No committed path in the range fell under `private/`, `keys/`, `results/`, `tasks/` or `closebench-data/`. I found no machine-local paths, private company names or email addresses in the added file content. Commit metadata used the author's GitHub noreply address and the AI co-author trailer address only.

A literal zero-company-name check has public-reference exceptions. The added changelog and archived second review name GitHub, and the archived review spells out the co-author provider's domain in prose. The 0.2.1 changelog records the owner's allowance for public attributions and archived references. These strings remain visible in this range. The check covered the requested diff and its two commits. All generated data, oracle copies and fixtures used for this review were local scratch data. No official-round key or repository private directory was opened.

