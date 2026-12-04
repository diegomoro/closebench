"""Create native operating records, statements and agreements. No journal generation here."""
import calendar
from collections import Counter, defaultdict
from .records import ENTITY, cwrite, jwrite, pretty_day, usd

class Sources:
    def __init__(self, directory, month, rng, state, volume):
        self.path, self.month, self.rng, self.s, self.volume = directory, month, rng, state, volume
        self.last = calendar.monthrange(*map(int, month.split("-")))[1]
        self.serial = 0
        self.movements = []

    def ref(self):
        self.serial += 1
        return f"{self.month.replace('-','')}-{self.serial:06}"

    def cash(self, day, ref, amount):
        self.movements.append((day, self.ref(), ref, amount))

    def day(self, day):
        return pretty_day(self.month, day)

    def common(self,model):
        rows = []
        def doc(kind, day, **fields):
            ref = self.ref()
            rows.append(dict(ticket=ref, effective=self.day(day).isoformat(), instrument=kind, **fields))
            return ref
        def paid(kind, day, cash, **fields):
            ref = doc(kind, day, **fields)
            self.cash(day, ref, cash)
            return ref
        s, r = self.s, self.rng
        if not s:
            paid("share subscription",1,80000000, face=80000000)
            face = r.randrange(250,500)*10000
            paid("convertible funding",1,face,face=face)
            s["principal"] = 6000000
            paid("term funding",1,s["principal"],face=s["principal"])
        if s.get("wages"):
            paid("payroll remittance",3,-s["wages"],gross=s["wages"])
        if s.get("founder"):
            paid("founder repayment",5,s["founder"],advance=s["founder"])
        if s.get("bills"):
            for previous, n in s["bills"]:
                paid("settle supplier",8,-n,invoice=previous,total=n)
        s["bills"] = []
        principal, interest = 200000, s["principal"]//100
        paid("loan installment",self.last,-(principal+interest),principal=principal,interest=interest)
        s["principal"] -= principal
        if "asset" not in s:
            cost = 3600*r.randrange(200,450)
            s["asset"] = paid("equipment commissioning",2,-cost,price=cost,life_months=36)
            s["cost"] = cost
        else:
            doc("asset register",1,asset=s["asset"],price=s["cost"],life_months=36)
        prem = r.randrange(40000,80000)
        paid("monthly insurance",10,-prem,premium=prem)
        s["founder"] = r.randrange(12000,35000)
        paid("recoverable personal purchase",12,-s["founder"],advance=s["founder"])
        small = r.randrange(7000,19000)
        paid("replacement tool",16,-small,price=small)
        staff = 1 + (self.volume//150 if model=="services" else self.volume//600)
        s["wages"] = staff*r.randrange(65,90)*10000
        doc("approved payroll",self.last,gross=s["wages"],earned_bonus=r.randrange(12,19)*10000)
        n = r.randrange(18000,41000)
        ref = self.ref()
        cwrite(self.path/"vendor_bills.csv",[dict(row_id=ref,entity=ENTITY,gross=usd(n),
              invoice_date=self.day(14).isoformat(),service="Current month hosting")])
        s["bills"].append((ref,n))
        jwrite(self.path/"documents.json",{"documents":rows})

    def statement(self):
        s = self.s
        opening = s.get("bank",0)
        balance = opening
        rows = []
        for day,ref,link,n in sorted(self.movements):
            balance += n
            rows.append(dict(trace=ref, value=self.day(day).strftime("%d.%m.%Y"),reference=link,
                             side="CR" if n>0 else "DR",usd=usd(abs(n)),balance=usd(balance)))
        s["bank"] = balance
        jwrite(self.path/"cashbook.json",dict(opening=usd(opening),closing=usd(balance),lines=rows))
        cwrite(self.path/"statement_balances.csv",[dict(row_id=self.ref(),entity=ENTITY,
                currency="USD",opening_minor=opening,closing_minor=balance)])

    def marketplace(self):
        ledger, pools, seller, held = [], Counter(), Counter(), Counter()
        def activity(day, kind, gross, share, tax, sale=""):
            batch = f"{self.month}-R{(day-1)//7}"
            ref = self.ref()
            merchant = ledger[0]["merchant"] if sale else f"M{self.rng.randint(1,7)}"
            ledger.append(dict(capture=ref,local_day=self.day(day).strftime("%Y%m%d"),merchant=merchant,
                            run=batch,action=kind,buyer_minor=gross,seller_minor=share,
                            levy_minor=tax,original=sale))
            pools[batch] += gross
            outstanding = held if day>21 else seller
            outstanding[merchant] += share
        for i in range(self.volume):
            day = 1+i%27
            net = self.rng.randrange(2000,18000)
            commission = net//8
            levy = commission//10
            activity(day,"sale",net+levy,net-commission,levy)
        original = ledger[0]
        activity(27,"lost dispute",-original["buyer_minor"],0,0,original["capture"])
        # The processor bears no risk and charges no fees against the settlement runs.
        cwrite(self.path/"captures.csv",[*ledger, *ledger[2:4]])
        batches = []
        for batch, n in sorted(pools.items()):
            day = min(28,(int(batch[-1])+1)*7)
            ref = self.ref()
            batches.append(dict(advice=ref,run=batch,paid_on=str(self.day(day)),gross_usd=usd(n)))
            self.cash(day,ref,n)
        jwrite(self.path/"disbursements.json",{"runs":batches})
        sellers = []
        for day,period,balances in [(4,"prior close",self.s.get("seller_hold",{})),(28,"through day 21",seller)]:
            for merchant,n in sorted(balances.items()):
                if n:
                    ref = self.ref()
                    sellers.append(dict(wire=ref,merchant=merchant,coverage=period,day=str(self.day(day)),amount_usd=usd(n)))
                    self.cash(day,ref,-n)
        self.s["seller_hold"] = dict(held)
        cwrite(self.path/"merchant_wires.csv",sellers)
        fee = (sum(pools.values())-ledger[-1]["buyer_minor"])*19//1000
        ref = self.ref()
        jwrite(self.path/"acquirer_invoice.json",dict(number=ref,issued=str(self.day(self.last)),
               fee_usd=usd(fee),rate_bps=190))
        self.s["bills"].append((ref,fee))

    def usage(self):
        logs, used = [], Counter()
        for i in range(self.volume):
            cust = f"A{i%8}"
            day = 2+i%26
            units = self.rng.randint(2,9)
            logs.append(dict(event=self.ref(),account=cust,utc=self.day(day).isoformat()+"T12:00:00Z",units=units))
            used[cust] += units
        packs = []
        for i,(cust,qty) in enumerate(sorted(used.items())):
            forecast = max(10, self.volume*5//8)
            units = 10*((forecast*2+9)//10 if i%2 else max(1,forecast//30))
            ref = self.ref()
            packs.append(dict(order=ref,account=cust,starts=str(self.day(1)),expires=str(self.day(self.last)),
                              credits=units,list_minor=95,overage_minor=125))
            self.cash(1,ref,units*95)
        jwrite(self.path/"meter.json",{"data":[*logs,*logs[1:3]]})
        cwrite(self.path/"credit_orders.csv",packs)
        invoices = []
        for p in packs:
            extra = max(0,used[p["account"]]-p["credits"])
            if extra:
                ref = self.ref()
                n = extra*p["overage_minor"]
                invoices.append(dict(number=ref,account=p["account"],billed=str(self.day(self.last)),units=extra,total=usd(n)))
                self.s.setdefault("collect_next",[]).append((p["account"],ref,n))
        cwrite(self.path/"overages.csv",invoices)

    def services(self):
        tickets,earned,certified = [],Counter(),Counter()
        rates = {"P1":4800,"P2":6000,"P3":3900}
        for i in range(self.volume):
            job = "P"+str(1+i%3)
            units = self.rng.randint(1,6)
            day = min(28,2+i%27)
            tickets.append(dict(slip=self.ref(),job=job,signed=self.day(day).strftime("%d/%m/%Y"),quarters=units))
            earned[job] += units*rates[job]
            if day<=21:
                certified[job] += units*rates[job]
        contracts = []
        carry = self.s.setdefault("unbilled",{})
        for job,amount in sorted(earned.items()):
            opening = carry.get(job,0)
            milestone = opening + certified[job]
            advance = 10000*max(1,self.volume//18)
            retainer, invoice = self.ref(),self.ref()
            self.cash(1,retainer,advance)
            contracts.append(dict(job=job,rate_per_quarter=usd(rates[job]),retainer_receipt=retainer,
                       retainer_usd=usd(advance),certificate=invoice,through=str(self.day(21)),approved_on=str(self.day(22)),
                       milestone_usd=usd(milestone),applied_usd=usd(advance)))
            carry[job] = opening+amount-milestone
            self.s.setdefault("collect_next",[]).append((job,invoice,milestone-advance))
        cwrite(self.path/"timeslips.csv",[*tickets,*tickets[1:3]])
        jwrite(self.path/"certificates.json",{"projects":contracts})

    def hardware(self):
        shipped = []
        for i in range(self.volume):
            day = self.last if i==self.volume-1 else 2+i%26
            qty = self.rng.randint(1,3)
            shipped.append(dict(dispatch=self.ref(),left_dock=self.day(day).strftime("%d-%b-%Y"),
                       distributor="Qora Distribution",ship_to=f"Q-{self.rng.randrange(1,250):03}",sku="KIT-8",units=qty,unit_price_usd="76.00"))
        qty = sum(row["units"] for row in shipped)
        old = self.s.get("on_hand",0)
        # Wholesale purchase order in full cases, including six days of forecast demand.
        packs = (max(1, max(qty,(self.volume*2*33+26)//27)-old)+47)//48
        received = packs*48
        ref = self.ref()
        self.cash(1,ref,-received*3100)
        purchase = dict(receipt=ref,arrived=str(self.day(1)),sku="KIT-8",units=received,case_size=48,landed_usd="31.00")
        active = self.s.get("active",0)
        sub = dict(invoice=self.ref(),covered_through=str(self.day(self.last)),active_units=active,monthly_usd="4.00")
        self.s["active"] = active+qty
        self.s["on_hand"] = old+received-qty
        jwrite(self.path/"warehouse.json",dict(receipts=[purchase],opening_units=old,physical_count=self.s["on_hand"],
               dispatches=[*shipped,*shipped[1:3]],support=sub))
        # A wholesale buyer pays its consolidated monthly statement in the next month.
        self.s.setdefault("collect_next",[]).extend(("Qora Distribution",row["dispatch"],row["units"]*7600) for row in shipped)
        if active:
            self.s["collect_next"].append(("Qora Distribution",sub["invoice"],active*400))

    def crypto(self):
        chain = []
        def transfer(day, kind, units, partner):
            chain.append(dict(hash=self.ref(),block_time=int((self.day(day)-pretty_day("1970-01",1)).days)*86400+43200,
                 operation=kind, counterparty=partner, microtokens=units*10000))
            return chain[-1]["hash"]
        n = self.rng.randrange(400000,650000)
        fee = n//250
        ref = transfer(2,"exchange fill",n,"Desk-V")
        self.cash(2,ref,-(n+fee))
        jwrite(self.path/"fill.json",dict(execution=self.ref(),transfer=ref,wire_usd=usd(n+fee),fee_usd=usd(fee)))
        stake = n//3
        transfer(3,"delegate",stake,"Pool-K")
        for i in range(self.volume):
            income = i%3!=2
            transfer(4+i%23,"indexing fee" if income else "work accepted",self.rng.randrange(800,4300),
                     f"{'Node' if income else 'Maker'}-{1+i%13}")
        total_staked = self.s.get("staked",0)+stake
        self.s["staked"] = total_staked
        transfer(self.last,"staking distribution",total_staked//180,"Pool-K")
        jwrite(self.path/"transfers.json",dict(network="Zevra",asset="QUSD",rows=[*chain,*chain[3:5]]))

    def build(self, model):
        prior = self.s.pop("collect_next",[])
        self.common(model)
        receipts = []
        # The bank groups a buyer's remittance. Allocation detail stays on its advice.
        buyers = defaultdict(list)
        for buyer,invoice,n in prior:
            buyers[buyer].append((invoice,n))
        for buyer,allocations in sorted(buyers.items()):
            ref = self.ref()
            self.cash(6,ref,sum(n for _,n in allocations))
            receipts.append(dict(receipt=ref,payer=buyer,settled=str(self.day(6)),allocations=[
                dict(invoice=inv,usd=usd(n)) for inv,n in allocations]))
        jwrite(self.path/"receipts.json",{"remittances":receipts})
        getattr(self,model)()
        self.statement()
        # Standard empty feeds for legacy consumers. Native activity lives in the model files.
        for table,fields in {"payouts":"row_id entity batch net_cents",
                             "processor_activity":"row_id entity",
                             "vendor_payments":"row_id entity bank_row amount_cents",
                             "capital":"row_id entity bank_row subscription_cents"}.items():
            cwrite(self.path/(table+".csv"),[],fields.split())

