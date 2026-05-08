import os
import tempfile
from pathlib import Path
from backend.services.embedder import check_model_ready


def test_check_model_ready_empty_dir():
    with tempfile.TemporaryDirectory() as d:
        assert check_model_ready(d) is False


def test_check_model_ready_missing_safetensors():
    with tempfile.TemporaryDirectory() as d:
        model_dir = Path(d) / "models--BAAI--bge-m3" / "snapshots" / "abc123"
        model_dir.mkdir(parents=True)
        (model_dir / "config.json").write_text("{}")
        (model_dir / "tokenizer_config.json").write_text("{}")
        # no .safetensors
        assert check_model_ready(d) is False


def test_check_model_ready_complete():
    with tempfile.TemporaryDirectory() as d:
        model_dir = Path(d) / "models--BAAI--bge-m3" / "snapshots" / "abc123"
        model_dir.mkdir(parents=True)
        (model_dir / "config.json").write_text("{}")
        (model_dir / "tokenizer_config.json").write_text("{}")
        (model_dir / "model.safetensors").write_bytes(b"fake")
        assert check_model_ready(d) is True
