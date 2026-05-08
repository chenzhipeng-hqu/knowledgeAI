# tests/test_llm.py
import pytest
from unittest.mock import MagicMock, patch
from backend.config import Settings
from backend.services.llm import LLMService


def _make_settings(api_type="auto", api_base_url="https://api.example.com"):
    s = MagicMock(spec=Settings)
    s.llm_mode = "api"
    s.api_type = api_type
    s.api_base_url = api_base_url
    s.api_key = "test-key"
    s.api_model = "test-model"
    return s


def test_resolve_api_type_explicit_anthropic():
    s = _make_settings(api_type="anthropic")
    with patch("backend.services.llm.anthropic"):
        svc = LLMService(s)
    assert svc._resolve_api_type() == "anthropic"


def test_resolve_api_type_explicit_openai():
    s = _make_settings(api_type="openai")
    with patch("backend.services.llm.OpenAI"):
        svc = LLMService(s)
    assert svc._resolve_api_type() == "openai"


def test_resolve_api_type_auto_anthropic_url():
    s = _make_settings(api_type="auto", api_base_url="https://api.anthropic.com")
    with patch("backend.services.llm.anthropic"):
        svc = LLMService(s)
    assert svc._resolve_api_type() == "anthropic"


def test_resolve_api_type_auto_other_url():
    s = _make_settings(api_type="auto", api_base_url="https://api.example.com")
    with patch("backend.services.llm.OpenAI"):
        svc = LLMService(s)
    assert svc._resolve_api_type() == "openai"


def test_chat_stream_anthropic_yields_text():
    s = _make_settings(api_type="anthropic")
    mock_anthropic = MagicMock()
    mock_stream_ctx = MagicMock()
    mock_stream_ctx.__enter__ = MagicMock(return_value=MagicMock(text_stream=["hello", " world"]))
    mock_stream_ctx.__exit__ = MagicMock(return_value=False)
    mock_anthropic.Anthropic.return_value.messages.stream.return_value = mock_stream_ctx

    with patch("backend.services.llm.anthropic", mock_anthropic):
        svc = LLMService(s)
        result = list(svc.chat_stream([{"role": "user", "content": "hi"}]))

    assert result == ["hello", " world"]


def test_chat_stream_openai_yields_text():
    s = _make_settings(api_type="openai")
    mock_chunk1 = MagicMock()
    mock_chunk1.choices[0].delta.content = "foo"
    mock_chunk2 = MagicMock()
    mock_chunk2.choices[0].delta.content = None
    mock_openai = MagicMock()
    mock_openai.return_value.chat.completions.create.return_value = [mock_chunk1, mock_chunk2]

    with patch("backend.services.llm.OpenAI", mock_openai):
        svc = LLMService(s)
        result = list(svc.chat_stream([{"role": "user", "content": "hi"}]))

    assert result == ["foo"]


def test_generate_tags_anthropic():
    s = _make_settings(api_type="anthropic")
    mock_anthropic = MagicMock()
    mock_response = MagicMock()
    mock_response.content[0].text = "tag1, tag2, tag3"
    mock_anthropic.Anthropic.return_value.messages.create.return_value = mock_response

    with patch("backend.services.llm.anthropic", mock_anthropic):
        svc = LLMService(s)
        tags = svc.generate_tags("some content")

    assert tags == ["tag1", "tag2", "tag3"]


def test_generate_folders_openai():
    s = _make_settings(api_type="openai")
    mock_response = MagicMock()
    mock_response.choices[0].message.content = "硬件文档, MCU 参考"
    mock_openai = MagicMock()
    mock_openai.return_value.chat.completions.create.return_value = mock_response

    with patch("backend.services.llm.OpenAI", mock_openai):
        svc = LLMService(s)
        folders = svc.generate_folders("some content about MCU")

    assert folders == ["硬件文档", "MCU 参考"]


def test_generate_folders_anthropic():
    s = _make_settings(api_type="anthropic")
    mock_anthropic = MagicMock()
    mock_response = MagicMock()
    mock_response.content[0].text = "嵌入式, ARM"
    mock_anthropic.Anthropic.return_value.messages.create.return_value = mock_response

    with patch("backend.services.llm.anthropic", mock_anthropic):
        svc = LLMService(s)
        folders = svc.generate_folders("some content")

    assert folders == ["嵌入式", "ARM"]


def test_generate_folders_returns_empty_on_failure():
    s = _make_settings(api_type="openai")
    mock_openai = MagicMock()
    mock_openai.return_value.chat.completions.create.side_effect = Exception("fail")

    with patch("backend.services.llm.OpenAI", mock_openai):
        svc = LLMService(s)
        folders = svc.generate_folders("content")

    assert folders == []
