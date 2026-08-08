# Integration surfaces

All three interfaces use the same challenge, submission, report, certificate,
and provenance contracts. Choosing an interface does not change the meaning of
a result.

## Hosted MCP

Endpoint: `https://bigfivekiller.online/mcp/pubassure`

Use hosted MCP for discovery, demonstrations, public benchmark inputs, and
nonconfidential self-reports. The tools are read-only and stateless. Inline
artifacts are written only to an ephemeral temporary directory for scoring and
are removed before the response is returned.

The service implements MCP Streamable HTTP with the current stateless protocol
and a minimal legacy initialization path. Its public tools are documented in
`skills/publishing-assurance/references/mcp-tools.md`.

Do not send confidential manuscripts, personal data, private prompts, or
unpublished provenance to a server you do not control. Run the code locally.

## Portable agent skill

The canonical skill lives at `skills/publishing-assurance`. Do not fork its
instructions per vendor.

- Codex reads `SKILL.md` and `agents/openai.yaml`.
- Claude reads the same `SKILL.md`; `.mcp.json` configures the remote server.
- Gemini CLI can discover the skill and can install the repository as an
  extension through `gemini-extension.json` and `GEMINI.md`.

Install a copy:

```bash
python scripts/install_agent_skill.py codex
python scripts/install_agent_skill.py claude
python scripts/install_agent_skill.py gemini --scope project
```

The skill's dependency-free `remote_client.py` is a fallback for environments
that can execute Python but cannot register an MCP server.

## Python and CLI

Local code is the complete and privacy-preferred surface.

```python
from pubassure import ChallengeRegistry, ProvenanceLedger
from pubassure.runner import score_from_files

registry = ChallengeRegistry("challenges")
task = registry.get_public("repair.ocr-mini.v1")

report = score_from_files(
    "challenges/repair/ocr-mini.json",
    "submission/submission.json",
    "runs/repair",
)

ledger = ProvenanceLedger("private-ledger", "project:book-001")
ledger.record_human_contribution(
    "human.approval",
    actor_id="human:publisher-01",
    exact_text="Approve this version for the next production stage.",
    effect="The reviewed version becomes the authorized production input.",
    stage="approval",
)
```

CLI equivalents:

```bash
pubassure challenge list
pubassure challenge show repair.ocr-mini.v1
pubassure score --challenge challenge.json --submission submission.json --output run
pubassure provenance verify --ledger private-ledger --project-id project:book-001
```
