"""
prompts/summary_prompt.py

Prompt-engineering module responsible for building the LLM prompt used
to generate the final interview report/summary.
"""

import json


def build_summary_prompt(
    role: str,
    difficulty: str,
    interview_type: str,
    qa_feedback_pairs: list[dict],
) -> str:
    """
    Build the prompt sent to the LLM to generate the final interview
    summary report.

    Args:
        role: The job role being interviewed for.
        difficulty: One of "Easy", "Medium", "Hard".
        interview_type: One of "Technical", "Behavioral", "Mixed".
        qa_feedback_pairs: A list of dicts, each containing "question",
            "answer", "overall_score", "strengths", and "weaknesses"
            for a single answered question.

    Returns:
        A prompt string instructing the LLM to return a strict JSON
        object summarizing the full interview.
    """
    condensed = [
        {
            "question": item.get("question", ""),
            "overall_score": item.get("overall_score", 0),
            "strengths": item.get("strengths", []),
            "weaknesses": item.get("weaknesses", []),
        }
        for item in qa_feedback_pairs
    ]

    prompt = f"""
You are an expert interview coach producing a final report for a candidate
after a complete mock interview session.

Role: {role}
Difficulty: {difficulty}
Interview type: {interview_type}
Number of questions answered: {len(qa_feedback_pairs)}

Per-question results (question, score out of 100, strengths, weaknesses):
{json.dumps(condensed, indent=2)}

Based on this full session, produce a holistic final report. Consider
overall trends across questions, not just individual scores.

Return ONLY a valid JSON object, nothing else (no markdown fences, no
commentary), following exactly this schema:

{{
  "overall_summary": "string - 3-5 sentence holistic summary of performance",
  "total_score": 0-100 integer,
  "strengths": ["short strength phrase", "..."],
  "weaknesses": ["short weakness phrase", "..."],
  "improvement_plan": ["actionable improvement step", "..."],
  "recommended_next_steps": ["concrete next step or resource", "..."]
}}

Keep each list to at most 5 concise items.
""".strip()

    return prompt
