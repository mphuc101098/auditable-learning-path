# Reviewer Analysis Input Normalization Log

Date: 2026-08-29

## Purpose

Raw reviewer returns remain preserved under `review/received`. Analysis inputs
are derived copies used by the agreement workflow.

## Reviewer 2 question form

- Raw SHA-256:
  `e9a2b3fc42affbf35e051baed81dea07c8b3c3d74634ed5fbc60ccecd66a1462`
- Analysis SHA-256:
  `e9a2b3fc42affbf35e051baed81dea07c8b3c3d74634ed5fbc60ccecd66a1462`
- Transformation: none; byte-identical copy.

## Reviewer 2 graph form

- Raw SHA-256:
  `f54c25c74c100c79a16327138daee86fd0706968d5ee54188f6e8cdde32a0c32`
- Analysis SHA-256:
  `bfac96b5eccacf674dd9db46b27b76e593ec2a1a7c455286bf6d741534d260cb`
- Transformation: normalized `review_date` from Excel-rendered `8/29/2026`
  to protocol format `2026-08-29` for all rows.
- Ratings, confidence, comments, edge definitions and all other metadata were
  left unchanged.

The normalized graph form was validated against the blank bound form with zero
source-field mismatches.
