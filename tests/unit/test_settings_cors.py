from reka_core.core.settings import AppSettings


def test_cors_origins_accepts_comma_separated_env(monkeypatch):
    monkeypatch.setenv(
        "REKA_CORS_ORIGINS", "http://localhost:3010, http://127.0.0.1:3010"
    )
    settings = AppSettings(_env_file=None)
    assert settings.cors_origins == [
        "http://localhost:3010",
        "http://127.0.0.1:3010",
    ]


def test_cors_origins_accepts_json_array_env(monkeypatch):
    monkeypatch.setenv("REKA_CORS_ORIGINS", '["https://example.com", "http://localhost:3000"]')
    settings = AppSettings(_env_file=None)
    assert settings.cors_origins == ["https://example.com", "http://localhost:3000"]


def test_cors_origins_accepts_list_input():
    settings = AppSettings(_env_file=None, cors_origins=["http://localhost:3000"])
    assert settings.cors_origins == ["http://localhost:3000"]
