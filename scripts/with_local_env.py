"""Run one command with the project's local .env parsed without a shell."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT / "src"))

from atmosync.runtime_env import load_local_environment  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a command with safe local dotenv values.")
    parser.add_argument("--cwd", type=Path, default=REPOSITORY_ROOT)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        parser.error("provide a command after --")
    load_local_environment()
    completed = subprocess.run(command, cwd=args.cwd, env=os.environ.copy(), check=False)
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
