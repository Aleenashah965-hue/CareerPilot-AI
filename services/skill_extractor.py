"""Skill extraction from resume text.

Techniques actually implemented (no trained model is claimed):
  1. Text normalisation (lower-casing, whitespace and punctuation clean-up).
  2. Dictionary/phrase matching against a structured skill database
     (data/skills.json) with alias normalisation, so "sklearn", "scikit learn"
     and "Scikit-learn" all become one canonical skill (duplicates removed).
  3. Boundary-aware regular expressions so "Java" is not found inside
     "JavaScript" and "R" style false positives are avoided; very short or
     ambiguous aliases (ML, AI, JS ...) must appear in upper case.
  4. Context rules: section awareness (Skills / Projects / Experience /
     Certifications), mention counting and "basic / beginner" qualifiers.
  5. Optional spaCy sentence segmentation to pick the evidence sentence.
     If spaCy or its model is not installed the code falls back to a regex
     sentence splitter, so the extractor always works.
The 'confidence' value is a transparent heuristic, not a probability.
"""
import re
from functools import lru_cache

from . import data_loader
from .resume_parser import split_sections

# aliases that are common English words -> only accepted in the exact upper-case form
CASE_SENSITIVE_ALIASES = {"rest", "py", "tf", "ann", "dl", "ml", "ai", "js", "cnn", "rnn", "iac", "dns", "eda",
                          "drf", "oop", "dsa", "ids/ips", "pki", "ccna", "ceh", "siem", "gcp", "aws", "tcp ip"}
BASIC_MARKERS = re.compile(
    r"(basic|basics|beginner|beginner-level|introductory|introduction to|fundamentals of|familiar with|"
    r"familiarity with|exposure to|elementary|learning|currently learning|limited)\W{0,3}(?:\w+\W{1,3}){0,2}$", re.I)

_nlp_cache = {}


def get_nlp():
    """Return a spaCy pipeline if spaCy is installed, else None."""
    if "nlp" in _nlp_cache:
        return _nlp_cache["nlp"]
    nlp = None
    try:
        import spacy
        try:
            nlp = spacy.load("en_core_web_sm")
        except Exception:
            nlp = spacy.blank("en")
            nlp.add_pipe("sentencizer")
    except Exception:
        nlp = None
    _nlp_cache["nlp"] = nlp
    return nlp


def normalise_text(text):
    text = text.replace("\u2019", "'").replace("\u2013", "-").replace("\u2014", "-")
    text = re.sub(r"[\u200b\ufeff]", "", text)
    return re.sub(r"[ \t]+", " ", text)


@lru_cache(maxsize=1)
def _compiled():
    """[(canonical_name, alias, compiled_regex)] longest aliases first."""
    out = []
    for name, info in data_loader.skills().items():
        aliases = set(a.lower() for a in info["aliases"]) | {name.lower()}
        for alias in aliases:
            esc = re.escape(alias).replace(r"\ ", r"[\s\-]+")
            if len(alias) >= 5 and alias[-1].isalpha():
                esc += r"(?:s|es)?"
            pattern = r"(?<![A-Za-z0-9+#.])" + esc + r"(?![A-Za-z0-9+#])(?!\.[A-Za-z])"
            case_sensitive = alias in CASE_SENSITIVE_ALIASES or (len(alias) <= 3 and alias.isalpha())
            if case_sensitive:
                # accept the upper-case spelling only (e.g. ML, AI, JS, AWS) or canonical casing (Git, CSS)
                forms = {alias.upper(), alias.title(), name} if alias != name.lower() else {name, alias.upper()}
                pattern = r"(?<![A-Za-z0-9+#.])(?:" + "|".join(re.escape(f) for f in sorted(forms)) + r")(?![A-Za-z0-9+#])"
                rx = re.compile(pattern)
            else:
                rx = re.compile(pattern, re.I)
            out.append((name, alias, rx))
    out.sort(key=lambda t: -len(t[1]))
    return out


def _sentence_around(text, start, end, nlp=None):
    if nlp is not None:
        try:
            doc = nlp(text[max(0, start - 200): end + 200])
            offset = max(0, start - 200)
            for sent in doc.sents:
                if sent.start_char + offset <= start < sent.end_char + offset:
                    return sent.text.strip()[:220]
        except Exception:
            pass
    left = max(text.rfind("\n", 0, start), text.rfind(". ", 0, start))
    right_candidates = [i for i in (text.find("\n", end), text.find(". ", end)) if i != -1]
    right = min(right_candidates) if right_candidates else len(text)
    return text[left + 1: right + 1].strip(" -*\u2022\t")[:220]


def extract_skills(text, use_spacy=True):
    """Return a list of dicts sorted by category then name.

    {name, category, mentions, level ('basic'|'standard'), confidence, sources, evidence}
    """
    text = normalise_text(text)
    sections = split_sections(text)
    section_spans = []  # (section, start, end) so each match can be attributed to a section
    # locate each section's text inside the full text for source attribution
    for sec, body in sections.items():
        idx = text.find(body[:60]) if body else -1
        if idx != -1:
            section_spans.append((sec, idx, idx + len(body)))

    def section_at(i):
        for sec, s, e in section_spans:
            if s <= i < e:
                return sec
        return "body"

    nlp = get_nlp() if use_spacy else None
    found = {}
    taken = []  # character ranges already claimed by a longer alias
    for name, alias, rx in _compiled():
        for m in rx.finditer(text):
            if any(s <= m.start() < e or s < m.end() <= e for s, e in taken):
                continue
            taken.append((m.start(), m.end()))
            rec = found.setdefault(name, {"mentions": 0, "sources": set(), "basic": 0, "evidence": None})
            rec["mentions"] += 1
            rec["sources"].add(section_at(m.start()))
            # only look inside the current list item: stop at , ; | newline
            before = re.split(r"[,;|\n/]", text[max(0, m.start() - 35): m.start()])[-1]
            if BASIC_MARKERS.search(before):
                rec["basic"] += 1
            if rec["evidence"] is None:
                rec["evidence"] = _sentence_around(text, m.start(), m.end(), nlp)

    skills_db = data_loader.skills()
    results = []
    for name, rec in found.items():
        sources = rec["sources"]
        conf = 0.55
        if "skills" in sources:
            conf += 0.25
        if sources & {"projects", "experience", "certifications"}:
            conf += 0.15
        if rec["mentions"] >= 2:
            conf += 0.05
        # basic if every mention is qualified ("basic", "familiar with" ...), or if one mention is
        # qualified and nothing in projects / experience / certifications shows the skill being used
        used = bool(sources & {"projects", "experience", "certifications"})
        level = "basic" if (rec["basic"] == rec["mentions"] or (rec["basic"] > 0 and not used)) else "standard"
        results.append({
            "name": name, "category": skills_db[name]["category"], "mentions": rec["mentions"],
            "level": level, "confidence": round(min(conf, 1.0), 2),
            "sources": sorted(sources), "evidence": rec["evidence"] or "",
        })
    results.sort(key=lambda r: (r["category"], r["name"]))
    return results


def normalise_skill_name(raw):
    """Map user-typed text to a canonical skill name (None if unknown)."""
    raw = raw.strip()
    if not raw:
        return None
    for name in data_loader.skills():
        if name.lower() == raw.lower():
            return name
    for name, info in data_loader.skills().items():
        if raw.lower() in (a.lower() for a in info["aliases"]):
            return name
    return None
