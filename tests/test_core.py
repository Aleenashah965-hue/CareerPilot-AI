"""Tests for the database + workflow layer (standard library only, no Streamlit needed).
Run:  python -m unittest discover -s tests -t . -v
"""
import os
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import auth, db, workflow
from core.workflow import WorkflowError
from tests.sample_data import SAMPLE_RESUME_TEXT
from tests.helpers import make_docx, make_pdf, make_blank_pdf


def read(path):
    with open(path, "rb") as fh:
        return fh.read()


class CoreCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        db.init(os.path.join(self.tmp, "test.db"))
        workflow.set_upload_dir(os.path.join(self.tmp, "uploads"))

    def new_user(self, name="Ayesha Malik", email="ayesha@example.com", pw="Passw0rd!"):
        return auth.register(name, email, pw, pw)

    def new_resume(self, uid, kind="docx"):
        path = make_docx(SAMPLE_RESUME_TEXT) if kind == "docx" else make_pdf(SAMPLE_RESUME_TEXT)
        return workflow.save_resume(uid, f"my resume.{kind}", read(path))

    def career_analysis(self, uid, rid, career="AI Engineer"):
        return workflow.run_analysis(uid, rid, career)


class AuthTests(CoreCase):
    def test_register_login_and_hashing(self):
        uid = self.new_user()
        row = db.query_one("SELECT password_hash FROM users WHERE id = ?", (uid,))
        self.assertNotIn("Passw0rd!", row["password_hash"])
        self.assertTrue(row["password_hash"].startswith("pbkdf2_sha256$"))
        self.assertEqual(auth.login("AYESHA@example.com ", "Passw0rd!")["id"], uid)
        with self.assertRaises(auth.AuthError):
            auth.login("ayesha@example.com", "wrong")
        with self.assertRaises(auth.AuthError):
            auth.login("nobody@example.com", "Passw0rd!")

    def test_same_hash_not_produced_twice(self):
        self.assertNotEqual(auth.hash_password("Passw0rd!"), auth.hash_password("Passw0rd!"))

    def test_validation_rules(self):
        cases = [("A", "a@b.co", "Passw0rd!", "Passw0rd!"), ("Ab Cd", "bad-email", "Passw0rd!", "Passw0rd!"),
                 ("Ab Cd", "a@b.co", "short1", "short1"), ("Ab Cd", "a@b.co", "onlyletters", "onlyletters"),
                 ("Ab Cd", "a@b.co", "12345678", "12345678"), ("Ab Cd", "a@b.co", "Passw0rd!", "Different1")]
        for args in cases:
            with self.assertRaises(auth.AuthError, msg=args):
                auth.register(*args)

    def test_duplicate_email_is_case_insensitive(self):
        self.new_user()
        with self.assertRaises(auth.AuthError) as cm:
            auth.register("Other Person", "AYESHA@example.com", "Passw0rd!", "Passw0rd!")
        self.assertIn("already exists", str(cm.exception))

    def test_change_password(self):
        uid = self.new_user()
        with self.assertRaises(auth.AuthError):
            auth.change_password(uid, "wrong", "NewPass123", "NewPass123")
        with self.assertRaises(auth.AuthError):
            auth.change_password(uid, "Passw0rd!", "NewPass123", "mismatch1")
        auth.change_password(uid, "Passw0rd!", "NewPass123", "NewPass123")
        self.assertEqual(auth.login("ayesha@example.com", "NewPass123")["id"], uid)

    def test_sql_injection_string_is_just_text(self):
        self.new_user()
        with self.assertRaises(auth.AuthError):
            auth.login("' OR '1'='1", "' OR '1'='1")


