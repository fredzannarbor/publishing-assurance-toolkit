from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from pubassure.provenance import ProvenanceError, ProvenanceLedger


class ProvenanceTests(unittest.TestCase):
    def test_human_selection_binds_exact_expression(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            ledger = ProvenanceLedger(Path(directory) / "ledger", "project:test")
            event = ledger.record_human_contribution(
                "human.selection",
                actor_id="human:editor-01",
                exact_text="Choose the second premise.",
                effect="The second premise controls the next draft.",
                stage="ideation",
                alternatives=["Premise A", "Premise B"],
                selected="Premise B",
            )
            self.assertEqual(ledger.verify(), event["event_hash"])
            artifact = ledger.root / event["inputs"][0]["storage"]
            self.assertEqual(artifact.read_text(encoding="utf-8"), "Choose the second premise.")

    def test_tampering_is_detected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            ledger = ProvenanceLedger(Path(directory) / "ledger", "project:test")
            ledger.append(
                "status.changed",
                actor={"actor_id": "system:test", "class": "software"},
                stage="drafting",
                details={"from": "queued", "to": "running"},
            )
            line = json.loads(ledger.events_path.read_text(encoding="utf-8"))
            line["details"]["to"] = "complete"
            ledger.events_path.write_text(
                json.dumps(line, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ProvenanceError, "hash mismatch"):
                ledger.verify()

    def test_public_certificate_omits_exact_text(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            ledger = ProvenanceLedger(Path(directory) / "ledger", "project:test")
            ledger.record_human_contribution(
                "human.edit",
                actor_id="human:editor-01",
                exact_text="Private unpublished sentence.",
                effect="Replaces paragraph three.",
                stage="editing",
            )
            certificate = ledger.certificate(public_project_name="Public title")
            self.assertNotIn("Private unpublished sentence", json.dumps(certificate))
            self.assertEqual(certificate["event_count"], 1)


if __name__ == "__main__":
    unittest.main()

