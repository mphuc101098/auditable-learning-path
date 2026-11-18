# Original PDS fine-grid development replay

Status: **no positive coefficient selected**. This is an exploratory, validation-only result, not an independent test or evidence of real-student learning benefit.

The owner retained the original ranking equation, `Priority(c) = (1 - M_c) + alpha * PDS(c)`, and the previously agreed criterion: P must exceed G-M in the equal-ten-cell mean simulated primary gain, while the A0, B-weak, and B-strong family means must each be nonnegative. The grid was fixed in `DEVELOPMENT_PROTOCOL.md` before replay. The original PDS definition, weak-set restriction, Graph eligibility, transitions, and frozen Simulation V2 outputs were not changed.

The replay verified the existing validation archive and its two backups, then evaluated 800 paired checkpoints across ten focused cells. Each cell had 1,511 paired primary outcomes and 89 valid empty-baseline missing outcomes. Alpha zero reproduced the saved G-M path and primary outcome. Four inert unit tests passed. The table reports mean `P(alpha) - G-M` simulated primary gain, with ten cells weighted equally; these small differences are not percentages or real learning effects.

| Alpha | Ten-cell mean | A0 | B-weak | B-strong | Strict criterion |
| ---: | ---: | ---: | ---: | ---: | :--- |
| 0.000 | 0.0000000 | 0.0000000 | 0.0000000 | 0.0000000 | No improvement; G-M identity |
| 0.025 | -0.0001304 | -0.0000570 | -0.0000974 | -0.0002000 | Fail |
| 0.050 | -0.0001480 | -0.0000482 | -0.0001017 | -0.0002443 | Fail |
| 0.075 | -0.0002393 | -0.0001075 | -0.0001802 | -0.0003644 | Fail |
| 0.100 | -0.0002606 | -0.0001166 | -0.0001948 | -0.0003983 | Fail |
| 0.125 | -0.0002975 | -0.0001425 | -0.0002267 | -0.0004458 | Fail |
| 0.150 | -0.0003046 | -0.0001306 | -0.0002234 | -0.0004727 | Fail |

All six positive weights are negative in every family. The prior validation grid, including 0.175 through 0.70, also failed the strict criterion; the frozen 0.35 reference result is unchanged. This does **not** prove that every real-valued positive weight, other simulation setting, or real learner population has the same outcome. Because this validation population has now been explored repeatedly, further tuning against it would be exploratory and could overfit. No coefficient advanced to a new seeded confirmation or held-out TEST evaluation. No manuscript was revised, and no new research learners or checkpoints were created.

## Reproducibility and integrity

- Source validation completion marker SHA256: `d4ee051a6aa4ee5c1ce074b51b9e494d0ed9d0c7cea5dd6b84e2e1c31abcdb3e`.
- Original decision Graph SHA256: `baa46bb6dd54ac09a28dd5ea82d4745da86167a8433969bcc6d53b3a371b7769`.
- Protocol SHA256: `a1c9436641b3387ecb37f5ac762a497afdb5ecb9af612b45446b13680123be30`.
- Replay script SHA256: `1ffa40ff7044e4ee717f7ea4ffa5d8556fc08ed5904ac8c57be81fbe87af0e81`.
- Unit test SHA256: `56f24900038101727c21803ca4ec71677ffe72e43344a89ac0ff085822a08825`.
- Complete machine-readable result SHA256: `56ac83172e0c8ec10e23f38def66fe1aa647fcb5105e514d3e3e292f0023026d`.

The resulting evidence supports a negative result under the exact evaluated simulator and criterion. To seek a stronger scientific conclusion, the next decision is methodological, not another convenient weight search: either retain the honest null/negative finding, obtain independent information about prerequisite strength or real intervention outcomes, or explicitly authorize a revised objective/policy and pre-register a fresh evaluation. None of those decisions is implied by this development replay.
