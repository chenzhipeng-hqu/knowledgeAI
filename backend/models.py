from pydantic import BaseModel
from typing import Optional, List


class DocumentCreate(BaseModel):
    title: str
    source_path: str  # 本地路径 或 "paste" 或 "web"
    content: Optional[str] = None  # 粘贴文字或网页内容直接传入


class DocumentOut(BaseModel):
    id: str
    title: str
    source_path: str
    file_hash: Optional[str]
    tags: List[str] = []
    folders: List[str] = []


class FolderCreate(BaseModel):
    name: str
    parent_id: Optional[str] = None


class FolderOut(BaseModel):
    id: str
    name: str
    parent_id: Optional[str]
    children: List["FolderOut"] = []


FolderOut.model_rebuild()


class TagCreate(BaseModel):
    name: str


class TagOut(BaseModel):
    id: str
    name: str


class SearchRequest(BaseModel):
    query: str
    folder_id: Optional[str] = None
    top_k: int = 5


class SearchResult(BaseModel):
    doc_id: str
    doc_title: str
    chunk_content: str
    score: float
    source_path: str


class ChatMessage(BaseModel):
    role: str  # "user" or "assistant"
    content: str


class ChatRequest(BaseModel):
    message: str
    history: List[ChatMessage] = []
    folder_id: Optional[str] = None


class MetaUpdate(BaseModel):
    add_tags: List[str] = []
    remove_tags: List[str] = []
    add_folders: List[str] = []
    remove_folders: List[str] = []
