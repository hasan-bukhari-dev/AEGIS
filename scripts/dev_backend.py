from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"


def main() -> int:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(BACKEND)
    return subprocess.call(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "aegis_api.main:app",
            "--host",
            env.get("AEGIS_HOST", "127.0.0.1"),
            "--port",
            env.get("AEGIS_PORT", "8765"),
            "--reload",
        ],
        cwd=ROOT,
        env=env,
    )


if __name__ == "__main__":
    raise SystemExit(main())
