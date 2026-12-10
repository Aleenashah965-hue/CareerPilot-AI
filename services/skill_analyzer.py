"""Skill-gap analysis: compares extracted skills with a career profile and
suggests which career best fits the student's skills (TF-IDF + cosine similarity)."""
import numpy as np

from . import data_loader
from .data_loader import requirement_label, requirement_options

# transparent credit values used by the readiness score
CREDIT_FULL = 1.0      # skill clearly present
CREDIT_BASIC = 0.5     # present but only as a "basic / familiar with" mention
CREDIT_RELATED = 0.4   # a related skill is present, the required one is not
IMPORTANCE = {3: "Critical", 2: "Important", 1: "Nice to have"}


def _skill_map(user_skills):
    """user_skills: iterable of dicts/objects with name + level -> {name: level}"""
    out = {}
    for s in user_skills:
        name = s["name"] if isinstance(s, dict) else s.name
        level = (s.get("level") if isinstance(s, dict) else getattr(s, "level", "standard")) or "standard"
        out[name] = level
    return out


def analyze(user_skills, career):
    """Return list of requirement results (one dict per required skill / any-of group)."""
    have = _skill_map(user_skills)
    skills_db = data_loader.skills()
    results = []
    for req in career["required"]:
        label = requirement_label(req)
        options = requirement_options(req)
        weight = req["weight"]
        present = [o for o in options if o in have]
        category = skills_db[options[0]]["category"] if options[0] in skills_db else "Other"
        item = {"label": label, "options": options, "weight": weight, "importance": IMPORTANCE[weight],
                "category": category, "why": req.get("why", ""), "matched_by": None, "related_found": []}
        if present:
            full = [o for o in present if have[o] != "basic"]
            if full:
                item.update(status="existing", credit=CREDIT_FULL, matched_by=full[0],
                            explanation=f"Found {full[0]} in your resume.")
            else:
                item.update(status="partial", credit=CREDIT_BASIC, matched_by=present[0],
                            explanation=f"{present[0]} appears only as a basic / familiarity-level mention. "
                                        f"Strengthen it with a project to count fully.")
        else:
            related = []
            for o in options:
                for r in skills_db.get(o, {}).get("related", []):
                    if r in have and r not in related:
                        related.append(r)
            if related:
                item.update(status="partial", credit=CREDIT_RELATED, related_found=related,
                            explanation=f"{label} was not found, but you have related skill(s): "
                                        f"{', '.join(related)}. This gives partial credit only.")
            else:
                item.update(status="missing", credit=0.0,
                            explanation=f"{label} was not found in your resume and no closely related skill was detected.")
        results.append(item)
    return results


def suggest_careers(user_skills):
    """Rank all careers by cosine similarity between the student's skill vector and
    each career's weighted required-skill vector (TF-IDF weighting over careers).
    This is a similarity score, not a prediction of hiring success."""
    from sklearn.feature_extraction.text import TfidfTransformer
    from sklearn.metrics.pairwise import cosine_similarity

    have = _skill_map(user_skills)
    careers = data_loader.careers()
    vocab = sorted(data_loader.skills())
    index = {s: i for i, s in enumerate(vocab)}
    mat = np.zeros((len(careers), len(vocab)))
    for ci, c in enumerate(careers):
        for req in c["required"]:
            opts = requirement_options(req)
            for o in opts:
                mat[ci, index[o]] += req["weight"] / len(opts)
    tfidf = TfidfTransformer().fit(mat)           # idf learned from the 7 career profiles
    career_vecs = tfidf.transform(mat)
    user = np.zeros((1, len(vocab)))
    for name, level in have.items():
        if name in index:
            user[0, index[name]] = 0.5 if level == "basic" else 1.0
    user_vec = tfidf.transform(user)
    sims = cosine_similarity(user_vec, career_vecs)[0] if user.any() else np.zeros(len(careers))
    ranked = [{"career": c["name"], "icon": c["icon"], "similarity": round(float(s) * 100, 1)}
              for c, s in zip(careers, sims)]
    return sorted(ranked, key=lambda r: -r["similarity"])


def category_breakdown(items):
    """{category: [existing, partial, missing]} - pandas cross-tab used for the dashboard chart."""
    import pandas as pd
    if not items:
        return {}
    df = pd.DataFrame({"category": [i["category"] for i in items], "status": [i["status"] for i in items]})
    table = pd.crosstab(df["category"], df["status"]).reindex(columns=["existing", "partial", "missing"], fill_value=0)
    return {cat: [int(v) for v in row] for cat, row in table.iterrows()}
