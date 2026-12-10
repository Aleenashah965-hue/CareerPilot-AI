"""Career selection, skill gap report, recommendations and analysis history."""
import streamlit as st

from core import ui, workflow
from services import data_loader, readiness_scorer
from services.data_loader import requirement_label, requirement_options

IMPORTANCE = {3: "Critical", 2: "Important", 1: "Nice to have"}


def pick_analysis(uid, key):
    """Select box over the student's analyses; returns an analysis id or None."""
    rows = workflow.list_analyses(uid)
    if not rows:
        st.info("Run your first analysis to see this page: upload a resume and choose a career.")
        if st.button("Choose a career", key=f"{key}_empty_btn", type="primary"):
            ui.goto("career")
        return None
    ids = [r["id"] for r in rows]
    preferred = st.session_state.get("selected_analysis_id")
    index = ids.index(preferred) if preferred in ids else 0
    labels = {r["id"]: f"{r['career_name']} - {r['score']:.1f}% - {workflow.fmt_date(r['created_at'], True)}" for r in rows}
    chosen = st.selectbox("Analysis", ids, index=index, format_func=labels.get, key=f"{key}_pick_{preferred}")
    st.session_state["selected_analysis_id"] = chosen
    return chosen


def career_select():
    ui.require_login()
    uid = ui.user_id()
    ui.page_header("Choose your target career",
                   "Pick a resume and the career you want to prepare for. Each career has its own weighted required-skill profile.")
    resumes = workflow.list_resumes(uid)
    if not resumes:
        st.info("You need a resume first.")
        if st.button("Upload resume", type="primary"):
            ui.goto("resumes")
        return
    ids = [r["id"] for r in resumes]
    preferred = st.session_state.get("selected_resume_id")
    labels = {r["id"]: f"{r['original_filename']} ({r['skill_count']} skills)" for r in resumes}
    resume_id = st.selectbox("Resume", ids, index=ids.index(preferred) if preferred in ids else 0,
                             format_func=labels.get, key=f"career_resume_{preferred}")
    careers = data_loader.careers()
    names = [c["name"] for c in careers]
    target = workflow.get_user(uid)["target_career"]
    career_name = st.radio("Target career", names, index=names.index(target) if target in names else 0,
                           captions=[c["description"] for c in careers])
    career = data_loader.career_by_name(career_name)
    with st.expander(f"Required skills for {career_name}"):
        rows = "".join(f"<tr><td>{ui.esc(requirement_label(r))}</td><td>{IMPORTANCE[r['weight']]}</td>"
                       f"<td>{ui.esc(r.get('why', ''))}</td></tr>" for r in career["required"])
        st.markdown(f'<table class="gap-table"><tr><th>Skill</th><th>Importance</th><th>Why it matters</th></tr>{rows}</table>',
                    unsafe_allow_html=True)
    if st.button("Run skill gap analysis", type="primary"):
        try:
            with st.spinner("Analysing your skills..."):
                aid = workflow.run_analysis(uid, resume_id, career_name)
        except workflow.WorkflowError as exc:
            st.error(str(exc))
        else:
            st.session_state["selected_analysis_id"] = aid
            ui.notify(f"Analysis complete for {career_name}.")
            ui.goto("report")


