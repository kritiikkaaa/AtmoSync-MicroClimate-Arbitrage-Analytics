"""Save query contexts for AtmoSync charts and validate their live Superset data calls."""

from __future__ import annotations

import http.cookiejar
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT / "src"))

from atmosync.runtime_env import load_local_environment  # noqa: E402


SUPERSET_URL = "http://127.0.0.1:8088"


def _request(
    opener: urllib.request.OpenerDirector,
    method: str,
    path: str,
    token: str,
    payload: dict[str, object] | None = None,
    csrf_token: str | None = None,
) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    if csrf_token:
        headers["X-CSRFToken"] = csrf_token
    request = urllib.request.Request(
        f"{SUPERSET_URL}{path}", data=body, headers=headers, method=method
    )
    with opener.open(request, timeout=60) as response:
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


def _filters(form_data: dict[str, object]) -> list[dict[str, object]]:
    result: list[dict[str, object]] = []
    for item in form_data.get("adhoc_filters", []):
        if isinstance(item, dict) and item.get("expressionType") == "SIMPLE":
            result.append(
                {
                    "col": item.get("subject"),
                    "op": item.get("operator"),
                    "val": item.get("comparator"),
                }
            )
    return result


def _query_context(chart: dict[str, Any]) -> str:
    form_data = json.loads(chart["params"])
    viz_type = str(chart["viz_type"])
    columns = list(form_data.get("all_columns", []))
    if not columns:
        columns = list(form_data.get("groupby", []))
    if viz_type == "echarts_timeseries_line":
        columns = ["EVENT_TS", *list(form_data.get("groupby", []))]
    metrics = form_data.get("metrics", [])
    if not metrics and form_data.get("metric"):
        metrics = [form_data["metric"]]
    context = {
        "datasource": {"id": chart["datasource_id"], "type": "table"},
        "force": True,
        "queries": [
            {
                "time_range": form_data.get("time_range", "No filter"),
                "granularity": form_data.get("granularity_sqla"),
                "filters": _filters(form_data),
                "extras": {"time_grain_sqla": form_data.get("time_grain_sqla"), "having": "", "where": ""},
                "applied_time_extras": {},
                "columns": columns,
                "metrics": metrics,
                "orderby": [],
                "annotation_layers": [],
                "row_limit": int(form_data.get("row_limit", 1000)),
                "series_limit": 0,
                "order_desc": bool(form_data.get("order_desc", True)),
                "url_params": {},
                "custom_params": {},
                "custom_form_data": {},
                "post_processing": [],
            }
        ],
        "form_data": form_data,
        "result_format": "json",
        "result_type": "full",
    }
    return json.dumps(context)


def main() -> int:
    load_local_environment()
    if not os.getenv("SUPERSET_ADMIN_USERNAME") or not os.getenv("SUPERSET_ADMIN_PASSWORD"):
        print("Superset validation failed: missing local Superset admin configuration", file=sys.stderr)
        return 2
    try:
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        token = _login(opener)
        csrf_token = _request(opener, "GET", "/api/v1/security/csrf_token/", token)["result"]
        charts = _request(opener, "GET", "/api/v1/chart/?page_size=100", token)["result"]
        outcomes: list[dict[str, object]] = []
        for listed_chart in sorted(charts, key=lambda item: int(item["id"])):
            chart_id = int(listed_chart["id"])
            chart = _request(opener, "GET", f"/api/v1/chart/{chart_id}", token)["result"]
            chart["datasource_id"] = chart.get("datasource_id", listed_chart["datasource_id"])
            context = _query_context(chart)
            _request(
                opener,
                "PUT",
                f"/api/v1/chart/{chart_id}",
                token,
                {
                    "datasource_id": chart["datasource_id"],
                    "datasource_type": "table",
                    "query_context": context,
                    "query_context_generation": True,
                },
                csrf_token,
            )
            payload = _request(opener, "GET", f"/api/v1/chart/{chart_id}/data/", token)
            result_sets = payload.get("result", [])
            result_errors = [
                str(result.get("error"))
                for result in result_sets
                if isinstance(result, dict) and result.get("error")
            ]
            outcome: dict[str, object] = {
                "chart": chart["slice_name"],
                "chart_id": chart_id,
                "result_sets": len(result_sets),
            }
            if result_errors:
                # Superset sometimes returns the complete SQL in an error;
                # a concise message is sufficient for safe diagnostics.
                outcome["status"] = "failed"
                outcome["error"] = result_errors[0][:300]
            else:
                outcome["status"] = "passed"
            outcomes.append(outcome)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace").replace("\n", " ")[:600]
        print(f"Superset validation failed: HTTP {exc.code} {detail}", file=sys.stderr)
        return 2
    except (KeyError, ValueError, urllib.error.URLError) as exc:
        print(f"Superset validation failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    failed_count = sum(item["status"] == "failed" for item in outcomes)
    print(
        json.dumps(
            {
                "superset_chart_validation": "passed" if not failed_count else "failed",
                "charts": outcomes,
            },
            sort_keys=True,
        )
    )
    return 0 if not failed_count else 2


if __name__ == "__main__":
    raise SystemExit(main())
