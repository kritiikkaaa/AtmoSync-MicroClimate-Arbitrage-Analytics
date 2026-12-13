"""Safely load simple local development variables without invoking a shell.

The file is deliberately small rather than using ``source .env``.  Shell
loading can execute malformed values and leak them to a terminal.  Deployment
environment variables always take precedence over the optional local file.
"""

from __future__ import annotations

import os
import re
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ENV_FILE = REPOSITORY_ROOT / ".env"
_ENV_KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _parse_value(raw_value: str) -> str:
    """Accept quoted or plain dotenv values without evaluating shell syntax."""

    value = raw_value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value


def load_local_environment(env_file: Path | None = None) -> dict[str, str]:
    """Load a local dotenv file safely and return values newly applied.

    Invalid lines are ignored rather than interpreted.  This intentionally
    supports the ``KEY=value`` form used by `.env.example`; it is not a shell
    parser.  Existing process values are never overwritten.
    """

    selected_file = env_file or DEFAULT_ENV_FILE
    if not selected_file.is_file():
        return {}

    applied: dict[str, str] = {}
    for raw_line in selected_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, raw_value = line.split("=", 1)
        key = key.strip()
        if not _ENV_KEY.fullmatch(key) or key in os.environ:
            continue
        value = _parse_value(raw_value)
        os.environ[key] = value
        applied[key] = value
    return applied
