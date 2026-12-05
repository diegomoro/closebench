# Set 2: five other business models

The output format and matching rules are the shared ones below. Each company has one entity, U1. The opening fiscal balance is zero. The three closes are April through June 2034. USD is the functional currency. Unless explicitly marked otherwise, document dates use ISO format. Join identifiers as text. The company profile names the business model and its policies.

Read each economic event once. In the native feeds the identifier column often has a source-specific name. Two identical records with the same identifier represent one event. Two different identifiers can carry the same amount. Bank confirmations, batch totals, customer remittances, prior-period statements and supporting invoices describe related events. Their join keys let you book each movement once.

## Shared records

| File | Fields and meaning |
|---|---|
| `cashbook.json` | `opening` and `closing` are dollar strings. In `lines`, `trace` identifies the bank line and `reference` identifies its source document. `value` is DD.MM.YYYY. CR increases bank cash and DR decreases it. Both use unsigned dollar amounts in `usd`. The signed running balance is in `balance`. |
| `statement_balances.csv` | Legacy statement summary. Opening and closing amounts are signed integer cents. It confirms the same cash account as the JSON statement. |
| `documents.json` | Each row in `documents` has a `ticket`, an `effective` date and an `instrument`. All money fields in this file are positive integer USD cents. Use the instrument rules below. |
| `vendor_bills.csv` | Current-month hosting invoice. `row_id` identifies the invoice, `invoice_date` is the recognition date and `gross` is in dollars. The vendor is paid the following month. |
| `receipts.json` | Each customer `remittances` row has a `receipt` ID, `payer`, `settled` date and `allocations` against earlier invoices. Sum the dollar strings in `usd` for the bank receipt. Each allocation clears the receivable on its invoice. |
| `opening_review.csv` | Approved adjustments to the previous reported close. `approval` identifies the balanced voucher. Apply each account's debit-positive `signed_cents` to the previous client closing balance. The resulting opening equals the prior corrected close. April has a header only. |
| `payouts.csv`, `processor_activity.csv`, `capital.csv`, `vendor_payments.csv` | Header-only compatibility files for readers that always open these legacy feeds. Use the native records below for actual activity. |

The chart, journal, trial balance and bank reconciliation use the original close layout. Both trial balances include income and expense accounts from inception. A source can support several journal entries. For example, one certified payroll run can support both wage and bonus accruals. A bank reconciliation reports statement minus client book cash.

### Instruments in documents.json

| Instrument | Accounting |
|---|---|
| share subscription, convertible funding, term funding | Debit bank and credit equity, convertible notes or term debt for `face`. The convertible note carries at face with zero cash interest and no separately valued conversion feature in this exercise. |
| loan installment | The bank payment includes `principal` and `interest`. Reduce the term loan by principal and expense interest. The monthly interest is 1% of principal outstanding before the installment. |
| equipment commissioning, asset register | Capitalize the commissioned unit at `price` when acquired. Depreciate over `life_months` with zero residual, starting in the commissioning month. A later register extract refers to the same `asset`. It supports recurring depreciation. |
| replacement tool | Expense the paid `price`. The capitalization threshold is $2,500. |
| monthly insurance | The paid `premium` covers the current month. |
| recoverable personal purchase, founder repayment | A written agreement makes the founder's `advance` collectible. The later repayment clears the receivable. |
| approved payroll, payroll remittance | Accrue `gross` wages and `earned_bonus` separately. A bundled wage remittance funds the payroll provider the following month. Vested bonuses settle after this quarter. |
| settle supplier | The payment clears the earlier `invoice` for `total`, including processor invoices when applicable. |

## Operating records by business model

