# tests/test_embedder.py
import pytest
from backend.services.embedder import Embedder


def test_embed_returns_list_of_floats():
    embedder = Embedder()
    result = embedder.embed("hello world")
    assert isinstance(result, list)
    assert len(result) > 0
    assert isinstance(result[0], float)


def test_embed_batch_returns_list_of_lists():
    embedder = Embedder()
    results = embedder.embed_batch(["hello", "world"])
    assert len(results) == 2
    assert len(results[0]) == len(results[1])


def test_embed_dimension_is_1024():
    embedder = Embedder()
    result = embedder.embed("test")
    assert len(result) == 1024