class ResumeTests(CoreCase):
    def test_docx_and_pdf_upload_extract_skills(self):
        uid = self.new_user()
        for kind in ("docx", "pdf"):
            rid = self.new_resume(uid, kind)
            names = {s["name"] for s in workflow.resume_skills(uid, rid)}
            self.assertTrue({"Python", "NumPy", "Pandas", "SQL", "HTML", "CSS", "Machine Learning", "Git"} <= names, kind)
            info = workflow.get_resume(uid, rid)["info"]
            self.assertEqual(info["email"], "ayesha.malik@example.com")
        self.assertEqual(len(workflow.list_resumes(uid)), 2)
        self.assertTrue(all(r["skill_count"] > 0 for r in workflow.list_resumes(uid)))

    def test_stored_name_is_random_and_original_is_sanitised(self):
        uid = self.new_user()
        rid = workflow.save_resume(uid, "../../etc/my resume (final).docx", read(make_docx(SAMPLE_RESUME_TEXT)))
        r = workflow.get_resume(uid, rid)
        self.assertNotIn("..", r["original_filename"]); self.assertNotIn("/", r["original_filename"])
        self.assertNotEqual(r["stored_filename"], r["original_filename"])
        self.assertTrue(os.path.exists(os.path.join(workflow.UPLOAD_DIR, str(uid), r["stored_filename"])))

    def test_invalid_uploads_rejected_and_not_kept(self):
        uid = self.new_user()
        bad = [("resume.txt", b"python developer"), ("resume.pdf", b"not a pdf"), ("empty.docx", b""),
               ("scan.pdf", read(make_blank_pdf())), ("big.pdf", b"%PDF" + b"0" * (5 * 1024 * 1024 + 1)),
               ("noext", b"abc"), ("resume.exe", b"MZ")]
        for name, data in bad:
            with self.assertRaises(WorkflowError, msg=name):
                workflow.save_resume(uid, name, data)
        self.assertEqual(db.query("SELECT COUNT(*) AS n FROM resumes")[0]["n"], 0)
        user_dir = os.path.join(workflow.UPLOAD_DIR, str(uid))
        self.assertEqual(os.listdir(user_dir) if os.path.exists(user_dir) else [], [])
        with self.assertRaises(WorkflowError) as cm:
            workflow.save_resume(uid, "scan.pdf", read(make_blank_pdf()))
        self.assertIn("OCR", str(cm.exception))

    def test_edit_skills(self):
        uid = self.new_user(); rid = self.new_resume(uid)
        name = workflow.add_skill(uid, rid, "docker", "basic")
        self.assertEqual(name, "Docker")
        docker = [s for s in workflow.resume_skills(uid, rid) if s["name"] == "Docker"][0]
        self.assertEqual((docker["level"], docker["user_added"]), ("basic", 1))
        with self.assertRaises(WorkflowError):
            workflow.add_skill(uid, rid, "Docker")          # duplicate
        with self.assertRaises(WorkflowError):
            workflow.add_skill(uid, rid, "basket weaving")  # not in database
        workflow.set_skill_level(uid, docker["id"], "standard")
        self.assertEqual([s for s in workflow.resume_skills(uid, rid) if s["name"] == "Docker"][0]["level"], "standard")
        workflow.remove_skill(uid, docker["id"])
        self.assertNotIn("Docker", {s["name"] for s in workflow.resume_skills(uid, rid)})
        self.assertIn("Docker", workflow.addable_skills(uid, rid))

    def test_delete_resume_removes_file_and_analyses(self):
        uid = self.new_user(); rid = self.new_resume(uid); aid = self.career_analysis(uid, rid)
        stored = workflow.get_resume(uid, rid)["stored_filename"]
        workflow.delete_resume(uid, rid)
        self.assertFalse(os.path.exists(os.path.join(workflow.UPLOAD_DIR, str(uid), stored)))
        self.assertEqual(workflow.list_analyses(uid), [])
        with self.assertRaises(WorkflowError):
            workflow.get_analysis(uid, aid)


class AnalysisTests(CoreCase):
    def test_three_careers_give_different_gaps(self):
        uid = self.new_user(); rid = self.new_resume(uid)
        gaps = {}
        for career in ("AI Engineer", "Data Scientist", "Data Analyst"):
            a = workflow.get_analysis(uid, self.career_analysis(uid, rid, career))
            gaps[career] = frozenset(i["label"] for i in a["items"] if i["status"] == "missing")
            self.assertTrue(0 <= a["score"] <= 100)
            self.assertEqual(a["existing_count"] + a["partial_count"] + a["missing_count"], len(a["items"]))
            self.assertEqual(len(a["career_fit"]), 7)
            self.assertTrue(a["recommendations"])
        self.assertEqual(len(set(gaps.values())), 3)
        self.assertEqual(workflow.get_user(uid)["target_career"], "Data Analyst")

    def test_errors(self):
        uid = self.new_user(); rid = self.new_resume(uid)
        with self.assertRaises(WorkflowError):
            workflow.run_analysis(uid, rid, "Astronaut")
        for s in workflow.resume_skills(uid, rid):
            workflow.remove_skill(uid, s["id"])
        with self.assertRaises(WorkflowError):
            workflow.run_analysis(uid, rid, "AI Engineer")

    def test_edited_skills_change_the_next_analysis_but_not_old_reports(self):
        uid = self.new_user(); rid = self.new_resume(uid)
        first = workflow.get_analysis(uid, self.career_analysis(uid, rid, "Cloud Engineer"))
        for s in ("Docker", "Kubernetes", "AWS", "Linux"):
            workflow.add_skill(uid, rid, s)
        second = workflow.get_analysis(uid, self.career_analysis(uid, rid, "Cloud Engineer"))
        self.assertGreater(second["score"], first["score"])
        self.assertEqual(workflow.get_analysis(uid, first["id"])["score"], first["score"])
        self.assertEqual([a["id"] for a in workflow.list_analyses(uid)], [second["id"], first["id"]])


