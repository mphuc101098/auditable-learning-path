# Held-Out LLM Execution Protocol Freeze

Status: `FROZEN_BEFORE_FIRST_EXTERNAL_CALL`
Protocol SHA: `de19ae3cee4a1443a5080ff12942a7a2fdec22fe476c65cf0034ed5f2bd8fd34`
Subset SHA: `b7519e382cd29f453fd23d66414d053d9ba5c663b8f19e8140b8daf6a707d1fa`
Subset size: 5000
Models/order: `claude-sonnet-4-6, gemini-3.7-flash`
Endpoint: `https://api.shopaikey.com/v1/chat/completions`
Parser V2 SHA: `6f6b354b130682400ad6bf84c854b9854808d619424b48d213f1eb6b9417bb06`
Concurrency: 1
Retries: 0
Imputation: NO
Resampling: NO

The supplementary direct-LLM held-out analysis applies to the 604 held-out learners with at least one target satisfying the frozen Direct-LLM eligibility rule. Twenty-one held-out learners had no eligible target because all available TEST targets lacked prior interaction history and therefore could not enter the direct-LLM task without changing the frozen semantics.

HUMAN VERIFY REQUIRED: YES
