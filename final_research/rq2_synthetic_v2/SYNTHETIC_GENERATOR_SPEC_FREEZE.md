# Synthetic Generator Specification Freeze

## Identity And Evidence Class

- Cohort ID: `webdev-synthetic-rq2-v2`
- Cohort version: `2.0.0`
- Evidence class: `CONTROLLED_SYNTHETIC_ALGORITHMIC_INPUT`
- Canonical seed: `20260901`
- Learners: exactly 100, IDs `SYN2-001` through `SYN2-100`
- Administered items: exactly 150 per learner
- Raw interactions: exactly 15,000
- Scoring interactions: exactly 14,800

This specification is frozen before generated RQ2 outcomes are inspected.
It does not authorize learner-state estimation or path generation.

## Frozen Instrument Contract

- Instrument SHA-256:
  `708377c1b3fcd48b2c2296184b17f2fff772310ea621741007d7c6c8eb25b865`
- Usable item-set SHA-256:
  `db7fb3558f2128e74c6414e91d195994af0efdf779d5e5bb43d8e4f0ac744338`
- Q017 and Q026 remain in administered data and are excluded only from the
  scoring file.
- Q005 maps to C21.
- Q125 maps to C25.

## Frozen Probability Generator

For each learner, a dedicated `random.Random` stream is initialized from the
first 128 bits of:

```text
SHA256("20260901:webdev-synthetic-rq2-v2:<learner_id>")
```

The learner base response probability is sampled once:

```text
base_probability ~ Beta(alpha=4.0, beta=3.0)
```

For each concept C01..C28, independently and in concept-ID order:

```text
concept_offset ~ Normal(mean=0.0, standard_deviation=0.12)
concept_probability = clamp(base_probability + concept_offset, 0.05, 0.95)
```

For each item in frozen instrument position order:

1. read its single adjudicated concept mapping;
2. draw correctness from that concept probability;
3. if correct, select the frozen correct option;
4. if incorrect, select uniformly from frozen incorrect option keys.

No item-difficulty adjustment is used. No value is tuned after generation.
Latent probabilities are labeled `synthetic generation parameters`, not true
learner knowledge.

## Independence Rules

The generator must not import or read:

- the prerequisite graph;
- BKT code or BKT parameters;
- root-gap logic;
- B1/B3/P methods;
- path metrics or expert outcomes.

The graph cannot affect learner profiles, correctness, or option choice.

## Output Contracts

`student_response_matrix_v2.csv` is a wide raw matrix with explicit synthetic
metadata, deterministic learner/attempt IDs, and one selected-option column per
item.

`all_student_interactions_v2.csv` contains only deterministic assessment
fields required for later normalization: cohort ID, synthetic marker, learner
and attempt IDs, item order and ID, selected/correct option, correctness,
adjudicated concept, scoring inclusion flag, deterministic sequence marker,
raw event number, and synthetic record ID. The sequence marker is not a real
timestamp.

`scoring_interactions_v2.csv` has the same schema but excludes Q017 and Q026.

`synthetic_generation_parameters_v2.csv` records base and concept
probabilities solely for generator QC and reproducibility.

No names, emails, Moodle identifiers, timestamps presented as real, tab
switches, flags, durations, or other realism telemetry are generated.

## Pre-RQ2 QC Contract

QC may inspect only generation-level properties:

- learner accuracy distribution;
- concept response rates;
- synthetic probability distribution;
- all-correct/all-wrong learner count;
- zero-variance concept count;
- unique 150-response pattern count.

The cohort is blocked only for a technical defect such as invalid values,
wrong shape, nondeterminism, identical learners, or zero response variance. It
must not be tuned based on future B1/B3/P results.

