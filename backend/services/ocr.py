from pathlib import Path
import pytesseract
from PIL import Image


def extract_text_from_image(image_path: str) -> str:
    try:
        path = Path(image_path)
        if not path.exists():
            return ""
        image = Image.open(path)
        text = pytesseract.image_to_string(image, lang="chi_sim+eng")
        return text.strip()
    except Exception:
        return ""
