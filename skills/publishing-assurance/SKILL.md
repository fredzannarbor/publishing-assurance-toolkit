---
name: publishing-assurance
description: Records tamper-evident creative provenance and evaluates generative publishing systems with generation, classification, and repair challenges. Use when an author, publisher, researcher, or software vendor asks to document human expressive contributions, verify a provenance chain, run a publishing benchmark, score a system submission, compare publishing-system performance, or generate an assurance report.
---

# Publishing Assurance

Use one of three interfaces to produce inspectable evidence about a publishing
workflow: configured MCP tools, the local `pubassure` CLI, or the Python SDK.

## Choose the interface

1. Prefer the local CLI or SDK for unpublished manuscripts, private prompts,
   personal data, or confidential provenance.
2. Use the hosted MCP tools for public/synthetic challenges and nonconfidential
   submissions. Never send sensitive content merely for convenience.
3. If MCP tools are unavailable, run `scripts/remote_client.py` for public work.
4. Read `references/code-api.md` when integrating software. Read
   `references/mcp-tools.md` when invoking or configuring MCP.

## Evaluate a publishing system

1. List challenges, then select the task family requested by the user:
   generation, classification, or repair.
2. Retrieve only the public challenge input. Do not expose or infer evaluator
   answer keys before the submission is fixed.
3. Capture the system name, version, execution conditions, human intervention,
   and disclosures.
4. Run the system and preserve its output bytes unchanged.
5. Score the submission with `pubassure score`, the Python SDK, or
   `evaluate_publishing_submission`.
6. Report individual failures, artifact hashes, execution conditions, and
   limitations. Do not present an aggregate score as proof of publication
   readiness, originality, safety, or legal compliance.

## Record human expressive contributions

1. Create a local ledger for the work.
2. Record exact human instructions, selections, edits, or approvals with a
   pseudonymous actor identifier and a specific effect on the work.
3. For a selection, preserve the alternatives and the selected alternative.
4. Verify the chain before generating a certificate.
5. Publish only a privacy-reviewed certificate. Keep the event ledger and
   content-addressed artifacts private unless the user explicitly approves
   disclosure.

## Interpret results

- Separate deterministic measurements from human ratings.
- Identify whether evaluation was self-run or independently executed.
- State the exact challenge and version.
- Treat provenance as evidence of recorded activity, not proof of identity,
  authorship, ownership, originality, or truthfulness.
- Recommend correction and re-evaluation when checks fail; never edit evidence
  to manufacture a passing result.

