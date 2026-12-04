"""Score one month of set 1 output against its answer key."""
from collections import Counter
from pathlib import Path

from .common import FAMILIES, BOARD, key, read_json

TOLERANCE=1

def valid(f,families=FAMILIES):
    return (isinstance(f,dict) and f.get("type") in families and isinstance(f.get("entity"),str)
            and isinstance(f.get("accounts"),list) and len(f["accounts"])>=2
            and all(isinstance(a,str) for a in f["accounts"]) and len(set(f["accounts"]))==len(f["accounts"])
            and type(f.get("amount_cents")) is int and f["amount_cents"]>0
            and f.get("direction") in ("debit","credit") and isinstance(f.get("evidence"),list)
            and all(isinstance(v,str) for v in f["evidence"])
            and isinstance(f.get("cause"),str) and bool(f["cause"].strip())
            and type(f.get("confidence")) in (float,int) and 0<=f["confidence"]<=1)

def compatible(f,t,families=FAMILIES):
    return (families[f["type"]]==families[t["type"]] and f["entity"]==t["entity"]
            and sorted(f["accounts"])==t["accounts"] and f["direction"]==t["direction"]
            and abs(f["amount_cents"]-t["amount_cents"])<=TOLERANCE
            and bool(set(f["evidence"]).intersection(t["evidence"])))

def tb_map(rows):
    if not isinstance(rows,list):
        raise ValueError("rebuilt_trial_balance must be a list")
    result={}
    for row in rows:
        k=key(row)
        if k in result or type(row["balance_cents"]) is not int:
            raise ValueError("Duplicate trial balance row or noninteger balance")
        result[k]=row["balance_cents"]
    return {k:n for k,n in result.items() if n}

def score(month,prediction,families=FAMILIES):
    truth=read_json(month/"truth"/"differences.json")
    decoys=read_json(month/"truth"/"decoys.json")
    fs=prediction["findings"]
    if not isinstance(fs,list) or not isinstance(prediction["unverified"],list):
        raise ValueError("findings and unverified must be arrays")
    edges=[[j for j,t in enumerate(truth) if compatible(f,t,families)] if valid(f,families) else [] for f in fs]
    owner={}
    def assign(i,seen):
        for j in edges[i]:
            if j in seen:
                continue
            seen.add(j)
            if j not in owner or assign(owner[j],seen):
                owner[j]=i
                return True
        return False
    for i in range(len(fs)):
        assign(i,set())
    used=set(owner.values())
    fp=[i for i in range(len(fs)) if i not in used]
    decoy_reports=[i for i in fp if valid(fs[i],families) and any(fs[i]["entity"]==d["entity"]
        and abs(fs[i]["amount_cents"]-d["amount_cents"])<=TOLERANCE
        and set(fs[i]["evidence"]).intersection(d["evidence"]) for d in decoys)]
    found=[t for j,t in enumerate(truth) if j in owner]
    missed=[t for j,t in enumerate(truth) if j not in owner]
    stats=dict(company=month.parent.name,month=month.name,found=len(found),missed=len(missed),false_alarms=len(fp),
        decoy_reports=len(decoy_reports),planted_cents=sum(t["amount_cents"] for t in truth),
        found_cents=sum(t["amount_cents"] for t in found),board_missed=sum(t["severity"]==BOARD for t in missed),
        tb_equal=tb_map(prediction["rebuilt_trial_balance"])==tb_map(read_json(month/"truth"/"trial_balance.json")))
    for part,rows in [("found",found),("missed",missed)]:
        for axis in ("type","severity"):
            stats[part+"_by_"+axis]=dict(Counter(x[axis] for x in rows))
    stats["false_by_type"]=dict(Counter(fs[i].get("type","invalid") if isinstance(fs[i],dict) and
                                      isinstance(fs[i].get("type"),str) else "invalid" for i in fp))
    stats["missed_ids"]=[x["id"] for x in missed]
    stats["matched_ids"]=[x["id"] for x in found]
    return metrics(stats)

def metrics(row):
    n=row["found"]
    row["recall"]=n/(n+row["missed"]) if n+row["missed"] else 1.0
    row["precision"]=n/(n+row["false_alarms"]) if n+row["false_alarms"] else 1.0
    row["amount_share"]=row["found_cents"]/row["planted_cents"] if row["planted_cents"] else 1.0
    row["passed"]=(row["recall"]>=.90 and row["precision"]>=.95 and row["board_missed"]==0)
    return row

def total(rows):
    t={k:sum(x[k] for x in rows) for k in ("found","missed","false_alarms","decoy_reports","found_cents",
           "planted_cents","board_missed")}
    t["tb_equal"]=all(x["tb_equal"] for x in rows)
    for field in ("found_by_type","missed_by_type","found_by_severity","missed_by_severity","false_by_type"):
        counts=Counter()
        for row in rows:
            counts.update(row[field])
        t[field]=dict(counts)
    return metrics(t)

def verdict(t):
    return (f"{'PASS' if t['passed'] else 'FAIL'} | recall {t['recall']:.2%} | precision {t['precision']:.2%} | "
            f"board-level misses {t['board_missed']}")
