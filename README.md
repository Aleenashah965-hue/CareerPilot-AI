# CareerPilot AI - AI Skill Gap Analyzer and Career Coach (Streamlit)

Upload a resume (PDF/DOCX), find skills with NLP phrase matching, compare them with a target career, get a transparent
career-readiness score, learning recommendations, a weekly roadmap and interview practice.

## 1. Install and run (Windows)
Use Python 3.10, 3.11 or 3.12 (3.13 may lack wheels for some libraries).
```
python -m venv venv
venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```
The app opens at http://localhost:8501. The SQLite database (`skillcoach.db`) is created automatically on first run.

Optional extras (the app works without them):
```
pip install -r requirements-optional.txt
python -m spacy download en_core_web_sm
```

### Libraries, one by one
```
pip install streamlit altair PyMuPDF python-docx scikit-learn pandas numpy
pip install spacy                     # optional
python -m spacy download en_core_web_sm   # optional, needs spacy
```
| Library | Used for |
|---|---|
| streamlit, altair | web interface and charts |
| PyMuPDF | text extraction from PDF resumes |
| python-docx | text extraction from DOCX resumes |
| scikit-learn, numpy | TF-IDF weighting and cosine similarity (career fit) |
| pandas | category cross-tab for the dashboard chart |
| spacy (optional) | sentence evidence and name fallback |
Everything else (SQLite, password hashing, regex) is from the Python standard library.

## 2. Folder structure
```
app.py                      entry point, navigation (logged-out and logged-in menus)
core/    db.py              SQLite schema and helpers (sqlite3)
         auth.py            registration, login, PBKDF2 password hashing
         workflow.py        all application logic; every user-owned query filters by user_id
         ui.py              styling, flash messages, navigation helper, Altair charts
views/   public.py          Home, Features, About, Contact
         account.py         Log in, Create account, Profile, Settings
         dashboard.py  resumes.py  analysis.py  learning.py
services/                   NLP and scoring (unchanged from the Flask version, framework independent)
         resume_parser.py skill_extractor.py skill_analyzer.py readiness_scorer.py
         recommendation_engine.py roadmap_generator.py data_loader.py
data/    skills.json careers.json learning_resources.json interview_questions.json
sample_data/                sample_resume.docx / .pdf / .txt
tests/                      76 tests (see below)
.streamlit/config.toml      theme (purple/blue/white) and upload limit
uploads/                    private resume files, one folder per user
```

## 3. Pages
Logged out: Home, Features, About, Contact, Log in, Create account.
Logged in: Dashboard, Resumes (upload, review and edit skills), Career selection, Skill gap report, Recommendations,
Learning roadmap, Interview prep, Progress, Analysis history, Profile, Settings.

## 4. Testing
```
python -m unittest discover -s tests -t . -v
```
| Test file | Tests | What it covers |
|---|---|---|
| `test_services.py` | 27 | data integrity, DOCX/PDF text extraction, scanned and corrupt files, skill extraction, gap statuses, exact score formula, career fit, recommendations, roadmap order |
| `test_core.py` | 25 | register/login/hashing, upload validation, skill editing, three-career analysis, roadmap completion, interview tracking, dashboard values, **isolation between users**, account deletion, database reopen |
| `test_views.py` | 24 | every page renders with and without data, buttons and forms (login, register, upload, analysis, roadmap, history, settings, delete account), page redirects, app navigation, HTML escaping |
| `test_apptest.py` | 3 | the real app through Streamlit's AppTest (skipped when streamlit is not installed) |

**What these tests do and do not prove.** `test_views.py` runs the page code against a small fake `streamlit` module, so it
proves the page logic, database calls and redirects work. It cannot show how a page looks, and the Altair charts were not drawn.
Streamlit, Altair, PyMuPDF and spaCy could not be installed where the code was written (no internet), so PDF extraction was tested
with a fallback reader, and the real-Streamlit tests (`test_apptest.py`) have **not been run yet**. Run the full command above and
then click through the app once before your demo.

## 5. Sample data
Upload `sample_data/sample_resume.docx` (Python, HTML, CSS, NumPy, Pandas, SQL, Basic Machine Learning, Git) and analyse it for
AI Engineer, Data Scientist and Data Analyst. The three reports show different missing skills. Sample data is used only in tests
and for your demo; the dashboard shows only data saved for the logged-in student.

## 6. Differences from the Flask version
* Streamlit replaces Flask, Jinja templates, Flask-Login and CSRF code. Streamlit's own XSRF protection is enabled in `.streamlit/config.toml`.
* Charts use Altair (bundled with Streamlit) instead of Chart.js.
* Plain `sqlite3` replaces SQLAlchemy. Careers, resources and questions are read from `data/*.json` (edit the JSON to change them).
* Login lasts for the browser session; refreshing the page logs you out (a Streamlit limitation).
* The NLP/scoring `services/` folder is identical.

## 7. Troubleshooting
* `ModuleNotFoundError` - activate the venv and run `pip install -r requirements.txt`.
* PDF says "No readable text" - it is a scan. OCR is not implemented; use a text PDF or a DOCX file.
* spaCy model missing - run `python -m spacy download en_core_web_sm`, or ignore it; the regex fallback is used.
* Page looks unstyled - hard refresh the browser (Ctrl+F5).
* Learning links were only checked for format (no internet during development). Open each link once before your demo.
* To reset everything, stop the app and delete `skillcoach.db` and the contents of `uploads/`.

## 8. Future enhancements
OCR for scanned resumes, trained skill NER, job-posting based profiles, admin screen for careers, persistent login (cookies), PDF report export, PostgreSQL/MySQL deployment.