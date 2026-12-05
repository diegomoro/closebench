"""Regression cases from the 0.1.0 answer-key review (docs/ANSWER_KEY_REVIEW.md), fixed in 0.2.0.

Each test rebuilds one observed false positive or false negative on the public dev split and checks the 0.2.0
behaviour. Company-month names are stable across stagings; see the review's tables.
"""
import copy
import csv
import json
import unittest
from pathlib import Path

from closebench import scoring, sets
from tests import shared


def month(set_id, company, name):
    for path in shared.dev_split()["sets"][str(set_id)]["paths"]:
        if Path(path).name == company:
            return Path(path) / name
    raise KeyError(company)


def key4(m):
    return json.loads((m / "truth" / "key.json").read_text(encoding="utf-8"))


def diffs3(m):
    return json.loads((m / "truth" / "differences.json").read_text(encoding="utf-8"))


def score(set_id, m, prediction):
    return scoring.score_month(set_id, m, prediction)


def counts(set_id, m, prediction):
    return score(set_id, m, prediction)["counts"]


def oracle(set_id, m):
    return sets.get(set_id).oracle(m)


def without(findings, ids):
    return [f for f in findings if not set(f.get("evidence", [])) & set(ids)]


class UnitOfFinding(unittest.TestCase):
    """Blocking 1: the unit of a finding is stated per type, and a lossless group with member amounts is accepted."""

    def setUp(self):
        self.m = month(3, "field-9-d4", "2036-09")
        self.loans = [t for t in diffs3(self.m) if t["type"] == "bad_loan_at_face"]
        self.assertEqual(sorted(t["amount_cents"] for t in self.loans), [120300, 122600])

    def combined(self, **extra):
        p = oracle(3, self.m)
        p["findings"] = without(p["findings"], [e for t in self.loans for e in t["evidence"]])
        p["findings"].append(dict(type="bad_loan_at_face", entity="U1", accounts=["1120", "5100"], amount_cents=242900,
                                  direction="credit", evidence=[t["evidence"][0] for t in self.loans],
                                  cause="Two final charge-offs left principal on the loan book.", confidence=0.9,
                                  **extra))
        return p

    def test_one_combined_entry_without_member_amounts_is_not_the_unit(self):
        c = counts(3, self.m, self.combined())
        self.assertEqual((c["missed"], c["false_alarms"]), (2, 1))

    def test_lossless_group_scores_like_its_members(self):
        members = [dict(amount_cents=t["amount_cents"], evidence=t["evidence"]) for t in self.loans]
        c = counts(3, self.m, self.combined(members=members))
        self.assertEqual((c["found"], c["missed"], c["false_alarms"]), (c["material"], 0, 0))

    def test_group_whose_members_do_not_add_up_is_one_false_alarm(self):
        members = [dict(amount_cents=t["amount_cents"], evidence=t["evidence"]) for t in self.loans]
        members[0] = dict(members[0], amount_cents=members[0]["amount_cents"] - 100)
        c = counts(3, self.m, self.combined(members=members))
        self.assertEqual((c["missed"], c["false_alarms"]), (2, 1))

    def test_gift_load_and_points_pairs_grouped_with_member_amounts(self):
        # The r1 practice output combined two gift loads and two points allocations. With members it scores in full.
        m = month(3, "field-4-d4", "2036-07")
        p = oracle(3, m)
        for kind, accounts in (("gift_card_revenue", ["2120", "4000"]), ("loyalty_revenue", ["2130", "4000"])):
            items = [t for t in diffs3(m) if t["type"] == kind]
            self.assertEqual(len(items), 2)
            p["findings"] = without(p["findings"], [e for t in items for e in t["evidence"]])
            p["findings"].append(dict(type=kind, entity="U1", accounts=accounts, direction="credit",
                                      amount_cents=sum(t["amount_cents"] for t in items), cause="Grouped.", confidence=1,
                                      members=[dict(amount_cents=t["amount_cents"], evidence=t["evidence"]) for t in items]))
        c = counts(3, m, p)
        self.assertEqual((c["found"], c["false_alarms"]), (c["material"], 0))

    def test_set3_instructions_state_the_unit_and_the_group_format(self):
        notes = (month(3, "field-9-d4", "2036-09").parent / "onboarding.md").read_text(encoding="utf-8")
        self.assertIn("One finding per", notes)
        self.assertIn("servicing line", notes)
        output_spec = (Path(scoring.__file__).parent / "specs" / "output.md").read_text(encoding="utf-8")
        self.assertIn('"members"', output_spec)

    def test_set4_offsetting_swaps_are_reported_one_by_one(self):
        m = month(4, "book-12-d2", "2038-04")
        letter = (m.parent / "handover" / "engagement.md").read_text(encoding="utf-8")
        self.assertIn("even when another difference offsets it", letter)
        swaps = [x for x in key4(m)["differences"] if x["type"] == "cost_class"]
        self.assertEqual(sorted(x["direction"] for x in swaps), ["credit", "debit"])
        self.assertEqual({x["amount_cents"] for x in swaps}, {76452})
        p = oracle(4, m)
        self.assertEqual(counts(4, m, p)["found"], len(key4(m)["differences"]) + len(key4(m)["patterns"]))
        p["findings"] = [f for f in p["findings"] if f["type"] != "cost_class"]
        self.assertEqual(counts(4, m, p)["missed"], 2)


