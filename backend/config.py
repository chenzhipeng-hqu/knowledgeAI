import configparser
from pathlib import Path


class Settings:
    def __init__(self, config_path: str = "config.ini"):
        self._cfg = configparser.ConfigParser()
        self._cfg.read(config_path, encoding="utf-8")

    @property
    def llm_mode(self) -> str:
        return self._cfg.get("llm", "mode", fallback="ollama")

    @property
    def ollama_base_url(self) -> str:
        return self._cfg.get("llm", "ollama_base_url", fallback="http://localhost:11434")

    @property
    def ollama_model(self) -> str:
        return self._cfg.get("llm", "ollama_model", fallback="llama3")

    @property
    def lmstudio_base_url(self) -> str:
        return self._cfg.get("llm", "lmstudio_base_url", fallback="http://localhost:1234/v1")

    @property
    def lmstudio_model(self) -> str:
        return self._cfg.get("llm", "lmstudio_model", fallback="local-model")

    @property
    def api_base_url(self) -> str:
        return self._cfg.get("llm", "api_base_url", fallback="https://api.anthropic.com")

    @property
    def api_key(self) -> str:
        return self._cfg.get("llm", "api_key", fallback="")

    @property
    def api_model(self) -> str:
        return self._cfg.get("llm", "api_model", fallback="claude-sonnet-4-6")

    @property
    def api_type(self) -> str:
        return self._cfg.get("llm", "api_type", fallback="auto")

    @property
    def vision_timeout(self) -> int:
        return self._cfg.getint("vision", "vision_timeout", fallback=10)

    @property
    def chunk_size(self) -> int:
        return self._cfg.getint("embedding", "chunk_size", fallback=512)

    @property
    def chunk_overlap(self) -> int:
        return self._cfg.getint("embedding", "chunk_overlap", fallback=64)

    @property
    def top_k(self) -> int:
        return self._cfg.getint("search", "top_k", fallback=5)

    @property
    def watcher_mode(self) -> str:
        return self._cfg.get("watcher", "mode", fallback="auto")

    @property
    def watcher_interval(self) -> int:
        return self._cfg.getint("watcher", "interval", fallback=60)

    @property
    def use_langchain(self) -> bool:
        return self._cfg.getboolean("general", "use_langchain", fallback=False)


settings = Settings()
