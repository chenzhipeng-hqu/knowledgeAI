import pytest
from unittest.mock import patch, MagicMock
from backend.config import Settings
from backend.services.llm import LLMService


def test_llm_service_ollama_mode():
    s = Settings("config.ini")
    svc = LLMService(s)
    assert svc.client is not None


def test_llm_service_builds_prompt():
    s = Settings("config.ini")
    svc = LLMService(s)
    prompt = svc.build_rag_prompt("what is RAG?", ["RAG stands for Retrieval Augmented Generation"])
    assert "RAG" in prompt
    assert "what is RAG?" in prompt


def test_vision_support_detection_returns_bool():
    s = Settings("config.ini")
    svc = LLMService(s)
    result = svc.check_vision_support()
    assert isinstance(result, bool)