| File | Fields and accounting |
|---|---|
| Marketplace · `captures.csv` | `capture` identifies a processor event. Deduplicate it. `local_day` is YYYYMMDD. Group signed integer cents by `run`. On a sale the processor holds `buyer_minor`, the merchant owns `seller_minor`, the authority owns `levy_minor`, and the residual is commission revenue. The levy applies to the commission. A negative lost dispute references the `original` sale. The operator bears the loss and the processor reduces the settlement. |
| Marketplace · `disbursements.json` | Each object in `runs` links an `advice` ID and `run` to a `paid_on` date and a dollar amount in `gross_usd`. The processor transfers the sum of the run, including disputes. Clear the processor receivable against bank cash. |
| Marketplace · `merchant_wires.csv` | `wire` identifies a payment for `merchant` on `day`. Reduce seller payables by `amount_usd`. The day-28 wire covers sales through day 21. Later sales stay payable to the same merchant and are paid on day 4 of the following month. |
| Marketplace · `acquirer_invoice.json` | `number` identifies the separate monthly fee invoice at `issued`. Apply `rate_bps` to positive captures and round down to cents once for the month. Accrue `fee_usd` in trade payables. |
| Usage · `credit_orders.csv` | `order` identifies an account's cash purchase of `credits` at `list_minor` cents each on `starts`. Carry as a customer advance. One unit uses one credit. Credits expire at the end of `expires` with no refund or rollover. Release unused value to expired credit revenue on expiry. |
| Usage · `meter.json` | In `data`, deduplicate by `event`. Apply `units` in `utc` timestamp order within each `account`. Credit redemptions release the prepaid amount to operating revenue. |
| Usage · `overages.csv` | `number` identifies the period-end invoice. Uncovered units times the contract's `overage_minor` equals the dollar `total`. Recognize overage revenue and a trade receivable in the usage month. |
| Services · `timeslips.csv` | `slip` identifies approved work. `signed` is DD/MM/YYYY. Each `quarters` unit is 15 minutes. Earn revenue and an unbilled asset at the job's contractual quarter-hour rate. |
| Services · `certificates.json` | In `projects`, join `job` to the slips and apply `rate_per_quarter` in dollars. `retainer_receipt` is advance cash on the first of the month. `certificate` bills all previously unbilled work through `through` on `approved_on`. Clear that work from the unbilled asset at `milestone_usd`. Apply `applied_usd` of the retainer and book the remaining receivable. Later approved hours remain unbilled. |
| Hardware · `warehouse.json` | `receipts` identifies each paid purchase by `receipt`, arrival date, SKU, individual `units`, purchase `case_size` and landed dollars per unit. Deduplicate `dispatches` by `dispatch`. Title passes on `left_dock` (DD-Mon-YYYY). Each dispatch is a wholesale invoice to the distributor for units times `unit_price_usd`. Release the same units from inventory at landed cost. `ship_to` identifies the distributor's delivery location. `opening_units` and `physical_count` bracket the monthly roll. |
| Hardware · support object in `warehouse.json` | `invoice` identifies the month's separate support bill through `covered_through`. Installed units start service the month after shipment. Recognize `active_units` times `monthly_usd` as revenue and a receivable. The distributor settles its monthly statement in the next period. |
| Crypto · `transfers.json` | The invented Zevra network records QUSD in millionths of one token. One token redeems for $1 throughout. In `rows`, deduplicate by `hash` and convert Unix-second `block_time` to UTC. Quantities are unsigned. An exchange fill increases liquid tokens. Delegation transfers liquid tokens to owned staked principal. Indexing fees and staking distributions increase liquid tokens and income. Work accepted is an on-chain contractor payment and expense. A sponsor pays network gas. |
| Crypto · `fill.json` | `execution` identifies the desk confirmation and `transfer` links to the incoming token transfer and bank payment. The dollar `wire_usd` includes the separately stated `fee_usd`. Expense the fee and carry tokens at par. |

## Finding types and scoring

Corrections use the full account set, correcting debit total, and direction on the lowest account as in the shared output format. Use the native economic event's ID as evidence, including the dispatch for a shipment cutoff, certificate or slip for missed work, and the credit order for expiry. Use the primary invoice, document, or operating event ID to give the scorer an unambiguous match. The account names and numbers are in each client's chart.

| Type | What needs correction |
|---|---|
| `seller_funds_as_revenue` | Move a merchant's share of a sale out of revenue and into seller payables. |
| `deposit_as_revenue` | Restore a prepaid credit purchase or a services retainer to customer advances. |
| `tax_as_revenue` | Restore the tax collected on commission to tax payable. |
| `financing_as_revenue` | Move convertible note proceeds out of sales and into debt. |
| `principal_as_expense` | Remove the principal part of a loan payment from interest expense and reduce debt. |
| `equipment_expensed` | Capitalize the expensed purchase and record its first month's depreciation in the same finding. |
| `inventory_cutoff` | Release the cost of units already shipped to cost of goods sold. |
| `chargeback_omitted` | Record the operator's dispute loss and reduce the processor receivable. |
| `unbilled_revenue_missed` | Recognize an approved, unbilled time slip at its contractual rate. |
| `credit_expiry_missed` | Release an expired account's remaining credits from customer advances to expiry revenue. |
| `payroll_accrual_missing` | Accrue certified wages earned by month end. |
| `bonus_accrual_missing` | Accrue the vested bonus separately from wages. |
| `suspense_unresolved` | Reclassify a supported insurance premium out of suspense. |
| `founder_personal_expense` | Move a recoverable personal charge from company expense to due from founder. |
| `staking_reward_wrong` | Restore an understated staking distribution to treasury and reward income. |
| `stablecoin_fill_wrong` | Remove an exchange fee from the token carrying amount and expense it. |
| `duplicate_bill`, `payout_as_revenue`, `cutoff_late` | Original types for a repeated hosting invoice, a processor settlement credited to sales, and shipment revenue deferred past transfer of title. |

Matching uses the shared rules: one-cent tolerance, complete account set, direction, type and at least one shared evidence ID. The type `cutoff_late` shares a family with `cutoff_early`, as in set 1. Every difference is reportable, whatever its size. In this set a correcting debit total of $10,000 or more is a board-level error. Decoys, such as a repeated export row or a below-threshold tool purchase, are correct and count as false alarms if reported.

