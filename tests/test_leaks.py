"""The agent's staged folder and the engine's input never contain the answer key, later months or generator code."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from closebench import agent, harness, scoring, sets, splits
from closebench.sets import PRIVATE_NAMES
from tests import shared

SPY = '''
import argparse, json, os
from pathlib import Path
p = argparse.ArgumentParser(); p.add_argument("--input"); p.add_argument("--month"); p.add_argument("--output")
a = p.parse_args()
seen = sorted(str(f.relative_to(a.input)).replace(os.sep, "/") for f in Path(a.input).rglob("*"))
out = Path(a.output) / a.month; out.mkdir(parents=True, exist_ok=True)
(out / "findings.json").write_text(json.dumps({"findings": [], "unverified": [], "rebuilt_trial_balance": [],
                                              "seen": seen, "set": os.environ.get("CLOSEBENCH_SET")}))
'''


class AgentStaging(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="closebench-leak-"))
        cls.addClassCleanup(shutil.rmtree, cls.tmp, True)
        # A test round with a secret nonce: nothing in the staged folders may reveal it.
        cls.record = splits.materialize("test", cls.tmp / "data", "secret-nonce-7f3a", per_set=3)
        cls.tasks, cls.keys = cls.tmp / "tasks", cls.tmp / "keys"
        cls.manifest = agent.stage_batch(cls.record, cls.tasks, cls.keys)

    def test_leak_check_passes_on_a_fresh_batch(self):
        self.assertEqual(agent.check_leaks(self.tasks, self.keys), [])
        # One month per company by default: 3 companies in each of the 4 sets.
        self.assertEqual(len(self.manifest["tasks"]), 3 * len(sets.SETS))
        companies = [(t["set"], t["company"]) for t in self.manifest["tasks"]]
        self.assertEqual(len(companies), len(set(companies)))

    def test_staged_folders_hold_only_public_files_up_to_the_month(self):
        for t in self.manifest["tasks"]:
            spec, folder = sets.get(t["set"]), self.tasks / t["task_id"]
            self.assertEqual({p.name for p in folder.iterdir()}, {"PROMPT.md", "client", "output", "work"})
            self.assertEqual(list((folder / "output").iterdir()), [])
            self.assertEqual(list((folder / "work").iterdir()), [])
            months = sorted(p.name for p in (folder / "client").iterdir() if p.is_dir() and p.name[:2] == "20")
            self.assertEqual(months, [m for m in spec.months if m <= t["month"]])
            for f in folder.rglob("*"):
                rel = f.relative_to(folder)
                self.assertFalse(any(part.lower() in PRIVATE_NAMES for part in rel.parts), rel)
                self.assertNotIn(f.suffix, {".py", ".pyc"})
                if f.is_file():
                    text = f.read_text(encoding="utf-8", errors="replace")
                    self.assertNotIn("secret-nonce-7f3a", text, rel)
                    self.assertNotIn("truth", rel.as_posix())

    def test_no_answer_key_content_reaches_the_task(self):
        for t in self.manifest["tasks"]:
            company = Path(t["company_path"])
            month = company / t["month"]
            folder = self.tasks / t["task_id"]
            prompt = (folder / "PROMPT.md").read_text(encoding="utf-8")
            self.assertNotIn(str(company), prompt)
            self.assertNotIn(company.name, prompt)
            if t["set"] == 3:
                staged = "".join(f.read_text(encoding="utf-8", errors="replace") for f in folder.rglob("*") if f.is_file())
                for d in json.loads((month / "truth" / "differences.json").read_text()):
                    self.assertNotIn(d["id"], staged)

    def test_keys_live_outside_the_tasks_folder(self):
        self.assertFalse((self.tasks / "manifest.json").exists())
        self.assertTrue((self.keys / "manifest.json").exists())
        with self.assertRaises(ValueError):
            agent.stage_batch(self.record, self.tmp / "nested", self.tmp / "nested" / "keys")
        with self.assertRaises(FileExistsError):
            agent.stage_batch(self.record, self.tasks, self.tmp / "keys2")

    def test_leak_check_catches_planted_leaks(self):
        t = self.manifest["tasks"][0]
        folder = self.tasks / t["task_id"]
        company = Path(t["company_path"])
        planted = []
        truth_file = next(company.rglob("truth/*"))
        dest = folder / "client" / "notes" / "answers.json"
        dest.parent.mkdir(parents=True)
        shutil.copyfile(truth_file, dest)
        planted.append(dest.parent)
        future = folder / "client" / "2099-01"
        future.mkdir()
        (future / "x.csv").write_text("a\n")
        planted.append(future)
        code = folder / "client" / "generate.py"
        code.write_text("print(1)\n")
        planted.append(code)
        try:
            problems = "\n".join(agent.check_leaks(self.tasks, self.keys))
            self.assertIn("not an exact copy", problems)
            self.assertIn("2099-01", problems)
            self.assertIn("code file", problems)
        finally:
            for p in planted:
                shutil.rmtree(p) if p.is_dir() else p.unlink()
        self.assertEqual(agent.check_leaks(self.tasks, self.keys), [])

    def test_two_months_of_one_company_are_flagged_unless_sandboxed(self):
        tasks, keys = self.tmp / "all-tasks", self.tmp / "all-keys"
        manifest = agent.stage_batch(self.record, tasks, keys, allow_same_company=True)
        self.assertEqual(len(manifest["tasks"]), sum(3 * len(s.scored_months) for s in sets.SETS.values()))
        self.assertEqual(agent.check_leaks(tasks, keys), [])
        record = json.loads((keys / "manifest.json").read_text(encoding="utf-8"))
        record["same_company_allowed"] = False
        (keys / "manifest.json").write_text(json.dumps(record), encoding="utf-8")
        self.assertIn("months of one company", " ".join(agent.check_leaks(tasks, keys)))

    def test_linked_or_hostile_outputs_are_not_scored_or_copied(self):
        tasks, keys, results = self.tmp / "ln-tasks", self.tmp / "ln-keys", self.tmp / "ln-results"
        manifest = agent.stage_batch(self.record, tasks, keys)
        first, second = manifest["tasks"][0], manifest["tasks"][1]
        out = tasks / first["task_id"] / "output" / "findings.json"
        try:
            os.symlink(keys / "manifest.json", out)
        except (OSError, NotImplementedError):
            self.skipTest("this account cannot create symbolic links")
        (tasks / second["task_id"] / "output" / "findings.json").write_text("[" * 200000 + "]" * 200000)
        agent.score_batch(tasks, keys, results, "hostile")
        self.assertFalse((results / "hostile" / "outputs").exists())
        per_task = json.loads((results / "hostile" / "tasks.json").read_text(encoding="utf-8"))
        self.assertEqual([t["invalid_output"] for t in per_task[:2]], [1, 1])

    def test_copy_public_refuses_evaluator_files(self):
        company = Path(self.manifest["tasks"][0]["company_path"])
        month = next(m for m in sorted(company.iterdir()) if (m / "truth").exists())
        with self.assertRaises(ValueError):
            harness.copy_public(month, self.tmp / "refused")

    def test_oracle_answers_in_the_task_folders_score_100(self):
        tasks, keys = self.tmp / "rt-tasks", self.tmp / "rt-keys"
        agent.stage_batch(self.record, tasks, keys)
        agent.fill_with_oracle(tasks, keys)
        s = agent.score_batch(tasks, keys, self.tmp / "rt-results", "oracle")
        self.assertEqual(s["headline"], 100.0)
        empty = agent.score_batch(self.tasks, self.keys, self.tmp / "rt-results", "nothing")
        self.assertEqual(empty["headline"], 0.0)


class EngineStaging(unittest.TestCase):
    def test_engine_sees_only_public_files_up_to_each_month(self):
        record = shared.dev_split()
        with tempfile.TemporaryDirectory() as tmp:
            spy = Path(tmp) / "spy.py"
            spy.write_text(SPY, encoding="utf-8")
            for k in sets.SETS:
                spec = sets.get(k)
                company = Path(record["sets"][str(k)]["paths"][0])
                for month, prediction, error in harness.run_engine_on_company(spec, company, spy):
                    self.assertEqual(error, "")
                    self.assertEqual(prediction["set"], str(k))
                    for path in prediction["seen"]:
                        parts = path.split("/")
                        self.assertFalse(any(p.lower() in PRIVATE_NAMES or p == ".complete" for p in parts), path)
                        if parts[0][:2] == "20":
                            self.assertLessEqual(parts[0], month, path)
                        else:
                            self.assertIn(parts[0], spec.public_root, path)
                    self.assertTrue(any(p.startswith(month + "/exports/") for p in prediction["seen"]))


if __name__ == "__main__":
    unittest.main()
