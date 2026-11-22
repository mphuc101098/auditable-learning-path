# Step 12M-C Held-Out Balanced 5,000 Execution Report

Status = `COMPLETE_HELDOUT_BALANCED_5000`
Subset SHA = `b7519e382cd29f453fd23d66414d053d9ba5c663b8f19e8140b8daf6a707d1fa`
Subset size = 5,000
Eligible represented learners = 604
Zero-eligible learners = 21
Primary model = `claude-sonnet-4-6`
Supplementary model = `gemini-3.7-flash`

## Claude
attempted = 5000
valid = 4990
reliability = 0.998000
failure counts = `{"CLIENT_TIMEOUT_AFTER_DISPATCH":2,"PROVIDER_HTTP_ERROR":8}`
paired BKT N = 4990
paired learner count = 604
auc = 0.723667
log_loss = 0.769601
brier = 0.210723
rmse = 0.459046
accuracy = 0.695591
paired metric differences = `{"accuracy":-0.006412825651302523,"auc":0.005027635775261663,"brier":-0.01123919287989672,"log_loss":-0.18484246635780988,"rmse":-0.012409634999564156}`
bootstrap 95% CIs = `{"accuracy":[-0.01795626498008737,0.00484284652411723],"auc":[-0.005188925271716885,0.016305718646439465],"brier":[-0.01665184231307147,-0.006156206048612803],"log_loss":[-0.23080221397791453,-0.14083517582246335],"rmse":[-0.01835120159902489,-0.006814769667145317]}`
raw p-values = `{"accuracy":0.27,"auc":0.338,"brier":0.0,"log_loss":0.0,"rmse":0.0}`
Holm-adjusted p-values = `{"accuracy":0.54,"auc":0.54,"brier":0.0,"log_loss":0.0,"rmse":0.0}`
token usage = NOT_AVAILABLE / NOT_AVAILABLE / NOT_AVAILABLE
latency distribution = min 1281.326000, median 2149.694500, mean 3949.892861, p90 5171.968400, p95 8848.338050, max 185281.453000 ms

## Gemini
attempted = 5000
valid = 2564
reliability = 0.512800
failure counts = `{"CREDENTIAL_ERROR":300,"PROVIDER_HTTP_ERROR":11,"RATE_LIMIT_ERROR":2125}`
paired BKT N = 2564
paired learner count = 604
auc = 0.737912
log_loss = 0.591857
brier = 0.201353
rmse = 0.448723
accuracy = 0.705148
paired metric differences = `{"accuracy":0.009360374414976613,"auc":0.021926240016929777,"brier":-0.001015171223108291,"log_loss":-0.0050867291182730145,"rmse":-0.0011326062151716942}`
bootstrap 95% CIs = `{"accuracy":[-0.006867331037143418,0.025381454816778618],"auc":[0.006747783299389426,0.03674738695395764],"brier":[-0.0077347685625656195,0.004946354248145158],"log_loss":[-0.02128949834528825,0.010200174024265537],"rmse":[-0.008535261365554984,0.005542665449663379]}`
raw p-values = `{"accuracy":0.24,"auc":0.002,"brier":0.746,"log_loss":0.516,"rmse":0.746}`
Holm-adjusted p-values = `NOT_APPLICABLE`
token usage = NOT_AVAILABLE / NOT_AVAILABLE / NOT_AVAILABLE
latency distribution = min 202.369000, median 1994.096000, mean 2379.228783, p90 3688.043800, p95 4660.533800, max 125339.444000 ms

PRIMARY_COVERAGE_WARNING = NO
Claude+Gemini common valid rows = 2555
Claude+Gemini common learners = 604
Retries = 0
Imputation = NO
Resampling = NO
Parser changed = NO
Primary model changed after TEST = NO
External interactions sent = 10000
Interactions outside frozen subset sent = 0
Full 47,921 TEST LLM run executed = NO
Original RQ1 unchanged = YES
Accuracy-driven tuning = NO
Estimand scope warning = YES

The supplementary direct-LLM held-out analysis applies to the 604 held-out learners with at least one target satisfying the frozen Direct-LLM eligibility rule. Twenty-one held-out learners had no eligible target because all available TEST targets lacked prior interaction history and therefore could not enter the direct-LLM task without changing the frozen semantics.

HUMAN VERIFY REQUIRED = YES

## Claim boundary

Claude's AUC and Accuracy bootstrap intervals include zero. BKT has better
LogLoss, Brier, and RMSE on the primary paired rows under the frozen difference
orientation. Gemini's 51.28% first-shot reliability and later-segment
rate-limit failures prevent treating its valid rows as a random complete sample;
its predictive metrics remain supplementary descriptive evidence only.

Independent closure verification = PASS (10,000 receipts, 10,000 terminal
results, 0 secret matches, 0 identity mismatches, 0 outside-subset targets, 36
relevant tests passing).
