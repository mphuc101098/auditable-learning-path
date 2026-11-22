# Held-Out Operational Report

## claude-sonnet-4-6
- Confirmed HTTP responses: 4998
- Input/output/total tokens: NOT_AVAILABLE / NOT_AVAILABLE / NOT_AVAILABLE
- Thought/reasoning tokens: NOT_AVAILABLE
- Latency min/median/mean/p90/p95/max ms: 1281.326000 / 2149.694500 / 3949.892861 / 5171.968400 / 8848.338050 / 185281.453000
- Cost: NOT_COMPUTED

## gemini-3.7-flash
- Confirmed HTTP responses: 5000
- Input/output/total tokens: NOT_AVAILABLE / NOT_AVAILABLE / NOT_AVAILABLE
- Thought/reasoning tokens: NOT_AVAILABLE
- Latency min/median/mean/p90/p95/max ms: 202.369000 / 1994.096000 / 2379.228783 / 3688.043800 / 4660.533800 / 125339.444000
- Cost: NOT_COMPUTED

Execution was serial with concurrency 1 and no retries.

Gemini failures were concentrated in the later execution segment after the
gateway began returning rate-limit responses. The one-shot protocol correctly
preserved those failures rather than waiting, retrying, or replacing cases.
