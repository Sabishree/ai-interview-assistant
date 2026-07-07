"""
prompts/feedback_prompt.py

Prompt-engineering module responsible for building the LLM prompt used
to evaluate a single candidate answer.
"""


def build_feedback_prompt(
    role: str,
    difficulty: str,
    question: str,
    answer: str,
) -> str:
    """
    Build the prompt sent to the LLM to evaluate a single answer.

    Args:
        role: The job role being interviewed for.
        difficulty: One of "Easy", "Medium", "Hard".
        question: The interview question that was asked.
        answer: The candidate's answer text.

    Returns:
        A prompt string instructing the LLM to return a strict JSON
        object with scores, feedback, strengths, and weaknesses.
    """
    prompt = f"""
You are an expert technical interviewer and evaluator grading a candidate's
response during a mock interview.

Role: {role}
Difficulty: {difficulty}

Question asked:
\"\"\"{question}\"\"\"

Candidate's answer:
\"\"\"{answer if answer.strip() else "(No answer was provided.)"}\"\"\"

Evaluate the answer on:
- Technical correctness
- Clarity of explanation
- Confidence conveyed in the writing
- Completeness of the answer

If the candidate did not provide an answer, score all categories low
and note that no answer was given, without being unnecessarily harsh.

Return ONLY a valid JSON object, nothing else (no markdown fences, no
commentary, no text before or after the JSON), following exactly this
schema:

{{
  "scores": {{
    "technical_knowledge": 0-100 integer,
    "problem_solving": 0-100 integer,
    "communication": 0-100 integer,
    "confidence": 0-100 integer
  }},
  "overall_score": 0-100 integer,
  "feedback": "string - 2-4 sentences of detailed constructive feedback",
  "strengths": ["short strength phrase", "..."],
  "weaknesses": ["short weakness phrase", "..."],
  "improvement_suggestions": ["actionable tip", "..."]
}}

If your feedback needs to reference code syntax (e.g. curly braces,
brackets, or quotes), make sure the JSON string value is still valid —
properly escaped and on a single line. Keep each list to at most 4
concise items.
""".strip()

    return prompt
