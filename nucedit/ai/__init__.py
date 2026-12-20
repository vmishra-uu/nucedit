"""Claude assistant: chat with Claude about the files open in NucEdit.

The assistant talks to the Claude API with the user's own API key. Claude never
sees a file directly: it asks for data through the tools in ``tools.py``, which
use NucEdit's own parsers, and NucEdit asks the user before any file content is
sent.

Set the environment variable ``NUCEDIT_DISABLE_AI=1`` to remove the feature
completely (for sites where sending input decks off the machine is not allowed).
"""

from __future__ import annotations

import os

DEFAULT_MODEL = "claude-sonnet-5-5"
MODELS = [
    ("claude-sonnet-5-5", "Claude Sonnet 5.5 — fast, good default"),
    ("claude-opus-5-5", "Claude Opus 5.5 — most capable for everyday analysis"),
    ("claude-haiku-5-5", "Claude Haiku 5.5 — fastest, lowest cost"),
    ("claude-fable-5-2", "Claude Fable 5.2 — hardest reasoning, highest cost"),
]
KEYRING_SERVICE = "NucEdit"
KEYRING_USER = "anthropic-api-key"


def disabled_by_policy() -> bool:
    return os.environ.get("NUCEDIT_DISABLE_AI", "").strip().lower() in ("1", "true", "yes", "on")


def sdk_error() -> str | None:
    """None if the Anthropic SDK can be imported, otherwise a message for the user."""
    try:
        import anthropic  # noqa: F401
    except Exception as exc:  # pragma: no cover - depends on the install
        return f"The Anthropic Python SDK is not installed ({exc}). Install it with: pip install anthropic keyring"
    return None


# ------------------------------------------------------------------------------------------- API key
def load_api_key() -> tuple[str | None, str]:
    """Return (key, where it came from). The environment wins over the keychain."""
    env = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if env:
        return env, "the ANTHROPIC_API_KEY environment variable"
    try:
        import keyring
        k = keyring.get_password(KEYRING_SERVICE, KEYRING_USER)
        if k:
            return k, "the system keychain"
    except Exception:
        pass
    return None, ""


def save_api_key(key: str) -> str | None:
    """Store the key in the macOS Keychain / Windows Credential Manager. Returns an error text or None."""
    try:
        import keyring
        if key:
            keyring.set_password(KEYRING_SERVICE, KEYRING_USER, key)
        else:
            try:
                keyring.delete_password(KEYRING_SERVICE, KEYRING_USER)
            except Exception:
                pass
        return None
    except Exception as exc:
        return str(exc)
