# Architecture

Publishing Assurance Toolkit has two independent packages of evidence that can
be linked without being conflated.

```text
Human or software activity
          |
          v
  provenance events -----> content-addressed artifacts
          |                         |
          v                         v
  private hash chain ------> public summary certificate

Challenge input ---> system adapter ---> submission bundle
      |                                      |
      +----------> scoring rules ------------+
                                             v
                                    JSON + HTML report
                                             |
                                             v
                                    provenance event
```

## Components

### Provenance ledger

The ledger is an append-only canonical-JSON event stream. Every event contains
the hash of its predecessor and its own domain-separated SHA-256 hash. Exact
artifact bytes live in a content-addressed store. The design detects mutation;
it does not prevent deletion or prove that an event was truthful when recorded.

Human contribution events require:

- an actor identifier whose class is `human`;
- an exact text artifact;
- a stated effect on the work; and
- for selections, the alternatives and selected alternative.

Actor identifiers may be pseudonyms. Identity proofing belongs in a separate,
optional trust layer.

### Challenge bundle

A challenge declares its task family, public input, and scoring checks. The
runner gives an adapter only the public input. Checks and answer keys remain on
the evaluator side. Assets are addressed relative to the challenge directory.

### Adapter boundary

Adapters isolate the toolkit from particular models, APIs, applications, and
workflow engines. They may call a local executable, a hosted API, or a human
workflow. The submission must disclose the system name and version, and should
declare model/provider identifiers, network access, elapsed time, tool use, and
human intervention when applicable.

### Scoring and reporting

Scorers return integer points and basis points to avoid cross-runtime rounding
ambiguity. Each check discloses its measurement mode. Human ratings remain a
separate list and are not allowed to masquerade as deterministic measurements.

## Trust boundaries

1. **Challenge author:** controls task and scoring validity.
2. **System operator:** controls the adapter, system configuration, and
   disclosures.
3. **Evaluator:** controls the runner environment and hidden scoring material.
4. **Report reader:** decides whether the evidence and disclosed conditions are
   relevant to a decision.

Self-run mode combines roles 2 and 3 and therefore yields self-reported evidence.
Independent evaluation separates them. Reports must make that distinction clear.

## Extension points

- new deterministic checks registered by check type;
- optional media handlers for EPUB, PDF, image, and audio artifacts;
- blinded human-rating protocols;
- signed challenge packs and third-party timestamps;
- interoperable exports to established content-credential formats; and
- comparison dashboards that ingest report JSON without ingesting manuscripts.

