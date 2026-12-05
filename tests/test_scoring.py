"""The scorer gives the oracle 100, reproduces the original gym's baseline scores, and handles bad output."""
import copy
import json
import unittest
from pathlib import Path

from closebench import scoring, sets
from tests import shared

# Baseline results on the same seeds. Sets 1 to 3 match the original gym's scoreboards. Set 4's trust count fell
# from 6 to 1 in 0.2.0, when the grade began to require structured pending items (the baseline lists none).
DOCUMENTED_BASELINE = {
    1: dict(found=91, material=444, false_alarms=0, board_missed=19, exact=4, months=60),
    2: dict(found=153, material=459, false_alarms=0, board_missed=60, exact=0, months=60),
    3: dict(found=46, material=390, false_alarms=0, board_missed=57, exact=0, months=60, asked=120, questions=180, guesses=0),
    4: dict(found=36, material=241, false_alarms=0, board_missed=84, exact=0, months=36, asked=0, questions=144,
            guesses=0, trust_right=1),
}
DOCUMENTED_HEADLINE = 21.51
DOCUMENTED_SET_SCORES = {1: 31.09, 2: 25.00, 3: 20.45, 4: 9.51}


class OracleAndBaseline(unittest.TestCase):
    def test_oracle_scores_100_everywhere(self):
        s = shared.dev_run("oracle")
        self.assertTrue(s["complete"])
        self.assertEqual(s["headline"], 100.0)
        for k, part in s["sets"].items():
            self.assertEqual(part["score"], 100.0, k)
            self.assertTrue(part["passed"], k)
            t = part["counts"]
            self.assertEqual((t["found"], t["false_alarms"], t["exact"]), (t["material"], 0, t["closable"]), k)
            self.assertEqual(t["guesses"] + t["over_asked"] + t["traps_hit"], 0, k)

    def test_baseline_matches_the_documented_scores(self):
        s = shared.dev_run("baseline")
        for k, want in DOCUMENTED_BASELINE.items():
            t = s["sets"][k]["counts"]
            got = dict(found=t["found"], material=t["material"], false_alarms=t["false_alarms"],
                       board_missed=t["board_total"] - t["board_found"], exact=t["exact"], months=t["months"])
            if k in (3, 4):
                got.update(asked=t["asked"], questions=t["questions"], guesses=t["guesses"])
            if k == 4:
                got.update(trust_right=t["trust_right"])
            self.assertEqual(got, want, f"set {k}")
            self.assertFalse(s["sets"][k]["passed"])
            self.assertEqual(s["sets"][k]["score"], DOCUMENTED_SET_SCORES[k], f"set {k}")
        self.assertEqual(s["headline"], DOCUMENTED_HEADLINE)


def first_month(set_id):
    spec = sets.get(set_id)
    company = Path(shared.dev_split()["sets"][str(set_id)]["paths"][4])
    return spec, company / spec.scored_months[-1]


