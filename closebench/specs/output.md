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
    {"entity": "U1", "area": "Bank", "reason": "Which customer sent the 2,153.71 transfer on the 21st, and for which invoice?", "evidence": ["example-bank-row"]}
  ]
}
```

**One finding per economic error**, even when two errors offset each other. A finding describes the correcting journal entry that fixes the client's books:

- `type`: one label from this set's list of finding types.
- `entity`: the entity whose books need the correction.
- `accounts`: every account the correcting entry changes, each listed once.
- `amount_cents`: the total of the correcting entry's debits, as a positive integer number of USD cents. For a compound correction, add up all its debits.
- `direction`: `debit` or `credit`, the correcting side on the lexicographically smallest account in `accounts`.
- `evidence`: the actual export record IDs (row IDs, tickets, traces, document refs) that prove the cause.
- `cause`: one plain sentence. `confidence`: a number from 0 to 1.

**Rebuilt trial balance.** The balance as it should stand after all corrections, covering every entity and every nonzero account. One row per entity and account, debits positive and credits negative, in integer USD cents. Balances are cumulative from inception, including income and expense accounts for the year to date. Zero accounts may be omitted.

**Unverified.** Items you could not settle from the files: `entity`, `area`, `reason` and any evidence IDs. In sets with client questions, each entry is a question to the client (see below).

### How a finding is matched

A finding matches a planted error when the entity, the complete account set, the direction and the type family agree, the amount is within one cent, and at least one cited evidence ID is shared. Wording of the cause and the confidence do not affect the match. Each report matches at most one error. Every unmatched report is a false alarm, including a second report of the same error. Reporting a correctly booked item that only looks wrong (a decoy) is a false alarm.

Cite only the records that prove the item. A finding or a question may cite at most 12 evidence IDs and a pattern at most 40. An item over its cap, or with a field of the wrong type, is treated as malformed and counts as one false alarm.

The rebuilt trial balance scores only if every signed account balance matches exactly.
