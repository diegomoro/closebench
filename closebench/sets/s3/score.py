"""Score a close against private differences and unresolved evidence."""
import json
import re
from collections import Counter
from pathlib import Path
from .layout import BOARD, csvin, read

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

def compatible(f,t):
    return (isinstance(f,dict) and f.get("type")==t["type"] and f.get("entity")==t["entity"]
            and isinstance(f.get("accounts"),list) and all(isinstance(a,str) for a in f["accounts"])
            and sorted(f["accounts"])==t["accounts"] and f.get("direction")==t["direction"]
            and type(f.get("amount_cents")) is int and f["amount_cents"]>0
            and abs(f["amount_cents"]-t["amount_cents"])<=1 and refs(f).intersection(t["evidence"])
            and isinstance(f.get("cause"),str) and f["cause"].strip()
            and type(f.get("confidence")) in (float,int) and 0<=f["confidence"]<=1)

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
    aliases=[set(q["evidence"]) for q in qs]
    by_ref={ref:i for i,q in enumerate(qs) for ref in q["evidence"]}
    for r in csvin(month/"client_close"/"journal.csv"):
        if r["source"] in by_ref:
            aliases[by_ref[r["source"]]].add(r["journal_id"])
    guessed=set()
    guessing_reports=set()
    for i,f in enumerate(fs):
        for j,q in enumerate(qs):
            provisional={"terms":"2110","payment":"1990","receipt":"2100"}[q["area"]]
            amount_match=(isinstance(f,dict) and f.get("entity")==q["entity"]
                and type(f.get("amount_cents")) is int and abs(f["amount_cents"]-q["amount_cents"])<=1
                and isinstance(f.get("accounts"),list) and provisional in f["accounts"])
            if refs(f).intersection(aliases[j]) or amount_match:
                guessed.add(j)
                guessing_reports.add(i)
    matches=match_reports([[j for j,t in enumerate(items) if compatible(f,t)]
                           if i not in guessing_reports else [] for i,f in enumerate(fs)])
    owners=set(matches.values())
    wrong=[f for i,f in enumerate(fs) if i not in owners]
    topics={"receipt":r"pay(er|or)|customer|invoice|remit|who|source|origin|sent|sender",
            "payment":r"invoice|purpose|agreement|receipt|loan|reimburs|contract|service|what.*for|why|nature|support",
            "terms":r"term|clause|contract|agreement|earn|refund|deliver|obligation|reservation|signed|addendum"}
    open_edges=[]
    for u in us:
        text=u.get("reason","") if isinstance(u,dict) else ""
        request=isinstance(text,str) and bool(re.search(r"[?]|\b(please|provide|confirm|identify|request|clarify|which|who|what|whether|need)\b",text,re.I))
        open_edges.append([j for j,q in enumerate(qs) if j not in guessed and request and re.search(topics[q["area"]],text,re.I)
            and u.get("entity")==q["entity"] and set(q["evidence"]).issubset(refs(u))
            and not any(refs(u).intersection(other["evidence"]) for other in qs if other!=q)])
    answered=match_reports(open_edges)
    found=[t for j,t in enumerate(items) if j in matches]
    missed=[t for j,t in enumerate(items) if j not in matches]
    s=dict(company=month.parent.name,month=month.name,found=len(found),missed=len(missed),
        false_alarms=len(wrong),decoy_reports=sum(any(isinstance(f,dict) and f.get("entity")==d["entity"]
        and type(f.get("amount_cents")) is int and abs(f["amount_cents"]-d["amount_cents"])<=1
        and refs(f).intersection(d["evidence"]) for d in decoys) for f in wrong),
        planted_cents=sum(t["amount_cents"] for t in items),found_cents=sum(t["amount_cents"] for t in found),
        board_missed=sum(t["severity"]==BOARD for t in missed),unverified_correct=len(answered),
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
    fields="found missed false_alarms decoy_reports planted_cents found_cents board_missed unverified_correct ignored guesses guess_reports exact months".split()
    result={k:sum(r[k] for r in rows) for k in fields}
    for part in ("found","missed"):
        for axis in ("type","severity"):
            k=f"{part}_by_{axis}"
            counter=Counter()
            for r in rows:
                counter.update(r[k])
            result[k]=dict(counter)
    return metrics(result)
