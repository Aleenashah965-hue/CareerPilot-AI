""" CareerPilot AI - AI Skill Gap Analyzer and Career Coach (Streamlit).

Run with:  streamlit run app.py
"""
import streamlit as st

st.set_page_config(page_title="CareerPilot AI", page_icon=":sparkles:", layout="wide")

from core import db, ui                                                    # noqa: E402
from views import public, account, dashboard, resumes, analysis, learning   # noqa: E402


@st.cache_resource
def init_database():
    return db.init()


def build_navigation():
    page = st.Page
    if ui.current_user():
        pages = {
            "dashboard": page(dashboard.render, title="Dashboard", icon=":material/dashboard:", url_path="dashboard", default=True),
            "resumes": page(resumes.render, title="Resumes", icon=":material/upload_file:", url_path="resumes"),
            "career": page(analysis.career_select, title="Career selection", icon=":material/target:", url_path="career"),
            "report": page(analysis.report, title="Skill gap report", icon=":material/analytics:", url_path="report"),
            "recommendations": page(analysis.recommendations, title="Recommendations", icon=":material/school:", url_path="recommendations"),
            "roadmap": page(learning.roadmap, title="Learning roadmap", icon=":material/map:", url_path="roadmap"),
            "interview": page(learning.interview, title="Interview prep", icon=":material/forum:", url_path="interview"),
            "progress": page(learning.progress, title="Progress", icon=":material/trending_up:", url_path="progress"),
            "history": page(analysis.history, title="Analysis history", icon=":material/history:", url_path="history"),
            "profile": page(account.profile, title="Profile", icon=":material/person:", url_path="profile"),
            "settings": page(account.settings, title="Settings", icon=":material/settings:", url_path="settings"),
        }
        sections = {"Analyse": [pages[k] for k in ("dashboard", "resumes", "career", "report", "recommendations")],
                    "Grow": [pages[k] for k in ("roadmap", "interview", "progress", "history")],
                    "Account": [pages[k] for k in ("profile", "settings")]}
    else:
        pages = {
            "home": page(public.home, title="Home", icon=":material/home:", url_path="home", default=True),
            "features": page(public.features, title="Features", icon=":material/auto_awesome:", url_path="features"),
            "about": page(public.about, title="About", icon=":material/info:", url_path="about"),
            "contact": page(public.contact, title="Contact", icon=":material/mail:", url_path="contact"),
            "login": page(account.login, title="Log in", icon=":material/login:", url_path="login"),
            "register": page(account.register, title="Create account", icon=":material/person_add:", url_path="register"),
        }
        sections = {" CareerPilot AI": [pages[k] for k in ("home", "features", "about", "contact")],
                    "Account": [pages[k] for k in ("login", "register")]}
    ui.PAGES.clear()
    ui.PAGES.update(pages)
    return st.navigation(sections)


def sidebar_account_box():
    user = ui.current_user()
    if not user:
        return
    with st.sidebar:
        st.divider()
        st.caption(f"Signed in as **{user['full_name']}**")
        if st.button("Log out"):
            st.session_state.clear()
            st.rerun()


init_database()
ui.inject_css()
navigation = build_navigation()
sidebar_account_box()
navigation.run()
