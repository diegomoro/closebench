"""Reconstruct a month from the serialized source records and the preceding corrected balance."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from .records import ENTITY, clean, cread, jread, lines, minor, pair

DESCRIPTIONS = {
    "seller_funds_as_revenue":"Recorded the merchant's share of a buyer payment as sales.",
    "deposit_as_revenue":"Recognized a customer's cash advance before earning it.",
    "tax_as_revenue":"Included tax collected for the authority in sales.",
    "financing_as_revenue":"Classified convertible debt proceeds as operating revenue.",
    "principal_as_expense":"Expensed the principal portion of a loan installment.",
    "equipment_expensed":"Expensed equipment and skipped its first month's depreciation.",
    "inventory_cutoff":"Recorded a dispatch's cost in the following period.",
    "chargeback_omitted":"Omitted a lost dispute charged to the operator.",
    "unbilled_revenue_missed":"Omitted approved work earned before invoicing.",
    "credit_expiry_missed":"Left expired customer credits in the advance liability.",
    "payroll_accrual_missing":"Omitted wages earned and payable at month end.",
    "bonus_accrual_missing":"Omitted a vested incentive earned during the month.",
    "suspense_unresolved":"Left a documented insurance payment in suspense.",
    "founder_personal_expense":"Expensed an amount recoverable from the founder.",
    "staking_reward_wrong":"Understated a distribution of stablecoins at its receipt value.",
    "stablecoin_fill_wrong":"Included the separately charged exchange fee in the token balance.",
    "duplicate_bill":"Entered a single hosting invoice twice.",
    "payout_as_revenue":"Credited sales again when the processor transferred the proceeds.",
    "cutoff_late":"Deferred revenue on a shipment that transferred before month end."}

class Books:
    def __init__(self,path,month,opening):
        self.path, self.month = path,month
        self.end = jread(path/"documents.json")["documents"][-1]["effective"]
        self.events = {}
        self.candidates, self.decoys = [],[]
        self.add("OPEN",month+"-01","Prior reported closing balance",opening)
        amendments = cread(path/"opening_review.csv")
        if amendments:
            self.add(amendments[0]["approval"],month+"-01","Approved prior-period corrections",
                     {r["account"]:int(r["signed_cents"]) for r in amendments})

    def add(self,ref,day,memo,legs,tag=""):
        k = ref+tag
        if k in self.events or sum(legs.values()):
            raise ValueError(f"Invalid posting {k}")
        self.events[k] = (ref,day,memo,clean(legs))
        return k

    def case(self,kind,changes,evidence):
        self.candidates.append((kind,changes,evidence))

    def decoy(self,ref,n,accounts,why):
        self.decoys.append(dict(entity=ENTITY,amount_cents=n,evidence=[ref],accounts=sorted(accounts),cause=why))

    def journal(self,changes=None):
        rows = []
        for k,(ref,day,memo,legs) in sorted(self.events.items(),key=lambda kv:(kv[1][1],kv[0])):
            amounts = Counter(legs)
            if changes:
                amounts.subtract(changes.get(k,{}))
            for line in lines(ref,day,memo,amounts):
                line["journal_id"] = "J-"+k
                rows.append(line)
        return rows

    def common(self):
        for d in jread(self.path/"documents.json")["documents"]:
            ref,day,k = d["ticket"],d["effective"],d["instrument"]
            def post(legs,tag=""):
                return self.add(ref,day,k,legs,tag)
            def error(kind,delta):
                self.case(kind,{ref:delta},[ref])
            if k in ("share subscription","convertible funding","term funding"):
                acct = {"share subscription":"3000","convertible funding":"2350","term funding":"2300"}[k]
                post(pair("1000",acct,d["face"]))
                if acct=="2350":
                    error("financing_as_revenue",pair("4000",acct,d["face"]))
            elif k=="loan installment":
                post({"2300":d["principal"],"5500":d["interest"],"1000":-d["principal"]-d["interest"]})
                error("principal_as_expense",pair("2300","5500",d["principal"]))
            elif k in ("equipment commissioning","asset register"):
                dep = d["price"]//d["life_months"]
                dk = self.add(ref,self.end,"Monthly depreciation",pair("5400","1510",dep),"-D")
                if k=="equipment commissioning":
                    post(pair("1500","1000",d["price"]))
                    self.case("equipment_expensed",{ref:pair("1500","5310",d["price"]),dk:pair("5400","1510",dep)},[ref])
            elif k=="approved payroll":
                wage = pair("5100","2200",d["gross"])
                bonus = pair("5110","2210",d["earned_bonus"])
                post(wage)
                bk = post(bonus,"-B")
                error("payroll_accrual_missing",wage)
                self.case("bonus_accrual_missing",{bk:bonus},[ref])
            elif k=="monthly insurance":
                post(pair("5300","1000",d["premium"]))
                error("suspense_unresolved",pair("5300","1990",d["premium"]))
            elif k=="replacement tool":
                post(pair("5310","1000",d["price"]))
                self.decoy(ref,d["price"],["5310","1500"],"A replacement tool falls below the capitalization threshold.")
            elif k=="recoverable personal purchase":
                post(pair("1250","1000",d["advance"]))
                error("founder_personal_expense",pair("1250","5310",d["advance"]))
            elif k=="founder repayment":
                post(pair("1000","1250",d["advance"]))
            elif k=="payroll remittance":
                post(pair("2200","1000",d["gross"]))
            elif k=="settle supplier":
                post(pair("2000","1000",d["total"]))
            else:
                raise ValueError(k)
        for v in cread(self.path/"vendor_bills.csv"):
            ref,n = v["row_id"],minor(v["gross"])
            self.add(ref,v["invoice_date"],v["service"],pair("5000","2000",n))
            second = self.add(ref,v["invoice_date"],v["service"],{},"-2")
            self.case("duplicate_bill",{second:pair("2000","5000",n)},[ref])
        for r in jread(self.path/"receipts.json")["remittances"]:
            self.add(r["receipt"],r["settled"],"Trade collection",pair("1000","1100",sum(minor(x["usd"]) for x in r["allocations"])))

    def marketplace(self):
        seen = set()
        for i,r in enumerate(cread(self.path/"captures.csv")):
            ref = r["capture"]
            gross,net,tax = (int(r[k]) for k in ("buyer_minor","seller_minor","levy_minor"))
            if ref in seen:
                self.decoy(ref,gross,["1020","4000"],"The export repeated an existing capture identifier.")
                continue
            seen.add(ref)
            day = datetime.strptime(r["local_day"],"%Y%m%d").date().isoformat()
            if r["action"]=="sale":
                self.add(ref,day,"Buyer capture",{"1020":gross,"2020":-net,"4000":-(gross-net-tax),"2050":-tax})
                if i%5==0:
                    self.case("seller_funds_as_revenue",{ref:pair("4000","2020",net)},[ref])
                if i%5==1:
                    self.case("tax_as_revenue",{ref:pair("4000","2050",tax)},[ref])
            else:
                legs = pair("5600","1020",-gross)
                self.add(ref,day,"Lost dispute",legs)
                self.case("chargeback_omitted",{ref:legs},[ref,r["original"]])
        for i,r in enumerate(jread(self.path/"disbursements.json")["runs"]):
            ref,n = r["advice"],minor(r["gross_usd"])
            self.add(ref,r["paid_on"],"Processor settlement",pair("1000","1020",n))
            if i==0:
                self.case("payout_as_revenue",{ref:pair("4000","1020",n)},[ref])
        for r in cread(self.path/"merchant_wires.csv"):
            self.add(r["wire"],r["day"],"Release merchant funds",pair("2020","1000",minor(r["amount_usd"])))
        inv = jread(self.path/"acquirer_invoice.json")
        self.add(inv["number"],inv["issued"],"Processing services",pair("5050","2000",minor(inv["fee_usd"])))

    def usage(self):
        logs = {r["event"]:r for r in jread(self.path/"meter.json")["data"]}
        groups = defaultdict(list)
        for l in sorted(logs.values(),key=lambda l:(l["utc"],l["event"])):
            groups[l["account"]].append(l)
        for i,p in enumerate(cread(self.path/"credit_orders.csv")):
            ref,available,rate = p["order"],int(p["credits"]),int(p["list_minor"])
            value = available*rate
            self.add(ref,p["starts"],"Prepaid compute credits",pair("1000","2100",value))
            if i==0:
                self.case("deposit_as_revenue",{ref:pair("4000","2100",value)},[ref])
            for l in groups[p["account"]]:
                used = min(available,l["units"])
                available -= used
                self.add(l["event"],l["utc"][:10],"Credit redemption",pair("2100","4000",used*rate))
            if available:
                legs = pair("2100","4030",available*rate)
                ek = self.add(ref,p["expires"],"Contract expiry",legs,"-X")
                self.case("credit_expiry_missed",{ek:legs},[ref,groups[p["account"]][-1]["event"]])
        for r in cread(self.path/"overages.csv"):
            self.add(r["number"],r["billed"],"Uncovered compute usage",pair("1100","4000",minor(r["total"])))

    def services(self):
        projects = {r["job"]:r for r in jread(self.path/"certificates.json")["projects"]}
        for i,p in enumerate(projects.values()):
            ref,n = p["retainer_receipt"],minor(p["retainer_usd"])
            self.add(ref,self.month+"-01","Client retainer",pair("1000","2100",n))
            if i==0:
                self.case("deposit_as_revenue",{ref:pair("4000","2100",n)},[ref])
            bill = minor(p["milestone_usd"])
            applied = minor(p["applied_usd"])
            self.add(p["certificate"],p["approved_on"],"Milestone less applied advance",
                     {"1100":bill-applied,"2100":applied,"1120":-bill})
        logs = {r["slip"]:r for r in cread(self.path/"timeslips.csv")}
        for r in logs.values():
            p = projects[r["job"]]
            n = int(r["quarters"])*minor(p["rate_per_quarter"])
            day = datetime.strptime(r["signed"],"%d/%m/%Y").date().isoformat()
            legs = pair("1120","4000",n)
            self.add(r["slip"],day,"Approved project work",legs)
            if day>p["through"]:
                self.case("unbilled_revenue_missed",{r["slip"]:legs},[r["slip"],p["certificate"]])

    def hardware(self):
        wh = jread(self.path/"warehouse.json")
        lot = wh["receipts"][0]
        cost = minor(lot["landed_usd"])
        self.add(lot["receipt"],lot["arrived"],"Kits received",pair("1150","1000",lot["units"]*cost))
        for ref,r in {r["dispatch"]:r for r in wh["dispatches"]}.items():
            day = datetime.strptime(r["left_dock"],"%d-%b-%Y").date().isoformat()
            sales = pair("1100","4000",r["units"]*minor(r["unit_price_usd"]))
            goods = pair("5010","1150",r["units"]*cost)
            self.add(ref,day,"Distributor shipment",sales)
            ck = self.add(ref,day,"Kits delivered",goods,"-C")
            if day==self.end:
                self.case("inventory_cutoff",{ck:goods},[ref,lot["receipt"]])
                self.case("cutoff_late",{ref:sales},[ref])
        sub = wh["support"]
        self.add(sub["invoice"],sub["covered_through"],"Installed base support",
                 pair("1100","4000",sub["active_units"]*minor(sub["monthly_usd"])))

    def crypto(self):
        fill = jread(self.path/"fill.json")
        for ref,r in {r["hash"]:r for r in jread(self.path/"transfers.json")["rows"]}.items():
            day = datetime.fromtimestamp(r["block_time"],timezone.utc).date().isoformat()
            n = r["microtokens"]//10000
            k = r["operation"]
            if k=="exchange fill":
                fee = minor(fill["fee_usd"])
                self.add(ref,day,k,{"1180":n,"5700":fee,"1000":-minor(fill["wire_usd"])})
                self.case("stablecoin_fill_wrong",{ref:pair("5700","1180",fee)},[ref,fill["execution"]])
            elif k=="staking distribution":
                self.add(ref,day,k,pair("1180","4100",n))
                self.case("staking_reward_wrong",{ref:pair("1180","4100",max(1,n//10))},[ref])
            else:
                dr,cr = {"delegate":("1190","1180"),"indexing fee":("1180","4000"),
                         "work accepted":("5200","1180")}[k]
                self.add(ref,day,k,pair(dr,cr,n))
                if k=="delegate":
                    self.decoy(ref,n,[dr,cr],"The staked principal is still owned by the company.")

