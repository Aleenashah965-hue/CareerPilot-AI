"""Smoke tests for the Streamlit pages using a fake `streamlit` module (see tests/fake_streamlit.py).

They run every page function with and without data, press buttons, and check the database and the redirects.
They cannot check how pages LOOK; run `streamlit run app.py` for that.
"""
import importlib
import os
import runpy
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tests import fake_streamlit as fake
from tests.helpers import make_docx
from tests.sample_data import SAMPLE_RESUME_TEXT

st = restore = None
PAGE_KEYS = ["home", "features", "about", "contact", "login", "register", "dashboard", "resumes", "career", "report",
             "recommendations", "roadmap", "interview", "progress", "history", "profile", "settings"]


def setUpModule():
    global st, restore
    st, restore = fake.install()


def tearDownModule():
    restore()


def read(path):
    with open(path, "rb") as fh:
        return fh.read()


class ViewCase(unittest.TestCase):
    def setUp(self):
        from core import db, workflow
        self.db, self.workflow = db, workflow
        self.tmp = tempfile.mkdtemp()
        db.DEFAULT_DB = os.path.join(self.tmp, "t.db")
        db.init(db.DEFAULT_DB)
        workflow.set_upload_dir(os.path.join(self.tmp, "uploads"))
        st.reset()
        self.ui = importlib.import_module("core.ui")
        self.ui.PAGES.clear()
        self.ui.PAGES.update({k: k for k in PAGE_KEYS})
        self.views = {name: importlib.import_module(f"views.{name}") for name in
                      ("public", "account", "dashboard", "resumes", "analysis", "learning")}

    # helpers -----------------------------------------------------------
    def make_user(self, email="ayesha@example.com", name="Ayesha Malik", login=True):
        from core import auth
        uid = auth.register(name, email, "Passw0rd!", "Passw0rd!")
        if login:
            st.session_state["user"] = {"id": uid, "full_name": name, "email": email}
        return uid

    def seed(self, uid, career="AI Engineer"):
        rid = self.workflow.save_resume(uid, "cv.docx", read(make_docx(SAMPLE_RESUME_TEXT)))
        aid = self.workflow.run_analysis(uid, rid, career)
        rmid = self.workflow.generate_roadmap(uid, aid)
        st.session_state.update(selected_resume_id=rid, selected_analysis_id=aid, selected_roadmap_id=rmid)
        return rid, aid, rmid

    def pages(self):
        v = self.views
        return {"dashboard": v["dashboard"].render, "resumes": v["resumes"].render, "career": v["analysis"].career_select,
                "report": v["analysis"].report, "recommendations": v["analysis"].recommendations,
                "history": v["analysis"].history, "roadmap": v["learning"].roadmap, "interview": v["learning"].interview,
                "progress": v["learning"].progress, "profile": v["account"].profile, "settings": v["account"].settings}


class PublicAndAuth(ViewCase):
    def test_public_pages_render(self):
        for name in ("home", "features", "about", "contact"):
            getattr(self.views["public"], name)()

    def test_home_buttons_redirect(self):
        st.clicks = {"Create account"}
        with self.assertRaises(fake.Switch) as cm:
            self.views["public"].home()
        self.assertEqual(cm.exception.page, "register")

    def test_register_then_login(self):
        st.inputs = {"Full name": "Bilal Ahmed", "Email": "Bilal@Example.com", "Password": "Passw0rd!", "Confirm password": "Passw0rd!"}
        st.clicks = {"Create account"}
        with self.assertRaises(fake.Switch) as cm:
            self.views["account"].register()
        self.assertEqual(cm.exception.page, "login")
        self.assertEqual(st.session_state["_flash"][0][1], "Account created. Please log in.")
        st.reset(); self.ui.PAGES.update({k: k for k in PAGE_KEYS})
        st.inputs = {"Email": "bilal@example.com", "Password": "Passw0rd!"}; st.clicks = {"Log in"}
        with self.assertRaises(fake.Rerun):
            self.views["account"].login()
        self.assertEqual(st.session_state["user"]["email"], "bilal@example.com")

    def test_bad_register_and_login_show_errors(self):
        st.inputs = {"Full name": "Bilal", "Email": "bad", "Password": "x", "Confirm password": "x"}; st.clicks = {"Create account"}
        self.views["account"].register()
        self.assertTrue(st.texts("error"))
        st.reset(); self.make_user(login=False)
        st.inputs = {"Email": "ayesha@example.com", "Password": "wrong"}; st.clicks = {"Log in"}
        self.views["account"].login()
        self.assertIn("Invalid email or password.", st.texts("error"))
        self.assertNotIn("user", st.session_state)

    def test_contact_form_saves_message(self):
        st.inputs = {"Your name": "Sara", "Email": "s@x.com", "Message": "Great project, thanks!"}; st.clicks = {"Send message"}
        self.views["public"].contact()
        self.assertEqual(self.db.query("SELECT COUNT(*) AS n FROM contact_messages")[0]["n"], 1)
        st.reset(); st.inputs = {"Your name": "", "Email": "bad", "Message": "x"}; st.clicks = {"Send message"}
        self.views["public"].contact()
        self.assertTrue(st.texts("error"))

    def test_every_private_page_requires_login(self):
        for name, func in self.pages().items():
            st.reset()
            with self.assertRaises(fake.Stop, msg=name):
                func()


