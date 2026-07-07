"""
services/feedback_service.py

Handles AI evaluation of individual answers and generation of the final
interview summary report.
"""

from typing import Any, Optional

from config import SCORE_CATEGORIES
from database import db
from prompts.feedback_prompt import build_feedback_prompt
from prompts.summary_prompt import build_summary_prompt
from services.llm_service import LLMService, LLMServiceError
from utils.helpers import clamp_score, current_timestamp, safe_json_loads


class FeedbackServiceError(Exception):
    """Raised when answer evaluation or summary generation fails."""


class FeedbackService:
    """Orchestrates AI evaluation of answers and final report generation."""

    def __init__(self, llm_service: Optional[LLMService] = None) -> None:
        self.llm_service = llm_service or LLMService()

    def evaluate_answer(
        self,
        role: str,
        difficulty: str,
        question: str,
        answer: str,
    ) -> dict[str, Any]:
        """
        Evaluate a single candidate answer using the LLM.

        Returns:
            A dict with keys: scores (dict), overall_score (int),
            feedback (str), strengths (list[str]), weaknesses (list[str]),
            improvement_suggestions (list[str]).

        Raises:
            FeedbackServiceError: If evaluation or parsing fails.
        """
        prompt = build_feedback_prompt(
            role=role, difficulty=difficulty, question=question, answer=answer
        )

        try:
            raw_response = self.llm_service.generate(
                prompt=prompt,
                system_message=(
                    "You are an expert interview evaluator. Always respond "
                    "with strict JSON only, no extra commentary."
                ),
                temperature=0.4,
                max_tokens=1500,
                response_mime_type="application/json",
            )
        except LLMServiceError as exc:
            raise FeedbackServiceError(str(exc)) from exc

        parsed = safe_json_loads(raw_response, default=None)
        if not isinstance(parsed, dict):
            snippet = raw_response.strip().replace("\n", " ")[:200]
            raise FeedbackServiceError(
                "The AI returned an unexpected format while evaluating the "
                f"answer. Please try again. (Raw response start: {snippet!r})"
            )

        raw_scores = parsed.get("scores", {}) if isinstance(parsed.get("scores"), dict) else {}
        scores = {
            category: clamp_score(raw_scores.get(category, 0))
            for category in SCORE_CATEGORIES
        }
        overall_score = clamp_score(
            parsed.get("overall_score", sum(scores.values()) / max(len(scores), 1))
        )

        return {
            "scores": scores,
            "overall_score": overall_score,
            "feedback": str(parsed.get("feedback", "")).strip()
            or "No detailed feedback was generated.",
            "strengths": _as_string_list(parsed.get("strengths")),
            "weaknesses": _as_string_list(parsed.get("weaknesses")),
            "improvement_suggestions": _as_string_list(
                parsed.get("improvement_suggestions")
            ),
        }

    def save_answer_feedback(
        self,
        interview_id: int,
        question_index: int,
        question: str,
        category: str,
        focus_area: str,
        answer: str,
        evaluation: dict[str, Any],
    ) -> None:
        """Persist an evaluated answer to the database."""
        db.save_answer(
            interview_id=interview_id,
            question_index=question_index,
            question=question,
            category=category,
            focus_area=focus_area,
            answer=answer,
            feedback=evaluation["feedback"],
            scores=evaluation["scores"],
            overall_score=evaluation["overall_score"],
            strengths=evaluation["strengths"],
            weaknesses=evaluation["weaknesses"],
            improvement_suggestions=evaluation["improvement_suggestions"],
        )

    def generate_final_report(
        self,
        interview_id: int,
        role: str,
        difficulty: str,
        interview_type: str,
    ) -> dict[str, Any]:
        """
        Generate and persist the final interview report based on all
        saved answers for the session.

        Returns:
            A dict with the final report fields.

        Raises:
            FeedbackServiceError: If generation or parsing fails.
        """
        saved_answers = [dict(row) for row in db.get_answers_for_interview(interview_id)]
        if not saved_answers:
            raise FeedbackServiceError(
                "No answers were recorded for this interview, so a final "
                "report cannot be generated."
            )

        qa_pairs = []
        for row in saved_answers:
            qa_pairs.append(
                {
                    "question": row.get("question", ""),
                    "answer": row.get("answer", ""),
                    "overall_score": row.get("overall_score", 0),
                    "strengths": safe_json_loads(row.get("strengths"), default=[]),
                    "weaknesses": safe_json_loads(row.get("weaknesses"), default=[]),
                }
            )

        prompt = build_summary_prompt(
            role=role,
            difficulty=difficulty,
            interview_type=interview_type,
            qa_feedback_pairs=qa_pairs,
        )

        try:
            raw_response = self.llm_service.generate(
                prompt=prompt,
                system_message=(
                    "You are an expert interview coach. Always respond "
                    "with strict JSON only, no extra commentary."
                ),
                temperature=0.5,
                max_tokens=1500,
                response_mime_type="application/json",
            )
        except LLMServiceError as exc:
            raise FeedbackServiceError(str(exc)) from exc

        parsed = safe_json_loads(raw_response, default=None)
        if not isinstance(parsed, dict):
            snippet = raw_response.strip().replace("\n", " ")[:200]
            raise FeedbackServiceError(
                "The AI returned an unexpected format while generating the "
                f"final report. Please try again. (Raw response start: {snippet!r})"
            )

        average_score = round(
            sum(item["overall_score"] for item in qa_pairs) / len(qa_pairs)
        )

        report = {
            "overall_summary": str(parsed.get("overall_summary", "")).strip()
            or "No summary was generated.",
            "total_score": clamp_score(parsed.get("total_score", average_score)),
            "strengths": _as_string_list(parsed.get("strengths")),
            "weaknesses": _as_string_list(parsed.get("weaknesses")),
            "improvement_plan": _as_string_list(parsed.get("improvement_plan")),
            "recommended_next_steps": _as_string_list(
                parsed.get("recommended_next_steps")
            ),
        }

        db.save_history(
            interview_id=interview_id,
            completed_at=current_timestamp(),
            role=role,
            difficulty=difficulty,
            interview_type=interview_type,
            total_score=report["total_score"],
            overall_summary=report["overall_summary"],
            strengths=report["strengths"],
            weaknesses=report["weaknesses"],
            improvement_plan=report["improvement_plan"],
            recommended_next_steps=report["recommended_next_steps"],
        )

        return report


def _as_string_list(value: Any) -> list[str]:
    """Coerce an arbitrary JSON value into a clean list of strings."""
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()]
