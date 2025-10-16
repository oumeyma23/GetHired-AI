import io
import os
import tempfile
from typing import List, Optional

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse
from PIL import Image
import pytesseract

from ocr_extract import extract_pdf_text
from detectors import (
    SkillDetector,
    detect_certifications,
    detect_email,
    detect_links,
    detect_experience_periods,
)
from process_dataset import guess_lang, preferred_ocr_langs, split_sections, detect_skills_multilang

# Ensure Tesseract path is configured similarly to ocr_extract.py if needed
DEFAULT_TESSERACT_PATH = r"C:\\Program Files\\Tesseract-OCR\\tesseract.exe"
if os.path.exists(DEFAULT_TESSERACT_PATH):
    pytesseract.pytesseract.tesseract_cmd = DEFAULT_TESSERACT_PATH

# OCR languages for single-image fallback (include main languages at once)
IMAGE_OCR_LANGS = "eng+fra+chi_sim+chi_tra"

app = FastAPI(title="Resume OCR & Extraction API")


def _ocr_image_bytes(data: bytes) -> str:
    try:
        img = Image.open(io.BytesIO(data)).convert("RGB")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Image decode error: {e}")
    return pytesseract.image_to_string(img, lang=IMAGE_OCR_LANGS)


def _is_cert_like(line: str) -> bool:
    """Heuristic to keep only likely certification/degree lines."""
    if not line:
        return False
    s = line.strip()
    low = s.lower()
    # Drop date-only lines like 01/2023, 2023-05, or just year
    import re
    if re.fullmatch(r"\d{1,2}[\-/]\d{2,4}", s) or re.fullmatch(r"\d{4}", s) or re.fullmatch(r"\d{4}[\-/]\d{1,2}", s):
        return False
    # Exclude common non-cert headings/sections
    if any(k in low for k in ["hobbies", "hobies", "interests", "honors", "awards", "activities", "about me", "objective"]):
        return False
    # Must contain at least one certification/degree indicator or match our regex detector
    keywords = [
        "cert", "certificate", "certification", "certifié", "certifie", "certificat",
        "diplome", "diplôme", "degree", "bachelor", "licence", "master", "phd", "doctorat",
        "aws", "azure", "gcp", "google cloud", "microsoft", "cisco", "oracle", "scrum", "itil", "pmi", "pmp",
        "ccna", "ccnp", "ccie", "psm", "pspo", "csm",
        # Online courses and MOOCs
        "course", "coursera", "udemy", "edx", "udacity", "pluralsight", "linkedin learning",
        "specialization", "nanodegree", "bootcamp", "training", "formation",
        "university", "université", "college", "institute", "school", "academy",
        "stanford", "mit", "harvard", "berkeley", "coursera", "andrew ng",
        # Specific ML/AI courses that are commonly listed
        "machine learning", "deep learning", "data science", "mlops", "ml ops",
        "artificial intelligence", "neural network", "tensorflow", "pytorch",
    ]
    # Handle OCR split like "certi cation" / "dipl ôme"
    spaced_cert = re.search(r"c\s*e\s*r\s*t\s*i\s*f\s*i\s*c\s*a\s*t\s*i\s*o\s*n", low)
    spaced_diploma = re.search(r"d\s*i\s*p\s*l\s*[oô]\s*m\s*e", low)
    if any(k in low for k in keywords) or spaced_cert or spaced_diploma:
        return True
    # Try regex-based detection on the line (AZ-104, etc.)
    return bool(detect_certifications(s))


def _guess_name(text: str, lang: str) -> Optional[str]:
    """Heuristic name extraction using spaCy PERSON if en/fr, else None."""
    try:
        from spacy import load
    except Exception:
        return None
    model = "fr_core_news_md" if lang == "fr" else "en_core_web_md"
    try:
        nlp = load(model)
    except Exception:
        return None
    # Focus on the beginning of the document
    head = text[:1500]
    doc = nlp(head)
    people = [ent.text.strip() for ent in doc.ents if ent.label_ == "PERSON"]
    # Return the most frequent or first
    return people[0] if people else None


