"""Construct functional journals from published evidence, then translate to USD."""
import calendar
from collections import Counter, defaultdict
from datetime import date, datetime
from .layout import cents, csvin, post, rate, read

class Book:
    def __init__(self, period):
        self.period=period
        self.entries={}
        self.candidates=defaultdict(list)

    def record(self, source, day, entity, memo, dr, cr, n, issue=None, incorrect=None):
        if not n:
            return
        slot=self.entries.setdefault((entity,source,day),[day,memo,Counter()])
        post(slot[2],dr,cr,n)
        if issue:
            correction=Counter()
            post(correction,dr,cr,n)
            if incorrect:
                post(correction,*incorrect,-n)
            self.candidates[issue].append((entity,source,correction))

    def balances(self, opening):
        b=opening.copy()
        for (e,_,_),(_,_,legs) in self.entries.items():
            for a,n in legs.items():
                b[e,a]+=n
        return b

def model_entries(ex, model, b, state):
    def line(src,day,memo,dr,cr,n,*args):
        b.record(src,day,"U1",memo,dr,cr,n,*args)
    if model=="brand":
        for r in csvin(ex/"dock_workbook.csv"):
            ref,d,k=r["slip"],int(r["local_date"][:2]),r["sheet"]
            q,v,f=int(r["units"]),cents(r["unit_value"]),cents(r["channel_charge"])
            if k=="Inbound":
                line(ref,d,k,"1200","2000",q*v)
            elif k=="Dispatch":
                line(ref,d,k,"1040","4000",q*v)
                line(ref,d,k,"5010","1200",q*1300)
                line(ref,d,k,"5050","1040",f,"marketplace_fees_netted",("4000","1040"))
            else:
                line(ref,d,k,"4010","1040",-q*v,"return_revenue_omitted")
                line(ref,d,k,"1200","5010",-q*1300,"return_stock_omitted")
    elif model=="reseller":
        for page in read(ex/"activation_pages.json")["pages"]:
            for r in page["items"]:
                inv=r["invoice"]
                net=rate(inv["face_minor"]-inv["retained_minor"],r["settlement"]["usd_bps"])
                day=datetime.strptime(r["activated"],"%Y%j").day
                line(r["key"],day,"License delivered","1040","4000",net)
                share=rate(inv["face_minor"],r["settlement"]["usd_bps"])-net
                corr=Counter()
                post(corr,"4000","5050",share)
                b.candidates["reseller_gross_revenue"].append(("U1",r["key"],corr))
    elif model=="lender":
        interest=state.setdefault("loan_interest",Counter())
        for r in csvin(ex/"servicing_cycle.csv"):
            loan,ref=r["facility"],r["line"]
            principal,apr,fee=map(int,(r["principal_minor"],r["annual_bps"],r["late_minor"]))
            first,end=int(r["first_day"]),int(r["last_day"])
            accrued=(principal*apr*(end-first+1)+1825000)//3650000
            if r["vintage"]=="funded":
                line(ref,first,"Servicing cycle","1120","1040",principal)
            # Accrual and disposition have the same servicing line but different journal dates.
            accrual_ref=ref
            line(accrual_ref,end,"Servicing cycle","1110","4020",accrued,"interest_not_accrued")
            interest[loan]+=accrued
            line(ref,end,"Servicing cycle","1110","4030",fee)
            if r["resolution"]=="paid":
                line(ref,end,"Servicing cycle","1040","1120",principal)
                due=interest.pop(loan)+fee
                line(ref,end,"Servicing cycle","1040","1110",due)
                assert int(r["cash_collected_minor"])==principal+due
            elif r["resolution"]=="final charge-off":
                line(ref,end,"Servicing cycle","5100","1120",principal,"bad_loan_at_face")
                line(ref,end,"Servicing cycle","5100","1110",interest.pop(loan))
    elif model=="membership":
        for r in csvin(ex/"till_detail.csv"):
            ref,k,n=r["receipt"],r["action"],cents(r["value"])
            if k in ("TENDER TOTAL","DAY CASH TOTAL"):
                continue
            d=int(r["local_day"][3:5])
            if k=="GIFT LOAD":
                line(ref,d,k,"1040","2120",n,"gift_card_revenue",("1040","4000"))
            elif k=="BOX WITH CARD":
                line(ref,d,k,"2120","4000",n)
            elif k=="BOX WITH CASH":
                line(ref,d,k,"1040","4000",n)
                line(ref,d,k,"4000","2130",n//20,"loyalty_revenue")
            else:
                line(ref,d,k,"2130","4000",n)
    elif model=="studio":
        marks={r["coin"]:r for r in csvin(ex/"custody_marks.csv")}
        awards={r["delivery_hash"]:r for r in csvin(ex/"award_terms.csv")}
        for r in csvin(ex/"custody_moves.csv"):
            qty=int(r["whole_tokens"])
            value=qty*int(marks[r["coin"]]["intramonth_usd_cents"])
            ref,d=r["hash"],int(r["block_day"][-2:])
            if qty>0:
                line(ref,d,r["purpose"],"1250","4000",value)
            elif r["purpose"]=="desk sale":
                line(ref,d,r["purpose"],"1040","1250",-value)
            else:
                assert -qty==int(awards[ref]["monthly_units"])
                line(ref,d,r["purpose"],"5200","1250",-value,"vesting_expense_omitted")
        for coin,r in marks.items():
            prior=state.setdefault("marks",{}).get(coin,int(r["intramonth_usd_cents"]))
            flow,close=int(r["intramonth_usd_cents"]),int(r["closing_usd_cents"])
            change=int(r["opening_units"])*(flow-prior)+int(r["closing_units"])*(close-flow)
            line(r["statement"],b.last,"Closing valuation","1250","5600",change)
            state["marks"][coin]=close
    else:
        for r in csvin(ex/"encounters.csv"):
            line(r["claim"],int(r["treated"][:2]),"Encounter","1100","4000",cents(r["charge"]))
        for r in csvin(ex/"payer_advice.csv"):
            d=int(r["adjudicated"][:2])
            line(r["advice"],d,"Final payer advice","1040","1100",cents(r["allowed"]))
            line(r["advice"],d,"Final payer advice","5400","1100",cents(r["adjustment"]),"payer_shortfall")

def reconstruct(month,model,state,opening):
    ex=month/"exports"
    b=Book(month.name)
    start=date.fromisoformat(month.name+"-01")
    b.last=calendar.monthrange(start.year,start.month)[1]
    fx=csvin(ex/"treasury_fix.csv")[0]
    flow,close=int(fx["flow_bps"]),int(fx["end_bps"])
    model_entries(ex,model,b,state)
    lookup=state.setdefault("references",{})
    if model=="brand":
        for r in csvin(ex/"dock_workbook.csv"):
            if r["sheet"]=="Inbound":
                lookup[r["slip"]]=("warehouse receipt",int(r["units"])*cents(r["unit_value"]))
    for doc in read(ex/"office_archive.json")["register"]:
        k,ref,n,d=doc["kind"],doc["ref"],doc["minor"],doc["day"]
        lookup[ref]=(k,n)
        def leg(dr,cr,issue=None,entity="U1"):
            b.record(ref,d,entity,k,dr,cr,n,issue)
        if k=="supplier invoice":
            leg("5000","2000")
            corr=Counter()
            post(corr,"2000","5000",n)
            b.candidates["duplicate_bill"].append(("U1",ref,corr))
        elif k=="training invoice":
            leg("1100","4000")
        elif k=="service credit":
            leg("4010","1100","credit_note_omitted")
        elif k=="final insolvency notice":
            leg("5100","1100","receivable_not_written_down")
        elif k=="unapplied remittance":
            leg("1100","2050")
        elif k=="localization supplier":
            leg("5000","2000",entity="E2")
        elif k=="affiliate recharge":
            leg("1300","4100",entity="E2")
            fee=rate(n,flow)
            b.record(ref,d,"U1",k,"5300","2300",fee)
            corr=Counter()
            post(corr,"5300","2300",fee//8)
            b.candidates["intercompany_mismatch"].append(("U1",ref,corr))
    for row in csvin(ex/"wire_history.csv"):
        ref,ent,link=row["trace"],row["desk"],row["related"]
        d,n=int(row["value_date"][:2]),-int(row["debit_less_credit"])
        if link:
            kind,stated=lookup[link]
            account={"equity subscription":"3000","subsidiary subscription":"1400" if ent=="U1" else "3000","settlement advice":"1040","training invoice":"1100",
                     "supplier invoice":"2000","warehouse receipt":"2000","localization supplier":"2000","project reservation":"2110"}[kind]
        else:
            account="2100" if n>0 else "1990"
        b.record(ref,d,ent,row["detail"],"1000",account,n)
        if link and kind=="settlement advice" and n!=stated:
            b.record(ref,d,ent,row["detail"],account,"5700",n-stated)
    for r in csvin(ex/"controller_minutes.csv"):
        b.record(r["voucher"],int(r["day"]),r["entity"],r["purpose"],r["debit"],r["credit"],int(r["minor"]))
    current=b.balances(opening)
    target=rate(current["E2","1300"],close)
    b.record(fx["fix"],b.last,"U1","Closing EUR payable","5600","2300",target+current["U1","2300"])
    return b,fx

def translated(local,opening,prior_usd,fx):
    flow,close=int(fx["flow_bps"]),int(fx["end_bps"])
    usd=Counter()
    for e,a in set(local)|set(opening):
        n=local[e,a]
        if e=="U1":
            usd[e,a]=n
        elif a[0] in "12":
            usd[e,a]=rate(n,close)
        elif a!="3100":
            usd[e,a]=prior_usd[e,a]+rate(n-opening[e,a],flow)
    usd["E2","3100"]=-sum(n for (e,_),n in usd.items() if e=="E2")
    return usd

def consolidate(usd):
    full=usd.copy()
    for (e,a),n in usd.items():
        full["GROUP",a]+=n
    for asset,offset in (("1300","2300"),("4100","5300")):
        n=usd["E2",asset]
        full["GROUP",asset]-=n
        full["GROUP",offset]+=n
    investment=usd["U1","1400"]
    full["GROUP","1400"]-=investment
    full["GROUP","3000"]+=investment
    return full

