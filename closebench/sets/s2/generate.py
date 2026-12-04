"""Generate three consecutive closes for an invented business."""
from collections import Counter, defaultdict
import hashlib
import random
from pathlib import Path
from .records import CHART, ENTITY, JCOL, MODELS, clean, cread, cwrite, jwrite, trial
from .sources import Sources
from .accounting import Books, DESCRIPTIONS

POLICY = {
    "marketplace":"Agent for merchants. Sales are commission net of the operator's commission tax. Operator absorbs lost disputes. Acquirer invoices fees on positive captures separately. Merchant funds settle gross of operator dispute losses.",
    "usage":"A credit buys one compute unit. Redeem dated lots before billing overage at the contract rate. Nonrefundable unused credits expire after the final service day. Recognize the residual only at expiry.",
    "services":"Enforceable time-and-materials contracts. Earn the agreed rate for each approved quarter-hour. Progress billings transfer earned work to receivables. Apply refundable retainers to the certified invoice.",
    "hardware":"Title passes on dispatch. Perpetual inventory at landed cost. One SKU with a constant unit cost. Support begins the month after shipment and invoices monthly in arrears.",
    "crypto":"QUSD redeems at one USD throughout. Value tokens at par on receipt, expense separately identified exchange fees. Delegated principal remains owned. Recognize indexing fees, contractor services and pool rewards on confirmed transfer. Network sponsor pays gas."}
BOARD = "would mislead a board or an investor"

def choose(books,difficulty,rng):
    by_kind = defaultdict(list)
    for case in books.candidates:
        by_kind[case[0]].append(case)
    count = min(len(by_kind), 3+2*difficulty)
    return [rng.choice(by_kind[k]) for k in rng.sample(sorted(by_kind),count)]

def plant(books,cases):
    adjustments, answers = defaultdict(Counter),[]
    for i,(kind,changes,evidence) in enumerate(cases,1):
        combined = Counter()
        for k,legs in changes.items():
            adjustments[k].update(legs)
            combined.update(legs)
        totals = clean(combined)
        accts = sorted(totals)
        amount = sum(n for n in totals.values() if n>0)
        answers.append(dict(id=f"D{i:02}",type=kind,entity=ENTITY,accounts=accts,
             direction="debit" if totals[accts[0]]>0 else "credit",amount_cents=amount,
             evidence=evidence,cause=DESCRIPTIONS[kind],severity=BOARD if amount>=1000000 else "should fix"))
    return books.journal(adjustments),answers

def generate(seed,difficulty,directory,salt=None):
    if not 1<=difficulty<=5:
        raise ValueError("difficulty must be between 1 and 5")
    rng = random.Random(seed if salt is None else f"closebench-salt:{salt}:{seed}")
    model = MODELS[(seed-1)%5]
    company_id = f"case-{seed}-d{difficulty}"
    dest = Path(directory)/company_id
    # Salted (test) companies get an opaque public ID so the seed never appears in client files.
    shown = seed if salt is None else int(hashlib.sha256(f"closebench-id:{salt}:{seed}:{difficulty}".encode()).hexdigest(), 16) % 10000
    dest.mkdir(parents=True,exist_ok=True)
    months = ("2034-04","2034-05","2034-06")
    policy = ["Accrual basis in USD from inception. Each month opens after the prior close corrections. Balances accumulate within the fiscal year.",
              "Capitalize equipment costing at least USD 2500. Straight-line monthly from commissioning with zero residual value. Expense minor tools.",
              "Short-term convertible notes carry at face, bear no cash interest and have no separately valued conversion feature in this exercise. The term loan pays monthly interest at 1% of opening principal.",
              "Accrue certified payroll and vested incentives when earned. A payroll provider receives the full wage funding next month. Incentives settle after the quarter.",
              "Written founder advances are repayable the following month. Record premiums for one month as insurance expense.",POLICY[model]]
    jwrite(dest/"profile.json",dict(company_id=company_id if salt is None else f"case-{shown:04}",invented_name=["Vensharo","Polvexa","Yundrilo","Kezvatra","Ombrivex"][(seed-1)%5]+f" {shown}",
           business_model=model,entities=[ENTITY],currencies=["USD"],functional_currency="USD",
           systems_used=["bank","payroll provider","payables",model],difficulty=difficulty,policies=policy))
    state,opening = {},{}
    previous_correct = Counter()
    for month in months:
        m = dest/month
        ex,cl,truth = [m/x for x in ("exports","client_close","truth")]
        for d in (ex,cl,truth):
            d.mkdir(parents=True,exist_ok=True)
        Sources(ex,month,rng,state,(60,120,320,850,2600)[difficulty-1]).build(model)
        approved = previous_correct.copy()
        approved.subtract(opening)
        cwrite(ex/"opening_review.csv",[dict(approval="REV-"+month,account=a,signed_cents=n)
               for a,n in sorted(clean(approved).items())],["approval","account","signed_cents"])
        books = Books(ex,month,opening)
        books.common()
        getattr(books,model)()
        journal = books.journal()
        client,answers = plant(books,choose(books,difficulty,rng))
        correct,tb = trial(journal),trial(client)
        previous_correct = Counter({r["account"]:r["balance_cents"] for r in correct})
        opening = {r["account"]:r["balance_cents"] for r in tb}
        statement = cread(ex/"statement_balances.csv")[0]
        actual = int(statement["closing_minor"])
        if previous_correct.get("1000",0)!=actual:
            raise ValueError(f"Cash differs from statement in {company_id}/{month}")
        book = next((r["balance_cents"] for r in tb if r["account"]=="1000"),0)
        cwrite(cl/"bank_reconciliation.csv",[dict(entity=ENTITY,account="1000",statement_row=statement["row_id"],
               statement_usd_cents=actual,client_gl_cents=book,unexplained_cents=actual-book)])
        cwrite(cl/"chart_of_accounts.csv",[dict(account=a,name=n) for a,n in sorted(CHART.items())])
        cwrite(cl/"journal.csv",client,JCOL)
        jwrite(cl/"trial_balance.json",tb)
        cwrite(truth/"correct_journal.csv",journal,JCOL)
        jwrite(truth/"trial_balance.json",correct)
        jwrite(truth/"differences.json",answers)
        jwrite(truth/"decoys.json",books.decoys)
    return dest
