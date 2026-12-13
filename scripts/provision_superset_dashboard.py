"""Create the final AtmoSync charts, native filters, and dashboard via Superset's API."""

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
DATABASE_NAME = "AtmoSync Snowflake"
DASHBOARD_TITLE = "AtmoSync - Executive Micro-Climate Arbitrage"
DASHBOARD_SLUG = "atmosync-executive-micro-climate-arbitrage"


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
    with opener.open(request, timeout=30) as response:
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


def _metric(column_name: str, aggregate: str) -> dict[str, object]:
    return {
        "expressionType": "SIMPLE",
        "column": {"column_name": column_name},
        "aggregate": aggregate,
        "label": f"{aggregate}({column_name})",
    }


def _table_params(dataset_id: int, columns: list[str], filters: list[dict[str, object]] | None = None) -> str:
    return json.dumps(
        {
            "datasource": f"{dataset_id}__table",
            "viz_type": "table",
            # These are detail tables, not aggregate tables.  In Superset's
            # table visualisation, aggregate mode without a metric leaves the
            # front-end with an invalid table configuration even though the
            # database query itself succeeds.
            "query_mode": "raw",
            "all_columns": columns,
            "groupby": [],
            "metrics": [],
            "adhoc_filters": filters or [],
            "order_by_cols": [],
            "row_limit": 100,
            "page_length": 10,
            "include_time": False,
        }
    )


def _filter(column_name: str, value: str) -> dict[str, object]:
    return {
        "clause": "WHERE",
        "expressionType": "SIMPLE",
        "subject": column_name,
        "operator": "IN",
        "comparator": [value],
    }


def _chart_definitions(dataset_ids: dict[str, int]) -> list[dict[str, object]]:
    enriched = dataset_ids["ANALYTICS.INT_CONTAINER_TELEMETRY_ENRICHED"]
    health = dataset_ids["ANALYTICS.FCT_CONTAINER_HOURLY_HEALTH"]
    arbitrage = dataset_ids["ANALYTICS.FCT_SPOILAGE_ARBITRAGE"]
    raw = dataset_ids["RAW.RAW_IOT_TELEMETRY"]
    return [
        {
            "slice_name": "Historical container routes",
            "datasource_id": enriched,
            "viz_type": "table",
            "params": _table_params(
                enriched, ["CONTAINER_ID", "ROUTE_ID", "COMMODITY", "ORIGIN", "DESTINATION_MARKET"]
            ),
        },
        {
            "slice_name": "Temperature fluctuations",
            "datasource_id": enriched,
            "viz_type": "echarts_timeseries_line",
            "params": json.dumps(
                {
                    "datasource": f"{enriched}__table",
                    "viz_type": "echarts_timeseries_line",
                    "granularity_sqla": "EVENT_TS",
                    "time_grain_sqla": "PT1H",
                    "time_range": "No filter",
                    "metrics": [_metric("TEMPERATURE_C", "AVG")],
                    "groupby": ["CONTAINER_ID"],
                    "adhoc_filters": [],
                    "row_limit": 10000,
                }
            ),
        },
        {
            "slice_name": "Live container health",
            "datasource_id": health,
            "viz_type": "table",
            "params": _table_params(
                health,
                [
                    "EVENT_HOUR", "CONTAINER_ID", "ROUTE_ID", "COMMODITY", "AVG_TEMPERATURE_C",
                    "MAX_TEMPERATURE_C", "AT_RISK_EVENT_COUNT", "HEALTH_STATUS",
                ],
            ),
        },
        {
            "slice_name": "At-risk containers",
            "datasource_id": health,
            "viz_type": "table",
            "params": _table_params(
                health,
                ["CONTAINER_ID", "ROUTE_ID", "COMMODITY", "MAX_TEMPERATURE_C", "AT_RISK_EVENT_COUNT", "LATEST_EVENT_TS"],
                [_filter("HEALTH_STATUS", "AT_RISK")],
            ),
        },
        {
            "slice_name": "Spoilage exposure metric",
            "datasource_id": arbitrage,
            "viz_type": "big_number_total",
            "params": json.dumps(
                {
                    "datasource": f"{arbitrage}__table",
                    "viz_type": "big_number_total",
                    "metric": _metric("SPOILAGE_RISK_SCORE", "AVG"),
                    "time_range": "No filter",
                    "adhoc_filters": [],
                }
            ),
        },
        {
            "slice_name": "Financial arbitrage opportunities",
            "datasource_id": arbitrage,
            "viz_type": "dist_bar",
            "params": json.dumps(
                {
                    "datasource": f"{arbitrage}__table",
                    "viz_type": "dist_bar",
                    "groupby": ["CONTAINER_ID"],
                    "metrics": [_metric("ARBITRAGE_MARGIN_INR_PER_KG", "SUM")],
                    "adhoc_filters": [_filter("RECOMMENDATION", "REROUTE")],
                    "row_limit": 100,
                    "order_desc": True,
                }
            ),
        },
        {
            "slice_name": "Recommended rerouting destinations",
            "datasource_id": arbitrage,
            "viz_type": "table",
            "params": _table_params(
                arbitrage,
                [
                    "CONTAINER_ID", "COMMODITY", "PRIMARY_MARKET", "RECOMMENDED_MARKET",
                    "RECOMMENDED_TRAVEL_HOURS", "RECOMMENDED_SHELF_LIFE_BUFFER_HOURS",
                    "ARBITRAGE_MARGIN_INR_PER_KG", "RECOMMENDATION", "PRIORITY_STATUS",
                ],
            ),
        },
        {
            "slice_name": "Raw telemetry integrity table",
            "datasource_id": raw,
            "viz_type": "table",
            "params": _table_params(
                raw,
                ["EVENT_ID", "EVENT_TS", "CONTAINER_ID", "KAFKA_TOPIC", "KAFKA_PARTITION", "KAFKA_OFFSET", "INGESTED_AT"],
            ),
        },
    ]


