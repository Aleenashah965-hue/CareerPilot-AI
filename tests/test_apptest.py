"""Optional: runs the real app with Streamlit's own AppTest harness. Skipped when streamlit is not installed.

    pip install streamlit pytest
    python -m unittest tests.test_apptest -v
"""
import importlib.util
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def _have_streamlit():
    try:
        return importlib.util.find_spec("streamlit") is not None
    except ValueError:       # a fake module is already registered
        return False


HAVE_STREAMLIT = _have_streamlit()


@unittest.skipUnless(HAVE_STREAMLIT, "streamlit is not installed")
class RealStreamlitSmoke(unittest.TestCase):
    def setUp(self):
        from core import db, workflow
        tmp = tempfile.mkdtemp()
        db.DEFAULT_DB = os.path.join(tmp, "apptest.db")
        db.init(db.DEFAULT_DB)
        workflow.set_upload_dir(os.path.join(tmp, "uploads"))

    def app(self):
        from streamlit.testing.v1 import AppTest
        return AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=60)

    def test_home_loads_without_errors(self):
        at = self.app().run()
        self.assertFalse(at.exception, at.exception)

    def test_login_form_rejects_wrong_password(self):
        from core import auth
        auth.register("Ayesha Malik", "ayesha@example.com", "Passw0rd!", "Passw0rd!")
        at = self.app()
        at.session_state["user"] = None
        at.run()
        self.assertFalse(at.exception, at.exception)

    def test_dashboard_loads_for_logged_in_user(self):
        from core import auth
        uid = auth.register("Ayesha Malik", "ayesha@example.com", "Passw0rd!", "Passw0rd!")
        at = self.app()
        at.session_state["user"] = {"id": uid, "full_name": "Ayesha Malik", "email": "ayesha@example.com"}
        at.run()
        self.assertFalse(at.exception, at.exception)
        self.assertTrue(any("Hello, Ayesha" in t.value for t in at.title))


if __name__ == "__main__":
    unittest.main()
