"""
app.py

Main Streamlit entry point for the AI Interview Assistant.

Pages:
    - Home: project intro and "Start Interview" call to action.
    - Setup: role, difficulty, question count, and interview type selection.
    - Interview: one-question-at-a-time flow with AI feedback per answer.
    - Report: final AI-generated report for a completed session.
    - History: browse previously completed interview sessions.
"""

import streamlit as st

from config import (
    APP_DESCRIPTION,
    APP_TITLE,
    DIFFICULTY_LEVELS,
    INTERVIEW_TYPES,
    JOB_ROLES,
    GEMINI_MODEL,
    QUESTION_COUNT_OPTIONS,
    SCORE_CATEGORY_LABELS,
    debug_api_key_status,
)
from database import db
from services.feedback_service import FeedbackService, FeedbackServiceError
from services.interview_service import InterviewService, InterviewServiceError
from utils.helpers import is_blank, safe_json_loads

# ---------------------------------------------------------------------------
# Page configuration & one-time setup
# ---------------------------------------------------------------------------
st.set_page_config(page_title=APP_TITLE, page_icon="🎤", layout="wide")

db.init_db()

interview_service = InterviewService()
feedback_service = FeedbackService()


def _init_session_state() -> None:
    """Initialize all Streamlit session_state keys used by the app."""
    defaults = {
        "page": "Home",
        "role": JOB_ROLES[0],
        "difficulty": DIFFICULTY_LEVELS[0],
        "interview_type": INTERVIEW_TYPES[0],
        "num_questions": QUESTION_COUNT_OPTIONS[0],
        "interview_id": None,
        "questions": [],
        "current_index": 0,
        "answers_cache": {},
        "current_evaluation": None,
        "final_report": None,
        "error_message": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


_init_session_state()


def go_to(page: str) -> None:
    """Navigate to a given page and clear any stale error message."""
    st.session_state.page = page
    st.session_state.error_message = None


def reset_interview_state() -> None:
    """Clear all state related to an in-progress or completed interview."""
    st.session_state.interview_id = None
    st.session_state.questions = []
    st.session_state.current_index = 0
    st.session_state.answers_cache = {}
    st.session_state.current_evaluation = None
    st.session_state.final_report = None


# ---------------------------------------------------------------------------
# Sidebar navigation
# ---------------------------------------------------------------------------
with st.sidebar:
    st.title("🎤 " + APP_TITLE)
    st.caption("AI-powered mock interview practice")
    st.divider()

    nav_choice = st.radio(
        "Navigate",
        options=["Home", "Setup", "Interview", "Report", "History"],
        index=["Home", "Setup", "Interview", "Report", "History"].index(
            st.session_state.page
        ),
        label_visibility="collapsed",
    )
    if nav_choice != st.session_state.page:
        go_to(nav_choice)

    st.divider()
    if st.button("🔄 Start New Interview", use_container_width=True):
        reset_interview_state()
        go_to("Setup")
        st.rerun()

    st.caption(
        "Tip: set your `GEMINI_API_KEY` in a `.env` file before generating "
        "questions or feedback."
    )

    with st.expander("🔧 API Key Debug Info"):
        st.code(debug_api_key_status(), language=None)
        st.caption(f"Model configured: `{GEMINI_MODEL}`")
        st.caption(
            "This never shows your full key. If it says NOT SET, your "
            ".env file isn't being found or the variable name is wrong."
        )


# ---------------------------------------------------------------------------
# Page: Home
# ---------------------------------------------------------------------------
def render_home() -> None:
    st.title(APP_TITLE)
    st.write(APP_DESCRIPTION)

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Job Roles", len(JOB_ROLES))
    with col2:
        st.metric("Difficulty Levels", len(DIFFICULTY_LEVELS))
    with col3:
        st.metric("Interview Types", len(INTERVIEW_TYPES))

    st.divider()
    st.subheader("How it works")
    st.markdown(
        """
        1. **Setup** — choose your target role, difficulty, interview type,
           and number of questions.
        2. **Interview** — answer AI-generated questions one at a time,
           with instant feedback and scoring after each answer.
        3. **Report** — receive a full AI-generated summary: strengths,
           weaknesses, and an improvement plan.
        4. **History** — revisit any past interview session anytime.
        """
    )

    st.divider()
    if st.button("🚀 Start Interview", type="primary", use_container_width=True):
        reset_interview_state()
        go_to("Setup")
        st.rerun()


# ---------------------------------------------------------------------------
# Page: Setup
# ---------------------------------------------------------------------------
def render_setup() -> None:
    st.title("Interview Setup")
    st.write("Configure your mock interview session.")

    with st.form("setup_form"):
        col1, col2 = st.columns(2)
        with col1:
            role = st.selectbox("Job Role", JOB_ROLES, index=JOB_ROLES.index(st.session_state.role))
            difficulty = st.selectbox(
                "Difficulty",
                DIFFICULTY_LEVELS,
                index=DIFFICULTY_LEVELS.index(st.session_state.difficulty),
            )
        with col2:
            interview_type = st.selectbox(
                "Interview Type",
                INTERVIEW_TYPES,
                index=INTERVIEW_TYPES.index(st.session_state.interview_type),
            )
            num_questions = st.selectbox(
                "Number of Questions",
                QUESTION_COUNT_OPTIONS,
                index=QUESTION_COUNT_OPTIONS.index(st.session_state.num_questions),
            )

        submitted = st.form_submit_button(
            "Generate Questions & Start", type="primary", use_container_width=True
        )

    if submitted:
        st.session_state.role = role
        st.session_state.difficulty = difficulty
        st.session_state.interview_type = interview_type
        st.session_state.num_questions = num_questions

        with st.spinner("Generating your interview questions..."):
            try:
                questions = interview_service.generate_questions(
                    role=role,
                    difficulty=difficulty,
                    interview_type=interview_type,
                    num_questions=num_questions,
                )
                interview_id = interview_service.start_interview(
                    role=role,
                    difficulty=difficulty,
                    interview_type=interview_type,
                    num_questions=len(questions),
                )
            except InterviewServiceError as exc:
                st.session_state.error_message = str(exc)
            else:
                reset_interview_state()
                st.session_state.interview_id = interview_id
                st.session_state.questions = questions
                st.session_state.current_index = 0
                go_to("Interview")
                st.rerun()

    if st.session_state.error_message:
        st.error(st.session_state.error_message)


# ---------------------------------------------------------------------------
# Page: Interview
# ---------------------------------------------------------------------------
def render_interview() -> None:
    st.title("Interview in Progress")

    if not st.session_state.questions or st.session_state.interview_id is None:
        st.info("No active interview session. Please start a new one from Setup.")
        if st.button("Go to Setup"):
            go_to("Setup")
            st.rerun()
        return

    questions = st.session_state.questions
    total = len(questions)
    idx = st.session_state.current_index
    idx = max(0, min(idx, total - 1))
    st.session_state.current_index = idx

    current_q = questions[idx]

    st.progress((idx + 1) / total, text=f"Question {idx + 1} of {total}")

    st.caption(
        f"**Role:** {st.session_state.role}  |  "
        f"**Difficulty:** {st.session_state.difficulty}  |  "
        f"**Type:** {st.session_state.interview_type}  |  "
        f"**Category:** {current_q.get('category', 'General')}"
    )

    with st.container(border=True):
        st.subheader(f"Q{idx + 1}. {current_q['question']}")

        answer_key = f"answer_{idx}"
        default_answer = st.session_state.answers_cache.get(idx, "")
        answer_text = st.text_area(
            "Your answer",
            value=default_answer,
            key=answer_key,
            height=180,
            placeholder="Type your answer here...",
        )
        st.session_state.answers_cache[idx] = answer_text

        submit_col, _ = st.columns([1, 3])
        with submit_col:
            evaluate_clicked = st.button(
                "✅ Submit Answer & Get Feedback",
                type="primary",
                use_container_width=True,
            )

    if evaluate_clicked:
        if is_blank(answer_text):
            st.warning(
                "You submitted an empty answer. It will be scored as such, "
                "but feel free to add a response first."
            )
        with st.spinner("Evaluating your answer..."):
            try:
                evaluation = feedback_service.evaluate_answer(
                    role=st.session_state.role,
                    difficulty=st.session_state.difficulty,
                    question=current_q["question"],
                    answer=answer_text,
                )
                feedback_service.save_answer_feedback(
                    interview_id=st.session_state.interview_id,
                    question_index=idx,
                    question=current_q["question"],
                    category=current_q.get("category", "General"),
                    focus_area=current_q.get("focus_area", "General"),
                    answer=answer_text,
                    evaluation=evaluation,
                )
            except FeedbackServiceError as exc:
                st.session_state.error_message = str(exc)
            else:
                st.session_state.current_evaluation = evaluation
                st.session_state.error_message = None

    if st.session_state.error_message:
        st.error(st.session_state.error_message)

    evaluation = st.session_state.current_evaluation
    if evaluation:
        render_feedback_block(evaluation)

    st.divider()
    nav_prev, nav_spacer, nav_next = st.columns([1, 2, 1])
    with nav_prev:
        if st.button("⬅️ Previous", disabled=(idx == 0), use_container_width=True):
            st.session_state.current_index = max(0, idx - 1)
            st.session_state.current_evaluation = None
            st.rerun()
    with nav_next:
        if idx < total - 1:
            if st.button("Next ➡️", use_container_width=True):
                st.session_state.current_index = idx + 1
                st.session_state.current_evaluation = None
                st.rerun()
        else:
            if st.button("🏁 Finish Interview", type="primary", use_container_width=True):
                finish_interview()


def render_feedback_block(evaluation: dict) -> None:
    """Render the AI evaluation for the currently displayed question."""
    st.markdown("#### 📋 AI Feedback")

    score_cols = st.columns(4)
    for col, category in zip(score_cols, evaluation["scores"].keys()):
        with col:
            st.metric(
                SCORE_CATEGORY_LABELS.get(category, category),
                f"{evaluation['scores'][category]}/100",
            )

    st.metric("Overall Score", f"{evaluation['overall_score']}/100")

    with st.expander("Detailed Feedback", expanded=True):
        st.write(evaluation["feedback"])

        col_s, col_w = st.columns(2)
        with col_s:
            st.markdown("**Strengths**")
            for item in evaluation["strengths"]:
                st.markdown(f"- ✅ {item}")
        with col_w:
            st.markdown("**Weaknesses**")
            for item in evaluation["weaknesses"]:
                st.markdown(f"- ⚠️ {item}")

        if evaluation["improvement_suggestions"]:
            st.markdown("**Improvement Suggestions**")
            for item in evaluation["improvement_suggestions"]:
                st.markdown(f"- 💡 {item}")


def finish_interview() -> None:
    """Generate the final report and navigate to the Report page."""
    with st.spinner("Generating your final report..."):
        try:
            report = feedback_service.generate_final_report(
                interview_id=st.session_state.interview_id,
                role=st.session_state.role,
                difficulty=st.session_state.difficulty,
                interview_type=st.session_state.interview_type,
            )
            interview_service.complete_interview(st.session_state.interview_id)
        except FeedbackServiceError as exc:
            st.session_state.error_message = str(exc)
        else:
            st.session_state.final_report = report
            st.session_state.error_message = None
            go_to("Report")
            st.rerun()


# ---------------------------------------------------------------------------
# Page: Report
# ---------------------------------------------------------------------------
def render_report() -> None:
    st.title("Final Interview Report")

    report = st.session_state.final_report
    if not report or st.session_state.interview_id is None:
        st.info(
            "No completed interview report available. Complete an interview "
            "first, or check History for past sessions."
        )
        if st.button("Go to History"):
            go_to("History")
            st.rerun()
        return

    st.caption(
        f"**Role:** {st.session_state.role}  |  "
        f"**Difficulty:** {st.session_state.difficulty}  |  "
        f"**Type:** {st.session_state.interview_type}"
    )

    st.metric("Total Score", f"{report['total_score']}/100")
    st.progress(report["total_score"] / 100)

    st.subheader("Overall Summary")
    st.write(report["overall_summary"])

    col_s, col_w = st.columns(2)
    with col_s:
        st.subheader("Strengths")
        for item in report["strengths"]:
            st.markdown(f"- ✅ {item}")
    with col_w:
        st.subheader("Weaknesses")
        for item in report["weaknesses"]:
            st.markdown(f"- ⚠️ {item}")

    st.subheader("Improvement Plan")
    for item in report["improvement_plan"]:
        st.markdown(f"- 💡 {item}")

    st.subheader("Recommended Next Steps")
    for item in report["recommended_next_steps"]:
        st.markdown(f"- ➡️ {item}")

    st.divider()
    st.subheader("Question-by-Question Breakdown")
    answers = interview_service.get_saved_answers(st.session_state.interview_id)
    for row in sorted(answers, key=lambda item: item["question_index"]):
        with st.expander(f"Q{row['question_index'] + 1}. {row['question']}"):
            st.write(f"**Your answer:** {row['answer'] or '(No answer provided)'}")
            st.write(f"**Score:** {row['overall_score']}/100")
            st.write(f"**Feedback:** {row['feedback']}")

    st.divider()
    if st.button("🔄 Start a New Interview", type="primary", use_container_width=True):
        reset_interview_state()
        go_to("Setup")
        st.rerun()


# ---------------------------------------------------------------------------
# Page: History
# ---------------------------------------------------------------------------
def render_history() -> None:
    st.title("Interview History")

    records = db.get_all_history()
    if not records:
        st.info("No completed interviews yet. Finish an interview to see it here.")
        return

    for record in records:
        header = (
            f"{record['role']} — {record['difficulty']} — "
            f"{record['completed_at']} — Score: {record['total_score']}/100"
        )
        with st.expander(header):
            st.write(f"**Interview Type:** {record['interview_type']}")
            st.write(f"**Overall Summary:** {record['overall_summary']}")

            col_s, col_w = st.columns(2)
            with col_s:
                st.markdown("**Strengths**")
                for item in safe_json_loads(record["strengths"], default=[]):
                    st.markdown(f"- ✅ {item}")
            with col_w:
                st.markdown("**Weaknesses**")
                for item in safe_json_loads(record["weaknesses"], default=[]):
                    st.markdown(f"- ⚠️ {item}")

            st.markdown("**Improvement Plan**")
            for item in safe_json_loads(record["improvement_plan"], default=[]):
                st.markdown(f"- 💡 {item}")

            st.markdown("**Recommended Next Steps**")
            for item in safe_json_loads(record["recommended_next_steps"], default=[]):
                st.markdown(f"- ➡️ {item}")

            answers = interview_service.get_saved_answers(record["interview_id"])
            if answers:
                st.markdown("**Questions & Answers**")
                for row in sorted(answers, key=lambda item: item["question_index"]):
                    st.write(
                        f"- Q{row['question_index'] + 1}: {row['question']} "
                        f"(Score: {row['overall_score']}/100)"
                    )


# ---------------------------------------------------------------------------
# Router
# ---------------------------------------------------------------------------
PAGES = {
    "Home": render_home,
    "Setup": render_setup,
    "Interview": render_interview,
    "Report": render_report,
    "History": render_history,
}

PAGES[st.session_state.page]()
