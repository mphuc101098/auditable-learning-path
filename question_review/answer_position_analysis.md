# Answer-Position Analysis

## Verified Overall Distribution

| Version | A | B | C | D | Maximum run |
| --- | ---: | ---: | ---: | ---: | ---: |
| v2 historical instrument | 78 | 55 | 13 | 4 | 18 |
| v3 candidate | 38 | 38 | 37 | 37 | 2 |

The supervisor-provided v2 distribution is confirmed exactly. Candidate v3 was
generated with seed `20260824` by relocating semantic correct-option content and
re-keying display positions. Stems, feedback, IDs, mappings and difficulty are
unchanged except for the 12 explicitly reviewed content revisions.

Concepts with every answer in one position: 24, 27, 28.
Concepts with at least 60% in one position: 2, 3, 4, 5, 8, 10, 11, 12, 13, 14, 15, 16, 18, 20, 21, 22, 23, 24, 25, 26, 27, 28.

### V2 by domain

| domain | A | B | C | D | Total | Dominant | Ratio |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| CSS | 16 | 15 | 4 | 1 | 36 | A | 44.4% |
| HTML | 6 | 16 | 7 | 1 | 30 | B | 53.3% |
| JS | 56 | 24 | 2 | 2 | 84 | A | 66.7% |

### V2 by difficulty

| difficulty | A | B | C | D | Total | Dominant | Ratio |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| easy | 13 | 21 | 2 | 1 | 37 | B | 56.8% |
| hard | 21 | 4 | 2 | 2 | 29 | A | 72.4% |
| medium | 44 | 30 | 9 | 1 | 84 | A | 52.4% |

### V2 by style

| style | A | B | C | D | Total | Dominant | Ratio |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| debug | 20 | 8 | 1 | 0 | 29 | A | 69.0% |
| pattern | 58 | 47 | 12 | 4 | 121 | A | 47.9% |

## Rebalance Procedure

Thirty-seven independently seeded permutations of A/B/C/D provide 148 positions;
one A and one B complete the 150-item target. Correct semantic option content is
moved to the assigned position, all options are re-keyed by display position,
and `source_key` preserves traceability. No run of three identical positions is
allowed, and no concept has a single correct position after rebalancing.

Moodle delivery must still shuffle answers. Stored balance reduces static-key
bias but does not replace runtime shuffling.
