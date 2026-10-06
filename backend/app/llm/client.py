"""The ONE place that calls the AI model (OpenAI). Every other file uses `ask_llm`."""

from openai import OpenAI

from app import config

_client: OpenAI | None = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI()  # reads OPENAI_API_KEY from .env
    return _client


def ask_llm(system_prompt: str, user_message: str) -> str:
    response = _get_client().chat.completions.create(
        model=config.OPENAI_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
    )
    return response.choices[0].message.content or ""
