import json
import logging
from typing import Optional, Type, TypeVar
from pydantic import BaseModel

from app.config.settings import settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class LLMClient:
    def __init__(self, model: Optional[str] = None):
        self.model_name = model or settings.LLM_MODEL
        self._client = None

    @property
    def client(self):
        if self._client is None:
            import google.generativeai as genai
            genai.configure(api_key=settings.GEMINI_API_KEY)
            self._client = genai.GenerativeModel(self.model_name)
        return self._client

    async def generate(self, prompt: str, response_model: Type[T]) -> Optional[dict]:
        if not settings.GEMINI_API_KEY:
            logger.warning("GEMINI_API_KEY not set. Skipping LLM call.")
            return None

        import asyncio
        loop = asyncio.get_running_loop()

        def _sync_generate():
            try:
                schema = response_model.model_json_schema()
                resp = self.client.generate_content(
                    prompt,
                    generation_config={
                        "response_mime_type": "application/json",
                        "response_schema": schema,
                        "temperature": 0.7,
                        "max_output_tokens": 2048,
                    },
                )
                text = resp.text.strip()
                if text.startswith("```json"):
                    text = text[7:]
                if text.endswith("```"):
                    text = text[:-3]
                return json.loads(text.strip())
            except Exception as e:
                logger.error(f"LLM generation failed: {e}")
                return None

        return await loop.run_in_executor(None, _sync_generate)

    async def generate_text(self, prompt: str) -> Optional[str]:
        if not settings.GEMINI_API_KEY:
            logger.warning("GEMINI_API_KEY not set. Skipping LLM call.")
            return None

        import asyncio

        loop = asyncio.get_running_loop()

        def _sync_generate():
            try:
                resp = self.client.generate_content(prompt)
                return resp.text.strip()
            except Exception as e:
                logger.error(f"LLM text generation failed: {e}")
                return None

        return await loop.run_in_executor(None, _sync_generate)