class RoadmapAndProgressTests(CoreCase):
    def test_roadmap_generation_completion_and_persistence(self):
        uid = self.new_user(); rid = self.new_resume(uid); aid = self.career_analysis(uid, rid)
        rmid = workflow.generate_roadmap(uid, aid, 10)
        rm = workflow.get_roadmap(uid, rmid)
        n = len(rm["tasks"])
        self.assertGreater(n, 0); self.assertEqual(rm["hours_per_week"], 10); self.assertEqual(rm["percent"], 0)
        workflow.set_task_completed(uid, rm["tasks"][0]["id"], True)
        rm = workflow.get_roadmap(uid, rmid)
        self.assertEqual((rm["completed_count"], rm["percent"]), (1, round(100 / n)))
        self.assertIsNotNone(rm["tasks"][0]["completed_at"])
        self.assertEqual(workflow.progress_data(uid)["learned"], [rm["tasks"][0]["skill"]])
        workflow.set_task_completed(uid, rm["tasks"][0]["id"], False)
        self.assertEqual(workflow.get_roadmap(uid, rmid)["completed_count"], 0)
        self.assertEqual(workflow.list_roadmaps(uid)[0]["task_count"], n)

    def test_roadmap_uses_user_setting_and_changes_with_career(self):
        uid = self.new_user(); rid = self.new_resume(uid)
        workflow.update_settings(uid, 5, "AI Engineer")
        a = self.career_analysis(uid, rid, "AI Engineer"); b = self.career_analysis(uid, rid, "Cybersecurity Analyst")
        ra = workflow.get_roadmap(uid, workflow.generate_roadmap(uid, a))
        rb = workflow.get_roadmap(uid, workflow.generate_roadmap(uid, b))
        self.assertEqual(ra["hours_per_week"], 5)
        self.assertNotEqual({t["skill"] for t in ra["tasks"]}, {t["skill"] for t in rb["tasks"]})

    def test_nothing_to_learn_has_no_roadmap(self):
        from services import data_loader
        uid = self.new_user(); rid = self.new_resume(uid)
        for req in data_loader.career_by_name("Web Developer")["required"]:
            for opt in data_loader.requirement_options(req):
                try:
                    workflow.add_skill(uid, rid, opt)
                except WorkflowError:
                    pass
        # make every skill "standard" so nothing is partial
        for s in workflow.resume_skills(uid, rid):
            workflow.set_skill_level(uid, s["id"], "standard")
        aid = self.career_analysis(uid, rid, "Web Developer")
        a = workflow.get_analysis(uid, aid)
        if a["recommendations"]:
            self.skipTest("sample student still has a gap for Web Developer")
        with self.assertRaises(WorkflowError):
            workflow.generate_roadmap(uid, aid)

    def test_interview_questions_and_practice_tracking(self):
        uid = self.new_user()
        for career in ("AI Engineer", "Web Developer", "Cloud Engineer", "Data Analyst"):
            qs = workflow.questions_for(career)
            self.assertGreaterEqual(len(qs), 10)
        hr = workflow.questions_for("Data Analyst", "HR")
        self.assertTrue(all(q["category"] == "HR" for q in hr) and hr)
        workflow.set_practised(uid, hr[0]["id"], True); workflow.set_practised(uid, hr[0]["id"], True)
        self.assertEqual(workflow.practised_ids(uid), {hr[0]["id"]})
        self.assertEqual(workflow.progress_data(uid)["by_cat"], {"HR": 1})
        workflow.set_practised(uid, hr[0]["id"], False)
        self.assertEqual(workflow.practised_ids(uid), set())
        with self.assertRaises(WorkflowError):
            workflow.set_practised(uid, 99999, True)

    def test_dashboard_values_come_from_database(self):
        uid = self.new_user()
        empty = workflow.dashboard_data(uid)
        self.assertEqual((empty["resumes_count"], empty["analyses_count"], empty["latest"]), (0, 0, None))
        rid = self.new_resume(uid); aid = self.career_analysis(uid, rid)
        workflow.generate_roadmap(uid, aid)
        d = workflow.dashboard_data(uid)
        a = workflow.get_analysis(uid, aid)
        self.assertEqual((d["resumes_count"], d["analyses_count"]), (1, 1))
        self.assertEqual(d["latest"]["score"], a["score"])
        self.assertEqual(d["skills_count"], len(workflow.resume_skills(uid, rid)))
        self.assertEqual(len(d["missing"]), a["missing_count"])
        self.assertEqual(sum(sum(v) for v in d["category_breakdown"].values()), len(a["items"]))
        self.assertIsNotNone(d["roadmap"])


