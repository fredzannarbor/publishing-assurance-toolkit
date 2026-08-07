# Evaluation model

The toolkit evaluates a publishing system at three levels.

## Level 1: artifact validity

These checks ask whether the declared output exists and is mechanically usable:
encoding, parseability, required files, page or word counts, placeholder
detection, link integrity, and format conformance.

## Level 2: task performance

These checks depend on the challenge family:

- **generation:** constraint satisfaction, document structure, evidence
  coverage, consistency, and disclosed human review;
- **classification:** accuracy, per-class recall, abstention behavior, and
  calibration when scores are supplied; and
- **repair:** defect removal, preservation of unaffected content, and avoidance
  of unsupported additions.

The alpha implementation includes only a small deterministic subset. A longer
checklist is not automatically a more valid evaluation; every metric needs a
stated construct and failure interpretation.

## Level 3: publishing fitness

Publishing fitness includes editorial value, factual reliability, rights risk,
design quality, accessibility, audience fit, and production readiness. These
cannot be collapsed into one universal number. Challenge packs should present a
profile of measurements and clearly identified human judgments.

## Reporting rules

1. State the exact challenge and version.
2. Hash evaluated artifacts.
3. Separate deterministic, model-judged, and human-rated observations.
4. Disclose unavailable or skipped measurements.
5. Report failures, not only aggregate scores.
6. Identify self-run versus independent evaluation.
7. Do not generalize beyond the tested task and conditions.
8. Preserve raw evidence privately long enough to support correction.

## Challenge families planned after the alpha

- full-length book generation with staged checkpoints;
- outline-to-manuscript coherence;
- citation entailment and source traceability;
- metadata and subject-code classification;
- OCR, EPUB, PDF, and image-description repair;
- copyediting that preserves authorial voice;
- accessibility conformance;
- cross-format content equivalence; and
- regression suites for production pipelines.

