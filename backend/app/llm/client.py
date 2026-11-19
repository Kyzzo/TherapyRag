"""
The ONE place that calls an AI model. Every other file goes through `ask_llm_json`.

Loosely coupled: nothing outside this file knows which provider or model is used. That comes from
an LLMSettings object (app/llm/settings.py): either the admin's saved settings or .env defaults.
Supported:
  - "openai"             api.openai.com
  - "openai_compatible"  any server speaking the OpenAI chat API: local models (Ollama, LM Studio,
                         llama.cpp server, vLLM) or hosted ones (OpenRouter, Together, ...)
To add a provider with a different API, add a class with `complete_json` and a branch in `_model_for`.
"""

from functools import lru_cache
from typing import Protocol

from openai import BadRequestError, OpenAI

from app.llm.settings import LLMSettings, env_settings

TIMEOUT_SECONDS = 120  # local models can be slow


class ChatModel(Protocol):
    def complete_json(self, system_prompt: str, user_message: str) -> str: ...


class OpenAICompatibleModel:
    """OpenAI itself, or any server that implements the same chat-completions API."""

    def __init__(self, model: str, api_key: str | None, base_url: str | None):
        self.model = model
        self.client = _openai_client(api_key or "not-needed", base_url or None)  # local servers often need no key

    def complete_json(self, system_prompt: str, user_message: str) -> str:
        messages = [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_message}]
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                response_format={"type": "json_object"},  # JSON mode: the reply must parse as JSON
                temperature=0,  # same records + same question -> as close to the same answer as possible
            )
        except BadRequestError as error:
            # Some local servers don't support JSON mode. The prompt still asks for JSON, and
            # citations.ask_for_json extracts and checks it, so retry without it.
            if "response_format" not in str(error):
                raise
            response = self.client.chat.completions.create(model=self.model, messages=messages, temperature=0)
        return response.choices[0].message.content or ""


@lru_cache(maxsize=8)
def _openai_client(api_key: str, base_url: str | None) -> OpenAI:
    """One HTTP client per (key, server), reused across requests."""
    return OpenAI(api_key=api_key, base_url=base_url, timeout=TIMEOUT_SECONDS)


def _model_for(llm: LLMSettings, purpose: str) -> ChatModel:
    name = {"answer": llm.answer_model, "summary": llm.summary_model, "judge": llm.judge_model}[purpose]
    if llm.provider == "openai":
        return OpenAICompatibleModel(name, llm.api_key, base_url=None)
    if llm.provider == "openai_compatible":
        if not llm.base_url:
            raise ValueError("The openai_compatible provider needs a base URL (e.g. http://localhost:11434/v1).")
        return OpenAICompatibleModel(name, llm.api_key, llm.base_url)
    raise ValueError(f"Unknown AI provider: {llm.provider}")


def ask_llm_json(system_prompt: str, user_message: str, *, llm: LLMSettings | None = None, purpose: str = "answer") -> str:
    """
    Sends one request and returns the model's reply (expected to be a JSON object).
    purpose picks the model: "answer" (Q&A), "summary" (overviews), or "judge" (citation checks).
    The caller checks the reply's shape (see app/llm/citations.py).
    """
    return _model_for(llm or env_settings(), purpose).complete_json(system_prompt, user_message)
