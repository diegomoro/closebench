"""Shared file format and ledger arithmetic. All ledger amounts are integer USD cents."""
import csv
import json
from collections import defaultdict
from pathlib import Path

COA = {
    "1000": "Operating bank USD", "1010": "Operating bank EUR", "1020": "Processor clearing",
    "1030": "Processor restricted reserve", "1040": "Payouts in transit", "1050": "Wallet treasury",
    "1060": "Wallet operations", "1100": "Accounts receivable", "1200": "Prepaid services",
    "1300": "Due from affiliate", "1990": "Bank suspense", "2000": "Accounts payable",
    "2010": "Card payable", "2020": "Accrued services", "2030": "Payroll taxes payable",
    "2100": "Deferred subscription revenue", "2300": "Due to affiliate", "3000": "Contributed equity",
    "4000": "Subscription revenue", "4010": "Customer refunds", "4100": "FX gain or loss",
    "4110": "Token fair value gain or loss", "5000": "Hosting", "5010": "Software services",
    "5020": "Marketing", "5030": "Wages", "5040": "Employer payroll taxes",
    "5050": "Processing fees", "5060": "Network fees",
}
HARM, FIX, BOARD = "harmless", "should fix", "would mislead a board or an investor"
FAMILIES = {
    "payout_as_revenue": "payout", "reserve_as_cash": "reserve", "annual_revenue_early": "annual",
    "refund_duplicate": "refund", "refund_omitted": "refund", "duplicate_bill": "vendor_duplicate",
    "unmatched_payment": "payment", "missing_accrual": "accrual", "prepaid_expensed": "prepaid",
    "payroll_tax_missing": "payroll", "expense_category": "classification", "card_omitted": "card",
    "own_wallet_expensed": "own_wallet", "wrong_token_price": "valuation", "network_fee_omitted": "network",
    "one_sided_intercompany": "intercompany", "fx_unbooked": "fx", "cutoff_early": "cutoff",
    "cutoff_late": "cutoff", "bank_plug": "bank_plug", "opening_mismatch": "opening",
}
def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=True) + "\n", encoding="utf-8", newline="\n")

def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))

def write_csv(path, rows, fields=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields or list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))

def trial(lines):
    balances = defaultdict(int)
    for row in lines:
        balances[row["entity"], row["account"]] += int(row["debit_cents"]) - int(row["credit_cents"])
    return [{"entity": e, "account": a, "balance_cents": n} for (e, a), n in sorted(balances.items()) if n]

def key(row):
    return row["entity"], row["account"]

def direction(account, other):
    return "debit" if account < other else "credit"

def entry(lines, entity, date, source, debit, credit, amount, memo, batch=None):
    if not amount:
        return
    if amount < 0:
        debit, credit, amount = credit, debit, -amount
    journal = batch or f"J{len(lines) + 1:05}"
    for acct, dr, cr in [(debit, amount, 0), (credit, 0, amount)]:
        lines.append(dict(journal_id=journal, entity=entity, date=date, source=source, memo=memo,
                          account=acct, debit_cents=dr, credit_cents=cr))

def opening(lines, balances, day):
    for r in balances:
        n = r["balance_cents"]
        lines.append(dict(journal_id="OPEN-"+r["entity"], entity=r["entity"], date=day, source="OPEN",
                          memo="Brought forward", account=r["account"], debit_cents=max(0,n),
                          credit_cents=max(0,-n)))
