"""Set 1 baseline: tie the bank and processor payouts, look for duplicates. Run with --input --month --output."""
import argparse
from decimal import Decimal
from pathlib import Path

import csv
import json
from collections import defaultdict

# Helpers inlined so this file runs on its own. Ledger amounts are integer USD cents.
def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")

def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))

def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))

def trial(lines):
    balances = defaultdict(int)
    for row in lines:
        balances[row["entity"], row["account"]] += int(row["debit_cents"]) - int(row["credit_cents"])
    return [{"entity": e, "account": a, "balance_cents": n} for (e, a), n in sorted(balances.items()) if n]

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

def review(month):
    epath,cl=month/"exports",month/"client_close"
    gl=read_csv(cl/"journal.csv")
    findings=[]
    unable=[]
    gross_corrections={}
    def report(kind,e,dr,cr,n,refs,why):
        findings.append(dict(type=kind,entity=e,accounts=sorted([dr,cr]),amount_cents=n,
                        direction=direction(dr,cr),evidence=refs,cause=why,confidence=0.98))
    def booked(source,account,side):
        return sum(int(x[side+"_cents"]) for x in gl if x["source"]==source and x["account"]==account)
    def refrows(table):
        return read_csv(epath/(table+".csv"))
    banks={x["row_id"]:x for f in epath.glob("bank_*.csv") for x in read_csv(f)}
    bank_summary=refrows("statement_balances")
    payouts={x["batch"]:x for x in refrows("payouts")}
    activity=refrows("processor_activity")
    for batch,p in payouts.items():
        items=[x for x in activity if x["Payout ID"]==batch]
        if sum(int(x["Amount (minor)"]) for x in items)!=int(p["net_cents"]):
            unable.append(dict(entity=p["entity"],area="Payout",reason="Batch detail differs from the payout total.",
                               evidence=[p["row_id"]]))
    for b in banks.values():
        src,e=b["row_id"],b["entity"]
        p=payouts.get(b["Narrative "])
        if p and booked(src,"4000","credit")==int(p["net_cents"]):
            report("payout_as_revenue",e,"4000","1040",int(p["net_cents"]),[src,p["row_id"]],
                   "The deposit credited sales after the processor batch had already cleared customer invoices.")
        elif p and booked(src,"4000","credit"):
            items=[x for x in activity if x["Payout ID"]==p["batch"]]
            gross=sum(int(x["Amount (minor)"]) for x in items if x["Event"]=="charge")
            fee=-sum(int(x["Amount (minor)"]) for x in items if x["Event"]=="fee")
            refunds=-sum(int(x["Amount (minor)"]) for x in items if x["Event"]=="refund")
            if (booked(src,"4000","credit")==gross and booked(src,"5050","debit")==fee
                    and booked(src,"4010","debit")==refunds and gross-fee-refunds==int(p["net_cents"])):
                legs={"1040":-int(p["net_cents"]),"4000":gross,"4010":-refunds,"5050":-fee}
                gross_corrections[src]=legs
                findings.append(dict(type="payout_as_revenue",entity=e,accounts=sorted(legs),amount_cents=gross,
                                 direction="credit",evidence=[src,p["row_id"]],confidence=.99,
                                 cause="The deposit booked sales, fees and refunds already present in the batch."))
    for v in refrows("vendor_bills"):
        src=v["row_id"]
        n=int(Decimal(v["gross"])*100)
        if booked(src,"2000","credit")==2*n:
            report("duplicate_bill",v["entity"],"2000","5000",n,[src],"Two payable credits reference one hosting invoice.")
    for p in refrows("vendor_payments"):
        src=p["bank_row"]
        n=int(p["amount_cents"])
        if booked(src,"5000","debit")==n:
            report("unmatched_payment",p["entity"],"2000","5000",n,[src,p["row_id"]],
                   "The linked bill payment debited hosting expense a second time.")
    for c in refrows("capital"):
        src=c["bank_row"]
        n=int(c["subscription_cents"])
        if booked(src,"1990","credit")==n:
            report("bank_plug",c["entity"],"1990","3000",n,[src,c["row_id"]],
                   "A capital receipt was reconciled through the bank suspense account.")
    corrections=[]
    for f in findings:
        if f["evidence"][0] in gross_corrections:
            for acct,n in gross_corrections[f["evidence"][0]].items():
                corrections.append(dict(entity=f["entity"],account=acct,debit_cents=max(n,0),credit_cents=max(-n,0)))
            continue
        a,b=f["accounts"]
        if f["direction"]=="credit":
            a,b=b,a
        entry(corrections,f["entity"],"","",a,b,f["amount_cents"],"")
    remaining={(x["entity"],x["account"]):x["balance_cents"] for x in trial(gl+corrections)}
    for s in bank_summary:
        acct="1000" if s["currency"]=="USD" else "1010"
        rate=Decimal(1) if acct=="1000" else Decimal(next(x["closing_usd_per_eur"] for x in refrows("fx_rates") if x["entity"]==s["entity"]))
        if remaining.get((s["entity"],acct),0)!=int(int(s["closing_minor"])*rate):
            unable.append(dict(entity=s["entity"],area="Bank",reason="Statement and rebuilt bank balance differ. Cause unresolved.",
                               evidence=[s["row_id"]]))
    return dict(findings=findings,rebuilt_trial_balance=trial(gl+corrections),unverified=unable)

def run(src,out,month):
    write_json(out/month/"findings.json",review(src/month))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--input",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--month",required=True)
    args=p.parse_args()
    run(args.input,args.output,args.month)

