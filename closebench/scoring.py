"""Unified scoring: run a set's own scorer, then map its counts onto CloseBench's shared components.

Headline (0 to 100), per set, from counts pooled over every scored month of that set:

    D  detection     = 2*found / (2*found + missed + false_alarms)          (F1 of recall and precision)
    B  board         = board-level items found / board-level items planted
    E  exact close   = closable months with an exact rebuilt trial balance / closable months
    Q  questions     = 2*asked / (2*asked + unasked + over_asked + guesses)  (sets 3 and 4)
    G  trust grade   = months graded at the right trust level with the right reason / months  (set 4)

    set score = 100 * sum(w_i * c_i) / sum(w_i) over the components the set has,
                with weights D 0.35, B 0.15, E 0.20, Q 0.15, G 0.15

    CloseBench score = mean of the four set scores (a run that skips a set has no headline).
"""
import json
from collections import Counter
from pathlib import Path

from . import sets

WEIGHTS = {"D": 0.35, "B": 0.15, "E": 0.20, "Q": 0.15, "G": 0.15}
COMPONENT_NAMES = {"D": "detection F1", "B": "board-level recall", "E": "exact closing balances",
                   "Q": "client questions", "G": "trust grade"}
BOARD_LABELS = {"would mislead a board or an investor", "board"}
COUNT_FIELDS = ("months", "material", "found", "missed", "false_alarms", "decoy_reports", "board_total", "board_found",
                "planted_cents", "found_cents", "closable", "exact", "questions", "asked", "unasked", "over_asked",
                "guesses", "traps", "traps_hit", "trust_months", "trust_right", "invalid_output", "invalid_balance")


def empty_prediction():
    return dict(findings=[], patterns=[], unverified=[], rebuilt_trial_balance=[], trust={})


def _valid_balance(rows):
    if not isinstance(rows, list):
        return False
    seen = set()
    for r in rows:
        if not (isinstance(r, dict) and isinstance(r.get("entity"), str) and isinstance(r.get("account"), str)
                and type(r.get("balance_cents")) is int):
            return False
        k = (r["entity"], r["account"])
        if k in seen:
            return False
        seen.add(k)
    return True


def sanitize(prediction):
    """Fill missing sections and blank a malformed balance so one bad section cannot void the month.

    Returns (clean_prediction, flags). Malformed findings stay in place: the set scorers count them as
    false alarms, exactly as the original gym did.
    """
    flags = Counter()
    if not isinstance(prediction, dict):
        flags["invalid_output"] = 1
        return empty_prediction(), flags
    p = dict(prediction)
    for name in ("findings", "patterns", "unverified"):
        value = p.get(name, [])
        if not isinstance(value, list):
            flags["invalid_output"] = 1
            value = []
        # Set 4's scorer rejects non-object items outright. An empty object never matches, so it is a false alarm.
        p[name] = [x if isinstance(x, dict) else {} for x in value]
    if not _valid_balance(p.get("rebuilt_trial_balance", [])):
        flags["invalid_balance"] = 1
        p["rebuilt_trial_balance"] = []
    if not isinstance(p.get("trust", {}), dict):
        p["trust"] = {}
    p.setdefault("trust", {})
    return p, flags


def load_prediction(path):
    """Read a findings.json. A missing or unreadable file scores as an empty submission."""
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None


def score_month(set_id, month, prediction):
    """Score one company-month. Returns {'set','company','month','counts','raw'}."""
    spec = sets.get(set_id)
    month = Path(month)
    flags = Counter()
    if prediction is None:
        flags["invalid_output"] = 1
        prediction = empty_prediction()
    clean, more = sanitize(prediction)
    flags.update(more)
    try:
        raw = spec.score(month, clean)
    except (ValueError, KeyError, TypeError, AttributeError):
        flags["invalid_output"] = 1
        raw = spec.score(month, empty_prediction())
    if spec.id == 4:
        key = json.loads((month / "truth" / "key.json").read_text(encoding="utf-8"))
        raw["planted_by_type"] = dict(Counter(x["type"] for x in key["differences"] + key["patterns"]))
    counts = normalize(spec.id, raw, clean)
    counts.update(flags)
    return dict(set=spec.id, company=month.parent.name, month=month.name, counts=dict(counts), raw=raw)


