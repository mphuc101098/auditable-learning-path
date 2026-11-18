# Gate V remediation summary

Status: `GATE_V_REMEDIATION_READY_FOR_REVIEW / EXECUTION_NOT_AUTHORIZED`. This is a request for **independent re-review**, not self-approval of Gate V.

Source authority: `../phase_02_frozen/` (39/39 SHA-256 entries verified, zero mismatch). Original Graph SHA-256 remains `baa46bb6dd54ac09a28dd5ea82d4745da86167a8433969bcc6d53b3a371b7769`. The supplied `Gate_V_Source_Audit.zip` SHA-256 is `7f2d91fba9370e634b376565b3c926f0b311b0014dd18f9f6dcd0499a9a81e52`; it contains the Gate I code/frozen-source snapshot but **not** `GATE_V_INDEPENDENT_CODE_AUDIT.md`. The six GV findings were taken from the owner's explicit remediation request. No unprovided audit text is represented as reviewed.

GV-01: Graph policy eligibility now uses every weak-set transitive ancestor; path-order invariant and chain regression added. GV-02: H01-H16 bind verified core `cellId` and exact factor tuple; incorrect/sensitivity/mixed/duplicated cells are rejected. GV-03: bootstrap plan records each selected upper unit, nested selections per occurrence, analysis seed and RNG version, with serialization/replay. GV-04: E80/G20 plans are reused across hypotheses, both budgets and exploratory contrasts; learner IDs must align across conditions. GV-05: domain identifiers now exactly match frozen `response_uniform` and `statistical_bootstrap`. GV-06: runtime portability is documented without a cross-version bitwise claim.

Previously documented Gate I defects D-I-01 through D-I-04 remain closed; D-I-05 through D-I-07 remain Gate V/pre-execution checks, and D-I-08 remains the D03 limitation. Original Gate I reports were not rewritten; this remediation record adds dispositions. No Simulation V2 study Graph, learner, outcome, empirical p-value or CI was generated.
