# Operational Results

Under the frozen gateway execution. Phase rows are not separate model leaderboard entries.

| Model / phase | Analysis status | Frozen attempted cases | First-shot valid | First-shot reliability | Recovery valid | Eventual valid | Eventual coverage | Failure categories | Latency summary | Token metadata | Cost availability |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---|---|
| claude-sonnet-4-6 / First-shot | PRIMARY | 5000 | 4990 | 99.80% | 0 | 4990 | 99.80% | {"CLIENT_TIMEOUT_AFTER_DISPATCH": 2, "PROVIDER_HTTP_ERROR": 8} | phase median 2.150s; mean 3.950s; p95 8.848s (all attempts) | input_tokens: 4990/5000 observed; known subtotal 17506410; output_tokens: 4990/5000 observed; known subtotal 61882; total_tokens: 4990/5000 observed; known subtotal 17568292 | NOT_COMPUTED: incomplete billing metadata and no verified tariff |
| gemini-3.7-flash / First-shot | SUPPLEMENTARY_ORIGINAL | 5000 | 2564 | 51.28% | 0 | 2564 | 51.28% | {"CREDENTIAL_ERROR": 300, "PROVIDER_HTTP_ERROR": 11, "RATE_LIMIT_ERROR": 2125} | phase median 1.994s; mean 2.379s; p95 4.661s (all attempts) | input_tokens: 2564/5000 observed; known subtotal 2306398; output_tokens: 2564/5000 observed; known subtotal 586392; total_tokens: 2564/5000 observed; known subtotal 2892790 | NOT_COMPUTED: incomplete billing metadata and no verified tariff |
| gemini-3.7-flash / Post-hoc recovery | SUPPLEMENTARY_POST_HOC_RECOVERY | 5000 | 2564 | 51.28% | 2066 | 4630 | 92.60% | {"PROVIDER_HTTP_ERROR": 66, "RATE_LIMIT_ERROR": 3, "SUCCESS_SCHEMA_INVALID": 1} | phase median 4.189s; mean 12.990s; p95 48.161s (all attempts) | input_tokens: 2067/2136 observed; known subtotal 1562696; output_tokens: 2067/2136 observed; known subtotal 432681; total_tokens: 2067/2136 observed; known subtotal 1995377 | NOT_COMPUTED: incomplete billing metadata and no verified tariff |

The recovery phase contains 2,136 extra authorized one-time dispatches, not
5,000 new cases; it adds to the same frozen 5,000-case universe. Gemini has
7,136 total first-shot-plus-recovery dispatches, but only 5,000 distinct targets.
The 70 failed recoveries overlap first-shot failures and must not be added as
new distinct missing targets. Final missingness is 370 = 300 uncertain HTTP403
excluded + 70 failed recoveries. Claude has no recovery phase.

Latency describes each phase's attempts, including fast errors, not comparable
successful-response latency or end-to-end learner waiting time. Lower observed
first-shot latency under many gateway errors does not establish faster inference.

Token completeness is derived from the immutable per-case usage files. The older
operational report labeled aggregate tokens NOT_AVAILABLE; populated per-case
values are retained here as partial known subtotals, not fabricated complete totals.
No billing/cost estimate is inferred. Detailed numeric summaries and source SHA
are in NUMERICAL_CONSISTENCY_AUDIT.json and SOURCE_SHA256.json.

Provider-reported model metadata is not independent upstream identity proof.
Do not attribute all Gemini failures to the upstream model or assume missing at random.
