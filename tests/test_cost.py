import csv
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agents.cost import (  # noqa: E402
    HARD_CAP, WORKING_CAP, BudgetExceeded, Ledger, RunMeter, cost_of, usage_tokens, worst_case_call,
)

HAIKU = "claude-haiku-5-5"
SONNET = "claude-sonnet-5-5"


def tok(i=0, w=0, r=0, o=0):
    return {"input_tokens": i, "cache_write_tokens": w, "cache_read_tokens": r, "output_tokens": o}


def usage(i=0, w=0, r=0, o=0):
    return {"input_tokens": i, "cache_creation_input_tokens": w,
            "cache_read_input_tokens": r, "output_tokens": o}


class Pricing(unittest.TestCase):
    def test_haiku_each_rate(self):
        # Input above 100K tokens would trip the long tier, so stay under it.
        self.assertAlmostEqual(cost_of(HAIKU, tok(i=80_000)), 0.10 * 0.08)
        self.assertAlmostEqual(cost_of(HAIKU, tok(o=1_000_000)), 0.50)
        self.assertAlmostEqual(cost_of(HAIKU, tok(w=80_000)), 0.125 * 0.08)
        self.assertAlmostEqual(cost_of(HAIKU, tok(r=80_000)), 0.01 * 0.08)

    def test_sonnet_each_rate(self):
        self.assertAlmostEqual(cost_of(SONNET, tok(i=1_000_000)), 2.00)
        self.assertAlmostEqual(cost_of(SONNET, tok(o=1_000_000)), 10.00)
        self.assertAlmostEqual(cost_of(SONNET, tok(w=1_000_000)), 2.50)
        self.assertAlmostEqual(cost_of(SONNET, tok(r=1_000_000)), 0.10)

    def test_haiku_long_prompt_tier_counts_cached_tokens(self):
        under = cost_of(HAIKU, tok(i=10_000, r=90_000, o=1_000))
        over = cost_of(HAIKU, tok(i=10_001, r=90_000, o=1_000))
        self.assertAlmostEqual(over / under, 5.0, places=2)

    def test_sonnet_has_no_long_tier(self):
        self.assertAlmostEqual(cost_of(SONNET, tok(i=500_000)), 1.00)

    def test_unknown_model_refused(self):
        with self.assertRaises(KeyError):
            cost_of("claude-unpriced-model", tok(i=1))

    def test_usage_accepts_objects_and_none(self):
        class U:
            input_tokens = 5
            output_tokens = 7
            cache_creation_input_tokens = None
            cache_read_input_tokens = 3
        self.assertEqual(usage_tokens(U()), tok(i=5, r=3, o=7))


class LedgerBehaviour(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ledger = Ledger(self.tmp.name)

    def test_records_calls_and_run_summary(self):
        self.ledger.record_call("r1", "pilot", HAIKU, usage(i=1000, o=200))
        self.ledger.record_call("r1", "pilot", HAIKU, usage(r=1000, w=500, o=100))
        self.ledger.record_call("r2", "pilot", SONNET, usage(i=1000, o=100))
        row = self.ledger.close_run("r1")
        self.assertEqual(row["calls"], 2)
        self.assertEqual(row["output_tokens"], 300)
        expected_r1 = cost_of(HAIKU, tok(i=1000, o=200)) + cost_of(HAIKU, tok(r=1000, w=500, o=100))
        self.assertAlmostEqual(float(row["cost_usd"]), expected_r1, places=6)
        # Running total covers every call so far, including the unfinished run.
        self.assertAlmostEqual(float(row["running_total_usd"]), self.ledger.total(), places=6)
        with open(Path(self.tmp.name) / "cost.csv", newline="") as f:
            self.assertEqual(len(list(csv.DictReader(f))), 1)

    def test_total_survives_a_new_ledger_object(self):
        self.ledger.record_call("r1", "pilot", SONNET, usage(o=1_000_000))
        self.assertAlmostEqual(Ledger(self.tmp.name).total(), 10.0)

    def test_batch_gate(self):
        self.ledger.record_call("r1", "full", SONNET, usage(o=7_000_000))  # $70
        self.assertAlmostEqual(self.ledger.check_batch(100, 0.09), 9.0)
        with self.assertRaises(BudgetExceeded):
            self.ledger.check_batch(100, 0.11)

    def test_call_gate_stops_before_the_cap(self):
        self.ledger.record_call("r1", "full", SONNET, usage(o=7_990_000))  # $79.90
        self.ledger.check_call(0.05)
        with self.assertRaises(BudgetExceeded):
            self.ledger.check_call(0.20)

    def test_reserve_needs_the_flag_and_never_passes_hard_cap(self):
        self.ledger.record_call("r1", "full", SONNET, usage(o=8_500_000))  # $85
        with self.assertRaises(BudgetExceeded):
            self.ledger.check_call(0.01)
        reserve = Ledger(self.tmp.name, allow_reserve=True)
        reserve.check_call(0.01)
        with self.assertRaises(BudgetExceeded):
            reserve.check_call(15.01)
        self.assertEqual((WORKING_CAP, HARD_CAP, reserve.cap), (80.0, 100.0, 100.0))

    def test_close_unknown_run(self):
        with self.assertRaises(ValueError):
            self.ledger.close_run("nope")


class RunMeterBehaviour(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ledger = Ledger(self.tmp.name)

    def test_per_run_limit(self):
        meter = RunMeter(self.ledger, "r1", "pilot", SONNET, max_run_cost=0.50,
                         max_input_tokens=80_000, max_output_tokens=4_000)
        self.assertAlmostEqual(meter.worst_case, worst_case_call(SONNET, 80_000, 4_000))
        self.assertAlmostEqual(meter.worst_case, 0.24)
        meter.before_call()
        meter.after_call(usage(w=80_000, o=4_000))  # $0.24
        meter.before_call()                          # 0.24 + 0.24 <= 0.50
        meter.after_call(usage(r=80_000, o=4_000))  # $0.048
        with self.assertRaises(BudgetExceeded):
            meter.before_call()                      # 0.288 + 0.24 > 0.50
        self.assertEqual(meter.close()["calls"], 2)

    def test_global_cap_stops_a_run(self):
        self.ledger.record_call("r0", "full", SONNET, usage(o=7_990_000))
        meter = RunMeter(self.ledger, "r1", "full", SONNET, max_run_cost=5.0,
                         max_input_tokens=80_000, max_output_tokens=4_000)
        with self.assertRaises(BudgetExceeded):
            meter.before_call()

    def test_unpriced_model_cannot_start(self):
        with self.assertRaises(KeyError):
            RunMeter(self.ledger, "r1", "pilot", "some-other-model", max_run_cost=1,
                     max_input_tokens=1, max_output_tokens=1)


if __name__ == "__main__":
    unittest.main()
