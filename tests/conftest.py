# tests/conftest.py
import pytest
from unittest.mock import patch, MagicMock


@pytest.fixture(autouse=True)
def mock_model_deps():
    """Mock model-related deps so tests work without model on disk."""
    mock_embedder = MagicMock()
    mock_embedder.embed.return_value = [0.0] * 1024
    mock_embedder.embed_batch.return_value = [[0.0] * 1024]

    with patch("backend.services.embedder.check_model_ready", return_value=True), \
         patch("backend.services.embedder.Embedder", return_value=mock_embedder):
        yield
