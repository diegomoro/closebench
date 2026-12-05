"""Generate three closes for a fictitious parent and its wholly owned subsidiary."""
import copy
import random
from collections import Counter
from datetime import date
from pathlib import Path
from .books import consolidate, reconstruct, translated
from .layout import BOARD, CHART, MODELS, MONTHS, QUESTION_FIELDS, TYPES, csvin, csvout, dump, post, rate, read, tb
from .sourcepack import export_month

def generate(seed,difficulty,destination,salt=None):
    if difficulty not in range(1,6):
        raise ValueError("difficulty must be 1 through 5")
    dest=Path(destination)
    company=dest/f"field-{seed}-d{difficulty}"
    tail="" if salt is None else f":{salt}"
    rng=random.Random(f"close3:{seed}:{difficulty}"+tail)
    # A bijection gives unique source IDs without putting accounting meanings into their prefixes.
    defect_rng=random.Random(f"client ledger:{seed}:{difficulty}"+tail)
    start=rng.randrange(1<<48)
    step=rng.randrange(1,1<<48,2)
    sequence=0
    def uid():
        nonlocal sequence
        sequence+=1
        return f"N{(start+sequence*step)%(1<<48):012X}"
    model=MODELS[(seed-1)%len(MODELS)]
    name_index=(seed-1)*7
    label=("Velnor","Osveth","Qirvale","Nimbru","Yelvor")[name_index%5]+" "+("Fenn","Kirren","Ossa","Eld")[(name_index//5)%4]
    profile=dict(name=label,business_model=model,reporting_currency="USD",
        entities=[dict(entity="U1",name=label+" Holdings",functional_currency="USD"),
                  dict(entity="E2",name=label+" Services",functional_currency="EUR",owned_by="U1",ownership_pct=100)],
        policies=["Use the supplied finance onboarding notes. Functional journals use integer local cents.",
                  "Report U1 and E2 in USD and GROUP after elimination. Open questions stay in provisional accounts.",
                  "The next opening includes the controller's post-close adjustments to the prior period."])
    dump(company/"profile.json",profile)
    (company/"onboarding.md").write_bytes(Path(__file__).with_name("onboarding.md").read_bytes())
    state,accounting={},{}
    opening,prior_usd=Counter(),Counter()
    carried=[]
    for period in MONTHS:
        m=company/period
        ex,cl,tr=m/"exports",m/"client_close",m/"truth"
        questions,retainer=export_month(ex,profile,date.fromisoformat(period+"-01"),(65,180,420,1050,3050)[difficulty-1],
                                       rng,uid,state)
        b,fx=reconstruct(m,model,accounting,opening)
        true_local=b.balances(opening)
        true_usd=translated(true_local,opening,prior_usd,fx)
        client=copy.deepcopy(b)
        differences=[]
        used=set()
        def difference(kind,entity,source,legs,layer,evidence=None):
            legs={a:v for a,v in legs.items() if v}
            assert sum(legs.values())==0
            amount=sum(v for v in legs.values() if v>0)
            first=min(legs)
            differences.append(dict(id=uid(),type=kind,entity=entity,accounts=sorted(legs),amount_cents=amount,
                direction="debit" if legs[first]>0 else "credit",evidence=evidence or [source],cause=TYPES[kind],
                severity=BOARD if amount>=1000000 else ("material" if amount>=100000 else "routine"),
                correction=legs,layer=layer,source=source))
        for kind,options in b.candidates.items():
            # Several different cases of high-volume mistakes at higher difficulties.
            if defect_rng.random()>(0.55+0.07*difficulty):
                continue
            defect_rng.shuffle(options)
            quota=2 if len(options)>20 and difficulty>=4 else 1
            picked=0
            for ent,source,corr in options:
                if (ent,source) in used:
                    continue
                key=max((key for key in client.entries if key[:2]==(ent,source)),key=lambda k:k[2])
                client.entries[key][2].subtract(corr)
                difference(kind,ent,source,corr,"functional")
                used.add((ent,source))
                picked+=1
                if picked==quota:
                    break
        voucher=uid()
        unsupported=defect_rng.choice((rng.randrange(220,6300),rng.randrange(8000,18500)))*100
        client.record(voucher,b.last,"U1","Manual voucher","5000","2000",unsupported)
        corr=Counter()
        post(corr,"2000","5000",unsupported)
        difference("unsupported_manual_journal","U1",voucher,corr,"functional")
        client_local=client.balances(opening)
        client_usd=translated(client_local,opening,prior_usd,fx)
        stale=rate(client_local["E2","1000"],int(fx["prior_end_bps"]))
        delta=client_usd["E2","1000"]-stale
        corr=Counter()
        post(corr,"1000","3100",delta)
        if defect_rng.random()<0.75:
            for a,n in corr.items():
                client_usd["E2",a]-=n
            difference("wrong_translation_rate","E2",fx["fix"],corr,"translation")
        entries=[]
        def voucher_lines(entity,ref,day,memo,legs):
            jid=uid()
            for a,n in sorted(legs.items()):
                if n:
                    entries.append((jid,entity,f"{period}-{day:02}",ref,memo,a,max(n,0),max(-n,0)))
        for ent in ("U1","E2"):
            voucher_lines(ent,uid(),1,"Opening after controller review",{a:n for (e,a),n in opening.items() if e==ent})
        for (ent,ref,d),(_,memo,legs) in sorted(client.entries.items(),key=lambda kv:kv[0][2]):
            voucher_lines(ent,ref,d,memo,legs)
        csvout(cl/"journal.csv","journal_id entity date source memo account debit_cents credit_cents",entries)
        csvout(cl/"chart_of_accounts.csv","account name",sorted(CHART.items()))
        dump(cl/"functional_balances.json",tb(client_local))
        dump(cl/"trial_balance.json",tb(consolidate(client_usd)))
        csvout(cl/"bank_reconciliation.csv","entity currency statement_minor ledger_minor difference_minor",
            [(r["desk"],"USD" if r["desk"]=="U1" else "EUR",r["finish_minor"],client_local[r["desk"],"1000"],
            int(r["finish_minor"])-client_local[r["desk"],"1000"]) for r in csvin(ex/"account_letters.csv")])
        dump(tr/"trial_balance.json",tb(consolidate(true_usd)))
        dump(tr/"differences.json",differences)
        bank={r["trace"]:r for r in csvin(ex/"wire_history.csv")}
        open_rows=[]
        for ref,kind,query in questions:
            wire=retainer if kind=="terms" else ref
            open_rows.append(dict(entity="U1",area=kind,field=QUESTION_FIELDS[kind][0],
                amount_cents=abs(int(bank[wire]["debit_less_credit"])),
                evidence=[ref,wire] if kind=="terms" else [ref],question=query))
        dump(tr/"open_questions.json",open_rows)
        # Items asked at earlier closes that the client has not answered yet. They stay provisional.
        csvout(ex/"open_items.csv","trace document entity area field provisional_account amount_minor raised_in status",carried)
        for q in open_rows:
            trace=q["evidence"][-1]
            carried.append((trace,q["evidence"][0] if q["area"]=="terms" else "",q["entity"],q["area"],q["field"],
                            QUESTION_FIELDS[q["area"]][1],q["amount_cents"],period,"asked; no client reply yet"))
        docs={d["ref"]:d for d in read(ex/"office_archive.json")["register"]}
        decoys=[]
        for row in bank.values():
            advice=docs.get(row["related"],{})
            if advice.get("kind")=="settlement advice":
                delta=abs(-int(row["debit_less_credit"])-advice["minor"])
                if delta:
                    decoys.append(dict(entity="U1",amount_cents=delta,evidence=[row["trace"],row["related"]],
                                       reason="Accepted wire rounding"))
        # The customer paid more than billed and explicitly retained a credit.
        credit=next(d for d in docs.values() if d["kind"]=="unapplied remittance")
        decoys.append(dict(entity="U1",amount_cents=credit["minor"],evidence=[credit["ref"]],reason="Customer credit on account"))
        dump(tr/"decoys.json",decoys)
        opening,prior_usd=true_local,true_usd
    return company

def level(seed):
    return 1+(seed-1)%5