def _native_filter(name: str, dataset_id: int, column_name: str, filter_type: str = "filter_select") -> dict[str, object]:
    return {
        "id": f"NATIVE_FILTER-{name.upper().replace(' ', '-')}",
        "name": name,
        "filterType": filter_type,
        "targets": [{"datasetId": dataset_id, "column": {"name": column_name}}],
        "defaultDataMask": {"extraFormData": {}, "filterState": {}, "ownState": {}},
        "controlValues": {"enableEmptyFilter": False, "multiSelect": True},
        "cascadeParentIds": [],
        "scope": {"rootPath": ["ROOT_ID"], "excluded": []},
        "type": "NATIVE_FILTER",
    }


def _dashboard_metadata(dataset_ids: dict[str, int]) -> str:
    enriched = dataset_ids["ANALYTICS.INT_CONTAINER_TELEMETRY_ENRICHED"]
    health = dataset_ids["ANALYTICS.FCT_CONTAINER_HOURLY_HEALTH"]
    arbitrage = dataset_ids["ANALYTICS.FCT_SPOILAGE_ARBITRAGE"]
    return json.dumps(
        {
            "timed_refresh_immune_slices": [],
            "native_filter_configuration": [
                _native_filter("Event time", enriched, "EVENT_TS", "filter_time"),
                _native_filter("Container", enriched, "CONTAINER_ID"),
                _native_filter("Commodity", enriched, "COMMODITY"),
                _native_filter("Route", enriched, "ROUTE_ID"),
                _native_filter("Health status", health, "HEALTH_STATUS"),
                _native_filter("Decision priority", arbitrage, "PRIORITY_STATUS"),
            ],
        }
    )


def _position_json(chart_ids: list[int]) -> str:
    root: dict[str, object] = {
        "ROOT_ID": {"id": "ROOT_ID", "type": "ROOT", "children": ["GRID_ID"]},
        "GRID_ID": {"id": "GRID_ID", "type": "GRID", "children": [], "parents": ["ROOT_ID"]},
    }
    for index, chart_id in enumerate(chart_ids):
        chart_key = f"CHART-{chart_id}"
        row_key = f"ROW-{index // 2 + 1}"
        if row_key not in root:
            root[row_key] = {
                "id": row_key,
                "type": "ROW",
                "children": [],
                "parents": ["ROOT_ID", "GRID_ID"],
                "meta": {"background": "BACKGROUND_TRANSPARENT"},
            }
            root["GRID_ID"]["children"].append(row_key)  # type: ignore[index]
        root[row_key]["children"].append(chart_key)  # type: ignore[index]
        root[chart_key] = {
            "id": chart_key,
            "type": "CHART",
            "children": [],
            "parents": ["ROOT_ID", "GRID_ID", row_key],
            "meta": {
                "chartId": chart_id,
                "width": 6,
                "height": 48,
                "sliceName": f"AtmoSync chart {chart_id}",
            },
        }
    return json.dumps(root)


