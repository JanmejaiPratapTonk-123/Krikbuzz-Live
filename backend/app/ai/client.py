import asyncio
import json
import logging
from typing import Any, Optional, Type, TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel

from app.core.config import get_settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class GeminiClientWrapper:
    """Async wrapper around google-genai with structured output, timeouts, and test double support."""

    def __init__(self) -> None:
        self._client: Optional[genai.Client] = None
        self._override_client: Optional[Any] = None

    def set_override_client(self, client: Optional[Any]) -> None:
        """Inject a mock/double client for isolated testing."""
        self._override_client = client

    def _get_client(self) -> Optional[genai.Client]:
        if self._override_client is not None:
            return self._override_client
        settings = get_settings()
        if not settings.has_gemini:
            return None
        if self._client is None:
            self._client = genai.Client(api_key=settings.gemini_api_key)
        return self._client

    def is_available(self) -> bool:
        return self._override_client is not None or get_settings().has_gemini

    async def generate_structured(
        self,
        prompt: str,
        system_instruction: str,
        response_schema: Type[T],
        temperature: float = 0.2,
        timeout_seconds: Optional[float] = None,
    ) -> Optional[T]:
        client = self._get_client()
        if client is None:
            return None

        settings = get_settings()
        timeout = timeout_seconds or settings.gemini_timeout_seconds

        try:
            response = await asyncio.wait_for(
                client.aio.models.generate_content(
                    model=settings.gemini_model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        response_mime_type="application/json",
                        response_schema=response_schema,
                        temperature=temperature,
                    ),
                ),
                timeout=timeout,
            )
            parsed = getattr(response, "parsed", None)
            if isinstance(parsed, response_schema):
                return parsed
            raw_text = getattr(response, "text", None)
            if not raw_text:
                return None
            data = json.loads(raw_text)
            return response_schema.model_validate(data)
        except asyncio.TimeoutError:
            logger.warning("Gemini request timed out after %.1fs", timeout)
            return None
        except Exception as exc:
            logger.warning("Gemini request failed: %s", exc)
            return None


gemini_client = GeminiClientWrapper()
