"""Provider-agnostic LLM wrapper. OWNER: LLM (Ryann).

Keep every provider call behind this one function so the provider can be swapped
(hosted API today, self-hosted model if real PHI is ever involved). Never log prompts or responses.
Import the provider SDK lazily inside the function.
"""


def complete(system: str, user: str, *, temperature: float = 0.0, max_tokens: int = 1500) -> str:
    raise NotImplementedError("LLM client not implemented yet")
