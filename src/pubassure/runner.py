"""Invoke a system adapter and score the resulting submission."""

from __future__ import annotations

import json
from pathlib import Path
import shlex
import subprocess
from typing import Any, Mapping

from .evaluation import load_json, score_submission, validate_challenge
from .provenance import ProvenanceLedger
from .reporting import write_report


def score_from_files(
    challenge_path: Path | str,
    submission_path: Path | str,
    output_dir: Path | str,
) -> dict[str, Any]:
    challenge = load_json(challenge_path)
    submission_file = Path(submission_path).resolve()
    submission = load_json(submission_file)
    report = score_submission(
        challenge, submission, submission_root=submission_file.parent
    )
    output = Path(output_dir)
    write_report(report, output)
    ledger = ProvenanceLedger(output / "provenance", f"evaluation:{challenge['id']}")
    report_artifact = ledger.store_file(
        output / "report.json", artifact_id="evaluation-report", role="report"
    )
    ledger.append(
        "evaluation.recorded",
        actor={"actor_id": "system:pubassure", "class": "software"},
        stage="scoring",
        outputs=[report_artifact],
        details={
            "challenge_id": challenge["id"],
            "verdict": report["verdict"],
            "score_basis_points": report["score"]["basis_points"],
        },
    )
    certificate = ledger.certificate(
        public_project_name=f"Evaluation: {challenge['title']}",
        claims=["The report bytes are bound to the recorded chain head."],
    )
    (output / "certificate.json").write_text(
        json.dumps(certificate, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return report


def run_adapter(
    challenge_path: Path | str,
    adapter_command: str,
    output_dir: Path | str,
    *,
    timeout_seconds: int = 3600,
) -> dict[str, Any]:
    challenge = load_json(challenge_path)
    validate_challenge(challenge)
    output = Path(output_dir).resolve()
    output.mkdir(parents=True, exist_ok=True)
    request_path = output / "request.json"
    request: Mapping[str, Any] = {
        "request_version": "pubassure-adapter-request/1.0-draft",
        "challenge": {
            "id": challenge["id"],
            "title": challenge["title"],
            "task_type": challenge["task_type"],
            "input": challenge["input"],
        },
        "challenge_root": str(Path(challenge_path).resolve().parent),
    }
    request_path.write_text(
        json.dumps(request, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    command = [
        *shlex.split(adapter_command),
        "--request",
        str(request_path),
        "--output",
        str(output),
    ]
    completed = subprocess.run(
        command,
        cwd=output,
        check=False,
        capture_output=True,
        text=True,
        timeout=timeout_seconds,
    )
    (output / "adapter.stdout.txt").write_text(completed.stdout, encoding="utf-8")
    (output / "adapter.stderr.txt").write_text(completed.stderr, encoding="utf-8")
    if completed.returncode:
        raise RuntimeError(f"adapter exited with status {completed.returncode}")
    submission_path = output / "submission.json"
    if not submission_path.is_file():
        raise RuntimeError("adapter did not create submission.json")
    return score_from_files(challenge_path, submission_path, output)
