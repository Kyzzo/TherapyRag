"""
The ONE place that calls the AI model. Every other file uses `ask_llm_json`.

LiteLLM sends the same request to any provider (OpenAI, Anthropic, Gemini, Groq, Ollama, ...).
The model name picks the provider, e.g. "gpt-4o-mini", "anthropic/claude-sonnet-4-5", "ollama/llama3.1",
and LiteLLM reads that provider's key from .env (OPENAI_API_KEY, ANTHROPIC_API_KEY, GEMINI_API_KEY, ...).
"""

import litellm

from app import config


def ask_llm_json(system_prompt: str, user_message: str, model: str | None = None) -> str:
    """Asks the model for one JSON object (JSON mode).

    JSON mode guarantees the reply parses as JSON, but not that it has the fields we
    want. The caller still checks the shape (see app/llm/citations.py).
    """
    response = litellm.completion(
        model=model or config.LLM_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
        response_format={"type": "json_object"},
        temperature=0,  # same records + same question -> as close to the same answer as possible
        api_base=config.LLM_API_BASE,  # None = the provider's normal address
    )
    return response.choices[0].message.content or ""
