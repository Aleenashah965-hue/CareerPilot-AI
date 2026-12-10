"""Application logic that connects the database with the NLP services.

Every function that touches user data takes `user_id` and filters on it, so one student can never
read or change another student's records. UI code (views/) only calls functions from this module.
"""
import json
import os
import re
import shutil
import uuid
from datetime import datetime

from . import auth, db
from services import (data_loader, resume_parser, skill_extractor, skill_analyzer, readiness_scorer,
                      recommendation_engine, roadmap_generator)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UPLOAD_DIR = os.environ.get("SKILLCOACH_UPLOADS", os.path.join(BASE_DIR, "uploads"))
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
ALLOWED_EXTENSIONS = {"pdf", "docx"}
INTERVIEW_CATEGORIES = ["All", "Technical", "Conceptual", "Python", "Machine Learning", "HR", "Project"]


class WorkflowError(Exception):
    """Raised with a message that is safe to show to the user."""


def set_upload_dir(path):
    global UPLOAD_DIR
    UPLOAD_DIR = path


def fmt_date(ts, with_time=False):
    """'2026-12-06 10:15:00' -> '06 Dec 2026' (or with the time)."""
    try:
        dt = datetime.strptime(str(ts)[:19], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return str(ts)
    return dt.strftime("%d %b %Y, %H:%M" if with_time else "%d %b %Y")


# ------------------------------------------------------------------ resumes
def safe_filename(name):
    base = (name or "").replace("\\", "/").split("/")[-1]
    base = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return base[:120] or "resume"


def _owned_resume(user_id, resume_id):
    row = db.query_one("SELECT * FROM resumes WHERE id = ? AND user_id = ?", (resume_id, user_id))
    if row is None:
        raise WorkflowError("Resume not found.")
    return row


def save_resume(user_id, filename, data, nlp=None):
    """Validate, store, parse and analyse an uploaded resume. Returns the new resume id."""
    original = safe_filename(filename)
    ext = original.rsplit(".", 1)[-1].lower() if "." in original else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise WorkflowError("Unsupported file type. Only PDF and DOCX resumes are accepted.")
    if not data:
        raise WorkflowError("The uploaded file is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise WorkflowError("The file is too large. The maximum size is 5 MB.")
    user_dir = os.path.join(UPLOAD_DIR, str(user_id))
    os.makedirs(user_dir, exist_ok=True)
    stored = f"{uuid.uuid4().hex}.{ext}"          # random name on disk, never the user's file name
    path = os.path.join(user_dir, stored)
    with open(path, "wb") as fh:
        fh.write(data)
    try:
        text = resume_parser.extract_text(path, ext)
        info = resume_parser.extract_info(text, nlp)
        extracted = skill_extractor.extract_skills(text)
    except resume_parser.ResumeParseError as exc:
        os.remove(path)                           # do not keep invalid files
        raise WorkflowError(str(exc)) from exc
    except Exception as exc:
        os.remove(path)
        raise WorkflowError("Something went wrong while processing this file. Please try another resume.") from exc
    resume_id = db.execute(
        "INSERT INTO resumes (user_id, original_filename, stored_filename, file_ext, file_size, extracted_text, info_json) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)", (user_id, original, stored, ext, len(data), text, json.dumps(info)))
    db.executemany(
        "INSERT INTO extracted_skills (resume_id, user_id, name, category, level, confidence, mentions, sources_json, evidence) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [(resume_id, user_id, s["name"], s["category"], s["level"], s["confidence"], s["mentions"],
          json.dumps(s["sources"]), s["evidence"][:300]) for s in extracted])
    return resume_id


def list_resumes(user_id):
    return db.query(
        "SELECT r.*, (SELECT COUNT(*) FROM extracted_skills s WHERE s.resume_id = r.id) AS skill_count "
        "FROM resumes r WHERE r.user_id = ? ORDER BY r.uploaded_at DESC, r.id DESC", (user_id,))


def get_resume(user_id, resume_id):
    row = _owned_resume(user_id, resume_id)
    row["info"] = json.loads(row["info_json"] or "{}")
    return row


