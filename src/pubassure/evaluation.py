"""Portable challenge validation and deterministic submission scoring."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from typing import Any, Mapping


CHALLENGE_VERSION = "pubassure-challenge/1.0-draft"
SUBMISSION_VERSION = "pubassure-submission/1.0-draft"
REPORT_VERSION = "pubassure-report/1.0-draft"
TASK_TYPES = frozenset({"generation", "classification", "repair"})
CHECK_TYPES = frozenset(
    {
        "artifact_exists",
        "word_count_between",
        "required_headings",
        "forbidden_patterns",
        "exact_match_accuracy",
        "repair_assertions",
    }
)


class EvaluationError(ValueError):
    """Raised for invalid challenge or submission data."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace(
        "+00:00", "Z"
    )


def load_json(path: Path | str) -> dict[str, Any]:
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise EvaluationError(f"expected a JSON object: {path}")
    return value


def validate_challenge(challenge: Mapping[str, Any]) -> None:
    required = {"schema_version", "id", "title", "task_type", "input", "checks"}
    missing = sorted(required - set(challenge))
    if missing:
        raise EvaluationError(f"challenge missing fields: {', '.join(missing)}")
    if challenge["schema_version"] != CHALLENGE_VERSION:
        raise EvaluationError("unsupported challenge schema_version")
    if challenge["task_type"] not in TASK_TYPES:
        raise EvaluationError(f"unsupported task_type: {challenge['task_type']}")
    if not isinstance(challenge["input"], dict):
        raise EvaluationError("challenge input must be an object")
    if not isinstance(challenge["checks"], list) or not challenge["checks"]:
        raise EvaluationError("challenge checks must be a non-empty list")
    ids: set[str] = set()
    for index, check in enumerate(challenge["checks"]):
        if not isinstance(check, dict):
            raise EvaluationError(f"check {index} must be an object")
        if not check.get("id") or check["id"] in ids:
            raise EvaluationError(f"check {index} has a missing or duplicate id")
        ids.add(check["id"])
        if check.get("type") not in CHECK_TYPES:
            raise EvaluationError(f"unsupported check type: {check.get('type')}")
        if not isinstance(check.get("points"), int) or check["points"] <= 0:
            raise EvaluationError(f"check {check['id']} points must be a positive integer")


def validate_submission(
    submission: Mapping[str, Any], challenge: Mapping[str, Any]
) -> None:
    if submission.get("schema_version") != SUBMISSION_VERSION:
        raise EvaluationError("unsupported submission schema_version")
    if submission.get("challenge_id") != challenge["id"]:
        raise EvaluationError("submission challenge_id does not match challenge")
    system = submission.get("system")
    if not isinstance(system, dict) or not system.get("name") or not system.get(
        "version"
    ):
        raise EvaluationError("submission system requires name and version")
    outputs = submission.get("outputs", [])
    if not isinstance(outputs, list):
        raise EvaluationError("submission outputs must be a list")


def _artifact_map(
    submission: Mapping[str, Any], submission_root: Path
) -> dict[str, Path]:
    root = submission_root.resolve()
    artifacts: dict[str, Path] = {}
    for output in submission.get("outputs", []):
        if not isinstance(output, dict) or not output.get("id") or not output.get("path"):
            raise EvaluationError("every output requires id and path")
        candidate = (root / output["path"]).resolve()
        if candidate != root and root not in candidate.parents:
            raise EvaluationError(f"output escapes submission directory: {output['path']}")
        artifacts[output["id"]] = candidate
    return artifacts


def _words(text: str) -> int:
    return len(re.findall(r"\b[\w’'-]+\b", text, re.UNICODE))


def _read_text(artifacts: Mapping[str, Path], artifact_id: str) -> str:
    path = artifacts.get(artifact_id)
    if path is None or not path.is_file():
        return ""
    return path.read_text(encoding="utf-8", errors="replace")


