# ADR-002: Captured-response offline provider as the CI default, not live API calls

## Context

A regression gate that calls a live LLM API on every pull request has
three problems observed in real eval setups: nondeterminism (sampling
and provider-side model updates change scores without any code change),
cost (every PR pays for the full suite), and flakiness (rate limits and
timeouts fail builds that changed nothing). The gate must be trustworthy
enough that a red build means "your change regressed quality", not
"OpenAI had a slow minute".

## Options considered

1. Live API calls in CI with temperature 0 and retries.
2. Live calls with response caching keyed by prompt hash.
3. Captured responses committed as versioned artifacts; live calls only
   at capture time.

## Decision

Captured responses (option 3). Outputs are captured once per prompt or
model version, committed next to the suite, and the gate compares two
frozen artifacts. CI becomes hermetic: deterministic, free, offline, and
fast (446 to 536 cases per second measured on the included benchmark).
Temperature 0 does not make providers deterministic in practice, and
provider-side model updates silently move scores under option 1 and 2.
Option 2 also leaks prompts into cache infrastructure that now needs
securing.

## Consequences

- The gate detects regressions between captured versions; it does not
  detect provider-side drift between captures. Teams should re-capture
  on a schedule (the README's operational notes cover this).
- Response files grow with the suite; at 10 cases they are 4 KB, and at
  1000 cases roughly 400 KB, which git handles without LFS.
- The OpenAI-compatible provider stays first-class for capture and for
  teams that accept live-call trade-offs; the gate logic is identical.
