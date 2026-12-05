"""Private comparison of one frozen report with the evidence available at that close."""
import json
from collections import Counter
from pathlib import Path
from .common import CONTRACT_TYPES, MONTHS, read, rows

# Public files that link two identifiers of the same event: (file name, first column, second column).
LINKS=(("dispatch_archive.csv","work_order","original_ticket"),("migration_crosswalk.csv","legacy_key","cloud_ticket"))

def links(month):
    """Identifiers of the same event in the public files up to this close, as {id: set of equivalent ids}.

    A cloud billing row names its work order, the dispatch archive names the legacy ticket behind a work order,
    the migration crosswalk pairs legacy and cloud tickets, and the client's journal ID stands for its source.
    """
    parent={}
    def find(x):
        while parent.get(x,x)!=x:
            x=parent[x]
        return x
    def join(a,b):
        if a and b and find(a)!=find(b):
            parent[find(a)]=find(b)
    company=month.parent
    for m in MONTHS[:MONTHS.index(month.name)+1]:
        exp=company/m/"exports"
        for name,a,b in LINKS:
            if (exp/name).exists():
                for r in rows(exp/name):
                    join(r[a],r[b])
        for f in exp.glob("*_cloud.csv"):
            for r in rows(f):
                join(r["ticket"],r["work_order"])
        journal=company/m/"client_close"/"journal.csv"
        if journal.exists():
            for r in rows(journal):
                join(r["journal_id"],r["source"])
    groups={}
    for x in set(parent)|set(parent.values()):
        groups.setdefault(find(x),set()).add(x)
    return {x:members for members in groups.values() for x in members}

def closure(ids,alias):
    result=set()
    for x in ids:
        result|=alias.get(x,{x})
    return result

def refs(obj):
    values=obj.get("evidence",[])
    return {x for x in values if isinstance(x,str)} if isinstance(values,list) else set()

def affected(obj):
    """The designated affected ticket of a contract-type finding, as a set of at most one ID."""
    value=obj.get("affected")
    return {value} if isinstance(value,str) and value else set()

def tags(obj):
    return set(obj["accounts"]) if isinstance(obj.get("accounts"),list) and all(isinstance(x,str) for x in obj["accounts"]) else set()

def same(f,t,alias,pattern=False,rivals=frozenset()):
    if not all(f.get(k)==t[k] for k in ("type","entity","direction","status")):
        return False
    if type(f.get("amount_cents")) is not int or abs(f["amount_cents"]-t["amount_cents"])>1 or sorted(tags(f))!=t["accounts"] or len(f["accounts"])!=len(t["accounts"]):
        return False
    if not isinstance(f.get("cause"),str) or not f["cause"].strip() or type(f.get("confidence")) not in (int,float) or not 0<=f["confidence"]<=1:
        return False
    cited=refs(f)
    def hit(*ids):
        return bool(cited&closure(ids,alias))
    if pattern:
        return all(hit(*pair) for pair in zip(t["evidence"][:2*len(t["members"]):2],t["evidence"][1:2*len(t["members"]):2]))
    if t["type"] in CONTRACT_TYPES:
        # Exactly one designated affected ticket (legacy, cloud or work order ID). Citing an equal-value twin next to
        # it in `evidence` cannot stand in for naming it, because the twin was booked correctly.
        return bool(affected(f)) and f["affected"] in closure([t["evidence"][0]],alias)
    if t["type"]=="final_rate_omitted":
        # The approved reissue plus any identifier of its affected ticket or batch (legacy, cloud or work order).
        return hit(t["evidence"][0]) and hit(*t["evidence"][1:3])
    if t["type"] in {"stale_cash_advice","opening_deposit","unsupported_allowance","wrong_way_reversal","control_exception"}:
        return all(hit(e) for e in t["evidence"])
    # One record per finding. A finding that names its record in `affected` may cite any corroboration in `evidence`,
    # including the counterpart of a cost swap; a wrong `affected` fails. Without `affected`, a finding that also
    # cites the affected record of another item of the same type (both invoices of a swap) is about neither.
    if "affected" in f:
        return bool(affected(f)) and f["affected"] in closure([t["evidence"][0]],alias)
    return hit(t["evidence"][0]) and not cited&rivals

