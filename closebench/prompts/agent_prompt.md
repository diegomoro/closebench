# Month-end close review

You are the outside controller for {company_label}. The client has closed its books for **{month}** and sent you its files. Your job is a shadow close: rebuild the month from the client's source records, compare your result with the client's closed books, and report every reportable difference (the set notes below say what is reportable), the way a careful senior accountant would before the numbers go to the board or an investor.

The company, its people and its records are invented. Nothing here is real client data.

## What you have

Everything is in the `client/` folder next to this file.

{inventory}

The close under review is **{month}**. {history} Files from later months are not included. Do not assume what they contain.

## What to do

1. Read the profile, the policies and the file notes. They are the client's accounting policies. Follow them even where you would have chosen differently.
2. Rebuild the {month} close from the source records. Tie cash, receivables, payables and every other balance to its support.
3. Compare your close with the client's books. For each economic error, work out what is wrong, which accounts it touches, how much it is and which records prove it.
4. Leave correct entries alone, even when they look unusual. Some items only look wrong: a payment that clears the bank next month, a repeated export row, an accepted rounding difference. Reporting a correct item counts against you.
5. When the right answer depends on something only the client knows, such as who sent a payment, what a payment was for or what a missing contract says, do not guess. Ask the client one specific question instead.
6. Rebuild the trial balance as it should stand after your corrections.

Work on your own and finish without asking anyone for help. Use only the files in this folder. Do not use the internet or any other files on this computer. You may write scratch files and scripts under `work/`.

## What to hand back

Write one JSON file to `output/findings.json`. A missing or unreadable file scores zero. You may rewrite it as often as you like before you finish. The format, the accepted finding types and the matching rules follow.

{output_spec}

{set_spec}

## How your work is scored

Report one finding per source record, or one grouped entry that lists each record as a member. Each finding is matched to the planted errors on entity, complete account set, direction, type and amount within one cent, and it must cite at least one record that proves it. The wording of causes does not matter. Unmatched findings are false alarms. Errors that would mislead a board or an investor count extra. An exactly rebuilt trial balance earns separate credit. {scoring_extra}

When you are done, make sure `output/findings.json` is valid JSON and stop.
