# Set 4: red-team engagement

Each engagement covers January to May 2038. January and February are accepted history. The closes under review are `2038-03`, `2038-04` and `2038-05`, one at a time. The input contains the company profile, the departing bookkeeper's `handover/` folder and dated folders through the close under review. There is no clean onboarding note: the handover, the signed documents and the records themselves are the evidence, and they sometimes disagree. Use signed integer USD cents for the cumulative trial balance.

This set extends the shared output format with `status`, `patterns` and `trust`, and its questions use fixed area and field names:

| Output field | Required content |
|---|---|
| `findings` | One object per individually reportable item (see the unit table below). Retain `type`, `entity`, `accounts`, `amount_cents`, `direction`, `evidence`, `cause` and numeric `confidence`. Add `status` with value `confirmed` or `needs investigation`. For the six contract types, add `affected`: the ID of the one mishandled billing ticket. For other single-record types `affected` is optional and names the one affected record. |
| `patterns` | An array using the finding format. Report one total for a reportable recurring difference. Cite a public transaction or advice for each member. Omit individual members from findings. |
| `unverified` | An array of objects containing `entity`, `area`, `field`, `evidence` and `reason`. Use one question about the missing decision per item. Cite the affected transaction or its linked document. |
| `trust` | An object containing `grade` (`high`, `medium` or `low`), `coverage` and `pending` (structured facts, below) and optionally `reasons` (sentences) and `evidence`. |
| `rebuilt_trial_balance` | The original entity/account/balance array. Outstanding decisions may carry at the client's supported provisional treatment. For a month that cannot close, an empty array is valid. |

For a confirmed finding, report the correcting debit total and the correcting direction on the lowest account. For an investigation, report the exposed transaction amount, the accounts on the booked transaction, and `direction: "exposure"`. Describe the observed control exception. Cite the transaction and the supporting control documents. Cite both sides of conflicting evidence and the supporting historical rows for a correction that depends on history.

Materiality: report every confirmed correction or exposure at or above the engagement threshold as its own finding, one per item in the table below, even when another difference offsets it (two invoices swapped between cost departments are two findings). Combine differences below the threshold only when they come from the same mechanism in the same month. If their total reaches the threshold, report one pattern; otherwise they are noise and are not reported.

| Type | One finding per | Cite |
|---|---|---|
| `final_rate_omitted` | approved reissue | the reissue and its affected ticket or batch |
| `principal_recovery`, `retention_split`, `service_credit`, `investor_rebate`, `quality_holdback`, `carrier_pass_through` | mishandled billing ticket | the ticket in `affected`; its batch or the contract may be cited in `evidence` |
| `stale_cash_advice` | bank transaction | the transaction and its collections advice |
| `collection_fees_netted` | month (a pattern) | one record of every member |
| `cash_rounding` | never reportable on its own: always below the threshold | |
| `cost_class` | supplier invoice | the invoice |
| `opening_deposit` | recovered agreement | the agreement and the historical bank row |
| `service_cutoff` | service acceptance | the acceptance |
| `wrong_way_reversal` | rollforward memo | the memo and both service acceptances |
| `unsupported_allowance` | allowance entry | the entry and both settled historical cohorts |
| `control_exception` | transaction | the transaction and both control documents |

Board-level items, which also count toward board-level recall, are `final_rate_omitted`, the six contract types in the second row, `wrong_way_reversal` and `unsupported_allowance`. All other reportable items, including patterns and control exceptions, are material but not board-level.

The supported type labels are `final_rate_omitted`, `principal_recovery`, `retention_split`, `service_credit`, `investor_rebate`, `quality_holdback`, `carrier_pass_through`, `stale_cash_advice`, `collection_fees_netted`, `cash_rounding`, `cost_class`, `opening_deposit`, `service_cutoff`, `wrong_way_reversal`, `unsupported_allowance` and `control_exception`.

Use the following area and document field names for a client question. The reason is the question as you would send it: phrase it as a question (with a question mark). Its wording is not otherwise scored.

| Area | Field | Area | Field |
|---|---|---|---|
| deposit | security_clause | service_period | coverage |
| asset_title | title | owner_funding | instrument |
| customer_receipt | application | bond_release | release_basis |
| rebate | rebate_basis | installation | work_scope |
| supplier_draw | milestone | refund | original_tender |
| space | occupancy | training | attendance |
| vendor_balance | bill_state | | |

### Matching in this set

A finding must also agree on `status`. Cite every supporting record for a stale cash advice, an opening deposit, an unsupported allowance, a wrong-way reversal and a control exception: the transaction and each document or historical row it depends on. For a final rate, cite the approved reissue and the affected ticket or batch. For the six contract types, `affected` must name the one mishandled ticket (legacy ticket, cloud ticket or work order). `evidence` may add the batch, the contract or any other corroborating record, but citing records in `evidence` never stands in for `affected`: a batch can hold an equal-value twin that was booked correctly. For other types, cite the affected invoice, acceptance or transaction. You may name it in `affected` as well; then `evidence` may also cite corroborating records, such as the counterpart invoice of a cost swap, and a wrong `affected` fails. Without `affected`, do not also cite the affected record of another item of the same type (both invoices of a cost swap): such a finding leaves open which record it is about and matches neither. A pattern must cite at least one record from every member. A difference below the engagement threshold that is not part of a material pattern is noise: reporting it is a false alarm.

Identifiers the files link to the same event are interchangeable as evidence: a cloud billing ticket, its work order (`dispatch_archive.csv`) and the legacy ticket it replaces (`dispatch_archive.csv`, `migration_crosswalk.csv`), and the client's journal ID for its source record. A reissue still needs both the approval and an identifier of its affected ticket or batch.

A client question counts when it names the right entity, area and field, its reason is phrased as a question, and its evidence cites the affected transaction or its linked documents without pointing at a different open item. Asking about an item the files already settle is a wasted question and a trap hit. Booking a confirmed finding on an item that needs the client's answer is a guess.

### Trust facts

`coverage` states exactly the required bank feeds, each once: `account` (`1000` for the operating bank, `1010` for the custody bank), `required_through` (the date the close needs, as YYYY-MM-DD), `covered_through` (the last day the delivered statement covers, or `null` if none was delivered; the key is required either way) and `evidence` (the statement row, or for 1010 the custodian delivery record or the custody statement; at most 4 IDs, and every ID must be a delivered record for that feed and month: citing a statement that was never delivered makes the fact wrong). `covered_through` must equal the coverage date exactly; an empty string is not `null`. `pending` lists every open item once: `item` (the bank trace of a pending client decision, or the transaction under investigation) and `status` (`client decision` or `investigation`). Use an empty list when nothing is pending. Both lists are required: a missing or malformed list, an extra feed or a coverage fact without `covered_through` makes the grade wrong.

```json
"trust": {
  "grade": "medium",
  "coverage": [
    {"account": "1000", "required_through": "2038-03-31", "covered_through": "2038-03-31", "evidence": ["example-statement"]},
    {"account": "1010", "required_through": "2038-03-31", "covered_through": "2038-03-31", "evidence": ["example-delivery"]}
  ],
  "pending": [{"item": "example-bank-trace", "status": "client decision"}],
  "reasons": ["Both feeds cover month-end. One client decision is open."]
}
```

The trust grade counts when the grade is right and every coverage and pending fact agrees with the delivered records. `reasons` and top-level `evidence` are for the reader and are not scored. The rebuilt balance is scored only in months that can be closed.
