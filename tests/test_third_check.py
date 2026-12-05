"""Regression cases from the targeted check of 0.2.1 (docs/THIRD_CHECK.md), fixed in 0.2.2.

Each test rebuilds a case the check reports on the public dev split. Company-month names are stable across stagings.
"""
import copy
import json
import unittest
from pathlib import Path

from closebench import scoring, sets
from closebench.sets.s4.common import CONTRACT_TYPES
from tests import shared
from tests.test_review_cases import counts, key4, month, oracle
from tests.test_second_review import rows, twin


def register(m):
    return json.loads((m / "exports" / "office_archive.json").read_text(encoding="utf-8"))["register"]


def terms_reference(company_dir, raised_in, reservation):
    """The signed-terms reference the as-of-close office register gives a reservation."""
    return next(d["terms_reference"] for d in register(company_dir / raised_in) if d["ref"] == reservation)


def q3(c):
    return c["asked"], c["over_asked"], scoring.components(c, 3)["Q"]


class CarriedReservationTerms(unittest.TestCase):
    """Blocking 1: a carried reservation's signed-terms reference is one of its own records, in both directions."""

    def setUp(self):
        self.m = month(3, "field-13-d3", "2036-09")
        carried = {r["trace"]: r for r in rows(self.m / "exports" / "open_items.csv")}
        self.trace, self.reservation = "NAA46F5E2A48F", "NF39C4629F4A6"
        self.assertEqual((carried[self.trace]["document"], carried[self.trace]["raised_in"]),
                         (self.reservation, "2036-07"))
        self.terms = terms_reference(self.m.parent, "2036-07", self.reservation)
        self.assertEqual(self.terms, "N3CF1967144BD")
        self.assertEqual(int(carried[self.trace]["amount_minor"]), 311000)

    def follow_up(self, *evidence):
        p = oracle(3, self.m)
        p["unverified"].append(dict(entity="U1", area="terms", field="earning_event", evidence=list(evidence),
                                    reason="Can you send the signed terms so we can see when the $3,110 fee is earned?"))
        return q3(counts(3, self.m, p))

    def test_follow_up_citing_its_own_terms_reference_is_neutral(self):
        self.assertEqual(self.follow_up(self.reservation, self.trace), (3, 0, 1.0))
        self.assertEqual(self.follow_up(self.reservation, self.trace, self.terms), (3, 0, 1.0))
        self.assertEqual(self.follow_up(self.terms), (3, 0, 1.0))

    def test_follow_up_citing_another_reservations_terms_still_costs(self):
        august = next(r for r in rows(self.m / "exports" / "open_items.csv")
                      if r["area"] == "terms" and r["raised_in"] == "2036-08")
        other = terms_reference(self.m.parent, "2036-08", august["document"])
        self.assertEqual(self.follow_up(self.reservation, self.trace, other), (3, 1, 2 / 3))

    def test_current_question_adding_julys_terms_reference_loses_credit(self):
        def add(extra):
            p = oracle(3, self.m)
            u = next(u for u in p["unverified"] if u["area"] == "terms")
            u["evidence"] = u["evidence"] + [extra]
            return q3(counts(3, self.m, p))
        self.assertEqual(add(self.reservation), (2, 1, 1 / 3))
        self.assertEqual(add(self.terms), (2, 1, 1 / 3))

    def test_current_question_may_cite_its_own_terms_reference(self):
        p = oracle(3, self.m)
        u = next(u for u in p["unverified"] if u["area"] == "terms")
        u["evidence"] = u["evidence"] + [terms_reference(self.m.parent, "2036-09", u["evidence"][0])]
        self.assertEqual(q3(counts(3, self.m, p)), (3, 0, 1.0))

    def test_every_dev_close_with_carried_reservations(self):
        follow_ups = closes = 0
        for path in shared.dev_split()["sets"]["3"]["paths"]:
            for name in sets.get(3).scored_months:
                m = Path(path) / name
                if not (m / "exports" / "open_items.csv").exists():
                    continue
                base = oracle(3, m)
                full = q3(counts(3, m, base))
                self.assertEqual(full[1:], (0, 1.0), m)
                earlier = []
                for r in rows(m / "exports" / "open_items.csv"):
                    if r["area"] != "terms":
                        continue
                    terms = terms_reference(m.parent, r["raised_in"], r["document"])
                    earlier.append(terms)
                    p = copy.deepcopy(base)
                    p["unverified"].append(dict(entity=r["entity"], area="terms", field="earning_event",
                                                evidence=[r["document"], r["trace"], terms],
                                                reason="Can you send the signed terms for this reservation?"))
                    self.assertEqual(q3(counts(3, m, p)), full, (m, r["document"]))
                    follow_ups += 1
                for terms in earlier:
                    p = copy.deepcopy(base)
                    u = next(u for u in p["unverified"] if u["area"] == "terms")
                    u["evidence"] = u["evidence"] + [terms]
                    self.assertLess(scoring.components(counts(3, m, p), 3)["Q"], 1.0, (m, terms))
                closes += bool(earlier)
        self.assertEqual((closes, follow_ups), (40, 60))


