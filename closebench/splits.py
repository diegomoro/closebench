"""Dev and test splits.

dev      The public development split. Exactly the seeds and difficulties of the original gym runs:
         seeds 1-20 for sets 1-3 and seeds 1-12 for set 4. Anyone can generate it and read its answer key.

test     The official split. Seeds come from a reserved range (1000-9999) that dev never uses, and every
         company's random stream is salted with a nonce. The nonce is chosen and published only when an
         evaluation round opens, so nobody can generate, inspect or memorize the test companies in advance.
         Given the nonce, anyone can regenerate the round and check the published scores.

preview  The test recipe with the fixed nonce "public-preview". It shows what a test round looks like.
         It is public, so scores on it are not official.
"""
import hashlib
import json
from pathlib import Path

from . import sets

TEST_SEED_RANGE = (1000, 9999)
PREVIEW_NONCE = "public-preview"
DEFAULT_TEST_PER_SET = {1: 20, 2: 20, 3: 20, 4: 12}


def _draw(nonce, set_id, per_set):
    lo, hi = TEST_SEED_RANGE
    chosen, i = [], 0
    while len(chosen) < per_set:
        digest = hashlib.sha256(f"closebench-test|{nonce}|set{set_id}|{i}".encode()).digest()
        seed = lo + int.from_bytes(digest[:8], "big") % (hi - lo + 1)
        if seed not in {s for s, _ in chosen}:
            chosen.append((seed, 1 + len(chosen) % 5))
        i += 1
    return chosen


def plan(name, nonce=None, per_set=None, set_ids=None):
    """Return {set_id: {'salt': str|None, 'companies': [(seed, difficulty), ...]}}."""
    set_ids = sorted(set_ids or sets.SETS)
    if name == "dev":
        if nonce:
            raise ValueError("The dev split has no nonce.")
        out = {}
        for k in set_ids:
            pairs = list(sets.get(k).dev_plan)
            out[k] = dict(salt=None, companies=pairs[:per_set] if per_set else pairs)
        return out
    if name in ("test", "preview"):
        if name == "preview":
            nonce = PREVIEW_NONCE
        if not nonce or not str(nonce).strip():
            raise ValueError("The test split needs the round's published --nonce.")
        nonce = str(nonce).strip()
        return {k: dict(salt=nonce, companies=_draw(nonce, k, per_set or DEFAULT_TEST_PER_SET[k])) for k in set_ids}
    raise ValueError(f"Unknown split {name!r}. Use dev, test or preview.")


def materialize(name, data_dir, nonce=None, per_set=None, set_ids=None, quiet=True):
    """Generate every company of a split under data_dir/<split>[-<nonce>]/set<k>/ and return the plan.

    Existing complete companies are reused. A split.json file records what was generated. It contains
    the nonce, so it belongs with the evaluator, never in an agent's staged folder.
    """
    layout = plan(name, nonce, per_set, set_ids)
    tag = name if name == "dev" else f"{name}-{_slug(layout[next(iter(layout))]['salt'])}"
    root = (Path(data_dir) / tag).resolve()
    companies = {}
    for k, part in layout.items():
        spec = sets.get(k)
        folder = root / f"set{k}"
        folder.mkdir(parents=True, exist_ok=True)
        companies[k] = []
        for seed, difficulty in part["companies"]:
            target = spec.company_dir(folder, seed, difficulty)
            marker = target / ".complete"
            if not marker.exists():
                if target.exists():
                    import shutil
                    shutil.rmtree(target)
                spec.generate(seed, difficulty, folder, part["salt"])
                marker.write_text("ok\n", encoding="utf-8")
            if not quiet:
                print(f"set {k}: {target.name}")
            companies[k].append(str(target))
    record = dict(split=name, salt=layout[next(iter(layout))]["salt"], root=str(root),
                  sets={str(k): dict(salt=v["salt"], companies=[list(p) for p in v["companies"]], paths=companies[k])
                        for k, v in layout.items()})
    (root / "split.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return record


def _slug(text):
    keep = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in str(text))
    return (keep[:40] or "nonce") + "-" + hashlib.sha256(str(text).encode()).hexdigest()[:8]
