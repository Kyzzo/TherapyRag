"""The ONE place that calls the AI model (Claude). Every other file uses `ask_llm`."""

import anthropic

from app import config

_client: anthropic.Anthropic | None = None


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from .env
    return _client


def ask_llm(system_prompt: str, user_message: str) -> str:
    response = _get_client().beta.messages.create(
        model=config.LLM_MODEL,
        max_tokens=16000,
        system=system_prompt,
        messages=[{"role": "user", "content": user_message}],
        # If the model declines a request, automatically retry it on a backup model.
        betas=["server-side-fallback-2026-07-01"],
        extra_body={"fallbacks": "default"},
    )

    if response.stop_reason == "refusal":
        return "The AI assistant could not answer this request. Please review the original records directly."

    # The response can contain several blocks; we only want the text ones.
    return "".join(block.text for block in response.content if block.type == "text")
