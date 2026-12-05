"""Create operating support, treasury statements and office records for one month."""
from collections import Counter
from datetime import date, timedelta
from .layout import csvout, dump, money
from .feeds import operating

def export_month(ex, profile, month, count, rng, uid, state):
    period=month.isoformat()[:7]
    idx=month.month-7
    bank=[]
    docs=[]
    def bankline(entity,d,amount,description,reference=""):
        ref=uid()
        bank.append((ref,entity,"USD" if entity=="U1" else "EUR",d,amount,description,reference))
        return ref
    def doc(kind,d,amount,**more):
        ref=uid()
        docs.append(dict(ref=ref,kind=kind,day=d,minor=amount,**more))
        return ref
    if idx==0:
        for ent,n in (("U1",1800000000),("E2",60000000)):
            ref=doc("equity subscription" if ent=="U1" else "subsidiary subscription",1,n,entity=ent)
            bankline(ent,1,n,"BOOK TRANSFER",ref)
            if ent=="E2":
                bankline("U1",1,-n*10800//10000,"EQUITY SUBSCRIPTION",ref)
    old_warehouse=state.get("next_warehouse_bill")
    if old_warehouse:
        ref,n=old_warehouse
        bankline("U1",12,-n,"WAREHOUSE TERMS",ref)
    settlements=operating(ex,profile["business_model"],count,month,rng,uid,state)
    for channel,n in settlements.items():
        if n:
            ref=doc("settlement advice",28,n,channel=channel)
            bankline("U1",28,n,"CLEARING "+channel,ref)
    fees=rng.randint(3500,8500)*100
    purchase=doc("supplier invoice",6,fees,supplier="Luneth Office",purchase_order=None)
    if state.get("supplier"):
        old_ref,n=state["supplier"]
        bankline("U1",8,-n,"ACH DEBIT",old_ref)
    state["supplier"]=(purchase,fees)
    # Service invoices outside the operating subledger are billed to individual trade accounts.
    debt=state.setdefault("trade",[])
    for ref,name,n in debt:
        bankline("U1",16,n,"REMIT "+name,ref)
    debt.clear()
    for i in range(5):
        name=f"Ruvek {idx+1}{chr(65+i)}"
        gross=rng.randrange(120,2100)*100
        if i==1 and rng.random()<0.25:
            gross=rng.randrange(11000,18000)*100
        # Training invoices are issued only after the course is delivered. Delivered is that calendar day.
        invoice=doc("training invoice",2,gross,customer=name,due=(month+timedelta(days=9)).isoformat(),delivered=1)
        if i==0:
            cn=rng.randrange(10,100)*100
            doc("service credit",8,cn,invoice=invoice)
            bankline("U1",12,gross-cn,"REMIT "+name,invoice)
        elif i==1:
            doc("final insolvency notice",24,gross,invoice=invoice,recovery_minor=0,
                disposition="Court closed estate without distribution")
        elif i==2:
            part=gross//3
            bankline("U1",19,part,"REMIT "+name,invoice)
            debt.append((invoice,name,gross-part))
        elif i==3:
            extra=rng.randrange(10,55)*100
            bankline("U1",14,gross+extra,"REMIT "+name,invoice)
            doc("unapplied remittance",14,extra,invoice=invoice,customer=name)
        else:
            debt.append((invoice,name,gross))
    eur=rng.randrange(11000,19000)*100
    ic=doc("affiliate recharge",15,eur,supplier="E2",buyer="U1",denomination="EUR",
           service="completed localization support")
    doc("affiliate acceptance",15,eur,invoice=ic,buyer="U1")
    # Currency in each retained service statement is the issuing office's functional currency.
    eurcost=rng.randrange(4000,8000)*100
    foreign=doc("localization supplier",10,eurcost,entity="E2",supplier="Nuvrel Bureau")
    bankline("E2",18,-eurcost,"OVERSCHRIJVING",foreign)
    # Clearing-house policy accepts the signed wire advice as full discharge of its batch.
    if settlements:
        target=next((b for b in bank if b[5].startswith("CLEARING ")),None)
        if target:
            pos=bank.index(target)
            diff=rng.choice((-2,-1,1,2))
            bank[pos]=(*target[:4],target[4]+diff,*target[5:])
    unidentified=bankline("U1",21,100*rng.randint(210,970)+rng.choice((19,53,71)),"TRANSFER")
    person=bankline("U1",22,-rng.randint(12003,66079),"P2P VELO N.")
    n=rng.randint(2000,5000)*100
    agreement=doc("project reservation",12,n,customer="Fesrin Arc",
                  terms_reference=uid(),attachment=None)
    retainer=bankline("U1",13,n,"PROJECT RESERVATION",agreement)
    # Approved discretionary entries coexist with the automated subledgers.
    approved=[]
    for _ in range(3):
        ref=uid()
        n=rng.randint(150,860)*100
        approved.append((ref,"U1",25,n,"5000","2000","Outside review completed"))
    csvout(ex/"controller_minutes.csv","voucher entity day minor debit credit purpose",approved)
    dump(ex/"office_archive.json",{"period":period,"register":docs})
    for filename,header in {"statement_balances":"row_id entity currency closing_minor",
        "payouts":"batch","processor_activity":"Payout_ID","capital":"bank_row",
        "vendor_bills":"row_id entity gross","vendor_payments":"bank_row amount_cents"}.items():
        csvout(ex/(filename+".csv"),header,[])
    dump(ex/"documents.json",{"documents":[]})
    # Bank's signed convention is reversed: a negative amount is cash received.
    running=state.setdefault("cash",Counter())
    openings=running.copy()
    wires=[]
    for ref,ent,cur,d,n,narr,link in sorted(bank,key=lambda b:b[3]):
        running[ent]+=n
        wires.append((ref,ent,cur,f"{d:02}/{month.month:02}/{month.year}",-n,narr,link))
    csvout(ex/"wire_history.csv","trace desk ccy value_date debit_less_credit detail related",wires)
    csvout(ex/"account_letters.csv","letter desk start_minor finish_minor",
           [(uid(),ent,openings[ent],running[ent]) for ent in ("U1","E2")])
    prices=(10800,11100,11000)
    closes=(11000,10900,11400)
    csvout(ex/"treasury_fix.csv","fix ccy flow_bps end_bps prior_end_bps",
           [(uid(),"EUR",prices[idx],closes[idx],(10600,*closes)[idx])])
    return [
        (unidentified,"receipt","Which payer and invoice or agreement does this transfer belong to?"),
        (person,"payment","What was this payment for, and which agreement or receipt supports it?"),
        (agreement,"terms","Can you provide the signed terms showing when this reservation fee is earned?"),
    ],retainer