def resume_skills(user_id, resume_id):
    _owned_resume(user_id, resume_id)
    rows = db.query("SELECT * FROM extracted_skills WHERE resume_id = ? AND user_id = ? ORDER BY category, name",
                    (resume_id, user_id))
    for r in rows:
        r["sources"] = json.loads(r["sources_json"] or "[]")
    return rows


def add_skill(user_id, resume_id, raw_name, level="standard"):
    _owned_resume(user_id, resume_id)
    name = skill_extractor.normalise_skill_name(raw_name or "")
    if not name:
        raise WorkflowError("That skill is not in the skill database. Choose one from the list.")
    if db.query_one("SELECT id FROM extracted_skills WHERE resume_id = ? AND name = ?", (resume_id, name)):
        raise WorkflowError(f"{name} is already in your skill list.")
    db.execute(
        "INSERT INTO extracted_skills (resume_id, user_id, name, category, level, confidence, mentions, sources_json, evidence, user_added) "
        "VALUES (?, ?, ?, ?, ?, 1.0, 0, '[]', 'Added manually', 1)",
        (resume_id, user_id, name, data_loader.skills()[name]["category"], "basic" if level == "basic" else "standard"))
    return name


def set_skill_level(user_id, skill_id, level):
    db.execute("UPDATE extracted_skills SET level = ? WHERE id = ? AND user_id = ?",
               ("basic" if level == "basic" else "standard", skill_id, user_id))


def remove_skill(user_id, skill_id):
    db.execute("DELETE FROM extracted_skills WHERE id = ? AND user_id = ?", (skill_id, user_id))


def addable_skills(user_id, resume_id):
    have = {s["name"] for s in resume_skills(user_id, resume_id)}
    return [s for s in sorted(data_loader.skills()) if s not in have]


def delete_resume(user_id, resume_id):
    row = _owned_resume(user_id, resume_id)
    path = os.path.join(UPLOAD_DIR, str(user_id), row["stored_filename"])
    if os.path.exists(path):
        os.remove(path)
    db.execute("DELETE FROM resumes WHERE id = ? AND user_id = ?", (resume_id, user_id))


# ------------------------------------------------------------------ analysis
def run_analysis(user_id, resume_id, career_name):
    _owned_resume(user_id, resume_id)
    career = data_loader.career_by_name(career_name)
    if career is None:
        raise WorkflowError("Please select a career.")
    skills = resume_skills(user_id, resume_id)
    if not skills:
        raise WorkflowError("This resume has no skills yet. Add at least one skill before running the analysis.")
    items = skill_analyzer.analyze(skills, career)
    score = readiness_scorer.compute(items, readiness_scorer.evidence_names(skills))
    recs = recommendation_engine.build(items)
    fit = skill_analyzer.suggest_careers(skills)
    analysis_id = db.execute(
        "INSERT INTO skill_gap_analyses (user_id, resume_id, career_name, score, base_score, evidence_bonus, category, "
        "existing_count, partial_count, missing_count, items_json, recommendations_json, career_fit_json) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (user_id, resume_id, career_name, score["score"], score["base_score"], score["evidence_bonus"], score["category"],
         score["existing"], score["partial"], score["missing"], json.dumps(items), json.dumps(recs), json.dumps(fit)))
    db.execute("UPDATE users SET target_career = ? WHERE id = ?", (career_name, user_id))
    return analysis_id


def get_analysis(user_id, analysis_id):
    row = db.query_one(
        "SELECT a.*, r.original_filename FROM skill_gap_analyses a JOIN resumes r ON r.id = a.resume_id "
        "WHERE a.id = ? AND a.user_id = ?", (analysis_id, user_id))
    if row is None:
        raise WorkflowError("Analysis not found.")
    row["items"] = json.loads(row["items_json"])
    row["recommendations"] = json.loads(row["recommendations_json"] or "[]")
    row["career_fit"] = json.loads(row["career_fit_json"] or "[]")
    return row


def list_analyses(user_id):
    return db.query(
        "SELECT a.id, a.career_name, a.score, a.category, a.existing_count, a.partial_count, a.missing_count, a.created_at, "
        "r.original_filename FROM skill_gap_analyses a JOIN resumes r ON r.id = a.resume_id "
        "WHERE a.user_id = ? ORDER BY a.created_at DESC, a.id DESC", (user_id,))


