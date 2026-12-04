"""Generate three monthly export packs and independently apply errors to their closed books."""
import calendar
import hashlib
import random
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from .common import (COA, HARM, FIX, BOARD, entry, opening, trial, direction,
                    write_csv, write_json)

def units(value):
    return f"{Decimal(value) / 100:.2f}"

class Month:
    def __init__(self, period, entities, prior, prior_client):
        self.first = period.replace(day=1)
        self.last = period.replace(day=calendar.monthrange(period.year, period.month)[1])
        self.entities = entities
        self.rows = defaultdict(list)
        self.lines = []
        self.candidates = []
        self.decoys = []
        self.previous_client = prior_client
        opening(self.lines, prior, self.day(1))

    def day(self, n):
        return self.first.replace(day=n).isoformat()

    def row(self, table, e, **fields):
        ref = f"{self.first:%y%m}-{e}-{table.upper()}-{len(self.rows[table])+1:03}"
        self.rows[table].append(dict(row_id=ref, entity=e, **fields))
        return ref

    def post(self, e, day, source, debit, credit, n, memo):
        entry(self.lines, e, self.day(day), source, debit, credit, n, memo)

    def error(self, kind, e, source, dr, cr, amount, evidence, cause, severity, replace=None):
        # dr/cr are the correcting entry. replace identifies a clean leg to remove or recode.
        self.candidates.append((dict(type=kind, entity=e, accounts=sorted([dr, cr]),
            direction=direction(dr, cr), amount_cents=amount, evidence=list(dict.fromkeys(evidence)),
            cause=cause, severity=severity), source, dr, cr, replace))

    def bank(self, e, day, n, label, currency="USD"):
        return self.row("bank_"+e+"_"+currency, e, **{"Value Date": self.first.replace(day=day).strftime("%m/%d/%Y"),
            "Narrative ": label, "Paid in": units(max(0,n)), "Paid out": units(max(0,-n)), "CCY": currency})

def generate(seed, difficulty, parent, salt=None):
    if not 1 <= difficulty <= 5:
        raise ValueError("difficulty must be 1 through 5")
    r = random.Random(seed if salt is None else f"closebench-salt:{salt}:{seed}")
    cid = f"sim-{seed}-d{difficulty}"
    folder = Path(parent)/cid
    # Salted (test) companies get an opaque public ID so the seed never appears in client files.
    shown = seed if salt is None else int(hashlib.sha256(f"closebench-id:{salt}:{seed}:{difficulty}".encode()).hexdigest(), 16) % 10000
    entities = [f"U{i+1}" for i in range(1 + (difficulty>=3) + (difficulty==5))]
    wallets = difficulty >= 4
    foreign = difficulty >= 3
    name = r.choice(["Vezru","Tovru","Nizvo","Ulvri","Mavro"]) + r.choice(["qessa","pelta","vexa","nori"]) + f"-{abs(shown):04}"
    model = r.choice(["Hosted simulation tools", "Subscription design libraries", "Hosted scheduling software"])
    profile = dict(company_id=cid if salt is None else f"sim-{shown:04}", invented_name=name, business_model=model, entities=entities,
        currencies=["USD","EUR"] if foreign else ["USD"], functional_currency="USD",
        systems_used=["bank","card","processor","billing","payables","payroll"] +
        (["wallet"] if wallets else []) + (["fx","intercompany"] if foreign else []), difficulty=difficulty,
        policies=["Accrual basis. Monthly reporting in USD. Year-to-date income accounts roll forward.",
        "Annual contracts and service prepayments start on the first and release in twelve equal monthly amounts.",
        "Processor holds are restricted. Initiated payouts move to cash in transit until bank value date.",
        "Wallet addresses vault and ops both belong to the entity. The treasury and operations ledgers track them separately.",
        "Wallet tokens are measured at quoted fair value through earnings. EUR monetary items use the closing spot.",
        "Card purchases are expensed on delivery. Prior-close corrections are posted after opening in the next month."])
    write_json(folder/"profile.json",profile)
    previous, client_previous = [], []
    history = defaultdict(dict)
    scale = r.randrange(65,320)
    periods = [date(2032, n, 1) for n in (4,5,6)]
    for idx, period in enumerate(periods):
        m = Month(period, entities, previous, client_previous)
        for e in entities:
            make_entity(m,e,r,idx,scale,history[e],wallets and e==entities[0],foreign and e==entities[-1])
        if len(entities)>1:
            for partner in entities[1:]:
                n = r.randrange(30000,100001)
                a = m.bank(entities[0],18,-n,"Affiliate advance "+partner)
                b = m.bank(partner,18,n,"Advance from "+entities[0])
                t = m.row("intercompany",partner,from_entity=entities[0],to_entity=partner,amount_cents=n,
                          sent_row=a,received_row=b)
                m.post(entities[0],18,a,"1300","1000",n,"Advance to affiliate")
                m.post(partner,18,b,"1000","2300",n,"Advance received")
                m.error("one_sided_intercompany",partner,b,"1000","2300",n,[a,b,t],
                        "The recipient omitted its side of the affiliate advance.",FIX,"omit")
        for e in entities:
            statement(m,e,"USD",history[e]["opening_usd"],history[e])
        if idx:
            e=entities[0]
            ref=m.row("prior_close",e,as_of=(period-timedelta(days=1)).isoformat(),
                      signed_bank_gl_cents=sum(x["balance_cents"] for x in client_previous if x["account"]=="1000" and x["entity"]==e))
            n=r.randrange(900,8000)
            m.error("opening_mismatch",e,"OPEN","1000","3000",n,[ref],
                    "The bank opening balance was carried forward short against contributed equity.",FIX,"opening")
        count = [2,4,7,10,14][difficulty-1]
        # Sample distinct types, then pick the affected entity. Hard packs include offsetting refund errors.
        by_type=defaultdict(list)
        for c in m.candidates:
            by_type[c[0]["type"]].append(c)
        chosen=[]
        if difficulty==5:
            for typ in ("refund_duplicate","refund_omitted"):
                chosen.append(by_type.pop(typ)[0])
        chosen += [r.choice(by_type[t]) for t in r.sample(sorted(by_type),count-len(chosen))]
        previous,client_previous = finish(m,folder/period.strftime("%Y-%m"),chosen,previous)
    return folder

