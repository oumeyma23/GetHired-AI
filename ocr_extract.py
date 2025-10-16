import io
import os
from typing import List

import fitz  # PyMuPDF
import pytesseract
from PIL import Image

# Configure Tesseract path for Windows if not in PATH
# Update this path if Tesseract is installed elsewhere
DEFAULT_TESSERACT_PATH = r"C:\\Program Files\\Tesseract-OCR\\tesseract.exe"
if os.path.exists(DEFAULT_TESSERACT_PATH):
    pytesseract.pytesseract.tesseract_cmd = DEFAULT_TESSERACT_PATH

SUPPORTED_TESS_LANGS = ["eng", "fra", "chi_sim", "chi_tra"]


def _page_text_is_sparse(text: str, min_alpha_ratio: float = 0.15) -> bool:
    if not text:
        return True
    alnum = sum(ch.isalnum() for ch in text)
    return (alnum / max(1, len(text))) < min_alpha_ratio


def _choose_ocr_langs(preferred: List[str]) -> str:
    # Keep only supported and unique, cap to 3 for accuracy
    langs = []
    for l in preferred:
        if l in SUPPORTED_TESS_LANGS and l not in langs:
            langs.append(l)
        if len(langs) >= 3:
            break
    if not langs:
        langs = ["eng", "fra"]
    return "+".join(langs)


def extract_pdf_text(path: str, preferred_langs: List[str] | None = None) -> str:
    """Extract text from a PDF using PyMuPDF; fallback to OCR per page when needed.

    preferred_langs: language codes to hint OCR (e.g., ["eng", "fra", "chi_sim"]).
    """
    if preferred_langs is None:
        preferred_langs = ["eng", "fra", "chi_sim"]
    ocr_lang = _choose_ocr_langs(preferred_langs)

    doc = fitz.open(path)
    out_pages: List[str] = []

    for page in doc:
        txt = page.get_text("text")
        if txt and not _page_text_is_sparse(txt):
            out_pages.append(txt)
            continue
        # OCR fallback: render page to image via PyMuPDF, then Tesseract
        try:
            pix = page.get_pixmap(dpi=300, alpha=False)
            img = Image.open(io.BytesIO(pix.tobytes("png")))
            ocr = pytesseract.image_to_string(img, lang=ocr_lang)
            out_pages.append(ocr)
        except Exception as e:
            out_pages.append("")
    return "\n".join(out_pages)
