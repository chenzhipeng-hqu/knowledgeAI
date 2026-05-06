import pytest
from backend.config import Settings

def test_settings_loads_llm_mode():
    s = Settings("config.ini")
    assert s.llm_mode in ("ollama", "lmstudio", "api")

def test_settings_chunk_size():
    s = Settings("config.ini")
    assert s.chunk_size == 512

def test_settings_chunk_overlap():
    s = Settings("config.ini")
    assert s.chunk_overlap == 64

def test_settings_top_k():
    s = Settings("config.ini")
    assert s.top_k == 5

def test_settings_vision_timeout():
    s = Settings("config.ini")
    assert s.vision_timeout == 10

def test_settings_watcher_mode():
    s = Settings("config.ini")
    assert s.watcher_mode in ("auto", "manual")

def test_settings_watcher_interval():
    s = Settings("config.ini")
    assert s.watcher_interval == 60
