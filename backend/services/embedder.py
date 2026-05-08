# backend/services/embedder.py
import os
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_DATASETS_OFFLINE"] = "1"

from pathlib import Path
from sentence_transformers import SentenceTransformer
from typing import List
import numpy as np

MODEL_NAME = "BAAI/bge-m3"
_MODEL_CACHE_DIR = "data/models"


def check_model_ready(model_dir: str = _MODEL_CACHE_DIR) -> bool:
    """检查 bge-m3 模型文件是否完整。"""
    base = Path(model_dir) / "models--BAAI--bge-m3"
    if not base.exists():
        return False
    has_config = any(base.rglob("config.json"))
    has_tokenizer = any(base.rglob("tokenizer_config.json"))
    has_weights = any(base.rglob("*.safetensors"))
    return has_config and has_tokenizer and has_weights


class Embedder:
    _instance = None
    _model = None

    def __new__(cls):
        if cls._instance is None:
            instance = super().__new__(cls)
            instance._model = SentenceTransformer(
                MODEL_NAME,
                cache_folder=_MODEL_CACHE_DIR,
                local_files_only=True,
            )
            cls._instance = instance
        return cls._instance

    def embed(self, text: str) -> List[float]:
        vector = self._model.encode(text, normalize_embeddings=True)
        return vector.tolist()

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        vectors = self._model.encode(texts, normalize_embeddings=True, batch_size=32)
        return [v.tolist() for v in vectors]
