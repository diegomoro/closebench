"""Cash items with evidence held in several operational registers."""
from collections import defaultdict
from .common import table

# Field on the source document, two alternative signed dispositions and their accounts.
CASES = {
 "deposit": ("security_clause", "returnable", "1350", "nonreturnable access", "6100", "Is the access payment refundable under the signed security clause?", -1),
 "service_period": ("coverage", "following fiscal year", "1300", "current cycle consumed", "6100", "Which service period does this payment cover?", -1),
 "asset_title": ("title", "company acquired", "1500", "inspection only", "6100", "Did the company take title to the equipment or pay for an inspection?", -1),
 "owner_funding": ("instrument", "issued shares", "3000", "repayable deposit", "2100", "Was this funding for issued shares or a repayable deposit?", 1),
 "customer_receipt": ("application", "open invoice", "1100", "future order", "2100", "Which invoice or future order should receive the cash?", 1),
 "bond_release": ("release_basis", "return of security", "1350", "new customer deposit", "2100", "Which security deposit or new customer reservation explains this receipt?", 1),
 "rebate": ("rebate_basis", "current operating rebate", "6100", "return of prepayment", "1300", "Does the rebate reduce this month's cost or return a prepayment?", 1),
 "installation": ("work_scope", "equipment installation", "1500", "routine servicing", "6100", "Was the work initial equipment installation or routine servicing?", -1),
 "supplier_draw": ("milestone", "advance against next delivery", "1300", "accepted work this month", "6100", "Was the supplier draw an advance or payment for accepted work?", -1),
 "refund": ("original_tender", "earned fee", "4080", "unearned deposit", "2100", "Was the refund against an earned fee or an unearned deposit?", -1),
 "space": ("occupancy", "current office use", "6200", "refundable key bond", "1350", "Was the payment for current office occupancy or a refundable key bond?", -1),
 "training": ("attendance", "completed this month", "6100", "future workshop", "1300", "When did the paid workshop take place, or is it still scheduled?", -1),
 "vendor_balance": ("bill_state", "settles recorded payable", "2000", "unbilled current service", "6100", "Which existing payable was settled, or was this an unbilled service?", -1)
}

# Source facts as delivered by the counterparty. Their accounting treatment is absent.
FACTS = {
 "deposit": ("100% on return of key", "0%; one-time entry charge"),
 "service_period": ("2039-01-01 through 2039-12-31", "all service delivered on payment day"),
 "asset_title": ("title passed on delivery", "technical inspection; title retained by vendor"),
 "owner_funding": ("share certificate issued against wire", "return in full on demand"),
 "customer_receipt": ("applied against prior posted invoice", "reservation for undelivered order"),
 "bond_release": ("prior site bond released", "new booking deposit received"),
 "rebate": ("volume rebate on current month's consumed service", "unused prepaid service returned"),
 "installation": ("commissioning before first use", "routine service after commissioning"),
 "supplier_draw": ("delivery scheduled after month-end", "acceptance certificate on payment date"),
 "refund": ("original fee cleared to earnings", "original receipt still held as deposit"),
 "space": ("occupancy for current month consumed", "key deposit repayable on return"),
 "training": ("attendance recorded on payment day", "course booked for next quarter"),
 "vendor_balance": ("applied to prior posted bill", "current unbilled service paid directly")
}

def build(book, rng, qcount):
    families = list(CASES)
    rng.shuffle(families)
    count = qcount+2
    open_slots = set(rng.sample(range(count),qcount))
    routes, archive, files = [], [], defaultdict(list)
    for i, kind in enumerate(families[:count]):
        field, v1, a1, v2, a2, question, sign = CASES[kind]
        pick=rng.randrange(2)
        v,a=((v1,a1),(v2,a2))[pick]
        cash, routing, docket = [book.ref(f"{p}{i+71}") for p in ("W","T","D")]
        gross = book.threshold+rng.randrange(2000,12500)*10+i
        opened = i in open_slots
        registry = book.ref("IX"+str(i))
        routes.append((routing,cash,docket,kind))
        archive.append((registry,docket,kind+"_"+field+".csv","copies delivered through close"))
        files[kind].append((docket,FACTS[kind][1-pick],"unsigned proposal",f"{book.month}-05"))
        if not opened or i%2==0:
            files[kind].append((docket,"[schedule withheld]" if opened else FACTS[kind][pick],"signed",f"{book.month}-10"))
        carry = ("1980" if sign<0 else "2100") if opened else a
        book.bank(cash,10,sign*gross,kind.replace("_"," ")+" / treasury request",carry)
        obj=dict(entity="U1",area=kind,field=field,evidence=[cash,routing,registry,docket],
                 anchor=cash,amount_cents=gross,reason=question)
        if opened:
            obj.update(alternatives=[v1,v2],provisional_account=carry)
            book.key["open_questions"].append(obj)
        else:
            obj.update(answer=v,account=a)
            book.key["traps"].append(obj)
    table(book.exp/"treasury_remittances.csv","row_id bank_trace docket desk",routes)
    table(book.exp/"document_index.csv","row_id docket register copy_received",archive)
    for kind,data in files.items():
        field=CASES[kind][0]
        table(book.exp/(kind+"_"+field+".csv"),"row_id "+field+" signature effective_date",data)
