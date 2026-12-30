import pytest
from pydantic import ValidationError

from config_wrangler.config_root import ConfigRoot


class AppConfig(ConfigRoot):
    service_port: int


def test_optional_ini_with_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("SERVICE_PORT", "8080")
    options = dict(start_path=tmp_path, file_name="absent.ini")
    with pytest.raises(FileNotFoundError):
        AppConfig.build_config_from_ini_env(**options)
    config = AppConfig.build_config_from_ini_env(**options, ignore_file_not_found=True)
    assert config.service_port == 8080

    monkeypatch.delenv("SERVICE_PORT")
    with pytest.raises(ValidationError):
        AppConfig.build_config_from_ini_env(**options, ignore_file_not_found=True)
