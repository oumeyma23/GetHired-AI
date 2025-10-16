import os
import re
from typing import List, Tuple, Set

import phonenumbers
import spacy
from spacy.matcher import PhraseMatcher
from rapidfuzz import fuzz

# Regex patterns
EMAIL_RE = re.compile(r"[\w\.-]+@[\w\.-]+\.[a-zA-Z]{2,}")
URL_RE = re.compile(r"\bhttps?://[^\s]+|\b(?:www\.)?[^\s]+\.(?:com|net|org|io|ai|fr|de|cn|uk|es|it|ca)\b", re.I)

# Date ranges (multi-language keywords)
DATE_RANGE_RE = re.compile(
    r"(?i)\b(\d{1,2}\s*(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)|janvier|février|fevrier|mars|avril|mai|juin|juillet|août|aout|septembre|octobre|novembre|décembre|decembre|\d{4})[\s\-/–—toau]{1,5}(present|aujourd'hui|now|\d{1,2}\s*(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)|janvier|février|fevrier|mars|avril|mai|juin|juillet|août|aout|septembre|octobre|novembre|décembre|decembre|\d{4})\b"
)

# Certification regexes
CERT_REGEXES = [
    re.compile(r"\b(AZ|DP|PL|AI|SC)-\d{2,3}\b", re.I),          # Azure/Power Platform
    re.compile(r"\bAWS\b.*\b(Solutions Architect|Developer|SysOps)\b", re.I),
    re.compile(r"\b(SAA|SAP|DOP|SOA)\b", re.I),                 # AWS short codes
    re.compile(r"\b(ITIL|PMP|PRINCE2|PSM|PSPO|CSM)\b", re.I),
    re.compile(r"\b(CCNA|CCNP|CCIE)\b", re.I),
]

# Resource loading
RES_DIR = os.path.join(os.path.dirname(__file__), "resources")


def _load_list(filepath: str) -> List[str]:
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            return [line.strip() for line in f if line.strip() and not line.startswith("#")]
    except FileNotFoundError:
        return []


def detect_email(text: str) -> List[str]:
    return sorted(set(m.group(0) for m in EMAIL_RE.finditer(text)))


def detect_links(text: str) -> List[str]:
    return sorted(set(m.group(0) for m in URL_RE.finditer(text)))


def detect_phones(text: str, regions: Tuple[str, ...] = ("FR", "US", "GB", "DE", "ES", "CN")) -> List[str]:
    found: Set[str] = set()
    for r in regions:
        for match in phonenumbers.PhoneNumberMatcher(text, r):
            found.add(phonenumbers.format_number(match.number, phonenumbers.PhoneNumberFormat.INTERNATIONAL))
    return sorted(found)


def detect_certifications(text: str) -> List[str]:
    s: Set[str] = set()
    for rx in CERT_REGEXES:
        s.update(m.group(0) for m in rx.finditer(text))
    # also match from lexicon
    certs_list = _load_list(os.path.join(RES_DIR, "certifications.txt"))
    low = text.lower()
    for c in certs_list:
        if not c:
            continue
        if c.lower() in low:
            s.add(c)
        else:
            # fuzzy contains
            if fuzz.partial_ratio(c.lower(), low) >= 95:
                s.add(c)
    return sorted(s, key=str.lower)