def make_entity(m,e,r,idx,scale,h,wallet,foreign):
    last=m.last.day
    def amt(lo,hi):
        return scale*r.randrange(lo,hi+1)
    def post(day,s,a,b,n,label):
        m.post(e,day,s,a,b,n,label)
    def err(kind,s,a,b,n,refs,cause,sev,op):
        m.error(kind,e,s,a,b,n,refs,cause,sev,op)
    def bank(day,n,label):
        return m.bank(e,day,n,label)
    h["opening_usd"]=h.get("ending_usd",0)
    if not idx:
        n=amt(95000,180000)
        s=bank(1,n,"Seed capital")
        post(1,s,"1000","3000",n,"Capital received")
    for k,acct,label in [("card","2010","Card statement"),("tax","2030","Payroll tax remittance")]:
        if h.get(k):
            s=bank(8,-h[k],label)
            post(8,s,acct,"1000",h[k],label)
    if h.get("accrued"):
        n=h["accrued"]
        s=m.row("vendor_bills",e,vendor="Krevulo-7",invoice=f"USG-{idx}",service=h["accrued_period"],
                issued=m.day(3),gross=units(n),category="hosting")
        post(3,s,"2020","2000",n,"Previously accrued usage invoiced")
        b=bank(10,-n,"Krevulo-7 "+f"USG-{idx}")
        m.row("vendor_payments",e,invoice_row=s,bank_row=b,amount_cents=n)
        post(10,b,"2000","1000",n,"Settle usage bill")
    if h.get("transit"):
        n,pid=h["transit"]
        b=bank(1,n,pid)
        post(1,b,"1000","1040",n,"Prior payout cleared")
    if h.get("reserve"):
        n=h["reserve"]
        s=m.row("reserve",e,event="release",amount_cents=n,date=m.day(2))
        post(2,s,"1020","1030",n,"Release prior hold")
    released=h.get("reserve",0)
    monthly,annual,late=amt(2600,6500),12*amt(500,1400),amt(220,600)
    refund=amt(30,85)
    def invoice(customer,day,n,term):
        start=m.first
        end=(date(start.year+1,start.month,1)-timedelta(days=1)) if term==12 else m.last
        sub=m.row("subscriptions",e,customer=customer,start=start.isoformat(),end=end.isoformat(),term_months=term,
                  plan_total_cents=n)
        inv=m.row("invoices",e,customer=customer,issued=m.day(day),subscription_row=sub,total=units(n))
        post(day,inv,"1100","2100" if term==12 else "4000",n,"Subscription billing")
        return inv
    inv1=invoice("Qivro-1",2,monthly,1)
    inv2=invoice(f"Zurqo-{idx+10}",1,annual,12)
    inv3=invoice("Zuvvo-8",last,late,1)
    h.setdefault("annuals",[]).append((inv2,annual//12))
    for contract,n in h["annuals"]:
        post(last,contract,"2100","4000",n,"Monthly earned subscription")
    unearned=annual-annual//12
    err("annual_revenue_early",inv2,"4000","2100",unearned,[inv2,m.rows["subscriptions"][-2]["row_id"]],
        "The client recognized the remaining eleven months of an annual invoice at signing.",BOARD,"immediate")
    pid=f"PX-{e}-{m.first:%y%m}-A"
    endpid=pid[:-1]+"B"
    def event(day,kind,n,payout,ref):
        return m.row("processor_activity",e,**{"Local day":m.day(day),"Event":kind,"Amount (minor)":n,
                    "Payout ID":payout,"Billing ref":ref})
    hold=(monthly+annual)//20
    for inv,n,day,p in [(inv1,monthly,3,pid),(inv2,annual-hold,3,pid),(inv2,hold,3,"unbatched"),(inv3,late,last,endpid)]:
        s=event(day,"charge",n,p,inv)
        post(day,s,"1020","1100",n,"Customer collection")
    for kind in ("refund_duplicate","refund_omitted"):
        s=event(5,"refund",-refund,pid,inv1)
        post(5,s,"4010","1020",refund,"Partial subscription refund")
        dup=kind=="refund_duplicate"
        err(kind,s,"1020" if dup else "4010","4010" if dup else "1020",refund,[s],
            "The same processor refund was posted twice." if dup else "A settled partial refund was left out.",FIX,
            "duplicate" if dup else "omit")
    fee=(monthly+annual)*29//1000+60
    latefee=late*29//1000+30
    for p,n,day in [(pid,fee,7),(endpid,latefee,last)]:
        s=event(day,"fee",-n,p,"")
        post(day,s,"5050","1020",n,"Processing fees")
    # The annual collection is allocated between the available batch and restricted reserve.
    s=m.row("reserve",e,event="hold",amount_cents=hold,date=m.day(7))
    post(7,s,"1030","1020",hold,"Rolling reserve")
    err("reserve_as_cash",s,"1030","1000",hold,[s],"The processor hold was included in the operating bank balance.",FIX,"recode:1030:1000")
    h["reserve"]=hold
    net=monthly+annual-hold-2*refund-fee
    if released:
        b=bank(4,released,"Reserve release sweep")
        m.row("reserve",e,event="bank_sweep",amount_cents=released,date=m.day(4),bank_row=b)
        post(4,b,"1000","1020",released,"Sweep released reserve")
    def payout(p,day,n,arrival):
        return m.row("payouts",e,batch=p,net_cents=n,initiated_at=f"{m.day(day)}T23:45:00-04:00",
                     bank_value_date=arrival)
    p=payout(pid,9,net,m.day(11))
    post(9,p,"1040","1020",net,"Payout initiated")
    b=bank(11,net,pid)
    post(11,b,"1000","1040",net,"Processor batch deposit")
    if (idx+int(e[1:]))%2:
        err("payout_as_revenue",b,"4000","1040",net,[b,p],"A net payout was booked as another subscription sale.",BOARD,"recode:1040:4000")
    else:
        gross=net+fee+2*refund
        err("payout_as_revenue",b,"4000","1040",gross,[b,p],"The batch's gross sales, refunds and fees were booked again at deposit.",BOARD,"gross")
        issue=m.candidates[-1][0]
        issue.update(accounts=sorted(["1040","4000","4010","5050"]),direction="credit",
                     correction_cents={"1040":-net,"4000":gross,"4010":-2*refund,"5050":-fee})
    p=payout(endpid,last,late-latefee,(m.last+timedelta(days=1)).isoformat())
    post(last,p,"1040","1020",late-latefee,"Late batch initiated")
    h["transit"]=(late-latefee,endpid)
    proof=m.row("subsequent_settlements",e,batch=endpid,value_date=(m.last+timedelta(days=1)).isoformat(),deposit_cents=late-latefee)
    m.decoys.append(dict(entity=e,accounts=["1000","1040"],amount_cents=late-latefee,evidence=[p,proof],
        cause="The late batch settled on the first day of the following month."))

    bill=amt(140,360)
    v=m.row("vendor_bills",e,vendor="Ruvqi-4",invoice=f"CLD-{idx+40}",service=m.first.strftime("%Y-%m"),
            issued=m.day(6),gross=units(bill),category="hosting")
    post(6,v,"5000","2000",bill,"Hosted capacity bill")
    err("duplicate_bill",v,"2000","5000",bill,[v],"One vendor invoice was entered twice.",FIX,"duplicate")
    b=bank(14,-bill,"Ruvqi-4 "+f"CLD-{idx+40}")
    pay=m.row("vendor_payments",e,invoice_row=v,bank_row=b,amount_cents=bill)
    post(14,b,"2000","1000",bill,"Vendor payment")
    err("unmatched_payment",b,"2000","5000",bill,[b,pay,v],"The bank payment was expensed while the bill stayed open.",FIX,"recode:2000:5000")
    accr=amt(80,250)
    s=m.row("usage",e,vendor="Krevulo-7",service_through=m.last.isoformat(),accepted_units=accr//scale,unit_cents=scale)
    post(last,s,"5000","2020",accr,"Unbilled service used")
    h.update(accrued=accr,accrued_period=m.first.strftime("%Y-%m"))
    err("missing_accrual",s,"5000","2020",accr,[s],"Accepted hosting usage had no month-end accrual.",FIX,"omit")
    pre=12*amt(20,60)
    b=bank(1,-pre,"Annual software seat block")
    s=m.row("service_contracts",e,start=m.day(1),term_months=12,paid_cents=pre,bank_row=b)
    post(1,b,"1200","1000",pre,"Annual software prepayment")
    h.setdefault("prepaids",[]).append((s,pre//12))
    for contract,n in h["prepaids"]:
        post(last,contract,"5010","1200",n,"Monthly software service")
    err("prepaid_expensed",s,"1200","5010",pre-pre//12,[s,b],"The remaining prepaid software months were expensed immediately.",FIX,"immediate")
    wages=amt(700,1500)
    withheld=wages//7
    employer=wages*8//100
    b=bank(25,-(wages-withheld),"Net payroll")
    s=m.row("payroll",e,pay_date=m.day(25),gross_cents=wages,withheld_cents=withheld,employer_tax_cents=employer,
            net_cents=wages-withheld,bank_row=b)
    post(25,s,"5030","1000",wages-withheld,"Net wages")
    post(25,s,"5030","2030",withheld,"Employee withholding")
    post(25,s,"5040","2030",employer,"Employer taxes")
    err("payroll_tax_missing",s,"5040","2030",employer,[s],"Employer taxes were omitted from the payroll journal.",FIX,"omit")
    h["tax"]=withheld+employer
    card_total=0
    for k,cat,dr in [("expense_category","marketing","5020"),("card_omitted","software","5010")]:
        n=amt(5,40)
        s=m.row("card",e,**{"Transaction day":m.first.replace(day=17).strftime("%d-%b-%Y"),
            "Merchant class":cat,"Billed outflow":units(-n)})
        post(17,s,dr,"2010",n,"Card purchase")
        card_total+=n
        err(k,s,dr,"5010" if k=="expense_category" else "2010",n,[s],
            "A marketing purchase was coded to software." if k=="expense_category" else "A settled card charge was missing.",
            HARM if n<2500 else FIX,"recode:5020:5010" if k=="expense_category" else "omit")
    h["card"]=card_total
    if h.get("early"):
        b=bank(1,-h["early"],"Metered hosting delivery")
        post(1,b,"5000","1000",h["early"],"Hosting delivered")
    n=amt(20,90)
    b=bank(last,-n,"Same-day hosting service")
    post(last,b,"5000","1000",n,"Same-day hosting")
    err("cutoff_late",b,"5000","1000",n,[b],"A service paid and delivered on the last day was deferred.",FIX,"omit")
    n=amt(25,95)
    s=m.row("subsequent_activity",e,delivery=(m.last+timedelta(days=1)).isoformat(),
            bank_value_date=(m.last+timedelta(days=1)).isoformat(),outflow_cents=n,category="hosting")
    err("cutoff_early",s,"1000","5000",n,[s],"Next month's hosting purchase was recorded before delivery.",FIX,"add")
    h["early"]=n
    n=amt(170,450)
    b=bank(21,n,"Capital call receipt")
    s=m.row("capital",e,date=m.day(21),subscription_cents=n,bank_row=b)
    post(21,b,"1000","3000",n,"Capital subscription")
    err("bank_plug",b,"1990","3000",n,[b,s],"A bank reconciliation plug put a capital receipt into suspense.",FIX,"plug")
    if wallet:
        make_wallet(m,e,h,idx,scale)
    if foreign:
        make_fx(m,e,h,idx,scale)


def statement(m,e,ccy,start,h):
    activity=m.rows["bank_"+e+"_"+ccy]
    end=start+sum(int((Decimal(x["Paid in"])-Decimal(x["Paid out"]))*100) for x in activity)
    m.row("statement_balances",e,currency=ccy,opening_minor=start,closing_minor=end,as_of=m.last.isoformat())
    h["ending_"+ccy.lower()]=end

def make_wallet(m,e,h,idx,scale):
    old=h.get("quote",185)
    closing=old+[11,-7,9][idx]
    def row(day,event,src,dest,qty,fee):
        return m.row("wallet",e,date=m.day(day),network="Vuqnet",token="Vuq",event=event,
                     from_address=src,to_address=dest,token_units=qty,fee_units=fee)
    market=m.row("token_quotes",e,token="Vuq",network="Vuqnet",open_cents=old,close_cents=closing,as_of=m.last.isoformat())
    if not idx:
        total=scale*4
        b=m.bank(e,2,-total*old,"Token purchase including delivery")
        s=row(2,"purchase","external","vault",total,0)
        m.post(e,2,s,"1050","1000",total*old,"Acquire treasury tokens")
        h.update(vault=total,ops=0)
    qty=max(1,scale//3)
    s=row(13,"transfer","vault","ops",qty,1)
    m.post(e,13,s,"1060","1050",qty*old,"Own wallet movement")
    m.post(e,13,s,"5060","1050",old,"Network fee")
    h["vault"]-=qty+1
    h["ops"]+=qty
    m.error("own_wallet_expensed",e,s,"1060","5020",qty*old,[s,market],
            "Tokens moved to the company's operations wallet were booked as marketing spend.",FIX,"recode:1060:5020")
    m.error("network_fee_omitted",e,s,"5060","1050",old,[s,market],"The network fee was missing from the transfer.",HARM,"omit")
    for acct,qty in [("1050",h["vault"]),("1060",h["ops"])]:
        n=(closing-old)*qty
        m.post(e,m.last.day,market,acct,"4110",n,"Closing token quote")
        if acct=="1050":
            a,b=(acct,"4110") if n>0 else ("4110",acct)
            m.error("wrong_token_price",e,market,a,b,abs(n),[market,s],
                    "Treasury tokens were valued at the opening quote.",FIX,"omit")
    h["quote"]=closing

def make_fx(m,e,h,idx,scale):
    old=h.get("spot",112)
    close=old+[3,-2,4][idx]
    s=m.row("fx_rates",e,pair="EUR/USD",transaction_usd_per_eur=units(old),closing_usd_per_eur=units(close),
            as_of=m.last.isoformat())
    start=h.get("ending_eur",0)
    if not idx:
        qty=100*scale
        b=m.bank(e,4,-qty*old,"Purchase EUR")
        m.bank(e,4,qty*100,"USD conversion","EUR")
        m.post(e,4,b,"1010","1000",qty*old,"Fund EUR operating bank")
    b=m.bank(e,16,-scale*100,"Hosting paid in EUR","EUR")
    m.post(e,16,b,"5000","1010",scale*old,"EUR hosting")
    statement(m,e,"EUR",start,h)
    n=h["ending_eur"]*(close-old)//100
    m.post(e,m.last.day,s,"1010","4100",n,"Month-end EUR translation")
    dr,cr=("1010","4100") if n>0 else ("4100","1010")
    m.error("fx_unbooked",e,s,dr,cr,abs(n),[s,m.rows["statement_balances"][-1]["row_id"]],
            "The EUR bank account was left at the transaction rate.",FIX,"omit")
    h["spot"]=close

def apply_error(lines,c,last):
    truth,source,dr,cr,op=c
    n,e=truth["amount_cents"],truth["entity"]
    if op=="immediate":
        annual=truth["type"]=="annual_revenue_early"
        paid=source if annual else truth["evidence"][1]
        balance,income=("2100","4000") if annual else ("1200","5010")
        release=next(x["journal_id"] for x in lines if x["entity"]==e and x["source"]==source
                     and x["account"]==income and x["date"]==last)
        lines[:]=[x for x in lines if x["journal_id"]!=release or x["entity"]!=e]
        booked=next(x for x in lines if x["entity"]==e and x["source"]==paid and x["account"]==balance)
        booked["account"]=income
    elif op=="gross":
        row=next(x for x in lines if x["source"]==source and x["entity"]==e and x["account"]=="1040")
        row.update(account="4000",credit_cents=n)
        for acct in ("4010","5050"):
            lines.append(dict(row,account=acct,debit_cents=-truth["correction_cents"][acct],credit_cents=0))
    elif op in ("omit","duplicate","plug") or op.startswith("recode:"):
        # Anchor on the specific journal, since one exported row can support several journals.
        acct=op.split(":")[1] if op.startswith("recode:") else ("3000" if op=="plug" else dr)
        candidates=[x for x in lines if x["entity"]==e and x["source"]==source and x["account"]==acct
                    and max(x["debit_cents"],x["credit_cents"])==n]
        if op=="duplicate":
            # dr is the reversal of the original credit.
            candidates=[x for x in candidates if x["credit_cents"]]
        if len(candidates)!=1:
            raise ValueError((truth,candidates))
        anchor=candidates[0]
        journal=[x for x in lines if x["journal_id"]==anchor["journal_id"] and x["entity"]==e]
        if op=="omit":
            lines[:]=[x for x in lines if x not in journal]
        elif op=="duplicate":
            lines.extend(dict(x,journal_id="R"+anchor["journal_id"]) for x in journal)
        else:
            anchor["account"]="1990" if op=="plug" else op.split(":")[2]
            if op=="plug":
                for x in journal:
                    x.update(memo="Manual bank reconciliation adjustment",date=last)
    else:
        opening_issue=op=="opening"
        when=last
        if opening_issue:
            when=last[:8]+"01"
        entry(lines,e,when,source,cr,dr,n,
              "Brought forward" if opening_issue else "Period recognition",
              "OPEN-"+e if opening_issue else "ADJ-"+source)

def finish(m,path,chosen,prior):
    from copy import deepcopy
    ex,cl,tr=path/"exports",path/"client_close",path/"truth"
    clean=trial(m.lines)
    lines=[]
    opening(lines,m.previous_client,m.day(1))
    # Prior audit corrections are posted in the next open period. Each batch balances by entity.
    target={(x["entity"],x["account"]):x["balance_cents"] for x in prior}
    actual={(x["entity"],x["account"]):x["balance_cents"] for x in m.previous_client}
    for e,a in sorted(target.keys()|actual.keys()):
        n=target.get((e,a),0)-actual.get((e,a),0)
        if n:
            ref=m.row("prior_adjustments",e,account=a,adjustment_cents=n,posted=m.day(2))
            lines.append(dict(journal_id="REV-"+e,entity=e,date=m.day(2),source=ref,memo="Prior close correction",
                              account=a,debit_cents=max(0,n),credit_cents=max(0,-n)))
    lines.extend(deepcopy([x for x in m.lines if x["source"]!="OPEN"]))
    diffs=[]
    for i,c in enumerate(chosen,1):
        apply_error(lines,c,m.last.isoformat())
        diffs.append(dict(c[0],id=f"D{i:02}"))
    client=trial(lines)
    for table,rows in m.rows.items():
        if table.startswith("bank_"):
            rows.sort(key=lambda x:x["Value Date"])
        fields=list(dict.fromkeys(k for row in rows for k in row))
        write_csv(ex/(table+".csv"),rows,fields)
    rec=[]
    for s in m.rows["statement_balances"]:
        e,ccy=s["entity"],s["currency"]
        acct="1000" if ccy=="USD" else "1010"
        rate=Decimal(1) if ccy=="USD" else Decimal(next(x["closing_usd_per_eur"] for x in m.rows["fx_rates"] if x["entity"]==e))
        bank=int(int(s["closing_minor"])*rate)
        book=sum(x["balance_cents"] for x in client if x["entity"]==e and x["account"]==acct)
        rec.append(dict(entity=e,account=acct,statement_row=s["row_id"],statement_usd_cents=bank,
                        client_gl_cents=book,unexplained_cents=bank-book))
    write_csv(cl/"bank_reconciliation.csv",rec)
    write_csv(cl/"chart_of_accounts.csv",[dict(account=a,name=n) for a,n in COA.items()])
    write_csv(cl/"journal.csv",lines)
    write_json(cl/"trial_balance.json",client)
    write_csv(tr/"correct_journal.csv",m.lines)
    write_json(tr/"trial_balance.json",clean)
    write_json(tr/"differences.json",diffs)
    write_json(tr/"decoys.json",m.decoys)
    return clean,client