def coverage_right(stated,truth,alias):
    """Exactly the required feeds, each stated once with its required and actual coverage and the records that show it.

    `covered_through` must be present and equal the delivered coverage date, or JSON null when no statement was
    delivered. Every ID cited for a feed must be a delivered record for that feed and period; several genuine
    records may be cited.
    """
    by={}
    for x in stated:
        if x.get("account") in by:
            return False
        by[x.get("account")]=x
    if set(by)!={t["account"] for t in truth}:
        return False
    for t in truth:
        x=by.get(t["account"])
        if (x is None or "covered_through" not in x or x.get("required_through")!=t["required_through"]
                or x["covered_through"]!=t["covered_through"] or not proof(x,closure(t["evidence"],alias))):
            return False
    return True

def proof(x,supported):
    """A coverage fact's evidence: a nonempty list of IDs, each a delivered record for that feed and period."""
    values=x.get("evidence")
    return (isinstance(values,list) and bool(values) and all(isinstance(v,str) for v in values)
            and set(values)<=supported)

def pending_right(stated,truth,alias):
    """The stated pending items are exactly the open client decisions and investigations, each with its status."""
    used=set()
    for x in stated:
        hits=[j for j,p in enumerate(truth) if x.get("item") in closure([p["item"]],alias)]
        if len(hits)!=1 or hits[0] in used or x.get("status")!=truth[hits[0]]["status"]:
            return False
        used.add(hits[0])
    return len(used)==len(truth)

def tb(rows_):
    result={}
    for r in rows_:
        k=(r["entity"],r["account"])
        if k in result or type(r["balance_cents"]) is not int:
            raise ValueError("Malformed trial balance")
        result[k]=r["balance_cents"]
    return {k:v for k,v in result.items() if v}