class SkillDetector:
    def __init__(self, lang: str = "en"):
        if lang == "fr":
            model = "fr_core_news_md"
        else:
            model = "en_core_web_md"
        try:
            self.nlp = spacy.load(model)
        except OSError:
            # model not installed; fallback to small model name, still may fail
            self.nlp = spacy.blank("fr" if lang == "fr" else "en")
        self.matcher = PhraseMatcher(self.nlp.vocab, attr="LOWER")
        skills_all = _load_list(os.path.join(RES_DIR, "skills_all.txt"))
        skills_it = _load_list(os.path.join(RES_DIR, "skills_it.txt"))
        self.all_patterns = [self.nlp.make_doc(s) for s in skills_all]
        self.it_patterns = [self.nlp.make_doc(s) for s in skills_it]
        if self.all_patterns:
            self.matcher.add("SKILL_GENERAL", self.all_patterns)
        if self.it_patterns:
            self.matcher.add("SKILL_IT", self.it_patterns)

    def detect(self, text: str) -> List[str]:
        doc = self.nlp(text)
        matches = self.matcher(doc)
        s: Set[str] = set()
        for _, start, end in matches:
            span = doc[start:end].text
            s.add(span)
        
        # Enhanced regex-based detection for programming languages and tech
        lang_rx = re.compile(r"\b(C\+\+|C#|C\b|Go|Golang|Python|Java|JavaScript|TypeScript|PHP|Ruby|Rust|Scala|Kotlin|Swift|MATLAB|R|Node\.?js|React|Angular|Vue|Django|Flask|FastAPI|Spring|Docker|Kubernetes|AWS|Azure|GCP|SQL|NoSQL|PostgreSQL|MySQL|MongoDB|Redis|Git|Linux|Windows|TensorFlow|PyTorch|Keras|OpenCV|Tkinter|PyQt|PyQT|WPF|GUI|Qt)\b", re.I)
        s.update(m.group(0) for m in lang_rx.finditer(text))
        
        # Fuzzy matching for skills from lexicon (more aggressive)
        skills_all = _load_list(os.path.join(RES_DIR, "skills_all.txt"))
        skills_it = _load_list(os.path.join(RES_DIR, "skills_it.txt"))
        all_skills_lexicon = skills_all + skills_it
        
        text_lower = text.lower()
        # Word boundaries for better matching
        text_words = set(re.findall(r'\b\w+\b', text_lower))
        
        for skill in all_skills_lexicon:
            if not skill or len(skill) < 2:
                continue
            skill_lower = skill.lower()
            
            # For very short skills (2-3 chars), require exact word boundary match to avoid false positives
            if len(skill) <= 3:
                # Only match if it's a whole word (with word boundaries)
                if re.search(r'\b' + re.escape(skill_lower) + r'\b', text_lower):
                    # Extra validation: must be uppercase in original text for acronyms, or known safe short skills
                    if skill.isupper() or skill_lower in {'c', 'r', 'go', 'c++', 'c#', 'qt', 'ai', 'ml', 'bi', 'hr', 'ui', 'ux', 'vr', 'ar', 'iot', 'api', 'sql', 'etl', 'aws', 'gcp', 'vpn', 'dns', 'ssl', 'tls', 'pki', 'jwt', 'mfa', 'seo', 'sem', 'ppc', 'crm', 'erp', 'pmp', 'vba'}:
                        s.add(skill)
            # For longer skills (4+ chars), use substring or fuzzy match
            elif len(skill) >= 4:
                # Exact substring match
                if skill_lower in text_lower:
                    s.add(skill)
                # Fuzzy match with higher threshold for precision
                elif fuzz.partial_ratio(skill_lower, text_lower) >= 95:
                    s.add(skill)
        
        # Filter out languages and overly generic terms (they're not technical skills)
        terms_to_exclude = {
            # Languages
            "english", "french", "spanish", "german", "italian", "portuguese", 
            "mandarin", "chinese", "cantonese", "japanese", "korean", "arabic", 
            "russian", "dutch", "swedish", "norwegian", "danish", "polish", 
            "turkish", "hindi", "urdu", "bengali", "vietnamese", "thai",
            "anglais", "français", "espagnol", "allemand", "italien", "portugais",
            "chinois", "japonais", "coréen", "arabe", "russe", "vietnamien",
            "bilingual", "trilingual", "multilingual", "bilingue", "trilingue", "multilingue",
            # Generic/ambiguous terms that are too common and not technical skills
            "ad", "ant", "gin", "lit", "nat", "ia", "medical", "project", "test",
            "date", "time", "file", "data", "text", "code", "server", "client",
            "user", "admin", "manager", "developer", "engineer", "analyst"
        }
        
        # normalize basic variants
        normalized = set()
        for item in s:
            low = item.lower().strip()
            
            # Skip excluded terms (languages and generic words)
            if low in terms_to_exclude:
                continue
            
            # Normalize common variations
            if low in {"node.js", "nodejs", "node"}:
                low = "nodejs"
            elif low in {"js", "javascript"}:
                low = "javascript"
            elif low in {"k8s", "kubernetes"}:
                low = "kubernetes"
            elif low in {"postgres", "postgresql"}:
                low = "postgresql"
            elif low in {"react.js", "reactjs"}:
                low = "react"
            elif low in {"vue.js", "vuejs"}:
                low = "vue"
            
            normalized.add(low)
        return sorted(normalized)


def detect_experience_periods(text: str) -> List[str]:
    return [m.group(0) for m in DATE_RANGE_RE.finditer(text)]
