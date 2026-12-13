from __future__ import annotations

import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from atmosync.alerts.alert_service import (
    AlertPolicy,
    AlertStateStore,
    evaluate_alert_candidates,
    run_alert_cycle,
)
from atmosync.runtime_env import load_local_environment
from atmosync.dashboard.server import create_alert_preview, create_dashboard_snapshot
from atmosync.orchestration.pipeline import PipelineConfig, execute_pipeline
from atmosync.streaming.kafka_consumer import inspect_events, validate_event
from atmosync.streaming.snowflake_loader import validate_loader_contract


class RecordingNotifier:
    name = "recording"

    def __init__(self) -> None:
        self.messages: list[tuple[str, str]] = []

    def send(self, subject: str, body: str) -> None:
        self.messages.append((subject, body))


class FailingNotifier:
    name = "failing"

    def send(self, subject: str, body: str) -> None:
        raise RuntimeError("test delivery failure")


class WeekFourAutomationTests(unittest.TestCase):
    def test_local_environment_loader_is_non_shell_and_preserves_existing_values(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            env_file = Path(temporary_directory) / ".env"
            env_file.write_text(
                "SAFE_VALUE = 'contains spaces and $shell syntax'\n"
                "IGNORED_LINE_WITHOUT_EQUALS\n",
                encoding="utf-8",
            )
            original = os.environ.get("SAFE_VALUE")
            try:
                os.environ.pop("SAFE_VALUE", None)
                applied = load_local_environment(env_file)
                self.assertEqual(applied["SAFE_VALUE"], "contains spaces and $shell syntax")
                os.environ["SAFE_VALUE"] = "already-supplied"
                self.assertEqual(load_local_environment(env_file), {})
                self.assertEqual(os.environ["SAFE_VALUE"], "already-supplied")
            finally:
                if original is None:
                    os.environ.pop("SAFE_VALUE", None)
                else:
                    os.environ["SAFE_VALUE"] = original

    def test_alert_policy_creates_reroute_and_escalation_candidates(self) -> None:
        baseline = evaluate_alert_candidates(create_dashboard_snapshot())
        stressed = evaluate_alert_candidates(create_dashboard_snapshot(temperature_offset_c=4.0))

        self.assertEqual(len(baseline), 1)
        self.assertEqual(baseline[0].recommendation, "REROUTE")
        self.assertTrue(any(candidate.recommendation == "ESCALATE" for candidate in stressed))

    def test_alert_delivery_deduplicates_after_success_and_logs_failures(self) -> None:
        snapshot = create_dashboard_snapshot()
        now = datetime(2026, 12, 12, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            store = AlertStateStore(base / "state.json")
            notifier = RecordingNotifier()
            first = run_alert_cycle(
                snapshot,
                dry_run=False,
                notifiers=[notifier],
                state_store=store,
                log_file=base / "alerts.jsonl",
                now=now,
            )
            second = run_alert_cycle(
                snapshot,
                dry_run=False,
                notifiers=[notifier],
                state_store=store,
                now=now,
            )
            failed = run_alert_cycle(
                snapshot,
                dry_run=False,
                notifiers=[FailingNotifier()],
                state_store=AlertStateStore(base / "failed-state.json"),
                now=now,
            )

            self.assertEqual(first["summary"]["sent"], 1)
            self.assertEqual(len(notifier.messages), 1)
            self.assertEqual(second["summary"]["suppressed_duplicate"], 1)
            self.assertEqual(failed["summary"]["failed"], 1)
            self.assertIn("test delivery failure", failed["outcomes"][0]["error"])
            self.assertTrue((base / "alerts.jsonl").is_file())

    def test_dry_run_alert_preview_has_no_external_delivery(self) -> None:
        preview = create_alert_preview()
        self.assertEqual(preview["mode"], "dry_run")
        self.assertEqual(preview["summary"]["dry_run"], 1)

    def test_kafka_and_loader_contracts_validate_simulated_events_offline(self) -> None:
        event = {
            "schema_version": "1.0",
            "event_id": "test-event",
            "event_ts": "2026-12-12T00:00:00Z",
            "container_id": "CONT-1",
            "telemetry": {"temperature_c": 5.0, "humidity_pct": 80.0, "vibration_g": 0.2},
        }
        inspected = inspect_events([event])
        loader = validate_loader_contract(4)

        self.assertEqual(validate_event(event)["event_id"], "test-event")
        self.assertEqual(inspected["accepted_messages"], 1)
        self.assertEqual(loader["validated_events"], 4)
        with self.assertRaises(ValueError):
            validate_event({"event_id": "invalid"})

    def test_pipeline_dry_run_has_complete_ordered_elt_plan(self) -> None:
        report = execute_pipeline(PipelineConfig(event_count=7, batch_size=3), dry_run=True)
        step_names = [step["name"] for step in report["steps"]]

        self.assertEqual(report["status"], "planned")
        self.assertEqual(
            step_names,
            [
                "publish_telemetry",
                "load_snowflake_raw",
                "dbt_dependencies",
                "dbt_seed_and_build",
                "evaluate_arbitrage_alerts",
            ],
        )
        self.assertTrue(all(step["status"] == "planned" for step in report["steps"]))
        self.assertIn("--dry-run", report["steps"][-1]["command"])
        self.assertNotIn("--event-id-prefix", report["steps"][0]["command"])

        connected_alert_plan = execute_pipeline(
            PipelineConfig(event_count=7, batch_size=3, enable_notifications=True),
            dry_run=True,
        )
        self.assertIn("snowflake", connected_alert_plan["steps"][-1]["command"])
        self.assertNotIn("--dry-run", connected_alert_plan["steps"][-1]["command"])

        prefixed_plan = execute_pipeline(
            PipelineConfig(event_count=7, batch_size=3, event_id_prefix="test-run"),
            dry_run=True,
        )
        self.assertIn("--event-id-prefix", prefixed_plan["steps"][0]["command"])
        self.assertIn("test-run", prefixed_plan["steps"][0]["command"])

    def test_alert_policy_rejects_invalid_thresholds(self) -> None:
        with self.assertRaises(ValueError):
            evaluate_alert_candidates(
                create_dashboard_snapshot(),
                AlertPolicy(minimum_reroute_margin_inr_per_kg=-1),
            )


if __name__ == "__main__":
    unittest.main()
