"""Scoreboard text and CSV."""
import csv
import io

from . import sets
from .scoring import COMPONENT_NAMES, WEIGHTS


def _pct(v):
    return "n/a" if v is None else f"{100 * v:.1f}%"


def _money(cents):
    return f"${cents / 100:,.2f}"


def scoreboard_markdown(label, split, rows, summary, errors=()):
    lines = [f"# {label}", ""]
    if summary["complete"]:
        lines.append(f"**CloseBench score: {summary['headline']:.2f} / 100** on the `{split}` split.")
    else:
        lines.append(f"Partial run on the `{split}` split (not every set was run), so there is no headline score.")
    lines += ["", "| Set | Score | Detection F1 | Board recall | Exact balances | Questions | Trust grade | Recall | Precision | Original pass mark |",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for k, s in summary["sets"].items():
        c = s["components"]
        lines.append(f"| {sets.get(k).title} | {s['score']:.2f} | {_pct(c['D'])} | {_pct(c['B'])} | {_pct(c['E'])} | "
                     f"{_pct(c['Q'])} | {_pct(c['G'])} | {_pct(s['recall'])} | {_pct(s['precision'])} | "
                     f"{'pass' if s['passed'] else 'fail'} |")
    lines += ["", "## Counts", ""]
    for k, s in summary["sets"].items():
        t = s["counts"]
        text = (f"- **{sets.get(k).title}.** {t['months']} company-month{'' if t['months'] == 1 else 's'}. Found {t['found']} of {t['material']} planted items "
                f"with {t['false_alarms']} false alarms ({t['decoy_reports']} on decoys). Board-level: {t['board_found']} of "
                f"{t['board_total']}. Error dollars found: {_money(t['found_cents'])} of {_money(t['planted_cents'])} "
                f"({_pct(s['dollar_coverage'])}). Exact balances: {t['exact']} of {t['closable']} closable months.")
        if k in (3, 4):
            text += (f" Client questions: asked {t['asked']} of {t['questions']}, guessed {t['guesses']}, "
                     f"{t['over_asked']} unnecessary questions.")
        if k == 4:
            text += (f" Trap questions asked: {t['traps_hit']} of {t['traps']}. Trust grade right in "
                     f"{t['trust_right']} of {t['trust_months']} months.")
        if t["invalid_output"] or t["invalid_balance"]:
            text += f" Unreadable outputs: {t['invalid_output']}. Malformed balances: {t['invalid_balance']}."
        lines.append(text)
    lines += ["", "## By type", "", "| Set | Type | Found | Missed |", "|---|---|---:|---:|"]
    for k in summary["sets"]:
        found, missed = {}, {}
        for r in rows:
            if r["set"] != k:
                continue
            for kind, n in _by_type(r, "found").items():
                found[kind] = found.get(kind, 0) + n
            for kind, n in _by_type(r, "missed").items():
                missed[kind] = missed.get(kind, 0) + n
        for kind in sorted(found.keys() | missed.keys()):
            lines.append(f"| {k} | {kind} | {found.get(kind, 0)} | {missed.get(kind, 0)} |")
    lines += ["", "## How the score is built", "",
              "Each set's score is a weighted mean of the components it has: " +
              ", ".join(f"{COMPONENT_NAMES[k]} {WEIGHTS[k]:.2f}" for k in WEIGHTS) +
              ". The CloseBench score is the mean of the four set scores. See docs/SCORING.md."]
    if errors:
        lines += ["", "## Engine errors", ""]
        lines += [f"- set {e['set']} {e['company']} {e['month']}: {e['error'][:300]}" for e in errors[:50]]
    return "\n".join(lines) + "\n"


def _by_type(row, part):
    raw = row["raw"]
    if row["set"] == 4:
        missed = {}
        for kind, _ in raw.get("missed_items", []):
            missed[kind] = missed.get(kind, 0) + 1
        if part == "missed":
            return missed
        return {k: n - missed.get(k, 0) for k, n in raw.get("planted_by_type", {}).items() if n - missed.get(k, 0)}
    return raw.get(f"{part}_by_type", {})


def month_rows_csv(rows):
    fields = ["set", "company", "month"] + list(rows[0]["counts"]) if rows else ["set", "company", "month"]
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow(dict(set=r["set"], company=r["company"], month=r["month"], **r["counts"]))
    return buf.getvalue()