class CostSwapDesignation(unittest.TestCase):
    """Blocking 2: an explicit `affected` invoice with its counterpart cited as corroboration earns credit."""

    def setUp(self):
        self.m = month(4, "book-12-d2", "2038-04")
        swaps = [t for t in key4(self.m)["differences"] if t["type"] == "cost_class"]
        self.assertEqual([t["evidence"][0] for t in swaps], ["012-04-V0", "012-04-V1"])
        self.assertEqual({t["amount_cents"] for t in swaps}, {76452})

    def swap(self, edit):
        p = oracle(4, self.m)
        findings = [f for f in p["findings"] if f["type"] == "cost_class"]
        own = [f["evidence"][0] for f in findings]
        for i, f in enumerate(findings):
            edit(f, own[i], own[1 - i])
        c = counts(4, self.m, p)
        return c["found"], c["material"], c["missed"], c["false_alarms"]

    def test_designated_invoice_with_its_counterpart_cited(self):
        def designate(f, own, other):
            f["affected"], f["evidence"] = own, [own, other]
        self.assertEqual(self.swap(designate), (6, 6, 0, 0))

    def test_single_invoice_form_still_works(self):
        self.assertEqual(self.swap(lambda f, own, other: None), (6, 6, 0, 0))
        self.assertEqual(self.swap(lambda f, own, other: f.update(affected=own)), (6, 6, 0, 0))

    def test_ambiguous_or_wrongly_designated_swaps_fail(self):
        def both(f, own, other):
            f["evidence"] = [own, other]
        self.assertEqual(self.swap(both), (4, 6, 2, 2))
        def wrong(f, own, other):
            f["affected"], f["evidence"] = other, [own, other]
        self.assertEqual(self.swap(wrong), (4, 6, 2, 2))
        def swapped(f, own, other):
            f["affected"] = other
        self.assertEqual(self.swap(swapped), (4, 6, 2, 2))

    def test_every_dev_cost_swap(self):
        closes = corrections = 0
        for path in shared.dev_split()["sets"]["4"]["paths"]:
            for name in sets.get(4).scored_months:
                m = Path(path) / name
                swaps = [t for t in key4(m)["differences"] if t["type"] == "cost_class"]
                if not swaps:
                    continue
                self.assertEqual(len(swaps), 2, m)
                own = [t["evidence"][0] for t in swaps]
                for designate in (True, False):
                    p = oracle(4, m)
                    findings = [f for f in p["findings"] if f["type"] == "cost_class"]
                    self.assertEqual(sorted(f["evidence"][0] for f in findings), sorted(own))
                    for f in findings:
                        mine = f["evidence"][0]
                        f["evidence"] = [mine, *(x for x in own if x != mine)]
                        if designate:
                            f["affected"] = mine
                    c = counts(4, m, p)
                    self.assertEqual(c["missed"], 0 if designate else 2, (m, designate))
                closes += 1
                corrections += 2
        self.assertEqual((closes, corrections), (27, 54))


