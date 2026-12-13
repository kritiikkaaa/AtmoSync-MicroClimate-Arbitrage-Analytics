"""Simple dependency-free interval scheduler for the AtmoSync pipeline."""

from __future__ import annotations

import argparse
import json
import signal
import sys
import time
from dataclasses import asdict
from collections.abc import Callable
from pathlib import Path

from atmosync.orchestration.pipeline import (
    DEFAULT_PIPELINE_LOG_FILE,
    PipelineConfig,
    execute_pipeline,
)
from atmosync.runtime_env import load_local_environment


class _StopScheduler(Exception):
    pass


def run_schedule(
    config: PipelineConfig,
    *,
    interval_seconds: float,
    once: bool,
    dry_run: bool,
    log_file: Path | None,
    max_runs: int | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> list[dict[str, object]]:
    """Execute immediately, then at fixed intervals until stopped or bounded."""

    if interval_seconds <= 0:
        raise ValueError("interval_seconds must be positive")
    if max_runs is not None and max_runs <= 0:
        raise ValueError("max_runs must be positive")
    reports: list[dict[str, object]] = []
    while True:
        reports.append(execute_pipeline(config, dry_run=dry_run, log_file=log_file))
        if once or (max_runs is not None and len(reports) >= max_runs):
            return reports
        sleep(interval_seconds)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Schedule recurring AtmoSync dbt/ELT pipeline runs.")
    parser.add_argument("--once", action="store_true", help="Run exactly one pipeline cycle.")
    parser.add_argument("--dry-run", action="store_true", help="Schedule a safe no-command execution plan.")
    parser.add_argument("--interval-seconds", type=float, default=900.0)
    parser.add_argument("--max-runs", type=int)
    parser.add_argument("--bootstrap-servers", default="localhost:29092")
    parser.add_argument("--topic", default="atmosync.telemetry.v1")
    parser.add_argument("--event-count", type=int, default=100)
    parser.add_argument("--batch-size", type=int, default=100)
    parser.add_argument("--enable-notifications", action="store_true")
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
    )

    def stop_handler(_: int, __: object) -> None:
        raise _StopScheduler()

    previous_int = signal.signal(signal.SIGINT, stop_handler)
    previous_term = signal.signal(signal.SIGTERM, stop_handler)
    try:
        reports = run_schedule(
            config,
            interval_seconds=args.interval_seconds,
            once=args.once,
            dry_run=args.dry_run,
            log_file=args.log_file,
            max_runs=args.max_runs,
        )
    except (_StopScheduler, ValueError) as exc:
        print(f"Scheduler stopped: {exc}", file=sys.stderr)
        return 2
    finally:
        signal.signal(signal.SIGINT, previous_int)
        signal.signal(signal.SIGTERM, previous_term)
    print(json.dumps({"configuration": asdict(config), "runs": reports}, indent=2, sort_keys=True))
    return 0 if all(report["status"] != "failed" for report in reports) else 2


if __name__ == "__main__":
    raise SystemExit(main())
