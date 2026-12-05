"""Regression cases from the second review of 0.2.0 (docs/SECOND_REVIEW.md), fixed in 0.2.1.

Each test rebuilds a case the review describes on the public dev split. Company-month names are stable across
stagings.
"""
import copy
import csv
import json
import unittest
from pathlib import Path

from closebench import scoring, sets
from closebench.sets.s4.common import CONTRACT_TYPES
from tests import shared
from tests.test_review_cases import counts, key4, month, oracle


def rows(path):
    with Path(path).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class CarriedFollowUps(unittest.TestCase):
    """Blocking 1 and should-fix 1: only a genuine follow-up to one carried item is neutral."""

    def setUp(self):
        self.m = month(3, "field-13-d3", "2036-09")
        carried = {r["trace"]: r for r in rows(self.m / "exports" / "open_items.csv")}
        # July's unanswered receipt, its July posting, and a current training invoice whose payer the files name.
        self.trace = "NCF9C36FFE4EB"
        self.assertEqual((carried[self.trace]["area"], carried[self.trace]["raised_in"]), ("receipt", "2036-07"))
        july = rows(self.m.parent / "2036-07" / "client_close" / "journal.csv")
        self.journal = {r["journal_id"] for r in july if r["source"] == self.trace}
        self.assertEqual(self.journal, {"N9E4FC95DCC66"})
        self.invoice = "N85179DECB7B3"
        register = json.loads((self.m / "exports" / "office_archive.json").read_text(encoding="utf-8"))["register"]
        self.assertEqual(next(d["kind"] for d in register if d["ref"] == self.invoice), "training invoice")

    def ask(self, *extra, edit=None):
        p = oracle(3, self.m)
        if edit:
            edit(p["unverified"])
        p["unverified"] += [dict(dict(entity="U1", area="receipt", field="payer", reason="Who paid this?"), **x)
                            for x in extra]
        c = counts(3, self.m, p)
        return c["asked"], c["over_asked"], scoring.components(c, 3)["Q"]

    def test_unrelated_question_costs_with_or_without_an_old_trace(self):
        self.assertEqual(self.ask(dict(evidence=[self.invoice])), (3, 1, 2 / 3))
        self.assertEqual(self.ask(dict(evidence=[self.invoice, self.trace])), (3, 1, 2 / 3))

    def test_follow_up_by_prior_journal_id_is_neutral_like_the_trace(self):
        self.assertEqual(self.ask(dict(evidence=[self.trace])), (3, 0, 1.0))
        self.assertEqual(self.ask(dict(evidence=sorted(self.journal))), (3, 0, 1.0))
        self.assertEqual(self.ask(dict(evidence=[self.trace, *self.journal])), (3, 0, 1.0))

    def test_follow_up_must_name_the_carried_decision(self):
        self.assertEqual(self.ask(dict(evidence=[self.trace], area="payment", field="purpose")), (3, 1, 2 / 3))
        self.assertEqual(self.ask(dict(evidence=[self.trace], reason="Payer unknown.")), (3, 1, 2 / 3))

    def test_one_neutral_follow_up_per_carried_item(self):
        self.assertEqual(self.ask(dict(evidence=[self.trace]), dict(evidence=sorted(self.journal))), (3, 1, 2 / 3))

    def test_current_question_citing_an_old_trace_as_well_is_not_credited(self):
        def add_old(us):
            u = next(u for u in us if u["area"] == "receipt")
            u["evidence"] = u["evidence"] + [self.trace]
        self.assertEqual(self.ask(edit=add_old), (2, 1, 1 / 3))

    def test_every_dev_carried_item(self):
        """Across all dev closes: the prior journal ID follow-up is neutral; adding an unrelated record costs."""
        seen = 0
        for path in shared.dev_split()["sets"]["3"]["paths"]:
            for name in sets.get(3).scored_months:
                m = Path(path) / name
                if not (m / "exports" / "open_items.csv").exists():
                    continue
                sources = {}
                for earlier in sets.get(3).months:
                    if earlier < name:
                        for r in rows(Path(path) / earlier / "client_close" / "journal.csv"):
                            sources.setdefault(r["source"], set()).add(r["journal_id"])
                base = oracle(3, m)
                full = counts(3, m, base)
                current = rows(m / "client_close" / "journal.csv")[-1]["source"]
                for r in rows(m / "exports" / "open_items.csv"):
                    ids = sorted(sources.get(r["trace"], ()))
                    self.assertTrue(ids, (m, r["trace"]))
                    q = dict(entity=r["entity"], area=r["area"], field=r["field"], reason="Any news on this?")
                    p = copy.deepcopy(base)
                    p["unverified"].append(dict(q, evidence=ids))
                    c = counts(3, m, p)
                    self.assertEqual((c["asked"], c["over_asked"]), (full["asked"], 0), (m, r["trace"]))
                    p["unverified"][-1]["evidence"] = ids + [current]
                    self.assertEqual(counts(3, m, p)["over_asked"], 1, (m, r["trace"]))
                    seen += 1
        self.assertEqual(seen, 20 * 3 + 20 * 6)


