"""Produce native operating records. Operating settlement wires are added to the bank feed."""
import calendar
from datetime import date
from .layout import cents, csvout, dump, money, rate

def operating(ex, model, count, month, rng, uid, state):
    period = month.isoformat()[:7]
    last = calendar.monthrange(month.year,month.month)[1]
    def day(d):
        return date(month.year,month.month,d)
    def ticket():
        return uid()
    settlements = {}
    if model == "brand":
        cost = 1300
        rows = []
        def move(sheet, d, ref, channel, qty, price, fee, other=""):
            rows.append((sheet,ref,day(d).strftime("%d/%m/%y"),channel,"Vell-4",qty,money(price),money(fee),other))
        opening=state.get("stock",0)
        inbound=max(0,(count*23//10-opening+23)//24)*24
        receiving=ticket()
        if inbound:
            move("Inbound",1,receiving,"Dock 7",inbound,cost,0)
        units_left=opening+inbound
        for i in range(count):
            channel = rng.choice(("Web","Kivra Hall","Tuvet Lane"))
            units, price = rng.randint(1,3),rng.randrange(34,99)*100
            ref, d = ticket(),rng.randint(2,23)
            fee = 0 if channel=="Web" else rate(units*price,850)
            move("Dispatch",d,ref,channel,units,price,fee)
            units_left-=units
            settlements[channel] = settlements.get(channel,0)+units*price-fee
            if i%17==0:
                move("Restocked return",d+2,ticket(),channel,-1,price,0,ref)
                settlements[channel] -= price
                units_left+=1
        state["stock"]=units_left
        state["next_warehouse_bill"]=(receiving,inbound*cost) if inbound else None
        csvout(ex/"dock_count.csv","count_ref sku opening received counted",[(ticket(),"Vell-4",opening,inbound,units_left)])
        csvout(ex/"dock_workbook.csv","sheet slip local_date counterparty sku units unit_value channel_charge original",rows)

    elif model == "reseller":
        rows = []
        for i in range(count):
            cur,bps = (("USD",10000),("EUR",11340),("CAD",7320))[i%3]
            reseller = ("Alven Arc","Zorin Vale")[i%2]
            gross = rng.randint(30,1800)*100
            share = rate(gross,1500 if i%2 else 2200)
            rows.append(dict(key=ticket(),activated=day(rng.randint(1,26)).strftime("%Y%j"),
                partner=reseller,invoice=dict(currency=cur,face_minor=gross,retained_minor=share),
                settlement=dict(currency="USD",usd_bps=bps)))
            settlements[reseller] = settlements.get(reseller,0)+rate(gross-share,bps)
        dump(ex/"activation_pages.json",{"pages":[{"items":rows[i:i+125]} for i in range(0,len(rows),125)]})

    elif model == "lender":
        rows,carry,notices = [],[],[]
        pool = [(ref,principal,False) for ref,principal in state.get("loans",[])]
        pool.extend((ticket(),rng.randint(150,2600)*100,True) for _ in range(count))
        net = 0
        for i,(loan,principal,new) in enumerate(pool):
            start = rng.randint(1,10) if new else 1
            action = "continue" if new and i%11==0 else ("final charge-off" if i%37==0 else "paid")
            end = last if action=="continue" else rng.randint(20,27)
            bps = 1800
            interest = (principal*bps*(end-start+1)+1825000)//3650000
            penalty = 1800 if action=="paid" and i%8==0 else 0
            prior_interest = state.get("interest",{}).get(loan,0)
            collected = principal+interest+prior_interest+penalty if action=="paid" else 0
            if action=="final charge-off":
                notices.append((ticket(),loan,day(end).isoformat(),"Final discharge",0))
            rows.append((ticket(),loan,start,end,"funded" if new else "brought forward",principal,bps,
                         action,penalty,collected))
            net += collected-(principal if new else 0)
            if action=="continue":
                carry.append((loan,principal))
                state.setdefault("interest",{})[loan] = interest+prior_interest
        state["loans"] = carry
        csvout(ex/"recovery_notices.csv","notice facility decision_date disposition recoverable_minor",notices)
        csvout(ex/"servicing_cycle.csv","line facility first_day last_day vintage principal_minor annual_bps resolution late_minor cash_collected_minor",rows)
        settlements["Servicing trust"] = net

    elif model == "membership":
        rows = []
        net = 0
        for i in range(count):
            member = f"M{rng.randrange(90):03}"
            amt = rng.randrange(45,185)*100
            card = ticket()
            points = amt//20
            rows.append((card,member,"GIFT LOAD",day(2).strftime("%m-%d-%y"),money(amt),""))
            redeem = amt//2
            rows.append((ticket(),member,"BOX WITH CARD",day(12).strftime("%m-%d-%y"),money(redeem),card))
            sale = ticket()
            rows.append((sale,member,"BOX WITH CASH",day(16).strftime("%m-%d-%y"),money(amt),""))
            if i%4==0:
                rows.append((ticket(),member,"REWARD BOX",day(25).strftime("%m-%d-%y"),money(points),sale))
            net += 2*amt
        # The POS workbook exports a cash subtotal after each business day.
        grouped=[]
        for business_day in sorted({r[3] for r in rows}):
            daily=[r for r in rows if r[3]==business_day]
            grouped.extend(daily)
            cash=sum(cents(r[4]) for r in daily if r[2] in ("GIFT LOAD","BOX WITH CASH"))
            grouped.append(("","","DAY CASH TOTAL",business_day,money(cash),""))
        rows=grouped
        rows.append(("", "", "TENDER TOTAL", "", money(net),""))
        csvout(ex/"till_detail.csv","receipt member action local_day value authorization",rows)
        settlements["Till sweep"] = net

    elif model == "studio":
        prior = state.setdefault("tokens",{"RUVO":0,"ZELT":0,"PARU":0})
        idx = month.month-7
        rows, grants, quotes, service = [],[],[],[]
        for k,token in enumerate(prior):
            price = (7+k*8+idx)*100
            close = price+25*k+15
            opening = prior[token]
            for i in range(k,count,3):
                qty = rng.randint(4,25)
                rows.append((ticket(),day(rng.randint(1,17)).strftime("%Y%m%d"),token,qty,"accepted work",f"Service client {1+i%17}"))
                prior[token] += qty
            if idx==0:
                for i in range(3):
                    state.setdefault("grants",[]).append((ticket(),token,rng.randint(2,5),f"Workshop {k+1}{chr(65+i)}"))
            for grant,coin,qty,recipient in state["grants"]:
                if coin==token:
                    transfer=ticket()
                    grants.append((grant,recipient,coin,qty,"2036-07-20","2036-09-20",20,transfer))
                    service.append((ticket(),grant,recipient,day(20).isoformat(),"accepted"))
                    rows.append((transfer,day(20).strftime("%Y%m%d"),token,-qty,"contributor delivery",recipient))
                    prior[token] -= qty
            sold=prior[token]//12
            if sold:
                rows.append((ticket(),day(23).strftime("%Y%m%d"),token,-sold,"desk sale","Uverin Desk"))
                prior[token]-=sold
                settlements["Uverin Desk"]=settlements.get("Uverin Desk",0)+sold*price
            quotes.append((ticket(),token,opening,prior[token],price,close))
        csvout(ex/"custody_moves.csv","hash block_day coin whole_tokens purpose counterparty",rows)
        csvout(ex/"award_terms.csv","award contributor coin monthly_units first_vest final_vest vest_day delivery_hash",grants)
        csvout(ex/"service_acceptance.csv","certificate award contributor accepted_on status",service)
        csvout(ex/"custody_marks.csv","statement coin opening_units closing_units intramonth_usd_cents closing_usd_cents",quotes)

    elif model == "practice":
        claims, advice = [],[]
        prior = state.get("pending",[])
        new_pending = []
        net = 0
        for i in range(count):
            claim = ticket()
            face = rng.randrange(130,620)*100
            claims.append((claim,day(rng.randint(1,17)).strftime("%d-%b-%y"),"Velin Mutual",money(face)))
            if i%9==0:
                new_pending.append((claim,face))
            else:
                prior.append((claim,face))
        for claim,face in prior:
            allowed = rate(face,rng.randrange(7300,9200))
            advice.append((ticket(),claim,day(26).strftime("%d-%b-%y"),money(allowed),money(face-allowed),"final"))
            net += allowed
        state["pending"] = new_pending
        csvout(ex/"encounters.csv","claim treated payer charge",claims)
        csvout(ex/"payer_advice.csv","advice claim adjudicated allowed adjustment status",advice)
        settlements["Velin Mutual"] = net
    return settlements

