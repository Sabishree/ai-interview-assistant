"""
prompts/question_prompt.py

Prompt-engineering module responsible for building the LLM prompt used
to generate interview questions.
"""


def build_question_prompt(
    role: str,
    difficulty: str,
    interview_type: str,
    num_questions: int,
) -> str:
    """
    Build the system/user prompt sent to the LLM to generate interview
    questions.

    Args:
        role: The job role being interviewed for (e.g. "AI Developer").
        difficulty: One of "Easy", "Medium", "Hard".
        interview_type: One of "Technical", "Behavioral", "Mixed".
        num_questions: How many questions to generate.

    Returns:
        A fully formed prompt string instructing the LLM to return a
        strict JSON array of question objects.
    """
    type_guidance = {
        "Technical": (
            "Focus entirely on technical, hands-on questions relevant to the "
            "role: concepts, coding, tools, frameworks, system design, and "
            "problem solving."
        ),
        "Behavioral": (
            "Focus entirely on behavioral and situational questions that "
            "explore teamwork, communication, conflict resolution, "
            "ownership, and past experience relevant to the role."
        ),
        "Mixed": (
            "Blend technical questions with behavioral/situational "
            "questions, roughly balancing both categories."
        ),
    }.get(interview_type, "Ask a balanced mix of relevant questions.")

    prompt = f"""
You are a senior technical interviewer preparing questions for a candidate.

Role being interviewed for: {role}
Difficulty level: {difficulty}
Interview type: {interview_type}
Number of questions required: {num_questions}

Instructions:
- {type_guidance}
- Questions must be appropriate for the "{difficulty}" difficulty level.
- Questions must be clear, unambiguous, and answerable in a spoken or
  written interview response (no multi-hour take-home tasks).
- Do not repeat similar questions.
- Number them implicitly through array order only (no "Q1:" prefixes in
  the text itself).

Return ONLY a valid JSON array with exactly {num_questions} items, and
nothing else (no markdown fences, no commentary). Each item must follow
this exact schema:

[
  {{
    "question": "string - the interview question text",
    "category": "string - e.g. Technical, Behavioral, Coding, System Design",
    "focus_area": "string - short topic tag, e.g. Python, SQL, Communication"
  }}
]
""".strip()

    return prompt
