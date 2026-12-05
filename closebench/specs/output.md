## Output format

Write one UTF-8 JSON object, `findings.json`. Use an empty array for any section with no entries. Sections a set does not use may be omitted.

```json
{
  "findings": [{
    "type": "duplicate_bill",
    "entity": "U1",
    "accounts": ["2000", "5000"],
    "amount_cents": 18460,
    "direction": "debit",
    "evidence": ["example-vendor-row"],
    "cause": "The client entered the same hosting invoice twice.",
    "confidence": 0.98
  }],
  "rebuilt_trial_balance": [
    {"entity": "U1", "account": "1000", "balance_cents": 50000},
    {"entity": "U1", "account": "3000", "balance_cents": -50000}
  ],
  "unverified": [
    {"entity": "U1", "area": "receipt", "field": "payer", "reason": "Which customer sent the 2,153.71 transfer on the 21st, and for which invoice?", "evidence": ["example-bank-row"]}
  ]
}
```

**One finding per economic error**, even when two errors offset each other. The unit is the source record the error sits on (one invoice, receipt, ticket, servicing line, voucher and so on). Sets 3 and 4 name the record for each type. Two errors of the same type on two records are two findings, even when one journal could correct both. A finding describes the correcting journal entry that fixes the client's books:

- `type`: one label from this set's list of finding types.
- `entity`: the entity whose books need the correction.
- `accounts`: every account the correcting entry changes, each listed once.
- `amount_cents`: the total of the correcting entry's debits, as a positive integer number of USD cents. For a compound correction, add up all its debits.
- `direction`: `debit` or `credit`, the correcting side on the lexicographically smallest account in `accounts`.
- `evidence`: the actual export record IDs (row IDs, tickets, traces, document refs) that prove the cause.
- `cause`: one plain sentence. `confidence`: a number from 0 to 1.

**Grouped findings.** You may report several errors of one type that share the entity, the account set and the direction as one entry, if you list every member with its own amount and evidence. The members must add up to the entry's `amount_cents`. The scorer splits the entry into its members and scores each one as a separate finding, so a group is worth exactly what its members are worth. A combined entry without `members` is one finding of the wrong unit, so it matches nothing. A group whose members do not add up, or that has a member without a positive integer `amount_cents`, counts as one false alarm. Once the amounts add up, each member is checked on its own: a member with malformed evidence is one false alarm, and the other members still score.

```json
{"type": "duplicate_bill", "entity": "U1", "accounts": ["2000", "5000"], "amount_cents": 30460, "direction": "debit",
 "members": [{"amount_cents": 18460, "evidence": ["example-vendor-row"]},
             {"amount_cents": 12000, "evidence": ["another-vendor-row"]}],
 "cause": "Two hosting invoices were each entered twice.", "confidence": 0.9}
```

**Rebuilt trial balance.** The balance as it should stand after all corrections, covering every entity and every nonzero account. One row per entity and account, debits positive and credits negative, in integer USD cents. Balances are cumulative from inception, including income and expense accounts for the year to date. Zero accounts may be omitted.

**Unverified.** Items you could not settle from the files: `entity`, `area`, `reason` and any evidence IDs. In sets with client questions, each entry is a question to the client (see below).

### How a finding is matched

A finding matches a planted error when the entity, the complete account set, the direction and the type family agree, the amount is within one cent, and at least one cited evidence ID is shared. In sets 3 and 4 a record that the public files document as the same event counts as that record (see the set's notes). Wording of the cause and the confidence do not affect the match. For a compound correction the match checks the account set, the direction on the lowest account and the debit total, not how the total splits across accounts; that split is tested only by the exact rebuilt trial balance. Each report matches at most one error. Every unmatched report is a false alarm, including a second report of the same error. Reporting a correctly booked item that only looks wrong (a decoy) is a false alarm.

Cite only the records that prove the item. A finding, a group member or a question may cite at most 12 evidence IDs, a pattern at most 40, and a group may list at most 40 members. An item over its cap, or with a field of the wrong type, is treated as malformed and counts as one false alarm.

The rebuilt trial balance scores only if every signed account balance matches exactly.