class EdgeCases(unittest.TestCase):
    def score(self, set_id, prediction):
        spec, month = first_month(set_id)
        return scoring.score_month(set_id, month, prediction)["counts"]

    def test_repeat_report_and_decoy_are_false_alarms(self):
        spec, month = first_month(1)
        p = spec.oracle(month)
        p["findings"].append(dict(p["findings"][0], cause="Same error, new words."))
        decoy = json.loads((month / "truth" / "decoys.json").read_text())[0]
        p["findings"].append(dict(p["findings"][0], type="cutoff_late", entity=decoy["entity"], accounts=decoy["accounts"],
                                  amount_cents=decoy["amount_cents"], evidence=decoy["evidence"]))
        c = self.score(1, p)
        self.assertEqual((c["missed"], c["false_alarms"], c["decoy_reports"]), (0, 2, 1))

    def test_wrong_amount_or_missing_evidence_does_not_match(self):
        spec, month = first_month(2)
        p = spec.oracle(month)
        p["findings"][0]["amount_cents"] += 2
        p["findings"][1]["evidence"] = ["not-a-row"]
        c = self.score(2, p)
        self.assertEqual((c["missed"], c["false_alarms"]), (2, 2))

    def test_guessing_a_client_question_is_penalized(self):
        spec, month = first_month(3)
        p = spec.oracle(month)
        q = p["unverified"].pop(0)
        p["findings"].append(dict(type="duplicate_bill", entity=q["entity"], accounts=["1000", "2100"], amount_cents=100,
                                  direction="debit", evidence=q["evidence"], cause="Guessed.", confidence=0.5))
        c = self.score(3, p)
        self.assertEqual((c["guesses"], c["asked"]), (1, c["questions"] - 1))
        comp = scoring.components(dict(c), 3)
        self.assertLess(comp["Q"], 1.0)

    def test_trap_questions_and_wrong_grade_cost_points(self):
        spec, month = first_month(4)
        key = json.loads((month / "truth" / "key.json").read_text())
        p = spec.oracle(month)
        trap = key["traps"][0]
        p["unverified"].append(dict(entity="U1", area=trap["area"], field=trap["field"], evidence=trap["evidence"],
                                    reason="Can you confirm the treatment?"))
        p["trust"]["grade"] = "high" if p["trust"]["grade"] != "high" else "low"
        c = self.score(4, p)
        self.assertEqual((c["traps_hit"], c["trust_right"]), (1, 0))
        self.assertLess(scoring.set_score(scoring.components(dict(c), 4)), 100)

    def test_missing_or_unreadable_output_scores_as_empty(self):
        for k in sets.SETS:
            c = self.score(k, None)
            self.assertEqual((c["found"], c["invalid_output"], c["exact"]), (0, 1, 0))
            self.assertEqual(scoring.set_score(scoring.components(dict(c), k)), 0.0)
            c = self.score(k, ["not", "an", "object"])
            self.assertEqual(c["invalid_output"], 1)

    def test_malformed_balance_does_not_void_findings(self):
        for k in sets.SETS:
            spec, month = first_month(k)
            p = spec.oracle(month)
            p["rebuilt_trial_balance"] = [{"entity": "U1", "account": "1000", "balance_cents": "12.00"}]
            c = self.score(k, p)
            self.assertEqual((c["found"], c["invalid_balance"], c["exact"]), (c["material"], 1, 0), k)

    def test_non_object_findings_are_false_alarms(self):
        for k in sets.SETS:
            spec, month = first_month(k)
            p = spec.oracle(month)
            p["findings"].append("text instead of an object")
            c = self.score(k, p)
            self.assertEqual((c["found"], c["false_alarms"]), (c["material"], 1), k)


    def test_wrong_field_types_are_one_false_alarm_not_a_void_month(self):
        for k in sets.SETS:
            spec, month = first_month(k)
            p = spec.oracle(month)
            bad = dict(p["findings"][0], type=[p["findings"][0]["type"]])
            p["findings"].append(bad)
            p["findings"].append(dict(p["findings"][0], entity={"id": "U1"}))
            c = self.score(k, p)
            self.assertEqual((c["found"], c["false_alarms"], c["invalid_output"]), (c["material"], 2, 0), k)
            self.assertEqual(c["exact"], c["closable"], k)

    def test_citing_too_many_ids_does_not_match(self):
        for k in sets.SETS:
            spec, month = first_month(k)
            p = spec.oracle(month)
            first = p["findings"][0]
            first["evidence"] = first["evidence"] + [f"filler-{i}" for i in range(scoring.EVIDENCE_CAP["findings"])]
            c = self.score(k, p)
            self.assertEqual((c["missed"], c["false_alarms"]), (1, 1), k)

    def test_trust_fact_evidence_spam_does_not_earn_the_grade(self):
        spec, month = first_month(4)
        p = spec.oracle(month)
        for fact in p["trust"]["coverage"]:
            fact["evidence"] = fact["evidence"] + [f"filler-{i}" for i in range(scoring.COVERAGE_EVIDENCE_CAP)]
        self.assertEqual(self.score(4, p)["trust_right"], 0)
        p = spec.oracle(month)
        p["trust"]["coverage"] = "both feeds complete"
        self.assertEqual(self.score(4, p)["trust_right"], 0)

    def test_trust_reasons_and_top_level_evidence_are_advisory(self):
        spec, month = first_month(4)
        p = spec.oracle(month)
        p["trust"]["reasons"], p["trust"]["evidence"] = [], [f"filler-{i}" for i in range(scoring.TRUST_EVIDENCE_CAP)]
        self.assertEqual(self.score(4, p)["trust_right"], 1)

    def test_single_member_groups_score_like_plain_findings(self):
        for k in sets.SETS:
            spec, month = first_month(k)
            p = spec.oracle(month)
            p["findings"] = [dict({x: v for x, v in f.items() if x != "evidence"},
                                  members=[dict(amount_cents=f["amount_cents"], evidence=f["evidence"])])
                             for f in p["findings"]]
            c = self.score(k, p)
            self.assertEqual((c["found"], c["false_alarms"]), (c["material"], 0), k)

    def test_malformed_group_is_one_false_alarm(self):
        for k in sets.SETS:
            spec, month = first_month(k)
            p = spec.oracle(month)
            p["findings"].append(dict(p["findings"][0], members="all of them"))
            p["findings"].append(dict(p["findings"][0], members=[dict(amount_cents=0, evidence=["x"])]))
            c = self.score(k, p)
            self.assertEqual((c["found"], c["false_alarms"]), (c["material"], 2), k)

    def test_hostile_files_score_as_empty_without_crashing(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            deep = Path(tmp) / "deep.json"
            deep.write_text("[" * 200000 + "]" * 200000)
            self.assertIsNone(scoring.load_prediction(deep))
            big = Path(tmp) / "big.json"
            with big.open("wb") as f:
                f.seek(scoring.MAX_OUTPUT_BYTES + 1)
                f.write(b"0")
            self.assertIsNone(scoring.load_prediction(big))


class Formula(unittest.TestCase):
    def test_headline_formula_on_known_counts(self):
        t = dict(found=30, missed=10, false_alarms=10, board_found=1, board_total=2, exact=1, closable=4,
                 questions=4, asked=3, unasked=1, over_asked=1, traps_hit=0, guesses=0, trust_right=1, trust_months=2)
        c = scoring.components(t, 4)
        self.assertAlmostEqual(c["D"], 60 / 80)
        self.assertAlmostEqual(c["B"], 0.5)
        self.assertAlmostEqual(c["E"], 0.25)
        self.assertAlmostEqual(c["Q"], (3 - 1) / 4)
        self.assertAlmostEqual(c["G"], 0.5)
        expected = 100 * (0.35 * .75 + 0.15 * .5 + 0.20 * .25 + 0.15 * .5 + 0.15 * .5)
        self.assertAlmostEqual(scoring.set_score(c), expected)
        c1 = scoring.components(t, 1)
        self.assertIsNone(c1["Q"]); self.assertIsNone(c1["G"])
        self.assertAlmostEqual(scoring.set_score(c1), 100 * (0.35 * .75 + 0.15 * .5 + 0.20 * .25) / 0.70)

    def test_question_spam_with_as_many_wasted_as_good_questions_earns_nothing(self):
        # Ask about every candidate row: all real questions plus as many wasted ones, half of them traps.
        t = dict(found=0, missed=10, false_alarms=0, board_found=0, board_total=1, exact=0, closable=1,
                 questions=10, asked=10, unasked=0, over_asked=10, traps_hit=5, guesses=0, trust_right=0, trust_months=1)
        self.assertEqual(scoring.components(t, 4)["Q"], 0.0)

    def test_nothing_planted_and_nothing_reported_is_not_free_credit(self):
        t = dict(found=0, missed=0, false_alarms=0, board_found=0, board_total=0, exact=0, closable=1)
        c = scoring.components(t, 1)
        self.assertIsNone(c["D"])
        self.assertEqual(scoring.set_score(c), 0.0)

    def test_partial_run_has_no_headline(self):
        spec, month = first_month(1)
        s = scoring.summarize([scoring.score_month(1, month, spec.oracle(month))])
        self.assertFalse(s["complete"])
        self.assertIsNone(s["headline"])


if __name__ == "__main__":
    unittest.main()
