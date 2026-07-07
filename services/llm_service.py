"""
services/llm_service.py

Wrapper around Google's Gemini API via the official, unified
`google-genai` Python SDK (`from google import genai`).

This project uses Gemini instead of OpenAI. Do NOT reintroduce the
OpenAI SDK here — all model calls go through google.genai.Client.
"""

from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types

from config import GEMINI_API_KEY, GEMINI_MODEL, REQUEST_TIMEOUT_SECONDS


class LLMServiceError(Exception):
    """Raised when the LLM API call fails or returns an unusable response."""


class LLMService:
    """
    Handles all communication with Gemini via the official google-genai SDK.

    This class is intentionally minimal: one method to send a prompt and
    get back the raw text response. Higher-level parsing (e.g. JSON
    extraction) is handled by the calling service.
    """

    def __init__(
        self,
        api_key: str = GEMINI_API_KEY,
        model: str = GEMINI_MODEL,
        timeout: int = REQUEST_TIMEOUT_SECONDS,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

        # Client is created lazily (only when a key is present) so that
        # is_configured() can be checked before touching the SDK at all.
        self._client: genai.Client | None = None
        if self.api_key:
            # timeout is expressed in milliseconds via http_options.
            self._client = genai.Client(
                api_key=self.api_key,
                http_options=genai_types.HttpOptions(
                    timeout=self.timeout * 1000
                ),
            )

    def is_configured(self) -> bool:
        """Return True if an API key has been provided."""
        return bool(self.api_key)

    def generate(
        self,
        prompt: str,
        system_message: str = "You are a helpful, precise assistant.",
        temperature: float = 0.7,
        max_tokens: int = 1200,
        response_mime_type: str | None = None,
    ) -> str:
        """
        Send a prompt to Gemini and return the raw text response.

        Args:
            prompt: The user-role prompt content.
            system_message: The system instruction for the model.
            temperature: Sampling temperature.
            max_tokens: Maximum output tokens to generate.
            response_mime_type: If set to "application/json", instructs
                Gemini's native structured-output mode to return
                syntactically valid JSON only, with no markdown fences
                or surrounding prose. Strongly recommended for any
                caller that parses the response as JSON.

        Returns:
            The raw text content of the model's reply.

        Raises:
            LLMServiceError: If the API key is missing, the request
                fails (network/timeout/auth), or the response is malformed.
        """
        if not self.is_configured() or self._client is None:
            raise LLMServiceError(
                "GEMINI_API_KEY is not set (or could not be loaded from .env). "
                "Add it to your .env file to enable AI-generated questions "
                "and feedback."
            )

        config_kwargs: dict = {
            "system_instruction": system_message,
            "temperature": temperature,
            "max_output_tokens": max_tokens,
        }
        if response_mime_type:
            config_kwargs["response_mime_type"] = response_mime_type

        try:
            response = self._client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=genai_types.GenerateContentConfig(**config_kwargs),
            )

        # --- Specific google-genai SDK exceptions -------------------------
        except genai_errors.ClientError as exc:
            # ClientError covers HTTP 4xx responses (401, 403, 404, 429...).
            status_code = getattr(exc, "code", None)
            message = getattr(exc, "message", str(exc))

            if status_code in (401, 403) or "API key not valid" in str(message):
                raise LLMServiceError(
                    "Authentication with the Gemini API failed. This means "
                    "the API key was reached but rejected. Common causes: "
                    "the key is invalid, revoked, copied incompletely, or "
                    "the Generative Language API isn't enabled for it. "
                    "Double-check the key at aistudio.google.com/apikey and "
                    "regenerate it if unsure."
                ) from exc
            if status_code == 429:
                raise LLMServiceError(
                    "The Gemini API rate limit or quota was reached (429). "
                    "Check your Google AI Studio usage/limits, or wait and "
                    "try again."
                ) from exc
            if status_code == 404:
                raise LLMServiceError(
                    f"The model '{self.model}' was not found or is not "
                    "available to this key. Check GEMINI_MODEL in .env."
                ) from exc
            raise LLMServiceError(
                f"Gemini API returned a client error (status {status_code}): "
                f"{message}"
            ) from exc

        except genai_errors.ServerError as exc:
            # ServerError covers HTTP 5xx responses from Gemini's side.
            raise LLMServiceError(
                "The Gemini API is currently unavailable or encountered a "
                "server error. Please try again shortly."
            ) from exc

        except genai_errors.APIError as exc:
            # Catch-all for any other API-level error from the SDK.
            raise LLMServiceError(
                f"Gemini API request failed: {getattr(exc, 'message', exc)}"
            ) from exc

        except TimeoutError as exc:
            raise LLMServiceError(
                "The request to the Gemini API timed out. Please check "
                "your internet connection and try again."
            ) from exc

        except ConnectionError as exc:
            raise LLMServiceError(
                "Could not connect to the Gemini API. Please check your "
                "internet connection and try again."
            ) from exc

        except Exception as exc:
            # Defensive fallback for lower-level transport errors (e.g.
            # httpx.ConnectError / httpx.TimeoutException) that may not
            # subclass the exceptions above, so network issues never crash
            # the app with an unhandled traceback.
            raise LLMServiceError(
                f"Unexpected error while contacting the Gemini API: {exc}"
            ) from exc

        try:
            content = response.text
        except (AttributeError, ValueError) as exc:
            raise LLMServiceError(
                "Received an unexpected response format from the Gemini API."
            ) from exc

        if not content or not content.strip():
            raise LLMServiceError("The Gemini API returned an empty response.")

        return content
