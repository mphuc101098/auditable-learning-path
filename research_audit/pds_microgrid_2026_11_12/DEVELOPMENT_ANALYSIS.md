# Original PDS microgrid: validation-only result

**Disposition: no positive alpha selected.** The owner retained the original PDS equation and strict criterion. This is exploratory development evidence, not an independent confirmation, held-out test, or real-student outcome.

An outcome-blind structural audit of 16,000 saved validation views showed that the first possible path crossover may occur as low as alpha 0.00009039085767883637; 5,380 views had a zero breakpoint caused by ties. At alpha 0.025, 9,120 views had a breakpoint below that coefficient. These are **necessary crossover bounds**, not measured path-change counts or benefits. They justified examining a fixed sub-0.025 grid rather than assuming tiny weights reproduce G-M.

The prespecified microgrid `{0, 0.0001, 0.0005, 0.001, 0.0025, 0.005, 0.010, 0.015, 0.020}` was replayed against the same checksum-verified 800-checkpoint validation archive. Every coefficient used the unchanged `Priority(c)=(1-M_c)+alpha*PDS(c)` and the original Graph eligibility, weak-set restriction, BKT estimate, transition and primary outcome. All ten focused cells contributed equally to the overall mean. There were 1,511 paired available primary outcomes and 89 valid empty-baseline missing outcomes in each cell. Alpha zero reproduced saved G-M; six inert tests passed.

| Alpha | Ten-cell mean P-G-M | A0 | B-weak | B-strong | Meets strict criterion |
| ---: | ---: | ---: | ---: | ---: | :--- |
| 0 | 0.0000000 | 0.0000000 | 0.0000000 | 0.0000000 | No: identical to G-M |
| 0.0001 | -0.0000330 | -0.0000251 | -0.0000298 | -0.0000402 | No |
| 0.0005 | -0.0000333 | -0.0000197 | -0.0000277 | -0.0000456 | No |
| 0.0010 | -0.0000385 | -0.0000244 | -0.0000327 | -0.0000514 | No |
| 0.0025 | -0.0000460 | -0.0000256 | -0.0000371 | -0.0000651 | No |
| 0.0050 | -0.0000682 | -0.0000347 | -0.0000526 | -0.0001006 | No |
| 0.0100 | -0.0001202 | -0.0000676 | -0.0000972 | -0.0001694 | No |
| 0.0150 | -0.0001181 | -0.0000540 | -0.0000892 | -0.0001790 | No |
| 0.0200 | -0.0001298 | -0.0000598 | -0.0000983 | -0.0001964 | No |

Every evaluated positive weight is negative in all three families. Together with the earlier 0.025–0.70 development grids, this provides no candidate for a new independently seeded confirmation or held-out TEST. It does not prove failure for every possible real-valued coefficient or every different learning environment. More searches on the already examined validation cohort would risk selection bias; sampling new cohorts until a favorable result appears would not be a valid one-shot test. We therefore preserve the negative finding and do not open held-out data or alter any frozen paper, thesis, Graph, source, or outcome archive.

## Source bindings

- Validation completion marker SHA256: `d4ee051a6aa4ee5c1ce074b51b9e494d0ed9d0c7cea5dd6b84e2e1c31abcdb3e`.
- Decision Graph source SHA256: `baa46bb6dd54ac09a28dd5ea82d4745da86167a8433969bcc6d53b3a371b7769`.
- Outcome-blind breakpoint script SHA256: `261936e54f431fdfca1c15ae431350900ab569054a52a49a8112e3b75350b62e`.
- Breakpoint result SHA256: `849268ac82f46770914e0e88dc9ce7304cba0e5e46226d2d1e5ac3d445c8cd7c`.
- Prespecified microgrid protocol SHA256: `18bdcf6c84c33ba9e15a088d64894d1a5913da7fc49c9d8e77e4ad2f8bff0fd9`.
- Replay script SHA256: `17b3319eaac2aeefc76f5a5e8e15b824a373057f6aea1d63b4b1276fc0fd1d1c`.
- Inert test source SHA256: `e5c8a3847f7fb8e99344a6b5d99ce8f0abd6e65635101e745738079aea5d6cf9`.
- Machine-readable complete result SHA256: `19862823ceb926130952761d4b35bf1367a14732eea02523d29cb36f7b540467`.

The next scientifically defensible path under the current rules is to report that no tested positive weight met the strict objective. A different policy, objective, independently measured prerequisite strength, or real intervention evidence would require a separate explicit methodological decision before new confirmatory evaluation.
