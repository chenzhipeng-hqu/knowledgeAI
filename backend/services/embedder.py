# backend/services/embedder.py
import os
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_DATASETS_OFFLINE"] = "1"

from sentence_transformers import SentenceTransformer
from typing import List
import numpy as np

MODEL_NAME = "BAAI/bge-m3"
_MODEL_CACHE_DIR = "data/models"


def check_model_ready(model_dir: str = _MODEL_CACHE_DIR) -> bool:
    """检查 bge-m3 模型文件是否完整。"""
    from pathlib import Path
    base = Path(model_dir) / "models--BAAI--bge-m3"
    if not base.exists():
        return False
    # 在所有 snapshots 子目录中查找关键文件
    all_files = list(base.rglob("config.json"))
    if not all_files:
        return False
    has_tokenizer = bool(list(base.rglob("tokenizer_config.json")))
    has_weights = bool(list(base.rglob("*.safetensors")))
    return has_tokenizer and has_weights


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
