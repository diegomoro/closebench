import csv
import json
from collections import Counter
from pathlib import Path

MONTHS = tuple(f"2038-{n:02}" for n in range(1, 6))
ENTITY = "U1"
# Contract types reported per mishandled billing ticket. A finding of one of these types names that ticket in
# `affected`; its other evidence (batch, contract) only corroborates.
CONTRACT_TYPES = ("principal_recovery", "retention_split", "service_credit", "investor_rebate", "quality_holdback",
                  "carrier_pass_through")
CHART = {
    "1000": "USD operating bank", "1010": "USD custody bank", "1100": "Trade and settlement receivables",
    "1110": "Retention receivable", "1150": "Seller advances", "1190": "Refund allowance",
    "1300": "Prepaid services", "1350": "Refundable deposits", "1500": "Equipment",
    "1980": "Disbursements pending support", "2000": "Trade and carrier payables",
    "2050": "Accrued services", "2100": "Deposits and unapplied receipts",
    "2210": "Seller settlement payable", "3000": "Paid-in capital", "4000": "Earned fees",
    "4080": "Fee refunds and credits", "6100": "Contract and operating costs",
    "6200": "Office costs", "6310": "Collection charges (legacy)", "6320": "Collection charges"
}

def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False)+"\n", encoding="utf-8", newline="\n")

def table(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(fields.split())
        writer.writerows(rows)

def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))

def balance(counter):
    return [dict(entity=ENTITY, account=k, balance_cents=v) for k,v in sorted(counter.items()) if v]

def pair(debit, credit, amount):
    return {debit: amount, credit: -amount}

def subtract(left, right):
    delta = Counter(left)
    delta.subtract(right)
    return {k:v for k,v in delta.items() if v}

def level(seed):
    return 1 + (seed-1) % 5
