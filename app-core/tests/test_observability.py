"""Observability events and redaction."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from ptgen.observability import EventRecorder, EventStatus, Stage

SCHEMA = json.loads((Path(__file__).resolve().parents[1] / "schemas" / "observation-event.schema.json").read_text(encoding="utf-8"))


class TestObservationEvents(unittest.TestCase):
    def test_events_validate_against_schema(self):
        recorder = EventRecorder(job_id="JOB-1", correlation_id="CORR-1")
        recorder.emit(Stage.REQUIREMENTS, EventStatus.STARTED)
        recorder.emit(Stage.REQUIREMENTS, EventStatus.COMPLETED, 12.3456, {"devices": 3})
        validator = Draft202012Validator(SCHEMA)
        for event in recorder.to_dicts():
            errors = list(validator.iter_errors(event))
            self.assertEqual(errors, [], [error.message for error in errors])

    def test_ids_and_timestamps(self):
        recorder = EventRecorder(job_id="JOB-1", correlation_id="CORR-1")
        first = recorder.emit(Stage.IR_VALIDATION, EventStatus.COMPLETED)
        second = recorder.emit(Stage.VALIDATION, EventStatus.BLOCKED)
        self.assertNotEqual(first.event_id, second.event_id)
        self.assertEqual(first.job_id, "JOB-1")
        self.assertRegex(first.timestamp, r"^\d{4}-\d{2}-\d{2}T.*Z$")

    def test_duration_rounding(self):
        recorder = EventRecorder()
        event = recorder.emit(Stage.EXPORT, EventStatus.BLOCKED, 1.23456)
        self.assertEqual(event.duration_ms, 1.235)

    def test_secret_in_details_is_redacted(self):
        recorder = EventRecorder()
        recorder.emit(Stage.CONFIGURATION, EventStatus.COMPLETED, details={"password": "hunter2", "note": "token=abc123"})
        payload = json.dumps(recorder.to_dicts())
        self.assertNotIn("hunter2", payload)
        self.assertNotIn("abc123", payload)
        self.assertIn("<redacted>", payload)

    def test_append_only(self):
        recorder = EventRecorder()
        recorder.emit(Stage.REQUIREMENTS, EventStatus.STARTED)
        events = recorder.events
        events.clear()
        self.assertEqual(len(recorder.events), 1)


if __name__ == "__main__":
    unittest.main()
