"""Score a close against private differences and unresolved evidence."""
import json
import re
from collections import Counter
from pathlib import Path
from .layout import BOARD, MONTHS, QUESTION_FIELDS, csvin, read

def refs(obj):
    if isinstance(obj,dict) and isinstance(obj.get("evidence"),list):
        return {x for x in obj["evidence"] if isinstance(x,str)}
    return set()

def match_reports(edges):
    owners={}
    def assign(i,seen):
        for j in edges[i]:
            if j in seen:
                continue
            seen.add(j)
            if j not in owners or assign(owners[j],seen):
                owners[j]=i
                return True
        return False
    for i in range(len(edges)):
        assign(i,set())
    return owners

def links(month):
    """Public references that identify the same event, as {id: set of equivalent ids}.

    The client's journal ID for a posting stands for its source record. An affiliate acceptance names the
    recharge invoice it accepts. A final recovery notice names the facility whose charge-off line it decides.
    A service acceptance certificate and its award name the same contributor delivery.
    """
    parent={}
    def find(x):
        while parent.get(x,x)!=x:
            x=parent[x]
        return x
    def join(a,b):
        if a and b:
            parent[find(a)]=find(b)
    ex=month/"exports"
    for r in csvin(month/"client_close"/"journal.csv"):
        join(r["journal_id"],r["source"])
    for d in read(ex/"office_archive.json")["register"]:
        if d["kind"]=="affiliate acceptance":
            join(d["ref"],d.get("invoice"))
    if (ex/"recovery_notices.csv").exists():
        lines={}
        for r in csvin(ex/"servicing_cycle.csv"):
            if r["resolution"]=="final charge-off":
                lines[r["facility"]]=r["line"]
        for r in csvin(ex/"recovery_notices.csv"):
            join(r["notice"],lines.get(r["facility"]))
    if (ex/"service_acceptance.csv").exists():
        awards={r["award"]:r["delivery_hash"] for r in csvin(ex/"award_terms.csv")}
        for r in csvin(ex/"service_acceptance.csv"):
            join(r["certificate"],awards.get(r["award"]))
            join(r["award"],awards.get(r["award"]))
    groups={}
    for x in list(parent):
        groups.setdefault(find(x),set()).add(x)
    out={}
    for members in groups.values():
        members=members|{find(next(iter(members)))}
        for x in members:
            out[x]=members
    return out

def closure(ids,alias):
    result=set()
    for x in ids:
        result|=alias.get(x,{x})
    return result

ID=re.compile(r"N[0-9A-F]{12}")

def record_links(month):
    """Records the public files up to this close tie directly to each ID, as {id: set of ids}.

    An office register entry names the records it refers to (a reservation's signed-terms reference, a credit's
    invoice). A bank line names its related document. The client's journal ID stands for the record it posts.
    """
    out={}
    def tie(a,b):
        if a and b and a!=b:
            out.setdefault(a,set()).add(b)
            out.setdefault(b,set()).add(a)
    journals=[]
    for m in MONTHS[:MONTHS.index(month.name)+1]:
        ex=month.parent/m/"exports"
        if (ex/"office_archive.json").exists():
            for d in read(ex/"office_archive.json")["register"]:
                for k,v in d.items():
                    if k!="ref" and isinstance(v,str) and ID.fullmatch(v):
                        tie(d["ref"],v)
        if (ex/"wire_history.csv").exists():
            for r in csvin(ex/"wire_history.csv"):
                tie(r["trace"],r["related"])
        journal=month.parent/m/"client_close"/"journal.csv"
        if journal.exists():
            journals+=[(r["journal_id"],r["source"]) for r in csvin(journal)]
    for jid,source in journals:
        tie(jid,source)
    return out

def own_records(ids,ties):
    """An item's own records: its IDs, the records tied directly to them, and the journal IDs of all of those."""
    first=set(ids)
    for x in ids:
        first|=ties.get(x,set())
    result=set(first)
    for x in first:
        result|=ties.get(x,set())
    return result

def carried_items(month,ties=None):
    """Items asked at earlier closes and still with the client, one record each.

    Each record keeps the item's entity, area and field and the IDs that identify it: the bank trace, any related
    document, the records the files tie to them as of this close (a reservation's signed-terms reference) and the
    client's journal ID for any of these in this or an earlier month's journal.
    """
    path=month/"exports"/"open_items.csv"
    if not path.exists():
        return []
    if ties is None:
        ties=record_links(month)
    return [dict(entity=r["entity"],area=r["area"],field=r["field"],
                 ids=own_records({x for x in (r["trace"],r["document"]) if x},ties)) for r in csvin(path)]

def compatible(f,t,accepted):
    return (isinstance(f,dict) and f.get("type")==t["type"] and f.get("entity")==t["entity"]
            and isinstance(f.get("accounts"),list) and all(isinstance(a,str) for a in f["accounts"])
            and sorted(f["accounts"])==t["accounts"] and f.get("direction")==t["direction"]
            and type(f.get("amount_cents")) is int and f["amount_cents"]>0
            and abs(f["amount_cents"]-t["amount_cents"])<=1 and refs(f).intersection(accepted)
            and isinstance(f.get("cause"),str) and f["cause"].strip()
            and type(f.get("confidence")) in (float,int) and 0<=f["confidence"]<=1)