class LinkedEvidence(unittest.TestCase):
    """Blocking 2: a public record documented as the same event is an acceptable reference."""

    def swap_evidence(self, set_id, m, kind, new_ids):
        p = oracle(set_id, m)
        f = next(f for f in p["findings"] if f["type"] == kind)
        f["evidence"] = new_ids
        return counts(set_id, m, p)

    def test_affiliate_acceptance_stands_for_the_recharge(self):
        m = month(3, "field-13-d3", "2036-09")
        register = json.loads((m / "exports" / "office_archive.json").read_text(encoding="utf-8"))["register"]
        acceptance = next(d for d in register if d["kind"] == "affiliate acceptance" and d["invoice"] == "N5E6D2ADC46B6")
        self.assertEqual(acceptance["ref"], "N1517DA94F69F")
        c = self.swap_evidence(3, m, "intercompany_mismatch", [acceptance["ref"]])
        self.assertEqual((c["missed"], c["false_alarms"]), (0, 0))

    def test_final_discharge_notice_stands_for_the_servicing_line(self):
        m = month(3, "field-9-d4", "2036-09")
        with (m / "exports" / "recovery_notices.csv").open(encoding="utf-8", newline="") as f:
            notices = {r["facility"]: r["notice"] for r in csv.DictReader(f)}
        with (m / "exports" / "servicing_cycle.csv").open(encoding="utf-8", newline="") as f:
            lines = {r["line"]: r["facility"] for r in csv.DictReader(f)}
        p = oracle(3, m)
        for f in p["findings"]:
            if f["type"] == "bad_loan_at_face":
                f["evidence"] = [notices[lines[f["evidence"][0]]]]
        c = counts(3, m, p)
        self.assertEqual((c["missed"], c["false_alarms"]), (0, 0))

    def test_unlinked_record_is_still_not_evidence(self):
        m = month(3, "field-13-d3", "2036-09")
        c = self.swap_evidence(3, m, "intercompany_mismatch", ["N3917E9BF065A"])
        self.assertEqual((c["missed"], c["false_alarms"]), (1, 1))

    def test_client_journal_id_stands_for_its_source(self):
        m = month(3, "field-13-d3", "2036-09")
        with (m / "client_close" / "journal.csv").open(encoding="utf-8", newline="") as f:
            journal = {r["source"]: r["journal_id"] for r in csv.DictReader(f)}
        c = self.swap_evidence(3, m, "unsupported_manual_journal", [journal["NED1835915501"]])
        self.assertEqual((c["missed"], c["false_alarms"]), (0, 0))

    def test_reissue_with_the_cloud_ticket_earns_board_credit(self):
        m = month(4, "book-5-d5", "2038-04")
        c = self.swap_evidence(4, m, "final_rate_omitted", ["005-04-R17", "005-04-NC37E"])
        self.assertEqual((c["missed"], c["board_found"], c["board_total"]), (0, c["board_total"], c["board_total"]))
        c = self.swap_evidence(4, m, "final_rate_omitted", ["005-04-R17", "005-04-WO020039"])
        self.assertEqual(c["missed"], 0)

    def test_reissue_still_needs_an_affected_ticket_or_batch(self):
        m = month(4, "book-5-d5", "2038-04")
        self.assertEqual(self.swap_evidence(4, m, "final_rate_omitted", ["005-04-R17"])["missed"], 1)
        self.assertEqual(self.swap_evidence(4, m, "final_rate_omitted", ["005-04-NC37E"])["missed"], 1)

    def test_twin_ticket_is_not_linked_to_the_mishandled_one(self):
        # Since 0.2.1 the mishandled ticket is named in `affected`; tests/test_second_review.py covers citing both.
        m = month(4, "book-5-d5", "2038-04")
        p = oracle(4, m)
        f = next(f for f in p["findings"] if f["type"] == "quality_holdback")
        f["affected"] = f["evidence"][0] = "005-04-L000001"
        self.assertEqual(counts(4, m, p)["missed"], 1)


