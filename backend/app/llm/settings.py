"""
Which AI provider, models, and key to use. Passed explicitly to the LLM functions, so they never
read settings or the database themselves (easy to test, easy to swap).

Where settings come from:
  1. the admin's saved settings (ai_settings table), if any
  2. otherwise .env (see app/config.py: LLM_ANSWER_MODEL, LLM_SUMMARY_MODEL, LLM_JUDGE_MODEL, LLM_API_BASE, LLM_PROVIDER)
API keys saved in the app are encrypted with SETTINGS_ENCRYPTION_KEY and never sent to the browser.
"""

from dataclasses import dataclass, replace

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.orm import Session

from app import config
from app.models import AISetting

# "litellm": any LiteLLM model name ("gpt-4o", "anthropic/claude-sonnet-4-5", "ollama/llama3.1", ...)
# "openai_compatible": a server speaking the OpenAI API at base_url (LM Studio, llama.cpp, vLLM, Ollama's /v1)
# "openai": older name for "litellm", still accepted (OpenAI model names work the same way through LiteLLM)
PROVIDERS = ("litellm", "openai_compatible", "openai")
HOSTED = ("litellm", "openai")  # providers whose key LiteLLM can read from .env by itself


@dataclass(frozen=True)
class LLMSettings:
    provider: str
    answer_model: str
    summary_model: str
    judge_model: str
    api_key: str | None = None
    base_url: str | None = None
    judge_live: bool = False  # also run the citation judge on live answers and summaries

    def __repr__(self) -> str:  # never print the key, e.g. in logs or error messages
        key = "set" if self.api_key else "none"
        return f"LLMSettings(provider={self.provider}, answer={self.answer_model}, base_url={self.base_url}, key={key})"


def env_settings() -> LLMSettings:
    # api_key None: LiteLLM reads the provider's own key from .env (OPENAI_API_KEY, ANTHROPIC_API_KEY, ...)
    return LLMSettings(
        provider=config.LLM_PROVIDER,
        answer_model=config.LLM_ANSWER_MODEL,
        summary_model=config.LLM_SUMMARY_MODEL,
        judge_model=config.LLM_JUDGE_MODEL or config.LLM_ANSWER_MODEL,
        api_key=None,
        base_url=config.LLM_API_BASE,
    )


def load_llm_settings(db: Session) -> LLMSettings:
    """The admin's saved settings, or the .env defaults if nothing has been saved."""
    row = db.get(AISetting, 1)
    if row is None:
        return env_settings()
    return settings_from_row(row)


def settings_from_row(row: AISetting) -> LLMSettings:
    # No saved key -> api_key None, and LiteLLM uses the provider's key from .env (so an admin can change
    # models without re-entering it). A saved key that can't be decrypted (encryption key changed) falls
    # back the same way, rather than failing every call.
    api_key = decrypt_key(row.api_key_encrypted) if row.api_key_encrypted else None
    return LLMSettings(
        provider=row.provider,
        answer_model=row.answer_model,
        summary_model=row.summary_model,
        judge_model=row.judge_model or row.answer_model,
        api_key=api_key,
        base_url=row.base_url or None,
        judge_live=row.judge_live,
    )


def with_judge_live(llm: LLMSettings, on: bool) -> LLMSettings:
    return replace(llm, judge_live=on)


# ---------- Encrypting saved API keys ----------

class EncryptionKeyMissing(Exception):
    """SETTINGS_ENCRYPTION_KEY isn't set, so API keys can't be saved safely."""


def _fernet() -> Fernet:
    if not config.SETTINGS_ENCRYPTION_KEY:
        raise EncryptionKeyMissing(
            "Set SETTINGS_ENCRYPTION_KEY in .env before saving an API key in the app (see app/config.py)."
        )
    return Fernet(config.SETTINGS_ENCRYPTION_KEY.encode())


def encrypt_key(api_key: str) -> str:
    return _fernet().encrypt(api_key.encode()).decode()


def decrypt_key(token: str) -> str | None:
    """None if it can't be decrypted (missing or changed SETTINGS_ENCRYPTION_KEY)."""
    try:
        return _fernet().decrypt(token.encode()).decode()
    except (EncryptionKeyMissing, InvalidToken, ValueError):
        return None


def key_hint(token: str | None) -> str | None:
    """'…abcd' (last 4 characters) so admins can tell which key is saved, without revealing it."""
    key = decrypt_key(token) if token else None
    return f"…{key[-4:]}" if key and len(key) >= 8 else ("saved (unreadable: re-enter it)" if token else None)
