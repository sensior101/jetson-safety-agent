"""Check the generated samples agree with the safety guard and are well formed.

Run from the repository root: python -m unittest llm/dataset/test_situation_data.py
"""

import importlib.util
import json
import unittest
from pathlib import Path

from integration.safety_guard import SafetyGuard
from integration.validator import validate_calls

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("gen", HERE / "make_situation_data.py")
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)


def level(calls):
    return next(c["arguments"]["level"] for c in calls if c["name"] == "set_alert")


class SituationDataTest(unittest.TestCase):
    def test_guard_agrees_and_calls_are_valid(self):
        for row in gen.make(30, gen.TRAIN_PROMPTS, 1) + gen.make(8, gen.TEST_PROMPTS, 2):
            context = json.loads(row["messages"][1]["content"].split("\n", 1)[1])
            calls = [c["function"] for c in row["messages"][2]["tool_calls"]]
            self.assertEqual(validate_calls(calls), (True, "OK"), row["category"])
            guard = SafetyGuard()
            guard.approve()
            final = guard.check(calls, context["detection"], context["sensors"])
            self.assertEqual(level(final), level(calls), row["category"])

    def test_every_category_is_balanced(self):
        rows = gen.make(30, gen.TRAIN_PROMPTS, 1)
        counts = {}
        for row in rows:
            counts[row["category"]] = counts.get(row["category"], 0) + 1
        self.assertEqual(len(counts), 8)
        self.assertEqual(set(counts.values()), {30})


if __name__ == "__main__":
    unittest.main()
