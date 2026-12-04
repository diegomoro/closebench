"""Set 2 scoring: the set 1 matcher with this set's additional finding types registered."""
from ..s1 import score as original
from .accounting import DESCRIPTIONS

FAMILIES = dict(original.FAMILIES)
for kind in DESCRIPTIONS:
    FAMILIES.setdefault(kind, kind)

def score(month, prediction):
    return original.score(month, prediction, families=FAMILIES)

total, verdict = original.total, original.verdict
