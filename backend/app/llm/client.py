"""
The ONE place that calls an AI model. Every other file goes through `ask_llm_json`.

LiteLLM sends the same request to any provider (OpenAI, Anthropic, Gemini, Groq, Ollama, ...).
WHICH model, key, and server to use comes from an LLMSettings object (app/llm/settings.py): the admin's
saved settings, or the .env defaults. Nothing outside this file knows which provider is in use.
  - provider "litellm" (default): the model name picks the provider, e.g. "gpt-4o",
    "anthropic/claude-sonnet-4-5", "gemini/gemini-2.5-flash", "ollama/llama3.1". With no saved key,
    LiteLLM reads that provider's key from .env (OPENAI_API_KEY, ANTHROPIC_API_KEY, GEMINI_API_KEY, ...).
  - provider "openai_compatible": any server that speaks the OpenAI chat API at base_url
    (LM Studio, llama.cpp server, vLLM, Ollama's /v1 endpoint, OpenRouter, ...).
"""

import litellm
from litellm.exceptions import BadRequestError

from app.llm.settings import LLMSettings, env_settings

TIMEOUT_SECONDS = 120  # local models can be slow


def litellm_model(llm: LLMSettings, purpose: str) -> str:
    """The model name to send to LiteLLM for this purpose ("answer", "summary", or "judge")."""
    name = {"answer": llm.answer_model, "summary": llm.summary_model, "judge": llm.judge_model}[purpose]
    if llm.provider == "openai_compatible":
        if not llm.base_url:
            raise ValueError("A local or OpenAI-compatible server needs a base URL (e.g. http://localhost:1234/v1).")
        # "openai/<name>" tells LiteLLM to use the OpenAI API format against base_url
        return name if name.startswith("openai/") else f"openai/{name}"
    if llm.provider in ("litellm", "openai"):
        return name
    raise ValueError(f"Unknown AI provider: {llm.provider}")


def ask_llm_json(system_prompt: str, user_message: str, *, llm: LLMSettings | None = None, purpose: str = "answer") -> str:
    """
    Sends one request and returns the model's reply (expected to be a JSON object).
    The caller checks the reply's shape (see app/llm/citations.py), which also copes with models that
    wrap the JSON in extra text.
    """
    llm = llm or env_settings()
    request = dict(
        model=litellm_model(llm, purpose),
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
        temperature=0,  # same records + same question -> as close to the same answer as possible
        api_key=llm.api_key,  # None = LiteLLM uses the provider's key from .env
        api_base=llm.base_url,  # None = the provider's normal address
        timeout=TIMEOUT_SECONDS,
        drop_params=True,  # providers that don't support an option (e.g. JSON mode) just skip it
    )
    try:
        response = litellm.completion(response_format={"type": "json_object"}, **request)  # JSON mode
    except BadRequestError as error:
        # Some local servers reject JSON mode outright. The prompt still asks for JSON, so retry without it.
        if "response_format" not in str(error):
            raise
        response = litellm.completion(**request)
    return response.choices[0].message.content or ""
