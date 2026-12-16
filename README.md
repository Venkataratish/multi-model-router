# Multi-Model Router

Not every request needs the biggest model. A short chat question and a
hard debugging question should not cost the same.

I built this small router to practise that idea. It looks at the task,
how good the answer needs to be, and my cost and latency budgets. Then
it picks the smallest model that fits, and it explains why in plain
words. It also names a fallback model in case the first pick fails.

> **Current status:** Version 1 is plain Python with no third-party
> dependencies. There are no real provider calls yet. The three model
> profiles (small, medium, large) use sample prices and sample latency
> numbers that I made up to test the rules. They are not real provider
> prices, and I am not claiming any benchmark or savings number. The
> sample requests in `data/` are fictional.

## Live demo

Try it in the browser:
https://venkataratish.github.io/projects/multi-model-router/

## How it works

```text
request (task, quality needed, cost budget, latency budget)
  -> work out the quality bar for this task
  -> skip models that are down or whose context is too small
  -> pick the cheapest model that fits quality, cost and latency
  -> if nothing fits both budgets, pick the cheapest good one and flag it
  -> return the pick, the reasons, an estimated cost, and a fallback
```

My rules in v1:

- Short chat, extraction and classification jobs go to the small model.
- Code and reasoning tasks need quality 4 or more, so they go large.
- Long inputs raise the quality bar a little.
- If a model is marked unavailable, it is skipped and the reason says so.
- Cost is estimated from a rough token count, about 4 characters per
  token. It is an estimate, not a bill.

## Run it

Python 3.11 or newer. No third-party dependencies.

```bash
PYTHONPATH=src python -m model_router
```

This runs the fictional sample requests and prints the pick, the
estimated cost and latency, the fallback, and the reasons for each one.

## Run tests

```bash
python -m unittest discover -s tests -v
```

14 tests cover the small, medium and large picks, unavailable models,
tight budgets, context limits, cost estimates, and the fallback.
CI runs the same suite on every push.

## What does not work yet

- No real API calls to any model provider.
- Prices and latency numbers are samples, not live data.
- The quality scores are my own rough 1 to 5 scale.
- No retries, caching, or logging to a file yet.

Next step for me: plug in one real provider behind the same interface,
then compare the router picks against always using the large model on
my own test questions. I will only share numbers after I measure them.

## Project structure

```text
data/sample_requests.json   Fictional sample requests (labelled)
demo/index.html             Browser demo, same rules in JavaScript
src/model_router/           Router, model profiles, and the CLI
tests/test_router.py        14 unit tests
```
