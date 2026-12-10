"""Resume upload, extracted information and the skill review editor."""
import streamlit as st

from core import ui, workflow
from services import skill_extractor


def _set_level(skill_id):
    level = "basic" if st.session_state.get(f"lvl_{skill_id}") == "Basic" else "standard"
    workflow.set_skill_level(ui.user_id(), skill_id, level)


def render():
    ui.require_login()
    uid = ui.user_id()
    ui.page_header("Resumes", "Upload a PDF or DOCX resume (max 5 MB). Each file is stored privately under your account.")

    with st.container(border=True):
        st.subheader("Upload a resume")
        uploaded = st.file_uploader("Resume file", type=["pdf", "docx"], key=f"resume_file_{st.session_state.get('uploader_n', 0)}")
        st.caption("Scanned PDFs (images of text) cannot be read because OCR is not part of this version. "
                   "Use a text-based PDF or a DOCX file.")
        if st.button("Upload and extract skills", type="primary", disabled=uploaded is None):
            try:
                with st.spinner("Reading your resume..."):
                    rid = workflow.save_resume(uid, uploaded.name, uploaded.getvalue(), nlp=skill_extractor.get_nlp())
            except workflow.WorkflowError as exc:
                st.error(str(exc))
            else:
                st.session_state["selected_resume_id"] = rid
                st.session_state["uploader_n"] = st.session_state.get("uploader_n", 0) + 1
                ui.notify("Resume uploaded. Please review the skills we found below.")
                st.rerun()

    resumes = workflow.list_resumes(uid)
    if not resumes:
        st.info("No resumes yet. Upload one to get started.")
        return
    ids = [r["id"] for r in resumes]
    preferred = st.session_state.get("selected_resume_id")
    index = ids.index(preferred) if preferred in ids else 0
    labels = {r["id"]: f"{r['original_filename']} ({r['skill_count']} skills, {workflow.fmt_date(r['uploaded_at'])})" for r in resumes}
    rid = st.selectbox("Your resumes", ids, index=index, format_func=labels.get, key=f"resume_pick_{preferred}")
    st.session_state["selected_resume_id"] = rid
    resume = workflow.get_resume(uid, rid)
    info = resume["info"]

    left, right = st.columns([2, 3])
    with left.container(border=True):
        st.subheader("Information found")
        st.caption("Only details that exist in the file are shown. Missing items are left blank, never guessed.")
        st.markdown(f"**Name:** {ui.esc(info.get('name') or 'Not found')}  \n"
                    f"**Email:** {ui.esc(info.get('email') or 'Not found')}  \n"
                    f"**Phone:** {ui.esc(info.get('phone') or 'Not found')}")
        for key, label in (("education", "Education"), ("projects", "Projects"),
                           ("certifications", "Certifications"), ("experience", "Work experience")):
            st.markdown(f"**{label}**")
            lines = info.get(key) or []
            if lines:
                st.markdown("\n".join(f"- {ui.esc(line)}" for line in lines[:6]), unsafe_allow_html=True)
            else:
                st.caption(f"No {label.lower()} section found.")

    with right.container(border=True):
        skills = workflow.resume_skills(uid, rid)
        st.subheader(f"Identified skills ({len(skills)})")
        st.caption("Remove wrong skills, mark a skill as basic level, or add what was missed. The analysis uses this list.")
        for s in skills:
            c1, c2, c3, c4 = st.columns([3, 3, 2, 1])
            tag = " (added)" if s["user_added"] else ""
            c1.markdown(f"**{ui.esc(s['name'])}**{tag}")
            c2.caption(f"{s['category']} - {ui.esc(s['evidence'][:80])}")
            c3.selectbox("Level", ["Standard", "Basic"], index=1 if s["level"] == "basic" else 0, key=f"lvl_{s['id']}",
                         label_visibility="collapsed", on_change=_set_level, args=(s["id"],))
            if c4.button("Remove", key=f"rm_{s['id']}"):
                workflow.remove_skill(uid, s["id"])
                st.rerun()
        if not skills:
            st.info("No skills were detected. Add them manually below.")
        st.divider()
        a1, a2, a3 = st.columns([3, 2, 1])
        pick = a1.selectbox("Add a skill", [""] + workflow.addable_skills(uid, rid), key=f"add_pick_{rid}_{len(skills)}")
        level = a2.selectbox("Level of new skill", ["Standard", "Basic"], key=f"add_level_{rid}_{len(skills)}")
        if a3.button("Add skill") and pick:
            try:
                name = workflow.add_skill(uid, rid, pick, "basic" if level == "Basic" else "standard")
                ui.notify(f"{name} added.")
                st.rerun()
            except workflow.WorkflowError as exc:
                st.error(str(exc))

    b1, b2, _ = st.columns([2, 2, 4])
    if b1.button("Choose career and analyse", type="primary", disabled=not workflow.resume_skills(uid, rid)):
        ui.goto("career")
    with b2.popover("Delete this resume"):
        st.write("This also deletes analyses made from it.")
        if st.button("Yes, delete", key=f"del_resume_{rid}"):
            workflow.delete_resume(uid, rid)
            st.session_state.pop("selected_resume_id", None)
            ui.notify("Resume and its analyses were deleted.", "info")
            st.rerun()