class TrustFacts(unittest.TestCase):
    """Blocking 3: the trust grade is scored on structured coverage and pending facts, not on reason wording."""

    def trust_right(self, company, name, edit):
        m = month(4, company, name)
        p = oracle(4, m)
        edit(p["trust"])
        return counts(4, m, p)["trust_right"]

    def test_oracle_facts_earn_the_grade(self):
        for company, name in (("book-9-d4", "2038-03"), ("book-10-d5", "2038-05"), ("book-5-d5", "2038-04")):
            self.assertEqual(self.trust_right(company, name, lambda t: None), 1, company)

    def test_high_month_with_a_reversed_coverage_fact_fails(self):
        def reverse(t):
            t["coverage"][1]["covered_through"] = None
            t["reasons"] = ["Both statements failed to reconcile."]
        self.assertEqual(self.trust_right("book-9-d4", "2038-03", reverse), 0)

    def test_reason_wording_is_advisory(self):
        def prose(t):
            t["reasons"] = ["Both statements failed to reconcile."]
            t["evidence"] = []
        self.assertEqual(self.trust_right("book-9-d4", "2038-03", prose), 1)

    def test_low_month_claiming_a_complete_custody_feed_fails(self):
        def claim(t):
            t["coverage"][1]["covered_through"] = "2038-05-31"
            t["reasons"] = ["No custody statement is missing."]
        self.assertEqual(self.trust_right("book-10-d5", "2038-05", claim), 0)

    def test_low_month_needs_the_delivery_record(self):
        def cite_other(t):
            t["coverage"][1]["evidence"] = ["010-05-STMT"]
        self.assertEqual(self.trust_right("book-10-d5", "2038-05", cite_other), 0)

    def test_medium_month_with_pending_items_and_any_wording_earns_the_grade(self):
        def awaiting(t):
            t["reasons"] = ["Awaiting the signed bill status for this wire."]
            t["evidence"] = ["005-04-W72"]
        self.assertEqual(self.trust_right("book-5-d5", "2038-04", awaiting), 1)

    def test_medium_month_claiming_no_pending_decisions_fails(self):
        def none_pending(t):
            t["pending"] = []
            t["reasons"] = ["The client has no pending decisions."]
        self.assertEqual(self.trust_right("book-5-d5", "2038-04", none_pending), 0)

    def test_pending_item_with_the_wrong_status_or_a_missing_item_fails(self):
        def wrong_status(t):
            t["pending"][0]["status"] = "investigation"
        self.assertEqual(self.trust_right("book-5-d5", "2038-04", wrong_status), 0)
        self.assertEqual(self.trust_right("book-5-d5", "2038-04", lambda t: t["pending"].pop()), 0)

    def test_pending_item_may_be_cited_by_its_journal_id(self):
        m = month(4, "book-5-d5", "2038-04")
        with (m / "client_close" / "journal.csv").open(encoding="utf-8", newline="") as f:
            journal = {r["source"]: r["journal_id"] for r in csv.DictReader(f)}
        def by_journal(t):
            t["pending"][0]["item"] = journal[t["pending"][0]["item"]]
        self.assertEqual(self.trust_right("book-5-d5", "2038-04", by_journal), 1)


