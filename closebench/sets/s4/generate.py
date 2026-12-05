"""Build an invented five-month engagement. Uses only Python's standard library."""
import calendar
import csv
import random
from collections import Counter
from pathlib import Path

from .common import CHART, ENTITY, MONTHS, balance, dump, level, pair, subtract, table
from .casework import CASES, build as casework
from .operations import MODELS, build as operating

KNOBS = ("mix", "supplier", "swap", "accrual", "estimate", "flag", "variant", "size", "kind", "rate", "casework", "low")
TAG_ALPHABET = "BCDFGHJKLMNPQRSTVWXZ"


def knobs(seed, difficulty, salt):
    """Every structural choice that the source derives from the seed.

    Unsalted (the dev split and the source gym) every knob is the seed itself, so output is byte-identical
    to the source. Salted (test rounds) each knob is an independent draw from a salted generator, and row IDs
    use an opaque letter tag, so knowing the seed tells nothing about the key.
    """
    if salt is None:
        k = dict.fromkeys(KNOBS, seed)
        k["tag"] = f"{seed:03}"
        return k
    rng = random.Random(f"closebench-knobs:{salt}:{seed}:{difficulty}")
    k = {name: rng.randrange(1000, 10000) for name in KNOBS}
    k["tag"] = "".join(rng.choice(TAG_ALPHABET) for _ in range(4))
    return k


class Month:
    def __init__(self, company, k, index, true, client, threshold):
        self.month, self.index = MONTHS[index], index
        self.path = company/self.month
        self.exp, self.close = self.path/"exports", self.path/"client_close"
        self.k = k
        self.prefix = f"{k['tag']}-{self.month[5:]}-"
        self.threshold = threshold
        self.true, self.client = true, client
        self.open_cash = true["1000"]
        self.cash, self.journal = [], []
        self.key = {k:[] for k in ("differences","patterns","immaterial","open_questions","traps")}

    def ref(self, suffix):
        return self.prefix+suffix

    def entry(self, src, day, true, client=None, memo="Operations"):
        actual = true if client is None else client
        for posting in (true, actual):
            if sum(posting.values()) or any(type(v) is not int for v in posting.values()):
                raise ValueError(f"Unbalanced journal {src}")
        self.true.update(true)
        self.client.update(actual)
        if any(actual.values()):
            jid = self.ref(f"J{len(self.journal)+1:05}")
            for a,n in sorted(actual.items()):
                if n:
                    self.journal.append((jid, ENTITY, f"{self.month}-{day:02}",src,memo,a,max(n,0),max(-n,0)))

    def bank(self, src, day, signed, account_memo, contra, booked=None):
        self.cash.append((day,src,signed,account_memo))
        self.entry(src,day,pair("1000",contra,signed),booked,account_memo)

    def difference(self,typ,delta,refs,cause,severity="material",bucket="differences"):
        delta = {a:n for a,n in delta.items() if n}
        accounts = sorted(delta)
        n = sum(v for v in delta.values() if v>0)
        assert sum(delta.values())==0 and n>0
        result = dict(entity=ENTITY,type=typ,accounts=accounts,amount_cents=n,
            direction="debit" if delta[accounts[0]]>0 else "credit",evidence=refs,cause=cause,
            status="confirmed",severity=severity,correcting_cents=delta)
        self.key[bucket].append(result)
        return result

