import hashlib
from pathlib import Path
from typing import Callable, List, Dict, Any

import fitz  # PyMuPDF
import pytesseract
from PIL import Image

from config import CHUNK_SIZE, CHUNK_OVERLAP, configure_tesseract


def compute_file_hash(file_path: Path) -> str:
    hasher = hashlib.sha256()
    with open(file_path, "rb") as f:
        for block in iter(lambda: f.read(65536), b""):
            hasher.update(block)
    return hasher.hexdigest()[:16]


def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> List[str]:
    text = " ".join(text.split())  # Normalize whitespace
    if not text:
        return []
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start += chunk_size - overlap
    return chunks


def extract_pdf_chunks(
    pdf_path: Path,
    ocr_available: bool,
    status_callback: Callable[[str], None] | None = None,
) -> List[Dict[str, Any]]:
    """
    Extracts text page-by-page. If a page has fewer than 40 characters of native text,
    it renders the page at 250 DPI and runs Tesseract OCR.
    """
    doc = fitz.open(pdf_path)
    file_hash = compute_file_hash(pdf_path)
    records: List[Dict[str, Any]] = []

    for page_idx in range(len(doc)):
        page_num = page_idx + 1
        page = doc[page_idx]
        text = page.get_text("text").strip()

        # Fallback to OCR if page appears scanned/image-only
        if len(text) < 40:
            if ocr_available:
                if status_callback:
                    status_callback(f"OCR scanning {pdf_path.name} (p. {page_num}/{len(doc)})...")
                pix = page.get_pixmap(dpi=250)
                img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                text = pytesseract.image_to_string(img).strip()
            else:
                if status_callback:
                    status_callback(f"Skipped scanned page {page_num} in {pdf_path.name} (Tesseract not found)")

        page_chunks = chunk_text(text)
        for chunk_idx, chunk in enumerate(page_chunks):
            chunk_id = f"{file_hash}_p{page_num}_c{chunk_idx}"
            records.append(
                {
                    "id": chunk_id,
                    "text": chunk,
                    "metadata": {
                        "source": pdf_path.name,
                        "filepath": str(pdf_path),
                        "page": page_num,
                    },
                }
            )

    doc.close()
    return records


def scan_folder_for_pdfs(folder_path: str) -> List[Path]:
    root = Path(folder_path)
    return sorted(root.rglob("*.pdf"))
