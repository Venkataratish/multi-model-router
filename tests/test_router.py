import sys
import pathlib
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from model_router.router import ModelProfile, Request, Router, estimate_tokens


class TestRouter(unittest.TestCase):
    def setUp(self):
        self.router = Router()

    def test_short_chat_goes_to_small_model(self):
        d = self.router.route(Request(text="Hi, what time do you open?", task="chat"))
        self.assertEqual(d.tier, "small")

    def test_extraction_goes_to_small_model(self):
        d = self.router.route(Request(text="Name: Sam. City: Austin.", task="extraction"))
        self.assertEqual(d.tier, "small")

    def test_code_task_needs_stronger_model(self):
        d = self.router.route(Request(text="Fix this bug please.", task="code"))
        self.assertEqual(d.tier, "large")

    def test_reasoning_task_needs_stronger_model(self):
        d = self.router.route(Request(text="Plan this migration.", task="reasoning"))
        self.assertEqual(d.tier, "large")

    def test_medium_when_quality_three(self):
        d = self.router.route(Request(text="Summarise this note. " * 40, task="summarise", quality_needed=3))
        self.assertEqual(d.tier, "medium")

    def test_decision_explains_itself(self):
        d = self.router.route(Request(text="Hello there", task="chat"))
        self.assertTrue(len(d.reasons) >= 1)

    def test_fallback_is_named(self):
        d = self.router.route(Request(text="Hello there", task="chat"))
        self.assertNotEqual(d.fallback, "")
        self.assertNotEqual(d.fallback, d.model)

    def test_unavailable_model_is_skipped(self):
        models = [
            ModelProfile("small-fast", "small", 0.0004, 600, 32000, 2, available=False),
            ModelProfile("medium-balanced", "medium", 0.002, 1500, 128000, 3),
        ]
        d = Router(models).route(Request(text="Hi", task="chat"))
        self.assertEqual(d.model, "medium-balanced")
        self.assertTrue(any("unavailable" in r for r in d.reasons))

    def test_no_models_available_raises(self):
        models = [ModelProfile("small-fast", "small", 0.0004, 600, 32000, 2, available=False)]
        with self.assertRaises(RuntimeError):
            Router(models).route(Request(text="Hi", task="chat"))

    def test_tight_latency_budget_flags_over_budget(self):
        # quality 3 needs medium or large, both slower than 100ms here
        d = self.router.route(Request(text="Summarise this. " * 40, task="summarise",
                                      quality_needed=3, latency_budget_ms=100))
        self.assertTrue(d.over_budget)

    def test_cost_estimate_grows_with_length(self):
        short = self.router.route(Request(text="Hi", task="chat"))
        long = self.router.route(Request(text="word " * 2000, task="chat", quality_needed=2))
        self.assertGreater(long.estimated_cost, short.estimated_cost)

    def test_long_input_raises_quality_bar(self):
        d = self.router.route(Request(text="x" * 21000, task="summarise", quality_needed=1))
        self.assertIn(d.tier, ("medium", "large"))

    def test_token_estimate_is_rough_but_sane(self):
        self.assertEqual(estimate_tokens(""), 1)
        self.assertEqual(estimate_tokens("a" * 400), 100)

    def test_context_limit_skips_small_model(self):
        # 40000 chars is about 10000 tokens, plus a big output request
        d = self.router.route(Request(text="x" * 40000, task="summarise",
                                      quality_needed=2, expected_output_tokens=30000))
        self.assertNotEqual(d.tier, "small")


if __name__ == "__main__":
    unittest.main()
