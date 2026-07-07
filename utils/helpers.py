"""
utils/helpers.py

Small, reusable helper functions shared across the application:
JSON extraction/parsing, safe numeric conversion, and timestamp helpers.

JSON parsing here is deliberately defensive. Even when the LLM is asked
for JSON-only output, real-world responses can still include:
  - markdown code fences (```json ... ``` or ``` ... ```)
  - leading/trailing prose ("Here is the evaluation: {...}")
  - braces/brackets *inside* string values (e.g. feedback text that
    mentions Python syntax like "{}" or "[x for x in y]"), which breaks
    naive bracket-counting extraction
  - a missing closing fence if the response was truncated
  - minor formatting quirks like trailing commas or smart quotes
The functions below handle all of these cases in progressively more
tolerant stages.
"""

import json
import re
from datetime import datetime
from typing import Any, Optional


def current_timestamp() -> str:
    """Return the current local timestamp as an ISO-like string."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


_FENCE_OPEN_PATTERN = re.compile(r"^```(?:json|JSON)?\s*\n?", re.IGNORECASE)


def _strip_markdown_fences(text: str) -> str:
    """
    Remove a leading/trailing markdown code fence from text.

    Tolerates a *missing* closing fence (e.g. when the LLM response was
    cut off mid-generation), in which case only the opening fence is
    stripped and the rest of the text is returned as-is.
    """
    if text is None:
        return ""
    stripped = text.strip()
    if not stripped.startswith("```"):
        return stripped

    stripped = _FENCE_OPEN_PATTERN.sub("", stripped, count=1)
    if stripped.endswith("```"):
        stripped = stripped[: -3]
    return stripped.strip()


def _find_json_start(text: str) -> Optional[int]:
    """Return the index of the first '{' or '[' in text, or None."""
    for i, ch in enumerate(text):
        if ch in "{[":
            return i
    return None


def _scan_balanced_json(text: str, start: int) -> Optional[str]:
    """
    Scan for a balanced JSON object/array starting at `start`.

    Unlike a naive bracket counter, this is *string-aware*: it tracks
    whether it is currently inside a quoted JSON string (respecting
    backslash escapes) and ignores any '{', '}', '[', ']' characters
    that appear inside string values. This is essential because
    feedback/summary text from the LLM can legitimately contain those
    characters (e.g. "use `{}` for a dict").

    Returns:
        The balanced JSON substring, or None if the structure never
        closes (e.g. the response was truncated mid-object).
    """
    opening = text[start]
    closing = "}" if opening == "{" else "]"

    depth = 0
    in_string = False
    escape_next = False

    for i in range(start, len(text)):
        ch = text[i]

        if in_string:
            if escape_next:
                escape_next = False
            elif ch == "\\":
                escape_next = True
            elif ch == '"':
                in_string = False
            continue

        if ch == '"':
            in_string = True
            continue

        if ch in "{[":
            depth += 1
        elif ch in "}]":
            depth -= 1
            if depth == 0:
                return text[start : i + 1]

    # Never balanced out -- likely a truncated response. Let the caller
    # decide whether to attempt a repair pass on this partial text.
    return None


def extract_json_block(raw_text: str) -> Optional[str]:
    """
    Extract the first JSON object/array found inside a raw LLM response.

    Handles markdown code fences, leading/trailing prose, and braces or
    brackets that appear inside quoted string values.

    Args:
        raw_text: The raw text returned by the LLM.

    Returns:
        A string containing the extracted JSON, or None if nothing
        resembling JSON could be found or it never balances.
    """
    if not raw_text:
        return None

    text = _strip_markdown_fences(raw_text)

    start = _find_json_start(text)
    if start is None:
        return None

    return _scan_balanced_json(text, start)


def _repair_json_text(text: str) -> str:
    """
    Best-effort cleanup of common LLM JSON quirks that would otherwise
    fail strict `json.loads`. Used only as a last resort after direct
    parsing and plain extraction have both failed.

    Fixes applied:
      - smart/curly quotes -> straight quotes
      - trailing commas before a closing '}' or ']'
    """
    repaired = text
    # Normalize smart/curly quotes to straight ASCII quotes.
    repaired = (
        repaired.replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2018", "'")
        .replace("\u2019", "'")
    )
    # Remove trailing commas like `"a": 1,}` or `[1, 2,]`.
    repaired = re.sub(r",\s*([}\]])", r"\1", repaired)
    return repaired


def safe_json_loads(raw_text: str, default: Any = None) -> Any:
    """
    Safely parse JSON from a raw LLM response, trying progressively more
    tolerant strategies before giving up and returning `default`:

      1. Parse the raw text as-is.
      2. Strip markdown fences and parse.
      3. Extract the first balanced JSON object/array (string-aware,
         ignoring braces/brackets inside quoted values) and parse that.
      4. Apply a light repair pass (trailing commas, smart quotes) to
         the best candidate found and try once more.

    Args:
        raw_text: The raw text to parse.
        default: The value to return if every strategy fails.

    Returns:
        The parsed JSON object, or `default` on failure.
    """
    if not raw_text:
        return default

    fence_stripped = _strip_markdown_fences(raw_text)
    extracted = extract_json_block(raw_text)

    # Try progressively, from least to most processed. strict=False allows
    # raw control characters (e.g. an actual newline instead of the
    # escaped "\n") inside string values -- Gemini can legitimately emit
    # these in multi-line feedback text even while otherwise producing
    # syntactically well-formed JSON. Python's default strict mode would
    # reject that as "Invalid control character", even though the JSON
    # is perfectly parseable and unambiguous.
    for candidate in (raw_text.strip(), fence_stripped, extracted):
        if not candidate:
            continue
        try:
            return json.loads(candidate, strict=False)
        except (json.JSONDecodeError, TypeError):
            continue

    # Last resort: repair the best candidate we have and retry.
    best_candidate = extracted or fence_stripped
    if best_candidate:
        try:
            return json.loads(_repair_json_text(best_candidate), strict=False)
        except (json.JSONDecodeError, TypeError):
            pass

    return default


def clamp_score(value: Any, minimum: int = 0, maximum: int = 100) -> int:
    """
    Safely coerce a value to an integer score within [minimum, maximum].

    Args:
        value: The raw value (may be int, float, str, or invalid).
        minimum: Lower bound.
        maximum: Upper bound.

    Returns:
        An integer clamped to the given range. Defaults to `minimum`
        if the value cannot be converted.
    """
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return minimum
    return max(minimum, min(maximum, round(numeric)))


def is_blank(text: Optional[str]) -> bool:
    """Return True if the given text is None, empty, or whitespace-only."""
    return text is None or text.strip() == ""
