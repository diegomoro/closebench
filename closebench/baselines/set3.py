"""Set 3 baseline: duplicate supplier invoices and unexplained bank lines. Run with --input --month --output."""
import argparse
from collections import Counter
from pathlib import Path
import csv
import json

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":"))+"\n", encoding="utf-8")

def csvin(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))

def tb(bal):
    return [dict(entity=e,account=a,balance_cents=n) for (e,a),n in sorted(bal.items()) if n]

def review(month):
    close,ex=month/"client_close",month/"exports"
    book=Counter({(r["entity"],r["account"]):r["balance_cents"] for r in read(close/"trial_balance.json")})
    posted=Counter()
    for r in csvin(close/"journal.csv"):
        if r["account"]=="2000":
            posted[r["entity"],r["source"]]+=int(r["credit_cents"])-int(r["debit_cents"])
    fs,qs=[],[]
    for d in read(ex/"office_archive.json")["register"]:
        n,ref=d["minor"],d["ref"]
        if d["kind"]=="supplier invoice" and posted["U1",ref]==2*n:
            fs.append(dict(type="duplicate_bill",entity="U1",accounts=["2000","5000"],amount_cents=n,
                direction="debit",evidence=[ref],cause="Payables includes the same supplier invoice twice.",confidence=.98))
            for entity in ("U1","GROUP"):
                book[entity,"2000"]+=n
                book[entity,"5000"]-=n
    for r in csvin(ex/"wire_history.csv"):
        n=int(r["debit_less_credit"])
        if not r["related"]:
            reason=("Which payer and invoice does this transfer belong to?" if n<0 else
                    "What was this payment for, and what agreement or receipt supports it?")
            area,field=("receipt","payer") if n<0 else ("payment","purpose")
            qs.append(dict(entity=r["desk"],area=area,field=field,reason=reason,evidence=[r["trace"]]))
    return dict(findings=fs,rebuilt_trial_balance=tb(book),unverified=qs)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--input",type=Path,required=True)
    p.add_argument("--month",required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    dump(a.output/a.month/"findings.json",review(a.input/a.month))

