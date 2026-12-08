
"""
Groq Cloud API Client.
Provides real LLM responses for CareerTwin.
"""

import time
from groq import Groq
from config import Config


class GroqClient:
    """Secure backend-only Groq API wrapper."""

    def __init__(self):
        self.api_key = Config.GROQ_API_KEY
        self.model = Config.GROQ_MODEL
        self.client = None

        if self.is_configured():
            self.client = Groq(api_key=self.api_key)

    def is_configured(self) -> bool:
        """Check whether a valid-looking API key is configured."""
        return bool(
            self.api_key
            and self.api_key.strip()
            and self.api_key != "your_groq_api_key_here"
            and self.api_key != "paste_your_groq_api_key_here"
        )

    def generate_response(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 1800,
    ) -> str:
        """Generate an AI response using Groq."""

        if not self.is_configured() or self.client is None:
            raise RuntimeError(
                "Groq API key is missing. Configure GROQ_API_KEY in backend/.env."
            )

        if not system_prompt.strip() or not user_prompt.strip():
            raise ValueError("System prompt and user prompt cannot be empty.")

        started = time.perf_counter()
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": system_prompt
                    },
                    {
                        "role": "user",
                        "content": user_prompt
                    }
                ],
                temperature=0.7,
                max_tokens=max_tokens,
                timeout=30.0,
            )

            try:
                from monitoring.metrics import observe_ai_inference

                observe_ai_inference(
                    "groq_llm", self.model, time.perf_counter() - started, True
                )
            except Exception:
                pass
            return response.choices[0].message.content or ""

        except Exception as error:
            try:
                from monitoring.metrics import observe_ai_inference

                observe_ai_inference(
                    "groq_llm", self.model, time.perf_counter() - started, False
                )
            except Exception:
                pass
            print(f"Groq API error: {type(error).__name__}: {error}")
            raise RuntimeError(
                "Unable to generate an AI response. Check your Groq "
                "configuration, model availability, and internet connection."
            ) from error
