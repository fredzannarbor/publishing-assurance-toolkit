# Publishing Assurance Toolkit

Publishing Assurance Toolkit (`pubassure`) is a local-first, vendor-neutral
toolkit for two related jobs:

1. recording tamper-evident provenance for human and machine contributions to
   expressive works; and
2. evaluating generative publishing systems against portable challenges.

The toolkit is designed for authors, publishers, researchers, and software
vendors who want to produce inspectable evidence about how a work was made and
how a system performed. It does not decide authorship, copyright ownership,
originality, safety, or legal compliance.

## Design principles

- **Local first:** manuscripts and evaluation artifacts remain on the user's
  machine unless the user deliberately publishes them.
- **System neutral:** adapters can wrap a command-line tool, hosted service,
  workflow engine, or manual process.
- **Evidence over claims:** reports bind claims to exact artifact hashes and
  disclose which checks were automated, human-rated, or not run.
- **Human expression is first-class:** instructions, selections, edits, and
  approvals can be recorded as distinct contributions without pretending that
  a hash proves their legal significance.
- **Reproducible challenges:** challenge inputs, scoring rules, system identity,
  outputs, and software versions travel together.
- **Privacy by default:** actor identifiers may be pseudonymous; raw prompts and
  unpublished works are not embedded in public certificates.

## The two pillars

### Provenance and human-contribution assurance

`pubassure provenance` maintains an append-only hash chain and a
content-addressed artifact store. Events cover source capture, model
interactions, human instructions, selections, edits, approvals, evaluations,
and corrections. A public certificate summarizes the chain head and selected
claims while keeping private event details local.

### Generative publishing evaluation

A challenge is a JSON document declaring a task, inputs, and deterministic
scoring rules. A submission is a JSON document describing a system and its
outputs. The initial task families are:

- **generation:** create a book or book component from a specification;
- **classification:** assign publishing-relevant labels to supplied items; and
- **repair:** correct a deliberately damaged text or media artifact.

The runner produces machine-readable JSON and a standalone HTML report. Human
ratings can be added as disclosed observations; they are never silently mixed
with deterministic measurements.

## Three ways to use it

### 1. Hosted MCP server

Connect an MCP client to:

```text
https://bigfivekiller.online/mcp
```

The hosted service lists public challenges, returns evaluator-safe task inputs,
scores inline public submissions, and verifies public or redacted provenance
chains. It is stateless and retains no artifacts. Confidential work should stay
local because nonretention does not make network transmission confidential.

Claude Code configuration:

```bash
claude mcp add --transport http publishing-assurance https://bigfivekiller.online/mcp
```

The repository also contains `.mcp.json`, `gemini-extension.json`, and Codex
skill metadata.

### 2. Portable agent skill

One canonical skill works across Codex, Claude, and Gemini:

```bash
python scripts/install_agent_skill.py codex
python scripts/install_agent_skill.py claude
python scripts/install_agent_skill.py gemini --scope project
```

Gemini CLI can install the repository as an extension, which bundles both the
skill and hosted MCP configuration.

### 3. Code and CLI

Install the Python package and use `ChallengeRegistry`, `ProvenanceLedger`, the
evaluation API, or the `pubassure` CLI directly. This is the preferred interface
for unpublished or confidential material.

```python
from pubassure import ChallengeRegistry, ProvenanceLedger

registry = ChallengeRegistry("challenges")
print(registry.list_public())

ledger = ProvenanceLedger("private-ledger", "project:example")
```

See [integration surfaces](docs/integration-surfaces.md) for complete examples.

## Quick start

The package has no runtime dependencies.

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e .

pubassure challenge validate challenges/generation/book-on-a-topic.json
pubassure challenge list
pubassure score \
  --challenge challenges/classification/genre-mini.json \
  --submission examples/submissions/genre-mini.json \
  --output runs/genre-mini
```

To connect a publishing system, implement a command that accepts these
arguments:

```text
your-adapter --request /path/to/request.json --output /path/to/output-directory
```

It must write `submission.json` in the output directory. Then run:

```bash
pubassure run \
  --challenge challenges/generation/book-on-a-topic.json \
  --adapter "your-adapter" \
  --output runs/my-system
```

See [the adapter contract](docs/adapter-contract.md), [architecture](docs/architecture.md),
[integration surfaces](docs/integration-surfaces.md), and [limitations](docs/limitations.md).

## Project status

This is an alpha reference implementation. The event protocol and challenge
schema will change before 1.0. A report is evidence about a declared test under
declared conditions, not a certification of overall system quality.

## License

Apache-2.0 is the proposed license. The repository currently contains a
short-form notice; insert the complete official license text before public
release.
