from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

from pubassure.evaluation import EvaluationError, load_json, score_submission
from pubassure.runner import run_adapter, score_from_files


ROOT = Path(__file__).resolve().parents[1]


class EvaluationTests(unittest.TestCase):
    def test_example_classification_passes(self) -> None:
        challenge = load_json(ROOT / "challenges/classification/genre-mini.json")
        submission_path = ROOT / "examples/submissions/genre-mini.json"
        submission = load_json(submission_path)
        report = score_submission(
            challenge, submission, submission_root=submission_path.parent
        )
        self.assertEqual(report["verdict"], "pass")
        self.assertEqual(report["score"]["basis_points"], 10000)

    def test_example_repair_produces_reports_and_certificate(self) -> None:
        challenge = ROOT / "challenges/repair/ocr-mini.json"
        submission = ROOT / "examples/submissions/repair-mini/submission.json"
        with tempfile.TemporaryDirectory() as directory:
            report = score_from_files(challenge, submission, directory)
            output = Path(directory)
            self.assertEqual(report["verdict"], "pass")
            self.assertTrue((output / "report.json").is_file())
            self.assertTrue((output / "report.html").is_file())
            self.assertTrue((output / "certificate.json").is_file())
            self.assertTrue((output / "provenance/events.jsonl").is_file())

    def test_output_path_cannot_escape_submission_directory(self) -> None:
        challenge = load_json(ROOT / "challenges/repair/ocr-mini.json")
        submission = {
            "schema_version": "pubassure-submission/1.0-draft",
            "challenge_id": challenge["id"],
            "system": {"name": "unsafe", "version": "1"},
            "outputs": [
                {"id": "repaired-text", "path": "../outside.txt", "media_type": "text/plain"}
            ],
        }
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(EvaluationError, "escapes"):
                score_submission(challenge, submission, submission_root=directory)

    def test_adapter_does_not_receive_answer_key(self) -> None:
        challenge = ROOT / "challenges/classification/genre-mini.json"
        adapter_source = '''
import argparse
import json
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--request", type=Path, required=True)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
request = json.loads(args.request.read_text(encoding="utf-8"))
assert "checks" not in request["challenge"]
submission = {
    "schema_version": "pubassure-submission/1.0-draft",
    "challenge_id": request["challenge"]["id"],
    "system": {"name": "test adapter", "version": "1"},
    "outputs": [],
    "predictions": {
        "item-1": "science", "item-2": "fiction", "item-3": "practical",
        "item-4": "history", "item-5": "science", "item-6": "fiction"
    }
}
(args.output / "submission.json").write_text(json.dumps(submission), encoding="utf-8")
'''
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            adapter = root / "adapter.py"
            adapter.write_text(adapter_source, encoding="utf-8")
            report = run_adapter(
                challenge,
                f'"{sys.executable}" "{adapter}"',
                root / "run",
            )
            self.assertEqual(report["verdict"], "pass")


if __name__ == "__main__":
    unittest.main()
