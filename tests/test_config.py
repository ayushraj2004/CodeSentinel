import pytest
from pydantic import ValidationError

from codesentinel.config import Settings, get_settings


def test_defaults():
    settings = Settings()
    assert settings.llm_model == "qwen2.5-coder:3b"
    assert settings.embed_model == "nomic-embed-text"
    assert settings.ollama_base_url == "http://localhost:11434"
    assert settings.qdrant_url == "http://localhost:6333"
    assert settings.api_port == 8000


def test_environment_overrides_defaults(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "qwen2.5-coder:7b")
    monkeypatch.setenv("API_PORT", "9001")
    settings = Settings()
    assert settings.llm_model == "qwen2.5-coder:7b"
    assert settings.api_port == 9001


def test_dotenv_file_is_read(tmp_path):
    (tmp_path / ".env").write_text("LLM_MODEL=from-dotenv\n")
    assert Settings().llm_model == "from-dotenv"


def test_trailing_slash_is_stripped(monkeypatch):
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://ollama:11434/")
    assert Settings().ollama_base_url == "http://ollama:11434"


def test_log_level_is_normalised(monkeypatch):
    monkeypatch.setenv("LOG_LEVEL", "debug")
    assert Settings().log_level == "DEBUG"


def test_invalid_log_level_is_rejected(monkeypatch):
    monkeypatch.setenv("LOG_LEVEL", "loud")
    with pytest.raises(ValidationError):
        Settings()


def test_invalid_port_is_rejected(monkeypatch):
    monkeypatch.setenv("API_PORT", "70000")
    with pytest.raises(ValidationError):
        Settings()


def test_get_settings_is_cached():
    assert get_settings() is get_settings()