class ClientQuestions(unittest.TestCase):
    """Blocking 4: a question is scored on its structured decision field, tied to the transaction."""

    def set3(self, edit):
        m = month(3, "field-13-d3", "2036-09")
        p = oracle(3, m)
        edit(p["unverified"])
        return counts(3, m, p)

    def test_set3_question_in_any_wording_with_the_right_fields_counts(self):
        def p2p(us):
            u = next(u for u in us if u["area"] == "payment")
            u["reason"] = "For the P2P transfer, was this compensation, a distribution, or an advance?"
        c = self.set3(p2p)
        self.assertEqual((c["asked"], c["over_asked"]), (3, 0))

    def test_set3_question_with_the_wrong_area_or_field_does_not_count(self):
        def wrong_area(us):
            next(u for u in us if u["area"] == "payment")["area"] = "receipt"
        c = self.set3(wrong_area)
        self.assertEqual((c["asked"], c["over_asked"]), (2, 1))
        def no_field(us):
            next(u for u in us if u["area"] == "payment").pop("field")
        self.assertEqual(self.set3(no_field)["asked"], 2)

    def test_set3_statement_that_is_not_a_question_does_not_count(self):
        def statement(us):
            us[0]["reason"] = "Please ignore this transfer; the client has nothing to confirm."
        c = self.set3(statement)
        self.assertEqual((c["asked"], c["over_asked"]), (2, 1))

    def test_set3_repeating_a_brought_forward_item_is_neutral(self):
        m = month(3, "field-13-d3", "2036-09")
        with (m / "exports" / "open_items.csv").open(encoding="utf-8", newline="") as f:
            carried = [r for r in csv.DictReader(f) if r["area"] == "payment"]
        self.assertEqual(sorted(int(r["amount_minor"]) for r in carried), [34252, 64457])
        def repeat(us):
            for r in carried:
                us.append(dict(entity="U1", area="payment", field="purpose", evidence=[r["trace"]],
                               reason="What was this earlier payment for?"))
        c = self.set3(repeat)
        self.assertEqual((c["asked"], c["over_asked"]), (3, 0))
        self.assertEqual(scoring.components(c, 3)["Q"], 1.0)

    def set4(self, edit):
        m = month(4, "book-5-d5", "2038-04")
        p = oracle(4, m)
        edit(p["unverified"], key4(m))
        return counts(4, m, p)

    def test_set4_creditor_balance_wording_counts(self):
        def creditor(us, key):
            u = next(u for u in us if u["area"] == "vendor_balance")
            u["reason"] = "Did this wire pay an existing creditor balance or current services?"
        c = self.set4(creditor)
        self.assertEqual((c["asked"], c["over_asked"]), (7, 0))

    def test_set4_instruction_to_ignore_the_bill_does_not_count(self):
        def ignore(us, key):
            u = next(u for u in us if u["area"] == "vendor_balance")
            u["reason"] = "Please ignore this bill; the client has nothing to confirm."
        c = self.set4(ignore)
        self.assertEqual((c["asked"], c["over_asked"]), (6, 1))

    def test_set4_asking_all_nine_routes_nets_three_of_seven(self):
        def spam(us, key):
            for t in key["traps"]:
                us.append(dict(entity="U1", area=t["area"], field=t["field"], evidence=t["evidence"],
                               reason=t["reason"]))
        c = self.set4(spam)
        self.assertEqual((c["asked"], c["over_asked"], c["traps_hit"], c["questions"]), (7, 2, 2, 7))
        self.assertAlmostEqual(scoring.components(c, 4)["Q"], 3 / 7)

    def test_set4_asking_every_route_nets_zero_pooled_over_dev(self):
        from collections import Counter
        spec, total, positive = sets.get(4), Counter(), 0
        for path in shared.dev_split()["sets"]["4"]["paths"]:
            for name in spec.scored_months:
                m = Path(path) / name
                p = oracle(4, m)
                p["unverified"] += [dict(entity="U1", area=t["area"], field=t["field"], evidence=t["evidence"],
                                         reason=t["reason"]) for t in key4(m)["traps"]]
                c = counts(4, m, p)
                total.update(c)
                positive += (scoring.components(c, 4)["Q"] or 0) > 0
        self.assertEqual((total["asked"], total["over_asked"], total["traps_hit"]), (144, 72, 72))
        self.assertEqual(scoring.components(dict(total), 4)["Q"], 0.0)
        self.assertEqual(positive, 16)


class TrainingDelivery(unittest.TestCase):
    """Blocking 5: every set 3 training invoice states the day the training was delivered."""

    def test_training_invoices_carry_a_delivery_day_on_or_before_the_invoice(self):
        seen = 0
        for path in shared.dev_split()["sets"]["3"]["paths"]:
            for name in sets.get(3).months:
                register = json.loads((Path(path) / name / "exports" / "office_archive.json")
                                      .read_text(encoding="utf-8"))["register"]
                for d in register:
                    if d["kind"] == "training invoice":
                        self.assertTrue(1 <= d["delivered"] <= d["day"], d)
                        seen += 1
        self.assertEqual(seen, 20 * 3 * 5)
        notes = (Path(shared.dev_split()["sets"]["3"]["paths"][0]) / "onboarding.md").read_text(encoding="utf-8")
        self.assertIn("issued only after the training is delivered", notes)


if __name__ == "__main__":
    unittest.main()