def report():
    ui.require_login()
    uid = ui.user_id()
    ui.page_header("Skill gap report")
    aid = pick_analysis(uid, "report")
    if aid is None:
        return
    a = workflow.get_analysis(uid, aid)
    st.subheader(f"{a['career_name']}")
    st.caption(f"{a['original_filename']} - {workflow.fmt_date(a['created_at'], True)}")

    left, right = st.columns([1, 2])
    with left.container(border=True):
        st.markdown("**Career readiness score**")
        st.markdown(ui.score_ring(a["score"]), unsafe_allow_html=True)
        st.markdown(f"**{ui.esc(a['category'])}**")
        st.caption(f"{a['existing_count']} existing - {a['partial_count']} partial - {a['missing_count']} missing")
    with right.container(border=True):
        st.markdown("**How this score is calculated**")
        st.code("Score = (sum of weight x credit / sum of weights) x 100  (+ up to 5 evidence points)", language="text")
        st.write("Credit per requirement: **1.0** skill found, **0.5** basic-level mention, **0.4** related skill only, **0** missing. "
                 "Weights: Critical 3, Important 2, Nice to have 1.")
        st.write(f"Base score **{a['base_score']}** + evidence bonus **{a['evidence_bonus']}** = **{a['score']}**.")
        st.caption(readiness_scorer.DISCLAIMER + " Levels: 0-39 Beginner, 40-59 Developing, 60-79 Intermediate, 80-100 Career Ready.")

    with st.container(border=True):
        st.subheader("Requirement-by-requirement comparison")
        rows = ""
        for status in ("existing", "partial", "missing"):
            for i in (x for x in a["items"] if x["status"] == status):
                rows += (f"<tr><td><b>{ui.esc(i['label'])}</b></td><td>{ui.esc(i['category'])}</td>"
                         f"<td>{ui.pill(status.capitalize(), status)}</td><td>{ui.esc(i['importance'])}</td>"
                         f"<td>{ui.esc(i['explanation'])}</td></tr>")
        st.markdown('<table class="gap-table"><tr><th>Skill</th><th>Category</th><th>Status</th><th>Importance</th>'
                    f"<th>Explanation</th></tr>{rows}</table>", unsafe_allow_html=True)

    with st.container(border=True):
        st.subheader("Which career fits your current skills best?")
        st.caption("Similarity between your skills and each career profile (TF-IDF weighting + cosine similarity). "
                   "It reflects overlap with the profile only.")
        for f in a["career_fit"]:
            selected = " (selected)" if f["career"] == a["career_name"] else ""
            st.write(f"{f['career']}{selected} - {f['similarity']}%")
            st.progress(min(1.0, max(0.0, f["similarity"] / 100)))

    with st.container(border=True):
        st.subheader("Next steps")
        c1, c2, c3 = st.columns([2, 2, 3])
        if c1.button("View recommendations"):
            ui.goto("recommendations")
        hours = c3.number_input("Study hours per week", min_value=2, max_value=40,
                                value=int(workflow.get_user(uid)["study_hours_per_week"]), step=1, key=f"hours_{aid}")
        if c2.button("Generate roadmap", type="primary"):
            try:
                rid = workflow.generate_roadmap(uid, aid, int(hours))
            except workflow.WorkflowError as exc:
                st.info(str(exc))
            else:
                st.session_state["selected_roadmap_id"] = rid
                ui.notify("Your personalised roadmap is ready.")
                ui.goto("roadmap")


def recommendations():
    ui.require_login()
    uid = ui.user_id()
    ui.page_header("Learning recommendations", "Ordered by priority. Hours are rough estimates for part-time study.")
    aid = pick_analysis(uid, "recs")
    if aid is None:
        return
    a = workflow.get_analysis(uid, aid)
    if not a["recommendations"]:
        st.success("Nothing to learn here. Every requirement for this career is already covered.")
        return
    for r in a["recommendations"]:
        with st.container(border=True):
            st.markdown(f"### {ui.esc(r['skill'])}")
            st.markdown(ui.pill(f"{r['priority']} priority", r["priority"]) + ui.pill(r["status"].capitalize(), r["status"]),
                        unsafe_allow_html=True)
            st.write(r["why"])
            st.caption(f"Learn: {r['topic']}  |  Difficulty: {r['difficulty']}  |  Estimated time: about {r['hours']} hours")
            if r["resources"]:
                for res in r["resources"]:
                    cost = "free" if res["free"] else "free to audit or paid certificate"
                    st.markdown(f"- [{res['title']}]({res['url']}) - {res['platform']}, {cost}")
            else:
                st.caption(f"No curated resource is stored for this skill yet. Check the official documentation of {r['skill']}.")


def history():
    ui.require_login()
    uid = ui.user_id()
    ui.page_header("Analysis history", "Every report you generated. Open one to review it again.")
    rows = workflow.list_analyses(uid)
    if not rows:
        st.info("No analyses yet.")
        return
    for r in rows:
        with st.container(border=True):
            c1, c2, c3, c4 = st.columns([4, 2, 1, 1])
            c1.markdown(f"**{ui.esc(r['career_name'])}**  \n{ui.esc(r['original_filename'])} - {workflow.fmt_date(r['created_at'], True)}")
            c2.markdown(f"**{r['score']:.1f}%** {ui.esc(r['category'])}  \n"
                        f"{r['existing_count']} / {r['partial_count']} / {r['missing_count']}")
            if c3.button("Open", key=f"open_{r['id']}"):
                st.session_state["selected_analysis_id"] = r["id"]
                ui.goto("report")
            if c4.button("Delete", key=f"del_{r['id']}"):
                workflow.delete_analysis(uid, r["id"])
                st.session_state.pop("selected_analysis_id", None)
                ui.notify("Analysis deleted.", "info")
                st.rerun()
