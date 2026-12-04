"""Set 2 baseline: a few document-to-ledger checks. Run with --input --month --output."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import csv
import json
from decimal import Decimal

ENTITY = "U1"

def jwrite(path, data):
    path.write_text(json.dumps(data, ensure_ascii=True, separators=(",", ":"))+"\n", encoding="utf-8")

def jread(path):
    return json.loads(path.read_text(encoding="utf-8"))

def cread(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

def minor(s):
    return int(Decimal(s)*100)

def pair(dr, cr, n):
    return {dr:n, cr:-n}

def trial(rows):
    totals = Counter()
    for r in rows:
        totals[r["account"]] += int(r["debit_cents"])-int(r["credit_cents"])
    return [{"entity":ENTITY,"account":a,"balance_cents":n} for a,n in sorted(totals.items()) if n]

def review(month):
    journal = cread(month/"client_close"/"journal.csv")
    posted = defaultdict(Counter)
    for r in journal:
        posted[r["source"]][r["account"]] += int(r["debit_cents"])-int(r["credit_cents"])
    findings,adjustments = [],[]
    def fix(ref,kind,dr,cr,n,why):
        legs = pair(dr,cr,n)
        accounts = sorted(legs)
        findings.append(dict(type=kind,entity=ENTITY,accounts=accounts,amount_cents=n,
                 direction="debit" if accounts[0]==dr else "credit",evidence=[ref],cause=why,confidence=.99))
        for a,v in legs.items():
            adjustments.append(dict(account=a,debit_cents=max(v,0),credit_cents=max(-v,0)))
    ex = month/"exports"
    for b in cread(ex/"vendor_bills.csv"):
        ref,n = b["row_id"],minor(b["gross"])
        if posted[ref]["2000"]==-2*n:
            fix(ref,"duplicate_bill","2000","5000",n,"Two hosting charges reference one supplier invoice.")
    for d in jread(ex/"documents.json")["documents"]:
        ref,k = d["ticket"],d["instrument"]
        if k=="loan installment" and posted[ref]["5500"]==d["interest"]+d["principal"]:
            fix(ref,"principal_as_expense","2300","5500",d["principal"],"The installment includes a principal repayment.")
        if k=="monthly insurance" and posted[ref]["1990"]==d["premium"]:
            fix(ref,"suspense_unresolved","5300","1990",d["premium"],"The policy identifies the payment in suspense as this month's premium.")
    return dict(findings=findings,rebuilt_trial_balance=trial(journal+adjustments),unverified=[])

if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--input",required=True,type=Path)
    p.add_argument("--month",required=True)
    p.add_argument("--output",required=True,type=Path)
    a = p.parse_args()
    out = a.output/a.month
    out.mkdir(parents=True,exist_ok=True)
    jwrite(out/"findings.json",review(a.input/a.month))

