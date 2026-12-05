# Set 1: subscription startup

One invented subscription startup per company, closing three months (April to June 2032). Harder companies add affiliates, a EUR bank account and token wallets. Each month you see that month's files and every earlier month's.

## Public inputs

The profile gives the entities, functional currency, business model, source systems and accounting policies. Each CSV has a header. Export records carry `row_id` and `entity`. IDs are opaque, case-sensitive and unique within the company. Foreign keys such as `bank_row` refer to export IDs. A journal's `source` may reference an earlier month's contract. Trim headers if your parser needs normalized names.

| Export | How to read it |
|---|---|
| bank_ENTITY_CCY, statement_balances | One CSV per bank account. Value Date is MM/DD/YYYY. Paid in and Paid out are positive currency units. Opening and closing statement amounts are in local minor units. |
| processor_activity, payouts | Signed minor units by batch. Charges are positive, refunds and fees negative. Sum allocated activity within a payout ID to tie to net_cents. A charge can be split across allocations on one invoice. Batched funds move into transit on the local initiation date. Use the timestamp offset and bank value date. |
| reserve, subsequent_settlements | An unbatched charge allocation funds a hold. A release moves funds back to processor clearing, and a bank_sweep pays released cash. Subsequent settlements show the actual bank date of a batch in transit. |
| invoices, subscriptions | Invoice total is in dollars. Join subscription_row to get service start, end, term and contract total. Release annual contracts monthly from inception. |
| vendor_bills, vendor_payments, usage | Vendor invoice gross is in dollars. Payments link bills to bank rows. Accepted units times unit_cents supports an unbilled accrual. Clear it when the bill arrives. |
| service_contracts, subsequent_activity | Contracts specify prepaid cents, start and service months. Subsequent purchases specify delivery, bank date, category and outflow in cents. |
| payroll, card | Payroll distinguishes gross wages, employee withholding, employer tax and net cash. Card purchases are negative dollar amounts with DD-Mon-YYYY transaction dates and merchant categories. |
| wallet, token_quotes | Token and network identify the instrument. Token quantities and fees are in whole tokens. The profile identifies owned addresses. Use USD cents per token at the transaction or closing quote. |
| intercompany, fx_rates | Each transfer links both bank rows. Amounts are USD cents. EUR/USD quotes are dollars per euro. Translate the ending foreign bank balance at the closing rate. |
| capital, prior_close, prior_adjustments | Capital contributions link to receipts. Prior-close evidence gives signed bank GL cents. Prior adjustments are dated, balanced corrections to earlier closes and belong after the opening roll. |

Optional tables appear when there are relevant transactions. All entities use USD functional currency. Report each entity separately, before consolidation. Balances are cumulative from inception, including income and expense accounts during the fiscal year.

`client_close/chart_of_accounts.csv` maps account strings to names. `journal.csv` has journal_id, entity, date, source, memo, account, debit_cents and credit_cents. Group journal IDs within entity. The client's `trial_balance.json` uses the output balance format below. `bank_reconciliation.csv` gives the bank value translated to USD, the client's book value, and their signed difference. A zero difference can coexist with an unsupported journal.

## Finding types

| Area | Accepted type | What the client did |
|---|---|---|
| Collections | payout_as_revenue | Counted a processor deposit as sales again, at the net amount or with gross sales, fees and refunds repeated. |
| Cash | reserve_as_cash | Treated restricted processor funds as bank cash. |
| Revenue | annual_revenue_early | Released future annual service revenue at billing. |
| Refunds | refund_duplicate, refund_omitted | Posted a settled refund twice or omitted it. |
| Payables | duplicate_bill, unmatched_payment | Entered one invoice twice or expensed its payment again. |
| Expenses | missing_accrual, prepaid_expensed | Omitted accepted service usage or expensed future prepaid service. |
| Payroll | payroll_tax_missing | Omitted employer taxes. |
| Expenses | expense_category, card_omitted | Used the wrong expense account or omitted a card purchase. |
| Tokens | own_wallet_expensed, wrong_token_price, network_fee_omitted | Expensed an owned-wallet movement, used a stale mark or omitted the network fee. |
| Treasury | one_sided_intercompany, fx_unbooked | Omitted one entity's advance entry or failed to remeasure its EUR bank. |
| Cutoff | cutoff_early, cutoff_late | Posted next month's delivery early or deferred a current-month delivery. |
| Reconciliation | bank_plug, opening_mismatch | Plugged a bank difference to suspense or brought forward the wrong opening balances. |

The two refund labels share a family, as do the two cutoff labels: either label of a family matches. Within a family the label is not scored. A duplicated refund and an omitted refund are told apart by the correction itself: its accounts, direction and amount. Every other label is its own family.

Every difference is reportable, whatever its size, including a network fee of a dollar or two. Report one finding per source record. Board-level errors, which also count toward board-level recall, are the revenue errors `payout_as_revenue` and `annual_revenue_early`.

Timing decoys: some items look like errors but are correct, such as a payout initiated on the last day that reaches the bank on the first day of next month. Reporting one is a false alarm.
