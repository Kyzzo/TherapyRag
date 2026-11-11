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


def ask_llm_json(system_prompt: str, user_message: str, model: str | None = None) -> str:
    """Like `ask_llm`, but the model must reply with one JSON object (JSON mode).

    JSON mode guarantees the reply parses as JSON, but not that it has the fields we
    want. The caller still checks the shape (see app/llm/citations.py).
    """
    response = _get_client().chat.completions.create(
        model=model or config.OPENAI_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
        response_format={"type": "json_object"},
        temperature=0,  # same records + same question -> as close to the same answer as possible
    )
    return response.choices[0].message.content or ""