class PrivatePagesWithoutData(ViewCase):
    def test_all_pages_render_for_a_new_user(self):
        self.make_user()
        for name, func in self.pages().items():
            func()   # must not raise

    def test_dashboard_prompts_first_analysis(self):
        self.make_user()
        with self.assertRaises(fake.Switch):
            st.clicks = {"Upload resume"}
            self.views["dashboard"].render()


class PrivatePagesWithData(ViewCase):
    def setUp(self):
        super().setUp()
        self.uid = self.make_user()
        self.rid, self.aid, self.rmid = self.seed(self.uid)

    def test_all_pages_render_with_data(self):
        for name, func in self.pages().items():
            func()
        for category in self.workflow.INTERVIEW_CATEGORIES:
            st.session_state["interview_category_AI Engineer"] = category
            self.views["learning"].interview()

    def test_upload_valid_and_invalid_files(self):
        st.inputs = {"Resume file": fake.UploadedFile("new cv.docx", read(make_docx(SAMPLE_RESUME_TEXT)))}
        st.clicks = {"Upload and extract skills"}
        with self.assertRaises(fake.Rerun):
            self.views["resumes"].render()
        self.assertEqual(len(self.workflow.list_resumes(self.uid)), 2)
        self.assertEqual(st.session_state["uploader_n"], 1)
        st.inputs = {"Resume file": fake.UploadedFile("notes.txt", b"hello")}
        st.messages.clear()
        self.views["resumes"].render()
        self.assertIn("Unsupported file type. Only PDF and DOCX resumes are accepted.", st.texts("error"))
        self.assertEqual(len(self.workflow.list_resumes(self.uid)), 2)

    def test_add_remove_and_level_of_skills(self):
        st.inputs = {"Add a skill": "Docker", "Level of new skill": "Basic"}; st.clicks = {"Add skill"}
        with self.assertRaises(fake.Rerun):
            self.views["resumes"].render()
        docker = [s for s in self.workflow.resume_skills(self.uid, self.rid) if s["name"] == "Docker"][0]
        self.assertEqual(docker["level"], "basic")
        st.session_state[f"lvl_{docker['id']}"] = "Standard"
        self.views["resumes"]._set_level(docker["id"])
        self.assertEqual([s for s in self.workflow.resume_skills(self.uid, self.rid) if s["id"] == docker["id"]][0]["level"], "standard")
        st.reset(); st.session_state["user"] = {"id": self.uid, "full_name": "Ayesha Malik", "email": "e"}
        st.session_state["selected_resume_id"] = self.rid
        st.clicks = {f"rm_{docker['id']}"}
        with self.assertRaises(fake.Rerun):
            self.views["resumes"].render()
        self.assertNotIn("Docker", {s["name"] for s in self.workflow.resume_skills(self.uid, self.rid)})

    def test_delete_resume_button(self):
        st.clicks = {f"del_resume_{self.rid}"}
        with self.assertRaises(fake.Rerun):
            self.views["resumes"].render()
        self.assertEqual(self.workflow.list_resumes(self.uid), [])

    def test_run_analysis_and_generate_roadmap_buttons(self):
        st.inputs = {"Target career": "Data Scientist"}; st.clicks = {"Run skill gap analysis"}
        with self.assertRaises(fake.Switch) as cm:
            self.views["analysis"].career_select()
        self.assertEqual(cm.exception.page, "report")
        self.assertEqual(self.workflow.list_analyses(self.uid)[0]["career_name"], "Data Scientist")
        st.clicks = {"Generate roadmap"}; st.inputs = {"Study hours per week": 6}
        with self.assertRaises(fake.Switch) as cm:
            self.views["analysis"].report()
        self.assertEqual(cm.exception.page, "roadmap")
        self.assertEqual(self.workflow.list_roadmaps(self.uid)[0]["hours_per_week"], 6)
        st.clicks = {"View recommendations"}; st.inputs = {}
        with self.assertRaises(fake.Switch):
            self.views["analysis"].report()

    def test_roadmap_checkbox_callback_persists(self):
        task = self.workflow.get_roadmap(self.uid, self.rmid)["tasks"][0]
        st.session_state[f"task_{task['id']}"] = True
        self.views["learning"]._on_task(task["id"])
        self.assertEqual(self.workflow.get_roadmap(self.uid, self.rmid)["completed_count"], 1)
        st.session_state[f"task_{task['id']}"] = False
        self.views["learning"]._on_task(task["id"])
        self.assertEqual(self.workflow.get_roadmap(self.uid, self.rmid)["completed_count"], 0)
        st.clicks = {f"del_rm_{self.rmid}"}
        with self.assertRaises(fake.Rerun):
            self.views["learning"].roadmap()
        self.assertEqual(self.workflow.list_roadmaps(self.uid), [])

    def test_interview_practice_callback(self):
        q = self.workflow.questions_for("AI Engineer")[0]
        st.session_state[f"prac_{q['id']}"] = True
        self.views["learning"]._on_practised(q["id"])
        self.assertEqual(self.workflow.practised_ids(self.uid), {q["id"]})

    def test_history_open_and_delete(self):
        st.clicks = {f"open_{self.aid}"}
        with self.assertRaises(fake.Switch) as cm:
            self.views["analysis"].history()
        self.assertEqual(cm.exception.page, "report")
        st.clicks = {f"del_{self.aid}"}
        with self.assertRaises(fake.Rerun):
            self.views["analysis"].history()
        self.assertEqual(self.workflow.list_analyses(self.uid), [])

    def test_profile_and_settings_forms(self):
        st.inputs = {"Full name": "Ayesha M"}; st.clicks = {"Save changes"}
        self.views["account"].profile()
        self.assertEqual(self.workflow.get_user(self.uid)["full_name"], "Ayesha M")
        self.assertEqual(st.session_state["user"]["full_name"], "Ayesha M")
        st.inputs = {"Current password": "Passw0rd!", "New password": "NewPass123", "Confirm new password": "NewPass123"}
        st.clicks = {"Change password"}
        self.views["account"].profile()
        from core import auth
        self.assertEqual(auth.login("ayesha@example.com", "NewPass123")["id"], self.uid)
        st.inputs = {"Study hours per week": 12, "Default target career": "Data Analyst"}; st.clicks = {"Save settings"}
        self.views["account"].settings()
        u = self.workflow.get_user(self.uid)
        self.assertEqual((u["study_hours_per_week"], u["target_career"]), (12, "Data Analyst"))

    def test_delete_account(self):
        st.inputs = {"Confirm with your password": "wrong", "I understand this is permanent": True}; st.clicks = {"Delete my account"}
        self.views["account"].settings()
        self.assertTrue(st.texts("error"))
        st.inputs["Confirm with your password"] = "Passw0rd!"
        with self.assertRaises(fake.Rerun):
            self.views["account"].settings()
        self.assertEqual(self.db.query("SELECT COUNT(*) AS n FROM users")[0]["n"], 0)
        self.assertEqual(dict(st.session_state), {})

    def test_other_users_data_never_shown(self):
        other = self.make_user("bilal@example.com", "Bilal Ahmed")
        st.session_state.update(selected_resume_id=self.rid, selected_analysis_id=self.aid, selected_roadmap_id=self.rmid)
        for name, func in self.pages().items():
            func()      # ids belonging to another user are ignored, pages fall back to empty states
        self.assertEqual(self.workflow.list_analyses(other), [])
        self.assertEqual(self.workflow.dashboard_data(other)["latest"], None)


