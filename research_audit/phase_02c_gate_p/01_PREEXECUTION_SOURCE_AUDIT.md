# Gate P P0 source-integrity audit

Status: `P0_PASS` after the two independent Gate V Markdown files were supplied. The earlier missing-evidence blocker is preserved below as audit history; it is not the current state.

| Prerequisite | Result |
|---|---|
| Gate F frozen SHA-256 inventory | 39/39 entries match; zero mismatches. |
| Latest available Gate V implementation manifest | 16/16 listed source/report hashes match; zero mismatches. This proves file identity against that manifest, not independent Gate V acceptance. |
| Original and frozen-copy Graph file SHA-256 | Both `baa46bb6dd54ac09a28dd5ea82d4745da86167a8433969bcc6d53b3a371b7769`. |
| Graph shape and DAG | 28 nodes, 29 hard prerequisite edges, five support edges; hard-edge topological order contains 28 nodes. |
| Support-edge exclusion | Graph loader selects only `relation=prerequisite` with `hard_constraint=true`; five supports are excluded. |
| D03 | All 34 serialized edge-validation statuses remain `pending_review`. Expert validity is not established. |
| Study execution guard | `simulation_v2/experiment.py` still defines `execute_study()` to raise `PermissionError`. |
| Required final independent Gate V verification | Supplied reviewer decision SHA-256 `e65eb3eed6f43acb4009b2936c9257ad344ab9d11a4eee416739b82a364b40bf`; matches its independent hash-binding addendum. Addendum SHA-256 `46b5067509e1cdbd391dcb43902c92f7596a3fb40e2580e8ea7027c5d359f66c`. Both copied byte-identically into `../independent_reviews/gate_v/`. |
| Reviewed ZIP and current workspace | Reviewed ZIP SHA-256 `cca5c14b60530f4b6d24a9d5a7f999108cffc251d6cfb829e95ddced00369ee0`; reviewed manifest SHA-256 `17b3279381d0d61eb1306f049f4fff38bad29a14e13cbd4e6633c855752b2d08`. Current workspace matches 14/14 scientific source/requirements files in the ZIP and 16/16 independently bound manifest entries. No post-Gate-V change to those scientific files was found. |

History: the first Gate P attempt stopped because the reviewed ZIP did not contain either independent decision Markdown. The owner supplied the documents separately in Downloads on resumption. Their hashes, the reviewed ZIP, the manifest, all 14 scientific source files, all 16 listed remediation files, and all 39 frozen entries were checked **against the current workspace** before Graph materialization. The ZIP alone was not treated as proof of workspace identity.

P0 passed, permitting separately authorized P1–P6. Gate P generated Graph-only preflight artifacts later; no learner profile, learner response, experimental outcome, empirical p-value or confidence interval was generated.
