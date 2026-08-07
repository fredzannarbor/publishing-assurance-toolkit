# Local CLI and Python API

## CLI

```bash
pubassure challenge validate challenges/generation/book-on-a-topic.json
pubassure score --challenge CHALLENGE.json --submission submission.json --output run
pubassure provenance verify --ledger ledger --project-id project:example
pubassure audit-release .
```

Run a system through an adapter:

```bash
pubassure run --challenge CHALLENGE.json --adapter "publisher-adapter" --output run
```

## Python

```python
from pathlib import Path
from pubassure import ChallengeRegistry, ProvenanceLedger

registry = ChallengeRegistry("challenges")
public_task = registry.get_public("classification.genre-mini.v1")

ledger = ProvenanceLedger(Path("private-ledger"), "project:example")
ledger.record_human_contribution(
    "human.selection",
    actor_id="human:editor-01",
    exact_text="Choose the second structure.",
    effect="Structure B controls the next draft.",
    stage="planning",
    alternatives=["Structure A", "Structure B"],
    selected="Structure B",
)
assert ledger.verify()
```

Use `ChallengeRegistry.score_inline()` for programmatically supplied text, or
`pubassure.runner.score_from_files()` for standard submission bundles.

