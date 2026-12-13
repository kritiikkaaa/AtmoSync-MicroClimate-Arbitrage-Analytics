"""Create the documented AtmoSync Superset datasets through the local API."""

from __future__ import annotations

import json
import os
import sys
import http.cookiejar
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT / "src"))

from atmosync.runtime_env import load_local_environment  # noqa: E402


SUPERSET_URL = "http://127.0.0.1:8088"
DATABASE_NAME = "AtmoSync Snowflake"
DATASETS = (
    ("RAW", "RAW_IOT_TELEMETRY", "EVENT_TS"),
    ("ANALYTICS", "INT_CONTAINER_TELEMETRY_ENRICHED", "EVENT_TS"),
    ("ANALYTICS", "FCT_CONTAINER_HOURLY_HEALTH", "EVENT_HOUR"),
    ("ANALYTICS", "FCT_SPOILAGE_ARBITRAGE", "LATEST_EVENT_TS"),
)


def _request(
    method: str,
    path: str,
    token: str,
    payload: dict[str, object] | None = None,
    csrf_token: str | None = None,
    opener: urllib.request.OpenerDirector | None = None,
) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    if csrf_token:
        headers["X-CSRFToken"] = csrf_token
    request = urllib.request.Request(
        f"{SUPERSET_URL}{path}",
        data=body,
        headers=headers,
        method=method,
    )
    client = opener or urllib.request.build_opener()
    with client.open(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def _login(opener: urllib.request.OpenerDirector) -> str:
    request = urllib.request.Request(
        f"{SUPERSET_URL}/api/v1/security/login",
        data=json.dumps(
            {
                "username": os.environ["SUPERSET_ADMIN_USERNAME"],
                "password": os.environ["SUPERSET_ADMIN_PASSWORD"],
                "provider": "db",
                "refresh": False,
            }
        ).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with opener.open(request, timeout=30) as response:
        return str(json.loads(response.read().decode("utf-8"))["access_token"])


def _csrf_token(token: str, opener: urllib.request.OpenerDirector) -> str:
    return str(_request("GET", "/api/v1/security/csrf_token/", token, opener=opener)["result"])


def main() -> int:
    load_local_environment()
    required = ("SUPERSET_ADMIN_USERNAME", "SUPERSET_ADMIN_PASSWORD")
    missing = [key for key in required if not os.getenv(key)]
    if missing:
        print(f"Superset provisioning failed: missing {', '.join(missing)}", file=sys.stderr)
        return 2
    try:
        cookie_jar = http.cookiejar.CookieJar()
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cookie_jar))
        token = _login(opener)
        csrf_token = _csrf_token(token, opener)
        database_rows = _request("GET", "/api/v1/database/?page_size=100", token, opener=opener)["result"]
        database = next(row for row in database_rows if row["database_name"] == DATABASE_NAME)
        database_id = int(database["id"])
        existing_rows = _request("GET", "/api/v1/dataset/?page_size=100", token, opener=opener)["result"]
        existing = {
            (str(row.get("schema")), str(row.get("table_name")))
            for row in existing_rows
            if int(row.get("database", {}).get("id", -1)) == database_id
        }
        outcomes: list[dict[str, str]] = []
        for schema, table_name, _time_column in DATASETS:
            key = (schema, table_name)
            if key in existing:
                outcomes.append({"dataset": f"{schema}.{table_name}", "status": "already_present"})
                continue
            result = _request(
                "POST",
                "/api/v1/dataset/",
                token,
                {
                    "database": database_id,
                    "schema": schema,
                    "table_name": table_name,
                },
                csrf_token,
                opener,
            )
            dataset_id = int(result.get("result", result)["id"])
            outcomes.append(
                {"dataset": f"{schema}.{table_name}", "dataset_id": str(dataset_id), "status": "created"}
            )
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace").replace("\n", " ")[:600]
        print(
            f"Superset provisioning failed: HTTP {exc.code} {detail}",
            file=sys.stderr,
        )
        return 2
    except (KeyError, StopIteration, urllib.error.URLError, ValueError) as exc:
        print(f"Superset provisioning failed: {type(exc).__name__}", file=sys.stderr)
        return 2
    print(json.dumps({"superset_dataset_provisioning": "passed", "datasets": outcomes}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
