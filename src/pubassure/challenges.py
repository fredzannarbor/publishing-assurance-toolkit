"""Challenge discovery and privacy-safe inline evaluation."""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import tempfile
from typing import Any, Mapping

from .evaluation import EvaluationError, load_json, score_submission, validate_challenge


def default_challenge_dir() -> Path:
    configured = os.environ.get("PUBASSURE_CHALLENGE_DIR")
    if configured:
        return Path(configured).expanduser().resolve()
    source_checkout = Path(__file__).resolve().parents[2] / "challenges"
    if source_checkout.is_dir():
        return source_checkout
    raise EvaluationError(
        "challenge directory not found; set PUBASSURE_CHALLENGE_DIR"
    )


class ChallengeRegistry:
    """Load versioned challenges from a directory without exposing answer keys."""

    def __init__(self, root: Path | str | None = None) -> None:
        self.root = Path(root).resolve() if root else default_challenge_dir()

    def _all(self) -> dict[str, tuple[Path, dict[str, Any]]]:
        found: dict[str, tuple[Path, dict[str, Any]]] = {}
        for path in sorted(self.root.rglob("*.json")):
            challenge = load_json(path)
            validate_challenge(challenge)
            challenge_id = challenge["id"]
            if challenge_id in found:
                raise EvaluationError(f"duplicate challenge id: {challenge_id}")
            found[challenge_id] = (path, challenge)
        return found

    def list_public(self) -> list[dict[str, str]]:
        return [
            {
                "id": challenge_id,
                "title": challenge["title"],
                "task_type": challenge["task_type"],
                "schema_version": challenge["schema_version"],
            }
            for challenge_id, (_, challenge) in self._all().items()
        ]

    def get_full(self, challenge_id: str) -> tuple[Path, dict[str, Any]]:
        try:
            return self._all()[challenge_id]
        except KeyError as exc:
            raise EvaluationError(f"unknown challenge id: {challenge_id}") from exc

    def get_public(self, challenge_id: str) -> dict[str, Any]:
        _, challenge = self.get_full(challenge_id)
        return {
            "schema_version": challenge["schema_version"],
            "id": challenge["id"],
            "title": challenge["title"],
            "task_type": challenge["task_type"],
            "input": copy.deepcopy(challenge["input"]),
        }

    def score_inline(
        self,
        challenge_id: str,
        submission: Mapping[str, Any],
        artifacts: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Score text artifacts in an ephemeral directory and retain nothing."""
        _, challenge = self.get_full(challenge_id)
        prepared = copy.deepcopy(dict(submission))
        inline = dict(artifacts or {})
        with tempfile.TemporaryDirectory(prefix="pubassure-inline-") as directory:
            root = Path(directory)
            outputs: list[dict[str, str]] = []
            for artifact_id, raw in inline.items():
                if not isinstance(artifact_id, str) or not artifact_id:
                    raise EvaluationError("inline artifact ids must be non-empty strings")
                if isinstance(raw, str):
                    text = raw
                    media_type = "text/plain; charset=utf-8"
                elif isinstance(raw, Mapping) and isinstance(raw.get("text"), str):
                    text = raw["text"]
                    media_type = str(
                        raw.get("media_type") or "text/plain; charset=utf-8"
                    )
                else:
                    raise EvaluationError(
                        f"inline artifact {artifact_id} must be text or an object with text"
                    )
                safe_name = f"artifact-{len(outputs):04d}.txt"
                (root / safe_name).write_text(text, encoding="utf-8")
                outputs.append(
                    {"id": artifact_id, "path": safe_name, "media_type": media_type}
                )
            if inline:
                prepared["outputs"] = outputs
            report = score_submission(challenge, prepared, submission_root=root)
        report["execution_mode"] = "remote-inline-ephemeral"
        report["retention"] = "No submission or artifact persistence by pubassure."
        return report

