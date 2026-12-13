"""Evaluate AtmoSync decisions and deliver deduplicated operational alerts.

The service deliberately separates decision evaluation from delivery.  A dry
run produces the same candidate messages as a live run but never contacts a
webhook, SMTP server, or mutation of the persistent deduplication state.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import smtplib
import sys
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Any, Protocol, Sequence

from atmosync.dashboard.server import create_dashboard_snapshot
from atmosync.runtime_env import load_local_environment


DEFAULT_ALERT_STATE_FILE = Path(".atmosync/alert-state.json")
DEFAULT_ALERT_LOG_FILE = Path(".atmosync/alert-events.jsonl")
SNOWFLAKE_ALERT_QUERY = """
SELECT
    CONTAINER_ID,
    RECOMMENDATION,
    RECOMMENDED_MARKET,
    ARBITRAGE_MARGIN_INR_PER_KG,
    SPOILAGE_RISK_SCORE
FROM ANALYTICS.FCT_SPOILAGE_ARBITRAGE
WHERE RECOMMENDATION IN ('REROUTE', 'ESCALATE')
"""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _isoformat(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _parse_time(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


@dataclass(frozen=True)
class AlertPolicy:
    """Explicit thresholds for safe, explainable notification decisions."""

    minimum_reroute_margin_inr_per_kg: float = 3.0
    cooldown_minutes: int = 60
    notify_reroutes: bool = True
    notify_escalations: bool = True

    def validate(self) -> None:
        if self.minimum_reroute_margin_inr_per_kg < 0:
            raise ValueError("minimum_reroute_margin_inr_per_kg must be non-negative")
        if self.cooldown_minutes < 0:
            raise ValueError("cooldown_minutes must be non-negative")


@dataclass(frozen=True)
class AlertCandidate:
    """A notification-worthy decision after the alert policy has been applied."""

    dedupe_key: str
    severity: str
    container_id: str
    recommendation: str
    recommended_market: str
    arbitrage_margin_inr_per_kg: float
    spoilage_risk_score: float
    message: str


class Notifier(Protocol):
    """Small delivery boundary that makes alert delivery testable."""

    name: str

    def send(self, subject: str, body: str) -> None:
        """Deliver one notification or raise a delivery exception."""


class SlackWebhookNotifier:
    """Post a plain-text decision alert to an explicitly configured webhook."""

    name = "slack"

    def __init__(self, webhook_url: str, timeout_seconds: float = 10.0) -> None:
        if not webhook_url.startswith(("https://", "http://")):
            raise ValueError("SLACK_WEBHOOK_URL must be an HTTP(S) URL")
        self._webhook_url = webhook_url
        self._timeout_seconds = timeout_seconds

    def send(self, subject: str, body: str) -> None:
        payload = json.dumps({"text": f"*{subject}*\n{body}"}).encode("utf-8")
        request = urllib.request.Request(
            self._webhook_url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=self._timeout_seconds) as response:
            if not 200 <= response.status < 300:
                raise RuntimeError(f"Slack webhook returned HTTP {response.status}")


class SMTPEmailNotifier:
    """Send a plain-text notification through a configured SMTP relay."""

    name = "email"

    def __init__(
        self,
        host: str,
        port: int,
        sender: str,
        recipients: Sequence[str],
        username: str | None = None,
        password: str | None = None,
        use_starttls: bool = True,
    ) -> None:
        if not host or not sender or not recipients:
            raise ValueError("SMTP host, sender, and at least one recipient are required")
        self._host = host
        self._port = port
        self._sender = sender
        self._recipients = tuple(recipients)
        self._username = username
        self._password = password
        self._use_starttls = use_starttls

    def send(self, subject: str, body: str) -> None:
        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = self._sender
        message["To"] = ", ".join(self._recipients)
        message.set_content(body)
        with smtplib.SMTP(self._host, self._port, timeout=10) as client:
            if self._use_starttls:
                client.starttls()
            if self._username and self._password:
                client.login(self._username, self._password)
            client.send_message(message)


class AlertStateStore:
    """A small JSON state file used only to suppress repeated live alerts."""

    def __init__(self, state_file: Path) -> None:
        self.state_file = state_file

    def _read(self) -> dict[str, str]:
        if not self.state_file.exists():
            return {}
        try:
            payload = json.loads(self.state_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        if not isinstance(payload, dict):
            return {}
        return {str(key): str(value) for key, value in payload.items()}

    def is_suppressed(self, dedupe_key: str, cooldown_minutes: int, now: datetime) -> bool:
        previous = _parse_time(self._read().get(dedupe_key))
        return bool(previous and now - previous < timedelta(minutes=cooldown_minutes))

    def mark_sent(self, dedupe_key: str, now: datetime) -> None:
        state = self._read()
        state[dedupe_key] = _isoformat(now)
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.state_file.with_suffix(f"{self.state_file.suffix}.tmp")
        temporary.write_text(
            json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        temporary.replace(self.state_file)


def _candidate_key(recommendation: dict[str, object]) -> str:
    material = "|".join(
        str(recommendation[field])
        for field in ("container_id", "recommendation", "recommended_market")
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()[:20]


def evaluate_alert_candidates(
    snapshot: dict[str, object], policy: AlertPolicy = AlertPolicy()
) -> list[AlertCandidate]:
    """Select urgent reroute/escalation alerts using explicit policy thresholds."""

    policy.validate()
    recommendations = snapshot.get("recommendations")
    if not isinstance(recommendations, list):
        raise ValueError("dashboard snapshot is missing recommendations")

    candidates: list[AlertCandidate] = []
    for item in recommendations:
        if not isinstance(item, dict):
            continue
        recommendation = str(item.get("recommendation", ""))
        margin = float(item.get("arbitrage_margin_inr_per_kg", 0.0))
        reroute_is_actionable = (
            recommendation == "REROUTE"
            and policy.notify_reroutes
            and margin >= policy.minimum_reroute_margin_inr_per_kg
        )
        escalation_is_actionable = recommendation == "ESCALATE" and policy.notify_escalations
        if not (reroute_is_actionable or escalation_is_actionable):
            continue

        container_id = str(item["container_id"])
        market = str(item["recommended_market"])
        risk = float(item.get("spoilage_risk_score", 0.0))
        severity = "critical" if recommendation == "ESCALATE" else "warning"
        if recommendation == "ESCALATE":
            message = (
                f"{container_id}: no configured market meets the freshness buffer. "
                "Manual intervention is required; do not auto-select a destination."
            )
        else:
            message = (
                f"{container_id}: reroute to {market}; estimated incremental recoverable value is "
                f"₹{margin:.2f}/kg and spoilage-risk score is {risk:.1f}."
            )
        candidates.append(
            AlertCandidate(
                dedupe_key=_candidate_key(item),
                severity=severity,
                container_id=container_id,
                recommendation=recommendation,
                recommended_market=market,
                arbitrage_margin_inr_per_kg=round(margin, 2),
                spoilage_risk_score=round(risk, 2),
                message=message,
            )
        )
    return candidates


def configured_notifiers_from_environment() -> list[Notifier]:
    """Build channels only when their complete configuration is explicitly present."""

    notifiers: list[Notifier] = []
    webhook_url = os.getenv("SLACK_WEBHOOK_URL")
    if webhook_url:
        notifiers.append(SlackWebhookNotifier(webhook_url))

    email_to = os.getenv("ALERT_EMAIL_TO")
    smtp_host = os.getenv("SMTP_HOST")
    email_from = os.getenv("ALERT_EMAIL_FROM")
    if email_to or smtp_host or email_from:
        if not (email_to and smtp_host and email_from):
            raise RuntimeError(
                "Email alerting requires SMTP_HOST, ALERT_EMAIL_FROM, and ALERT_EMAIL_TO together"
            )
        recipients = [recipient.strip() for recipient in email_to.split(",") if recipient.strip()]
        notifiers.append(
            SMTPEmailNotifier(
                host=smtp_host,
                port=int(os.getenv("SMTP_PORT", "587")),
                sender=email_from,
                recipients=recipients,
                username=os.getenv("SMTP_USERNAME"),
                password=os.getenv("SMTP_PASSWORD"),
                use_starttls=os.getenv("SMTP_STARTTLS", "true").lower() != "false",
            )
        )
    return notifiers


def load_snowflake_alert_snapshot() -> dict[str, object]:
    """Read current connected arbitrage decisions from the dbt serving mart."""

    required = ("SNOWFLAKE_ACCOUNT", "SNOWFLAKE_USER", "SNOWFLAKE_PASSWORD")
    missing = [name for name in required if not os.getenv(name)]
    if missing:
        raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")
    try:
        import snowflake.connector  # type: ignore[import-not-found]
        from snowflake.connector import DictCursor  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError("Install requirements.txt before using the Snowflake alert source.") from exc

    connection = snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        role=os.getenv("SNOWFLAKE_ALERT_ROLE", "ATMOSYNC_ANALYST"),
        warehouse=os.getenv("SNOWFLAKE_WAREHOUSE", "ATMOSYNC_WH"),
        database=os.getenv("SNOWFLAKE_DATABASE", "ATMOSYNC"),
        schema="ANALYTICS",
    )
    try:
        with connection.cursor(DictCursor) as cursor:
            cursor.execute(SNOWFLAKE_ALERT_QUERY)
            rows = cursor.fetchall()
    finally:
        connection.close()
    recommendations = [
        {
            "container_id": row["CONTAINER_ID"],
            "recommendation": row["RECOMMENDATION"],
            "recommended_market": row["RECOMMENDED_MARKET"],
            "arbitrage_margin_inr_per_kg": float(row["ARBITRAGE_MARGIN_INR_PER_KG"]),
            "spoilage_risk_score": float(row["SPOILAGE_RISK_SCORE"]),
        }
        for row in rows
    ]
    return {
        "generated_at": _isoformat(_utc_now()),
        "mode": "snowflake_connected",
        "recommendations": recommendations,
    }


def _append_log(log_file: Path | None, payload: dict[str, object]) -> None:
    if log_file is None:
        return
    log_file.parent.mkdir(parents=True, exist_ok=True)
    with log_file.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n")


def run_alert_cycle(
    snapshot: dict[str, object],
    policy: AlertPolicy = AlertPolicy(),
    *,
    dry_run: bool = True,
    notifiers: Sequence[Notifier] | None = None,
    state_store: AlertStateStore | None = None,
    log_file: Path | None = None,
    now: datetime | None = None,
) -> dict[str, object]:
    """Process one alert cycle, recording outcomes without hiding delivery failures."""

    policy.validate()
    cycle_time = now or _utc_now()
    candidates = evaluate_alert_candidates(snapshot, policy)
    configured_channels = list(notifiers) if notifiers is not None else configured_notifiers_from_environment()
    store = state_store or AlertStateStore(DEFAULT_ALERT_STATE_FILE)
    outcomes: list[dict[str, object]] = []
    for candidate in candidates:
        outcome: dict[str, object] = {**asdict(candidate), "at": _isoformat(cycle_time)}
        if dry_run:
            outcome["status"] = "dry_run"
        elif store.is_suppressed(candidate.dedupe_key, policy.cooldown_minutes, cycle_time):
            outcome["status"] = "suppressed_duplicate"
        elif not configured_channels:
            outcome["status"] = "failed"
            outcome["error"] = "No alert channel is configured"
        else:
            delivery_errors: list[str] = []
            delivered_channels: list[str] = []
            subject = f"AtmoSync {candidate.severity}: {candidate.recommendation} {candidate.container_id}"
            for notifier in configured_channels:
                try:
                    notifier.send(subject, candidate.message)
                    delivered_channels.append(notifier.name)
                except Exception as exc:  # delivery errors must not stop other channels
                    delivery_errors.append(f"{notifier.name}: {type(exc).__name__}: {exc}")
            if delivery_errors:
                outcome["status"] = "failed"
                outcome["error"] = "; ".join(delivery_errors)
                outcome["delivered_channels"] = delivered_channels
            else:
                outcome["status"] = "sent"
                outcome["delivered_channels"] = delivered_channels
                store.mark_sent(candidate.dedupe_key, cycle_time)
        _append_log(log_file, outcome)
        outcomes.append(outcome)

    status_counts = {
        status: sum(1 for outcome in outcomes if outcome["status"] == status)
        for status in ("dry_run", "sent", "suppressed_duplicate", "failed")
    }
    return {
        "generated_at": _isoformat(cycle_time),
        "mode": "dry_run" if dry_run else "live",
        "policy": asdict(policy),
        "candidate_count": len(candidates),
        "outcomes": outcomes,
        "summary": status_counts,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Evaluate and notify AtmoSync arbitrage alerts.")
    parser.add_argument("--dry-run", action="store_true", help="Evaluate alerts without notification or dedupe-state writes.")
    parser.add_argument(
        "--source",
        choices=("local", "snowflake"),
        default="local",
        help="Decision source: deterministic local demo or the connected dbt mart.",
    )
    parser.add_argument("--temperature-offset-c", type=float, default=0.0)
    parser.add_argument("--minimum-reroute-margin", type=float, default=3.0)
    parser.add_argument("--cooldown-minutes", type=int, default=60)
    parser.add_argument("--state-file", type=Path, default=DEFAULT_ALERT_STATE_FILE)
    parser.add_argument("--log-file", type=Path, default=DEFAULT_ALERT_LOG_FILE)
    return parser


def main() -> int:
    load_local_environment()
    args = build_parser().parse_args()
    policy = AlertPolicy(
        minimum_reroute_margin_inr_per_kg=args.minimum_reroute_margin,
        cooldown_minutes=args.cooldown_minutes,
    )
    try:
        snapshot = (
            load_snowflake_alert_snapshot()
            if args.source == "snowflake"
            else create_dashboard_snapshot(temperature_offset_c=args.temperature_offset_c)
        )
        report = run_alert_cycle(
            snapshot,
            policy,
            dry_run=args.dry_run,
            state_store=AlertStateStore(args.state_file),
            log_file=args.log_file,
        )
        report["source"] = args.source
    except (RuntimeError, ValueError) as exc:
        print(f"Alert cycle failed: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["summary"]["failed"] == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