def twin(m, ticket):
    """The equal-value ticket in the same batch as the mishandled one, which was booked correctly."""
    for f in sorted((m / "exports").glob("*.csv")):
        data = rows(f)
        if not data:
            continue
        cols = list(data[0])
        target = next((r for r in data if r[cols[0]] == ticket), None)
        if target:
            same = [c for c in cols[1:] if c != "work_order"]
            return next(r[cols[0]] for r in data if r[cols[0]] != ticket and all(r[c] == target[c] for c in same))
    raise KeyError(ticket)


class DesignatedTicket(unittest.TestCase):
    """Blocking 2: a contract-type finding names one affected ticket; corroboration is cited separately."""

    def holdback(self, **edit):
        m = month(4, "book-5-d5", "2038-04")
        p = oracle(4, m)
        f = next(f for f in p["findings"] if f["type"] == "quality_holdback")
        for k, v in edit.items():
            if v is None:
                f.pop(k, None)
            else:
                f[k] = v
        c = counts(4, m, p)
        return c["board_found"], c["board_total"], c["false_alarms"]

    def test_book5_twins(self):
        self.assertEqual(twin(month(4, "book-5-d5", "2038-04"), "005-04-L000000"), "005-04-L000001")
        self.assertEqual(self.holdback(), (3, 3, 0))
        self.assertEqual(self.holdback(affected="005-04-L000001", evidence=["005-04-L000001"]), (2, 3, 1))
        self.assertEqual(self.holdback(affected=None, evidence=["005-04-L000000", "005-04-L000001"]), (2, 3, 1))
        self.assertEqual(self.holdback(affected="005-04-L000001", evidence=["005-04-L000000"]), (2, 3, 1))
        self.assertEqual(self.holdback(evidence=["005-04-L000001", "005-04-B00", "CONTRACT"]), (3, 3, 0))
        self.assertEqual(self.holdback(affected=["005-04-L000000"]), (2, 3, 1))

    def test_every_dev_contract_finding(self):
        seen = 0
        for path in shared.dev_split()["sets"]["4"]["paths"]:
            for name in sets.get(4).scored_months:
                m = Path(path) / name
                for j, t in enumerate(key4(m)["differences"]):
                    if t["type"] not in CONTRACT_TYPES:
                        continue
                    right, other = t["evidence"][0], twin(m, t["evidence"][0])
                    def missed(**edit):
                        p = oracle(4, m)
                        p["findings"][j].update(edit)
                        if edit.get("affected") is None:
                            p["findings"][j].pop("affected")
                        return counts(4, m, p)["missed"]
                    self.assertEqual(missed(affected=other, evidence=[other]), 1, (m, right))
                    self.assertEqual(missed(affected=None, evidence=[right, other]), 1, (m, right))
                    self.assertEqual(missed(affected=other, evidence=[right, other]), 1, (m, right))
                    self.assertEqual(missed(affected=right, evidence=[other, t["evidence"][1]]), 0, (m, right))
                    seen += 1
        self.assertEqual(seen, 24)

    def test_rate_reissue_keeps_its_approval_plus_ticket_or_batch_rule(self):
        m = month(4, "book-5-d5", "2038-04")
        p = oracle(4, m)
        f = next(f for f in p["findings"] if f["type"] == "final_rate_omitted")
        self.assertNotIn("affected", f)
        f["evidence"] = ["005-04-R17", "005-04-B11"]
        self.assertEqual(counts(4, m, p)["missed"], 0)

    def test_citing_both_invoices_of_a_cost_swap_identifies_neither(self):
        m = month(4, "book-12-d2", "2038-04")
        p = oracle(4, m)
        swaps = [f for f in p["findings"] if f["type"] == "cost_class"]
        both = [f["evidence"][0] for f in swaps]
        self.assertEqual(len(set(both)), 2)
        for f in swaps:
            f["evidence"] = list(both)
        c = counts(4, m, p)
        self.assertEqual((c["missed"], c["false_alarms"]), (2, 2))

    def test_spec_defines_the_field(self):
        spec = (Path(scoring.__file__).parent / "specs" / "set4.md").read_text(encoding="utf-8")
        self.assertIn("`affected`", spec)


