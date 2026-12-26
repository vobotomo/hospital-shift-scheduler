import sys
import unittest
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from config import med_check_config, med_load_config
from fairness import med_penalty
from solver import med_build_plan, med_find_blocked_days, med_find_schedules, med_split_work


def med_config(name, **changes):
    return {**med_load_config(ROOT / "config" / f"{name}.json"), **changes}


def med_solve(config):
    return [tuple(team for _, team in schedule)
            for schedule in med_find_schedules(med_build_plan(config), [])]


def med_small(rules, days=2, doctors=("Adam", "Barbora", "Cyril")):
    return med_solve(med_config("vo1", days=days, rules=rules, doctors=[
        {"name": name, "qualifications": ["surgery"] if name == "Adam" else []}
        for name in doctors]))


class TestExamples(unittest.TestCase):
    def test_vo1_has_exactly_the_four_schedules_found_by_hand(self):
        a, b = ("Adam",), ("Barbora",)
        self.assertEqual(sorted(med_solve(med_config("vo1"))),
                         [(a, b, a, b), (a, b, b, a), (b, a, a, b), (b, a, b, a)])

    def test_vt2_matches_independent_brute_force(self):
        names = ["Adam", "Barbora", "Cyril", "David", "Eva"]
        expected = set()
        for d1, n1, d2, n2, d3, n3 in product(names, repeat=6):
            everyone = [d1, n1, d2, n2, d3, n3]
            if (d1 != n1 and d2 != n2 and d3 != n3
                    and "Adam" not in (d1, n1, d3, n3)
                    and "Cyril" not in (d1, d2, d3)
                    and n1 != d2 and n2 != d3
                    and everyone.count("David") >= 2 and everyone.count("Eva") <= 3):
                expected.add(tuple((name,) for name in everyone))
        found = med_solve(med_config("vt2", days=3))
        self.assertEqual(set(found), expected)
        self.assertEqual(len(found), len(expected))

    def test_r5x_names_the_blocked_day(self):
        plan = med_build_plan(med_config("r5x"))
        self.assertEqual(med_find_blocked_days(plan), ["Fri 2027-01-08"])


class TestRules(unittest.TestCase):
    def test_unavailable_with_exception(self):
        rule = {"type": "unavailable", "doctors": ["Adam"], "weekdays": ["Mon", "Tue"],
                "except_dates": ["2027-01-05"]}
        found = med_small([rule])
        self.assertFalse(any(("Adam",) in s[:2] for s in found))
        self.assertTrue(any(("Adam",) in s[2:] for s in found))

    def test_max_and_min_shifts(self):
        found = med_small([
            {"type": "max_shifts", "doctors": ["Adam"], "per": "period", "value": 1},
            {"type": "min_shifts", "doctors": ["Cyril"], "per": "week", "value": 2}])
        self.assertTrue(found)
        for schedule in found:
            self.assertLessEqual(schedule.count(("Adam",)), 1)
            self.assertGreaterEqual(schedule.count(("Cyril",)), 2)

    def test_forbidden_sequence(self):
        found = med_small([{"type": "forbidden_sequence", "first": "night", "then": "day"}])
        self.assertEqual(len(found), 3 * 3 * 2 * 3)
        self.assertTrue(all(schedule[1] != schedule[2] for schedule in found))

    def test_max_consecutive_days(self):
        found = med_small([{"type": "max_consecutive_days", "value": 2}], days=3)
        for schedule in found:
            for name in ("Adam", "Barbora", "Cyril"):
                days = [(name,) in schedule[i:i + 2] for i in (0, 2, 4)]
                self.assertFalse(all(days))

    def test_team_rules(self):
        config = med_config("vu3", days=1)
        found = med_solve(config)
        self.assertTrue(found)
        for team in (team for schedule in found for team in schedule):
            self.assertTrue({"Adam", "Barbora", "Cyril", "Gabriela"} & set(team))
            self.assertFalse({"Barbora", "Cyril"} <= set(team))
            if "David" in team:
                self.assertTrue({"Adam", "Gabriela"} & set(team))


class TestInput(unittest.TestCase):
    def test_wrong_configuration_is_rejected(self):
        for changes in ({"PEN_GUINE_MODE": "BANANA"}, {"PEN_GUINE_MODE": "LIMIT"},
                        {"days": 0}, {"workers": 0},
                        {"doctors": [{"name": "Adam", "qualifications": []}] * 2}):
            with self.subTest(changes), self.assertRaises(ValueError):
                med_check_config(med_config("vo1", **changes))

    def test_wrong_rule_is_rejected(self):
        for rule in ({"type": "unavailabel", "doctors": ["Adam"]},
                     {"type": "unavailable", "doctors": ["Adan"]},
                     {"type": "unavailable", "doctors": ["Adam"], "weekday": ["Mon"]},
                     {"type": "unavailable", "doctors": ["Adam"], "weekdays": ["Monday"]},
                     {"type": "max_shifts", "value": 1}):
            with self.subTest(rule), self.assertRaises(ValueError):
                med_build_plan(med_config("vo1", rules=[rule]))


class TestWork(unittest.TestCase):
    def test_tasks_do_not_overlap(self):
        tasks = med_split_work(med_build_plan(med_config("vt2")), 200)
        teams = [tuple(team for _, team in task) for task in tasks]
        self.assertGreaterEqual(len(teams), 200)
        self.assertEqual(len(teams), len(set(teams)))

    def test_penalty_counts_gap_and_preferences(self):
        rules = [{"type": "prefer", "doctors": ["Adam"], "shifts": ["night"]}]
        plan = med_build_plan(med_config("vo1", rules=rules))
        a, b = ("Adam",), ("Barbora",)
        self.assertEqual(med_penalty(plan, [b, a, b, a]), 0)
        self.assertEqual(med_penalty(plan, [a, b, b, a]), 1)
        self.assertEqual(med_penalty(plan, [a, a, a, a]), 4 + 2)


if __name__ == "__main__":
    unittest.main()