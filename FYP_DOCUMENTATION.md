# FYP documentation notes - CareerPilot AI

## Abstract
CareerPilot AI is a web-based career guidance system for students. It extracts text from a PDF or DOCX resume, identifies technical and
professional skills with NLP-based phrase matching against a structured skill database, compares them with the weighted required skills of
seven career profiles, and produces an explainable career-readiness score, prioritised learning recommendations, a weekly learning
roadmap and career-specific interview preparation. Progress is stored per student so reports can be revisited.

## Problem statement
Students often do not know which skills their resume lacks for a target career, what to learn first, or how ready they are. Generic advice
is not tied to their actual skills. The project provides a personalised, transparent gap analysis.

## Objectives
Extract skills from resumes; compare with career requirements; classify existing, partial and missing skills; compute a transparent score;
recommend free resources; generate a roadmap; provide interview practice; track progress.

## Scope
In scope: text-based PDF/DOCX resumes, seven careers, English-language resumes, local question bank, free learning resources, per-user accounts.
Out of scope: OCR of scanned resumes, live job-market data, paid AI APIs, employer-side features.

## Methodology
Iterative development with a Streamlit front end and SQLite: (1) scaffold and authentication, (2) resume parsing, (3) skill extraction and skill database, (4) career profiles and gap analysis,
(5) scoring, (6) recommendations and roadmap, (7) interview module and progress, (8) testing. Knowledge (skills, careers, resources, questions)
is stored in JSON files and seeded into the database so it can be edited without changing code.

## System modules
Authentication; Resume upload and parsing; Skill extraction and review; Career selection; Skill-gap analysis; Readiness scoring; Recommendations;
Roadmap; Interview preparation; Progress and history; Profile and settings; Dashboard.

## AI / NLP methodology (what is really implemented)
1. Text extraction: PyMuPDF (PDF) and python-docx (DOCX, including tables); scanned PDFs are detected and reported.
2. Pre-processing: unicode and whitespace normalisation; section detection by heading rules (Skills, Projects, Experience, Education, Certifications).
3. Skill extraction: dictionary/phrase matching with boundary-aware regular expressions over 73 canonical skills and their aliases
   (e.g. sklearn, scikit learn -> Scikit-learn), longest-match-first to avoid overlaps, duplicates merged, short ambiguous aliases (ML, AI, JS) accepted only in upper case.
4. Context rules: section source (skills list / projects / experience), mention count, and "basic / familiar with" qualifiers give a skill level and a heuristic confidence (not a probability).
5. spaCy: sentence segmentation for the evidence sentence and PERSON entities as a fallback for the name (when spaCy and its model are installed).
6. Gap analysis: rule-based comparison; "partial" means basic-level mention or a related skill defined in skills.json.
7. Career fit: TF-IDF weighting (idf learned from the seven career profiles) and cosine similarity between the student's skill vector and each career vector (scikit-learn).
8. Readiness score: Score = (sum of weight x credit / sum of weights) x 100, plus at most 5 evidence points; credits 1.0 / 0.5 / 0.4 / 0. Weights 3 critical, 2 important, 1 nice to have.
No supervised model is trained; the system is rule-based NLP with a similarity component. This should be stated honestly in the viva.

## Database description
users, resumes, extracted_skills, skill_gap_analyses, roadmaps, roadmap_tasks, user_progress, contact_messages (SQLite).
Careers, skills, learning resources and interview questions are structured JSON files in data/, so they can be edited without touching code. Every user-owned table carries user_id; every workflow function filters on it, so another student's data is never returned.
Analyses store a snapshot of results (items, recommendations) so old reports stay unchanged when profiles are edited.

## Testing summary
76 automated tests pass: 27 for the NLP/scoring services, 25 for the database and workflow layer (including isolation between users), 24 page-level smoke tests using a fake Streamlit module. 3 tests with Streamlit's real AppTest are included and must be run on a machine where Streamlit is installed (see README).
Manual checklist for the demo: register, log in, upload DOCX and PDF, edit skills, analyse three careers, generate roadmap, tick tasks, practise questions, check dashboard, log out, log in as another user and confirm no access to the first user's records.

## Limitations
Dictionary-based extraction misses skills outside the database and cannot judge proficiency beyond simple qualifiers; no OCR; scores depend on hand-configured career profiles;
learning links need periodic checking; English only; single-server SQLite.

## Future work
OCR, trained skill NER, job-posting mining to update profiles, admin panel, PDF report export, notifications, MySQL/PostgreSQL deployment.