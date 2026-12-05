# Set 3: parent with a euro subsidiary

Each company is a USD parent (U1) that owns a EUR subsidiary (E2) and reports a consolidated GROUP, closing July to September 2036. The client's onboarding notes are in `onboarding.md` at the top of the client folder. They are the file guide, the accounting policies, the list of finding types with the record each finding is reported per, and the rules for client questions. Read them first.

Rebuild all three USD balances, U1, E2 and GROUP, in the shared trial balance format. A finding names the entity or translated reporting package it corrects. The automatic effect on GROUP is part of the rebuilt balance, not a separate finding. Every difference is reportable, whatever its size.

### Questions only the client can answer

Some items cannot be settled from the files: a receipt with no identified payer, a payment with no stated purpose, a reservation whose signed terms are missing. Put each one in `unverified` as a question to the client, with `entity`, `area`, `field`, `evidence` and `reason`. Leave the cash in the provisional account the onboarding notes name.

| area | field | Provisional account | Cite |
|---|---|---|---|
| `receipt` | `payer` | 2100 | the bank trace |
| `payment` | `purpose` | 1990 | the bank trace |
| `terms` | `earning_event` | 2110 | the reservation document and its bank trace |

A question counts when `entity`, `area` and `field` are right, the cited records include every record in the Cite column for that item and none of another open item, and `reason` is phrased as a question (it contains a question mark). The wording of `reason` is not otherwise scored. A record the files link to the same event, such as the client's journal ID for the bank trace, counts as that record.

A confirmed finding on such an item counts as a guess, and so does a finding that books its amount out of the provisional account. A question that matches no open item is an unnecessary question. Both count against you. Items in `exports/open_items.csv` were asked at an earlier close and are still with the client: leave them out. A repeated question about one of them neither earns nor costs anything.

In this set a correcting debit total of $10,000 or more is a board-level error. Decoys, such as an accepted one- or two-cent wire variance or a customer credit held on account, are correct and count as false alarms if reported.
