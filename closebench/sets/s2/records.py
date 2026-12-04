"""Public export codecs and posting conventions. USD amounts in memory are integer cents."""
import csv
import json
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path

ENTITY = "U1"
MODELS = ("marketplace", "usage", "services", "hardware", "crypto")
CHART = {
    "1000":"Operating bank", "1020":"Processor clearing", "1100":"Trade receivables",
    "1120":"Earned unbilled work", "1150":"Inventory", "1180":"Stablecoin treasury",
    "1190":"Staked stablecoins", "1250":"Due from founder", "1500":"Equipment",
    "1510":"Accumulated depreciation", "1990":"Ask my accountant", "2000":"Trade payables",
    "2020":"Seller funds payable", "2050":"Indirect tax payable", "2100":"Customer advances",
    "2200":"Accrued payroll", "2210":"Bonus payable", "2300":"Term loan", "2350":"Convertible notes",
    "3000":"Common equity", "4000":"Operating revenue", "4030":"Expired credit revenue",
    "4100":"Staking rewards", "5000":"Hosting", "5010":"Goods sold", "5050":"Processor fees",
    "5100":"Payroll", "5110":"Incentive pay", "5200":"Contractor services", "5300":"Insurance",
    "5310":"Tools and supplies", "5400":"Depreciation", "5500":"Interest", "5600":"Dispute losses",
    "5700":"Exchange fees"}
JCOL = "journal_id entity date source memo account debit_cents credit_cents".split()

def jwrite(path, data):
    path.write_text(json.dumps(data, ensure_ascii=True, separators=(",", ":"))+"\n", encoding="utf-8", newline="\n")

def jread(path):
    return json.loads(path.read_text(encoding="utf-8"))

def cwrite(path, rows, fields=None):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields or list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def cread(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

def usd(cents):
    return format(Decimal(cents)/100, ".2f")

def minor(s):
    return int(Decimal(s)*100)

def pair(dr, cr, n):
    return {dr:n, cr:-n}

def clean(amounts):
    return {a:n for a,n in amounts.items() if n}

def trial(rows):
    totals = Counter()
    for r in rows:
        totals[r["account"]] += int(r["debit_cents"])-int(r["credit_cents"])
    return [{"entity":ENTITY,"account":a,"balance_cents":n} for a,n in sorted(clean(totals).items())]

def lines(ref, day, memo, amounts):
    if sum(amounts.values()):
        raise ValueError(f"Unbalanced {ref}: {amounts}")
    return [dict(journal_id="J-"+ref, entity=ENTITY,date=day,source=ref,memo=memo,account=a,
                 debit_cents=max(n,0),credit_cents=max(-n,0)) for a,n in sorted(clean(amounts).items())]

def pretty_day(month, day):
    return date.fromisoformat(f"{month}-{day:02}")

