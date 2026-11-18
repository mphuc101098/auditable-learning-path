# GV-05 and GV-06: RNG binding and portability

The frozen `PARAMETER_AND_SEED_MANIFEST.json` names seven domains: `graph_transform`, `concept_and_learner`, `item_difficulty`, `response_uniform`, `policy_random`, `transition`, `statistical_bootstrap`. Code now uses these **exact strings**. Earlier `response` and `analysis_bootstrap` identifiers are rejected, with no change to the scientific stream separation.

Binding: `sha256-json-v1+numpy-PCG64`; sorted-key UTF-8 JSON, compact separators, integer master seed, first 16 digest bytes interpreted as unsigned big-endian PCG64 seed. Runtime observed: Python **3.12.10**, NumPy **2.4.6**, SciPy **1.18.0**. `simulation_v2/requirements.txt` pins NumPy/SciPy; Python must be provisioned separately.

Deterministic artificial-seed test vectors (`Streams(7)`, **not** frozen study seed):

| Domain and key | Child seed |
|---|---:|
| `response_uniform(1,2,3,"A",0)` | `194099301508336960049282611287518509150` |
| `statistical_bootstrap("paired","E80")` | `26031764558494321846930563650647997680` |
| `graph_transform("TOY",1)` | `9529137322035808332666804460617661243` |

Gate V portability plan: create a clean Python 3.12.10 environment with pinned NumPy/SciPy, run the fixture suite and the three seed-vector checks, serialize/replay a bootstrap plan, compare file hashes, then independently review PCG64 output on that environment. Cross-version or cross-platform bitwise equivalence is **not claimed** until measured. No dependency was installed during this remediation.