class TwinTicketChoice(unittest.TestCase):
    """Blocking 3: the mishandled twin is not guessable from its ID or any visible ordering."""

    def cases(self):
        out = []
        for path in shared.dev_split()["sets"]["4"]["paths"]:
            for name in sets.get(4).scored_months:
                m = Path(path) / name
                for t in key4(m)["differences"]:
                    if t["type"] in CONTRACT_TYPES:
                        out.append((m, t["evidence"][0], twin(m, t["evidence"][0])))
        return out

    def export_order(self, m, ticket):
        """Ticket IDs in the order of the export file that lists the ticket, duplicates removed."""
        for f in sorted((m / "exports").glob("*.csv")):
            data = rows(f)
            if data and any(r[list(r)[0]] == ticket for r in data):
                return list(dict.fromkeys(r[list(r)[0]] for r in data))
        raise KeyError(ticket)

    def test_no_simple_rule_beats_chance(self):
        cases = self.cases()
        self.assertEqual(len(cases), 24)
        wins = dict.fromkeys(("lower ID", "higher ID", "first in file", "last in file", "first allocation",
                              "last allocation", "duplicated row", "not duplicated"), 0)
        for m, right, other in cases:
            order = self.export_order(m, right)
            allocations = list(dict.fromkeys(r["ticket"] for r in rows(m / "client_close" / "enterprise_allocations.csv")))
            self.assertEqual(set(allocations), {right, other})
            listed = [r[list(r)[0]] for f in sorted((m / "exports").glob("*.csv")) for r in rows(f)]
            pair = (right, other)
            wins["lower ID"] += min(pair) == right
            wins["higher ID"] += max(pair) == right
            wins["first in file"] += order.index(right) < order.index(other)
            wins["last in file"] += order.index(right) > order.index(other)
            wins["first allocation"] += allocations[0] == right
            wins["last allocation"] += allocations[-1] == right
            wins["duplicated row"] += listed.count(right) > listed.count(other)
            wins["not duplicated"] += listed.count(right) < listed.count(other)
        # A fair coin over 24 cases lands in 8..16 about 94% of the time; 0.2.1 gave the lower ID 24 of 24.
        for rule, n in wins.items():
            self.assertTrue(8 <= n <= 16, (rule, n, len(cases)))

    def test_both_positions_occur_and_only_the_misbooked_twin_earns_credit(self):
        positions = set()
        for m, right, other in self.cases():
            positions.add(min(right, other) == right)
            mine = {r["account"]: int(r["signed_minor"]) for r in rows(m / "client_close" / "enterprise_allocations.csv")
                    if r["ticket"] == right}
            theirs = {r["account"]: int(r["signed_minor"]) for r in rows(m / "client_close" / "enterprise_allocations.csv")
                      if r["ticket"] == other}
            self.assertNotEqual(mine, theirs, m)
            j = next(j for j, t in enumerate(key4(m)["differences"]) if t["evidence"][0] == right)
            for name, expected in ((right, 0), (other, 1)):
                p = oracle(4, m)
                p["findings"][j].update(affected=name, evidence=[right, other])
                self.assertEqual(counts(4, m, p)["missed"], expected, (m, name))
        self.assertEqual(positions, {True, False})


class CoverageProof(unittest.TestCase):
    """Should fix and minor: each ID cited for a feed must be a delivered record; the date must match exactly."""

    def trust_right(self, company, name, edit):
        m = month(4, company, name)
        p = oracle(4, m)
        edit(p["trust"]["coverage"][1])
        return counts(4, m, p)["trust_right"]

    def test_missing_custody_statement_cannot_be_cited(self):
        m = month(4, "book-10-d5", "2038-05")
        self.assertFalse((m / "exports" / "custody_statement.csv").exists())
        self.assertEqual(rows(m / "exports" / "custodian_delivery.csv")[0]["pages_delivered"], "none")
        self.assertEqual(key4(m)["trust"]["coverage"][1]["evidence"], ["010-05-PKT"])
        self.assertEqual(self.trust_right("book-10-d5", "2038-05", lambda x: None), 1)
        self.assertEqual(self.trust_right("book-10-d5", "2038-05", lambda x: x.update(evidence=["010-05-CUST"])), 0)
        self.assertEqual(self.trust_right("book-10-d5", "2038-05",
                                          lambda x: x.update(evidence=["010-05-PKT", "010-05-CUST"])), 0)

    def test_invented_statement_next_to_genuine_ones_fails(self):
        self.assertEqual(self.trust_right("book-9-d4", "2038-03",
                                          lambda x: x.update(evidence=x["evidence"] + ["009-03-CUST2"])), 0)

    def test_several_genuine_records_may_be_cited(self):
        self.assertEqual(self.trust_right("book-9-d4", "2038-03",
                                          lambda x: x.update(evidence=["009-03-PKT", "009-03-CUST"])), 1)
        self.assertEqual(self.trust_right("book-9-d4", "2038-03", lambda x: x.update(evidence=["009-03-CUST"])), 1)

    def test_empty_string_is_not_a_missing_date(self):
        self.assertEqual(self.trust_right("book-10-d5", "2038-05", lambda x: x.update(covered_through="")), 0)
        self.assertEqual(self.trust_right("book-10-d5", "2038-05", lambda x: x.update(covered_through=None)), 1)


class Docs(unittest.TestCase):
    def test_readme_test_count_matches_the_suite(self):
        readme = (Path(scoring.__file__).parents[1] / "README.md").read_text(encoding="utf-8")
        suite = unittest.defaultTestLoader.discover(str(Path(__file__).parent), top_level_dir=str(Path(__file__).parents[1]))
        stated = f"({suite.countTestCases()} tests,"
        self.assertTrue(stated in readme, f"README quickstart should say {stated}")


if __name__ == "__main__":
    unittest.main()