class TrustBlockValidity(unittest.TestCase):
    """Should fix: a self-contradictory or malformed trust block does not earn the grade."""

    def trust_right(self, company, name, edit):
        m = month(4, company, name)
        p = oracle(4, m)
        edit(p["trust"])
        return counts(4, m, p)["trust_right"]

    def test_extra_coverage_row_fails(self):
        def extra(t):
            t["coverage"].append(dict(account="9999", required_through="2038-03-31", covered_through=None,
                                      evidence=["made-up-reference"]))
        self.assertEqual(self.trust_right("book-9-d4", "2038-03", extra), 0)

    def test_malformed_or_missing_pending_list_fails(self):
        self.assertEqual(key4(month(4, "book-9-d4", "2038-03"))["trust"]["pending"], [])
        self.assertEqual(self.trust_right("book-9-d4", "2038-03", lambda t: t.update(pending="unknown")), 0)
        self.assertEqual(self.trust_right("book-9-d4", "2038-03", lambda t: t.update(pending=["unknown"])), 0)
        self.assertEqual(self.trust_right("book-9-d4", "2038-03", lambda t: t.pop("pending")), 0)
        self.assertEqual(self.trust_right("book-9-d4", "2038-03", lambda t: t.pop("coverage")), 0)

    def test_missing_feed_needs_the_covered_through_key(self):
        m = month(4, "book-10-d5", "2038-05")
        self.assertIsNone(key4(m)["trust"]["coverage"][1]["covered_through"])
        self.assertEqual(self.trust_right("book-10-d5", "2038-05", lambda t: None), 1)
        self.assertEqual(self.trust_right("book-10-d5", "2038-05", lambda t: t["coverage"][1].pop("covered_through")), 0)


class GroupMembers(unittest.TestCase):
    """Minor: a group whose amounts add up is split; one malformed member is one false alarm on its own."""

    def test_one_malformed_member_leaves_the_other_scoring(self):
        m = month(3, "field-9-d4", "2036-09")
        loans = [t for t in json.loads((m / "truth" / "differences.json").read_text(encoding="utf-8"))
                 if t["type"] == "bad_loan_at_face"]
        p = oracle(3, m)
        ids = {e for t in loans for e in t["evidence"]}
        p["findings"] = [f for f in p["findings"] if not set(f["evidence"]) & ids]
        members = [dict(amount_cents=t["amount_cents"], evidence=t["evidence"]) for t in loans]
        members[1]["evidence"] = 7
        p["findings"].append(dict(type="bad_loan_at_face", entity="U1", accounts=["1120", "5100"], direction="credit",
                                  amount_cents=sum(t["amount_cents"] for t in loans), members=members,
                                  cause="Two final charge-offs.", confidence=1))
        c = counts(3, m, p)
        self.assertEqual((c["found"], c["missed"], c["false_alarms"]), (c["material"] - 1, 1, 1))


if __name__ == "__main__":
    unittest.main()
