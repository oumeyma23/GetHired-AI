import json
import os
from typing import Dict, Iterable, List, Optional

from langdetect import detect, DetectorFactory
from rapidfuzz import fuzz

from ocr_extract import extract_pdf_text
from detectors import (
    SkillDetector,
    detect_certifications,
    detect_email,
    detect_links,
    detect_phones,
    detect_experience_periods,
)

# Make langdetect deterministic
DetectorFactory.seed = 0

DATA_ROOT = r"c:\\Users\\MSI\\resumes-raw-pdf"
ALL_DIR = os.path.join(DATA_ROOT, "all-domains")
IT_DIR = os.path.join(DATA_ROOT, "it-domain")
OUT_JSONL = os.path.join(DATA_ROOT, "extracted.jsonl")
RES_DIR = os.path.join(DATA_ROOT, "resources")


def _read_list(path: str) -> List[str]:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return [x.strip() for x in f if x.strip() and not x.startswith("#")]
    except FileNotFoundError:
        return []


def guess_lang(text: str) -> str:
    try:
        code = detect(text)
    except Exception:
        return "en"
    # map variants to canonical
    if code.startswith("fr"):
        return "fr"
    if code.startswith("zh") or code in {"cn", "zh-cn", "zh-tw"}:
        return "zh"
    return "en"


def preferred_ocr_langs(lang: str) -> List[str]:
    if lang == "fr":
        return ["fra", "eng"]
    if lang == "zh":
        return ["chi_sim", "chi_tra", "eng"]
    return ["eng", "fra"]


def detect_skills_multilang(text: str, domain: str, lang: str) -> List[str]:
    """Detect skills using spaCy when supported (en/fr), otherwise fallback to lexicon fuzzy matching.
    domain: "all" or "it"
    """
    skills: List[str] = []
    if lang in {"en", "fr"}:
        sd = SkillDetector(lang=lang)
        skills = sd.detect(text)
    else:
        # Fallback: lexicon scan with fuzzy contains
        all_list = _read_list(os.path.join(RES_DIR, "skills_all.txt"))
        it_list = _read_list(os.path.join(RES_DIR, "skills_it.txt"))
        cand = []
        if domain == "it":
            cand = it_list + all_list
        else:
            cand = all_list + it_list
        low = text.lower()
        found = set()
        for s in cand:
            if not s:
                continue
            s_low = s.lower()
            if s_low in low or fuzz.partial_ratio(s_low, low) >= 96:
                found.add(s)
        skills = sorted(found, key=str.lower)
    # Domain filter: for 'all' de-emphasize hardcore IT unless explicitly present
    if domain == "all":
        return skills
    return skills


def split_sections(text: str) -> Dict[str, str]:
    """
    Very simple section splitter by headings in EN/FR/ZH.
    Returns a dict mapping section_name -> content.
    """
    import re

    headings = [
        ("skills", r"(?im)^(skills?|compétences?|competences?|技能)\b"),
        # Certifications and diplomas/degree variants in EN/FR/ZH
        ("certifications", r"(?im)^(certifications?|certificats?|dipl[oô]mes?|degrees?|认证|證書|证书)\b"),
        # Experience variants: Work Experience, Professional Experience, Expériences professionnelles, etc.
        ("experience", r"(?im)^(work\s+experience|professional\s+experience|experience|expérience|expériences\s+professionnelles|experiences?\s+professionnelles|工作经验|工作经历|经历)\b"),
        ("education", r"(?im)^(education|formation|教育)\b"),
        ("projects", r"(?im)^(projects?|projets?|项目)\b"),
        ("languages", r"(?im)^(languages?|langues?|语言)\b"),
    ]

    # Find indices of headings
    matches = []
    for name, pattern in headings:
        for m in re.finditer(pattern, text):
            matches.append((m.start(), name))
    matches.sort()

    sections: Dict[str, str] = {}
    if not matches:
        sections["full"] = text
        return sections

    for i, (start, name) in enumerate(matches):
        end = matches[i + 1][0] if i + 1 < len(matches) else len(text)
        sections[name] = text[start:end].strip()
    return sections


def build_record(path: str, domain: str) -> Optional[dict]:
    try:
        # First pass: OCR langs based on quick language guess from PDF text (may be empty)
        raw_text = extract_pdf_text(path, preferred_langs=["eng", "fra"])  # initial safe default
        lang = guess_lang(raw_text)
        # Re-extract with better OCR hints if non-EN/FR or low quality
        if lang in {"fr", "zh"} and len(raw_text) < 500:
            raw_text = extract_pdf_text(path, preferred_langs=preferred_ocr_langs(lang))
            lang = guess_lang(raw_text)

        sections = split_sections(raw_text)

        # Base fields
        emails = detect_email(raw_text)
        phones = detect_phones(raw_text)
        links = detect_links(raw_text)
        certs = detect_certifications(raw_text)
        periods = detect_experience_periods(raw_text)

        # Skills: prefer section if present
        section_text = sections.get("skills") or raw_text
        skills = detect_skills_multilang(section_text, domain=domain, lang=lang)

        rec = {
            "file": path,
            "domain": domain,
            "lang": lang,
            "email": emails,
            "phone": phones,
            "links": links,
            "skills": skills,
            "certifications": certs,
            "experience_periods": periods,
            "raw_text": raw_text,
        }
        return rec
    except Exception as e:
        return {
            "file": path,
            "domain": domain,
            "error": str(e),
        }


def iter_pdfs(folder: str) -> Iterable[str]:
    for name in os.listdir(folder):
        if name.lower().endswith(".pdf"):
            yield os.path.join(folder, name)


def main():
    with open(OUT_JSONL, "w", encoding="utf-8") as out:
        # all-domains
        for pdf in iter_pdfs(ALL_DIR):
            rec = build_record(pdf, domain="all")
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
        # it-domain
        for pdf in iter_pdfs(IT_DIR):
            rec = build_record(pdf, domain="it")
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"Wrote results to {OUT_JSONL}")


if __name__ == "__main__":
    main()