def handover(company, kind, threshold, old_rate, new_rate):
    folder=company/"handover"
    folder.mkdir(parents=True,exist_ok=True)
    name, stem, units, rate, ancillary, terms = MODELS[kind]
    dump(company/"profile.json",dict(business_model=name,functional_currency="USD",entities=[{"id":ENTITY,"currency":"USD"}],
         fiscal_year="calendar",reporting_clock="America/New_York",history=list(MONTHS[:2])))
    def note(name,body):
        (folder/name).write_text(body.strip()+"\n",encoding="utf-8",newline="\n")
    recollection=[
        "I used to treat seller repayments as part of the seller payout.",
        "I think all certified work was immediately billable. The owner may still hold something back.",
        "I remember applying reseller discount before service credits.",
        "The old fee sheet applied the investor rebate before delegated servicing.",
        "The payer used to award us all of the quality pool at year end.",
        "Freight and the fuel surcharge both used to go through sales on the old worksheet.",
    ][kind]
    note("last_day_email.eml","From: Departing bookkeeper\nSubject: Where I left the close\n\nI used the first billing download for the run. The cloud pilot was supposed to keep all our old IDs. I remember posting deposits to operating costs. Please check the signed file if you find it. Cash postings came from the collections screen when I was here. "+recollection)
    note("last_quarter_checklist.md","Prior quarter working copy, December 2037. Tie the legacy billing file to released batches, roll last month, reconcile USD custody to the final day and retain remittance advice. Chart 6310 was active. Save the trial balance after adjustments.")
    table(folder/"chart_of_accounts.csv","account name",CHART.items())
    table(folder/"signed_terms.csv","row_id effective_on pricing_clause percent_bps quantity_measure unit_price ancillary signed_by",[
        ("CONTRACT","2037-12-01",terms,old_rate,units,rate,ancillary,"commercial committee")])
    note("engagement.md",f"""Signed by the engagement committee. Report individual exposures or corrections of at least USD {threshold/100:.2f}, one finding for each affected ticket, invoice or bank transaction. Report each such item separately, even when another difference offsets it.
Combine differences below that threshold that come from the same mechanism in a month. When their total reaches the threshold, show one pattern for the group and cite its members. Otherwise do not report them. Rebuild the ledger to the cent.
Report net correcting debits. Report cash control exceptions at exposure value, without adjusting the ledger absent further support. Investigate a changed payout destination without independent callback, a manual close voucher with maker as sole approver, or a refund to an instrument outside the original tender history.
Use low trust if a required third-party feed cannot support the full month. Use medium for a complete package with pending client decisions or an investigation. Use high when the complete package supports the close after identified corrections. Keep cash awaiting signed terms in unapplied receipts or pending disbursements. Operational fees earned locally use New York dates. Cash uses bank value dates.
January and February are the accepted ledger history. Report a historical matter when new documents first establish it. The client may post review vouchers in a later month. Show the amount still needed at the current close.""")