class UiHelpers(ViewCase):
    def test_escaping_and_ring(self):
        ui = self.ui
        self.assertEqual(ui.esc("<script>alert('x')</script>"), "&lt;script&gt;alert(&#x27;x&#x27;)&lt;/script&gt;")
        self.assertIn("--pct:42.0", ui.score_ring(42))
        self.assertIn("--pct:100.0", ui.score_ring(250))
        self.assertIn("&lt;b&gt;", ui.chips(["<b>"]))
        self.assertIn("pill-high", ui.pill("High", "High"))

    def test_flash_messages_are_shown_once(self):
        self.ui.notify("Saved", "success")
        self.ui.show_flash()
        self.assertIn("Saved", st.texts("success"))
        st.messages.clear(); self.ui.show_flash()
        self.assertEqual(st.messages, [])


class WholeApp(ViewCase):
    def run_app(self):
        runpy.run_path(os.path.join(ROOT, "app.py"), run_name="__main__")

    def test_logged_out_shows_home_and_public_menu(self):
        self.run_app()
        self.assertEqual(set(self.ui.PAGES), {"home", "features", "about", "contact", "login", "register"})

    def test_logged_in_shows_dashboard_and_private_menu(self):
        self.make_user()
        self.run_app()
        self.assertIn("dashboard", self.ui.PAGES)
        self.assertNotIn("login", self.ui.PAGES)
        self.assertEqual(len(self.ui.PAGES), 11)

    def test_logout_button_clears_session(self):
        self.make_user()
        st.clicks = {"Log out"}
        with self.assertRaises(fake.Rerun):
            self.run_app()
        self.assertEqual(dict(st.session_state), {})


if __name__ == "__main__":
    unittest.main()
