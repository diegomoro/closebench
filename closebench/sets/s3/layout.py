"""File conventions and integer money arithmetic for set 3."""
import csv
import json
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

MODELS = ("brand", "reseller", "lender", "membership", "studio", "practice")
MONTHS = ("2036-07", "2036-08", "2036-09")
BOARD = "would mislead a board or an investor"
CHART = {
    "1000":"Bank", "1040":"Settlement clearing", "1100":"Trade receivables",
    "1110":"Interest and penalty receivable", "1120":"Loan principal", "1200":"Stock at cost",
    "1250":"Token treasury", "1400":"Investment in subsidiary", "1300":"Affiliate receivable", "1990":"Unclassified disbursements",
    "2000":"Trade payables", "2050":"Customer credits", "2100":"Unidentified receipts",
    "2110":"Contract advances", "2120":"Gift balances", "2130":"Reward obligations",
    "2300":"Affiliate payable", "3000":"Paid-in capital", "3100":"Translation reserve",
    "4000":"Operating revenue", "4010":"Returns and credits", "4020":"Interest income",
    "4030":"Late charges", "4100":"Affiliate services", "5000":"Professional services",
    "5010":"Inventory cost", "5050":"Marketplace fees", "5100":"Credit losses",
    "5200":"Contributor services", "5300":"Affiliate services purchased",
    "5400":"Payer contractual adjustments", "5600":"Currency and token remeasurement",
    "5700":"Settlement rounding",
}
TYPES = {
    "receivable_not_written_down":"A documented final loss remains in trade receivables.",
    "credit_note_omitted":"An issued credit is missing from the ledger.",
    "marketplace_fees_netted":"A marketplace charge reduced sales instead of increasing fees.",
    "return_revenue_omitted":"An accepted return still sits in sales.",
    "return_stock_omitted":"Saleable returned units are missing from warehouse stock.",
    "reseller_gross_revenue":"Sales include the reseller's contractual share.",
    "interest_not_accrued":"Earned daily interest is missing.",
    "bad_loan_at_face":"Written-off principal remains on the loan book.",
    "gift_card_revenue":"An unredeemed gift issue went to sales.",
    "loyalty_revenue":"The amount allocated to outstanding reward points went to sales.",
    "vesting_expense_omitted":"An earned contributor token installment was omitted.",
    "intercompany_mismatch":"An affiliate booked an incomplete intercompany charge.",
    "wrong_translation_rate":"A foreign closing balance was translated at a superseded rate.",
    "payer_shortfall":"The final contractual reduction on a claim remains collectible in the books.",
    "unsupported_manual_journal":"A manual posting has no authorization or support under the close policy.",
    "duplicate_bill":"A supplier bill was entered twice.",
}

# The decision each kind of open item needs from the client: area -> (field, provisional account).
QUESTION_FIELDS = {"receipt": ("payer", "2100"), "payment": ("purpose", "1990"), "terms": ("earning_event", "2110")}

def money(cents):
    return f"${Decimal(cents)/100:,.2f}"

def cents(s):
    return int(Decimal(s.replace("$", "").replace(",", ""))*100)

def rate(n, basis):
    return int((Decimal(n)*basis/10000).quantize(Decimal(1), rounding=ROUND_HALF_UP))

def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":"))+"\n", encoding="utf-8", newline="\n")

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def csvout(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(fields.split())
        w.writerows(rows)

def csvin(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))

def balance(records):
    out = Counter()
    for entity, account, amount in records:
        out[entity, account] += amount
    return out

def tb(bal):
    return [dict(entity=e,account=a,balance_cents=n) for (e,a),n in sorted(bal.items()) if n]

def post(d, dr, cr, n):
    d[dr] += n
    d[cr] -= n

