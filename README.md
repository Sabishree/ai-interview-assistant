# AI Interview Assistant

An AI-powered mock interview application built with **Python** and **Streamlit**.
Pick a job role and difficulty, answer AI-generated interview questions one at a
time, and get instant AI feedback, scores, strengths, weaknesses, and an
improvement plan — with full interview history saved locally in SQLite.

Built as a portfolio project to demonstrate practical skills in Python,
prompt engineering, LLM/REST API integration, SQLite, JSON, modular
application architecture, and clean coding practices.

---

## Features

- 🎯 **Role-based practice** across 6 roles: AI Developer, Python Developer,
  Data Analyst, Machine Learning Engineer, Generative AI Engineer, Backend
  Python Developer.
- 🎚️ **Configurable sessions**: Easy / Medium / Hard difficulty, 5 / 10 / 15
  questions, and Technical / Behavioral / Mixed interview types.
- 🤖 **AI-generated questions** tailored to role, difficulty, and type.
- 📝 **One-question-at-a-time flow** with progress bar, question counter,
  and Previous/Next navigation.
- 📊 **AI evaluation per answer**: technical correctness, clarity, confidence,
  and completeness, scored 0–100 across four categories plus an overall score.
- ✅❌ **Strengths, weaknesses, and improvement suggestions** generated for
  every answer.
- 📄 **Final AI-generated report**: overall summary, total score, strengths,
  weaknesses, improvement plan, and recommended next steps.
- 🗄️ **Interview history** stored in SQLite and browsable at any time.
- 🛡️ **Robust error handling** for API failures, empty answers, network
  issues, database errors, and malformed AI responses.
- 🎨 Clean, professional Streamlit UI with cards, metrics, progress bars, and
  expandable feedback sections.

---

## Architecture

```
ai-interview-assistant/
├── app.py                     # Streamlit UI and page routing
├── config.py                  # Environment variables & app-wide constants
├── requirements.txt
├── README.md
├── .env.example
├── database/
│   └── db.py                  # SQLite schema + CRUD functions
├── services/
│   ├── llm_service.py         # OpenAI-compatible REST API wrapper
│   ├── interview_service.py   # Question generation & session lifecycle
│   └── feedback_service.py    # Answer evaluation & final report generation
├── prompts/
│   ├── question_prompt.py     # Prompt builder for question generation
│   ├── feedback_prompt.py     # Prompt builder for per-answer evaluation
│   └── summary_prompt.py      # Prompt builder for the final report
├── utils/
│   └── helpers.py             # JSON parsing, score clamping, timestamps
├── data/                      # SQLite database file lives here (gitignored)
└── assets/                    # Static assets (e.g. screenshots)
```

**Design principles:**
- Clear separation of concerns: UI (`app.py`), business logic (`services/`),
  persistence (`database/`), and prompt engineering (`prompts/`) are fully
  decoupled.
- No prompts are hardcoded inside `app.py` — every LLM prompt lives in its
  own module under `prompts/`.
- All LLM responses are requested and parsed as strict JSON, with defensive
  parsing (`utils/helpers.safe_json_loads`) to handle malformed output
  gracefully.
- The database layer exposes simple, typed CRUD functions — no ORM, kept
  intentionally simple for readability.

---

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/<your-username>/ai-interview-assistant.git
cd ai-interview-assistant
```

### 2. Create a virtual environment (recommended)

```bash
python -m venv venv
source venv/bin/activate      # On Windows: venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

---

## Setup: Environment Variables

Copy the example environment file and add your API key:

```bash
cp .env.example .env
```

Edit `.env`:

```
GEMINI_API_KEY=AIzaSy-your-key-here
GEMINI_MODEL=gemini-2.5-flash
REQUEST_TIMEOUT_SECONDS=60
```

> ⚠️ Never commit your real `.env` file. It's already excluded via
> `.gitignore`. Get a free Gemini API key at
> [aistudio.google.com/apikey](https://aistudio.google.com/apikey).

---

## Run Instructions

```bash
streamlit run app.py
```

The app will open in your browser at `http://localhost:8501`. The SQLite
database is created automatically on first run at `data/interview_assistant.db`.

---

## Screenshots

> _Add screenshots of the Home, Interview, and Report pages here._

```
assets/screenshot-home.png
assets/screenshot-interview.png
assets/screenshot-report.png
```

---

## Future Improvements

- Optional per-question timer with auto-advance.
- Voice input/output for a more realistic interview simulation.
- Exportable PDF reports.
- Multi-user support with authentication.
- Score trend charts across multiple past sessions.
- Support for custom/user-defined job roles.

---

## Tech Stack

- Python 3.11+
- Streamlit
- SQLite
- Google Gemini API (via the official `google-genai` SDK), using Gemini 2.5 Flash
- python-dotenv

---

## License

This project is licensed under the MIT License — free to use, modify, and
distribute for personal or commercial purposes.
