"""
services/interview_service.py

Handles interview session lifecycle: generating questions via the LLM,
creating interview records, and persisting per-question answers.
"""

from typing import Any, Optional

from database import db
from prompts.question_prompt import build_question_prompt
from services.llm_service import LLMService, LLMServiceError
from utils.helpers import current_timestamp, is_blank, safe_json_loads


class InterviewServiceError(Exception):
    """Raised when interview generation or session setup fails."""


class InterviewService:
    """Orchestrates question generation and interview session records."""

    def __init__(self, llm_service: Optional[LLMService] = None) -> None:
        self.llm_service = llm_service or LLMService()

    def generate_questions(
        self,
        role: str,
        difficulty: str,
        interview_type: str,
        num_questions: int,
    ) -> list[dict[str, str]]:
        """
        Generate a list of interview questions using the LLM.

        Args:
            role: Job role selected by the user.
            difficulty: Difficulty level.
            interview_type: Technical, Behavioral, or Mixed.
            num_questions: How many questions to generate.

        Returns:
            A list of dicts, each with "question", "category", and
            "focus_area" keys.

        Raises:
            InterviewServiceError: If generation or parsing fails.
        """
        prompt = build_question_prompt(
            role=role,
            difficulty=difficulty,
            interview_type=interview_type,
            num_questions=num_questions,
        )

        try:
            raw_response = self.llm_service.generate(
                prompt=prompt,
                system_message=(
                    "You are a senior technical interviewer. Always respond "
                    "with strict JSON only, no extra commentary."
                ),
                temperature=0.8,
                max_tokens=1500,
            )
        except LLMServiceError as exc:
            raise InterviewServiceError(str(exc)) from exc

        parsed = safe_json_loads(raw_response, default=None)
        if not isinstance(parsed, list) or not parsed:
            raise InterviewServiceError(
                "The AI returned an unexpected format while generating "
                "questions. Please try again."
            )

        questions: list[dict[str, str]] = []
        for item in parsed:
            if not isinstance(item, dict) or is_blank(item.get("question")):
                continue
            questions.append(
                {
                    "question": str(item.get("question", "")).strip(),
                    "category": str(item.get("category", "General")).strip(),
                    "focus_area": str(item.get("focus_area", "General")).strip(),
                }
            )

        if not questions:
            raise InterviewServiceError(
                "No valid questions could be parsed from the AI response."
            )

        # Trim or note if the count doesn't exactly match the request;
        # we still proceed with whatever valid questions we got.
        return questions[:num_questions] if len(questions) > num_questions else questions

    def start_interview(
        self,
        role: str,
        difficulty: str,
        interview_type: str,
        num_questions: int,
    ) -> int:
        """
        Create a new interview record in the database.

        Returns:
            The generated interview id.
        """
        return db.create_interview(
            created_at=current_timestamp(),
            role=role,
            difficulty=difficulty,
            interview_type=interview_type,
            num_questions=num_questions,
        )

    def complete_interview(self, interview_id: int) -> None:
        """Mark an interview session as completed."""
        db.update_interview_status(interview_id, "completed")

    def get_saved_answers(self, interview_id: int) -> list[dict[str, Any]]:
        """Return previously saved answers/feedback for a session as dicts."""
        rows = db.get_answers_for_interview(interview_id)
        return [dict(row) for row in rows]
