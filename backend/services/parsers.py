# backend/services/parsers.py
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger("knowledgeai.parsers")


def parse_file(file_path: str, llm_service=None) -> str:
    path = Path(file_path)
    if not path.exists():
        return ""
    suffix = path.suffix.lower()
    logger.info("解析文件: %s (格式: %s)", path.name, suffix)
    try:
        if suffix in (".txt", ".md"):
            return path.read_text(encoding="utf-8", errors="ignore")
        elif suffix == ".pdf":
            return _parse_pdf(path)
        elif suffix == ".docx":
            return _parse_docx(path)
        elif suffix == ".doc":
            return _parse_doc(path)
        elif suffix in (".xlsx", ".xls"):
            return _parse_excel(path)
        elif suffix == ".csv":
            return _parse_csv(path)
        elif suffix in (".html", ".htm"):
            return _parse_html(path)
        elif suffix in (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff"):
            return _parse_image(path, llm_service)
        else:
            logger.warning("不支持的文件格式: %s", suffix)
            return ""
    except Exception as e:
        logger.error("解析文件失败: %s 错误: %s", path.name, e)
        return ""


def _parse_pdf(path: Path) -> str:
    import pdfplumber
    texts = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                texts.append(text)
    return "\n".join(texts)


def _parse_docx(path: Path) -> str:
    from docx import Document
    doc = Document(path)
    return "\n".join(p.text for p in doc.paragraphs if p.text.strip())


def _parse_doc(path: Path) -> str:
    try:
        import subprocess
        result = subprocess.run(
            ["antiword", str(path)],
            capture_output=True, text=True, timeout=30
        )
        if result.returncode == 0:
            return result.stdout
        return ""
    except Exception:
        return ""


def _parse_excel(path: Path) -> str:
    import pandas as pd
    dfs = pd.read_excel(path, sheet_name=None)
    parts = []
    for sheet_name, df in dfs.items():
        parts.append(f"[Sheet: {sheet_name}]\n{df.to_string(index=False)}")
    return "\n\n".join(parts)


def _parse_csv(path: Path) -> str:
    import pandas as pd
    df = pd.read_csv(path, encoding="utf-8", encoding_errors="ignore")
    return df.to_string(index=False)


def _parse_html(path: Path) -> str:
    from bs4 import BeautifulSoup
    html = path.read_text(encoding="utf-8", errors="ignore")
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()
    return soup.get_text(separator="\n", strip=True)


def _parse_image(path: Path, llm_service=None) -> str:
    if llm_service and llm_service.check_vision_support():
        logger.info("使用视觉模型解析图片: %s", path.name)
        import base64
        try:
            data = path.read_bytes()
            b64 = base64.b64encode(data).decode()
            ext = path.suffix.lstrip(".")
            response = llm_service.client.chat.completions.create(
                model=llm_service._get_model(),
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "提取图片中所有文字内容，只返回文字，不要其他说明"},
                        {"type": "image_url", "image_url": {
                            "url": f"data:image/{ext};base64,{b64}"
                        }},
                    ]
                }],
                max_tokens=2000,
                timeout=llm_service.settings.vision_timeout,
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.warning("视觉模型解析失败，回退到 OCR: %s", e)
    logger.info("使用 OCR 解析图片: %s", path.name)
    from backend.services.ocr import extract_text_from_image
    return extract_text_from_image(str(path))
