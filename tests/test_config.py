import pytest
import configparser
import tempfile
import os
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


def test_api_type_default():
    settings = Settings(config_path="nonexistent.ini")
    assert settings.api_type == "auto"


def test_api_type_reads_from_config():
    cfg = configparser.ConfigParser()
    cfg["llm"] = {"api_type": "anthropic"}
    with tempfile.NamedTemporaryFile(mode="w", suffix=".ini", delete=False) as f:
        cfg.write(f)
        path = f.name
    try:
        settings = Settings(config_path=path)
        assert settings.api_type == "anthropic"
    finally:
        os.unlink(path)
