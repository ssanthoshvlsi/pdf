import os
import sys
import shutil
from pathlib import Path

APP_NAME = "LocalPDF-QA"
DB_DIR = Path.home() / ".local_pdf_qa" / "chroma_db"
DB_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_LLM_MODEL = "qwen2.5:7b"
DEFAULT_EMBED_MODEL = "nomic-embed-text"

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200
TOP_K_RESULTS = 5


def configure_tesseract() -> bool:
    """Locate Tesseract binary across Windows, Linux, or bundled PyInstaller paths."""
    import pytesseract

    # 1. Check system PATH first
    sys_tess = shutil.which("tesseract")
    if sys_tess:
        pytesseract.pytesseract.tesseract_cmd = sys_tess
        return True

    # 2. Check common Windows installation paths
    if sys.platform == "win32":
        common_paths = [
            r"C:\Program Files\Tesseract-OCR\tesseract.exe",
            r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
        ]
        for path in common_paths:
            if os.path.exists(path):
                pytesseract.pytesseract.tesseract_cmd = path
                return True

    return False