def _extract_from_pdf_bytes(data: bytes) -> str:
    """Persist PDF to disk, then extract using path.

    On Windows, NamedTemporaryFile(delete=True) can lock the file and prevent
    other libraries from opening it. Use delete=False, close, then remove after.
    """
    tmp_path = None
    try:
        tmp = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
        tmp_path = tmp.name
        tmp.write(data)
        tmp.flush()
        tmp.close()

        text = extract_pdf_text(tmp_path, preferred_langs=["eng", "fra"])  # initial
        lang = guess_lang(text)
        if lang in {"fr", "zh"} and len(text) < 500:
            text = extract_pdf_text(tmp_path, preferred_langs=preferred_ocr_langs(lang))
        return text
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass





@app.post("/extract")
async def extract(file: UploadFile = File(...)):
    if not file:
        raise HTTPException(status_code=400, detail="Aucun fichier fourni")

    filename = (file.filename or "").lower()
    content = await file.read()

    # Decide by extension/MIME
    if filename.endswith(".pdf") or (file.content_type and file.content_type == "application/pdf"):
        raw_text = _extract_from_pdf_bytes(content)
    else:
        # Assume it's an image (png/jpg/jpeg/webp/tiff)
        try:
            raw_text = _ocr_image_bytes(content)
        except HTTPException as e:
            raise e
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Unsupported file type or decode error: {e}")

    lang = guess_lang(raw_text)
    sections = split_sections(raw_text)

    # Base fields (phones removed per requirements)
    emails = detect_email(raw_text)
    links = detect_links(raw_text)
    certs = detect_certifications(raw_text)
    periods = detect_experience_periods(raw_text)

    # Skills: prioritize Skills section for precision, fallback to full text
    skills_section = sections.get("skills")
    
    if skills_section and len(skills_section.strip()) > 50:
        # If we have a good Skills section, use it primarily (more precise)
        skills = detect_skills_multilang(skills_section, domain="all", lang=lang)
        
        # Only scan full text for highly specific technical terms not yet found
        if len(skills) < 5:
            # Supplement with very confident matches from full text
            skills_from_full = detect_skills_multilang(raw_text, domain="all", lang=lang)
            skills = sorted(set(skills).union(set(skills_from_full)), key=str.lower)
    else:
        # No clear Skills section, scan full text but be conservative
        skills = detect_skills_multilang(raw_text, domain="all", lang=lang)

    # If a Certifications section exists, harvest its lines too (improves recall)
    cert_block = sections.get("certifications")
    if cert_block:
        lines = [ln.strip(" •-\t:") for ln in cert_block.splitlines()]
        # Filter cert-like lines, but smartly skip only the heading itself
        extra = []
        for ln in lines:
            if len(ln) >= 2:
                # Skip if it's ONLY a heading word (like just "Certifications" or "Certificates")
                if ln.lower().strip() in ["certifications", "certificates", "certification", "certificate", 
                                           "diplômes", "diplomes", "diplôme", "diplome", "degrees", "degree",
                                           "formations", "formation", "训练", "证书", "認證"]:
                    continue
                if _is_cert_like(ln):
                    extra.append(ln)
        if extra:
            # merge and deduplicate while preserving existing detected certs
            merged = set(certs)
            merged.update(extra)
            certs = sorted(merged, key=str.lower)

    # Fallback: scan all lines for cert-like content if still empty or very few
    if len(certs) == 0:
        all_lines = [ln.strip() for ln in raw_text.splitlines()]
        harvested = [ln for ln in all_lines if _is_cert_like(ln) and 2 <= len(ln) <= 160]
        if harvested:
            certs = sorted(set(certs).union(harvested), key=str.lower)

    # Experiences: take section if present, split into bullet-like lines
    experiences: List[str] = []
    exp_block = sections.get("experience")
    if exp_block:
        lines = [ln.strip(" •-\t") for ln in exp_block.splitlines()]
        experiences = [ln for ln in lines if len(ln) >= 4][:20]
    else:
        # Fallback: try to extract sentences around date ranges
        experiences = periods[:10]

    # Guess name
    name = _guess_name(raw_text, lang)

    # Compose French-keyed response
    response = {
        "Nom": name,
        "Compétences": skills,
        "Certifications": certs,
        "Expériences": experiences,
        "Langue": lang,
        "Emails": emails,
        "Liens": links,
    }

    return JSONResponse(response)
