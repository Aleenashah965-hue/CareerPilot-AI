"""Login, register, profile and settings pages."""
import streamlit as st

from core import auth, ui, workflow
from services import data_loader


def login():
    ui.page_header("Welcome back", "Log in to continue your career plan.")
    with st.form("login_form"):
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Log in", type="primary")
    if submitted:
        try:
            user = auth.login(email, password)
        except auth.AuthError as exc:
            st.error(str(exc))
        else:
            st.session_state["user"] = user
            ui.notify(f"Welcome back, {user['full_name'].split()[0]}!")
            st.rerun()
    if st.button("New here? Create an account"):
        ui.goto("register")


def register():
    ui.page_header("Create your account", "Free for students. Your resumes stay private to you.")
    with st.form("register_form"):
        full_name = st.text_input("Full name", max_chars=100)
        email = st.text_input("Email")
        password = st.text_input("Password", type="password", help="At least 8 characters with a letter and a number.")
        confirm = st.text_input("Confirm password", type="password")
        submitted = st.form_submit_button("Create account", type="primary")
    if submitted:
        try:
            auth.register(full_name, email, password, confirm)
        except auth.AuthError as exc:
            st.error(str(exc))
        else:
            ui.notify("Account created. Please log in.")
            ui.goto("login")
    if st.button("Already registered? Log in"):
        ui.goto("login")


def profile():
    ui.require_login()
    uid = ui.user_id()
    ui.page_header("Student profile")
    user = workflow.get_user(uid)
    st.caption(f"{user['email']} - member since {workflow.fmt_date(user['created_at'])}")
    stats = workflow.user_stats(uid)
    c1, c2, c3 = st.columns(3)
    c1.metric("Resumes", stats["resumes"])
    c2.metric("Analyses", stats["analyses"])
    c3.metric("Roadmaps", stats["roadmaps"])
    left, right = st.columns(2)
    with left.form("name_form"):
        st.subheader("Personal details")
        name = st.text_input("Full name", value=user["full_name"], max_chars=100)
        st.text_input("Email", value=user["email"], disabled=True)
        if st.form_submit_button("Save changes", type="primary"):
            try:
                st.session_state["user"]["full_name"] = workflow.update_name(uid, name)
                st.success("Profile updated.")
            except workflow.WorkflowError as exc:
                st.error(str(exc))
    with right.form("password_form", clear_on_submit=True):
        st.subheader("Change password")
        old = st.text_input("Current password", type="password")
        new = st.text_input("New password", type="password")
        confirm = st.text_input("Confirm new password", type="password")
        if st.form_submit_button("Change password", type="primary"):
            try:
                auth.change_password(uid, old, new, confirm)
                st.success("Password changed.")
            except auth.AuthError as exc:
                st.error(str(exc))


def settings():
    ui.require_login()
    uid = ui.user_id()
    ui.page_header("Settings", "These preferences are used when your roadmap is generated.")
    user = workflow.get_user(uid)
    careers = [c["name"] for c in data_loader.careers()]
    left, right = st.columns(2)
    with left.form("prefs_form"):
        st.subheader("Preferences")
        hours = st.number_input("Study hours per week", min_value=2, max_value=40, value=int(user["study_hours_per_week"]), step=1)
        options = ["None"] + careers
        current = user["target_career"] if user["target_career"] in careers else "None"
        target = st.selectbox("Default target career", options, index=options.index(current))
        if st.form_submit_button("Save settings", type="primary"):
            try:
                workflow.update_settings(uid, int(hours), None if target == "None" else target)
                st.success("Settings saved.")
            except workflow.WorkflowError as exc:
                st.error(str(exc))
    with right.container(border=True):
        st.subheader("Delete account")
        st.caption("Removes your account, uploaded resume files, analyses, roadmaps and progress. This cannot be undone.")
        password = st.text_input("Confirm with your password", type="password", key="delete_pw")
        sure = st.checkbox("I understand this is permanent", key="delete_sure")
        if st.button("Delete my account"):
            if not sure:
                st.error("Tick the confirmation box first.")
            else:
                try:
                    workflow.delete_account(uid, password)
                except workflow.WorkflowError as exc:
                    st.error(str(exc))
                else:
                    st.session_state.clear()
                    st.rerun()
