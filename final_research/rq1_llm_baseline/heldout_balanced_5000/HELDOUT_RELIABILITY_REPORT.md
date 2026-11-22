# Held-Out Reliability Report

## claude-sonnet-4-6
- Attempted: 5000
- Valid: 4990
- First-shot reliability: 0.998000
- Failures: `{"CLIENT_TIMEOUT_AFTER_DISPATCH":2,"PROVIDER_HTTP_ERROR":8}`

## gemini-3.7-flash
- Attempted: 5000
- Valid: 2564
- First-shot reliability: 0.512800
- Failures: `{"CREDENTIAL_ERROR":300,"PROVIDER_HTTP_ERROR":11,"RATE_LIMIT_ERROR":2125}`

Retries: 0. Imputation: NO. Resampling: NO.
The supplementary direct-LLM held-out analysis applies to the 604 held-out learners with at least one target satisfying the frozen Direct-LLM eligibility rule. Twenty-one held-out learners had no eligible target because all available TEST targets lacked prior interaction history and therefore could not enter the direct-LLM task without changing the frozen semantics.
