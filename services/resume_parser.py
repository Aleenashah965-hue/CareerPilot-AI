"""Resume text extraction (PDF via PyMuPDF, DOCX via python-docx) and
rule-based extraction of contact details and resume sections.

Nothing is invented: every returned value is taken from the resume text,
and missing items are returned as None / empty lists.
"""
import re

MIN_TEXT_CHARS = 40  # below this a PDF is treated as scanned / empty


class ResumeParseError(Exception):
    """Raised with a message that is safe to show to the user."""


def _check_signature(path, ext):
    with open(path, "rb") as fh:
        head = fh.read(8)
    if ext == "pdf" and not head.startswith(b"%PDF"):
        raise ResumeParseError("This file is not a valid PDF (wrong file signature).")
    if ext == "docx" and not head.startswith(b"PK"):
        raise ResumeParseError("This file is not a valid DOCX document (wrong file signature).")


def _extract_pdf(path):
    try:
        import fitz  # PyMuPDF
    except ImportError:  # only used when PyMuPDF is not installed
        fitz = None
    try:
        if fitz is not None:
            with fitz.open(path) as doc:
                return "\n".join(page.get_text("text") for page in doc)
        from pypdf import PdfReader  # optional fallback, not in requirements.txt
        return "\n".join((p.extract_text() or "") for p in PdfReader(path).pages)
    except ImportError:
        raise ResumeParseError("No PDF library is installed. Run: pip install PyMuPDF")
    except Exception as exc:  # corrupted / encrypted file
        raise ResumeParseError(f"Could not read this PDF (it may be corrupted or password protected): {exc}")


def _extract_docx(path):
    try:
        import docx
        document = docx.Document(path)
    except Exception as exc:
        raise ResumeParseError(f"Could not read this DOCX file (it may be corrupted): {exc}")
    parts = [p.text for p in document.paragraphs]
    for table in document.tables:  # many resumes keep skills inside tables
        for row in table.rows:
            for cell in row.cells:
                parts.append(cell.text)
    return "\n".join(parts)


def extract_text(path, ext):
    """Return cleaned text of the resume or raise ResumeParseError."""
    ext = ext.lower().lstrip(".")
    if ext not in ("pdf", "docx"):
        raise ResumeParseError("Only PDF and DOCX resumes are supported.")
    _check_signature(path, ext)
    raw = _extract_pdf(path) if ext == "pdf" else _extract_docx(path)
    text = clean_text(raw)
    if len(text) < MIN_TEXT_CHARS:
        if ext == "pdf":
            raise ResumeParseError(
                "No readable text was found in this PDF. It is probably a scanned image. "
                "OCR is not implemented in this version, so please upload a text-based PDF or a DOCX file.")
        raise ResumeParseError("This document appears to be empty or has too little text to analyse.")
    return text


def clean_text(raw):
    text = raw.replace("\r", "\n").replace("\x00", " ").replace("\u2022", "- ").replace("\uf0b7", "- ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


# ---------------------------------------------------------------- structure
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?<!\d)(\+?\d[\d\s().-]{8,16}\d)(?!\d)")

SECTION_HEADINGS = {
    "education": ["education", "academic background", "academic qualification", "academic qualifications", "qualifications"],
    "skills": ["skills", "technical skills", "key skills", "core competencies", "skills & tools", "skills and tools", "technologies"],
    "projects": ["projects", "academic projects", "personal projects", "project experience", "final year project"],
    "certifications": ["certifications", "certificates", "courses", "licenses", "training", "courses and certifications"],
    "experience": ["experience", "work experience", "professional experience", "internships", "internship", "employment history", "work history"],
    "summary": ["summary", "profile", "objective", "career objective", "about me", "professional summary"],
}
_HEADING_LOOKUP = {h: key for key, hs in SECTION_HEADINGS.items() for h in hs}


def _heading_key(line):
    cleaned = re.sub(r"[^a-z& ]", "", line.lower()).strip()
    if 0 < len(line.strip()) <= 40 and cleaned in _HEADING_LOOKUP:
        return _HEADING_LOOKUP[cleaned]
    return None


def split_sections(text):
    """Split text into {section_name: text}. Lines before the first heading go to 'header'."""
    sections = {"header": []}
    current = "header"
    for line in text.split("\n"):
        key = _heading_key(line)
        if key:
            current = key
            sections.setdefault(current, [])
            continue
        sections.setdefault(current, []).append(line)
    return {k: "\n".join(v).strip() for k, v in sections.items() if "\n".join(v).strip()}


def _guess_name(header_text, nlp=None):
    """First plausible 'Firstname Lastname' line; spaCy PERSON entity is used if available."""
    for line in header_text.split("\n")[:6]:
        line = line.strip()
        if EMAIL_RE.search(line) or any(ch.isdigit() for ch in line) or not line:
            continue
        words = line.replace(",", " ").split()
        if 2 <= len(words) <= 4 and all(w.replace(".", "").replace("-", "").replace("'", "").isalpha() for w in words):
            return line.title() if line.isupper() else line
    if nlp is not None:
        try:
            for ent in nlp(header_text[:300]).ents:
                if ent.label_ == "PERSON":
                    return ent.text.strip()
        except Exception:
            pass
    return None


def _bullets(section_text, limit=12):
    items = []
    for line in section_text.split("\n"):
        line = line.strip(" -*\u2022\t")
        if len(line) > 2:
            items.append(line)
    return items[:limit]


def extract_info(text, nlp=None):
    """Return structured information found in the resume text."""
    sections = split_sections(text)
    email = EMAIL_RE.search(text)
    phone = None
    for m in PHONE_RE.finditer(text[:1500]):
        digits = re.sub(r"\D", "", m.group(1))
        if 10 <= len(digits) <= 14:
            phone = m.group(1).strip()
            break
    return {
        "name": _guess_name(sections.get("header", text[:300]), nlp),
        "email": email.group(0) if email else None,
        "phone": phone,
        "education": _bullets(sections.get("education", "")),
        "projects": _bullets(sections.get("projects", "")),
        "certifications": _bullets(sections.get("certifications", "")),
        "experience": _bullets(sections.get("experience", "")),
        "sections_found": [k for k in sections if k != "header"],
    }
