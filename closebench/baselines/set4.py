"""Set 4 baseline: bank-only. Compares estimated wire advices to the bank trace. Run with --input --month --output."""
import argparse
from pathlib import Path
import csv
import json

def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False)+"\n", encoding="utf-8", newline="\n")

def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))

def review(company, month):
    path=company/month
    exp=path/"exports"
    bank={r["row_id"]:r for r in rows(exp/"bank_activity.csv")}
    booked={}
    for line in rows(path/"client_close"/"journal.csv"):
        if line["account"]=="1000":
            src=line["source"]
            booked[src]=booked.get(src,0)+int(line["debit_cents"])-int(line["credit_cents"])
    findings=[]
    for advice in rows(exp/"collections_screen.csv"):
        ref=advice["bank_trace"]
        if ref not in bank or advice["status"]!="estimated by collections":
            continue
        excess=booked.get(ref,0)-int(bank[ref]["signed_usd_minor"])
        if excess:
            findings.append(dict(type="stale_cash_advice",entity="U1",accounts=["1000","1100"],amount_cents=abs(excess),
                direction="credit" if excess>0 else "debit",status="confirmed",evidence=[ref,advice["row_id"]],
                cause="The ledger used the collections estimate instead of the settled wire.",confidence=1))
    packet=rows(exp/"custodian_delivery.csv")[0]
    detail="Custody statement is missing." if not packet["through"] else "Custody statement stops before month-end."
    complete=packet["through"]==packet["required_through"]
    return dict(findings=findings,patterns=[],unverified=[],rebuilt_trial_balance=[],
                trust=dict(grade="low",reasons=["Only cash was reviewed." if complete else detail],evidence=[packet["row_id"]]))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--input",type=Path,required=True)
    p.add_argument("--month",required=True)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    dump(args.output/args.month/"findings.json",review(args.input,args.month))
