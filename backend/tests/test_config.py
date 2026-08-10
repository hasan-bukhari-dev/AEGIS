from aegis_api.core.config import get_settings


def test_data_directory_is_created():
    settings = get_settings()
    assert settings.data_dir.exists()
    assert settings.log_dir.exists()
    assert settings.database_url.startswith("sqlite:///")