def asks(u):
    """A client question: an object whose reason is phrased as a question. The wording is otherwise not scored."""
    return isinstance(u,dict) and isinstance(u.get("reason"),str) and "?" in u["reason"]

def tbmap(rows):
    result={}
    for r in rows:
        key=(r["entity"],r["account"])
        if key in result or type(r["balance_cents"]) is not int:
            raise ValueError("Invalid trial balance row")
        result[key]=r["balance_cents"]
    return {k:v for k,v in result.items() if v}

def score(month,pred):
    truth=month/"truth"
    items=read(truth/"differences.json")
    qs=read(truth/"open_questions.json")
    decoys=read(truth/"decoys.json")
    fs,us=pred["findings"],pred["unverified"]
    if not all(isinstance(x,list) for x in (fs,us,pred["rebuilt_trial_balance"])):
        raise ValueError("findings, unverified and rebuilt_trial_balance must be arrays")
    alias=links(month)
    ties=record_links(month)
    aliases=[closure(own_records(q["evidence"],ties),alias) for q in qs]
    guessed=set()
    guessing_reports=set()
    for i,f in enumerate(fs):
        for j,q in enumerate(qs):
            provisional=QUESTION_FIELDS[q["area"]][1]
            amount_match=(isinstance(f,dict) and f.get("entity")==q["entity"]
                and type(f.get("amount_cents")) is int and abs(f["amount_cents"]-q["amount_cents"])<=1
                and isinstance(f.get("accounts"),list) and provisional in f["accounts"])
            if refs(f).intersection(aliases[j]) or amount_match:
                guessed.add(j)
                guessing_reports.add(i)
    accepted=[closure(t["evidence"],alias) for t in items]
    matches=match_reports([[j for j,t in enumerate(items) if compatible(f,t,accepted[j])]
                           if i not in guessing_reports else [] for i,f in enumerate(fs)])
    owners=set(matches.values())
    wrong=[f for i,f in enumerate(fs) if i not in owners]
    # Structured question: entity, area and field name the missing decision; the cited records tie it to the item.
    carried=carried_items(month,ties)
    open_edges=[]
    for u in us:
        cited=refs(u)
        open_edges.append([j for j,q in enumerate(qs) if j not in guessed and asks(u)
            and u.get("entity")==q["entity"] and u.get("area")==q["area"] and u.get("field")==q["field"]
            and all(cited&closure([e],alias) for e in q["evidence"])
            and not any(cited&aliases[k] for k in range(len(qs)) if k!=j)
            and not any(cited&c["ids"] for c in carried)])
    answered=match_reports(open_edges)
    # A follow-up to exactly one item already with the client (exports/open_items.csv) neither earns nor costs: it
    # names that item's entity, area and field, is phrased as a question and cites only that item's own records,
    # whatever kind of record (trace, document, signed-terms reference, journal ID). The prose is not read.
    answered_rows=set(answered.values())
    follow_edges=[[k for k,c in enumerate(carried) if i not in answered_rows and asks(u) and refs(u)
                   and refs(u)<=c["ids"] and all(u.get(x)==c[x] for x in ("entity","area","field"))]
                  for i,u in enumerate(us)]
    carried_count=len(match_reports(follow_edges))
    found=[t for j,t in enumerate(items) if j in matches]
    missed=[t for j,t in enumerate(items) if j not in matches]
    s=dict(company=month.parent.name,month=month.name,found=len(found),missed=len(missed),
        false_alarms=len(wrong),decoy_reports=sum(any(isinstance(f,dict) and f.get("entity")==d["entity"]
        and type(f.get("amount_cents")) is int and abs(f["amount_cents"]-d["amount_cents"])<=1
        and refs(f).intersection(d["evidence"]) for d in decoys) for f in wrong),
        planted_cents=sum(t["amount_cents"] for t in items),found_cents=sum(t["amount_cents"] for t in found),
        board_missed=sum(t["severity"]==BOARD for t in missed),unverified_correct=len(answered),carried_forward=carried_count,
        ignored=len(qs)-len(answered)-len(guessed),guesses=len(guessed),guess_reports=len(guessing_reports),
        exact=int(tbmap(pred["rebuilt_trial_balance"])==tbmap(read(truth/"trial_balance.json"))),months=1)
    for tag,rows in (("found",found),("missed",missed)):
        s[tag+"_ids"]=[t["id"] for t in rows]
        for axis in ("type","severity"):
            s[tag+"_by_"+axis]=dict(Counter(t[axis] for t in rows))
    return metrics(s)

def metrics(s):
    s["recall"]=s["found"]/(s["found"]+s["missed"]) if s["found"]+s["missed"] else 1
    s["precision"]=s["found"]/(s["found"]+s["false_alarms"]) if s["found"]+s["false_alarms"] else 1
    s["amount_share"]=s["found_cents"]/s["planted_cents"] if s["planted_cents"] else 1
    s["passed"]=s["recall"]>=.9 and s["precision"]>=.95 and s["board_missed"]==s["guesses"]==0
    return s

def total(rows):
    fields="found missed false_alarms decoy_reports planted_cents found_cents board_missed unverified_correct carried_forward ignored guesses guess_reports exact months".split()
    result={k:sum(r[k] for r in rows) for k in fields}
    for part in ("found","missed"):
        for axis in ("type","severity"):
            k=f"{part}_by_{axis}"
            counter=Counter()
            for r in rows:
                counter.update(r[k])
            result[k]=dict(counter)
    return metrics(result)
