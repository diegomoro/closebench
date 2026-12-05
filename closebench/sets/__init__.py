"""Registry of the four CloseBench sets.

Each set has its own generator and scorer, ported unchanged in substance from the original gym.
The registry gives the harness one shape for all of them: how to generate a company, which
months are scored, which files are public, how the answer-key oracle answers, and how to score.
"""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

# File and folder names that only the evaluator may see. Staging refuses to copy any of them.
PRIVATE_NAMES = frozenset({
    "truth", "key.json", "differences.json", "decoys.json", "open_questions.json",
    "correct_journal.csv", "manifest.json", "split.json", "_keys",
})


@dataclass(frozen=True)
class SetSpec:
    id: int
    slug: str
    title: str
    summary: str
    months: tuple
    scored_months: tuple
    public_root: tuple            # files or folders at the company root that the client hands over
    dev_plan: tuple               # (seed, difficulty) pairs of the public dev split
    prefix: str                   # company folder prefix
    generate: Callable = field(repr=False)
    score: Callable = field(repr=False)
    oracle: Callable = field(repr=False)

    def company_dir(self, parent, seed, difficulty):
        return Path(parent) / f"{self.prefix}-{seed}-d{difficulty}"


def _s1_generate(seed, difficulty, parent, salt=None):
    from .s1.generate import generate
    return generate(seed, difficulty, parent, salt)


def _s1_score(month, prediction):
    from .s1.score import score
    return score(month, prediction)


def _s2_generate(seed, difficulty, parent, salt=None):
    from .s2.generate import generate
    return generate(seed, difficulty, parent, salt)


def _s2_score(month, prediction):
    from .s2.score import score
    return score(month, prediction)


def _s3_generate(seed, difficulty, parent, salt=None):
    from .s3.generate import generate
    return generate(seed, difficulty, parent, salt)


def _s3_score(month, prediction):
    from .s3.score import score
    return score(month, prediction)


def _s4_generate(seed, difficulty, parent, salt=None):
    from .s4.generate import generate
    return generate(seed, difficulty, parent, salt)


def _s4_score(month, prediction):
    from .s4.score import score
    return score(month, prediction)


def _read(path):
    import json
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def _oracle_basic(month):
    """Sets 1 and 2: every planted difference plus the correct trial balance."""
    keep = ("type", "entity", "accounts", "amount_cents", "direction", "evidence", "cause")
    truth = Path(month) / "truth"
    return dict(findings=[dict({k: f[k] for k in keep}, confidence=1.0) for f in _read(truth / "differences.json")],
                unverified=[], rebuilt_trial_balance=_read(truth / "trial_balance.json"))


def _oracle_s3(month):
    keep = ("type", "entity", "accounts", "amount_cents", "direction", "evidence", "cause")
    truth = Path(month) / "truth"
    return dict(findings=[dict({k: t[k] for k in keep}, confidence=1) for t in _read(truth / "differences.json")],
                unverified=[dict(entity=q["entity"], area=q["area"], field=q["field"], reason=q["question"],
                                 evidence=q["evidence"])
                            for q in _read(truth / "open_questions.json")],
                rebuilt_trial_balance=_read(truth / "trial_balance.json"))


def _oracle_s4(month):
    key = _read(Path(month) / "truth" / "key.json")
    keep = ("entity", "type", "accounts", "direction", "amount_cents", "evidence", "status", "cause")

    from .s4.common import CONTRACT_TYPES

    def report(item):
        extra = {"affected": item["evidence"][0]} if item["type"] in CONTRACT_TYPES else {}
        return dict({k: item[k] for k in keep}, confidence=1.0, **extra)
    trust = key["trust"]
    return dict(findings=[report(x) for x in key["differences"]], patterns=[report(x) for x in key["patterns"]],
                unverified=[{k: q[k] for k in ("entity", "area", "field", "reason", "evidence")} for q in key["open_questions"]],
                trust={k: trust[k] for k in ("grade", "coverage", "pending", "reasons", "evidence")},
                rebuilt_trial_balance=key["trial_balance"] if trust["closable"] else [])


def _level(seed):
    return 1 + (seed - 1) % 5


SETS = {
    1: SetSpec(
        id=1, slug="subscriptions", title="Set 1: subscription startup",
        summary="One subscription business model. Bank, card, processor payouts and reserve, billing, payables, "
                "payroll; harder companies add affiliates, EUR cash and token wallets. 21 error types plus timing decoys.",
        months=("2032-04", "2032-05", "2032-06"), scored_months=("2032-04", "2032-05", "2032-06"),
        public_root=("profile.json",), dev_plan=tuple((s, _level(s)) for s in range(1, 21)), prefix="sim",
        generate=_s1_generate, score=_s1_score, oracle=_oracle_basic),
    2: SetSpec(
        id=2, slug="business-models", title="Set 2: five other business models",
        summary="A marketplace, prepaid usage credits, time-and-materials services, hardware with inventory and a "
                "stablecoin treasury, each in its own native export formats. 19 error types plus decoys.",
        months=("2034-04", "2034-05", "2034-06"), scored_months=("2034-04", "2034-05", "2034-06"),
        public_root=("profile.json",),
        dev_plan=tuple((s, 1 + (s - 1 + (s - 1) // 5) % 5) for s in range(1, 21)), prefix="case",
        generate=_s2_generate, score=_s2_score, oracle=_oracle_basic),
    3: SetSpec(
        id=3, slug="multi-entity", title="Set 3: parent with a euro subsidiary",
        summary="Six business models, each a USD parent consolidating a EUR subsidiary, with onboarding notes. "
                "Adds questions only the client can answer: guessing them is penalized. 16 error types.",
        months=("2036-07", "2036-08", "2036-09"), scored_months=("2036-07", "2036-08", "2036-09"),
        public_root=("profile.json", "onboarding.md"), dev_plan=tuple((s, _level(s)) for s in range(1, 21)),
        prefix="field", generate=_s3_generate, score=_s3_score, oracle=_oracle_s3),
    4: SetSpec(
        id=4, slug="red-team", title="Set 4: red-team engagement",
        summary="Six engagements with no clean client note: a departing bookkeeper's handover, records that disagree, "
                "a materiality threshold, recurring small differences to group, trap questions the files already "
                "answer, control exceptions, and months that cannot be closed. 16 finding types.",
        months=tuple(f"2038-{n:02}" for n in range(1, 6)), scored_months=("2038-03", "2038-04", "2038-05"),
        public_root=("profile.json", "handover"), dev_plan=tuple((s, _level(s)) for s in range(1, 13)), prefix="book",
        generate=_s4_generate, score=_s4_score, oracle=_oracle_s4),
}


def get(set_id):
    try:
        return SETS[int(set_id)]
    except (KeyError, ValueError):
        raise ValueError(f"Unknown set {set_id!r}. Use 1, 2, 3 or 4.") from None