def latest_analysis_id(user_id):
    rows = list_analyses(user_id)
    return rows[0]["id"] if rows else None


def delete_analysis(user_id, analysis_id):
    db.execute("DELETE FROM skill_gap_analyses WHERE id = ? AND user_id = ?", (analysis_id, user_id))


# ------------------------------------------------------------------ roadmap
def generate_roadmap(user_id, analysis_id, hours_per_week=None):
    analysis = get_analysis(user_id, analysis_id)
    if not analysis["recommendations"]:
        raise WorkflowError("No missing or partial skills - nothing to put in a roadmap. Great job!")
    hours = hours_per_week or get_user(user_id)["study_hours_per_week"]
    plan = roadmap_generator.generate(analysis["recommendations"], hours)
    roadmap_id = db.execute(
        "INSERT INTO roadmaps (user_id, analysis_id, hours_per_week, total_weeks, total_hours) VALUES (?, ?, ?, ?, ?)",
        (user_id, analysis_id, plan["hours_per_week"], plan["total_weeks"], plan["total_hours"]))
    db.executemany(
        "INSERT INTO roadmap_tasks (roadmap_id, user_id, task_order, skill, title, description, priority, estimated_hours, "
        "week_label, resource_title, resource_platform, resource_url) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [(roadmap_id, user_id, t["order"], t["skill"], t["title"], t["description"], t["priority"], t["estimated_hours"],
          t["week_label"], t["resource_title"], t["resource_platform"], t["resource_url"]) for t in plan["tasks"]])
    return roadmap_id


def get_roadmap(user_id, roadmap_id):
    row = db.query_one(
        "SELECT rm.*, a.career_name FROM roadmaps rm JOIN skill_gap_analyses a ON a.id = rm.analysis_id "
        "WHERE rm.id = ? AND rm.user_id = ?", (roadmap_id, user_id))
    if row is None:
        raise WorkflowError("Roadmap not found.")
    tasks = db.query("SELECT * FROM roadmap_tasks WHERE roadmap_id = ? AND user_id = ? ORDER BY task_order",
                     (roadmap_id, user_id))
    for t in tasks:
        t["completed"] = bool(t["completed"])
    row["tasks"] = tasks
    row["completed_count"] = sum(1 for t in tasks if t["completed"])
    row["percent"] = round(100 * row["completed_count"] / len(tasks)) if tasks else 0
    return row


def list_roadmaps(user_id):
    rows = db.query(
        "SELECT rm.id, rm.created_at, rm.hours_per_week, rm.total_weeks, a.career_name, "
        "(SELECT COUNT(*) FROM roadmap_tasks t WHERE t.roadmap_id = rm.id) AS task_count, "
        "(SELECT COUNT(*) FROM roadmap_tasks t WHERE t.roadmap_id = rm.id AND t.completed = 1) AS done_count "
        "FROM roadmaps rm JOIN skill_gap_analyses a ON a.id = rm.analysis_id "
        "WHERE rm.user_id = ? ORDER BY rm.created_at DESC, rm.id DESC", (user_id,))
    for r in rows:
        r["percent"] = round(100 * r["done_count"] / r["task_count"]) if r["task_count"] else 0
    return rows


def set_task_completed(user_id, task_id, completed):
    flag = 1 if completed else 0
    db.execute("UPDATE roadmap_tasks SET completed = ?, "
               "completed_at = CASE WHEN ? = 1 THEN CURRENT_TIMESTAMP ELSE NULL END WHERE id = ? AND user_id = ?",
               (flag, flag, task_id, user_id))


def delete_roadmap(user_id, roadmap_id):
    db.execute("DELETE FROM roadmaps WHERE id = ? AND user_id = ?", (roadmap_id, user_id))


# ------------------------------------------------------------------ interview
def questions_for(career_name, category="All"):
    qs = [q for q in data_loader.questions() if career_name in q["careers"]]
    if category != "All":
        qs = [q for q in qs if q["category"] == category]
    return qs


def practised_ids(user_id):
    return {r["ref_id"] for r in db.query(
        "SELECT ref_id FROM user_progress WHERE user_id = ? AND kind = 'interview'", (user_id,))}


