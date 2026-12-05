# Finance onboarding notes

Our parent U1 reports in USD. It owns all of E2, which keeps its books in EUR and provides localization services. The group starts operations in July 2036. Amounts ending in "minor" are integer cents of the stated currency. Round conversions to the nearest cent, with half cents away from zero. A source ID identifies one record. A reference on another system's record describes the same transaction. Dates and signs vary by system.

## Files we send every month

| File | What our finance team uses it for |
|---|---|
| `wire_history.csv` | The bank's trace, entity (desk), currency, value date (DD/MM/YYYY), signed cents, narrative and related document. A negative number is money in. Blank references mean the bank supplied none. |
| `account_letters.csv` | Each letter confirms one desk's opening and closing bank balance in local cents. |
| `office_archive.json` | The register contains the document ref, kind, calendar day and signed minor amount. U1 documents use USD unless a currency or foreign entity is stated. Supplier and buyer identify the parties. Invoice links identify the original charge. Due is the contractual due date. Delivered is the calendar day a training course was completed. Recovery is the estate distribution. An attachment field identifies the signed terms if held. |
| `controller_minutes.csv` | Complete register of approved manual vouchers including entity, day, amount, debit and credit accounts and purpose. The close policy reverses any manual voucher without authorization and supporting documentation. |
| `open_items.csv` | Questions we asked at earlier closes that we have not answered yet: the bank trace, any related document, the area and field of the decision, the provisional account and amount, and the month raised. The cash stays in its provisional account until we answer. |
| `treasury_fix.csv` | Treasury's monthly fix ID and currency. Flow, end and prior-end quotes are USD per EUR times 10,000. Flow is both the dealing rate for the month's transactions and the income statement rate. End is the current closing rate. |
| `client_close/journal.csv` | The entity ledger, including the opening after the prior controller review. Journal ID groups balanced lines. Source is the external record or manual voucher, date is ISO, memo is the description, and debits and credits are positive local cents. |
| Other client close files | The chart maps code to name. Functional balances use local cents. Trial balance has U1 and E2 in USD and a third set of rows for GROUP after eliminations. Both balances use debit-positive amounts and include year-to-date earnings. The cash reconciliation compares statement and local book cents. |
| Legacy feeds | statement_balances, payouts, processor_activity, capital, vendor_bills and vendor_payments CSVs and documents.json are unused legacy interfaces. The native files above carry the activity. |

Training fees are earned on delivery. Training invoices are issued only after the training is delivered: the delivered day on each invoice certifies completion in that month, and the invoice day is the billing date. Apply a credit note against the bill. Keep excess cash in customer credits until applied. An estate closed with zero recovery requires a full write-off. Staff may order professional services without a PO. Expense the invoice at receipt and clear it when paid. Book an unknown receipt to unidentified receipts and an undocumented disbursement to unclassified disbursements. A project reservation stays in advances until its signed terms establish the earning event. A settlement advice discharges its batch. Post an accepted one- or two-cent wire variance to settlement rounding.

E2 bills U1 in EUR when its localization work is accepted. Both entities recognize the charge at that month's flow rate or its equivalent in their own currency. The invoice and acceptance are separate records for one service. U1 remeasures its cumulative EUR payable at each close. Translate E2 assets and liabilities at the closing rate and its capital at the subscription rate. Translate each month's income and expenses at that month's flow rate, carrying earlier months in USD as already translated. Take the balancing change to the translation reserve. In GROUP eliminate E2's receivable against U1's payable, E2's service income against U1's service expense and U1's investment against E2's capital. The parent's exchange gain or loss remains in earnings.

## Operating files

| Business and file | Meaning and policy |
|---|---|
| Brand · `dock_workbook.csv` | Sheet is the warehouse tab. Slip is the movement ID, local_date is DD/MM/YY, counterparty is dock or channel, sku is the item. Inbound units are received on supplier terms at unit_value. Dispatch units earn the unit selling price. Each unit costs $13. Channel charges are fees paid from settlement proceeds. Returned units are negative and original is the dispatch slip. Restock saleable returns at cost and refund the unit selling price. We are principal in all three stores. The warehouse sells in cases of 24 on next-month terms. In dock_count.csv the count_ref identifies the signed count, sku the item and opening, received and counted the units. |
| Software · `activation_pages.json` | Each page contains activated license items. Key is the activation ID, activated is YYYY plus day of year, and partner is the reseller. Invoice face and retained share are in the invoice currency. The reseller buys the delivered license at face less its share. Settlement is in USD at the contractual usd_bps rate. Round once per net activation. |
| Lender · `servicing_cycle.csv` | The servicer's comma-delimited cycle statement gives the line ID, facility, first and last interest-bearing days of the month, vintage, principal in cents, annual basis points, disposition, assessed late fee and cash collected. Funding uses cash once. Use simple ACT/365, include both listed days and round once per facility per statement. Accrue penalties when assessed. Carry unpaid accrued interest. A final charge-off writes off remaining principal and interest with zero recovery. The bank sweep nets advances against collections. In recovery_notices.csv, notice identifies the final decision for the facility. Decision_date, disposition and recoverable_minor give its effective date, legal outcome and expected recovery. |
| Membership · `till_detail.csv` | Receipt, member, action, MM-DD-YY, dollar value and original authorization. Gift loads are liabilities. A box paid by card releases the redeemed amount. A box paid in cash allocates 5% of the price to points, rounded down to cents. The rest is earned at delivery. Reward boxes release those points at their allocated dollar value. Daily cash subtotals appear between dates and the tender total recaps the month. |
| Studio · `custody_moves.csv` | Hash is the network transfer ID, block_day is YYYYMMDD, coin is the token and whole_tokens is the signed movement. Accepted work earns tokens at the dealing quote. Counterparty names the recipient or client. Contributor deliveries pay vested services in kind. A desk sale converts tokens to a bank settlement at the dealing quote. |
| Studio · `award_terms.csv` and `custody_marks.csv` | An award pays monthly_units of the stated coin on each vest_day from first_vest through final_vest. Contributor names the payee. In service_acceptance.csv the certificate links the award and contributor to the acceptance date and status. Delivery_hash links to custody. Value expense at the current dealing quote. The custodian statement identifies coin, opening and closing whole units, and intramonth and closing USD cents per coin. Mark each token holding to closing fair value through earnings. |
| Practice · `encounters.csv` and `payer_advice.csv` | The claim ID links treatment day, payer and gross dollar charge to the separate advice ID, adjudication day, allowed cash, contractual adjustment and status. Both dates are DD-Mon-YY. The service agreement guarantees the billed amount until binding final adjudication. Its adjustments are recognized on that date as contra-revenue (account 5400). The patient owes no balance after final payment. |

