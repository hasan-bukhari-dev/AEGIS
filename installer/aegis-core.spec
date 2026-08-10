# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

ROOT = Path(SPECPATH).parent
BACKEND = ROOT / "backend"

analysis = Analysis(
    [str(BACKEND / "aegis_api" / "release_runner.py")],
    pathex=[str(BACKEND)],
    binaries=[],
    datas=[(str(BACKEND / "alembic"), "alembic")],
    hiddenimports=[
        "uvicorn.logging",
        "uvicorn.loops.auto",
        "uvicorn.protocols.http.auto",
        "uvicorn.protocols.websockets.auto",
        "uvicorn.lifespan.on",
        "watchdog.observers.winapi",
        "pypdf",
        "openpyxl",
        "pptx",
        "lxml.etree",
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(analysis.pure)
exe = EXE(
    pyz,
    analysis.scripts,
    analysis.binaries,
    analysis.datas,
    [],
    name="aegis-core",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
)
