import os
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def isolated_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("AEGIS_DATA_DIR", str(tmp_path / "aegis-data"))
    from aegis_api.core.config import get_settings
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
