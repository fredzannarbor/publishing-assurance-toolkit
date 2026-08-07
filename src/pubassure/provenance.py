"""Tamper-evident, local-first provenance for expressive workflows."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
from typing import Any, Iterable, Iterator, Mapping
import uuid

from .canonical import canonical_bytes


PROTOCOL_VERSION = "pubassure-provenance/1.0-draft"
EVENT_DOMAIN = b"PUBASSURE-PROVENANCE-EVENT-v1\x00"
EVENT_TYPES = frozenset(
    {
        "request.captured",
        "source.captured",
        "artifact.snapshotted",
        "model.interaction",
        "human.instruction",
        "human.selection",
        "human.edit",
        "human.approval",
        "evaluation.recorded",
        "status.changed",
        "correction.recorded",
    }
)
HUMAN_EVENT_TYPES = frozenset(
    {"human.instruction", "human.selection", "human.edit", "human.approval"}
)
REQUIRED_FIELDS = frozenset(
    {
        "protocol_version",
        "project_id",
        "sequence",
        "event_id",
        "event_type",
        "recorded_at",
        "actor",
        "stage",
        "previous_event_hash",
        "caused_by",
        "inputs",
        "outputs",
        "details",
        "event_hash",
    }
)


class ProvenanceError(ValueError):
    """Raised when provenance is incomplete, stale, or altered."""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace(
        "+00:00", "Z"
    )


def _event_hash(event: Mapping[str, Any]) -> str:
    unsigned = dict(event)
    unsigned.pop("event_hash", None)
    return hashlib.sha256(EVENT_DOMAIN + canonical_bytes(unsigned)).hexdigest()


def _load_events(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    raw = path.read_bytes()
    if raw and not raw.endswith(b"\n"):
        raise ProvenanceError(f"ledger is not LF-terminated: {path}")
    events: list[dict[str, Any]] = []
    for line_number, line in enumerate(raw.decode("utf-8").splitlines(), start=1):
        try:
            event = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ProvenanceError(
                f"invalid event at line {line_number}: {exc}"
            ) from exc
        if not isinstance(event, dict) or canonical_bytes(event) != line.encode("utf-8"):
            raise ProvenanceError(f"noncanonical event at line {line_number}")
        events.append(event)
    return events


def verify_events(events: Iterable[Mapping[str, Any]]) -> str | None:
    """Verify an event chain and return its head hash."""
    previous: str | None = None
    seen_ids: set[str] = set()
    project_id: str | None = None
    for sequence, raw_event in enumerate(events):
        event = dict(raw_event)
        if set(event) != REQUIRED_FIELDS:
            raise ProvenanceError(f"event {sequence} has invalid envelope fields")
        if event["protocol_version"] != PROTOCOL_VERSION:
            raise ProvenanceError(f"event {sequence} has an unsupported protocol")
        if project_id is None:
            project_id = event["project_id"]
        if event["project_id"] != project_id:
            raise ProvenanceError(f"event {sequence} changes project_id")
        if event["sequence"] != sequence:
            raise ProvenanceError(f"event {sequence} is out of sequence")
        if event["event_id"] in seen_ids:
            raise ProvenanceError(f"event {sequence} reuses an event_id")
        seen_ids.add(event["event_id"])
        if event["event_type"] not in EVENT_TYPES:
            raise ProvenanceError(f"event {sequence} has an unsupported type")
        if event["previous_event_hash"] != previous:
            raise ProvenanceError(f"event {sequence} does not bind its predecessor")
        actor = event["actor"]
        if not isinstance(actor, dict) or not actor.get("actor_id"):
            raise ProvenanceError(f"event {sequence} has no identified actor")
        if event["event_type"] in HUMAN_EVENT_TYPES:
            if actor.get("class") != "human":
                raise ProvenanceError(f"event {sequence} is not attributed to a human")
            if not event["inputs"]:
                raise ProvenanceError(
                    f"event {sequence} lacks an exact contribution artifact"
                )
            if not event["details"].get("effect"):
                raise ProvenanceError(f"event {sequence} does not state its effect")
        if event["event_type"] == "human.selection":
            if not event["details"].get("alternatives") or not event["details"].get(
                "selected"
            ):
                raise ProvenanceError(
                    f"event {sequence} does not preserve alternatives and selection"
                )
        actual = _event_hash(event)
        if event["event_hash"] != actual:
            raise ProvenanceError(f"event {sequence} hash mismatch")
        previous = actual
    return previous


def certificate_from_events(
    events: Iterable[Mapping[str, Any]],
    *,
    public_project_name: str,
    claims: list[str] | None = None,
) -> dict[str, Any]:
    """Summarize an already-loaded chain without requiring filesystem access."""
    materialized = [dict(event) for event in events]
    head = verify_events(materialized)
    counts: dict[str, int] = {}
    for event in materialized:
        counts[event["event_type"]] = counts.get(event["event_type"], 0) + 1
    project_ids = {event["project_id"] for event in materialized}
    return {
        "certificate_version": "pubassure-certificate/1.0-draft",
        "project_name": public_project_name,
        "project_id": next(iter(project_ids), "empty"),
        "event_count": len(materialized),
        "event_type_counts": counts,
        "chain_head": head,
        "claims": claims or [],
        "generated_at": utc_now(),
        "disclaimer": (
            "This certificate summarizes a self-maintained evidence chain. "
            "It does not establish identity, authorship, ownership, originality, "
            "legal compliance, or third-party certification."
        ),
    }


@contextmanager
def _portable_lock(path: Path, timeout_seconds: int = 10) -> Iterator[None]:
    """Coordinate appenders using an adjacent, exclusive lock file."""
    lock_path = path.with_suffix(path.suffix + ".lock")
    deadline = time.monotonic() + timeout_seconds
    descriptor: int | None = None
    while descriptor is None:
        try:
            descriptor = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(descriptor, f"{os.getpid()}\n".encode("ascii"))
        except FileExistsError:
            if time.monotonic() >= deadline:
                raise ProvenanceError(f"timed out waiting for ledger lock: {lock_path}")
            time.sleep(0.05)
    try:
        yield
    finally:
        os.close(descriptor)
        try:
            lock_path.unlink()
        except FileNotFoundError:
            pass


class ProvenanceLedger:
    """A project-scoped hash chain plus content-addressed artifact store."""

    def __init__(self, root: Path | str, project_id: str) -> None:
        if not project_id.strip():
            raise ProvenanceError("project_id must not be empty")
        self.root = Path(root).expanduser().resolve()
        self.project_id = project_id
        self.events_path = self.root / "events.jsonl"
        self.artifact_root = self.root / "artifacts" / "sha256"

    def store_bytes(
        self,
        data: bytes,
        *,
        artifact_id: str,
        role: str,
        media_type: str,
        encoding: str | None = None,
    ) -> dict[str, Any]:
        digest = hashlib.sha256(data).hexdigest()
        destination = self.artifact_root / digest
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists() and destination.read_bytes() != data:
            raise ProvenanceError("content-addressed path contains different bytes")
        if not destination.exists():
            with tempfile.NamedTemporaryFile(
                dir=destination.parent, delete=False
            ) as stream:
                stream.write(data)
                candidate = Path(stream.name)
            os.replace(candidate, destination)
        descriptor: dict[str, Any] = {
            "artifact_id": artifact_id,
            "role": role,
            "sha256": digest,
            "bytes": len(data),
            "media_type": media_type,
            "storage": f"artifacts/sha256/{digest}",
        }
        if encoding:
            descriptor["encoding"] = encoding
        return descriptor

    def store_text(self, text: str, *, artifact_id: str, role: str) -> dict[str, Any]:
        return self.store_bytes(
            text.encode("utf-8"),
            artifact_id=artifact_id,
            role=role,
            media_type="text/plain; charset=utf-8",
            encoding="utf-8",
        )

    def store_file(self, path: Path | str, *, artifact_id: str, role: str) -> dict[str, Any]:
        source = Path(path)
        return self.store_bytes(
            source.read_bytes(),
            artifact_id=artifact_id,
            role=role,
            media_type="application/octet-stream",
        )

    def events(self) -> list[dict[str, Any]]:
        return _load_events(self.events_path)

    def append(
        self,
        event_type: str,
        *,
        actor: Mapping[str, Any],
        stage: str,
        inputs: list[Mapping[str, Any]] | None = None,
        outputs: list[Mapping[str, Any]] | None = None,
        details: Mapping[str, Any] | None = None,
        caused_by: list[str] | None = None,
        recorded_at: str | None = None,
    ) -> dict[str, Any]:
        if event_type not in EVENT_TYPES:
            raise ProvenanceError(f"unsupported event type: {event_type}")
        self.events_path.parent.mkdir(parents=True, exist_ok=True)
        with _portable_lock(self.events_path):
            existing = _load_events(self.events_path)
            previous = verify_events(existing)
            if existing and existing[0]["project_id"] != self.project_id:
                raise ProvenanceError("ledger project_id does not match this instance")
            event: dict[str, Any] = {
                "protocol_version": PROTOCOL_VERSION,
                "project_id": self.project_id,
                "sequence": len(existing),
                "event_id": f"urn:uuid:{uuid.uuid4()}",
                "event_type": event_type,
                "recorded_at": recorded_at or utc_now(),
                "actor": dict(actor),
                "stage": stage,
                "previous_event_hash": previous,
                "caused_by": caused_by or [],
                "inputs": [dict(item) for item in (inputs or [])],
                "outputs": [dict(item) for item in (outputs or [])],
                "details": dict(details or {}),
                "event_hash": "",
            }
            event["event_hash"] = _event_hash(event)
            verify_events([*existing, event])
            with self.events_path.open("a", encoding="utf-8", newline="\n") as stream:
                stream.write(canonical_bytes(event).decode("utf-8") + "\n")
                stream.flush()
                os.fsync(stream.fileno())
            return event

    def record_human_contribution(
        self,
        event_type: str,
        *,
        actor_id: str,
        exact_text: str,
        effect: str,
        stage: str,
        alternatives: list[str] | None = None,
        selected: str | None = None,
        rationale: str | None = None,
    ) -> dict[str, Any]:
        if event_type not in HUMAN_EVENT_TYPES:
            raise ProvenanceError(
                "record_human_contribution requires a human event type"
            )
        artifact = self.store_text(
            exact_text,
            artifact_id=f"artifact:human-{uuid.uuid4()}",
            role="human-expression-exact",
        )
        details: dict[str, Any] = {"effect": effect}
        if alternatives is not None:
            details["alternatives"] = alternatives
        if selected is not None:
            details["selected"] = selected
        if rationale is not None:
            details["rationale"] = rationale
        return self.append(
            event_type,
            actor={"actor_id": actor_id, "class": "human"},
            stage=stage,
            inputs=[artifact],
            details=details,
        )

    def verify(self) -> str | None:
        return verify_events(self.events())

    def certificate(
        self,
        *,
        public_project_name: str,
        claims: list[str] | None = None,
    ) -> dict[str, Any]:
        """Create a privacy-minimized public summary, not a legal attestation."""
        return certificate_from_events(
            self.events(), public_project_name=public_project_name, claims=claims
        )
