"""Public pages: home, features, about, contact."""
import streamlit as st

from core import ui, workflow
from services import data_loader


def home():
    ui.page_header("CareerPilot AI")
    st.markdown(
        '<div class="hero"><h1>Know your skills. Plan your career.</h1>'
        "<p>Upload your resume, pick a target career and SkillCoach AI shows which skills you already have, which are missing "
        "and what to learn next, with a week-by-week roadmap and interview practice.</p></div>", unsafe_allow_html=True)
    if ui.current_user():
        if st.button("Open dashboard", type="primary"):
            ui.goto("dashboard")
    else:
        left, right, _ = st.columns([1, 1, 4])
        if left.button("Create account", type="primary"):
            ui.goto("register")
        if right.button("Log in"):
            ui.goto("login")
    st.subheader("What you get")
    cards = [("Resume analysis", "Text is extracted from PDF or DOCX and skills are found with NLP phrase matching. You can review and edit them."),
             ("Skill gap report", "Existing, partial and missing skills for your chosen career, each with an explanation."),
             ("Readiness score", "A transparent weighted score with the formula shown."),
             ("Learning roadmap", "A weekly plan built from your missing skills. Tick tasks off and continue later."),
             ("Interview prep", "Career-specific technical, conceptual and HR questions with sample answers."),
             ("Progress tracking", "Score history, finished tasks and practised questions in one place.")]
    cols = st.columns(3)
    for i, (title, text) in enumerate(cards):
        with cols[i % 3].container(border=True):
            st.markdown(f"**{title}**")
            st.write(text)
    st.subheader("Careers you can analyse")
    st.markdown(ui.chips(c["name"] for c in data_loader.careers()), unsafe_allow_html=True)


def features():
    ui.page_header("Features", "Everything below is implemented and connected to the database.")
    items = [("Resume upload", "PDF and DOCX up to 5 MB, validated and stored privately per user."),
             ("NLP skill extraction", "Text normalisation, alias-aware phrase matching over a 70+ skill database, section and basic-level detection, optional spaCy sentence evidence."),
             ("Editable skills", "Add, remove or change the level of any detected skill before analysing."),
             ("Seven career profiles", "AI Engineer, ML Engineer, Data Scientist, Data Analyst, Web Developer, Cybersecurity Analyst, Cloud Engineer."),
             ("Explainable gap analysis", "Every requirement is marked existing, partial or missing with the reason."),
             ("Career fit", "TF-IDF weighting and cosine similarity rank which career matches your skills best."),
             ("Learning recommendations", "Prioritised topics, difficulty, estimated time and links to trusted free resources."),
             ("Roadmap", "Prerequisite-aware weekly plan that adapts to your study hours."),
             ("Interview preparation", "Local question bank for every career. Reveal answers and track practice."),
             ("Progress tracking", "Readiness history, completed tasks, learned skills and practised questions.")]
    cols = st.columns(2)
    for i, (title, text) in enumerate(items):
        with cols[i % 2].container(border=True):
            st.markdown(f"**{title}**")
            st.write(text)


def about():
    ui.page_header("About CareerPilot AI")
    st.write("CareerPilot AI is a Final Year Project that helps students see the distance between the skills on their resume "
             "and the skills a target career asks for.")
    st.subheader("How it works")
    st.markdown("1. Text is extracted from your PDF or DOCX resume.\n"
                "2. Skills are found by matching your text against a structured skill database (aliases, spelling variants, context rules). "
                "spaCy is used for sentence evidence when installed.\n"
                "3. Your skills are compared with the configured profile of the career you choose. Each requirement has an importance weight.\n"
                "4. A weighted readiness score, recommendations and a roadmap are generated from the gaps.")
    st.subheader("Honest limitations")
    st.markdown("- Skill extraction is dictionary and rule based. It will miss skills that are not in the database.\n"
                "- The readiness score is an estimate against a configured profile, not a prediction of hiring.\n"
                "- Scanned (image-only) PDFs cannot be read because OCR is not implemented.")


def contact():
    ui.page_header("Contact", "Questions or feedback about the project? Your message is saved for the project team.")
    with st.form("contact_form", clear_on_submit=True):
        name = st.text_input("Your name", max_chars=100)
        email = st.text_input("Email", max_chars=120)
        message = st.text_area("Message", max_chars=3000)
        sent = st.form_submit_button("Send message", type="primary")
    if sent:
        try:
            workflow.save_contact_message(name, email, message)
            st.success("Thank you! Your message has been saved.")
        except workflow.WorkflowError as exc:
            st.error(str(exc))