def _score_check(
    check: Mapping[str, Any],
    submission: Mapping[str, Any],
    artifacts: Mapping[str, Path],
) -> dict[str, Any]:
    kind = check["type"]
    maximum = check["points"]
    passed = False
    observations: dict[str, Any] = {}

    if kind == "artifact_exists":
        path = artifacts.get(check["artifact"])
        passed = bool(path and path.is_file() and path.stat().st_size > 0)
        observations = {
            "artifact": check["artifact"],
            "bytes": path.stat().st_size if path and path.is_file() else 0,
        }
    elif kind == "word_count_between":
        count = _words(_read_text(artifacts, check["artifact"]))
        minimum = int(check.get("minimum", 0))
        maximum_words = int(check.get("maximum", 2**63 - 1))
        passed = minimum <= count <= maximum_words
        observations = {"words": count, "minimum": minimum, "maximum": maximum_words}
    elif kind == "required_headings":
        text = _read_text(artifacts, check["artifact"])
        required = [str(item) for item in check.get("headings", [])]
        missing = [heading for heading in required if heading.casefold() not in text.casefold()]
        passed = not missing
        observations = {"required": required, "missing": missing}
    elif kind == "forbidden_patterns":
        text = _read_text(artifacts, check["artifact"])
        matches = [
            pattern
            for pattern in check.get("patterns", [])
            if re.search(pattern, text, flags=re.IGNORECASE | re.MULTILINE)
        ]
        passed = not matches
        observations = {"matched_patterns": matches}
    elif kind == "exact_match_accuracy":
        expected = check.get("answers", {})
        predicted = submission.get(check.get("prediction_field", "predictions"), {})
        if not isinstance(expected, dict) or not isinstance(predicted, dict):
            raise EvaluationError("exact_match_accuracy requires answer and prediction objects")
        correct = sum(predicted.get(key) == value for key, value in expected.items())
        total = len(expected)
        minimum_basis_points = int(check.get("minimum_basis_points", 10_000))
        actual_basis_points = (correct * 10_000 // total) if total else 0
        passed = actual_basis_points >= minimum_basis_points
        observations = {
            "correct": correct,
            "total": total,
            "accuracy_basis_points": actual_basis_points,
            "minimum_basis_points": minimum_basis_points,
        }
    elif kind == "repair_assertions":
        text = _read_text(artifacts, check["artifact"])
        missing = [item for item in check.get("must_contain", []) if item not in text]
        forbidden = [item for item in check.get("must_not_contain", []) if item in text]
        passed = bool(text) and not missing and not forbidden
        observations = {"missing_required": missing, "remaining_defects": forbidden}

    return {
        "id": check["id"],
        "type": kind,
        "status": "pass" if passed else "fail",
        "points_awarded": maximum if passed else 0,
        "points_available": maximum,
        "measurement_mode": "deterministic",
        "observations": observations,
    }


def score_submission(
    challenge: Mapping[str, Any],
    submission: Mapping[str, Any],
    *,
    submission_root: Path | str,
) -> dict[str, Any]:
    validate_challenge(challenge)
    validate_submission(submission, challenge)
    root = Path(submission_root)
    artifacts = _artifact_map(submission, root)
    results = [_score_check(check, submission, artifacts) for check in challenge["checks"]]
    earned = sum(result["points_awarded"] for result in results)
    available = sum(result["points_available"] for result in results)
    hashes = {
        artifact_id: hashlib.sha256(path.read_bytes()).hexdigest()
        for artifact_id, path in artifacts.items()
        if path.is_file()
    }
    return {
        "report_version": REPORT_VERSION,
        "generated_at": _utc_now(),
        "challenge": {
            "id": challenge["id"],
            "title": challenge["title"],
            "task_type": challenge["task_type"],
        },
        "system": dict(submission["system"]),
        "execution": dict(submission.get("execution", {})),
        "score": {
            "points_awarded": earned,
            "points_available": available,
            "basis_points": earned * 10_000 // available,
        },
        "verdict": "pass" if all(item["status"] == "pass" for item in results) else "fail",
        "checks": results,
        "artifact_sha256": hashes,
        "human_ratings": list(submission.get("human_ratings", [])),
        "disclosures": list(submission.get("disclosures", [])),
        "limitations": [
            "This is a self-run evaluation under declared conditions.",
            "Deterministic checks measure only the properties stated in the challenge.",
            "Human ratings, when present, are disclosed observations rather than ground truth.",
        ],
    }

