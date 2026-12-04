"""Generators are deterministic by seed, the dev split is unchanged, and salted test seeds generate cleanly."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from closebench import sets, splits
from tests import shared

HERE = Path(__file__).resolve().parent


def snapshot(root):
    return {f.relative_to(root).as_posix(): f.read_bytes() for f in Path(root).rglob("*")
            if f.is_file() and f.name != ".complete"}


def fingerprint(company):
    h = hashlib.sha256()
    for f in sorted(p for p in Path(company).rglob("*") if p.is_file() and p.name != ".complete"):
        h.update(f.relative_to(company).as_posix().encode()); h.update(b"\0"); h.update(f.read_bytes()); h.update(b"\0")
    return h.hexdigest()


class Determinism(unittest.TestCase):
    def test_same_seed_same_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            for k, spec in sets.SETS.items():
                for seed, d in (spec.dev_plan[0], spec.dev_plan[2]):
                    a = spec.generate(seed, d, Path(tmp) / "a" / f"s{k}")
                    b = spec.generate(seed, d, Path(tmp) / "b" / f"s{k}")
                    self.assertEqual(snapshot(a), snapshot(b), f"set {k} seed {seed}")

    def test_salt_changes_company_and_is_itself_deterministic(self):
        with tempfile.TemporaryDirectory() as tmp:
            for k, spec in sets.SETS.items():
                plain = spec.generate(1500, 2, Path(tmp) / "plain" / f"s{k}")
                one = spec.generate(1500, 2, Path(tmp) / "one" / f"s{k}", "round-x")
                two = spec.generate(1500, 2, Path(tmp) / "two" / f"s{k}", "round-x")
                other = spec.generate(1500, 2, Path(tmp) / "other" / f"s{k}", "round-y")
                self.assertEqual(snapshot(one), snapshot(two), f"set {k}")
                self.assertNotEqual(snapshot(plain), snapshot(one), f"set {k}")
                self.assertNotEqual(snapshot(one), snapshot(other), f"set {k}")

    def test_salted_set4_key_does_not_follow_from_the_seed(self):
        """Two test rounds that happen to draw the same seed must not share an answer key."""
        spec = sets.get(4)
        with tempfile.TemporaryDirectory() as tmp:
            keys = {}
            for salt in ("round-x", "round-y"):
                company = spec.generate(1500, 2, Path(tmp) / salt, salt)
                items = []
                for m in spec.scored_months:
                    key = json.loads((company / m / "truth" / "key.json").read_text(encoding="utf-8"))
                    items += [(m, x["type"], x["amount_cents"]) for b in ("differences", "patterns") for x in key[b]]
                keys[salt] = set(items)
                for f in company.rglob("*"):
                    if f.is_file() and "truth" not in f.parts:
                        self.assertNotIn("1500-", f.read_text(encoding="utf-8"), f)
            shared_items = keys["round-x"] & keys["round-y"]
            # A few items have fixed economics in every company (dev ones too). The rest must move with the salt.
            self.assertLess(len(shared_items), 0.25 * min(map(len, keys.values())), shared_items)

    def test_salted_profiles_do_not_show_the_seed(self):
        with tempfile.TemporaryDirectory() as tmp:
            for k in (1, 2):
                company = sets.get(k).generate(4321, 3, Path(tmp) / f"s{k}", "round-x")
                self.assertNotIn("4321", (company / "profile.json").read_text(encoding="utf-8"))

    def test_json_line_endings_are_lf(self):
        for k, path in shared.dev_split()["sets"].items():
            company = Path(path["paths"][0])
            for f in company.rglob("*.json"):
                self.assertNotIn(b"\r\n", f.read_bytes(), f)


class DevSplitUnchanged(unittest.TestCase):
    def test_dev_split_matches_recorded_fingerprints(self):
        expected = json.loads((HERE / "dev_fingerprints.json").read_text(encoding="utf-8"))
        record = shared.dev_split()
        seen = {}
        for k, part in record["sets"].items():
            for path in part["paths"]:
                seen[f"set{k}/{Path(path).name}"] = fingerprint(path)
        self.assertEqual(seen, expected)

    def test_dev_plan_is_the_original_gym_plan(self):
        self.assertEqual(sets.get(1).dev_plan, tuple((s, (s - 1) % 5 + 1) for s in range(1, 21)))
        self.assertEqual(sets.get(2).dev_plan, tuple((s, 1 + (s - 1 + (s - 1) // 5) % 5) for s in range(1, 21)))
        self.assertEqual(sets.get(3).dev_plan, tuple((s, 1 + (s - 1) % 5) for s in range(1, 21)))
        self.assertEqual(sets.get(4).dev_plan, tuple((s, 1 + (s - 1) % 5) for s in range(1, 13)))


class TestSplit(unittest.TestCase):
    def test_test_seeds_are_reserved_and_nonce_dependent(self):
        a, b = splits.plan("test", "round-a"), splits.plan("test", "round-b")
        dev_seeds = {s for k in sets.SETS for s, _ in sets.get(k).dev_plan}
        for k in sets.SETS:
            seeds = [s for s, _ in a[k]["companies"]]
            self.assertEqual(len(seeds), len(set(seeds)))
            self.assertTrue(all(1000 <= s <= 9999 for s in seeds))
            self.assertFalse(dev_seeds & set(seeds))
            self.assertEqual(a[k]["salt"], "round-a")
            self.assertNotEqual(a[k]["companies"], b[k]["companies"])
        self.assertEqual(splits.plan("test", "round-a"), a)
        with self.assertRaises(ValueError):
            splits.plan("test")
        self.assertEqual(splits.plan("preview")[1]["salt"], splits.PREVIEW_NONCE)

    def test_salted_test_companies_generate_and_the_oracle_scores_100(self):
        from closebench import scoring
        with tempfile.TemporaryDirectory() as tmp:
            for nonce in ("round-a", "round-b"):
                record = splits.materialize("test", tmp, nonce, per_set=5)
                for k, part in record["sets"].items():
                    spec = sets.get(k)
                    rows = [scoring.score_month(int(k), Path(c) / m, spec.oracle(Path(c) / m))
                            for c in part["paths"] for m in spec.scored_months]
                    self.assertEqual(scoring.summarize(rows)["sets"][int(k)]["score"], 100.0, (nonce, k))


if __name__ == "__main__":
    unittest.main()
