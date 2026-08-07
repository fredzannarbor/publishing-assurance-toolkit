"""Command-line interface for provenance and evaluation workflows."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from .audit import scan_tree
from .challenges import ChallengeRegistry
from .evaluation import load_json, validate_challenge
from .provenance import HUMAN_EVENT_TYPES, ProvenanceLedger
from .runner import run_adapter, score_from_files


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pubassure")
    commands = parser.add_subparsers(dest="command", required=True)

    challenge = commands.add_parser("challenge", help="challenge utilities")
    challenge_commands = challenge.add_subparsers(dest="challenge_command", required=True)
    validate = challenge_commands.add_parser("validate", help="validate a challenge")
    validate.add_argument("path", type=Path)
    list_challenges = challenge_commands.add_parser("list", help="list public challenges")
    list_challenges.add_argument("--challenge-dir", type=Path)
    show_challenge = challenge_commands.add_parser("show", help="show public challenge input")
    show_challenge.add_argument("challenge_id")
    show_challenge.add_argument("--challenge-dir", type=Path)

    score = commands.add_parser("score", help="score an existing submission")
    score.add_argument("--challenge", type=Path, required=True)
    score.add_argument("--submission", type=Path, required=True)
    score.add_argument("--output", type=Path, required=True)

    run = commands.add_parser("run", help="invoke an adapter and score its output")
    run.add_argument("--challenge", type=Path, required=True)
    run.add_argument("--adapter", required=True)
    run.add_argument("--output", type=Path, required=True)
    run.add_argument("--timeout", type=int, default=3600)

    provenance = commands.add_parser("provenance", help="manage a provenance ledger")
    provenance_commands = provenance.add_subparsers(
        dest="provenance_command", required=True
    )
    add_human = provenance_commands.add_parser(
        "add-human", help="record an exact human contribution"
    )
    add_human.add_argument("--ledger", type=Path, required=True)
    add_human.add_argument("--project-id", required=True)
    add_human.add_argument("--event-type", choices=sorted(HUMAN_EVENT_TYPES), required=True)
    add_human.add_argument("--actor-id", required=True)
    add_human.add_argument("--text-file", type=Path, required=True)
    add_human.add_argument("--effect", required=True)
    add_human.add_argument("--stage", required=True)
    add_human.add_argument("--alternative", action="append")
    add_human.add_argument("--selected")
    add_human.add_argument("--rationale")

    verify = provenance_commands.add_parser("verify", help="verify a ledger")
    verify.add_argument("--ledger", type=Path, required=True)
    verify.add_argument("--project-id", required=True)

    certificate = provenance_commands.add_parser(
        "certificate", help="write a privacy-minimized certificate"
    )
    certificate.add_argument("--ledger", type=Path, required=True)
    certificate.add_argument("--project-id", required=True)
    certificate.add_argument("--project-name", required=True)
    certificate.add_argument("--claim", action="append")
    certificate.add_argument("--output", type=Path, required=True)

    audit = commands.add_parser("audit-release", help="scan a tree before publication")
    audit.add_argument("path", type=Path, nargs="?", default=Path.cwd())
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "challenge":
        if args.challenge_command == "validate":
            validate_challenge(load_json(args.path))
            print(f"valid: {args.path}")
            return 0
        registry = ChallengeRegistry(args.challenge_dir)
        value = (
            registry.list_public()
            if args.challenge_command == "list"
            else registry.get_public(args.challenge_id)
        )
        print(json.dumps(value, ensure_ascii=False, indent=2))
        return 0
    if args.command == "score":
        report = score_from_files(args.challenge, args.submission, args.output)
        print(json.dumps(report["score"], indent=2))
        return 0 if report["verdict"] == "pass" else 1
    if args.command == "run":
        report = run_adapter(
            args.challenge, args.adapter, args.output, timeout_seconds=args.timeout
        )
        print(json.dumps(report["score"], indent=2))
        return 0 if report["verdict"] == "pass" else 1
    if args.command == "provenance":
        ledger = ProvenanceLedger(args.ledger, args.project_id)
        if args.provenance_command == "add-human":
            event = ledger.record_human_contribution(
                args.event_type,
                actor_id=args.actor_id,
                exact_text=args.text_file.read_text(encoding="utf-8"),
                effect=args.effect,
                stage=args.stage,
                alternatives=args.alternative,
                selected=args.selected,
                rationale=args.rationale,
            )
            print(event["event_hash"])
            return 0
        if args.provenance_command == "verify":
            print(ledger.verify() or "empty ledger")
            return 0
        if args.provenance_command == "certificate":
            value = ledger.certificate(
                public_project_name=args.project_name, claims=args.claim
            )
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(
                json.dumps(value, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            print(args.output)
            return 0
    if args.command == "audit-release":
        findings = scan_tree(args.path)
        for finding in findings:
            print(
                f"{finding.path}:{finding.line}: {finding.rule}: {finding.excerpt}",
                file=sys.stderr,
            )
        if findings:
            print(f"release audit failed: {len(findings)} finding(s)", file=sys.stderr)
            return 1
        print("release audit passed")
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
