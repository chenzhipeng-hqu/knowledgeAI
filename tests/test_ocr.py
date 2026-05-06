import pytest
from unittest.mock import patch
from backend.services.ocr import extract_text_from_image


def test_extract_text_returns_string():
    with patch("pytesseract.image_to_string", return_value="hello world"):
        result = extract_text_from_image("fake_path.png")
    assert isinstance(result, str)


def test_extract_text_handles_missing_file():
    result = extract_text_from_image("/nonexistent/path/image.png")
    assert isinstance(result, str)
    assert result == ""
