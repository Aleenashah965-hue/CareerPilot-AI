# 🚀 CareerPilot AI
### AI-Powered Skill Gap Analyzer & Career Coach

**Analyze Your Skills. Discover Your Potential. Build Your Future.**

An intelligent AI-based career guidance platform that analyzes resumes, identifies skill gaps, evaluates career readiness, and generates personalized learning roadmaps using Natural Language Processing, Machine Learning techniques, and data-driven analysis.

<p align="center">

🌐 **Live Demo:** [Launch CareerPilot AI](YOUR_ACTUAL_STREAMLIT_APP_URL)

💻 **GitHub:** [CareerPilot AI Repository](https://github.com/Aleenashah965-hue/CareerPilot-AI)

</p>

---

## 🎓 Academic Project Information

| Detail | Information |
|---|---|
| Project Name | CareerPilot AI |
| Project Type | Semester Project |
| Subject | Programming for AI |
| Degree Program | BS Computer Science |
| Project Domain | Artificial Intelligence & Career Guidance |
| Programming Language | Python |
| Framework | Streamlit |
| Database | SQLite |

### 👩‍💻 Project Team

Developed collaboratively by:

- **Aleena Shah**
- **Wareesha Ahmad**
- **Maham Arif**

---

## 📌 1. Project Overview

CareerPilot AI is an intelligent career development platform designed to help students and job seekers understand their technical skills, identify missing competencies, and prepare for their desired professional careers.

Students often struggle to understand which technical skills are required for a particular career, what they are missing, and what they should learn next.

CareerPilot AI addresses this problem through personalized resume analysis and career guidance.

The system extracts skills from uploaded resumes, compares them against career-specific requirements, calculates an explainable career-readiness score, and generates personalized learning recommendations.

**Main Goal:** Bridge the gap between academic learning and industry skill requirements through intelligent, data-driven career guidance.

---

## ✨ 2. Key Features

| Feature | Description |
|---|---|
| 📄 Resume Upload | Upload resumes in PDF and DOCX formats. |
| 🧠 NLP Skill Extraction | Identify technical and professional skills using phrase matching. |
| 🎯 Career Selection | Choose from seven predefined career profiles. |
| 📊 Skill Gap Analysis | Identify existing, partial, and missing skills. |
| 📈 Career Readiness Score | Calculate an explainable readiness percentage. |
| 🔍 Career Fit Analysis | Compare student skills with career profiles using TF-IDF and Cosine Similarity. |
| 💡 Learning Recommendations | Receive prioritized learning resources for missing skills. |
| 🗓️ Weekly Roadmap | Generate a structured skill-development plan. |
| 🎤 Interview Preparation | Practice career-specific interview questions. |
| 📋 Interactive Dashboard | Monitor skills, progress, and analysis history. |
| 🔐 User Authentication | Registration, login, and secure password hashing. |
| 📁 Resume Management | Review and edit extracted skills. |
| 📈 Progress Tracking | Save roadmap progress and revisit previous analyses. |

---

## 🎯 3. Available Career Paths

CareerPilot AI supports seven career profiles.

| Career | Description |
|---|---|
| AI Engineer | Designs, builds, and deploys AI systems, ML/DL models, NLP and vision pipelines. |
| Machine Learning Engineer | Builds, evaluates, and productionizes machine learning models. |
| Data Scientist | Extracts insights from data using statistics, ML, and visualization. |
| Data Analyst | Converts business data into reports and dashboards. |
| Web Developer | Builds responsive, database-backed websites and web applications. |
| Cybersecurity Analyst | Monitors, detects, and responds to security threats and vulnerabilities. |
| Cloud Engineer | Designs, deploys, and operates cloud infrastructure. |

---

## 🖥️ 4. Application Workflow

The application follows a structured resume-to-career development process.

```text
       USER REGISTRATION & LOGIN
                  |
                  ▼
             RESUME UPLOAD
               PDF / DOCX
                  |
                  ▼
          RESUME TEXT EXTRACTION
                  |
                  ▼
           TEXT PREPROCESSING
                  |
                  ▼
           NLP SKILL EXTRACTION
                  |
                  ▼
            CAREER SELECTION
                  |
                  ▼
            SKILL GAP ANALYSIS
                  |
                  ▼
          CAREER FIT COMPARISON
                  |
                  ▼
          CAREER READINESS SCORE
                  |
                  ▼
       PERSONALIZED RECOMMENDATIONS
                  |
                  ▼
           WEEKLY LEARNING ROADMAP
                  |
                  ▼
           INTERVIEW PREPARATION
                  |
                  ▼
            PROGRESS TRACKING
```

---

## 🧠 5. AI & NLP Methodology

CareerPilot AI combines NLP-based text processing, rule-based skill identification, and machine-learning similarity techniques.

### 5.1 Resume Text Extraction

- **PyMuPDF:** Extracts text from PDF resumes.
- **python-docx:** Extracts text from DOCX resumes, including tables.
- Detects scanned PDFs that do not contain readable text.

### 5.2 Text Preprocessing

Extracted resume text is processed through:

- Unicode normalization.
- Whitespace normalization.
- Resume section detection.
- Heading-based identification of Skills, Projects, Experience, Education, and Certifications.

### 5.3 NLP-Based Skill Extraction

The system uses dictionary-based phrase matching against **73 canonical skills and their aliases**.

Key techniques include:

- Boundary-aware regular expressions.
- Longest-match-first extraction.
- Alias normalization.
- Duplicate skill removal.
- Context-based skill identification.
- Skill-level and heuristic confidence estimation.

Example:

| Resume Mention | Canonical Skill |
|---|---|
| sklearn | Scikit-learn |
| scikit learn | Scikit-learn |
| pandas | Pandas |
| Python programming | Python |

Short ambiguous aliases such as ML, AI, and JS are accepted only in uppercase.

### 5.4 Context-Based Analysis

The system considers:

- Resume section where a skill appears.
- Number of skill mentions.
- Basic or familiar-with qualifiers.
- Evidence sentences.
- Related skills defined in the skill database.

spaCy optionally provides sentence segmentation and PERSON entity recognition as a fallback for name extraction.

### 5.5 Career Fit Using Machine Learning

Scikit-learn is used for:

- TF-IDF vectorization.
- Inverse document frequency weighting.
- Cosine similarity.
- Career-fit comparison.

The system compares the student's extracted skills against seven predefined career profiles.

### 5.6 Career Readiness Scoring

Career readiness is calculated using a weighted skill-matching formula.

**Readiness Score:**

\[
\text{Score} =
\left(
\frac{\sum (w_i \times c_i)}
{\sum w_i}
\right)\times 100
+\text{Evidence Points}
\]

Where:

- \(w_i\) = Importance weight of a required skill.
- \(c_i\) = Skill matching credit.
- Evidence points = Additional points based on available resume evidence, capped at 5.

**Skill importance weights:**

| Importance | Weight |
|---|---:|
| Critical | 3 |
| Important | 2 |
| Nice to Have | 1 |

**Skill matching credits:**

| Skill Status | Credit |
|---|---:|
| Existing | 1.0 |
| Partial | 0.5 |
| Related | 0.4 |
| Missing | 0 |

The scoring method is transparent and explainable rather than relying on an unexplained prediction.

**Important AI Methodology Note:** The current system uses rule-based NLP and a TF-IDF/Cosine Similarity component. It does not train a supervised machine-learning model.

---

## 🛠️ 6. Technology Stack

| Category | Technologies |
|---|---|
| Programming Language | Python |
| Frontend & UI | Streamlit |
| Data Analysis | Pandas, NumPy |
| Machine Learning | Scikit-learn |
| NLP | Phrase Matching, Regular Expressions, spaCy (Optional) |
| Text Extraction | PyMuPDF, python-docx |
| Data Visualization | Altair |
| Database | SQLite |
| Authentication | PBKDF2 Password Hashing |
| Development Environment | Visual Studio Code |
| Version Control | Git & GitHub |

---

## 📂 7. Project Architecture

```text
CareerPilot-AI/
│
├── app.py
├── requirements.txt
├── requirements-optional.txt
├── README.md
│
├── core/
│   ├── db.py
│   ├── auth.py
│   ├── workflow.py
│   └── ui.py
│
├── views/
│   ├── public.py
│   ├── account.py
│   ├── dashboard.py
│   ├── resumes.py
│   ├── analysis.py
│   └── learning.py
│
├── services/
│   ├── resume_parser.py
│   ├── skill_extractor.py
│   ├── skill_analyzer.py
│   ├── readiness_scorer.py
│   ├── recommendation_engine.py
│   ├── roadmap_generator.py
│   └── data_loader.py
│
├── data/
│   ├── skills.json
│   ├── careers.json
│   ├── learning_resources.json
│   └── interview_questions.json
│
├── sample_data/
│   ├── sample_resume.docx
│   ├── sample_resume.pdf
│   └── sample_resume.txt
│
├── tests/
│   ├── test_services.py
│   ├── test_core.py
│   ├── test_views.py
│   └── test_apptest.py
│
├── uploads/
│
└── .streamlit/
    └── config.toml
```

### Main Modules

- **core/** – Authentication, database operations, and workflow management.
- **views/** – User interface and application pages.
- **services/** – Resume parsing, NLP extraction, scoring, and recommendations.
- **data/** – Structured career profiles, skills, learning resources, and questions.
- **tests/** – Automated testing and application validation.

---

## 🗄️ 8. Database Design

CareerPilot AI uses SQLite for storing user accounts, resumes, analyses, and learning progress.

### Database Tables

| Table | Purpose |
|---|---|
| users | Stores user account information. |
| resumes | Stores uploaded resume records. |
| extracted_skills | Stores extracted and reviewed skills. |
| skill_gap_analyses | Stores career analysis reports. |
| roadmaps | Stores personalized learning roadmaps. |
| roadmap_tasks | Stores individual roadmap tasks. |
| user_progress | Tracks completed learning activities. |
| contact_messages | Stores contact form messages. |

### Data Management

- Career profiles and skill information are maintained in JSON files.
- Structured JSON data is seeded into the database.
- User-owned database records are filtered using user_id.
- Analysis reports store snapshots of results so previous reports remain unchanged when career profiles are edited.

---

## 🔐 9. Security & Privacy

Security measures implemented in the system include:

- PBKDF2-based password hashing.
- User-specific database queries.
- Resume upload validation.
- User-specific resume storage folders.
- Streamlit XSRF protection.
- Isolation between different user accounts.

**Privacy Consideration:** Public deployment requires secure and persistent file storage, appropriate access controls, and production-ready session management. Avoid uploading real personal resumes to an unsecured public demonstration environment.

---

## 🧪 10. Testing & Quality Assurance

CareerPilot AI includes automated tests covering the NLP services, database, workflow, and application pages.

### Automated Test Results

| Test Module | Tests Passed | Coverage |
|---|---:|---|
| test_services.py | 27 | Resume parsing, extraction, analysis, scoring, recommendations |
| test_core.py | 25 | Authentication, database, user isolation, progress |
| test_views.py | 24 | Page rendering, forms, navigation, application logic |
| **Total** | **76** | **Core automated test suite** |

Three additional real Streamlit AppTest cases are included and should be run on a machine with Streamlit installed.

### Run Tests

```bash
python -m unittest discover -s tests -t . -v
```

### Manual Demo Checklist

- Register a new account.
- Log in successfully.
- Upload DOCX and PDF resumes.
- Review and edit extracted skills.
- Analyze different career profiles.
- Generate learning recommendations.
- Generate a weekly roadmap.
- Complete roadmap tasks.
- Practice interview questions.
- Review dashboard and analysis history.
- Log out and test another user account.
- Confirm that user records remain isolated.

---

## ⚙️ 11. Installation & Setup

### Prerequisites

- Python 3.10, 3.11, or 3.12.
- Visual Studio Code.
- Git.
- Internet connection for dependency installation.

### Step 1: Clone the Repository

```bash
git clone https://github.com/Aleenashah965-hue/CareerPilot-AI.git
```

### Step 2: Navigate to the Project

```bash
cd CareerPilot-AI
```

### Step 3: Create a Virtual Environment

```bash
python -m venv venv
```

### Step 4: Activate Virtual Environment

**Windows PowerShell:**

```powershell
venv\Scripts\activate
```

### Step 5: Upgrade pip

```bash
python -m pip install --upgrade pip
```

### Step 6: Install Requirements

```bash
pip install -r requirements.txt
```

### Step 7: Run the Application

```bash
streamlit run app.py
```

The application will open at:

```text
http://localhost:8501
```

### Optional spaCy Installation

```bash
pip install -r requirements-optional.txt
python -m spacy download en_core_web_sm
```

spaCy is optional. The system supports a regex-based fallback when it is unavailable.

---

## 📊 12. Sample Resume & Career Analysis

A sample resume is provided in:

`sample_data/sample_resume.docx`

It contains example skills including:

- Python
- HTML and CSS
- NumPy
- Pandas
- SQL
- Basic Machine Learning
- Git

Use this sample resume to analyze different career paths and compare their skill requirements.

---

## ⚠️ 13. Limitations

The current version has the following limitations:

- Skill extraction depends on the predefined skill dictionary.
- Skills outside the database may not be detected.
- Skill proficiency is estimated through simple context and qualifiers.
- OCR for scanned resumes is not implemented.
- Career-readiness scores depend on manually configured career profiles.
- Learning resource links require periodic verification.
- English-language resumes are supported.
- SQLite is intended for the current single-server application setup.
- Live job-market data is not integrated.

---

## 🚀 14. Future Enhancements

| Enhancement | Description |
|---|---|
| OCR Integration | Extract information from scanned resumes. |
| Trained Skill NER | Improve skill recognition using trained NLP models. |
| Job Posting Analysis | Update career requirements using job descriptions. |
| Admin Dashboard | Manage careers, skills, and learning resources. |
| PDF Report Export | Generate downloadable career assessment reports. |
| PostgreSQL / MySQL | Support scalable database deployment. |
| Notifications | Remind users about learning activities. |
| Advanced Career Assistant | Provide more personalized career guidance. |

---

## 🎯 15. Project Objective

CareerPilot AI aims to make career planning more structured, transparent, and data-driven.

By combining programming, NLP, Machine Learning techniques, and database management, the platform helps students understand their current abilities, discover missing competencies, and build a clear learning path toward their professional goals.

**From Academic Skills to Industry Readiness — One Step at a Time.**

---

## 👩‍💻 16. Project Contributors

**CareerPilot AI – AI-Powered Skill Gap Analyzer & Career Coach**

**Semester Project | Programming for AI**

**Developed By:**

1. Aleena Shah
2. Wareesha Ahmad
3. Maham Arif

**Technologies:** Python | Streamlit | NLP | Scikit-learn | SQLite

---

<p align="center">

### 🚀 CareerPilot AI

**Analyze. Improve. Achieve.**

*Turning Skills into Career Opportunities with Artificial Intelligence.*

</p>