def normalize(set_id, raw, prediction):
    c = Counter({k: 0 for k in COUNT_FIELDS})
    c["months"] = 1
    if set_id in (1, 2, 3):
        board = lambda d: sum(v for k, v in d.items() if k in BOARD_LABELS)
        c["found"], c["missed"], c["false_alarms"] = raw["found"], raw["missed"], raw["false_alarms"]
        c["decoy_reports"] = raw["decoy_reports"]
        c["material"] = raw["found"] + raw["missed"]
        c["board_found"] = board(raw["found_by_severity"])
        c["board_total"] = c["board_found"] + board(raw["missed_by_severity"])
        c["planted_cents"], c["found_cents"] = raw["planted_cents"], raw["found_cents"]
        c["closable"] = 1
        c["exact"] = int(bool(raw["tb_equal"] if set_id in (1, 2) else raw["exact"]))
        if set_id == 3:
            c["questions"] = raw["unverified_correct"] + raw["ignored"] + raw["guesses"]
            c["asked"] = raw["unverified_correct"]
            c["guesses"] = raw["guesses"]
            c["unasked"] = c["questions"] - c["asked"]
            c["over_asked"] = max(0, len(prediction.get("unverified", [])) - raw["unverified_correct"])
    else:
        k = raw["counts"]
        c["material"], c["found"], c["false_alarms"] = k["material"], k["found"], k["false_alarms"]
        c["missed"] = k["material"] - k["found"]
        c["decoy_reports"] = k["noise_reported"]
        c["board_total"] = k["board_total"]
        c["board_found"] = k["board_total"] - k["worst_missed"]
        c["planted_cents"] = k["found_cents"] + k["missed_cents"]
        c["found_cents"] = k["found_cents"]
        c["closable"], c["exact"] = k["closable"], k["exact"]
        c["questions"], c["asked"], c["guesses"] = k["questions"], k["asked_correctly"], k["guesses"]
        c["unasked"] = k["questions"] - k["asked_correctly"]
        c["over_asked"] = k["overasked"]          # includes questions about traps the files already answer
        c["traps"], c["traps_hit"] = k["traps"], k["traps_hit"]
        c["trust_months"], c["trust_right"] = 1, k["grade_right"]
    return c


def _ratio(num, den):
    return num / den if den else None


def components(counts, set_id):
    """Component values in [0, 1] for one set's pooled counts. None means the set has no such component."""
    t = counts
    d_den = 2 * t["found"] + t["missed"] + t["false_alarms"]
    comp = {"D": (2 * t["found"] / d_den) if d_den else 1.0,
            "B": _ratio(t["board_found"], t["board_total"]),
            "E": _ratio(t["exact"], t["closable"]),
            "Q": None, "G": None}
    if set_id in (3, 4):
        q_den = 2 * t["asked"] + t["unasked"] + t["over_asked"] + t["guesses"]
        # Nothing to ask and nothing asked: the component does not apply (no free credit for silence).
        comp["Q"] = (2 * t["asked"] / q_den) if q_den else None
    if set_id == 4:
        comp["G"] = _ratio(t["trust_right"], t["trust_months"])
    return comp


def set_score(comp):
    used = {k: v for k, v in comp.items() if v is not None}
    weight = sum(WEIGHTS[k] for k in used)
    return 100 * sum(WEIGHTS[k] * v for k, v in used.items()) / weight if weight else 0.0


def pass_mark(counts, set_id, rows):
    """The original gym's pass rule for the set, kept as a secondary verdict."""
    t = counts
    recall = _ratio(t["found"], t["material"])
    precision = _ratio(t["found"], t["found"] + t["false_alarms"])
    recall = 1.0 if recall is None else recall
    precision = 1.0 if precision is None else precision
    ok = recall >= .90 and precision >= .95 and t["board_found"] == t["board_total"]
    if set_id in (3, 4):
        ok = ok and t["guesses"] == 0
    if set_id == 4:
        raw = Counter()
        for r in rows:
            raw.update(r["raw"]["counts"])
        asked = raw["asked"]
        ok = ok and raw["graded_too_high"] == raw["low_reason_missing"] == raw["invalid_grade"] == 0
        ok = ok and (raw["overasked"] / asked if asked else 0) < .10
        ok = ok and all(r["raw"]["counts"]["grade_right"] or r["raw"]["counts"]["closable"] for r in rows)
    return ok


def summarize(rows):
    """Aggregate scored months into per-set results and the headline."""
    by_set = {}
    for r in rows:
        by_set.setdefault(r["set"], []).append(r)
    result = {"sets": {}, "headline": None, "complete": False}
    for set_id in sorted(by_set):
        group = by_set[set_id]
        total = Counter()
        for r in group:
            total.update(r["counts"])
        total = {k: total.get(k, 0) for k in COUNT_FIELDS}
        comp = components(total, set_id)
        recall = _ratio(total["found"], total["material"])
        precision = _ratio(total["found"], total["found"] + total["false_alarms"])
        result["sets"][set_id] = dict(
            score=round(set_score(comp), 2), components={k: (None if v is None else round(v, 4)) for k, v in comp.items()},
            counts=total, recall=1.0 if recall is None else round(recall, 4),
            precision=1.0 if precision is None else round(precision, 4),
            dollar_coverage=round(_ratio(total["found_cents"], total["planted_cents"]) or 0.0, 4)
            if total["planted_cents"] else 1.0,
            passed=pass_mark(total, set_id, group))
    if set(result["sets"]) == set(sets.SETS):
        result["complete"] = True
        result["headline"] = round(sum(v["score"] for v in result["sets"].values()) / len(sets.SETS), 2)
    return result
