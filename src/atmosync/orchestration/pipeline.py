"""Run the bounded Kafka → Snowflake → dbt → alert workflow with evidence logs."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Sequence

from atmosync.runtime_env import load_local_environment

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_PIPELINE_LOG_FILE = Path(".atmosync/pipeline-runs.jsonl")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _dbt_executable() -> str:
    """Prefer dbt installed beside the Python interpreter running the pipeline."""

    candidate = Path(sys.executable).with_name("dbt")
    return str(candidate) if candidate.is_file() else "dbt"


@dataclass(frozen=True)
class PipelineConfig:
    """The deterministic input parameters passed through one ELT run."""

    bootstrap_servers: str = "localhost:29092"
    topic: str = "atmosync.telemetry.v1"
    event_count: int = 100
    batch_size: int = 100
    enable_notifications: bool = False
    event_id_prefix: str | None = None

    def validate(self) -> None:
        if self.event_count <= 0:
            raise ValueError("event_count must be positive")
        if self.batch_size <= 0:
            raise ValueError("batch_size must be positive")


@dataclass(frozen=True)
class PipelineStep:
    name: str
    command: tuple[str, ...]
    cwd: Path = REPOSITORY_ROOT


def build_pipeline_plan(config: PipelineConfig) -> list[PipelineStep]:
    """Return an inspectable command plan without opening a network connection."""

    config.validate()
    python = sys.executable
    dbt = _dbt_executable()
    alert_flags: tuple[str, ...] = (
        ("--source", "snowflake")
        if config.enable_notifications
        else ("--dry-run", "--source", "local")
    )
    producer_command: tuple[str, ...] = (
        python,
        "-m",
        "atmosync.streaming.kafka_producer",
        "--create-topic",
        "--bootstrap-servers",
        config.bootstrap_servers,
        "--topic",
        config.topic,
        "--count",
        str(config.event_count),
        "--interval-seconds",
        "0",
    )
    if config.event_id_prefix:
        producer_command += ("--event-id-prefix", config.event_id_prefix)
    return [
        PipelineStep(
            "publish_telemetry",
            producer_command,
        ),
        PipelineStep(
            "load_snowflake_raw",
            (
                python,
                "-m",
                "atmosync.streaming.snowflake_loader",
                "--bootstrap-servers",
                config.bootstrap_servers,
                "--topic",
                config.topic,
                "--batch-size",
                str(config.batch_size),
                "--max-messages",
                str(config.event_count),
            ),
        ),
        PipelineStep("dbt_dependencies", (dbt, "deps"), REPOSITORY_ROOT / "dbt_atmosync"),
        PipelineStep(
            "dbt_seed_and_build",
            (dbt, "build", "--profiles-dir", "."),
            REPOSITORY_ROOT / "dbt_atmosync",
        ),
        PipelineStep(
            "evaluate_arbitrage_alerts",
            (
                python,
                "-m",
                "atmosync.alerts.alert_service",
                *alert_flags,
            ),
        ),
    ]


def _append_log(log_file: Path | None, payload: dict[str, object]) -> None:
    if log_file is None:
        return
    log_file.parent.mkdir(parents=True, exist_ok=True)
    with log_file.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n")


Runner = Callable[..., subprocess.CompletedProcess[str]]


def execute_pipeline(
    config: PipelineConfig,
    *,
    dry_run: bool = True,
    log_file: Path | None = None,
    runner: Runner = subprocess.run,
) -> dict[str, object]:
    """Run each stage in order; stop later stages after an explicit failure."""

    # New simulated cycles need distinct source IDs.  Retry protection remains
    # intact because a caller may supply an explicit prefix for a retried run.
    run_config = config
    if not dry_run and not config.event_id_prefix:
        run_prefix = _utc_now().replace("-", "").replace(":", "").replace(".", "").replace("Z", "z")
        run_config = replace(config, event_id_prefix=f"run-{run_prefix}")
    plan = build_pipeline_plan(run_config)
    report: dict[str, object] = {
        "started_at": _utc_now(),
        "mode": "dry_run" if dry_run else "live",
        "configuration": asdict(run_config),
        "steps": [],
    }
    failed = False
    for step in plan:
        outcome: dict[str, object] = {
            "name": step.name,
            "command": list(step.command),
            "cwd": str(step.cwd.relative_to(REPOSITORY_ROOT)),
        }
        if failed:
            outcome["status"] = "skipped_after_failure"
        elif dry_run:
            outcome["status"] = "planned"
        else:
            environment = dict(os.environ)
            environment["PYTHONPATH"] = str(REPOSITORY_ROOT / "src")
            try:
                result = runner(
                    list(step.command),
                    cwd=step.cwd,
                    env=environment,
                    text=True,
                    capture_output=True,
                    timeout=300,
                    check=False,
                )
                outcome["returncode"] = result.returncode
                outcome["stdout_tail"] = result.stdout[-2_000:]
                outcome["stderr_tail"] = result.stderr[-2_000:]
                outcome["status"] = "completed" if result.returncode == 0 else "failed"
                failed = result.returncode != 0
            except (OSError, subprocess.TimeoutExpired) as exc:
                outcome["status"] = "failed"
                outcome["error"] = f"{type(exc).__name__}: {exc}"
                failed = True
        report["steps"].append(outcome)
    report["finished_at"] = _utc_now()
    report["status"] = "failed" if failed else "planned" if dry_run else "completed"
    _append_log(log_file, report)
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Orchestrate one AtmoSync streaming ELT pipeline run.")
    parser.add_argument("--dry-run", action="store_true", help="Print the exact plan without running commands.")
    parser.add_argument("--bootstrap-servers", default=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:29092"))
    parser.add_argument("--topic", default=os.getenv("KAFKA_TELEMETRY_TOPIC", "atmosync.telemetry.v1"))
    parser.add_argument("--event-count", type=int, default=int(os.getenv("PIPELINE_EVENT_COUNT", "100")))
    parser.add_argument("--batch-size", type=int, default=int(os.getenv("PIPELINE_BATCH_SIZE", "100")))
    parser.add_argument("--enable-notifications", action="store_true", help="Allow configured Slack/email notification delivery.")
    parser.add_argument(
        "--event-id-prefix",
        help="Use the same source-ID prefix only when deliberately retrying one pipeline run.",
    )
    parser.add_argument("--log-file", type=Path, default=DEFAULT_PIPELINE_LOG_FILE)
    return parser


def main() -> int:
    load_local_environment()
    args = build_parser().parse_args()
    config = PipelineConfig(
        bootstrap_servers=args.bootstrap_servers,
        topic=args.topic,
        event_count=args.event_count,
        batch_size=args.batch_size,
        enable_notifications=args.enable_notifications,
        event_id_prefix=args.event_id_prefix,
    )
    try:
        report = execute_pipeline(config, dry_run=args.dry_run, log_file=args.log_file)
    except ValueError as exc:
        print(f"Pipeline configuration error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["status"] != "failed" else 2


if __name__ == "__main__":
    raise SystemExit(main())
