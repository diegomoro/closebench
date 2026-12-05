"""Unified scoring: run a set's own scorer, then map its counts onto CloseBench's shared components.

Headline (0 to 100), per set, from counts pooled over every scored month of that set:

    D  detection     = 2*found / (2*found + missed + false_alarms)          (F1 of recall and precision)
    B  board         = board-level items found / board-level items planted
    E  exact close   = closable months with an exact rebuilt trial balance / closable months
    Q  questions     = max(0, asked - over_asked - traps_hit - guesses) / questions   (sets 3 and 4)
                       (net well-aimed questions; a question about a trap costs twice, since it is also over-asked)
    G  trust grade   = months graded at the right trust level with the right reason / months  (set 4)

    set score = 100 * sum(w_i * c_i) / sum(w_i) over the components the set has,
                with weights D 0.35, B 0.15, E 0.20, Q 0.15, G 0.15

    CloseBench score = mean of the four set scores (a run that skips a set has no headline).
"""
import json
import stat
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


MAX_OUTPUT_BYTES = 20_000_000
# Most evidence IDs one item may cite. The largest answer-key item cites 7 IDs (set 4 patterns: up to 29, one
# pair per member transaction). An item over its cap is treated as malformed: it can only be a false alarm.
EVIDENCE_CAP = {"findings": 12, "unverified": 12, "patterns": 40}
TRUST_EVIDENCE_CAP = 16          # the largest answer-key trust block cites 12 IDs (advisory since 0.2.0)
TRUST_REASON_CHARS = 1000
TRUST_FACT_CAP = 40              # most coverage or pending entries one trust block may state
COVERAGE_EVIDENCE_CAP = 4        # most IDs one coverage fact may cite
GROUP_MEMBER_CAP = 40            # most members one grouped finding may list
TEXT_FIELDS = ("type", "entity", "direction", "status", "area", "field", "affected")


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


def _item_ok(x, cap):
    if not isinstance(x, dict):
        return False
    if any(k in x and not isinstance(x[k], str) for k in TEXT_FIELDS):
        return False
    if "accounts" in x and not (isinstance(x["accounts"], list) and all(isinstance(a, str) for a in x["accounts"])):
        return False
    evidence = x.get("evidence", [])
    return isinstance(evidence, list) and len(evidence) <= cap and all(isinstance(e, str) for e in evidence)


def _expand_groups(items):
    """Split each grouped finding into one finding per member.

    A grouped finding is a normal finding plus `members`, a list of {"amount_cents", "evidence"} objects, one per
    source item. It is lossless only when every member states a positive integer amount and the members add up to
    the group's `amount_cents`. A lossless group scores exactly like its members reported one by one. Anything else
    (bad structure, a member without a positive integer amount, members that do not add up) becomes an empty
    object: one false alarm. Once the amounts add up, each member is checked on its own by `sanitize`: a member
    with malformed evidence becomes one false alarm and the other members still score.
    """
    out = []
    for x in items:
        if not (isinstance(x, dict) and "members" in x):
            out.append(x)
            continue
        members = x["members"]
        ok = (isinstance(members, list) and 0 < len(members) <= GROUP_MEMBER_CAP
              and all(isinstance(m, dict) and type(m.get("amount_cents")) is int and m["amount_cents"] > 0
                      for m in members)
              and type(x.get("amount_cents")) is int and sum(m["amount_cents"] for m in members) == x["amount_cents"])
        if not ok:
            out.append({})
            continue
        base = {k: v for k, v in x.items() if k not in ("members", "amount_cents", "evidence")}
        out.extend(dict(base, amount_cents=m["amount_cents"], evidence=m.get("evidence", [])) for m in members)
    return out


def _facts(value, keys):
    """A trust fact list: objects whose listed keys are text (or null).

    A missing or malformed list becomes None, which the set 4 scorer counts as wrong. It is never turned into an
    empty list, because an empty pending list is itself a claim (nothing is pending).
    """
    if not (isinstance(value, list) and len(value) <= TRUST_FACT_CAP):
        return None
    clean = []
    for x in value:
        if not isinstance(x, dict) or any(k in x and x[k] is not None and not isinstance(x[k], str) for k in keys):
            return None
        evidence = x.get("evidence", [])
        if not (isinstance(evidence, list) and len(evidence) <= COVERAGE_EVIDENCE_CAP
                and all(isinstance(e, str) for e in evidence)):
            x = dict(x, evidence=[])
        clean.append(x)
    return clean


def _clean_trust(trust):
    if not isinstance(trust, dict):
        return {}
    t = dict(trust)
    t["coverage"] = _facts(t.get("coverage"), ("account", "required_through", "covered_through"))
    t["pending"] = _facts(t.get("pending"), ("item", "status"))
    evidence = t.get("evidence", [])
    if not (isinstance(evidence, list) and len(evidence) <= TRUST_EVIDENCE_CAP and all(isinstance(e, str) for e in evidence)):
        t["evidence"] = []
    reasons = t.get("reasons", [])
    if not (isinstance(reasons, list) and all(isinstance(r, str) for r in reasons)
            and sum(map(len, reasons)) <= TRUST_REASON_CHARS):
        t["reasons"] = []
    return t


def sanitize(prediction):
    """Fill missing sections and blank a malformed balance so one bad section cannot void the month.

    Returns (clean_prediction, flags). A malformed item (wrong field types, or more evidence IDs than the cap)
    becomes an empty object, which every set scorer counts as one false alarm, as the original gym did.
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
        if name == "findings":
            value = _expand_groups(value)
        # Set 4's scorer rejects non-object items outright. An empty object never matches, so it is a false alarm.
        p[name] = [x if _item_ok(x, EVIDENCE_CAP[name]) else {} for x in value]
    if not _valid_balance(p.get("rebuilt_trial_balance", [])):
        flags["invalid_balance"] = 1
        p["rebuilt_trial_balance"] = []
    p["trust"] = _clean_trust(p.get("trust", {}))
    return p, flags


def _plain(path):
    """True for an ordinary file or folder: not a symlink, junction or other reparse point."""
    try:
        st = Path(path).lstat()
    except OSError:
        return False
    reparse = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    return not stat.S_ISLNK(st.st_mode) and not getattr(st, "st_file_attributes", 0) & reparse


def load_prediction(path):
    """Read a findings.json. A missing, linked, oversized or unreadable file scores as an empty submission."""
    path = Path(path)
    try:
        if not (_plain(path) and _plain(path.parent) and path.is_file()) or path.stat().st_size > MAX_OUTPUT_BYTES:
            return None
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError, MemoryError):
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
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        flags["invalid_output"] = 1
        clean = empty_prediction()
        raw = spec.score(month, clean)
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
            # A repeated question about an item already with the client (exports/open_items.csv) is neutral.
            c["over_asked"] = max(0, len(prediction.get("unverified", [])) - raw["unverified_correct"]
                                  - raw.get("carried_forward", 0))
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
    comp = {"D": (2 * t["found"] / d_den) if d_den else None,
            "B": _ratio(t["board_found"], t["board_total"]),
            "E": _ratio(t["exact"], t["closable"]),
            "Q": None, "G": None}
    if set_id in (3, 4):
        # Net well-aimed questions. Wasted questions, trap questions (counted twice) and guesses each cancel one.
        # A set with nothing to ask has no Q component (no free credit for silence).
        net = t["asked"] - t["over_asked"] - t["traps_hit"] - t["guesses"]
        comp["Q"] = max(0, net) / t["questions"] if t["questions"] else None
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
        ok = ok and raw["graded_too_high"] == raw["low_coverage_wrong"] == raw["invalid_grade"] == 0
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
