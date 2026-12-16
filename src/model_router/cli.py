"""Run a few sample requests through the router and print the picks."""

import json
import pathlib

from .router import Request, Router


def main():
    sample_path = pathlib.Path(__file__).resolve().parents[2] / "data" / "sample_requests.json"
    samples = json.loads(sample_path.read_text())
    router = Router()
    for item in samples:
        decision = router.route(Request(**item["request"]))
        print(item["label"])
        print("  pick:", decision.model, "(" + decision.tier + ")")
        print("  est. cost: $" + format(decision.estimated_cost, ".6f"),
              "| est. latency:", decision.estimated_latency_ms, "ms",
              "| fallback:", decision.fallback or "none")
        for reason in decision.reasons:
            print("  -", reason)
        print()


if __name__ == "__main__":
    main()
