import os
import asyncio
from rich.console import Console
from google import genai
from Modules.Language.response import Language

class Center:
    """Central orchestrator for language (and future thinking) services.

    Responsibilities:
    - Lazy initialize Gemini client
    - Provide unified simple_response and prompt_response interfaces
    - Provide weather explanation wrapper
    """
    def __init__(self):
        self._console = Console()
        self._gemini_token = os.getenv("GEMINI_TOKEN")
        self._gemini_client = genai.Client(api_key=self._gemini_token) if self._gemini_token else None
        self._language = None

    def available(self) -> bool:
        return self._gemini_client is not None

    def _ensure_language(self):
        if not self._gemini_client:
            return None
        if self._language is None:
            self._language = Language(self._gemini_client, self._console)
        return self._language

    def simple_response(self, lang: str, context: str):
        lang_obj = self._ensure_language()
        if not lang_obj:
            return 'Language model offline.'
        return asyncio.run(lang_obj.generate_simple_response([lang, context]))

    def from_prompt(self, prompt: str):
        lang_obj = self._ensure_language()
        if not lang_obj:
            return 'Language model offline.'
        return asyncio.run(lang_obj.generate_from_prompt(prompt))

    def weather_explanation(self, weather_data: dict | list | str):
        prompt = f"Based on the city of Chapecó, explain this weather: {weather_data}. Describe it plainly in paragraphs."
        return self.from_prompt(prompt)

# Module-level singleton
center = Center()

