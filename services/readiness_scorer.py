"""Transparent weighted career-readiness score.

    base  = sum(weight_i * credit_i) / sum(weight_i) * 100
    bonus = up to +5 points when required skills are backed by project /
            experience / certification evidence in the resume
    score = min(100, base + bonus)

credit: 1.0 skill found, 0.5 basic-level mention, 0.4 related skill only, 0 missing.
This is an ESTIMATE against the configured career profile, not a guarantee of employment.
"""
MAX_EVIDENCE_BONUS = 5.0
CATEGORIES = [(80, "Career Ready"), (60, "Intermediate"), (40, "Developing"), (0, "Beginner")]
DISCLAIMER = ("This is an estimated readiness score based on the configured career profile and the skills "
              "found in your resume. It is not a guarantee of employment.")


def category_for(score):
    for threshold, label in CATEGORIES:
        if score >= threshold:
            return label
    return "Beginner"


def evidence_names(extracted):
    """Names of skills that appear in projects / experience / certifications."""
    out = set()
    for s in extracted:
        sources = s.get("sources") if isinstance(s, dict) else getattr(s, "sources", [])
        if set(sources or []) & {"projects", "experience", "certifications"}:
            out.add(s["name"] if isinstance(s, dict) else s.name)
    return out


def compute(analysis, evidence=()):
    total_weight = sum(i["weight"] for i in analysis)
    earned = sum(i["weight"] * i["credit"] for i in analysis)
    base = (earned / total_weight * 100) if total_weight else 0.0
    backed = sum(1 for i in analysis if i["status"] == "existing" and i["matched_by"] in set(evidence))
    bonus = MAX_EVIDENCE_BONUS * backed / len(analysis) if analysis else 0.0
    if base == 0:
        bonus = 0.0
    score = round(min(100.0, base + bonus), 1)
    return {
        "score": score, "base_score": round(base, 1), "evidence_bonus": round(bonus, 1),
        "category": category_for(score), "earned_weight": round(earned, 2), "total_weight": total_weight,
        "existing": sum(1 for i in analysis if i["status"] == "existing"),
        "partial": sum(1 for i in analysis if i["status"] == "partial"),
        "missing": sum(1 for i in analysis if i["status"] == "missing"),
        "total": len(analysis), "disclaimer": DISCLAIMER,
        "formula": "Score = (Σ weight × credit ÷ Σ weight) × 100  (+ up to 5 evidence points)",
    }
