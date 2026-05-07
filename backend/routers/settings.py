# backend/routers/settings.py
import configparser
from fastapi import APIRouter
from pydantic import BaseModel

CONFIG_PATH = "config.ini"


class SettingsPayload(BaseModel):
    llm_mode: str = "ollama"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3"
    lmstudio_base_url: str = "http://localhost:1234/v1"
    lmstudio_model: str = "local-model"
    api_base_url: str = "https://api.anthropic.com"
    api_key: str = ""
    api_model: str = "claude-sonnet-4-6"
    api_type: str = "auto"
    chunk_size: int = 512
    chunk_overlap: int = 64
    top_k: int = 5
    watcher_mode: str = "auto"
    watcher_interval: int = 60
    use_langchain: bool = False
    vision_timeout: int = 10


def make_settings_router() -> APIRouter:
    router = APIRouter(prefix="/api/settings", tags=["settings"])

    @router.get("")
    def get_settings():
        cfg = configparser.ConfigParser()
        cfg.read(CONFIG_PATH, encoding="utf-8")
        return {
            "llm_mode": cfg.get("llm", "mode", fallback="ollama"),
            "ollama_base_url": cfg.get("llm", "ollama_base_url", fallback="http://localhost:11434"),
            "ollama_model": cfg.get("llm", "ollama_model", fallback="llama3"),
            "lmstudio_base_url": cfg.get("llm", "lmstudio_base_url", fallback="http://localhost:1234/v1"),
            "lmstudio_model": cfg.get("llm", "lmstudio_model", fallback="local-model"),
            "api_base_url": cfg.get("llm", "api_base_url", fallback="https://api.anthropic.com"),
            "api_key": cfg.get("llm", "api_key", fallback=""),
            "api_model": cfg.get("llm", "api_model", fallback="claude-sonnet-4-6"),
            "api_type": cfg.get("llm", "api_type", fallback="auto"),
            "chunk_size": cfg.getint("embedding", "chunk_size", fallback=512),
            "chunk_overlap": cfg.getint("embedding", "chunk_overlap", fallback=64),
            "top_k": cfg.getint("search", "top_k", fallback=5),
            "watcher_mode": cfg.get("watcher", "mode", fallback="auto"),
            "watcher_interval": cfg.getint("watcher", "interval", fallback=60),
            "use_langchain": cfg.getboolean("general", "use_langchain", fallback=False),
            "vision_timeout": cfg.getint("vision", "vision_timeout", fallback=10),
        }

    @router.post("")
    def save_settings(body: SettingsPayload):
        cfg = configparser.ConfigParser()
        cfg.read(CONFIG_PATH, encoding="utf-8")

        if not cfg.has_section("llm"):
            cfg.add_section("llm")
        cfg.set("llm", "mode", body.llm_mode)
        cfg.set("llm", "ollama_base_url", body.ollama_base_url)
        cfg.set("llm", "ollama_model", body.ollama_model)
        cfg.set("llm", "lmstudio_base_url", body.lmstudio_base_url)
        cfg.set("llm", "lmstudio_model", body.lmstudio_model)
        cfg.set("llm", "api_base_url", body.api_base_url)
        cfg.set("llm", "api_key", body.api_key)
        cfg.set("llm", "api_model", body.api_model)
        cfg.set("llm", "api_type", body.api_type)

        if not cfg.has_section("embedding"):
            cfg.add_section("embedding")
        cfg.set("embedding", "chunk_size", str(body.chunk_size))
        cfg.set("embedding", "chunk_overlap", str(body.chunk_overlap))

        if not cfg.has_section("search"):
            cfg.add_section("search")
        cfg.set("search", "top_k", str(body.top_k))

        if not cfg.has_section("watcher"):
            cfg.add_section("watcher")
        cfg.set("watcher", "mode", body.watcher_mode)
        cfg.set("watcher", "interval", str(body.watcher_interval))

        if not cfg.has_section("general"):
            cfg.add_section("general")
        cfg.set("general", "use_langchain", str(body.use_langchain).lower())

        if not cfg.has_section("vision"):
            cfg.add_section("vision")
        cfg.set("vision", "vision_timeout", str(body.vision_timeout))

        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            cfg.write(f)
        return {"ok": True}

    return router
