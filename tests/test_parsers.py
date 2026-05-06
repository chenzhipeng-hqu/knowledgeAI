import pytest
import tempfile
import os
from pathlib import Path
from backend.services.parsers import parse_file


def test_parse_txt():
    with tempfile.NamedTemporaryFile(suffix=".txt", mode="w", encoding="utf-8", delete=False) as f:
        f.write("hello world")
        path = f.name
    try:
        result = parse_file(path)
        assert "hello world" in result
    finally:
        os.unlink(path)


def test_parse_md():
    with tempfile.NamedTemporaryFile(suffix=".md", mode="w", encoding="utf-8", delete=False) as f:
        f.write("# Title\n\nContent here")
        path = f.name
    try:
        result = parse_file(path)
        assert "Title" in result
        assert "Content here" in result
    finally:
        os.unlink(path)


def test_parse_unsupported_returns_empty():
    result = parse_file("/fake/file.xyz")
    assert result == ""


def test_parse_html():
    with tempfile.NamedTemporaryFile(suffix=".html", mode="w", encoding="utf-8", delete=False) as f:
        f.write("<html><body><p>Hello HTML</p></body></html>")
        path = f.name
    try:
        result = parse_file(path)
        assert "Hello HTML" in result
    finally:
        os.unlink(path)
