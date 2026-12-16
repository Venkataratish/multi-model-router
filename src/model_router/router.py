"""Route each request to the smallest model that can probably handle it.

I kept this simple on purpose. No real provider calls here. The model
profiles are sample numbers so I can test the routing rules first and
swap in real prices later.
"""

from dataclasses import dataclass, field


@dataclass
class ModelProfile:
    name: str
    tier: str            # small, medium or large
    cost_per_1k_tokens: float   # sample price, not a real provider price
    typical_latency_ms: int     # sample number for the demo
    max_context_tokens: int
    quality: int         # 1 to 5, my own rough score for routing only
    available: bool = True


@dataclass
class Request:
    text: str
    task: str = "chat"   # chat, summarise, code, reasoning, extraction
    quality_needed: int = 3      # 1 low, 5 highest
    latency_budget_ms: int = 4000
    cost_budget: float = 0.05    # max sample dollars for this one request
    expected_output_tokens: int = 400


@dataclass
class RouteDecision:
    model: str
    tier: str
    reasons: list = field(default_factory=list)
    estimated_cost: float = 0.0
    estimated_latency_ms: int = 0
    fallback: str = ""
    over_budget: bool = False


def default_models():
    # Sample profiles. Names are generic on purpose, prices are made up
    # for testing the rules. They are not real provider prices.
    return [
        ModelProfile("small-fast", "small", 0.0004, 600, 32000, 2),
        ModelProfile("medium-balanced", "medium", 0.002, 1500, 128000, 3),
        ModelProfile("large-reasoning", "large", 0.012, 3500, 200000, 5),
    ]


# Tasks that usually need a stronger model even when the prompt is short.
HARD_TASKS = {"code", "reasoning"}
EASY_TASKS = {"extraction", "classification", "chat"}


def estimate_tokens(text):
    # Rough estimate, about 4 characters per token. Good enough for routing.
    return max(1, len(text) // 4)


class Router:
    def __init__(self, models=None):
        self.models = models or default_models()
        # cheapest first, so the first one that fits is the pick
        self.models = sorted(self.models, key=lambda m: m.cost_per_1k_tokens)

    def route(self, request):
        reasons = []
        needed_quality = self._needed_quality(request, reasons)
        total_tokens = estimate_tokens(request.text) + request.expected_output_tokens

        candidates = []
        for model in self.models:
            if not model.available:
                reasons.append(model.name + " is marked unavailable, skipped")
                continue
            if total_tokens > model.max_context_tokens:
                reasons.append(model.name + " context is too small for this request")
                continue
            if model.quality < needed_quality:
                continue
            candidates.append(model)

        if not candidates:
            # Nothing fits the quality bar. Use the strongest available
            # model and say so, instead of failing quietly.
            available = [m for m in self.models if m.available]
            if not available:
                raise RuntimeError("no models are available")
            pick = max(available, key=lambda m: m.quality)
            reasons.append("no model met the quality bar, using the strongest available")
            return self._decision(pick, request, total_tokens, reasons, available)

        # Prefer a model inside both budgets. If none is, take the
        # cheapest that meets quality and flag it.
        for model in candidates:
            cost = self._cost(model, total_tokens)
            if cost <= request.cost_budget and model.typical_latency_ms <= request.latency_budget_ms:
                reasons.append(model.name + " is the cheapest model that fits quality, cost and latency")
                return self._decision(model, request, total_tokens, reasons, candidates)

        pick = candidates[0]
        reasons.append("no model fit both budgets, picked the cheapest that meets quality")
        decision = self._decision(pick, request, total_tokens, reasons, candidates)
        decision.over_budget = True
        return decision

    def _needed_quality(self, request, reasons):
        needed = request.quality_needed
        if request.task in HARD_TASKS and needed < 4:
            needed = 4
            reasons.append(request.task + " tasks need quality 4 or more in my rules")
        if request.task in EASY_TASKS and len(request.text) < 500 and needed > 2:
            # short simple jobs do not need the big model
            needed = 2
            reasons.append("short " + request.task + " request, quality 2 is enough")
        if len(request.text) > 20000 and needed < 3:
            needed = 3
            reasons.append("long input, raised the quality bar to 3")
        return needed

    def _cost(self, model, total_tokens):
        return round(model.cost_per_1k_tokens * total_tokens / 1000, 6)

    def _decision(self, pick, request, total_tokens, reasons, pool):
        # fallback is the closest other model by quality, up or down
        others = [m for m in self.models if m.available and m.name != pick.name]
        others.sort(key=lambda m: abs(m.quality - pick.quality))
        fallback = others[0].name if others else ""
        if fallback:
            reasons.append("fallback if " + pick.name + " fails: " + fallback)
        return RouteDecision(
            model=pick.name,
            tier=pick.tier,
            reasons=reasons,
            estimated_cost=self._cost(pick, total_tokens),
            estimated_latency_ms=pick.typical_latency_ms,
            fallback=fallback,
        )