def main() -> int:
    load_local_environment()
    if not os.getenv("SUPERSET_ADMIN_USERNAME") or not os.getenv("SUPERSET_ADMIN_PASSWORD"):
        print("Superset dashboard provisioning failed: missing local Superset admin configuration", file=sys.stderr)
        return 2
    try:
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        token = _login(opener)
        csrf_token = _request(opener, "GET", "/api/v1/security/csrf_token/", token)["result"]
        datasets = _request(opener, "GET", "/api/v1/dataset/?page_size=100", token)["result"]
        database_rows = _request(opener, "GET", "/api/v1/database/?page_size=100", token)["result"]
        database_id = next(row["id"] for row in database_rows if row["database_name"] == DATABASE_NAME)
        dataset_ids = {
            f"{row['schema']}.{row['table_name']}": int(row["id"])
            for row in datasets
            if int(row.get("database", {}).get("id", -1)) == int(database_id)
        }
        missing_datasets = [
            name for name in (
                "RAW.RAW_IOT_TELEMETRY",
                "ANALYTICS.INT_CONTAINER_TELEMETRY_ENRICHED",
                "ANALYTICS.FCT_CONTAINER_HOURLY_HEALTH",
                "ANALYTICS.FCT_SPOILAGE_ARBITRAGE",
            ) if name not in dataset_ids
        ]
        if missing_datasets:
            raise RuntimeError("missing documented datasets")

        dashboards = _request(opener, "GET", "/api/v1/dashboard/?page_size=100", token)["result"]
        existing_dashboard = next(
            (row for row in dashboards if row["dashboard_title"] == DASHBOARD_TITLE), None
        )
        if existing_dashboard:
            dashboard_id = int(existing_dashboard["id"])
            dashboard_status = "already_present"
        else:
            response = _request(
                opener,
                "POST",
                "/api/v1/dashboard/",
                token,
                {
                    "dashboard_title": DASHBOARD_TITLE,
                    "slug": DASHBOARD_SLUG,
                    "published": True,
                    "json_metadata": _dashboard_metadata(dataset_ids),
                    "position_json": _position_json([]),
                },
                csrf_token,
            )
            dashboard_id = int(response.get("result", response)["id"])
            dashboard_status = "created"

        existing_charts = _request(opener, "GET", "/api/v1/chart/?page_size=100", token)["result"]
        chart_ids: list[int] = []
        outcomes: list[dict[str, object]] = []
        for chart in _chart_definitions(dataset_ids):
            present = next((row for row in existing_charts if row["slice_name"] == chart["slice_name"]), None)
            if present:
                chart_id = int(present["id"])
                # Apply the documented definition on repeat runs too.  This
                # makes a repaired or upgraded dashboard reproducible rather
                # than retaining an earlier chart configuration.
                _request(
                    opener,
                    "PUT",
                    f"/api/v1/chart/{chart_id}",
                    token,
                    {**chart, "datasource_type": "table", "dashboards": [dashboard_id]},
                    csrf_token,
                )
                status = "updated"
            else:
                response = _request(
                    opener,
                    "POST",
                    "/api/v1/chart/",
                    token,
                    {**chart, "datasource_type": "table", "dashboards": [dashboard_id]},
                    csrf_token,
                )
                response_row = response.get("result", response)
                if "id" in response_row:
                    chart_id = int(response_row["id"])
                else:
                    refreshed_charts = _request(
                        opener, "GET", "/api/v1/chart/?page_size=100", token
                    )["result"]
                    chart_id = int(
                        next(
                            row["id"]
                            for row in refreshed_charts
                            if row["slice_name"] == chart["slice_name"]
                        )
                    )
                status = "created"
            chart_ids.append(chart_id)
            outcomes.append({"chart": chart["slice_name"], "chart_id": chart_id, "status": status})

        _request(
            opener,
            "PUT",
            f"/api/v1/dashboard/{dashboard_id}",
            token,
            {
                "published": True,
                "json_metadata": _dashboard_metadata(dataset_ids),
                "position_json": _position_json(chart_ids),
            },
            csrf_token,
        )
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace").replace("\n", " ")[:600]
        print(f"Superset dashboard provisioning failed: HTTP {exc.code} {detail}", file=sys.stderr)
        return 2
    except (KeyError, StopIteration, RuntimeError, urllib.error.URLError, ValueError) as exc:
        print(
            f"Superset dashboard provisioning failed: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        return 2

    print(
        json.dumps(
            {
                "superset_dashboard_provisioning": "passed",
                "dashboard_id": dashboard_id,
                "dashboard_status": dashboard_status,
                "charts": outcomes,
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
