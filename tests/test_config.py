from supportsage.config import Settings, get_settings


def test_defaults_are_sensible():
    s = Settings(api_key="x", chat_model="c", embedding_model="e")
    assert s.chunk_size == 500
    assert s.chunk_overlap == 100
    assert s.top_k_candidates > s.top_k_final


def test_missing_reports_empty_required_settings():
    s = Settings(api_key="", base_url="https://example.test/v1/", chat_model="", embedding_model="e")
    assert set(s.missing()) == {"NEBIUS_API_KEY", "CHAT_MODEL"}


def test_api_key_not_in_repr():
    s = Settings(api_key="super-secret-value", chat_model="c", embedding_model="e")
    assert "super-secret-value" not in repr(s)


def test_get_settings_returns_settings():
    assert isinstance(get_settings(), Settings)
