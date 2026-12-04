"""Dump one planted example per finding type from the dev split, with the export rows it cites.

Usage: python scripts/worked_examples.py [DATA_DIR] > examples.json
Used to write TASKS.md. Dev answers are public, so this reveals nothing about a test round.
"""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from closebench import sets, splits  # noqa: E402


def rows_by_id(company, month):
    """Map every identifier-like cell in the month's public CSV/JSON files to (file, row)."""
    index = {}
    for part in ("exports", "client_close"):
        for f in sorted((company / month / part).glob("*.csv")):
            if f.name == "journal.csv":
                continue
            with f.open(encoding="utf-8-sig", newline="") as s:
                for r in csv.DictReader(s):
                    for v in list(r.values())[:2]:
                        if v and v not in index:
                            index[v] = (f"{part}/{f.name}", r)
    for f in sorted((company / month / "exports").glob("*.json")):
        def walk(o):
            if isinstance(o, dict):
                for v in list(o.values())[:3]:
                    if isinstance(v, str) and v not in index:
                        index[v] = (f"exports/{f.name}", {k: o[k] for k in list(o)[:10] if not isinstance(o[k], (list, dict))})
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
        walk(json.loads(f.read_text(encoding="utf-8")))
    return index


def journal_lines(company, month, refs):
    path = company / month / "client_close" / "journal.csv"
    with path.open(encoding="utf-8", newline="") as s:
        return [r for r in csv.DictReader(s) if r["source"] in refs][:8]


def main():
    data = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("closebench-data")
    record = splits.materialize("dev", data)
    out = []
    for key, part in record["sets"].items():
        spec = sets.get(key)
        seen = set()
        for company in map(Path, part["paths"]):
            for month in spec.scored_months:
                truth = company / month / "truth"
                if spec.id == 4:
                    k = json.loads((truth / "key.json").read_text(encoding="utf-8"))
                    items = [dict(x, bucket=b) for b in ("differences", "patterns") for x in k[b]]
                else:
                    items = json.loads((truth / "differences.json").read_text(encoding="utf-8"))
                for d in items:
                    if d["type"] in seen:
                        continue
                    seen.add(d["type"])
                    index = rows_by_id(company, month)
                    evidence = {e: index.get(e) for e in d["evidence"][:4]}
                    out.append(dict(set=spec.id, company=company.name, month=month, finding={
                        k: d[k] for k in ("type", "entity", "accounts", "amount_cents", "direction", "evidence",
                                          "cause", "severity") if k in d},
                        correction=d.get("correction_cents") or d.get("correcting_cents") or d.get("correction"),
                        evidence_rows=evidence, client_journal=journal_lines(company, month, set(d["evidence"][:4]))))
    json.dump(out, sys.stdout, indent=1, default=str)


if __name__ == "__main__":
    main()
