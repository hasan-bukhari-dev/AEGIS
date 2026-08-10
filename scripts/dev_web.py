"""Run FastAPI and the browser-based Vite UI when a Rust/Tauri toolchain is unavailable."""
from __future__ import annotations

import os
import signal
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"


def main() -> int:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(BACKEND)
    backend = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "aegis_api.main:app", "--host", "127.0.0.1", "--port", "8765"],
        cwd=ROOT,
        env=env,
    )
    try:
        return subprocess.call(["npm", "run", "dev"], cwd=FRONTEND, env=env)
    finally:
        if backend.poll() is None:
            backend.send_signal(signal.SIGTERM if os.name != "nt" else signal.SIGTERM)


if __name__ == "__main__":
    raise SystemExit(main())
