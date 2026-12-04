"""The command line works end to end."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def cli(*args, cwd=None):
    return subprocess.run([sys.executable, "-B", "-m", "closebench", *args], cwd=cwd or ROOT,
                          capture_output=True, text=True, timeout=600)


class CommandLine(unittest.TestCase):
    def test_help(self):
        done = cli("--help")
        self.assertEqual(done.returncode, 0, done.stderr)
        for word in ("generate", "split", "run", "bench", "score", "agent"):
            self.assertIn(word, done.stdout)

    def test_generate_score_and_prompt(self):
        with tempfile.TemporaryDirectory() as tmp:
            done = cli("generate", "--set", "3", "--seed", "7", "--difficulty", "1", "--out", tmp)
            self.assertEqual(done.returncode, 0, done.stderr)
            company = Path(done.stdout.strip())
            self.assertTrue((company / "onboarding.md").exists())
            empty = Path(tmp) / "empty.json"
            empty.write_text('{"findings": []}')
            done = cli("score", "--set", "3", "--month", str(company / "2036-08"), "--findings", str(empty))
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn('"found": 0', done.stdout)
            done = cli("agent", "prompt", "--set", "4", "--data", str(Path(tmp) / "data"))
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn("output/findings.json", done.stdout)
            self.assertIn("trust", done.stdout)

    def test_engine_track_baseline_on_one_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            done = cli("run", "--engine", "baseline", "--sets", "1", "--per-set", "2", "--data", str(Path(tmp) / "d"),
                       "--results", str(Path(tmp) / "r"))
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn("Partial run", done.stdout)
            self.assertTrue((Path(tmp) / "r" / "baseline" / "SCOREBOARD.md").exists())


if __name__ == "__main__":
    unittest.main()