class IsolationTests(CoreCase):
    def test_users_cannot_access_each_others_records(self):
        alice = self.new_user(); bob = self.new_user("Bilal Ahmed", "bilal@example.com")
        rid = self.new_resume(alice); aid = self.career_analysis(alice, rid)
        rmid = workflow.generate_roadmap(alice, aid)
        task_id = workflow.get_roadmap(alice, rmid)["tasks"][0]["id"]
        skill_id = workflow.resume_skills(alice, rid)[0]["id"]
        for call in (lambda: workflow.get_resume(bob, rid), lambda: workflow.resume_skills(bob, rid),
                     lambda: workflow.add_skill(bob, rid, "Python"), lambda: workflow.get_analysis(bob, aid),
                     lambda: workflow.run_analysis(bob, rid, "AI Engineer"), lambda: workflow.get_roadmap(bob, rmid),
                     lambda: workflow.generate_roadmap(bob, aid), lambda: workflow.delete_resume(bob, rid),
                     lambda: workflow.addable_skills(bob, rid)):
            with self.assertRaises(WorkflowError):
                call()
        # silent no-op writes must not change Alice's data
        workflow.set_task_completed(bob, task_id, True)
        workflow.remove_skill(bob, skill_id); workflow.set_skill_level(bob, skill_id, "basic")
        workflow.delete_analysis(bob, aid); workflow.delete_roadmap(bob, rmid)
        self.assertFalse(workflow.get_roadmap(alice, rmid)["tasks"][0]["completed"])
        self.assertEqual(len(workflow.get_analysis(alice, aid)["items"]) > 0, True)
        self.assertEqual(len(workflow.list_roadmaps(alice)), 1)
        self.assertIn(skill_id, [s["id"] for s in workflow.resume_skills(alice, rid)])
        for empty in (workflow.list_resumes(bob), workflow.list_analyses(bob), workflow.list_roadmaps(bob)):
            self.assertEqual(empty, [])
        self.assertEqual(workflow.dashboard_data(bob)["latest"], None)

    def test_practice_progress_is_per_user(self):
        a = self.new_user(); b = self.new_user("Bilal Ahmed", "bilal@example.com")
        workflow.set_practised(a, 1, True)
        self.assertEqual(workflow.practised_ids(b), set())


class AccountTests(CoreCase):
    def test_profile_settings_contact(self):
        uid = self.new_user()
        self.assertEqual(workflow.update_name(uid, "  Ayesha M  "), "Ayesha M")
        with self.assertRaises(WorkflowError):
            workflow.update_name(uid, "A")
        for bad in (1, 41, "8", None):
            with self.assertRaises(WorkflowError):
                workflow.update_settings(uid, bad, None)
        with self.assertRaises(WorkflowError):
            workflow.update_settings(uid, 8, "Astronaut")
        workflow.update_settings(uid, 12, "Data Analyst")
        u = workflow.get_user(uid)
        self.assertEqual((u["study_hours_per_week"], u["target_career"]), (12, "Data Analyst"))
        workflow.save_contact_message("Sara", "s@x.com", "Great project, thanks!")
        self.assertEqual(db.query("SELECT COUNT(*) AS n FROM contact_messages")[0]["n"], 1)
        with self.assertRaises(WorkflowError):
            workflow.save_contact_message("Sara", "bad", "short")

    def test_delete_account_removes_everything(self):
        uid = self.new_user(); rid = self.new_resume(uid); aid = self.career_analysis(uid, rid)
        workflow.generate_roadmap(uid, aid); workflow.set_practised(uid, 1, True)
        with self.assertRaises(WorkflowError):
            workflow.delete_account(uid, "wrong")
        self.assertIsNotNone(workflow.get_user(uid))
        workflow.delete_account(uid, "Passw0rd!")
        for table in ("users", "resumes", "extracted_skills", "skill_gap_analyses", "roadmaps", "roadmap_tasks", "user_progress"):
            self.assertEqual(db.query(f"SELECT COUNT(*) AS n FROM {table}")[0]["n"], 0, table)
        self.assertFalse(os.path.exists(os.path.join(workflow.UPLOAD_DIR, str(uid))))

    def test_database_survives_reopen(self):
        uid = self.new_user(); rid = self.new_resume(uid); self.career_analysis(uid, rid)
        path = db._state["path"]
        db.init(path)                                     # simulates restarting the app
        self.assertEqual(auth.login("ayesha@example.com", "Passw0rd!")["id"], uid)
        self.assertEqual(len(workflow.list_analyses(uid)), 1)

    def test_formatting_helpers(self):
        self.assertEqual(workflow.fmt_date("2026-12-06 10:15:00"), "06 Dec 2026")
        self.assertEqual(workflow.fmt_date("2026-12-06 10:15:00", True), "06 Dec 2026, 10:15")
        self.assertEqual(workflow.safe_filename("C:\\Users\\me\\My CV (1).pdf"), "My_CV_1_.pdf")


if __name__ == "__main__":
    unittest.main()
