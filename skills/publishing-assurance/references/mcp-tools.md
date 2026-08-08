# MCP tools

Endpoint: `https://bigfivekiller.online/mcp/pubassure`

## Tools

- `publishing_assurance_info`: explain capabilities, limitations, and interfaces.
- `list_publishing_challenges`: list public challenge identifiers.
- `get_publishing_challenge`: retrieve public task input without scoring rules.
- `evaluate_publishing_submission`: score inline text artifacts without server
  persistence. Use only for nonconfidential material.
- `verify_provenance_chain`: verify public or redacted events. Prefer the local
  SDK for a private ledger.

## Safe invocation sequence

1. Call `list_publishing_challenges`.
2. Call `get_publishing_challenge` with the selected identifier.
3. Fix the system output and disclosures before evaluation.
4. Ask for explicit approval before transmitting unpublished or personally
   identifying content. If approval is absent, use the local interface.
5. Call `evaluate_publishing_submission` with the submission object and a map of
   text artifact identifiers to their contents.
6. Preserve the complete returned report.

The hosted service is stateless and does not retain submissions, but network
operators may still observe transport metadata. Do not equate nonretention with
confidentiality.
