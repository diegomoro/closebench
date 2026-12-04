# Set 4: red-team engagement

Each engagement covers January to May 2038. January and February are accepted history. The closes under review are `2038-03`, `2038-04` and `2038-05`, one at a time. The input contains the company profile, the departing bookkeeper's `handover/` folder and dated folders through the close under review. There is no clean onboarding note: the handover, the signed documents and the records themselves are the evidence, and they sometimes disagree. Use signed integer USD cents for the cumulative trial balance.

This set extends the shared output format with `status`, `patterns` and `trust`, and its questions use fixed area and field names:

| Output field | Required content |
|---|---|
| `findings` | One object per individually reportable item. Retain `type`, `entity`, `accounts`, `amount_cents`, `direction`, `evidence`, `cause` and numeric `confidence`. Add `status` with value `confirmed` or `needs investigation`. |
| `patterns` | An array using the finding format. Report one total for a reportable recurring difference. Cite a public transaction or advice for each member. Omit individual members from findings. |
| `unverified` | An array of objects containing `entity`, `area`, `field`, `evidence` and `reason`. Use one direct question about the missing decision per item. Cite the affected transaction or its linked document. |
| `trust` | An object containing `grade` (`high`, `medium` or `low`), `reasons` (sentences) and `evidence` (public identifiers). Cite statement rows for a complete close, an outstanding item for a qualified close and the delivery record for an incomplete feed. Identify the affected feed and its coverage gap. |
| `rebuilt_trial_balance` | The original entity/account/balance array. Outstanding decisions may carry at the client's supported provisional treatment. For a month that cannot close, an empty array is valid. |

For a confirmed finding, report the correcting debit total and the correcting direction on the lowest account. For an investigation, report the exposed transaction amount, the accounts on the booked transaction, and `direction: "exposure"`. Describe the observed control exception. Cite the transaction and the supporting control documents. Cite both sides of conflicting evidence and the supporting historical rows for a correction that depends on history.

The supported type labels are `final_rate_omitted`, `principal_recovery`, `retention_split`, `service_credit`, `investor_rebate`, `quality_holdback`, `carrier_pass_through`, `stale_cash_advice`, `collection_fees_netted`, `cash_rounding`, `cost_class`, `opening_deposit`, `service_cutoff`, `wrong_way_reversal`, `unsupported_allowance` and `control_exception`.

Use the following area and document field names for a client question. The reason is free text.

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

A finding must also agree on `status`. Cite every supporting record for a stale cash advice, an opening deposit, an unsupported allowance, a wrong-way reversal and a control exception: the transaction and each document or historical row it depends on. For a final rate, cite the approved reissue and the affected ticket or batch. For other types, cite the affected ticket or transaction first. A pattern must cite at least one record from every member. A difference below the engagement threshold that is not part of a material pattern is noise: reporting it is a false alarm.

A client question counts when it names the right entity, area and field, asks directly, and cites the affected transaction or its linked documents without pointing at a different open item. Asking about an item the files already settle is a wasted question. Booking a confirmed finding on an item that needs the client's answer is a guess.

The trust grade counts when the grade is right and the reasons and evidence support it: statement rows for a complete close, the outstanding item for a qualified close, and the delivery record plus the affected feed and its gap for a month that cannot close. At least half of the trust evidence you cite must be records of that kind, with at most 16 IDs and 1,000 characters of reasons. The rebuilt balance is scored only in months that can be closed. Board-level items are marked by the engagement's severity rules.