## What to return

Use the standard CloseBench engine arguments and findings.json format. Rebuild all three USD balances. Each confirmed correction names its affected entity or translated reporting package. The automatic effect on GROUP is part of the rebuilt balance. Cite the operating record, bank trace, manual voucher or treasury fix that supports the entry. A record we link to the same event also counts: the affiliate acceptance for its recharge, the recovery notice for its facility's charge-off line, the acceptance certificate or award for its contributor delivery, and our journal ID for the record it posts. Report the total debits of the correcting journal in USD cents and the correction direction on the lowest account number.

**One finding per source record.** The unit column below names the record. Two errors of the same type on two records are two findings, even when one journal could correct both. Every difference counts, whatever its size. If you prefer to report several records of one type in one entry, list each one in `members` with its own `amount_cents` and `evidence`. The members must add up to the entry's `amount_cents`, and they are scored one by one.

If an answer depends on information only the client holds, put the item in `unverified` as a question to us. Leave the cash in its provisional account and do not book a finding on it: that counts as a guess. Each question needs `entity`, `area`, `field`, `evidence` and `reason`:

| Open item | Provisional account | area | field | Cite |
|---|---|---|---|---|
| Receipt with no identified payer | 2100 | `receipt` | `payer` | the bank trace |
| Disbursement with no stated purpose | 1990 | `payment` | `purpose` | the bank trace |
| Project reservation without signed terms | 2110 | `terms` | `earning_event` | the reservation document and its bank trace |

`area` and `field` name the decision you need, and the cited records tie it to one item. Do not cite records of a different open item. `reason` is the question as you would send it; it must be phrased as a question (with a question mark) but its wording is not otherwise scored. Items listed in `open_items.csv` are already with us: leave them out. A repeated question about one of them neither earns nor costs anything only if it is a follow-up to exactly that item: it names that item's `entity`, `area` and `field`, is phrased as a question and cites only that item's own records (its bank trace, its document, a record the files tie to either such as a reservation's signed-terms reference, or our journal ID for any of these from any month). One such follow-up per item is neutral. Whether a question is neutral is decided on these structured fields and the cited records; the prose in `reason` is not read beyond the question mark. A question that cites a brought-forward record together with anything else is not a follow-up, and a question about a current item that also cites a brought-forward record does not identify one item: both are unnecessary questions. A question about anything else that is not an open item is an unnecessary question and costs credit.

| Finding type | Meaning | One finding per |
|---|---|---|
| receivable_not_written_down | A final loss remains in trade receivables. | final insolvency notice |
| credit_note_omitted | An issued customer credit is missing. | service credit |
| marketplace_fees_netted | A channel fee was deducted from sales. | dispatch slip |
| return_revenue_omitted | The refund for an accepted return is missing. | return slip |
| return_stock_omitted | Saleable returns were left out of stock. | return slip |
| reseller_gross_revenue | Sales include the reseller's retained share. | activation key |
| interest_not_accrued | The lender omitted earned interest. | servicing line |
| bad_loan_at_face | A charged-off principal balance is still collectible in the books. | servicing line |
| gift_card_revenue | A gift card issue was recognized as sales. | gift load receipt |
| loyalty_revenue | Revenue includes the share allocated to reward points. | cash box receipt |
| vesting_expense_omitted | Earned contributor tokens are missing from expense. | contributor delivery |
| intercompany_mismatch | An entity posted an incomplete affiliate charge. | affiliate recharge |
| wrong_translation_rate | The reporting package used a stale closing rate. | treasury fix (one per month) |
| payer_shortfall | The payer's final contractual adjustment remains in receivables. | payer advice |
| unsupported_manual_journal | A manual entry lacks authorization and support. | manual voucher |
| duplicate_bill | One supplier invoice was entered twice. | supplier invoice |

For example, two gift loads of $131.00 and $60.00 booked as sales are two `gift_card_revenue` findings, one per receipt. Two final charge-offs on two servicing lines are two `bad_loan_at_face` findings, even though both credit 1120 and debit 5100. Either pair may instead be one entry with two `members`.
