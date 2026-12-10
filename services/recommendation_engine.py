"""Learning recommendations for missing / partial skills (priority ordered)."""
from . import data_loader

PRIORITY = {3: "High", 2: "Medium", 1: "Low"}


def _skill_to_learn(item):
    """For any-of groups choose the option the student is closest to, else the first."""
    if item["matched_by"]:
        return item["matched_by"]
    skills_db = data_loader.skills()
    for opt in item["options"]:
        if set(skills_db.get(opt, {}).get("related", [])) & set(item["related_found"]):
            return opt
    return item["options"][0]


def build(analysis, resources=None):
    """analysis: output of skill_analyzer.analyze. Returns recommendations sorted by priority."""
    res_db = resources if resources is not None else data_loader.resources()
    recs = []
    for item in analysis:
        if item["status"] == "existing":
            continue
        skill = _skill_to_learn(item)
        info = res_db.get(skill)
        rec = {
            "skill": skill, "requirement": item["label"], "status": item["status"],
            "priority": PRIORITY[item["weight"]], "weight": item["weight"],
            "why": item["why"] or f"{skill} is required for this career.",
            "category": item["category"],
        }
        if info:
            rec.update(topic=info["topic"], difficulty=info["difficulty"], hours=info["hours"],
                       resources=info["resources"])
        else:  # never invent links
            rec.update(topic=f"{skill} fundamentals", difficulty="Intermediate", hours=15, resources=[])
        if item["status"] == "partial":
            rec["hours"] = max(4, round(rec["hours"] * 0.5))
            rec["why"] += " You already have partial knowledge, so only strengthening is estimated."
        recs.append(rec)
    recs.sort(key=lambda r: (-r["weight"], r["status"] != "missing", r["skill"]))
    return recs
