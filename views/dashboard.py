"""Dashboard: every number and chart comes from the logged-in student's database records."""
import streamlit as st

from core import ui, workflow


def render():
    ui.require_login()
    uid = ui.user_id()
    ui.page_header(f"Hello, {ui.current_user()['full_name'].split()[0]}",
                   "Here is where your career preparation stands right now.")
    d = workflow.dashboard_data(uid)
    latest = d["latest"]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Resumes uploaded", d["resumes_count"])
    c2.metric("Analyses run", d["analyses_count"])
    c3.metric("Skills identified", d["skills_count"])
    c4.metric("Missing skills", latest["missing_count"] if latest else 0)

    if latest is None:
        with st.container(border=True):
            st.subheader("Run your first analysis")
            st.write("Upload a resume, choose a target career and your charts and recommendations will appear here.")
            if st.button("Upload resume", type="primary"):
                ui.goto("resumes")
        return

    left, middle, right = st.columns(3)
    with left.container(border=True):
        st.subheader("Career readiness")
        st.markdown(ui.score_ring(latest["score"]), unsafe_allow_html=True)
        st.markdown(f"**{ui.esc(latest['category'])}** for {ui.esc(latest['career_name'])}")
        st.caption("Estimated against the configured career profile. Not a guarantee of employment.")
        if st.button("Open full report"):
            st.session_state["selected_analysis_id"] = latest["id"]
            ui.goto("report")
    with middle.container(border=True):
        st.subheader("Existing vs missing skills")
        ui.donut(["Existing", "Partial", "Missing"],
                 [latest["existing_count"], latest["partial_count"], latest["missing_count"]],
                 list(ui.STATUS_COLORS.values()))
    with right.container(border=True):
        st.subheader("Learning progress")
        rm = d["roadmap"]
        if rm is None:
            st.caption("No roadmap yet. Generate one from the skill gap report.")
        else:
            ui.donut(["Completed", "Remaining"], [rm["done_count"], rm["task_count"] - rm["done_count"]],
                     [ui.PURPLE, "#e3defa"])
            st.caption(f"{rm['done_count']} of {rm['task_count']} roadmap tasks done ({rm['percent']}%)")

    left, right = st.columns(2)
    with left.container(border=True):
        st.subheader("Skills by category")
        ui.stacked_bar(d["category_breakdown"])
    with right.container(border=True):
        st.subheader("Readiness score history")
        if len(d["history"]) > 1:
            ui.score_line([workflow.fmt_date(a["created_at"]) + " " + a["career_name"] for a in d["history"]],
                          [a["score"] for a in d["history"]])
        else:
            st.caption("Run another analysis to see your score change over time.")

    left, right = st.columns(2)
    with left.container(border=True):
        st.subheader("Top skills to learn next")
        if not d["recs"]:
            st.write("Nothing missing. You match every requirement for this career.")
        for r in d["recs"]:
            st.markdown(f"**{ui.esc(r['skill'])}** {ui.pill(r['priority'], r['priority'])}<br>"
                        f"<span style='color:#6b6a8a;font-size:.9rem'>{ui.esc(r['topic'])}</span>", unsafe_allow_html=True)
    with right.container(border=True):
        st.subheader("Recent analyses")
        for a in d["recent"]:
            st.markdown(f"**{ui.esc(a['career_name'])}** - {a['score']:.1f}% ({ui.esc(a['category'])}) "
                        f"<span style='color:#6b6a8a'>{workflow.fmt_date(a['created_at'])}</span>", unsafe_allow_html=True)
