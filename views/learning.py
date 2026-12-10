"""Roadmap, interview preparation and progress tracking."""
import streamlit as st

from core import ui, workflow
from services import data_loader


def _on_task(task_id):
    workflow.set_task_completed(ui.user_id(), task_id, bool(st.session_state.get(f"task_{task_id}")))


def _on_practised(question_id):
    workflow.set_practised(ui.user_id(), question_id, bool(st.session_state.get(f"prac_{question_id}")))


def roadmap():
    ui.require_login()
    uid = ui.user_id()
    ui.page_header("Learning roadmap")
    rows = workflow.list_roadmaps(uid)
    if not rows:
        st.info("A roadmap is built from the gaps in a skill gap report.")
        if st.button("Open skill gap report", type="primary"):
            ui.goto("report")
        return
    ids = [r["id"] for r in rows]
    preferred = st.session_state.get("selected_roadmap_id")
    labels = {r["id"]: f"{r['career_name']} - {workflow.fmt_date(r['created_at'])} ({r['percent']}% done)" for r in rows}
    rid = st.selectbox("Roadmap", ids, index=ids.index(preferred) if preferred in ids else 0,
                       format_func=labels.get, key=f"roadmap_pick_{preferred}")
    st.session_state["selected_roadmap_id"] = rid
    rm = workflow.get_roadmap(uid, rid)
    st.caption(f"For {rm['career_name']} - {rm['hours_per_week']} study hours per week - about {rm['total_weeks']} weeks "
               f"({rm['total_hours']} hours).")
    st.progress(rm["percent"] / 100, text=f"{rm['completed_count']} of {len(rm['tasks'])} tasks completed ({rm['percent']}%)")
    with st.container(border=True):
        for t in rm["tasks"]:
            st.checkbox(f"{t['week_label']}: {t['skill']}", value=t["completed"], key=f"task_{t['id']}",
                        on_change=_on_task, args=(t["id"],))
            st.markdown(ui.pill(t["priority"], t["priority"]) + f"<span style='color:#6b6a8a'>{t['estimated_hours']} h - "
                        f"{ui.esc(t['title'])}</span>", unsafe_allow_html=True)
            st.caption(t["description"])
            if t["resource_url"]:
                st.markdown(f"[{t['resource_title']}]({t['resource_url']}) ({t['resource_platform']})")
            st.divider()
    with st.popover("Delete this roadmap"):
        if st.button("Yes, delete", key=f"del_rm_{rid}"):
            workflow.delete_roadmap(uid, rid)
            st.session_state.pop("selected_roadmap_id", None)
            ui.notify("Roadmap deleted.", "info")
            st.rerun()


def interview():
    ui.require_login()
    uid = ui.user_id()
    ui.page_header("Interview preparation", "Try answering first, then reveal the sample answer.")
    names = [c["name"] for c in data_loader.careers()]
    target = workflow.get_user(uid)["target_career"]
    c1, c2 = st.columns(2)
    career = c1.selectbox("Career", names, index=names.index(target) if target in names else 0, key="interview_career")
    all_qs = workflow.questions_for(career)
    categories = [c for c in workflow.INTERVIEW_CATEGORIES if c == "All" or any(q["category"] == c for q in all_qs)]
    category = c2.selectbox("Category", categories, key=f"interview_category_{career}")
    practised = workflow.practised_ids(uid)
    done = sum(1 for q in all_qs if q["id"] in practised)
    st.progress(done / len(all_qs) if all_qs else 0, text=f"Practised {done} of {len(all_qs)} questions for {career}")
    questions = workflow.questions_for(career, category)
    if not questions:
        st.info(f"No questions in this category for {career}.")
    for q in questions:
        with st.container(border=True):
            st.markdown(ui.pill(q["category"], "neutral") + ui.pill(q["difficulty"], q["difficulty"]) +
                        f"<span style='color:#6b6a8a;font-size:.85rem'>Related skill: {ui.esc(q['skill'])}</span>",
                        unsafe_allow_html=True)
            st.markdown(f"**{q['question']}**")
            st.checkbox("Practised", value=q["id"] in practised, key=f"prac_{q['id']}",
                        on_change=_on_practised, args=(q["id"],))
            with st.expander("Show sample answer"):
                st.write(q["answer"])


def progress():
    ui.require_login()
    uid = ui.user_id()
    ui.page_header("Progress tracking", "Your learning, analyses and interview practice in one place.")
    p = workflow.progress_data(uid)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Learning tasks completed", p["tasks_done"])
    c2.metric("Learning tasks remaining", p["tasks_total"] - p["tasks_done"])
    c3.metric("Skills learned", len(p["learned"]))
    c4.metric("Interview questions practised", f"{p['practised']} / {p['questions_total']}")
    left, right = st.columns([3, 2])
    with left.container(border=True):
        st.subheader("Readiness score history")
        history = list(reversed(p["analyses"]))
        ui.score_line([workflow.fmt_date(a["created_at"]) + " " + a["career_name"] for a in history], [a["score"] for a in history])
    with right.container(border=True):
        st.subheader("Skills learned")
        if p["learned"]:
            st.markdown(ui.chips(p["learned"]), unsafe_allow_html=True)
        else:
            st.caption("Complete roadmap tasks and the skills will appear here.")
        if p["by_cat"]:
            st.markdown("**Interview practice by category**")
            for cat, n in p["by_cat"].items():
                st.write(f"{cat}: {n}")
    with st.container(border=True):
        st.subheader("Roadmaps")
        if not p["roadmaps"]:
            st.caption("No roadmap yet. Generate one from a skill gap report.")
        for r in p["roadmaps"]:
            st.write(f"{r['career_name']} - {workflow.fmt_date(r['created_at'])}: {r['done_count']}/{r['task_count']} ({r['percent']}%)")
            st.progress(r["percent"] / 100)
    with st.container(border=True):
        st.subheader("Resume analysis history")
        if not p["analyses"]:
            st.caption("Nothing yet.")
        for a in p["analyses"]:
            st.write(f"{workflow.fmt_date(a['created_at'])} - {a['career_name']}: {a['score']:.1f}% ({a['category']})")
