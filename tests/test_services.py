"""Tests for the AI/NLP service layer (no database needed).  Run:  python -m unittest discover -s tests -v"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services import (data_loader, resume_parser, skill_extractor, skill_analyzer, readiness_scorer,
                      recommendation_engine, roadmap_generator)
from tests.sample_data import SAMPLE_RESUME_TEXT
from tests.helpers import make_docx, make_pdf, make_blank_pdf


def _w(path, data):
    with open(path, "wb") as fh:
        fh.write(data)


def extract_sample():
    return skill_extractor.extract_skills(SAMPLE_RESUME_TEXT)


def analyze(career_name, skills=None):
    skills = skills or extract_sample()
    return skill_analyzer.analyze(skills, data_loader.career_by_name(career_name))


class DataIntegrity(unittest.TestCase):
    def test_seven_careers(self):
        self.assertEqual({c["name"] for c in data_loader.careers()}, {
            "AI Engineer", "Machine Learning Engineer", "Data Scientist", "Data Analyst", "Web Developer",
            "Cybersecurity Analyst", "Cloud Engineer"})

    def test_all_referenced_skills_exist_and_have_resources(self):
        skills, res = data_loader.skills(), data_loader.resources()
        for c in data_loader.careers():
            for req in c["required"]:
                for opt in data_loader.requirement_options(req):
                    self.assertIn(opt, skills, opt)
                    self.assertIn(opt, res, f"no learning resource for {opt}")
                self.assertIn(req["weight"], (1, 2, 3))

    def test_resource_urls_are_https(self):
        for skill, info in data_loader.resources().items():
            for r in info["resources"]:
                self.assertTrue(r["url"].startswith("https://"), (skill, r["url"]))

    def test_every_career_has_questions_and_answers(self):
        for c in data_loader.careers():
            qs = [q for q in data_loader.questions() if c["name"] in q["careers"]]
            self.assertGreaterEqual(len(qs), 10, c["name"])
            self.assertTrue({"Technical", "HR", "Project"} <= {q["category"] for q in qs})
            for q in qs:
                self.assertTrue(q["answer"] and q["question"] and q["skill"] and q["difficulty"])


class ResumeParsing(unittest.TestCase):
    def test_docx_text_and_info(self):
        text = resume_parser.extract_text(make_docx(SAMPLE_RESUME_TEXT), "docx")
        info = resume_parser.extract_info(text)
        self.assertIn("Python", text)
        self.assertEqual(info["email"], "ayesha.malik@example.com")
        self.assertEqual(info["name"], "Ayesha Malik")
        self.assertIn("+92 300 1234567", info["phone"])
        self.assertTrue(info["education"] and info["projects"] and info["certifications"])
        self.assertIsNone(resume_parser.extract_info("Some text with no contact details at all here, just words.")["email"])

    def test_pdf_text(self):
        text = resume_parser.extract_text(make_pdf(SAMPLE_RESUME_TEXT), "pdf")
        self.assertIn("NumPy", text)

    def test_scanned_pdf_is_rejected_with_ocr_message(self):
        with self.assertRaises(resume_parser.ResumeParseError) as cm:
            resume_parser.extract_text(make_blank_pdf(), "pdf")
        self.assertIn("OCR", str(cm.exception))

    def test_corrupted_and_wrong_files(self):
        d = tempfile.mkdtemp()
        fake_pdf = os.path.join(d, "x.pdf"); _w(fake_pdf, b"this is not a pdf at all")
        fake_docx = os.path.join(d, "x.docx"); _w(fake_docx, b"PK\x03\x04garbage garbage garbage")
        empty_docx = make_docx("   ")
        for path, ext in ((fake_pdf, "pdf"), (fake_docx, "docx"), (empty_docx, "docx"), (fake_pdf, "exe")):
            with self.assertRaises(resume_parser.ResumeParseError):
                resume_parser.extract_text(path, ext)


class SkillExtraction(unittest.TestCase):
    def names(self, text):
        return {s["name"]: s for s in skill_extractor.extract_skills(text)}

    def test_sample_resume_skills(self):
        found = {s["name"] for s in extract_sample()}
        self.assertTrue({"Python", "HTML", "CSS", "NumPy", "Pandas", "SQL", "Machine Learning", "Git"} <= found)
        self.assertNotIn("Java", found)
        self.assertNotIn("JavaScript", found)

    def test_basic_level_only_applies_to_its_own_item(self):
        s = {x["name"]: x for x in extract_sample()}
        self.assertEqual(s["Machine Learning"]["level"], "basic")
        self.assertEqual(s["Git"]["level"], "standard")      # next item in the comma list
        self.assertEqual(s["Python"]["level"], "standard")

    def test_aliases_normalised_and_deduplicated(self):
        s = self.names("Skills: sklearn, scikit learn, Scikit-learn, py torch? PyTorch, tensorflow, TF, ReactJS, node.js, c++")
        self.assertEqual(sum(1 for k in s if k == "Scikit-learn"), 1)
        self.assertEqual(s["Scikit-learn"]["mentions"], 3)
        for k in ("PyTorch", "TensorFlow", "React", "Node.js", "C++"):
            self.assertIn(k, s)

    def test_java_not_found_inside_javascript_and_common_words_ignored(self):
        s = self.names("I know JavaScript. Please take the rest of the day. Ann likes hiking. Resume of an engineer.")
        self.assertIn("JavaScript", s)
        self.assertNotIn("Java", s)
        self.assertNotIn("REST APIs", s)

    def test_uppercase_short_aliases(self):
        s = self.names("Interested in ML and AI. Also CI/CD and AWS.")
        for k in ("Machine Learning", "Artificial Intelligence", "CI/CD", "AWS"):
            self.assertIn(k, s)

    def test_section_confidence(self):
        s = {x["name"]: x for x in extract_sample()}
        self.assertGreater(s["Python"]["confidence"], 0.7)   # in Skills section
        self.assertIn("skills", s["Python"]["sources"])
        self.assertIn("projects", s["Pandas"]["sources"])

    def test_normalise_skill_name(self):
        self.assertEqual(skill_extractor.normalise_skill_name("sklearn"), "Scikit-learn")
        self.assertEqual(skill_extractor.normalise_skill_name("PYTHON"), "Python")
        self.assertIsNone(skill_extractor.normalise_skill_name("underwater basket weaving"))


class GapAnalysisAndScore(unittest.TestCase):
    def test_different_gaps_for_different_careers(self):
        missing = {}
        for c in ("AI Engineer", "Data Scientist", "Data Analyst"):
            missing[c] = {i["label"] for i in analyze(c) if i["status"] == "missing"}
        self.assertEqual(len({frozenset(v) for v in missing.values()}), 3)
        self.assertIn("Deep Learning", missing["AI Engineer"])
        self.assertIn("Statistics", missing["Data Scientist"])
        self.assertIn("Excel", missing["Data Analyst"])

    def test_statuses(self):
        items = {i["label"]: i for i in analyze("AI Engineer")}
        self.assertEqual(items["Python"]["status"], "existing")
        self.assertEqual(items["Machine Learning"]["status"], "partial")     # basic level
        self.assertEqual(items["NLP"]["status"], "partial")                   # related to Machine Learning
        self.assertEqual(items["Deep Learning"]["status"], "missing")
        self.assertEqual(items["TensorFlow or PyTorch"]["status"], "missing")
        self.assertTrue(items["NLP"]["related_found"])

    def test_any_of_group_satisfied_by_either_option(self):
        skills = [{"name": "PyTorch", "level": "standard"}]
        item = [i for i in analyze("AI Engineer", skills) if i["label"] == "TensorFlow or PyTorch"][0]
        self.assertEqual(item["status"], "existing")
        self.assertEqual(item["matched_by"], "PyTorch")

    def test_score_formula_is_exact(self):
        career = {"name": "T", "required": [
            {"skill": "Python", "weight": 3}, {"skill": "SQL", "weight": 2},
            {"skill": "Docker", "weight": 1}, {"skill": "Statistics", "weight": 2}]}
        have = [{"name": "Python", "level": "standard"}, {"name": "SQL", "level": "basic"}]
        items = skill_analyzer.analyze(have, career)
        r = readiness_scorer.compute(items)
        # (3*1 + 2*0.5 + 1*0 + 2*0) / 8 = 0.5  -> 50.0
        self.assertEqual(r["base_score"], 50.0)
        self.assertEqual(r["score"], 50.0)
        self.assertEqual(r["category"], "Developing")
        self.assertEqual((r["existing"], r["partial"], r["missing"]), (1, 1, 2))

    def test_score_boundaries_and_perfect_score(self):
        for score, cat in ((0, "Beginner"), (39.9, "Beginner"), (40, "Developing"), (59.9, "Developing"),
                           (60, "Intermediate"), (79.9, "Intermediate"), (80, "Career Ready"), (100, "Career Ready")):
            self.assertEqual(readiness_scorer.category_for(score), cat)
        career = data_loader.career_by_name("Web Developer")
        have = [{"name": n, "level": "standard", "sources": ["projects"]} for req in career["required"]
                for n in data_loader.requirement_options(req)]
        r = readiness_scorer.compute(skill_analyzer.analyze(have, career), readiness_scorer.evidence_names(have))
        self.assertEqual(r["score"], 100.0)
        self.assertEqual(readiness_scorer.compute(skill_analyzer.analyze([], career))["score"], 0.0)

    def test_evidence_bonus_is_capped(self):
        career = data_loader.career_by_name("Data Scientist")
        have = [{"name": "Python", "level": "standard", "sources": ["projects"]}]
        r = readiness_scorer.compute(skill_analyzer.analyze(have, career), readiness_scorer.evidence_names(have))
        self.assertGreater(r["evidence_bonus"], 0)
        self.assertLessEqual(r["evidence_bonus"], 5)

    def test_category_breakdown_uses_pandas_and_matches_counts(self):
        items = analyze("AI Engineer")
        b = skill_analyzer.category_breakdown(items)
        self.assertEqual(sum(sum(v) for v in b.values()), len(items))
        self.assertEqual(sum(v[0] for v in b.values()), sum(1 for i in items if i["status"] == "existing"))
        self.assertEqual(skill_analyzer.category_breakdown([]), {})

    def test_career_fit_ranking(self):
        fit = skill_analyzer.suggest_careers(extract_sample())
        self.assertEqual(len(fit), 7)
        self.assertEqual(fit, sorted(fit, key=lambda f: -f["similarity"]))
        self.assertTrue(all(0 <= f["similarity"] <= 100 for f in fit))
        self.assertTrue(fit[0]["similarity"] > fit[-1]["similarity"])
        only_cloud = [{"name": n, "level": "standard"} for n in ("Docker", "Kubernetes", "AWS", "Terraform", "CI/CD", "Linux")]
        self.assertEqual(skill_analyzer.suggest_careers(only_cloud)[0]["career"], "Cloud Engineer")
        self.assertEqual(skill_analyzer.suggest_careers([])[0]["similarity"], 0.0)


class RecommendationsAndRoadmap(unittest.TestCase):
    def setUp(self):
        self.items = analyze("AI Engineer")
        self.recs = recommendation_engine.build(self.items)

    def test_recommendations_cover_all_gaps_and_are_prioritised(self):
        gaps = [i for i in self.items if i["status"] != "existing"]
        self.assertEqual(len(self.recs), len(gaps))
        weights = [r["weight"] for r in self.recs]
        self.assertEqual(weights, sorted(weights, reverse=True))
        for r in self.recs:
            self.assertTrue(r["resources"], r["skill"])
            self.assertTrue(all(x["url"].startswith("https://") for x in r["resources"]))
            self.assertIn(r["priority"], ("High", "Medium", "Low"))
            self.assertGreater(r["hours"], 0)

    def test_unknown_skill_gets_no_invented_links(self):
        item = {"label": "Quantum Basketry", "options": ["Quantum Basketry"], "weight": 2, "status": "missing",
                "matched_by": None, "related_found": [], "category": "Other", "why": ""}
        rec = recommendation_engine.build([item], resources={})[0]
        self.assertEqual(rec["resources"], [])

    def test_roadmap_order_and_weeks(self):
        plan = roadmap_generator.generate(self.recs, hours_per_week=8)
        skills = [t["skill"] for t in plan["tasks"]]
        self.assertLess(skills.index("Mathematics"), skills.index("Machine Learning"))
        self.assertLess(skills.index("Machine Learning"), skills.index("Deep Learning"))
        self.assertLess(skills.index("Deep Learning"), skills.index("NLP"))
        weeks = [t["start_week"] for t in plan["tasks"]]
        self.assertEqual(weeks, sorted(weeks))
        self.assertEqual(plan["total_hours"], sum(r["hours"] for r in self.recs))
        faster = roadmap_generator.generate(self.recs, hours_per_week=20)
        self.assertLess(faster["total_weeks"], plan["total_weeks"])

    def test_roadmap_changes_with_career(self):
        a = {t["skill"] for t in roadmap_generator.generate(self.recs)["tasks"]}
        b_items = analyze("Cybersecurity Analyst")
        b = {t["skill"] for t in roadmap_generator.generate(recommendation_engine.build(b_items))["tasks"]}
        self.assertNotEqual(a, b)


if __name__ == "__main__":
    unittest.main()
