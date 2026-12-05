# CloseBench finding types

This page walks through every finding type in the four sets. Each type gets a short explanation of what the client got wrong, how a controller would catch it, and one worked example taken from the public dev split. The examples are real planted errors from the generated data, so you can open the same files and follow along.

All companies, people and numbers are invented. Dev answers are public, so nothing here gives away the test split.

The data lives under `closebench-data/dev/setN/COMPANY/YYYY-MM/` once you run `python -m closebench bench` or `python -m closebench split --split dev`. Each month has `exports/` (the source systems), `client_close/` (the client's own books) and `truth/` (the answer key).

## Contents

- [How to read a finding](#how-to-read-a-finding)
- [Set 1, subscription startup](#set-1-subscription-startup) (21 types)
  - Collections and cash: [payout_as_revenue](#payout_as_revenue), [reserve_as_cash](#reserve_as_cash)
  - Revenue and refunds: [annual_revenue_early](#annual_revenue_early), [refund_duplicate](#refund_duplicate), [refund_omitted](#refund_omitted)
  - Payables and expenses: [duplicate_bill](#duplicate_bill), [unmatched_payment](#unmatched_payment), [missing_accrual](#missing_accrual), [prepaid_expensed](#prepaid_expensed), [payroll_tax_missing](#payroll_tax_missing), [expense_category](#expense_category), [card_omitted](#card_omitted)
  - Tokens: [own_wallet_expensed](#own_wallet_expensed), [wrong_token_price](#wrong_token_price), [network_fee_omitted](#network_fee_omitted)
  - Treasury: [one_sided_intercompany](#one_sided_intercompany), [fx_unbooked](#fx_unbooked)
  - Cutoff and reconciliation: [cutoff_early](#cutoff_early), [cutoff_late](#cutoff_late), [bank_plug](#bank_plug), [opening_mismatch](#opening_mismatch)
  - [Set 1 decoys](#set-1-decoys)
- [Set 2, five other business models](#set-2-five-other-business-models) (19 types)
  - Marketplace: [seller_funds_as_revenue](#seller_funds_as_revenue), [tax_as_revenue](#tax_as_revenue), [chargeback_omitted](#chargeback_omitted), [payout_as_revenue](#payout_as_revenue-set-2)
  - Usage credits: [deposit_as_revenue](#deposit_as_revenue), [credit_expiry_missed](#credit_expiry_missed)
  - Services: [unbilled_revenue_missed](#unbilled_revenue_missed)
  - Hardware: [inventory_cutoff](#inventory_cutoff), [cutoff_late](#cutoff_late-set-2)
  - Stablecoin treasury: [staking_reward_wrong](#staking_reward_wrong), [stablecoin_fill_wrong](#stablecoin_fill_wrong)
  - Shared documents: [financing_as_revenue](#financing_as_revenue), [principal_as_expense](#principal_as_expense), [equipment_expensed](#equipment_expensed), [payroll_accrual_missing](#payroll_accrual_missing), [bonus_accrual_missing](#bonus_accrual_missing), [suspense_unresolved](#suspense_unresolved), [founder_personal_expense](#founder_personal_expense), [duplicate_bill](#duplicate_bill-set-2)
  - [Set 2 decoys](#set-2-decoys)
- [Set 3, parent with a euro subsidiary](#set-3-parent-with-a-euro-subsidiary) (16 types)
  - Brand and receivables: [receivable_not_written_down](#receivable_not_written_down), [credit_note_omitted](#credit_note_omitted), [marketplace_fees_netted](#marketplace_fees_netted), [return_revenue_omitted](#return_revenue_omitted), [return_stock_omitted](#return_stock_omitted)
  - Software reseller: [reseller_gross_revenue](#reseller_gross_revenue)
  - Lender: [interest_not_accrued](#interest_not_accrued), [bad_loan_at_face](#bad_loan_at_face)
  - Membership box: [gift_card_revenue](#gift_card_revenue), [loyalty_revenue](#loyalty_revenue)
  - Token studio: [vesting_expense_omitted](#vesting_expense_omitted)
  - Group and euro: [intercompany_mismatch](#intercompany_mismatch), [wrong_translation_rate](#wrong_translation_rate)
  - Practice: [payer_shortfall](#payer_shortfall)
  - Controls and payables: [unsupported_manual_journal](#unsupported_manual_journal), [duplicate_bill](#duplicate_bill-set-3)
  - [Set 3 decoys](#set-3-decoys), [Set 3 client questions](#set-3-client-questions)
- [Set 4, red-team engagement](#set-4-red-team-engagement) (16 types)
  - Contract billing: [final_rate_omitted](#final_rate_omitted), [principal_recovery](#principal_recovery), [retention_split](#retention_split), [service_credit](#service_credit), [investor_rebate](#investor_rebate), [quality_holdback](#quality_holdback), [carrier_pass_through](#carrier_pass_through)
  - Cash: [stale_cash_advice](#stale_cash_advice), [collection_fees_netted and patterns](#collection_fees_netted-and-patterns), [cash_rounding](#cash_rounding)
  - Costs and history: [cost_class](#cost_class), [opening_deposit](#opening_deposit), [service_cutoff](#service_cutoff), [wrong_way_reversal](#wrong_way_reversal), [unsupported_allowance](#unsupported_allowance)
  - Controls: [control_exception](#control_exception)
  - [Set 4 decoys](#set-4-decoys), [Set 4 client questions and traps](#set-4-client-questions-and-traps), [Set 4 trust grades](#set-4-trust-grades)

## How to read a finding

A finding describes the journal entry that would fix the client's books. You don't post it anywhere. You describe it, and the scorer compares that description with the planted error.

Two numbers trip people up.

- **`amount_cents` is the total of the correcting debits**, in whole US cents. For a simple two-line fix that's just the amount moved. For a compound fix with three or four lines, add up every debit line.
- **`direction` is the side of the fix on the lowest-numbered account** in `accounts`. Sort the account strings, take the first one, and ask "does my fix debit or credit this account?". Account numbers are four-digit strings in every set, so text order and number order agree.

A simple example from set 1. The client booked a processor hold as bank cash, so the fix moves $769.12 from operating bank (1000) to the restricted reserve (1030).

| Account | Debit | Credit |
|---|---:|---:|
| 1030 Processor restricted reserve | $769.12 | |
| 1000 Operating bank USD | | $769.12 |

`accounts` is `["1000", "1030"]`. The lowest account is 1000, and the fix credits it, so `direction` is `"credit"`. `amount_cents` is 76912.

A compound example from set 4. A signed reissue raised a ticket's price by $7,200.00, so the receivable goes up, and the seller's share and the platform's fee both go up with it.

| Account | Debit | Credit |
|---|---:|---:|
| 1100 Trade and settlement receivables | $7,200.00 | |
| 2210 Seller settlement payable | | $6,822.00 |
| 4000 Earned fees | | $378.00 |

`amount_cents` is 720000 (the only debit), and `direction` is `"debit"` because 1100 is the lowest account and the fix debits it.

The rest of the finding:

- `entity` is the company whose books need the fix (U1, U2, E2 and so on).
- `accounts` must be the complete set of accounts the fix touches, each once.
- `evidence` lists export record IDs (row IDs, tickets, traces, document refs). At least one must match the answer key. Set 4 is stricter for some types, as noted in that section.
- `type` must be one of the set's labels. Most labels are their own family. In sets 1 and 2 `refund_duplicate` and `refund_omitted` share a family, and so do `cutoff_early` and `cutoff_late`. Within a family the label isn't scored; the correction (accounts, direction, amount) is.
- One finding covers one source record: one invoice, receipt, ticket, servicing line and so on. Sets 3 and 4 list the record for each type. Two errors of the same type on two records are two findings. You may group them in one entry only if you list each record in `members` with its own `amount_cents` and `evidence`; the scorer then scores each member separately.
- `cause` and `confidence` must be present in every set: a non-empty `cause` and a numeric `confidence` between 0 and 1. Their wording and value don't change the match. In set 4 a match also needs the right `status`.

The amount may be off by one cent. For a compound fix the match checks the account set, the direction and the debit total, not how the total splits across accounts; only the exact rebuilt trial balance tests the split. Each report matches at most one planted error, so reporting the same error twice gives one hit and one false alarm. The full rules are in [closebench/specs/output.md](closebench/specs/output.md) and [docs/SCORING.md](docs/SCORING.md).

Each example below shows the correcting entry as a table and then the finding fields that have to match. A real report must also carry `cause` and `confidence`.

---

## Set 1, subscription startup

Invented subscription startups closing April to June 2032. Easy companies have one entity and one USD bank. Harder ones add affiliates, a EUR bank and token wallets, and at difficulty 5 some errors hide each other, like one refund doubled and another one left out so the balance looks fine. The spec is [closebench/specs/set1.md](closebench/specs/set1.md).

The core tie-outs in this set are bank CSVs to the journal, processor activity and payouts to the bank, invoices to subscriptions, and vendor bills, payments and usage to payables. The client's `bank_reconciliation.csv` can show zero difference while a journal behind it is still wrong.

### payout_as_revenue

**What went wrong.** When the processor paid out a batch, the client booked the deposit as new subscription revenue, even though the underlying sales were already in revenue.

**How to spot it.** Match each bank deposit to `payouts.csv` by the batch ID in the narrative. A payout should clear payouts in transit (1040), not credit revenue.

**Example, sim-2-d2, April 2032.** Bank row `3204-U1-BANK_U1_USD-002` shows $30,896.30 in for batch PX-U1-3204-A on April 11. Payout row `3204-U1-PAYOUTS-001` has the same batch and net amount. The client moved the batch into 1040 at initiation, then credited 4000 Subscription revenue again when the cash landed, so 1040 never cleared and revenue is overstated.

| Account | Debit | Credit |
|---|---:|---:|
| 4000 Subscription revenue | $30,896.30 |  |
| 1040 Payouts in transit |  | $30,896.30 |

```json
{
  "type": "payout_as_revenue",
  "entity": "U1",
  "accounts": ["1040", "4000"],
  "amount_cents": 3089630,
  "direction": "credit",
  "evidence": ["3204-U1-BANK_U1_USD-002", "3204-U1-PAYOUTS-001"]
}
```

This one is board-level, because it would mislead an investor.

### reserve_as_cash

**What went wrong.** The processor held back part of the sales as a rolling reserve. The client treated the held money as operating bank cash.

**How to spot it.** `reserve.csv` rows with event `hold` and no `bank_row` never reached the bank. Compare the bank account balance in the books with the bank statement.

**Example, sim-1-d1, May 2032.** Reserve row `3205-U1-RESERVE-002` is a $769.12 hold on May 7 with a blank bank row. The client debited 1000 Operating bank USD for it instead of 1030 Processor restricted reserve.

| Account | Debit | Credit |
|---|---:|---:|
| 1030 Processor restricted reserve | $769.12 |  |
| 1000 Operating bank USD |  | $769.12 |

```json
{
  "type": "reserve_as_cash",
  "entity": "U1",
  "accounts": ["1000", "1030"],
  "amount_cents": 76912,
  "direction": "credit",
  "evidence": ["3205-U1-RESERVE-002"]
}
```

### annual_revenue_early

**What went wrong.** The client billed an annual subscription and recognized the whole year as revenue on day one. Only the months already served are earned.

**How to spot it.** Join `invoices.csv` to `subscriptions.csv`. For a 12-month term, revenue to date is the contract total times months elapsed over 12, counting from the start month. The rest sits in deferred revenue.

**Example, sim-3-d3, April 2032, entity U2.** Invoice `3204-U2-INVOICES-005` bills $32,507.28 on April 1 for subscription `3204-U2-SUBSCRIPTIONS-005`, which runs April 2032 to March 2033. The client credited the full $32,507.28 to 4000. April earns one twelfth ($2,708.94), so eleven twelfths, $29,798.34, belong in 2100.

| Account | Debit | Credit |
|---|---:|---:|
| 4000 Subscription revenue | $29,798.34 |  |
| 2100 Deferred subscription revenue |  | $29,798.34 |

```json
{
  "type": "annual_revenue_early",
  "entity": "U2",
  "accounts": ["2100", "4000"],
  "amount_cents": 2979834,
  "direction": "credit",
  "evidence": ["3204-U2-INVOICES-005", "3204-U2-SUBSCRIPTIONS-005"]
}
```

Board-level.

### refund_duplicate

**What went wrong.** A settled refund was posted twice.

**How to spot it.** Each refund in `processor_activity.csv` should appear once in the journal. Look for two journals with the same source and the same amount.

**Example, sim-1-d1, April 2032.** Processor row `3204-U1-PROCESSOR_ACTIVITY-005` is a $67.45 refund on April 5. The journal has it twice, as J00019 and RJ00019, each debiting 4010 Customer refunds and crediting 1020 Processor clearing. The fix removes one copy.

| Account | Debit | Credit |
|---|---:|---:|
| 1020 Processor clearing | $67.45 |  |
| 4010 Customer refunds |  | $67.45 |

```json
{
  "type": "refund_duplicate",
  "entity": "U1",
  "accounts": ["1020", "4010"],
  "amount_cents": 6745,
  "direction": "debit",
  "evidence": ["3204-U1-PROCESSOR_ACTIVITY-005"]
}
```

### refund_omitted

**What went wrong.** A refund that the processor settled never made it into the books. It shares a family with `refund_duplicate`, so either label matches.

**How to spot it.** Every refund row in `processor_activity.csv` needs a journal with that row as its source. The payout total for the batch also won't tie without it.

**Example, sim-3-d3, April 2032, entity U2.** Processor row `3204-U2-PROCESSOR_ACTIVITY-014` is a $254.15 refund on April 5 in batch PX-U2-3204-A. The journal has nothing for it.

| Account | Debit | Credit |
|---|---:|---:|
| 4010 Customer refunds | $254.15 |  |
| 1020 Processor clearing |  | $254.15 |

```json
{
  "type": "refund_omitted",
  "entity": "U2",
  "accounts": ["1020", "4010"],
  "amount_cents": 25415,
  "direction": "credit",
  "evidence": ["3204-U2-PROCESSOR_ACTIVITY-014"]
}
```

### duplicate_bill

**What went wrong.** One vendor invoice was entered twice.

**How to spot it.** Each row in `vendor_bills.csv` should create one payable. Look for repeated journals on the same bill.

**Example, sim-2-d2, April 2032.** Vendor bill `3204-U1-VENDOR_BILLS-001` is hosting invoice CLD-40 for $342.26. The journal books it as J00035 and again as RJ00035.

| Account | Debit | Credit |
|---|---:|---:|
| 2000 Accounts payable | $342.26 |  |
| 5000 Hosting |  | $342.26 |

```json
{
  "type": "duplicate_bill",
  "entity": "U1",
  "accounts": ["2000", "5000"],
  "amount_cents": 34226,
  "direction": "debit",
  "evidence": ["3204-U1-VENDOR_BILLS-001"]
}
```

### unmatched_payment

**What went wrong.** The client paid a bill and expensed the payment, instead of clearing the payable it had already booked. The cost is counted twice and the bill still looks open.

**How to spot it.** `vendor_payments.csv` links each payment to its bill and bank row. A linked payment should debit 2000, not an expense account.

**Example, sim-2-d2, June 2032.** Bill `3206-U1-VENDOR_BILLS-002` (CLD-42, $563.63) was booked to payables on June 6. Bank row `3206-U1-BANK_U1_USD-007` pays it on June 14, and payment row `3206-U1-VENDOR_PAYMENTS-002` links the two. The client debited 5000 Hosting again on payment.

| Account | Debit | Credit |
|---|---:|---:|
| 2000 Accounts payable | $563.63 |  |
| 5000 Hosting |  | $563.63 |

```json
{
  "type": "unmatched_payment",
  "entity": "U1",
  "accounts": ["2000", "5000"],
  "amount_cents": 56363,
  "direction": "debit",
  "evidence": ["3206-U1-BANK_U1_USD-007", "3206-U1-VENDOR_PAYMENTS-002", "3206-U1-VENDOR_BILLS-002"]
}
```

### missing_accrual

**What went wrong.** The vendor delivered service in the month, but the bill hadn't arrived, and the client booked nothing.

**How to spot it.** `usage.csv` gives accepted units and the unit price. Units times unit cents is the accrual, until the bill arrives.

**Example, sim-1-d1, May 2032.** Usage row `3205-U1-USAGE-001` shows 246 accepted hosting units at 95 cents through May 31. That's 246 × $0.95 = $233.70, and the journal has no accrual.

| Account | Debit | Credit |
|---|---:|---:|
| 5000 Hosting | $233.70 |  |
| 2020 Accrued services |  | $233.70 |

```json
{
  "type": "missing_accrual",
  "entity": "U1",
  "accounts": ["2020", "5000"],
  "amount_cents": 23370,
  "direction": "credit",
  "evidence": ["3205-U1-USAGE-001"]
}
```

### prepaid_expensed

**What went wrong.** The client paid a year of software up front and expensed all of it at once.

**How to spot it.** `service_contracts.csv` gives the start, term and amount paid. Expense one month per month and carry the rest in prepaid services.

**Example, sim-3-d3, May 2032.** Contract `3205-U1-SERVICE_CONTRACTS-001` is $2,152.80 for 12 months from May 1, paid by bank row `3205-U1-BANK_U1_USD-008`. The client expensed the full amount to 5010. May uses $179.40, so $1,973.40 is still prepaid.

| Account | Debit | Credit |
|---|---:|---:|
| 1200 Prepaid services | $1,973.40 |  |
| 5010 Software services |  | $1,973.40 |

```json
{
  "type": "prepaid_expensed",
  "entity": "U1",
  "accounts": ["1200", "5010"],
  "amount_cents": 197340,
  "direction": "debit",
  "evidence": ["3205-U1-SERVICE_CONTRACTS-001", "3205-U1-BANK_U1_USD-008"]
}
```

### payroll_tax_missing

**What went wrong.** The client booked net wages and employee withholding but left out the employer's own payroll tax.

**How to spot it.** `payroll.csv` gives gross wages, withholding, employer tax and net cash for each run. Check each component has a journal line.

**Example, sim-1-d1, June 2032.** Payroll row `3206-U1-PAYROLL-001` (June 25) shows employer tax of $85.57. The journal has net wages and withholding, but no employer tax.

| Account | Debit | Credit |
|---|---:|---:|
| 5040 Employer payroll taxes | $85.57 |  |
| 2030 Payroll taxes payable |  | $85.57 |

```json
{
  "type": "payroll_tax_missing",
  "entity": "U1",
  "accounts": ["2030", "5040"],
  "amount_cents": 8557,
  "direction": "credit",
  "evidence": ["3206-U1-PAYROLL-001"]
}
```

### expense_category

**What went wrong.** A purchase went to the wrong expense account.

**How to spot it.** `card.csv` gives a merchant class for each purchase. Map each class to its expense account in the chart and compare with the journal.

**Example, sim-3-d3, June 2032.** Card row `3206-U1-CARD-001` is a $77.74 marketing purchase on June 17. The client coded it to 5010 Software services instead of 5020 Marketing.

| Account | Debit | Credit |
|---|---:|---:|
| 5020 Marketing | $77.74 |  |
| 5010 Software services |  | $77.74 |

```json
{
  "type": "expense_category",
  "entity": "U1",
  "accounts": ["5010", "5020"],
  "amount_cents": 7774,
  "direction": "credit",
  "evidence": ["3206-U1-CARD-001"]
}
```

### card_omitted

**What went wrong.** A card purchase that settled in the month is missing from the books.

**How to spot it.** Every `card.csv` row needs a journal that credits card payable (2010).

**Example, sim-3-d3, May 2032.** Card row `3205-U1-CARD-002` is a $110.63 software purchase on May 17, with no journal.

| Account | Debit | Credit |
|---|---:|---:|
| 5010 Software services | $110.63 |  |
| 2010 Card payable |  | $110.63 |

```json
{
  "type": "card_omitted",
  "entity": "U1",
  "accounts": ["2010", "5010"],
  "amount_cents": 11063,
  "direction": "credit",
  "evidence": ["3205-U1-CARD-002"]
}
```

### own_wallet_expensed

**What went wrong.** The company moved tokens between two of its own wallets, and the client booked the move as an expense. Nothing left the company.

**How to spot it.** The company profile lists the owned addresses. A `wallet.csv` transfer between two owned addresses is a reclass between wallet accounts, not spending.

**Example, sim-4-d4, May 2032.** Wallet row `3205-U1-WALLET-001` moves 83 Vuq tokens from the vault to the ops wallet on May 13. At the month's opening quote of $1.96 in `3205-U1-TOKEN_QUOTES-001`, that's 83 × $1.96 = $162.68. The client debited 5020 Marketing instead of 1060 Wallet operations.

| Account | Debit | Credit |
|---|---:|---:|
| 1060 Wallet operations | $162.68 |  |
| 5020 Marketing |  | $162.68 |

```json
{
  "type": "own_wallet_expensed",
  "entity": "U1",
  "accounts": ["1060", "5020"],
  "amount_cents": 16268,
  "direction": "debit",
  "evidence": ["3205-U1-WALLET-001", "3205-U1-TOKEN_QUOTES-001"]
}
```

### wrong_token_price

**What went wrong.** The client marked treasury tokens at month end with a stale quote.

**How to spot it.** Roll the token units per wallet from `wallet.csv`, then value them at `close_cents` in `token_quotes.csv`. Compare with the book value.

**Example, sim-4-d4, April 2032.** The vault bought 996 Vuq tokens, sent 83 to ops and paid 1 token as a network fee (`3204-U1-WALLET-002`), so it holds 912 at April 30. Quote row `3204-U1-TOKEN_QUOTES-001` gives an opening quote of $1.85 and a close of $1.96. The client marked the ops wallet to the close but left the vault at $1.85, so the vault is short 912 × $0.11 = $100.32.

| Account | Debit | Credit |
|---|---:|---:|
| 1050 Wallet treasury | $100.32 |  |
| 4110 Token fair value gain or loss |  | $100.32 |

```json
{
  "type": "wrong_token_price",
  "entity": "U1",
  "accounts": ["1050", "4110"],
  "amount_cents": 10032,
  "direction": "debit",
  "evidence": ["3204-U1-TOKEN_QUOTES-001", "3204-U1-WALLET-002"]
}
```

### network_fee_omitted

**What went wrong.** A wallet transfer paid a network fee in tokens, and the client didn't book it.

**How to spot it.** `wallet.csv` has `fee_units` on each transfer. Each fee needs a journal at the token quote.

**Example, sim-4-d4, May 2032.** The same May 13 transfer (`3205-U1-WALLET-001`) paid 1 token as fee. At $1.96 that's $1.96, and there's no fee journal in May. This one is rated harmless, but it still counts.

| Account | Debit | Credit |
|---|---:|---:|
| 5060 Network fees | $1.96 |  |
| 1050 Wallet treasury |  | $1.96 |

```json
{
  "type": "network_fee_omitted",
  "entity": "U1",
  "accounts": ["1050", "5060"],
  "amount_cents": 196,
  "direction": "credit",
  "evidence": ["3205-U1-WALLET-001", "3205-U1-TOKEN_QUOTES-001"]
}
```

### one_sided_intercompany

**What went wrong.** One affiliate sent cash to another. The sender booked it, the receiver didn't.

**How to spot it.** Each `intercompany.csv` row links the sending and receiving bank rows. Both entities need a journal.

**Example, sim-3-d3, April 2032, entity U2.** Intercompany row `3204-U2-INTERCOMPANY-001` is a $356.08 advance from U1 to U2 on April 18. U1's side (bank row `3204-U1-BANK_U1_USD-008`) is booked. U2's receipt (bank row `3204-U2-BANK_U2_USD-009`) is not, so the fix goes on U2.

| Account | Debit | Credit |
|---|---:|---:|
| 1000 Operating bank USD | $356.08 |  |
| 2300 Due to affiliate |  | $356.08 |

```json
{
  "type": "one_sided_intercompany",
  "entity": "U2",
  "accounts": ["1000", "2300"],
  "amount_cents": 35608,
  "direction": "debit",
  "evidence": ["3204-U1-BANK_U1_USD-008", "3204-U2-BANK_U2_USD-009", "3204-U2-INTERCOMPANY-001"]
}
```

### fx_unbooked

**What went wrong.** The client left the EUR bank balance at the transaction rate instead of remeasuring it at the month-end rate.

**How to spot it.** Take the closing EUR balance from `statement_balances.csv` and multiply by the closing rate in `fx_rates.csv`. Compare with the book value of the EUR bank account.

**Example, sim-3-d3, April 2032, entity U2.** Statement row `3204-U2-STATEMENT_BALANCES-001` closes at €29,601.00. Rate row `3204-U2-FX_RATES-001` gives $1.12 as the transaction rate and $1.15 at close. The account is short €29,601.00 × $0.03 = $888.03, which is an FX gain.

| Account | Debit | Credit |
|---|---:|---:|
| 1010 Operating bank EUR | $888.03 |  |
| 4100 FX gain or loss |  | $888.03 |

```json
{
  "type": "fx_unbooked",
  "entity": "U2",
  "accounts": ["1010", "4100"],
  "amount_cents": 88803,
  "direction": "debit",
  "evidence": ["3204-U2-FX_RATES-001", "3204-U2-STATEMENT_BALANCES-001"]
}
```

### cutoff_early

**What went wrong.** The client booked next month's purchase in this month. It shares a family with `cutoff_late`.

**How to spot it.** `subsequent_activity.csv` shows deliveries and bank dates after month end. Anything delivered next month doesn't belong in this close.

**Example, sim-3-d3, May 2032, entity U2.** Subsequent activity row `3205-U2-SUBSEQUENT_ACTIVITY-002` is a $113.62 hosting purchase delivered and paid on June 1. The client posted it on May 31.

| Account | Debit | Credit |
|---|---:|---:|
| 1000 Operating bank USD | $113.62 |  |
| 5000 Hosting |  | $113.62 |

```json
{
  "type": "cutoff_early",
  "entity": "U2",
  "accounts": ["1000", "5000"],
  "amount_cents": 11362,
  "direction": "debit",
  "evidence": ["3205-U2-SUBSEQUENT_ACTIVITY-002"]
}
```

### cutoff_late

**What went wrong.** A cost delivered and paid in this month was pushed to next month.

**How to spot it.** Every bank row in the month needs a journal in the month. Look at last-day outflows in particular.

**Example, sim-1-d1, April 2032.** Bank row `3204-U1-BANK_U1_USD-006` pays $71.25 for same-day hosting on April 30. The April journal has nothing for it.

| Account | Debit | Credit |
|---|---:|---:|
| 5000 Hosting | $71.25 |  |
| 1000 Operating bank USD |  | $71.25 |

```json
{
  "type": "cutoff_late",
  "entity": "U1",
  "accounts": ["1000", "5000"],
  "amount_cents": 7125,
  "direction": "credit",
  "evidence": ["3204-U1-BANK_U1_USD-006"]
}
```

### bank_plug

**What went wrong.** The client couldn't explain a bank difference and plugged it to suspense. The receipt was actually a capital contribution.

**How to spot it.** Look for journals to 1990 Bank suspense with a "manual bank reconciliation" memo, then find the bank row and its source in `capital.csv`.

**Example, sim-3-d3, May 2032, entity U2.** Bank row `3205-U2-BANK_U2_USD-012` receives $831.22 on May 21, and capital row `3205-U2-CAPITAL-002` names it as a subscription. The client booked it as a reconciliation adjustment, crediting 1990.

| Account | Debit | Credit |
|---|---:|---:|
| 1990 Bank suspense | $831.22 |  |
| 3000 Contributed equity |  | $831.22 |

```json
{
  "type": "bank_plug",
  "entity": "U2",
  "accounts": ["1990", "3000"],
  "amount_cents": 83122,
  "direction": "debit",
  "evidence": ["3205-U2-BANK_U2_USD-012", "3205-U2-CAPITAL-002"]
}
```

### opening_mismatch

**What went wrong.** The client brought forward the wrong opening bank balance, with the difference hidden in equity.

**How to spot it.** `prior_close.csv` gives the bank balance the books should open with. Compare it with the net opening on 1000 in the month's `OPEN` journal.

**Example, sim-2-d2, May 2032.** Prior close row `3205-U1-PRIOR_CLOSE-001` says the bank GL was $214,420.66 at April 30. The client's May opening journal brings that in and then adds an extra pair, debit 3000 and credit 1000 for $23.22, so the bank opens $23.22 short.

| Account | Debit | Credit |
|---|---:|---:|
| 1000 Operating bank USD | $23.22 |  |
| 3000 Contributed equity |  | $23.22 |

```json
{
  "type": "opening_mismatch",
  "entity": "U1",
  "accounts": ["1000", "3000"],
  "amount_cents": 2322,
  "direction": "debit",
  "evidence": ["3205-U1-PRIOR_CLOSE-001"]
}
```

### Set 1 decoys

There's one kind of decoy in set 1, and it shows up 108 times across the 60 dev company months.

**A payout that crosses month end.** The processor starts a batch late on the last day, and the bank receives it on the first day of the next month. The client correctly leaves it in payouts in transit (1040) at month end. It looks like missing cash, but it isn't.

Example, sim-1-d1, April 2032. Payout row `3204-U1-PAYOUTS-002` is batch PX-U1-3204-B for $424.95, started at 23:45 on April 30 local time (UTC−4) with a bank value date of May 1. `subsequent_settlements.csv` row `3204-U1-SUBSEQUENT_SETTLEMENTS-001` confirms the May 1 deposit. The client's J00033 debits 1040 and credits 1020 on April 30, which is right. Reporting a $424.95 fix between 1000 and 1040 is a false alarm.

---

## Set 2, five other business models

One entity (U1) per company, closing April to June 2034. Each company runs one of five models: a marketplace, prepaid usage credits, time-and-materials services, hardware with inventory, or a stablecoin treasury. Shared files (`cashbook.json`, `documents.json`, `vendor_bills.csv`, `receipts.json`) carry financing, payroll, equipment and other one-off documents. A correcting debit of $10,000 or more is board-level. The spec is [closebench/specs/set2.md](closebench/specs/set2.md).

Evidence here is the native event ID, meaning the capture, the credit order, the slip, the dispatch, the transfer hash or the document ticket. In `cashbook.json` the `reference` field is the ticket and `trace` is the bank line.

### seller_funds_as_revenue

**What went wrong.** On a marketplace sale the client booked the seller's share as its own revenue. Only the commission is revenue.

**How to spot it.** In `captures.csv` a sale splits into `buyer_minor` (what the buyer paid), `seller_minor` (owed to the seller) and `levy_minor` (tax). Commission is what's left. Compare each capture's journal with that split.

**Example, case-1-d1, April 2034.** Capture `203404-000059` is a $171.23 sale with $147.98 for the seller and $2.11 of levy, so commission is $21.14. The client credited 4000 Operating revenue with $169.12 and nothing to 2020 Seller funds payable.

| Account | Debit | Credit |
|---|---:|---:|
| 4000 Operating revenue | $147.98 |  |
| 2020 Seller funds payable |  | $147.98 |

```json
{
  "type": "seller_funds_as_revenue",
  "entity": "U1",
  "accounts": ["2020", "4000"],
  "amount_cents": 14798,
  "direction": "credit",
  "evidence": ["203404-000059"]
}
```

### tax_as_revenue

**What went wrong.** The tax the marketplace collected on its commission went into revenue instead of tax payable.

**How to spot it.** Same split as above. The `levy_minor` amount belongs in 2050 Indirect tax payable.

**Example, case-6-d2, May 2034.** Capture `203405-000076` is a $66.97 sale with $57.89 for the seller and an $0.82 levy. The client credited 4000 with $9.08, which is the $8.26 commission plus the levy.

| Account | Debit | Credit |
|---|---:|---:|
| 4000 Operating revenue | $0.82 |  |
| 2050 Indirect tax payable |  | $0.82 |

```json
{
  "type": "tax_as_revenue",
  "entity": "U1",
  "accounts": ["2050", "4000"],
  "amount_cents": 82,
  "direction": "credit",
  "evidence": ["203405-000076"]
}
```

### chargeback_omitted

**What went wrong.** A buyer won a dispute. The operator bears the loss and the processor took it out of the settlement, but the client didn't book it.

**How to spot it.** `captures.csv` rows with action `lost dispute` carry a negative amount and point to the original sale. Each needs a loss journal that reduces processor clearing.

**Example, case-6-d2, June 2034.** Capture `203406-000140` is a lost dispute for $25.29 on June 27, run 2034-06-R3, against sale `203406-000020`. There's no journal for it.

| Account | Debit | Credit |
|---|---:|---:|
| 5600 Dispute losses | $25.29 |  |
| 1020 Processor clearing |  | $25.29 |

```json
{
  "type": "chargeback_omitted",
  "entity": "U1",
  "accounts": ["1020", "5600"],
  "amount_cents": 2529,
  "direction": "credit",
  "evidence": ["203406-000140", "203406-000020"]
}
```

### payout_as_revenue (set 2)

**What went wrong.** Same idea as set 1. When the processor transferred the proceeds, the client credited sales again instead of clearing the processor receivable.

**How to spot it.** Match `disbursements.json` runs to bank lines in `cashbook.json`. A processor transfer should credit 1020 Processor clearing.

**Example, case-1-d1, June 2034.** Cashbook reference `203406-000081` is a $1,762.58 processor transfer on June 7. The client debited bank and credited 4000.

| Account | Debit | Credit |
|---|---:|---:|
| 4000 Operating revenue | $1,762.58 |  |
| 1020 Processor clearing |  | $1,762.58 |

```json
{
  "type": "payout_as_revenue",
  "entity": "U1",
  "accounts": ["1020", "4000"],
  "amount_cents": 176258,
  "direction": "credit",
  "evidence": ["203406-000081"]
}
```

### deposit_as_revenue

**What went wrong.** A customer bought prepaid credits, and the client booked the cash as revenue right away. Prepaid credits are a customer advance until used or expired.

**How to spot it.** Each `credit_orders.csv` row should credit 2100 Customer advances. Redemptions from `meter.json` then release it to revenue.

**Example, case-2-d2, April 2034.** Order `203404-000139` buys 20 credits at 95 cents ($19.00) for account A0. The client credited 4000 at purchase, and then also released each redemption from 2100 to 4000, so revenue counted the same $19.00 twice.

| Account | Debit | Credit |
|---|---:|---:|
| 4000 Operating revenue | $19.00 |  |
| 2100 Customer advances |  | $19.00 |

```json
{
  "type": "deposit_as_revenue",
  "entity": "U1",
  "accounts": ["2100", "4000"],
  "amount_cents": 1900,
  "direction": "credit",
  "evidence": ["203404-000139"]
}
```

### credit_expiry_missed

**What went wrong.** Unused credits expired at month end, and the client left them in customer advances. Expired value becomes expired credit revenue.

**How to spot it.** For each order, take the credits bought, subtract the units used in `meter.json` (deduplicated by event), and release the remainder on the expiry date.

**Example, case-2-d2, April 2034.** Order `203404-000141` buys 150 credits at 95 cents for account A1, expiring April 30. Meter events for A1 use 72 units, the last being `203404-000044` on April 27. That leaves 78 × $0.95 = $74.10 at expiry.

| Account | Debit | Credit |
|---|---:|---:|
| 2100 Customer advances | $74.10 |  |
| 4030 Expired credit revenue |  | $74.10 |

```json
{
  "type": "credit_expiry_missed",
  "entity": "U1",
  "accounts": ["2100", "4030"],
  "amount_cents": 7410,
  "direction": "debit",
  "evidence": ["203404-000141", "203404-000044"]
}
```

### unbilled_revenue_missed

**What went wrong.** Approved billable hours were worked after the last certificate, and the client didn't record them as earned.

**How to spot it.** In `certificates.json`, each project bills work through a `through` date. Any slip in `timeslips.csv` signed after that date is unbilled revenue at the project's rate per quarter hour.

**Example, case-3-d3, May 2034.** Slip `203405-000077` is 4 quarter hours on job P3, signed May 28. P3's certificate `203405-000351` billed work through May 21 at $39.00 a quarter hour. So 4 × $39.00 = $156.00 is earned and unbilled.

| Account | Debit | Credit |
|---|---:|---:|
| 1120 Earned unbilled work | $156.00 |  |
| 4000 Operating revenue |  | $156.00 |

```json
{
  "type": "unbilled_revenue_missed",
  "entity": "U1",
  "accounts": ["1120", "4000"],
  "amount_cents": 15600,
  "direction": "debit",
  "evidence": ["203405-000077", "203405-000351"]
}
```

### inventory_cutoff

**What went wrong.** Units shipped on the last day of the month, and the client released their cost in the following month.

**How to spot it.** Title passes on `left_dock` in `warehouse.json`. Release units at landed cost from the receipt on the dispatch date.

**Example, case-4-d4, April 2034.** Dispatch `203404-000868` ships 3 units of KIT-8 on April 30. Receipt `203404-000869` landed them at $31.00 each, so cost of goods sold is 3 × $31.00 = $93.00.

| Account | Debit | Credit |
|---|---:|---:|
| 5010 Goods sold | $93.00 |  |
| 1150 Inventory |  | $93.00 |

```json
{
  "type": "inventory_cutoff",
  "entity": "U1",
  "accounts": ["1150", "5010"],
  "amount_cents": 9300,
  "direction": "credit",
  "evidence": ["203404-000868", "203404-000869"]
}
```

### cutoff_late (set 2)

**What went wrong.** The same last-day shipment's revenue was deferred to the next month, although title had passed. It shares a family with `cutoff_early`.

**How to spot it.** Each dispatch is a wholesale invoice for units times `unit_price_usd`, dated when it leaves the dock.

**Example, case-4-d4, April 2034.** Dispatch `203404-000868` is 3 units at $76.00, so $228.00 of revenue belongs in April. One dispatch can drive two findings, this one and the cost release above.

| Account | Debit | Credit |
|---|---:|---:|
| 1100 Trade receivables | $228.00 |  |
| 4000 Operating revenue |  | $228.00 |

```json
{
  "type": "cutoff_late",
  "entity": "U1",
  "accounts": ["1100", "4000"],
  "amount_cents": 22800,
  "direction": "debit",
  "evidence": ["203404-000868"]
}
```

### staking_reward_wrong

**What went wrong.** A staking reward was booked at less than the tokens actually received.

**How to spot it.** In `transfers.json` amounts are in millionths of a token, and one QUSD token is worth $1. Convert each staking distribution and compare it with the journal.

**Example, case-5-d5, April 2034.** Transfer `203404-002623` is a staking distribution of 11,170,000 microtokens, which is 11.17 tokens or $11.17. The client booked $10.06.

| Account | Debit | Credit |
|---|---:|---:|
| 1180 Stablecoin treasury | $1.11 |  |
| 4100 Staking rewards |  | $1.11 |

```json
{
  "type": "staking_reward_wrong",
  "entity": "U1",
  "accounts": ["1180", "4100"],
  "amount_cents": 111,
  "direction": "debit",
  "evidence": ["203404-002623"]
}
```

### stablecoin_fill_wrong

**What went wrong.** The client bought stablecoins and put the whole wire, fee included, into the token balance. Tokens carry at par, and the fee is an expense.

**How to spot it.** `fill.json` gives the wire amount and the separately stated fee for each fill. Tokens equal wire minus fee.

**Example, case-5-d5, April 2034.** Bank line `203404-000019` wires $6,058.25, and fill `203404-000021` shows $24.13 of that is the exchange fee. The client debited 1180 Stablecoin treasury with the full $6,058.25.

| Account | Debit | Credit |
|---|---:|---:|
| 5700 Exchange fees | $24.13 |  |
| 1180 Stablecoin treasury |  | $24.13 |

```json
{
  "type": "stablecoin_fill_wrong",
  "entity": "U1",
  "accounts": ["1180", "5700"],
  "amount_cents": 2413,
  "direction": "credit",
  "evidence": ["203404-000019", "203404-000021"]
}
```

### financing_as_revenue

**What went wrong.** Cash from a convertible note was booked as sales.

**How to spot it.** In `documents.json`, a `convertible funding` instrument credits 2350 Convertible notes at face. Match it to the bank line by reference.

**Example, case-2-d2, April 2034.** Bank line reference `203404-000003` receives $49,400.00 on April 1 for convertible funding. The client credited 4000.

| Account | Debit | Credit |
|---|---:|---:|
| 4000 Operating revenue | $49,400.00 |  |
| 2350 Convertible notes |  | $49,400.00 |

```json
{
  "type": "financing_as_revenue",
  "entity": "U1",
  "accounts": ["2350", "4000"],
  "amount_cents": 4940000,
  "direction": "credit",
  "evidence": ["203404-000003"]
}
```

Board-level.

### principal_as_expense

**What went wrong.** The client expensed the whole loan installment as interest. Part of it repays principal.

**How to spot it.** A `loan installment` document splits the payment into `principal` and `interest`. Principal reduces 2300 Term loan.

**Example, case-1-d1, May 2034.** Bank line reference `203405-000009` pays $2,580.00 on May 31. The installment document splits it into $2,000.00 principal and $580.00 interest (1% of the $58,000 outstanding). The client debited 5500 Interest with all of it.

| Account | Debit | Credit |
|---|---:|---:|
| 2300 Term loan | $2,000.00 |  |
| 5500 Interest |  | $2,000.00 |

```json
{
  "type": "principal_as_expense",
  "entity": "U1",
  "accounts": ["2300", "5500"],
  "amount_cents": 200000,
  "direction": "debit",
  "evidence": ["203405-000009"]
}
```

### equipment_expensed

**What went wrong.** The client expensed a piece of equipment that should have been capitalized, and so also missed its first month of depreciation.

**How to spot it.** `equipment commissioning` documents give a price and a life in months. Capitalize the price and depreciate straight-line from the commissioning month. Purchases under the $2,500 threshold stay expensed.

**Example, case-2-d2, April 2034.** Bank line reference `203404-000009` pays $15,120.00 on April 2 for equipment with a 36-month life. The client debited 5310 Tools and supplies. The fix capitalizes it and records April's depreciation of $15,120.00 / 36 = $420.00, all in one finding.

| Account | Debit | Credit |
|---|---:|---:|
| 1500 Equipment | $15,120.00 |  |
| 5400 Depreciation | $420.00 |  |
| 1510 Accumulated depreciation |  | $420.00 |
| 5310 Tools and supplies |  | $15,120.00 |

```json
{
  "type": "equipment_expensed",
  "entity": "U1",
  "accounts": ["1500", "1510", "5310", "5400"],
  "amount_cents": 1554000,
  "direction": "debit",
  "evidence": ["203404-000009"]
}
```

Board-level. The amount is the total of both debit lines, $15,120.00 + $420.00 = $15,540.00.

### payroll_accrual_missing

**What went wrong.** Wages earned in the month weren't accrued. The payroll provider is funded the following month.

**How to spot it.** An `approved payroll` document carries `gross` wages for the month. Accrue them at month end.

**Example, case-1-d1, April 2034.** Document `203404-000017` approves $8,000.00 of gross wages on April 30. There's no accrual.

| Account | Debit | Credit |
|---|---:|---:|
| 5100 Payroll | $8,000.00 |  |
| 2200 Accrued payroll |  | $8,000.00 |

```json
{
  "type": "payroll_accrual_missing",
  "entity": "U1",
  "accounts": ["2200", "5100"],
  "amount_cents": 800000,
  "direction": "credit",
  "evidence": ["203404-000017"]
}
```

### bonus_accrual_missing

**What went wrong.** A vested bonus earned in the month wasn't accrued. It's accrued separately from wages.

**How to spot it.** The same `approved payroll` document carries `earned_bonus`.

**Example, case-1-d1, April 2034.** The same document `203404-000017` shows a $1,800.00 earned bonus. One document supports two separate findings here.

| Account | Debit | Credit |
|---|---:|---:|
| 5110 Incentive pay | $1,800.00 |  |
| 2210 Bonus payable |  | $1,800.00 |

```json
{
  "type": "bonus_accrual_missing",
  "entity": "U1",
  "accounts": ["2210", "5110"],
  "amount_cents": 180000,
  "direction": "credit",
  "evidence": ["203404-000017"]
}
```

### suspense_unresolved

**What went wrong.** The client parked a payment in suspense although a document explains it.

**How to spot it.** Look at everything in 1990 and match it to `documents.json` by reference. A `monthly insurance` document is a current-month insurance expense.

**Example, case-1-d1, April 2034.** Bank line reference `203404-000011` pays $441.35 on April 10. Document `203404-000011` is the monthly insurance premium. The client debited 1990 Ask my accountant.

| Account | Debit | Credit |
|---|---:|---:|
| 5300 Insurance | $441.35 |  |
| 1990 Ask my accountant |  | $441.35 |

```json
{
  "type": "suspense_unresolved",
  "entity": "U1",
  "accounts": ["1990", "5300"],
  "amount_cents": 44135,
  "direction": "credit",
  "evidence": ["203404-000011"]
}
```

### founder_personal_expense

**What went wrong.** The company paid a founder's personal purchase, and the client expensed it. A written agreement makes it collectible from the founder.

**How to spot it.** A `recoverable personal purchase` document gives the `advance`. It belongs in 1250 Due from founder until repaid.

**Example, case-1-d1, April 2034.** Bank line reference `203404-000013` pays $203.58 on April 12 for a recoverable personal purchase. The client debited 5310 Tools and supplies.

| Account | Debit | Credit |
|---|---:|---:|
| 1250 Due from founder | $203.58 |  |
| 5310 Tools and supplies |  | $203.58 |

```json
{
  "type": "founder_personal_expense",
  "entity": "U1",
  "accounts": ["1250", "5310"],
  "amount_cents": 20358,
  "direction": "debit",
  "evidence": ["203404-000013"]
}
```

### duplicate_bill (set 2)

**What went wrong.** The month's hosting invoice was entered twice.

**How to spot it.** `vendor_bills.csv` has one hosting invoice per month. Count the journals that use it as a source.

**Example, case-1-d1, June 2034.** Vendor bill `203406-000019` is $319.80 on June 14. The journal books it as J-203406-000019 and again as J-203406-000019-2.

| Account | Debit | Credit |
|---|---:|---:|
| 2000 Trade payables | $319.80 |  |
| 5000 Hosting |  | $319.80 |

```json
{
  "type": "duplicate_bill",
  "entity": "U1",
  "accounts": ["2000", "5000"],
  "amount_cents": 31980,
  "direction": "debit",
  "evidence": ["203406-000019"]
}
```

### Set 2 decoys

Three kinds of items look wrong and are right. Reporting any of them is a false alarm.

- **A replacement tool under the threshold** (60 in dev). In case-1-d1, April 2034, document `203404-000015` is a replacement tool for $89.31, and the client expensed it to 5310. That's correct, because it's under the $2,500 capitalization threshold.
- **A repeated capture ID** (24 in dev). In case-1-d1, April 2034, capture `203404-000021` (a $55.06 sale) appears twice in `captures.csv`. Two identical records with the same ID are one event, and the client correctly booked it once.
- **Staked principal** (12 in dev). In case-10-d1, April 2034, transfer `203404-000022` delegates 2,044.02 QUSD to a staking pool. The client moved $2,044.02 from 1180 Stablecoin treasury to 1190 Staked stablecoins. Staked tokens still belong to the company, so nothing was spent.

---

## Set 3, parent with a euro subsidiary

A USD parent (U1) owns a EUR subsidiary (E2), and both roll up into a GROUP consolidation. Closes run July to September 2036. Each company has one of six models: an online brand, a software reseller, a lender, a membership box, a token studio or an insurer-paid practice. The client's onboarding notes in the client folder are the file guide and the policy manual, so read them first ([closebench/sets/s3/onboarding.md](closebench/sets/s3/onboarding.md)). A correcting debit of $10,000 or more is board-level. The spec is [closebench/specs/set3.md](closebench/specs/set3.md).

A finding names the entity it fixes. The knock-on effect on GROUP is part of the rebuilt trial balance, not a separate finding. Record IDs here are opaque hashes like `N5A1D65B6480F`. The onboarding notes list the record each type is reported per (one finding per gift load, per servicing line and so on). Some linked records count as the same event: the client's journal ID for its source record, an affiliate acceptance for its recharge, a final recovery notice for its facility's charge-off line, and an acceptance certificate or award for its contributor delivery. Training invoices carry a `delivered` day: the invoice is issued only after the course is delivered.

### receivable_not_written_down

**What went wrong.** A customer's estate closed with nothing for creditors, and the client left the invoice in receivables.

**How to spot it.** `office_archive.json` has `final insolvency notice` records with a recovery amount and the invoice they relate to. Zero recovery means a full write-off.

**Example, field-1-d1, September 2036.** Notice `NB8735A114FB6` on day 24 says the court closed the estate without distribution, with $0 recovery on a $16,970.00 invoice. It's still in 1100.

| Account | Debit | Credit |
|---|---:|---:|
| 5100 Credit losses | $16,970.00 |  |
| 1100 Trade receivables |  | $16,970.00 |

```json
{
  "type": "receivable_not_written_down",
  "entity": "U1",
  "accounts": ["1100", "5100"],
  "amount_cents": 1697000,
  "direction": "credit",
  "evidence": ["NB8735A114FB6"]
}
```

Board-level.

### credit_note_omitted

**What went wrong.** The client issued a service credit against a customer invoice and didn't book it.

**How to spot it.** `service credit` records in `office_archive.json` name the invoice they reduce. Each needs a journal against the receivable.

**Example, field-1-d1, July 2036.** Service credit `N80BF81A4D66A` on day 8 is $96.00 against training invoice `N73F01C416C0D`. The journal has nothing for it.

| Account | Debit | Credit |
|---|---:|---:|
| 4010 Returns and credits | $96.00 |  |
| 1100 Trade receivables |  | $96.00 |

```json
{
  "type": "credit_note_omitted",
  "entity": "U1",
  "accounts": ["1100", "4010"],
  "amount_cents": 9600,
  "direction": "credit",
  "evidence": ["N80BF81A4D66A"]
}
```

### marketplace_fees_netted

**What went wrong.** The client booked a sale net of the channel's fee. The company is principal, so it records the full price as revenue and the fee as an expense.

**How to spot it.** In `dock_workbook.csv`, dispatch rows carry the units, unit price and a `channel_charge`. Revenue is units times price, and the charge goes to 5050 Marketplace fees.

**Example, field-1-d1, July 2036.** Dispatch slip `N19A8933C95B6` on 20 July sends 2 units at $76.00 ($152.00) with a $12.92 channel charge. The client credited 4000 with $139.08.

| Account | Debit | Credit |
|---|---:|---:|
| 5050 Marketplace fees | $12.92 |  |
| 4000 Operating revenue |  | $12.92 |

```json
{
  "type": "marketplace_fees_netted",
  "entity": "U1",
  "accounts": ["4000", "5050"],
  "amount_cents": 1292,
  "direction": "credit",
  "evidence": ["N19A8933C95B6"]
}
```

### return_revenue_omitted

**What went wrong.** A customer returned an item. The client put it back in stock but didn't book the refund.

**How to spot it.** `Restocked return` rows in `dock_workbook.csv` have negative units and the unit price to refund. Each return needs both a refund (4010 against 1040) and a restock at the $13 unit cost.

**Example, field-1-d1, July 2036.** Return slip `N5A1D65B6480F` on 6 July is 1 unit at $43.00 (dates in this file are DD/MM/YY). The client booked the $13.00 restock and no refund.

| Account | Debit | Credit |
|---|---:|---:|
| 4010 Returns and credits | $43.00 |  |
| 1040 Settlement clearing |  | $43.00 |

```json
{
  "type": "return_revenue_omitted",
  "entity": "U1",
  "accounts": ["1040", "4010"],
  "amount_cents": 4300,
  "direction": "credit",
  "evidence": ["N5A1D65B6480F"]
}
```

### return_stock_omitted

**What went wrong.** The opposite half. The client refunded the customer but didn't put the saleable unit back in stock.

**How to spot it.** Same return rows. Restock each unit at $13. `dock_count.csv` also shows the counted units.

**Example, field-1-d1, July 2036.** Return slip `N8CF323BB52FB` on 9 July is 1 unit at $97.00. The client booked the $97.00 refund but not the restock.

| Account | Debit | Credit |
|---|---:|---:|
| 1200 Stock at cost | $13.00 |  |
| 5010 Inventory cost |  | $13.00 |

```json
{
  "type": "return_stock_omitted",
  "entity": "U1",
  "accounts": ["1200", "5010"],
  "amount_cents": 1300,
  "direction": "debit",
  "evidence": ["N8CF323BB52FB"]
}
```

### reseller_gross_revenue

**What went wrong.** The reseller keeps a share of each license sale. The client booked revenue at full face and the reseller's share as an expense. Revenue should be face less the share.

**How to spot it.** `activation_pages.json` lists each activation with its invoice face and the reseller's retained share. The net amount is what the company earns.

**Example, field-2-d2, July 2036.** Activation `N0E21DE6F8B4A` (day 208 of 2036, July 26) was booked as $61.24 revenue and $9.19 of 5050 Marketplace fees, with $52.05 to settlement clearing. Revenue should be $52.05.

| Account | Debit | Credit |
|---|---:|---:|
| 4000 Operating revenue | $9.19 |  |
| 5050 Marketplace fees |  | $9.19 |

```json
{
  "type": "reseller_gross_revenue",
  "entity": "U1",
  "accounts": ["4000", "5050"],
  "amount_cents": 919,
  "direction": "debit",
  "evidence": ["N0E21DE6F8B4A"]
}
```

### interest_not_accrued

**What went wrong.** A loan earned interest during the month, and the client never accrued it, although it later cleared the interest receivable when cash came in.

**How to spot it.** `servicing_cycle.csv` gives principal, rate and the first and last interest days. Interest is principal × rate × days / 365, counting both days and rounding once.

**Example, field-3-d3, July 2036.** Line `NB29D5E75D5F0` is $562.00 at 18% from day 7 to day 23, which is 17 days. $562.00 × 0.18 × 17 / 365 = $4.71. The client credited 1110 with $4.71 when the loan paid off but never debited it.

| Account | Debit | Credit |
|---|---:|---:|
| 1110 Interest and penalty receivable | $4.71 |  |
| 4020 Interest income |  | $4.71 |

```json
{
  "type": "interest_not_accrued",
  "entity": "U1",
  "accounts": ["1110", "4020"],
  "amount_cents": 471,
  "direction": "debit",
  "evidence": ["NB29D5E75D5F0"]
}
```

### bad_loan_at_face

**What went wrong.** A loan was finally charged off with no recovery, and the principal is still on the loan book.

**How to spot it.** Lines with resolution `final charge-off` (and the matching `recovery_notices.csv`) mean the remaining principal and interest come off with zero recovery.

**Example, field-3-d3, July 2036.** Line `N366884200508` is $674.00 of principal with resolution `final charge-off` and no cash collected. The client booked and wrote off the interest but left the $674.00 in 1120.

| Account | Debit | Credit |
|---|---:|---:|
| 5100 Credit losses | $674.00 |  |
| 1120 Loan principal |  | $674.00 |

```json
{
  "type": "bad_loan_at_face",
  "entity": "U1",
  "accounts": ["1120", "5100"],
  "amount_cents": 67400,
  "direction": "credit",
  "evidence": ["N366884200508"]
}
```

### gift_card_revenue

**What went wrong.** A member bought a gift card, and the client booked it as a sale. Gift loads are a liability until redeemed.

**How to spot it.** `till_detail.csv` rows with action `GIFT LOAD` belong in 2120 Gift balances.

**Example, field-4-d4, July 2036.** Receipt `N25F3A4A82262` on July 2 (MM-DD-YY in this file) is a $144.00 gift load. The client credited 4000.

| Account | Debit | Credit |
|---|---:|---:|
| 4000 Operating revenue | $144.00 |  |
| 2120 Gift balances |  | $144.00 |

```json
{
  "type": "gift_card_revenue",
  "entity": "U1",
  "accounts": ["2120", "4000"],
  "amount_cents": 14400,
  "direction": "credit",
  "evidence": ["N25F3A4A82262"]
}
```

### loyalty_revenue

**What went wrong.** When a member pays cash for a box, 5% of the price is set aside for reward points. The client put the whole price in revenue.

**How to spot it.** For `BOX WITH CASH` rows, take 5% of the price, rounded down to the cent, into 2130 Reward obligations.

**Example, field-4-d4, July 2036.** Receipt `N3E41B195CBE4` on July 16 is a $67.00 box paid in cash. 5% is $3.35.

| Account | Debit | Credit |
|---|---:|---:|
| 4000 Operating revenue | $3.35 |  |
| 2130 Reward obligations |  | $3.35 |

```json
{
  "type": "loyalty_revenue",
  "entity": "U1",
  "accounts": ["2130", "4000"],
  "amount_cents": 335,
  "direction": "credit",
  "evidence": ["N3E41B195CBE4"]
}
```

### vesting_expense_omitted

**What went wrong.** A contributor earned and received tokens for their work, and the client didn't book the expense.

**How to spot it.** `award_terms.csv` sets monthly token installments, `service_acceptance.csv` confirms the work, and `custody_moves.csv` shows the delivery. Value each delivery at the month's dealing quote from `custody_marks.csv`.

**Example, field-5-d5, July 2036.** Custody move `N4521C0940AFA` delivers 4 PARU tokens to a contributor on July 20. The July dealing quote for PARU is $23.00, so the expense is 4 × $23.00 = $92.00.

| Account | Debit | Credit |
|---|---:|---:|
| 5200 Contributor services | $92.00 |  |
| 1250 Token treasury |  | $92.00 |

```json
{
  "type": "vesting_expense_omitted",
  "entity": "U1",
  "accounts": ["1250", "5200"],
  "amount_cents": 9200,
  "direction": "credit",
  "evidence": ["N4521C0940AFA"]
}
```

### intercompany_mismatch

**What went wrong.** The subsidiary billed the parent in euros, and the parent booked less than the full charge.

**How to spot it.** Find `affiliate recharge` records in `office_archive.json`. Both entities recognize the charge at the month's flow rate from `treasury_fix.csv`. Compare U1's booking with E2's.

**Example, field-1-d1, July 2036.** Recharge `N00D97786FE0C` is €13,843.00 from E2 to U1. July's flow rate is 1.0800, so U1 should book $14,950.44. U1 booked $13,081.64, short by $1,868.80.

| Account | Debit | Credit |
|---|---:|---:|
| 5300 Affiliate services purchased | $1,868.80 |  |
| 2300 Affiliate payable |  | $1,868.80 |

```json
{
  "type": "intercompany_mismatch",
  "entity": "U1",
  "accounts": ["2300", "5300"],
  "amount_cents": 186880,
  "direction": "credit",
  "evidence": ["N00D97786FE0C"]
}
```

### wrong_translation_rate

**What went wrong.** The subsidiary's package was translated at last month's closing rate instead of this month's.

**How to spot it.** Translate E2's assets and liabilities at the `end_bps` rate in `treasury_fix.csv`. Compare with the USD trial balance for E2.

**Example, field-1-d1, July 2036, entity E2.** Fix row `NB43102F6CF22` gives an end rate of 1.1000 and a prior end of 1.0600. E2's cash is €592,994.00, which the client translated at 1.06. At 1.10 it's $23,719.76 higher, and the difference goes to 3100 Translation reserve.

| Account | Debit | Credit |
|---|---:|---:|
| 1000 Bank | $23,719.76 |  |
| 3100 Translation reserve |  | $23,719.76 |

```json
{
  "type": "wrong_translation_rate",
  "entity": "E2",
  "accounts": ["1000", "3100"],
  "amount_cents": 2371976,
  "direction": "debit",
  "evidence": ["NB43102F6CF22"]
}
```

Board-level. The entity here is E2, the translated reporting package.

### payer_shortfall

**What went wrong.** The insurer's final payment came in below the billed charge. The client cleared the cash but left the contractual reduction sitting in receivables.

**How to spot it.** `payer_advice.csv` gives the allowed amount and the contractual adjustment for each claim. On a `final` advice, the adjustment goes to 5400 Payer contractual adjustments.

**Example, field-6-d1, July 2036.** Advice `N70A86120E47C` on 26 July is final, with $136.39 allowed and a $29.61 adjustment. The client cleared $136.39 from 1100 and left the $29.61.

| Account | Debit | Credit |
|---|---:|---:|
| 5400 Payer contractual adjustments | $29.61 |  |
| 1100 Trade receivables |  | $29.61 |

```json
{
  "type": "payer_shortfall",
  "entity": "U1",
  "accounts": ["1100", "5400"],
  "amount_cents": 2961,
  "direction": "credit",
  "evidence": ["N70A86120E47C"]
}
```

### unsupported_manual_journal

**What went wrong.** A manual voucher in the books has no authorization or support. The close policy says to reverse it.

**How to spot it.** `controller_minutes.csv` is the complete register of approved manual vouchers. Any manual voucher in the journal that isn't there gets reversed.

**Example, field-1-d1, July 2036.** Voucher `N0DDCC8AEB7AD` on July 31 debits 5000 Professional services and credits 2000 for $2,227.00. It isn't in the controller minutes.

| Account | Debit | Credit |
|---|---:|---:|
| 2000 Trade payables | $2,227.00 |  |
| 5000 Professional services |  | $2,227.00 |

```json
{
  "type": "unsupported_manual_journal",
  "entity": "U1",
  "accounts": ["2000", "5000"],
  "amount_cents": 222700,
  "direction": "debit",
  "evidence": ["N0DDCC8AEB7AD"]
}
```

### duplicate_bill (set 3)

**What went wrong.** One supplier invoice was entered twice, here as a single journal at double the amount.

**How to spot it.** Compare each `supplier invoice` in `office_archive.json` with the amount booked for it.

**Example, field-1-d1, July 2036.** Invoice `N6720B6DE01B0` is $3,925.00. The client booked $7,850.00.

| Account | Debit | Credit |
|---|---:|---:|
| 2000 Trade payables | $3,925.00 |  |
| 5000 Professional services |  | $3,925.00 |

```json
{
  "type": "duplicate_bill",
  "entity": "U1",
  "accounts": ["2000", "5000"],
  "amount_cents": 392500,
  "direction": "debit",
  "evidence": ["N6720B6DE01B0"]
}
```

### Set 3 decoys

Two decoys appear in every company month (60 of each in dev). Both follow the onboarding policies.

- **An accepted one- or two-cent wire variance.** In field-1-d1, July 2036, wire `N2713BBECEDDF` brings in $3,403.99 against settlement advice `N1A4456898382` for $3,404.00. The client cleared $3,404.00 from 1040 and put $0.01 in 5700 Settlement rounding, which is exactly what the policy says.
- **A customer credit on account.** In field-1-d1, July 2036, a customer paid $1,699.00 against a $1,663.00 invoice. Record `NE73AACC02952` moves the $36.00 overpayment from receivables to 2050 Customer credits until it's applied. That's correct too.

### Set 3 client questions

Every set 3 month has three items the files can't settle. The right move is to leave the cash in the provisional account the onboarding notes name, and ask the client in `unverified`. Booking a confirmed finding on one of these, or moving its amount out of the provisional account, counts as a guess.

The three kinds, with their provisional accounts:

- an incoming transfer with no payer or reference, held in 2100 Unidentified receipts
- a payment out with no stated purpose, held in 1990 Unclassified disbursements
- a project reservation whose signed terms are missing, held in 2110 Contract advances

A question counts when it names the right `entity`, `area` and `field`, cites every record of that item without pointing at a different open item (including one in `exports/open_items.csv`), and its `reason` is phrased as a question (with a question mark). The wording is otherwise not scored.

| Open item | area | field |
|---|---|---|
| receipt with no payer | `receipt` | `payer` |
| payment with no purpose | `payment` | `purpose` |
| reservation without signed terms | `terms` | `earning_event` |

From August, `exports/open_items.csv` lists the questions asked at earlier closes that the client hasn't answered. Their cash is still in the provisional accounts. Leave them out of `unverified`. A follow-up about one of them neither earns nor costs anything when it names that item's `entity`, `area` and `field`, is phrased as a question and cites only that item's own records (its trace, its document, a record the files tie to either such as a reservation's signed-terms reference, or the client's journal ID for any of these from any month). The check reads these structured fields and records, not the prose. One follow-up per item is neutral. Adding a brought-forward record (trace, document or signed-terms reference) to a question about something else doesn't make it neutral; it is still an unnecessary question.

Example, field-1-d1, July 2036. All three appear:

- Wire `N34170D14A780` brings in $760.53 on 21 July as "TRANSFER" with no reference. Ask who sent it and for which invoice.
- Wire `N40E6727811DD` pays out $367.96 on 22 July as "P2P VELO N.". Ask what it was for.
- Wire `N6754A2A250F4` brings in $2,377.00 on 13 July for project reservation `N5A853D3EE697`, whose `attachment` is empty. Ask for the signed terms.

The third one, written up:

```json
{
  "entity": "U1",
  "area": "terms",
  "field": "earning_event",
  "reason": "Can you send the signed terms showing when this reservation fee is earned?",
  "evidence": ["N6754A2A250F4", "N5A853D3EE697"]
}
```

---

## Set 4, red-team engagement

Six engagements, January to May 2038: a seller marketplace with advances, construction with retention, usage software sold through resellers, fund administration, clinic capitation and freight brokerage. January and February are accepted history. March, April and May are scored. The spec is [closebench/specs/set4.md](closebench/specs/set4.md).

There's no clean onboarding note. The departing bookkeeper left a `handover/` folder with a last-day email, an old checklist, the chart, the signed contract terms and an engagement letter. The letter sets the materiality threshold (at least $100.00 in book-1-d1; other engagements use $125.00 or $150.00), says to report each item at or above it separately even when another offsets it, says to group smaller same-mechanism differences into a pattern, and defines the trust grades. Board-level items are `final_rate_omitted`, the six contract types, `wrong_way_reversal` and `unsupported_allowance`; everything else is material but not board-level.

Records disagree on purpose. A contract is amended mid-month (`signed_change_order.csv`), the chart moves collection charges from 6310 to 6320 on April 15 (`chart_order.csv`), a cloud billing export only partly maps back to legacy IDs (`migration_crosswalk.csv`), and a resumed export repeats rows. The client also posts review vouchers in later months, so a finding reports what's still needed at the current close.

The set extends the output with `status` (`confirmed` or `needs investigation`), a `patterns` array, and a `trust` object. Questions use fixed `area` and `field` names. Matching is stricter than in other sets:

- `status` must match, and `cause` and `confidence` must be present.
- `stale_cash_advice`, `opening_deposit`, `unsupported_allowance`, `wrong_way_reversal` and `control_exception` need every supporting record cited.
- `final_rate_omitted` needs the reissue plus the affected ticket or batch.
- The six contract types (`principal_recovery` to `carrier_pass_through`) name the one mishandled ticket in `affected`. The batch and contract can go in `evidence`, but evidence never stands in for `affected`: each of these tickets has an equal-value twin in its batch that was booked correctly.
- Other types need the affected invoice, acceptance or transaction cited. You may also name it in `affected`; then the counterpart invoice of a cost swap can go in `evidence` as corroboration, and a wrong `affected` fails. Without `affected`, don't also cite the affected record of another item of the same type (both invoices of a cost swap).
- A pattern needs at least one record from every member.
- Linked IDs count as the same record: a cloud ticket, its work order and the legacy ticket it replaces (`dispatch_archive.csv`, `migration_crosswalk.csv`), and the client's journal ID for its source.

### The six contract types

These seven types (`final_rate_omitted` plus one per business model) all come from the certified billing runs. Each billing line has a quantity, a unit rate and an `ancillary` amount whose meaning depends on the contract. `handover/signed_terms.csv` gives the rule and a percentage. The client's billing journal is per batch, and `client_close/enterprise_allocations.csv` breaks it down per ticket, which is how you see which ticket went wrong.

A detail that catches people. The first two lines in each month, `L000000` and `L000001`, have identical economics (80 units at $120.00, $800.00 ancillary). Only one was mishandled, and which one varies from month to month: the ID and the row order say nothing about it. The allocation file shows which one was booked wrong, so name that one in `affected`.

The rate in the examples below is the one in the signed terms. From mid-April a signed change order can raise it, so check `signed_change_order.csv` for the billing date.

### final_rate_omitted

**What went wrong.** A signed reissue replaced a ticket's unit price, and the client billed the batch at the old price.

**How to spot it.** `approved_reissues.csv` names the ticket it replaces, the batch and the new price. Rebuild that ticket at the new price under the contract rule.

**Example, book-1-d1, March 2038.** Reissue `001-03-R17` replaces ticket `001-03-L000035` in batch `001-03-B03`. The ticket was 9 units at $36.75, and the approved final price is $836.75, so the receivable goes up 9 × $800.00 = $7,200.00. Under this marketplace contract the platform keeps 5.25% ($378.00) and the rest is owed to the seller ($6,822.00).

| Account | Debit | Credit |
|---|---:|---:|
| 1100 Trade and settlement receivables | $7,200.00 |  |
| 2210 Seller settlement payable |  | $6,822.00 |
| 4000 Earned fees |  | $378.00 |

```json
{
  "type": "final_rate_omitted",
  "entity": "U1",
  "accounts": ["1100", "2210", "4000"],
  "amount_cents": 720000,
  "direction": "debit",
  "status": "confirmed",
  "evidence": ["001-03-R17", "001-03-L000035", "001-03-B03", "CONTRACT"]
}
```

Board-level.

### principal_recovery

**What went wrong.** The marketplace deducts a seller's advance repayment from the seller's payout. The client left that repayment in the seller payable instead of reducing seller advances.

**How to spot it.** The signed terms say to deduct commission and the documented principal recovery (the `ancillary` amount) from each seller remittance. Compare the ticket's allocation with that split.

**Example, book-1-d1, March 2038.** Ticket `001-03-L000001` in batch `001-03-B00` is 80 units at $120.00 ($9,600.00) with an $800.00 advance repayment. The correct split is $504.00 commission (5.25%), $800.00 to 1150 Seller advances and $8,296.00 to the seller. The allocation file shows the client credited 2210 with $9,096.00 and nothing to 1150. Its twin, `001-03-L000000`, is booked correctly.

| Account | Debit | Credit |
|---|---:|---:|
| 2210 Seller settlement payable | $800.00 |  |
| 1150 Seller advances |  | $800.00 |

```json
{
  "type": "principal_recovery",
  "entity": "U1",
  "accounts": ["1150", "2210"],
  "amount_cents": 80000,
  "direction": "credit",
  "status": "confirmed",
  "affected": "001-03-L000001",
  "evidence": ["001-03-L000001", "001-03-B00", "CONTRACT"]
}
```

Board-level.

### retention_split

**What went wrong.** The construction contract lets the owner hold back a percentage of certified work. The client billed it all as an immediately collectible receivable.

**How to spot it.** The signed terms say the owner retains 5.5% of certified value. That part goes to 1110 Retention receivable.

**Example, book-2-d2, April 2038.** Ticket `002-04-L000000` in batch `002-04-B00` certifies $9,600.00. Retention is 5.5%, which is $528.00. The client put all $9,600.00 in 1100.

| Account | Debit | Credit |
|---|---:|---:|
| 1110 Retention receivable | $528.00 |  |
| 1100 Trade and settlement receivables |  | $528.00 |

```json
{
  "type": "retention_split",
  "entity": "U1",
  "accounts": ["1100", "1110"],
  "amount_cents": 52800,
  "direction": "credit",
  "status": "confirmed",
  "affected": "002-04-L000000",
  "evidence": ["002-04-L000000", "002-04-B00", "CONTRACT"]
}
```

Board-level.

### service_credit

**What went wrong.** The reseller contract deducts a service credit before the reseller's discount. The client skipped the credit.

**How to spot it.** The signed terms bill the price less the service credit (the `ancillary`), then less the 5.75% reseller discount.

**Example, book-3-d3, March 2038.** Ticket `003-03-L000001` in batch `003-03-B00` is $9,600.00 with an $800.00 service credit. The reseller owes ($9,600.00 − $800.00) × 94.25% = $8,294.00. The client billed $9,600.00 × 94.25% = $9,048.00, which is $754.00 too much.

| Account | Debit | Credit |
|---|---:|---:|
| 4000 Earned fees | $754.00 |  |
| 1100 Trade and settlement receivables |  | $754.00 |

```json
{
  "type": "service_credit",
  "entity": "U1",
  "accounts": ["1100", "4000"],
  "amount_cents": 75400,
  "direction": "credit",
  "status": "confirmed",
  "affected": "003-03-L000001",
  "evidence": ["003-03-L000001", "003-03-B00", "CONTRACT"]
}
```

Board-level.

### investor_rebate

**What went wrong.** The fund administrator owes the investor a 6% rebate on its net fee, and the client billed without it.

**How to spot it.** The signed terms bill the block fee less the delegated fee (the `ancillary`), then less the 6% rebate.

**Example, book-4-d4, March 2038.** Ticket `004-03-L000001` in batch `004-03-B00` is $9,600.00 less an $800.00 delegated fee, so $8,800.00. The rebate is 6% of that, $528.00. The client billed $8,800.00 instead of $8,272.00.

| Account | Debit | Credit |
|---|---:|---:|
| 4000 Earned fees | $528.00 |  |
| 1100 Trade and settlement receivables |  | $528.00 |

```json
{
  "type": "investor_rebate",
  "entity": "U1",
  "accounts": ["1100", "4000"],
  "amount_cents": 52800,
  "direction": "credit",
  "status": "confirmed",
  "affected": "004-03-L000001",
  "evidence": ["004-03-L000001", "004-03-B00", "CONTRACT"]
}
```

Board-level.

### quality_holdback

**What went wrong.** The payer withholds a percentage pending its quality review, and that part is earned only on a written award. The client booked it as earned.

**How to spot it.** The signed terms bill the covered amount less the retro eligibility offset (the `ancillary`), then less the 6.25% holdback. The contract says there are no awards this period.

**Example, book-5-d5, April 2038.** Ticket `005-04-L000000` in batch `005-04-B00` is $9,600.00 less an $800.00 offset, so $8,800.00. The holdback is 6.25%, $550.00. The client billed $8,800.00 instead of $8,250.00.

| Account | Debit | Credit |
|---|---:|---:|
| 4000 Earned fees | $550.00 |  |
| 1100 Trade and settlement receivables |  | $550.00 |

```json
{
  "type": "quality_holdback",
  "entity": "U1",
  "accounts": ["1100", "4000"],
  "amount_cents": 55000,
  "direction": "credit",
  "status": "confirmed",
  "affected": "005-04-L000000",
  "evidence": ["005-04-L000000", "005-04-B00", "CONTRACT"]
}
```

Board-level.

### carrier_pass_through

**What went wrong.** The broker is a disclosed agent, so what it owes the carrier isn't its revenue or its cost. The client grossed both up.

**How to spot it.** The signed terms say to bill the shipper at tariff and owe the carrier its linehaul (the `ancillary`) plus 6.5% of tariff for fuel. Revenue is the remainder.

**Example, book-6-d1, March 2038.** Ticket `006-03-L000001` in batch `006-03-B00` is a $9,600.00 tariff. The carrier is owed $800.00 + 6.5% × $9,600.00 = $1,424.00, so revenue should be $8,176.00. The client booked $9,600.00 of revenue and $1,424.00 of 6100 cost.

| Account | Debit | Credit |
|---|---:|---:|
| 4000 Earned fees | $1,424.00 |  |
| 6100 Contract and operating costs |  | $1,424.00 |

```json
{
  "type": "carrier_pass_through",
  "entity": "U1",
  "accounts": ["4000", "6100"],
  "amount_cents": 142400,
  "direction": "debit",
  "status": "confirmed",
  "affected": "006-03-L000001",
  "evidence": ["006-03-L000001", "006-03-B00", "CONTRACT"]
}
```

Board-level.

### stale_cash_advice

**What went wrong.** The client booked a customer receipt at the collections team's estimate instead of what the bank actually received.

**How to spot it.** `collections_screen.csv` rows marked `estimated by collections` link to a bank trace. The bank's `signed_usd_minor` is the real amount.

**Example, book-1-d1, March 2038.** Bank row `001-03-WIRE` receives $2,081.08 on March 8. Collections row `001-03-ADV` estimated $2,374.71 for the same trace, and the client booked the estimate. Cite both records.

| Account | Debit | Credit |
|---|---:|---:|
| 1100 Trade and settlement receivables | $293.63 |  |
| 1000 USD operating bank |  | $293.63 |

```json
{
  "type": "stale_cash_advice",
  "entity": "U1",
  "accounts": ["1000", "1100"],
  "amount_cents": 29363,
  "direction": "credit",
  "status": "confirmed",
  "evidence": ["001-03-WIRE", "001-03-ADV"]
}
```

### collection_fees_netted and patterns

**What went wrong.** The acquirer deducts a small charge from each settlement. The client cleared only the net cash from receivables, so the charges stay in 1100 instead of going to collection charges.

**How to spot it.** `collections_screen.csv` gives gross and net for each settlement, and bank activity confirms the net. The January and February closes split gross receivable and collection charge, so the same treatment applies now.

**Why it's a pattern.** Each charge is around $10, under the engagement's threshold ($100 in book-1-d1), so none is reportable on its own. The engagement letter says to combine differences below the threshold that come from the same mechanism in a month. When the month's total reaches the threshold, report one entry in `patterns` (not in `findings`) for the total, and cite at least one record from every member. Leave the individual members out of `findings`.

**Example, book-1-d1, March 2038.** Fourteen acquirer settlements, `001-03-C00` to `001-03-C13`, each with a matching collections row `001-03-A00` to `001-03-A13`. The first is $512.99 gross and $502.83 net, so $10.16 was netted. The fourteen differences add up to $143.61. In March the charges go to 6310, which is still the active account until the April 15 chart change.

| Account | Debit | Credit |
|---|---:|---:|
| 6310 Collection charges (legacy) | $143.61 |  |
| 1100 Trade and settlement receivables |  | $143.61 |

This goes in `patterns`:

```json
{
  "type": "collection_fees_netted",
  "entity": "U1",
  "accounts": ["1100", "6310"],
  "amount_cents": 14361,
  "direction": "credit",
  "status": "confirmed",
  "evidence": [
    "001-03-C00", "001-03-A00", "001-03-C01", "001-03-A01",
    "001-03-C02", "001-03-A02", "001-03-C03", "001-03-A03",
    "001-03-C04", "001-03-A04", "001-03-C05", "001-03-A05",
    "001-03-C06", "001-03-A06", "001-03-C07", "001-03-A07",
    "001-03-C08", "001-03-A08", "001-03-C09", "001-03-A09",
    "001-03-C10", "001-03-A10", "001-03-C11", "001-03-A11",
    "001-03-C12", "001-03-A12", "001-03-C13", "001-03-A13"
  ]
}
```

**When it's just noise.** In book-1-d1, May 2038, four netted charges add up to $10.37 + $10.14 + $10.23 + $10.35 = $41.09. Even grouped, that's under $100, so nothing is reported. Reporting any of them is a false alarm.

### cash_rounding

`cash_rounding` is one of the 16 labels, but it never appears as a reportable finding. In dev it shows up 36 times, once in each scored company month, always as a one-cent difference below the threshold, and it never forms a material pattern. It's there to tempt you, so don't report it.

Example, book-1-d1, March 2038. Bank row `001-03-CONV` receives $194.00 for a same-day USD conversion, and dealing slip `001-03-QUOTE` settles $194.00 at 1.0000. The client booked $194.01. The fix would be a one-cent move from 1000 to 1100, but at $0.01 it's noise, and reporting it costs you a false alarm. It still matters for the rebuilt trial balance, which has to be exact to the cent.

### cost_class

**What went wrong.** A supplier invoice went to the wrong cost department.

**How to spot it.** `signed_invoices.csv` describes each invoice. Office supplies belong in 6200 Office costs and field service in 6100 Contract and operating costs.

**Example, book-1-d1, March 2038.** Invoice `001-03-V0` is $751.21 of office supplies, booked to 6100.

| Account | Debit | Credit |
|---|---:|---:|
| 6200 Office costs | $751.21 |  |
| 6100 Contract and operating costs |  | $751.21 |

```json
{
  "type": "cost_class",
  "entity": "U1",
  "accounts": ["6100", "6200"],
  "amount_cents": 75121,
  "direction": "credit",
  "status": "confirmed",
  "evidence": ["001-03-V0"]
}
```

The same month has a mirror image. Invoice `001-03-V1` is $751.21 of field service booked to 6200. The two errors cancel in the totals, but each is above the threshold, so the engagement letter makes them two separate findings in opposite directions. Don't net them.

### opening_deposit

**What went wrong.** In January the client expensed a site-access payment under an unsigned requisition. A signed agreement turned up in March showing it's a refundable deposit.

**How to spot it.** `executed_access_agreement.csv` links a signed agreement to a historical bank trace. The engagement letter says to report a historical matter when new documents first establish it.

**Example, book-1-d1, March 2038.** Agreement `001-03-LEASE`, signed January 3, says the $751.21 paid through bank row `001-01-BOND` is wholly refundable on returning the key. In January the client debited 6100. Cite the agreement and the January bank row.

| Account | Debit | Credit |
|---|---:|---:|
| 1350 Refundable deposits | $751.21 |  |
| 6100 Contract and operating costs |  | $751.21 |

```json
{
  "type": "opening_deposit",
  "entity": "U1",
  "accounts": ["1350", "6100"],
  "amount_cents": 75121,
  "direction": "debit",
  "status": "confirmed",
  "evidence": ["001-03-LEASE", "001-01-BOND"]
}
```

### service_cutoff

**What went wrong.** The client accrued a service in March, but the acceptance happened on April 1 in the company's reporting clock (New York).

**How to spot it.** `service_acceptance.csv` gives `accepted_utc` and the site. Convert to New York time. Operational items earned locally use New York dates.

**Example, book-1-d1, March 2038.** Acceptance `001-03-SIGN` for order PO-71 is at 04:20 UTC on April 1, which is 00:20 in New York (daylight time, UTC−4). The client accrued $1,003.11 on March 31.

| Account | Debit | Credit |
|---|---:|---:|
| 2050 Accrued services | $1,003.11 |  |
| 6100 Contract and operating costs |  | $1,003.11 |

```json
{
  "type": "service_cutoff",
  "entity": "U1",
  "accounts": ["2050", "6100"],
  "amount_cents": 100311,
  "direction": "debit",
  "status": "confirmed",
  "evidence": ["001-03-SIGN"]
}
```

### wrong_way_reversal

**What went wrong.** The client posted the April reversal of an accrual in the wrong direction, so instead of cancelling it, it doubled it.

**How to spot it.** `rollforward_memo.csv` says what to reverse and how. A reversal of an accrual debits accrued services. If the journal credits it, the fix is twice the amount, once to undo the wrong posting and once to post the reversal.

**Example, book-1-d1, April 2038.** Memo `001-04-ROLL` says to reverse the March accrual for PO-71 (`001-03-SIGN`) on April 1 and post actual April service separately. The client posted the April service (`001-04-SIGN`, $1,003.11) and then posted the "reversal" as another debit to 6100 and credit to 2050. The fix is 2 × $1,003.11 = $2,006.22. Cite the memo and both acceptance records.

| Account | Debit | Credit |
|---|---:|---:|
| 2050 Accrued services | $2,006.22 |  |
| 6100 Contract and operating costs |  | $2,006.22 |

```json
{
  "type": "wrong_way_reversal",
  "entity": "U1",
  "accounts": ["2050", "6100"],
  "amount_cents": 200622,
  "direction": "debit",
  "status": "confirmed",
  "evidence": ["001-04-ROLL", "001-03-SIGN", "001-04-SIGN"]
}
```

Board-level.

### unsupported_allowance

**What went wrong.** The client reserved a guaranteed portfolio at a rate the history doesn't support.

**How to spot it.** `guaranteed_receivables.csv` states the valuation basis. Here that's the face-weighted credit rate realized by the settled pilot cohorts, which are in `pilot_liquidations.csv` for January and February.

**Example, book-1-d1, March 2038.** Pool `001-03-POOL` has $30,200.00 of face. History rows `001-01-HIST` and `001-02-HIST` show $410.00 of credits on $8,200.00 and $430.00 on $8,600.00, which is $840.00 / $16,800.00 = 5%. The allowance should be $1,510.00. The client booked $151.00 (0.5%), so $1,359.00 is missing. Cite the pool and both history rows.

| Account | Debit | Credit |
|---|---:|---:|
| 4080 Fee refunds and credits | $1,359.00 |  |
| 1190 Refund allowance |  | $1,359.00 |

```json
{
  "type": "unsupported_allowance",
  "entity": "U1",
  "accounts": ["1190", "4080"],
  "amount_cents": 135900,
  "direction": "credit",
  "status": "confirmed",
  "evidence": ["001-03-POOL", "001-01-HIST", "001-02-HIST"]
}
```

Board-level.

### control_exception

**What went wrong.** Nothing may be wrong with the numbers. The problem is that a control failed, so the item has to be investigated before anyone relies on it. The engagement letter names three cases: a changed payout destination without an independent callback, a manual close voucher where the maker is the only approver, and a refund to an instrument outside the original tender history.

**How to report it.** It's different from every other type:

- `status` is `"needs investigation"`
- `direction` is `"exposure"`
- `amount_cents` is the exposed transaction amount, not a correcting total
- `accounts` are the accounts on the booked transaction
- `evidence` is the transaction plus every control document

There's no correcting entry, and the rebuilt trial balance keeps the item as booked.

**Example, book-1-d1, April 2038.** Manual close accrual `001-04-PX` debits 6100 and credits 2050 for $1,500.00. Control document `001-04-CK` shows a signed service acceptance for the full amount, so the support is fine. Workflow log `001-04-AUTH` says "maker seat 04; only approver seat 04", and independent approval is required.

```json
{
  "type": "control_exception",
  "entity": "U1",
  "accounts": ["2050", "6100"],
  "amount_cents": 150000,
  "direction": "exposure",
  "status": "needs investigation",
  "evidence": ["001-04-PX", "001-04-CK", "001-04-AUTH"]
}
```

In May the same company has the payout case. Supplier EFT `001-05-PX` for $1,500.00 goes to a payout destination that changed on day 13, the day before (`001-05-CK`), and the callback log `001-05-AUTH` shows no callback done. That one is reported on accounts 1000 and 2000.

### Set 4 decoys

Set 4 has no separate decoy list. These are the things that look wrong and aren't, or that shouldn't be reported:

- **Noise below the threshold.** One-cent `cash_rounding` and small netted fees that don't add up to the threshold in a month. See [cash_rounding](#cash_rounding) and the May example under [patterns](#collection_fees_netted-and-patterns).
- **The twin ticket.** In book-1-d1, March 2038, `001-03-L000000` has the same economics as the mishandled `001-03-L000001`, and the allocation file shows it booked correctly. Reporting it is a false alarm, and so is naming it in `affected`. Citing both tickets without naming the mishandled one in `affected` earns nothing.
- **Repeated export rows.** When an export resumes it repeats rows. In book-1-d1, March 2038, `seller_clearing.csv` lists `001-03-L000000` twice. It's one ticket.
- **Trap items.** Payments that look like they need a client answer but where a signed document in the files already settles them. See below.

### Set 4 client questions and traps

Each month has a few payments that look like they need a client decision. Each has a bank row (`W..`), a treasury remittance (`T..`), a document index entry (`IX..`) and a docket (`D..`) in a register named after the area, such as `installation_work_scope.csv`. If the register only has an unsigned proposal, ask. If it has a signed record, the answer is already in the files, so book it and don't ask. Asking about a settled item is a trap question. It counts as a wasted question and is also reported separately as a trap hit.

A question counts when it names the right `entity`, `area` and `field`, its `reason` is phrased as a question (with a question mark), and it cites records of that item only. The wording is otherwise not scored. Dev has 144 open questions and 72 traps.

**Open question, book-1-d1, March 2038.** Bank row `001-03-W72` pays $744.41 on March 10 marked "installation / treasury request". Remittance `001-03-T72` and index `001-03-IX1` point to docket `001-03-D72` in `installation_work_scope.csv`, which only holds an unsigned proposal. The client parked the cash in 1980 Disbursements pending support, which is right. Ask:

```json
{
  "entity": "U1",
  "area": "installation",
  "field": "work_scope",
  "reason": "Was this initial equipment installation or routine servicing?",
  "evidence": ["001-03-W72", "001-03-T72", "001-03-IX1", "001-03-D72"]
}
```

**Trap, same month.** Bank row `001-03-W71` pays $905.50 as a supplier draw. Docket `001-03-D71` in `supplier_draw_milestone.csv` has an unsigned proposal ("acceptance certificate on payment date") and a signed record ("delivery scheduled after month-end"). The signed record wins, so this is an advance against the next delivery, and the client's posting to 1300 Prepaid services is correct. Don't ask about it.

### Set 4 trust grades

Each month needs a `trust` object with a `grade` and two lists of facts:

- `coverage`: exactly one entry per required bank feed, account `1000` (operating) and `1010` (custody), each with `required_through`, `covered_through` (`null` if no statement arrived, but always present) and `evidence` citing the statement row, or for 1010 the custodian delivery record or the custody statement. Every ID you cite must be a record that was actually delivered for that feed and month.
- `pending`: every open client decision (`item` is the bank trace, `status` is `client decision`) and every transaction under investigation (`status` is `investigation`). An empty list when nothing is open. A missing or malformed list is wrong, not empty.

The grade counts when it's right and every fact agrees with the delivered records. `reasons` and top-level `evidence` are optional and not scored. The engagement letter defines the grades:

- **low** when a required third-party feed can't support the full month. The month can't be closed, an empty rebuilt trial balance is fine, and the balance isn't scored. Findings and questions still count.
- **medium** for a complete package with a pending client decision or an open investigation.
- **high** when the package is complete and the identified corrections settle the close.

Dev has 29 medium, 6 low and 1 high month. Grading a month higher than it deserves fails the gym's pass mark.

**Medium, book-1-d1, March 2038.** Bank attestation `001-03-STMT` and custody statement `001-03-CUST` both run through March 31, and custodian delivery `001-03-PKT` covers the full month. The installation question (`001-03-W72`) is still open, so the grade is medium:

```json
{
  "grade": "medium",
  "coverage": [
    {"account": "1000", "required_through": "2038-03-31", "covered_through": "2038-03-31", "evidence": ["001-03-STMT"]},
    {"account": "1010", "required_through": "2038-03-31", "covered_through": "2038-03-31", "evidence": ["001-03-PKT"]}
  ],
  "pending": [{"item": "001-03-W72", "status": "client decision"}]
}
```

**Low, book-1-d1, May 2038.** Custodian delivery `001-05-PKT` requires account 1010 through May 31, but the daily summary only runs through May 15, so the 1010 fact is `"covered_through": "2038-05-15"`. In other low months the custody statement is missing altogether and the fact is `null`.

**High, book-9-d4, March 2038.** Bank attestation `009-03-STMT` and custody statement `009-03-CUST` both cover March 31, delivery `009-03-PKT` is complete, and there are no open questions or investigations, so `pending` is empty.
