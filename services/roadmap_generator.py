"""Builds a week-by-week learning roadmap from recommendations.

Tasks are ordered by prerequisite (e.g. Python before NumPy before Machine
Learning) and then by importance, and packed into weeks using the student's
available study hours per week.
"""
import math

# foundations first; skills not listed go afterwards ordered by importance
LEARNING_ORDER = [
    "Python", "Shell Scripting", "Linux", "Networking", "HTML", "CSS", "JavaScript", "Responsive Design", "Bootstrap",
    "Git", "GitHub", "Data Structures", "Algorithms", "Problem Solving",
    "Mathematics", "Statistics", "Probability", "Linear Algebra", "Excel", "SQL", "NumPy", "Pandas", "Data Cleaning",
    "Data Visualization", "Matplotlib", "Power BI", "Tableau",
    "Machine Learning", "Scikit-learn", "Feature Engineering", "Model Evaluation",
    "Deep Learning", "TensorFlow", "PyTorch", "NLP",
    "Flask", "Django", "Node.js", "PHP", "REST APIs", "React",
    "Security Fundamentals", "Network Security", "Cryptography", "Vulnerability Assessment", "OWASP", "SIEM",
    "Incident Response", "Penetration Testing",
    "Docker", "AWS", "Azure", "Google Cloud", "Kubernetes", "CI/CD", "Terraform", "Communication",
]
_ORDER = {s: i for i, s in enumerate(LEARNING_ORDER)}
DEFAULT_HOURS_PER_WEEK = 8


def generate(recommendations, hours_per_week=DEFAULT_HOURS_PER_WEEK):
    hours_per_week = max(2, min(int(hours_per_week or DEFAULT_HOURS_PER_WEEK), 40))
    ordered = sorted(recommendations, key=lambda r: (_ORDER.get(r["skill"], 999), -r["weight"]))
    tasks, cursor = [], 0.0  # cursor = hours already scheduled
    for order, rec in enumerate(ordered, 1):
        start_week = int(cursor // hours_per_week) + 1
        cursor += rec["hours"]
        end_week = max(start_week, math.ceil(cursor / hours_per_week))
        res = rec["resources"][0] if rec["resources"] else None
        tasks.append({
            "order": order, "skill": rec["skill"], "title": rec["topic"],
            "description": (f"{'Strengthen' if rec['status'] == 'partial' else 'Learn'} {rec['skill']}: {rec['why']}"),
            "priority": rec["priority"], "estimated_hours": rec["hours"],
            "start_week": start_week, "end_week": end_week,
            "week_label": f"Week {start_week}" if start_week == end_week else f"Weeks {start_week}-{end_week}",
            "resource_title": res["title"] if res else "",
            "resource_platform": res["platform"] if res else "",
            "resource_url": res["url"] if res else "",
        })
    return {"tasks": tasks, "total_hours": round(cursor), "total_weeks": math.ceil(cursor / hours_per_week) if cursor else 0,
            "hours_per_week": hours_per_week}