def set_practised(user_id, question_id, practised):
    if not any(q["id"] == question_id for q in data_loader.questions()):
        raise WorkflowError("Question not found.")
    if practised:
        db.execute("INSERT OR IGNORE INTO user_progress (user_id, kind, ref_id) VALUES (?, 'interview', ?)",
                   (user_id, question_id))
    else:
        db.execute("DELETE FROM user_progress WHERE user_id = ? AND kind = 'interview' AND ref_id = ?",
                   (user_id, question_id))


# ------------------------------------------------------------------ dashboard / progress
def dashboard_data(user_id):
    analyses = list_analyses(user_id)
    data = {"resumes_count": len(list_resumes(user_id)), "analyses_count": len(analyses), "latest": None,
            "skills_count": 0, "missing": [], "recs": [], "recent": analyses[:5], "roadmap": None,
            "category_breakdown": {}, "history": list(reversed(analyses[:10]))}
    roadmaps = list_roadmaps(user_id)
    if roadmaps:
        data["roadmap"] = roadmaps[0]
    if analyses:
        latest = get_analysis(user_id, analyses[0]["id"])
        data["latest"] = latest
        data["skills_count"] = len(resume_skills(user_id, latest["resume_id"]))
        data["missing"] = [i for i in latest["items"] if i["status"] == "missing"]
        data["recs"] = latest["recommendations"][:5]
        data["category_breakdown"] = skill_analyzer.category_breakdown(latest["items"])
    return data


def progress_data(user_id):
    tasks = db.query("SELECT skill, completed FROM roadmap_tasks WHERE user_id = ?", (user_id,))
    done = [t for t in tasks if t["completed"]]
    practised = practised_ids(user_id)
    by_cat = {}
    for q in data_loader.questions():
        if q["id"] in practised:
            by_cat[q["category"]] = by_cat.get(q["category"], 0) + 1
    return {"tasks_total": len(tasks), "tasks_done": len(done), "learned": sorted({t["skill"] for t in done}),
            "practised": len(practised), "questions_total": len(data_loader.questions()), "by_cat": by_cat,
            "analyses": list_analyses(user_id), "roadmaps": list_roadmaps(user_id)}


# ------------------------------------------------------------------ account
def get_user(user_id):
    row = db.query_one("SELECT id, full_name, email, study_hours_per_week, target_career, created_at FROM users WHERE id = ?",
                       (user_id,))
    if row is None:
        raise WorkflowError("User not found.")
    return row


def user_stats(user_id):
    return {"resumes": len(list_resumes(user_id)), "analyses": len(list_analyses(user_id)),
            "roadmaps": len(list_roadmaps(user_id))}


def update_name(user_id, name):
    name = (name or "").strip()
    if not 2 <= len(name) <= 100:
        raise WorkflowError("Name must be 2-100 characters.")
    db.execute("UPDATE users SET full_name = ? WHERE id = ?", (name, user_id))
    return name


def update_settings(user_id, hours, target_career):
    if not isinstance(hours, int) or not 2 <= hours <= 40:
        raise WorkflowError("Study hours per week must be between 2 and 40.")
    if target_career and data_loader.career_by_name(target_career) is None:
        raise WorkflowError("Unknown career.")
    db.execute("UPDATE users SET study_hours_per_week = ?, target_career = ? WHERE id = ?",
               (hours, target_career or None, user_id))


def delete_account(user_id, password):
    if not auth.check_password(user_id, password):
        raise WorkflowError("Password is incorrect. Account was not deleted.")
    db.execute("DELETE FROM users WHERE id = ?", (user_id,))      # cascades to all user-owned rows
    shutil.rmtree(os.path.join(UPLOAD_DIR, str(user_id)), ignore_errors=True)


def save_contact_message(name, email, message):
    name, email, message = (name or "").strip(), (email or "").strip(), (message or "").strip()
    if not name or not auth.EMAIL_RE.match(email) or len(message) < 10:
        raise WorkflowError("Please enter your name, a valid email and a message of at least 10 characters.")
    db.execute("INSERT INTO contact_messages (name, email, message) VALUES (?, ?, ?)",
               (name[:100], email[:120], message[:3000]))
