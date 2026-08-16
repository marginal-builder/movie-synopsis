"""Multi-provider LLM client with automatic failover between Gemini, Groq, and OpenRouter."""

from __future__ import annotations

import os
import time

from dotenv import load_dotenv
from openai import (
    APIConnectionError,
    APITimeoutError,
    AuthenticationError,
    NotFoundError,
    OpenAI,
    RateLimitError,
)

load_dotenv()

PROVIDERS = [
    {
        "name": "Gemini",
        "api_key": os.environ.get("GEMINI_API_KEY"),
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "models": [
            os.environ.get("GEMINI_MODEL", "gemini-3-flash"),
            os.environ.get("GEMINI_MODEL_FALLBACK", "gemini-2.5-flash"),
        ],
    },
    {
        "name": "Groq",
        "api_key": os.environ.get("GROQ_API_KEY"),
        "base_url": "https://api.groq.com/openai/v1",
        "models": [
            os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile"),
            os.environ.get("GROQ_MODEL_FALLBACK", "llama-4-scout-17b-16e-instruct"),
        ],
    },
    {
        "name": "OpenRouter",
        "api_key": os.environ.get("OPENROUTER_API_KEY"),
        "base_url": "https://openrouter.ai/api/v1",
        "models": [os.environ.get("OPENROUTER_MODEL", "openrouter/free")],
    },
]


def complete(prompt: str, retries: int = 2) -> str:
    """Send a prompt to the first available provider and return the response text."""
    available = [p for p in PROVIDERS if p["api_key"]]
    if not available:
        raise RuntimeError(
            "No LLM API keys set. Add GEMINI_API_KEY, GROQ_API_KEY, or "
            "OPENROUTER_API_KEY to your .env file."
        )

    last_error = None
    for provider in available:
        client = OpenAI(base_url=provider["base_url"], api_key=provider["api_key"])
        for model in provider["models"]:
            for attempt in range(retries + 1):
                try:
                    response = client.chat.completions.create(
                        model=model,
                        messages=[{"role": "user", "content": prompt}],
                    )
                    message = response.choices[0].message
                    content = message.content if message is not None else None
                    if content is not None:
                        return content
                    last_error = RuntimeError("Model returned empty response")
                except (RateLimitError, APITimeoutError) as e:
                    last_error = e
                    time.sleep(1 + attempt)
                except (NotFoundError, AuthenticationError, APIConnectionError) as e:
                    last_error = e

    raise RuntimeError(f"All LLM providers failed: {last_error}")
