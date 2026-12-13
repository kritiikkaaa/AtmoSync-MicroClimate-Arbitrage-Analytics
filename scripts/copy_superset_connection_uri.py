"""Copy a URL-encoded Superset Snowflake connection URI to the macOS clipboard."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT / "src"))

from atmosync.runtime_env import load_local_environment  # noqa: E402


def main() -> int:
    load_local_environment()
    required = ("SNOWFLAKE_ACCOUNT", "SNOWFLAKE_USER", "SNOWFLAKE_PASSWORD")
    missing = [key for key in required if not os.getenv(key)]
    if missing:
        print(f"Missing required local configuration: {', '.join(missing)}", file=sys.stderr)
        return 2
    database = os.getenv("SNOWFLAKE_DATABASE", "ATMOSYNC")
    warehouse = os.getenv("SNOWFLAKE_WAREHOUSE", "ATMOSYNC_WH")
    role = os.getenv("SNOWFLAKE_ALERT_ROLE", "ATMOSYNC_ANALYST")
    uri = (
        f"snowflake://{quote(os.environ['SNOWFLAKE_USER'], safe='')}:"
        f"{quote(os.environ['SNOWFLAKE_PASSWORD'], safe='')}@"
        f"{os.environ['SNOWFLAKE_ACCOUNT']}/{database}/ANALYTICS?"
        f"warehouse={quote(warehouse, safe='')}&role={quote(role, safe='')}"
    )
    try:
        subprocess.run(["pbcopy"], input=uri, text=True, check=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"Unable to copy Superset URI to clipboard: {type(exc).__name__}", file=sys.stderr)
        return 2
    print("Superset Snowflake URI copied to the local clipboard.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
