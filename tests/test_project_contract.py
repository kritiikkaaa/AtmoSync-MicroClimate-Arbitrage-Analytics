from __future__ import annotations

import csv
import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from atmosync.dashboard.server import (
    DECISION_REPORT_FIELDS,
    SCENARIO_COMPARISON_REPORT_FIELDS,
    create_dashboard_snapshot,
    create_action_playbook,
    create_alert_preview,
    create_data_quality_summary,
    create_decision_report_csv,
    create_decision_report_rows,
    create_decision_guardrail_trace,
    create_review_evidence_package,
    create_run_manifest,
    create_scenario_comparison,
    create_scenario_comparison_report_csv,
    create_scenario_comparison_report_rows,
)
from atmosync.streaming.kafka_producer import publish


ROOT = Path(__file__).resolve().parents[1]


class ProjectContractTests(unittest.TestCase):
    def test_week_two_price_seed_has_positive_prices(self) -> None:
        with (ROOT / "dbt_atmosync/seeds/commodity_prices.csv").open(newline="") as source:
            rows = list(csv.DictReader(source))
        self.assertGreaterEqual(len(rows), 12)
        self.assertTrue(all(float(row["market_price_inr_per_kg"]) > 0 for row in rows))
        self.assertTrue(all(row["currency"] == "INR" for row in rows))

    def test_dbt_models_reference_raw_data_and_the_price_join(self) -> None:
        staging = (ROOT / "dbt_atmosync/models/staging/stg_iot_telemetry.sql").read_text()
        enriched = (ROOT / "dbt_atmosync/models/intermediate/int_container_telemetry_enriched.sql").read_text()
        self.assertIn("source('raw', 'raw_iot_telemetry')", staging)
        self.assertIn("left join prices", enriched)
        self.assertIn("temperature_status", enriched)

    def test_week_three_models_include_exposure_and_market_decision_logic(self) -> None:
        exposure = (ROOT / "dbt_atmosync/models/intermediate/int_spoilage_exposure.sql").read_text()
        arbitrage = (ROOT / "dbt_atmosync/models/marts/fct_spoilage_arbitrage.sql").read_text()
        self.assertIn("temperature_degree_hours", exposure)
        self.assertIn("quality_now_pct", exposure)
        self.assertIn("ref('market_options')", arbitrage)
        self.assertIn("'REROUTE'", arbitrage)
        self.assertIn("market_feasibility", arbitrage)

    def test_final_submission_documents_and_dashboard_checklist_are_present(self) -> None:
        expected_documents = (
            "PROJECT_OVERVIEW.md",
            "WEEK_1_WRITE_UP.md",
            "WEEK_2_WRITE_UP.md",
            "WEEK_3_WRITE_UP.md",
            "WEEK_4_WRITE_UP.md",
            "MID_PROJECT_REVIEW.md",
            "FINAL_DEMO_GUIDE.md",
            "SUPERSET_SETUP.md",
            "FINAL_PROJECT_REPORT.md",
            "EVALUATION_RESULTS.md",
            "CONNECTED_VALIDATION_EVIDENCE.md",
            "REQUIREMENTS_COMPLIANCE_MATRIX.md",
            "SUBMISSION_CHECKLIST.md",
        )
        dashboard = (ROOT / "src/atmosync/dashboard/web/index.html").read_text()

        self.assertTrue(all((ROOT / "docs" / name).is_file() for name in expected_documents))
        self.assertIn("Final evaluator checklist", dashboard)
        self.assertIn("Download review evidence (JSON)", dashboard)
        self.assertIn("Week 4 alert preview", dashboard)
        self.assertTrue((ROOT / "scripts/generate_presentation.py").is_file())
        self.assertTrue((ROOT / "scripts/copy_superset_connection_uri.py").is_file())
        self.assertTrue((ROOT / "scripts/provision_superset_datasets.py").is_file())
        self.assertTrue((ROOT / "scripts/provision_superset_dashboard.py").is_file())
        self.assertTrue((ROOT / "scripts/validate_superset_charts.py").is_file())
        self.assertTrue((ROOT / "deliverables/AtmoSync_Final_Presentation.pptx").is_file())

    def test_week_four_assets_cover_performance_orchestration_and_superset(self) -> None:
        performance_sql = (ROOT / "sql/snowflake/02_week4_performance.sql").read_text()
        performance_runner = (ROOT / "scripts/run_week4_performance.py").read_text()
        health_mart = (ROOT / "dbt_atmosync/models/marts/fct_container_hourly_health.sql").read_text()
        schema_macro = (ROOT / "dbt_atmosync/macros/generate_schema_name.sql").read_text()
        superset_spec = (ROOT / "superset/dataset_and_chart_specs.yml").read_text()
        compose = (ROOT / "docker-compose.yml").read_text()

        self.assertIn("CLUSTER BY", performance_sql)
        self.assertIn("CREATE MATERIALIZED VIEW", performance_sql)
        self.assertIn("MATERIALIZED_VIEW_DDL", performance_runner)
        self.assertIn("materialized='incremental'", health_mart)
        self.assertIn("{{ custom_schema_name | trim }}", schema_macro)
        self.assertIn("Recommended rerouting destinations", superset_spec)
        self.assertIn("profiles: [\"automation\"]", compose)

    def test_dry_run_publishes_json_without_kafka_dependency(self) -> None:
        output = io.StringIO()
        event = {"event_id": "test-1", "container_id": "CONT-1"}
        with redirect_stdout(output):
            sent = publish([event], "not-used", "test-topic", dry_run=True)
        self.assertEqual(sent, 1)
        self.assertIn('"event_id":"test-1"', output.getvalue())

    def test_local_dashboard_snapshot_has_review_data(self) -> None:
        snapshot = create_dashboard_snapshot(event_count=45)
        containers = snapshot["containers"]
        self.assertEqual(snapshot["total_readings"], 45)
        self.assertEqual(snapshot["container_count"], 3)
        self.assertEqual(len(snapshot["raw_rows"]), 12)
        self.assertGreater(snapshot["at_risk_events"], 0)
        self.assertTrue(any(row["container_id"] == "CONT-A-AVO-001" for row in containers))
        self.assertEqual(snapshot["reroute_recommendations"], 1)
        self.assertEqual(snapshot["recommendations"][0]["recommendation"], "REROUTE")
        self.assertEqual(snapshot["top_priority"]["priority_status"], "URGENT")
        self.assertEqual(snapshot["top_priority"]["recommended_market_feasibility"], "FEASIBLE")

    def test_decision_report_includes_ranked_auditable_fields(self) -> None:
        snapshot = create_dashboard_snapshot(event_count=45)
        rows = create_decision_report_rows(snapshot)
        report = create_decision_report_csv(snapshot)

        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["priority_rank"], 1)
        self.assertEqual(rows[0]["recommendation"], "REROUTE")
        self.assertEqual(rows[0]["recommended_market_feasibility"], "FEASIBLE")
        self.assertEqual(report.splitlines()[0].split(","), list(DECISION_REPORT_FIELDS))
        self.assertIn("CONT-A-AVO-001", report)

    def test_temperature_stress_scenario_increases_risk_without_mutating_baseline(self) -> None:
        baseline = create_dashboard_snapshot()
        stressed = create_dashboard_snapshot(temperature_offset_c=4.0)

        baseline_b = next(
            row for row in baseline["recommendations"] if row["container_id"] == "CONT-B-AVO-002"
        )
        stressed_b = next(
            row for row in stressed["recommendations"] if row["container_id"] == "CONT-B-AVO-002"
        )
        stressed_a = next(
            row for row in stressed["recommendations"] if row["container_id"] == "CONT-A-AVO-001"
        )
        self.assertEqual(baseline["scenario"]["temperature_offset_c"], 0.0)
        self.assertEqual(stressed["scenario"]["temperature_offset_c"], 4.0)
        self.assertGreater(stressed["at_risk_events"], baseline["at_risk_events"])
        self.assertGreater(stressed_b["temperature_degree_hours"], baseline_b["temperature_degree_hours"])
        self.assertEqual(stressed_a["recommendation"], "ESCALATE")
        self.assertEqual(stressed_a["recommended_market_feasibility"], "NOT_FEASIBLE")
        report_rows = list(csv.DictReader(io.StringIO(create_decision_report_csv(stressed))))
        self.assertTrue(all(row["temperature_offset_c"] == "4.0" for row in report_rows))
        comparison = create_scenario_comparison(temperature_offset_c=4.0)
        comparison_a = next(
            row
            for row in comparison["comparison_rows"]
            if row["container_id"] == "CONT-A-AVO-001"
        )
        self.assertEqual(comparison_a["baseline_recommendation"], "REROUTE")
        self.assertEqual(comparison_a["scenario_recommendation"], "ESCALATE")
        self.assertEqual(comparison_a["impact"], "ESCALATED")

    def test_temperature_stress_scenario_rejects_unsafe_offset(self) -> None:
        with self.assertRaises(ValueError):
            create_dashboard_snapshot(temperature_offset_c=6.0)

    def test_policy_sensitivity_uses_the_selected_reroute_threshold(self) -> None:
        baseline = create_dashboard_snapshot()
        stricter_policy = create_dashboard_snapshot(reroute_minimum_gain_inr_per_kg=10.0)
        baseline_a = next(
            row for row in baseline["recommendations"] if row["container_id"] == "CONT-A-AVO-001"
        )
        stricter_a = next(
            row
            for row in stricter_policy["recommendations"]
            if row["container_id"] == "CONT-A-AVO-001"
        )

        self.assertEqual(baseline["policy"]["reroute_minimum_gain_inr_per_kg"], 3.0)
        self.assertEqual(stricter_policy["policy"]["reroute_minimum_gain_inr_per_kg"], 10.0)
        self.assertEqual(baseline_a["recommendation"], "REROUTE")
        self.assertEqual(stricter_a["recommendation"], "CONTINUE")
        self.assertEqual(stricter_a["recommended_market"], "Bengaluru")
        with self.assertRaises(ValueError):
            create_dashboard_snapshot(reroute_minimum_gain_inr_per_kg=11.0)

    def test_run_manifest_identifies_the_selected_local_configuration(self) -> None:
        baseline_manifest = create_run_manifest()
        repeated_manifest = create_run_manifest()
        stricter_manifest = create_run_manifest(reroute_minimum_gain_inr_per_kg=10.0)
        decision_rows = create_decision_report_rows(create_dashboard_snapshot())
        comparison_rows = create_scenario_comparison_report_rows()

        self.assertEqual(baseline_manifest["data_mode"], "local_synthetic")
        self.assertEqual(baseline_manifest["simulator_seed"], 42)
        self.assertEqual(
            baseline_manifest["run_fingerprint"], repeated_manifest["run_fingerprint"]
        )
        self.assertNotEqual(
            baseline_manifest["run_fingerprint"], stricter_manifest["run_fingerprint"]
        )
        self.assertEqual(
            decision_rows[0]["run_fingerprint"], baseline_manifest["run_fingerprint"]
        )
        self.assertEqual(
            comparison_rows[0]["run_fingerprint"], baseline_manifest["run_fingerprint"]
        )

    def test_decision_guardrail_trace_explains_reroute_continue_and_escalation(self) -> None:
        baseline_trace = create_decision_guardrail_trace()
        strict_trace = create_decision_guardrail_trace(
            reroute_minimum_gain_inr_per_kg=10.0
        )
        stressed_trace = create_decision_guardrail_trace(temperature_offset_c=4.0)
        baseline_a = next(
            row
            for row in baseline_trace["trace_rows"]
            if row["container_id"] == "CONT-A-AVO-001"
        )
        strict_a = next(
            row
            for row in strict_trace["trace_rows"]
            if row["container_id"] == "CONT-A-AVO-001"
        )
        stressed_a = next(
            row
            for row in stressed_trace["trace_rows"]
            if row["container_id"] == "CONT-A-AVO-001"
        )

        self.assertEqual(baseline_a["candidate_market"], "Pune")
        self.assertEqual(baseline_a["freshness_guard"], "PASS")
        self.assertEqual(baseline_a["value_guard"], "PASS")
        self.assertEqual(baseline_a["outcome"], "REROUTE_APPROVED")
        self.assertEqual(strict_a["value_guard"], "BELOW_THRESHOLD")
        self.assertEqual(strict_a["outcome"], "RETAIN_PRIMARY")
        self.assertEqual(stressed_a["freshness_guard"], "BLOCKED")
        self.assertEqual(stressed_a["value_guard"], "BLOCKED")
        self.assertEqual(stressed_a["outcome"], "MANUAL_ESCALATION")

    def test_review_evidence_package_keeps_local_review_outputs_together(self) -> None:
        package = create_review_evidence_package(
            temperature_offset_c=4.0,
            reroute_minimum_gain_inr_per_kg=10.0,
        )
        snapshot = package["dashboard_snapshot"]
        manifest = package["manifest"]
        report_rows = package["decision_report_rows"]
        guardrails = package["decision_guardrails"]

        self.assertEqual(package["package_type"], "atmosync_local_review_evidence")
        self.assertEqual(package["package_version"], 1)
        self.assertEqual(snapshot["scenario"]["temperature_offset_c"], 4.0)
        self.assertEqual(manifest["data_mode"], "local_synthetic")
        self.assertTrue(all(row["run_fingerprint"] == manifest["run_fingerprint"] for row in report_rows))
        self.assertEqual(package["data_quality"]["readiness"], "READY")
        self.assertEqual(
            next(
                row
                for row in guardrails["trace_rows"]
                if row["container_id"] == "CONT-A-AVO-001"
            )["outcome"],
            "MANUAL_ESCALATION",
        )
        self.assertEqual(package["scenario_comparison"]["escalations"], 2)

    def test_local_telemetry_quality_is_ready_for_the_demo_decision(self) -> None:
        quality = create_data_quality_summary(temperature_offset_c=4.0)

        self.assertEqual(quality["readiness"], "READY")
        self.assertEqual(quality["containers_ready"], quality["container_count"])
        self.assertEqual(quality["expected_cadence_minutes"], 45)
        self.assertTrue(all(check["coverage_pct"] == 100.0 for check in quality["container_checks"]))
        self.assertTrue(all(check["missing_input_count"] == 0 for check in quality["container_checks"]))

    def test_scenario_comparison_report_preserves_scenario_and_readiness_evidence(self) -> None:
        rows = create_scenario_comparison_report_rows(temperature_offset_c=4.0)
        report = create_scenario_comparison_report_csv(temperature_offset_c=4.0)
        container_a = next(row for row in rows if row["container_id"] == "CONT-A-AVO-001")

        self.assertEqual(len(rows), 3)
        self.assertEqual(container_a["temperature_offset_c"], 4.0)
        self.assertEqual(container_a["overall_readiness"], "READY")
        self.assertEqual(container_a["scenario_recommendation"], "ESCALATE")
        self.assertEqual(container_a["impact"], "ESCALATED")
        self.assertEqual(
            report.splitlines()[0].split(","), list(SCENARIO_COMPARISON_REPORT_FIELDS)
        )

    def test_escalated_scenario_requires_manual_playbook_review(self) -> None:
        playbook = create_action_playbook(temperature_offset_c=4.0)
        container_a = next(
            row for row in playbook["playbook_rows"] if row["container_id"] == "CONT-A-AVO-001"
        )

        self.assertEqual(playbook["data_readiness"], "READY")
        self.assertEqual(container_a["recommendation"], "ESCALATE")
        self.assertEqual(container_a["review_state"], "MANUAL_REVIEW_REQUIRED")
        self.assertIn("Do not select a market automatically.", container_a["suggested_steps"])

    def test_week_four_alert_preview_is_dry_run_only(self) -> None:
        preview = create_alert_preview()
        self.assertEqual(preview["mode"], "dry_run")
        self.assertGreaterEqual(preview["candidate_count"], 1)


if __name__ == "__main__":
    unittest.main()