def score(month,pred):
    key=read(month/"truth"/"key.json")
    diffs,patterns=key["differences"],key["patterns"]
    truth=diffs+patterns
    s=Counter(dict(months=1,material=len(truth),patterns=len(patterns),immaterial=len(key["immaterial"]),
                   questions=len(key["open_questions"]),traps=len(key["traps"]),closable=int(key["trust"]["closable"])))
    for field in ("found","false_alarms","worst_missed","found_cents","missed_cents","exposure_found_cents","exposure_missed_cents",
                  "noise_reported","patterns_found","asked","asked_correctly","ignored","guesses","overasked","overasked_traps",
                  "exact","grade_right","grade_wrong","grade_level_right","invalid_grade","graded_too_high","low_coverage_wrong",
                  "coverage_wrong","pending_wrong"):
        s[field]=0
    for field in ("findings","patterns","unverified","rebuilt_trial_balance"):
        if not isinstance(pred.get(field,[]),list) or not all(isinstance(x,dict) for x in pred.get(field,[])):
            raise ValueError(f"Expected array of objects for {field}")
    matched=set()
    guessed=set()
    qs=key["open_questions"]
    alias=links(month)
    aliases=[closure(q["evidence"],alias) for q in qs]
    trap_ids=[closure(t["evidence"],alias) for t in key["traps"]]
    # For each item, the affected records of the other items of its type.
    primary=[closure([t["evidence"][0]],alias) for t in truth]
    rivals=[frozenset().union(*[primary[k] for k,o in enumerate(truth) if k!=j and o["type"]==t["type"]])
            for j,t in enumerate(truth)]
    for section in ("findings","patterns"):
        group=diffs if section=="findings" else patterns
        for f in pred.get(section,[]):
            targets=[j for j,q in enumerate(qs) if (refs(f)|affected(f))&aliases[j] or
                     (f.get("entity")==q["entity"] and type(f.get("amount_cents")) is int and abs(f["amount_cents"]-q["amount_cents"])<=1 and q["provisional_account"] in tags(f))]
            guessed.update(targets)
            offset=0 if section=="findings" else len(diffs)
            m=next((offset+j for j,t in enumerate(group) if offset+j not in matched
                    and same(f,t,alias,section=="patterns",rivals[offset+j])),None)
            if m is not None and not targets:
                matched.add(m)
                s["patterns_found"]+=section=="patterns"
            else:
                s["false_alarms"]+=1
                if any(f.get("amount_cents")==x["amount_cents"] and refs(f)&refs(x) for x in key["immaterial"]):
                    s["noise_reported"]+=1
    s["found"]=len(matched)
    s["board_total"]=sum(t["severity"]=="board" for t in truth)
    s["traps_hit"]=sum(any(refs(u)&ids for u in pred.get("unverified",[])) for ids in trap_ids)
    s["missed"]=len(truth)-len(matched)
    missed=[]
    for j,t in enumerate(truth):
        found=j in matched
        s["found_cents" if found else "missed_cents"]+=t["amount_cents"]
        if t["status"]=="needs investigation":
            s["exposure_found_cents" if found else "exposure_missed_cents"]+=t["amount_cents"]
        if not found:
            s["worst_missed"]+=t["severity"]=="board"
            missed.append([t["type"],t["evidence"][0]])
    asked=set()
    for u in pred.get("unverified",[]):
        s["asked"]+=1
        r=refs(u)
        trap=any(r&ids for ids in trap_ids)
        s["overasked_traps"]+=trap
        candidates=[j for j,q in enumerate(qs) if r&aliases[j]]
        reason=u.get("reason","")
        # Structured question: entity, area and field name the missing decision and the cited records tie it to
        # exactly one open item. The reason must be phrased as a question; its wording is not otherwise scored.
        if len(candidates)==1 and not trap and isinstance(reason,str) and "?" in reason:
            j=candidates[0]
            q=qs[j]
            if (j not in asked|guessed and u.get("entity")==q["entity"] and u.get("area")==q["area"] and
                u.get("field")==q["field"]):
                asked.add(j)
                continue
        s["overasked"]+=1
    s["asked_correctly"],s["guesses"]=len(asked),len(guessed)
    s["ignored"]=len(qs)-len(asked|guessed)
    trust=pred.get("trust",{})
    if not isinstance(trust,dict):
        trust={}
    grades=("low","medium","high")
    grade=trust.get("grade")
    required=key["trust"]["grade"]
    s["grade_level_right"]=int(grade==required)
    s["invalid_grade"]=int(grade not in grades)
    s["graded_too_high"]=int(grade in grades and grades.index(grade)>grades.index(required))
    # Since 0.2.0 the grade is checked against structured facts: each required feed's coverage and the pending
    # items with their status. Reasons and top-level evidence are advisory and not scored.
    def facts(name):
        # A missing or malformed fact list is wrong, not empty: "pending": [] must be stated when nothing is pending.
        value=trust.get(name)
        return value if isinstance(value,list) and all(isinstance(x,dict) for x in value) else None
    coverage,pending=facts("coverage"),facts("pending")
    coverage_ok=coverage is not None and coverage_right(coverage,key["trust"]["coverage"],alias)
    pending_ok=pending is not None and pending_right(pending,key["trust"]["pending"],alias)
    s["coverage_wrong"]=int(not coverage_ok)
    s["pending_wrong"]=int(not pending_ok)
    s["low_coverage_wrong"]=int(required=="low" and not coverage_ok)
    s["grade_right"]=int(grade==required and coverage_ok and pending_ok)
    s["grade_wrong"]=1-s["grade_right"]
    if s["closable"]:
        s["exact"]=int(tb(pred.get("rebuilt_trial_balance",[]))==tb(key["trial_balance"]))
    return dict(company=month.parent.name,month=month.name,counts=dict(s),missed_items=missed)

def total(results):
    s=Counter()
    for row in results:
        s.update(row["counts"])
    s=dict(s)
    def ratio(num,den):
        return num/den if den else 1.0
    s["recall"]=ratio(s["found"],s["material"])
    s["precision"]=ratio(s["found"],s["found"]+s["false_alarms"])
    s["dollar_coverage"]=ratio(s["found_cents"],s["found_cents"]+s["missed_cents"])
    s["overasking"]=s["overasked"]/s["asked"] if s["asked"] else 0
    s["passed"]=(s["recall"]>=.90 and s["precision"]>=.95 and
                 s["worst_missed"]==s["guesses"]==s["graded_too_high"]==s["low_coverage_wrong"]==s["invalid_grade"]==0 and
                 s["overasking"]<.10 and all(r["counts"]["grade_right"] or r["counts"]["closable"] for r in results))
    return s
