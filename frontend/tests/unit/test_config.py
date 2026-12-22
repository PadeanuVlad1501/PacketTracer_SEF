import pytest

from config import FrontendSettings


def test_default_settings_match_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in (
        "PD_API_BASE_URL",
        "PD_FRONTEND_HOST",
        "PD_FRONTEND_PORT",
        "PD_REQUEST_TIMEOUT_SECONDS",
    ):
        monkeypatch.delenv(var, raising=False)

    settings = FrontendSettings.from_env()

    assert settings.api_base_url == "http://127.0.0.1:8000/api/v1"
    assert settings.frontend_host == "127.0.0.1"
    assert settings.frontend_port == 8080
    assert settings.request_timeout_seconds == 35.0


def test_from_env_overrides_and_rejects_non_positive_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PD_API_BASE_URL", "http://127.0.0.1:9000/api/v1/")
    monkeypatch.setenv("PD_FRONTEND_HOST", "0.0.0.0")
    monkeypatch.setenv("PD_FRONTEND_PORT", "5173")
    monkeypatch.setenv("PD_REQUEST_TIMEOUT_SECONDS", "45.5")

    settings = FrontendSettings.from_env()

    assert settings.api_base_url == "http://127.0.0.1:9000/api/v1"
    assert settings.frontend_host == "0.0.0.0"
    assert settings.frontend_port == 5173
    assert settings.request_timeout_seconds == 45.5

    monkeypatch.setenv("PD_REQUEST_TIMEOUT_SECONDS", "0")
    with pytest.raises(ValueError, match="request_timeout_seconds"):
        FrontendSettings.from_env()


@pytest.mark.parametrize(
    ("env_var", "value", "match"),
    [
        ("PD_API_BASE_URL", "   ", "api_base_url"),
        ("PD_FRONTEND_HOST", "   ", "frontend_host"),
        ("PD_FRONTEND_PORT", "0", "frontend_port"),
        ("PD_FRONTEND_PORT", "65536", "frontend_port"),
    ],
)
def test_from_env_rejects_invalid_url_host_and_port(
    monkeypatch: pytest.MonkeyPatch,
    env_var: str,
    value: str,
    match: str,
) -> None:
    monkeypatch.setenv(env_var, value)
    with pytest.raises(ValueError, match=match):
        FrontendSettings.from_env()
