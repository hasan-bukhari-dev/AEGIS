"""Run the AEGIS development stack: database migration + FastAPI + Tauri."""
from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"


def _env() -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(BACKEND)
    return env


def main() -> int:
    env = _env()
    migration = subprocess.run(
        [sys.executable, "-m", "alembic", "-c", str(BACKEND / "alembic.ini"), "upgrade", "head"],
        cwd=ROOT,
        env=env,
    )
    if migration.returncode != 0:
        return migration.returncode

    backend = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "aegis_api.main:app", "--host", "127.0.0.1", "--port", "8765"],
        cwd=ROOT,
        env=env,
    )

    try:
        time.sleep(1.0)
        desktop = subprocess.Popen(["npm", "run", "tauri:dev"], cwd=FRONTEND, env=env)
        return desktop.wait()
    finally:
        if backend.poll() is None:
            if os.name == "nt":
                backend.terminate()
            else:
                backend.send_signal(signal.SIGTERM)
            try:
                backend.wait(timeout=5)
            except subprocess.TimeoutExpired:
                backend.kill()


if __name__ == "__main__":
    raise SystemExit(main())