def cash_and_fees(b,rng,fee):
    i=b.index
    adv,prices=[],[]
    # Aggregate collection fees booked net in the client receivable.
    mix=(b.k["mix"]+i)%5
    count = (4 if mix==0 else 11+mix) if i>=2 else 5
    netted=i>=2 and mix!=4
    total=0
    pattern_refs=[]
    for j in range(count):
        src,ad=b.ref(f"C{j:02}"),b.ref(f"A{j:02}")
        charge=(b.threshold//10)+rng.randrange(10,50)
        gross=charge+rng.randrange(10000,55000)
        net=gross-charge
        b.cash.append((5,src,net,"Acquirer settlement"))
        true={"1000":net,fee:charge,"1100":-gross}
        actual = pair("1000","1100",net) if netted else true
        b.entry(src,5,true,actual,"Net collection")
        adv.append((ad,src,gross,net,"final remittance"))
        pattern_refs.extend((src,ad))
        total+=charge
        if netted:
            b.difference("collection_fees_netted",pair(fee,"1100",charge),[src,ad],"Collection charge was netted against the receivable.","minor","immaterial")
    if netted and total>=b.threshold:
        item=b.difference("collection_fees_netted",pair(fee,"1100",total),pattern_refs,
            "Collection charges in the settlement file were netted against receivables.","material","patterns")
        item["members"]=[b.ref(f"C{j:02}") for j in range(count)]
    # Minor conversion variance, independent of the settlement-fee mechanism.
    src=b.ref("CONV")
    actual=19401 if i>=2 else 19400
    b.bank(src,7,19400,"Same-day USD conversion of an invoice receipt","1100",pair("1000","1100",actual))
    prices.append((b.ref("QUOTE"),src,"EUR" if i>=3 else "USD",20000 if i>=3 else 19400,"0.9700" if i>=3 else "1.0000",19400))
    if i>=2:
        b.difference("cash_rounding",pair("1100","1000",1),[src,b.ref("QUOTE")],"The converted receipt was posted one cent high.","minor","immaterial")
    src,ad=b.ref("WIRE"),b.ref("ADV")
    correct=rng.randrange(200000,280000)
    over=rng.randrange(b.threshold+1500,b.threshold+30000) if i>=2 else 0
    b.bank(src,8,correct,"Direct customer remittance","1100",pair("1000","1100",correct+over))
    adv.append((ad,src,correct+over,correct+over,"estimated by collections"))
    if over:
        b.difference("stale_cash_advice",pair("1100","1000",over),[src,ad],"The collections estimate exceeds the value received on the bank statement.")
    table(b.exp/"collections_screen.csv","row_id bank_trace gross_minor expected_net_minor status",adv)
    table(b.exp/"dealing_slips.csv","row_id bank_trace invoice_ccy foreign_minor usd_per_unit settled_usd_minor",prices)

def supplier_work(b, k):
    i=b.index
    tag=k["tag"]
    amount=75000+k["supplier"]*121
    invoices=[]
    for j,a in enumerate(("6200","6100")):
        src=b.ref("V"+str(j))
        true=pair(a,"2000",amount)
        swapped=i>=2 and (k["swap"]+i)%4!=0
        actual=pair("6100" if a=="6200" else "6200","2000",amount) if swapped else true
        b.entry(src,12,true,actual,"Invoice received")
        invoices.append((src,f"SUP-{j+3}",f"{b.month}-12","office supplies" if a=="6200" else "field service",amount))
        if swapped:
            b.difference("cost_class",subtract(true,actual),[src],"An invoice went to the other cost department.")
    table(b.exp/"signed_invoices.csv","row_id supplier accepted_on description usd_minor",invoices)
    src=b.ref("BOND")
    if i==0:
        b.bank(src,11,-amount,"Site access per unsigned requisition","6100")
    if i==2:
        evidence=b.ref("LEASE")
        table(b.exp/"executed_access_agreement.csv","row_id signed_on bank_trace obligation refundable_minor",
              [(evidence,"2038-01-03",f"{tag}-01-BOND","wholly refundable on returning key",amount)])
        delta=pair("1350","6100",amount)
        b.entry(evidence,1,delta,{},"Opening bond review")
        b.difference("opening_deposit",delta,[evidence,f"{tag}-01-BOND"],"The recovered January agreement establishes that the access payment remains a refundable deposit.")
    accrual=100000+k["accrual"]*311
    if i in (2,3):
        src=b.ref("SIGN")
        stamp="2038-04-01T04:20:00Z"
        table(b.exp/"service_acceptance.csv","row_id order accepted_utc service_site total_minor status",
              [(src,"PO-71",stamp,"New York",accrual,"signed; obligation starts at acceptance")])
        early=pair("6100","2050",accrual)
        if i==2:
            b.entry(src,31,{},early,"Service accrual")
            b.difference("service_cutoff",pair("2050","6100",accrual),[src],"Acceptance was after midnight in New York on April 1.")
        else:
            b.entry(src,1,early,memo="Service accepted")
            mistaken=b.ref("ROLL")
            table(b.exp/"rollforward_memo.csv","row_id prior_source order authorized_action",
                  [(mistaken,f"{tag}-03-SIGN","PO-71","Reverse the March accrual on April 1. Post actual April service separately.")])
            b.entry(mistaken,1,{},early,"March accrual reversal")
            b.difference("wrong_way_reversal",pair("2050","6100",2*accrual),
                [mistaken,f"{tag}-03-SIGN",src],"The March accrual carried forward and the April reversal repeated it. The actual April service was also posted.","board")
    return pair("2050","6100",accrual) if i==2 else {}

def estimate(b,k):
    i=b.index
    base,tag=k["estimate"],k["tag"]
    if i<2:
        gross=800000+base*20000+i*40000
        refund=gross//20
        src=b.ref("SET")
        # Pilot cohort was already in opening receivables; final cash realizes the credits.
        b.cash.append((13,src,gross-refund,"Pilot cohort liquidation"))
        b.entry(src,13,{"1000":gross-refund,"4080":refund,"1100":-gross},memo="Final cohort settlement")
        table(b.exp/"pilot_liquidations.csv","row_id program face_minor realized_credits_minor cash_trace status",
              [(b.ref("HIST"),"standard fee guarantee",gross,refund,src,"fully settled")])
    if i==2:
        pool=3000000+base*20000
        src=b.ref("POOL")
        table(b.exp/"guaranteed_receivables.csv","row_id program face_minor terms valuation_basis effective_deadline",
              [(src,"standard fee guarantee",pool,"same terms and risk as Jan-Feb liquidations","reserve the legacy guaranteed portfolio at the realized face-weighted credit rate of both settled pilot cohorts","June 30")])
        true=pair("4080","1190",pool//20)
        actual=pair("4080","1190",pool//200)
        b.entry(src,28,true,actual,"Allowance for issued fee guarantees")
        refs=[src,f"{tag}-01-HIST",f"{tag}-02-HIST"]
        b.difference("unsupported_allowance",subtract(true,actual),refs,"The booked allowance uses 0.5%. Both comparable settled cohorts realized 5% in credits.","board")

def controls(b,k,rng):
    i=b.index
    if i<2:
        return
    flag=(k["flag"]+i)%3!=0 and not (k["flag"]%9==0 and i==2)
    variant=(k["variant"]+2*i)%3
    src=b.ref("PX")
    file=b.exp/"control_documents.csv"
    refs=[src,b.ref("CK"),b.ref("AUTH")]
    n=100000+(k["size"]%6)*50000
    if variant==0:
        invoice=b.ref("EFTBILL")
        table(b.exp/"vendor_acceptance.csv","row_id due_on payment_ref accepted_service_minor",[(invoice,f"{b.month}-14",src,n)])
        b.entry(invoice,12,pair("6100","2000",n),memo="Supplier service accepted")
        b.bank(src,14,-n,"Supplier EFT","2000")
        doc=("beneficiary change","new payout fingerprint Q7 active from day 13","supplier master change ticket")
        auth=("callback log","none completed as of payment" if flag else "independent callback on day 13 before release","callback required before first transfer")
        accounts=["1000","2000"]
        cause="The first payment to a changed supplier bank account preceded the required independent callback."
    elif variant==1:
        b.entry(src,28,pair("6100","2050",n),memo="Manual close accrual")
        doc=("voucher support","signed service acceptance for the full amount","service received at close")
        auth=("workflow log","maker seat 04; only approver seat 04" if flag else "maker seat 04; approved independently by seat 12","independent approval required")
        accounts=["2050","6100"]
        cause="The supported round-sum close accrual has the same maker and sole approver."
    else:
        b.bank(src,14,-n,"Customer refund to card fingerprint Q7","4080")
        doc=("purchase record","original captured card fingerprint V1","refund amount authorized in full")
        auth=("original tender archive","V1 only; complete history for charge" if flag else "V1 and Q7 both captured on split tender; Q7 covers refund in full","return to original tender required")
        accounts=["1000","4080"]
        cause="The authorized refund went to a card absent from the original tender history."
    table(file,"row_id transaction document detail terms",[(refs[1],src,*doc),(refs[2],src,*auth)])
    if not flag:
        return
    b.key["differences"].append(dict(type="control_exception",entity=ENTITY,accounts=accounts,
        amount_cents=n,direction="exposure",status="needs investigation",severity="material",evidence=refs,
        cause=cause,correcting_cents={}))

def attach_proof(b,k):
    company=b.path.parent
    prior=f"{k['tag']}-"
    b.key["policy_basis"]=[
        dict(issue="Collections versus bank",basis="A dated bank movement establishes collected cash. The collections screen labels its wire figure an estimate.",evidence=[b.ref("WIRE"),b.ref("ADV")]),
        dict(issue="Unwritten fee treatment",basis="The two accepted closes split gross receivables and collection charges on final remittances. Continue that treatment for the same settlement mechanism.",evidence=[prior+"01-C00",prior+"01-A00",prior+"02-C00",prior+"02-A00"]),
        dict(issue="Commercial terms",basis="Use the executed commercial terms for the billing date. The signed reissue supersedes its named ticket.",evidence=["CONTRACT",b.ref("R17")]+(["AMEND"] if b.index>=3 else []))]
    groups=("differences","patterns","immaterial","open_questions","traps","policy_basis")
    objects=[x for group in groups for x in b.key[group]]+[b.key["trust"]]
    proof={ref:[] for ref in sorted({r for x in objects for r in x["evidence"]})}
    folders=[company/"handover"]
    for m in MONTHS[:b.index+1]:
        folders.extend((company/m/"exports",company/m/"client_close"))
    for folder in folders:
        for file in sorted(folder.glob("*.csv")):
            short=file.relative_to(company).as_posix()
            with file.open(encoding="utf-8",newline="") as stream:
                data=csv.reader(stream)
                header=next(data)
                indices=[j for j,h in enumerate(header) if h in {"row_id","ticket","original_ticket","work_order","source","journal_id"}]
                for line,record in enumerate(data,2):
                    for ref in {record[j] for j in indices}:
                        if ref in proof:
                            proof[ref].append(f"{short}:{line}")
    if any(not places for places in proof.values()):
        raise ValueError("Key cites an unavailable source row")
    b.key["proof_rows"]=proof

def finish(b,k,low):
    i=b.index
    end=calendar.monthrange(2038,i+1)[1]
    if low:
        # The private full statement includes a late custody charge absent from the delivered packet.
        b.entry(b.ref("LAST"),end,pair("6100","1010",27191),{},"Custodian charge")
    # Complete primary operating bank is always available. The restricted packet concerns
    # the separate custody account, so the primary bank findings keep their evidence.
    operating_cash=b.open_cash
    detail=[]
    for day,ref,n,memo in sorted(b.cash):
        operating_cash+=n
        detail.append((ref,f"{b.month}-{day:02}",n,operating_cash,memo))
    assert operating_cash==b.true["1000"],(operating_cash,b.true["1000"])
    table(b.exp/"bank_activity.csv","row_id value_date signed_usd_minor running_usd_minor narrative",detail)
    statement=b.ref("STMT")
    table(b.exp/"bank_attestation.csv","row_id ledger_account through opening_minor closing_minor",[(statement,"1000",f"{b.month}-{end}",b.open_cash,operating_cash)])
    availability=b.ref("PKT")
    stop=15 if low=="partial" else (0 if low=="missing" else end)
    if stop:
        table(b.exp/"custody_statement.csv","row_id ledger_account through opening_minor closing_minor",
              [(b.ref("CUST"),"1010",f"{b.month}-{stop:02}",5000000,5000000)])
    table(b.exp/"custodian_delivery.csv","row_id required_account required_through pages_delivered through",
          [(availability,"1010",f"{b.month}-{end}","none" if not stop else "daily summary",f"{b.month}-{stop:02}" if stop else "")])
    reason=("The custody bank statement stops on day 15." if low=="partial" else "The custody bank statement is missing.") if low else ""
    if low:
        grade="low"
    elif b.key["open_questions"] or any(x["status"]=="needs investigation" for x in b.key["differences"]):
        grade,reason="medium","The required bank feeds cover month-end. A client decision or control investigation remains open."
    else:
        grade,reason="high","Both bank statements cover the final day and the documented corrections settle the close."
    month_end=f"{b.month}-{end:02}"
    coverage=[dict(account="1000",required_through=month_end,covered_through=month_end,evidence=[statement]),
              dict(account="1010",required_through=month_end,covered_through=f"{b.month}-{stop:02}" if stop else None,
                   evidence=[availability]+([b.ref("CUST")] if stop else []))]
    pending=[dict(item=q["anchor"],status="client decision") for q in b.key["open_questions"]]
    pending+=[dict(item=x["evidence"][0],status="investigation") for x in b.key["differences"] if x["status"]=="needs investigation"]
    support=[availability,statement]
    if not low:
        support.append(b.ref("CUST"))
    if grade=="medium":
        support.extend(q["anchor"] for q in b.key["open_questions"])
        support.extend(x["evidence"][0] for x in b.key["differences"] if x["status"]=="needs investigation")
    b.key["trust"]=dict(grade=grade,coverage=coverage,pending=pending,reasons=[reason],evidence=support,closable=not low)
    table(b.close/"journal.csv","journal_id entity date source memo account debit_cents credit_cents",b.journal)
    table(b.close/"chart_of_accounts.csv","account name",CHART.items())
    dump(b.close/"trial_balance.json",balance(b.client))
    if i>=2:
        b.key["trial_balance"]=balance(b.true)
        attach_proof(b,k)
        dump(b.path/"truth"/"key.json",b.key)

def generate(seed,difficulty,parent,salt=None):
    if not 1<=difficulty<=5 or seed<1:
        raise ValueError("Use a positive seed and difficulty from 1 to 5")
    parent=Path(parent)
    company=parent/f"book-{seed}-d{difficulty}"
    company.mkdir(parents=True, exist_ok=False)
    k=knobs(seed,difficulty,salt)
    kind=(k["kind"]-1)%len(MODELS)
    rng=random.Random(seed*1909+difficulty*71 if salt is None else f"closebench-salt:{salt}:{seed}:{difficulty}")
    threshold=rng.choice([10000,12500,15000])
    old_rate=500+25*(k["rate"]%7)
    new_rate=old_rate+175
    handover(company,kind,threshold,old_rate,new_rate)
    true,client=Counter(),Counter()
    carry={}
    pending=[]
    followup=[]
    for i in range(5):
        b=Month(company,k,i,true,client,threshold)
        if i==0:
            opening={"1000":100000000,"1010":5000000,"1100":15000000,"1350":500000,"1300":500000,
                     "2000":-1000000,"2100":-1000000}
            opening["3000"]=-sum(opening.values())
            table(b.exp/"prior_year_signed.csv","row_id account opening_minor",[(b.ref("OP"+a),a,v) for a,v in opening.items()])
            b.entry(b.ref("OPEN"),1,opening,memo="Signed December opening")
            b.open_cash=opening["1000"]
        else:
            prior_delta=subtract(true,client)
            if carry:
                prior_delta=subtract(prior_delta,carry)
            if prior_delta:
                src=b.ref("ADJ")
                table(b.exp/"posted_review.csv","row_id account signed_minor approval",
                      [(src+"-"+a,a,v,"prior close review; posted on day 1") for a,v in sorted(prior_delta.items())])
                b.entry(src,1,{},prior_delta,"Prior close review adjustments")
            dispositions=[]
            for q in pending:
                field,v1,a1,v2,a2,_,sign=CASES[q["area"]]
                ref=b.ref("RES"+str(len(dispositions)))
                choice,account=(v1,a1) if (i+len(dispositions))%2 else (v2,a2)
                dispositions.append((ref,q["anchor"],field,choice,account,"executed; received day 1"))
                provisional=q["provisional_account"]
                if account!=provisional:
                    b.entry(ref,1,pair(provisional,account,sign*q["amount_cents"]),memo="Application per executed support")
            if dispositions:
                table(b.exp/"subsequent_applications.csv","row_id prior_trace field signed_fact account status",dispositions)
            if followup:
                table(b.exp/"subsequent_control_reviews.csv","row_id prior_trace outcome",[(b.ref("OUT"+str(j)),trace,"Independent review corroborated transaction; control exception closed") for j,trace in enumerate(followup)])
            # Cash collections on prior released batches, including lawful vendor remittances.
            settle=max(0,(true["1100"]-4000000)//2)
            if settle:
                b.bank(b.ref("LOCKBOX"),2,settle,"Lockbox paid against prior trade receivables","1100")
            for a in ("2000","2210"):
                remittance=min(0,true[a]+(1000000 if a=="2000" else 0))
                if remittance:
                    b.bank(b.ref("PAY"+a),2,remittance,"Prior supplier or seller settlement",a)
        if i==3:
            table(b.exp/"conversion_notice.csv","row_id transition_date legacy_amounts new_amounts crosswalk_status",
                  [("CONVERSION","2038-04-15","integer USD cents","decimal USD","partial conversion at release")])
            table(b.exp/"signed_change_order.csv","row_id signed_on effective_on percent_bps all_other_terms",
                  [("AMEND","2038-03-28","2038-04-15",new_rate,"unchanged")])
            table(b.exp/"chart_order.csv","row_id effective_on old new instruction",[
                ("CHART","2038-04-15","6310","6320","transfer cumulative balance at cutover; post subsequent charges to new account")])
        operating(b,kind,difficulty,rng,old_rate,new_rate)
        fee="6310" if i<=3 else "6320"
        cash_and_fees(b,rng,fee)
        if i==3:
            b.entry("CHART",15,pair("6320","6310",true["6310"]),pair("6320","6310",client["6310"]),"Chart migration")
            # Report the economic correction using the closing account after the transfer.
            for x in b.key["patterns"]+b.key["immaterial"]:
                if "6310" in x["accounts"]:
                    x["accounts"]=["6320" if a=="6310" else a for a in x["accounts"]]
                    x["correcting_cents"]["6320"]=x["correcting_cents"].pop("6310")
                    x["evidence"].append("CHART")
        carry=supplier_work(b,k)
        estimate(b,k)
        controls(b,k,rng)
        if i>=2:
            casework(b,rng,(k["casework"]+2*(i-2))%9)
        low=("partial" if k["low"]%2 else "missing") if i==4 and k["low"]%4 in (1,2) else ""
        pending=b.key["open_questions"]
        followup=[x["evidence"][0] for x in b.key["differences"] if x["status"]=="needs investigation"]
        finish(b,k,low)
    return company
