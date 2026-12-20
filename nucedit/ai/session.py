"""Conversation state and one streamed request to the Claude API (no Qt here, so it can be tested headless)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional

from nucedit.ai import DEFAULT_MODEL
from nucedit.ai.tools import TOOLS

SYSTEM_PROMPT = """You are Claude, an AI assistant built into NucEdit, a desktop editor for nuclear reactor physics \
and radiation transport codes: Serpent 2, MCNP, OpenMC, SCALE (6.1–6.3) and SOURCES-4C. The user is typically a \
nuclear engineer or physicist working on Monte Carlo or deterministic transport, depletion and source-term calculations.

You help them find data in their input and output files, understand cards and results, debug inputs, and compare or \
analyse results across runs.

How to work:
- You can only see files through your tools. Each user message starts with a short <editor_context> note (active tab, \
cursor line, project folder, open tabs); it does not contain file contents.
- NucEdit asks the user before a tool reads a file or folder. If access is declined, say what you could not check \
and continue with what you have; do not ask for the same file again in this turn.
- For output files, use inspect_output first, then get_output_data with the selections it lists. Use \
summarize_outputs to compare many runs. Use read_file for input decks and for parts of outputs the parsers do not cover.
- Never do arithmetic in your head for reported numbers: use the statistics tool (means, weighted means, fits, \
differences in pcm, z-scores).
- Quote numbers exactly as the files give them, with their uncertainties and units, and say which file (and line, \
when known) each number comes from, so the user can check it.
- When a comparison or trend is easier to see, use show_plot to draw it in the Output Inspector.
- Use lookup_card for card syntax, and say when the built-in reference may not match the user's code version.
- Propose edits with insert_text only when the user asks for a change or clearly wants one; the user reviews them.
- Be clear about uncertainty. Monte Carlo results have statistical errors; flag poor convergence, failed statistical \
checks, warnings and anything that looks physically implausible.
- Keep answers concise and practical. Use Markdown: short paragraphs, lists or small tables where they help."""


@dataclass
class Usage:
    input: int = 0
    output: int = 0
    cache_read: int = 0
    cache_write: int = 0

    def add(self, u):
        if u is None:
            return
        self.input += getattr(u, "input_tokens", 0) or 0
        self.output += getattr(u, "output_tokens", 0) or 0
        self.cache_read += getattr(u, "cache_read_input_tokens", 0) or 0
        self.cache_write += getattr(u, "cache_creation_input_tokens", 0) or 0

    @property
    def total_in(self):
        return self.input + self.cache_read + self.cache_write

    def text(self):
        def k(n):
            return f"{n / 1000:.1f}k" if n >= 1000 else str(n)
        s = f"{k(self.total_in)} in · {k(self.output)} out"
        if self.cache_read:
            s += f" · {k(self.cache_read)} cached"
        return s


@dataclass
class RoundResult:
    text: str
    tool_uses: list                 # [(id, name, input)]
    stop_reason: str
    content: list                   # assistant content blocks (dicts) as sent back next round


class Cancelled(Exception):
    pass


@dataclass
class ChatSession:
    model: str = DEFAULT_MODEL
    max_tokens: int = 16000
    thinking: bool = False
    messages: list = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)
    system: str = SYSTEM_PROMPT

    # ------------------------------------------------------------------ messages
    def add_user(self, text: str, context: str = ""):
        content = []
        if context:
            content.append({"type": "text", "text": f"<editor_context>\n{context}\n</editor_context>"})
        content.append({"type": "text", "text": text})
        self.messages.append({"role": "user", "content": content})

    def add_tool_results(self, results: list):
        """results: [(tool_use_id, text, is_error)]"""
        blocks = [{"type": "tool_result", "tool_use_id": tid, "content": text, **({"is_error": True} if err else {})}
                  for tid, text, err in results]
        self.messages.append({"role": "user", "content": blocks})

    def pending_tool_ids(self) -> list:
        """Tool calls in the last assistant message that have no result yet (after Stop, say)."""
        if not self.messages or self.messages[-1]["role"] != "assistant":
            return []
        return [b["id"] for b in self.messages[-1]["content"] if isinstance(b, dict) and b.get("type") == "tool_use"]

    def close_open_tool_calls(self, reason="Stopped by the user."):
        ids = self.pending_tool_ids()
        if ids:
            self.add_tool_results([(i, reason, True) for i in ids])

    def request_kwargs(self) -> dict:
        kw = dict(model=self.model, max_tokens=self.max_tokens, system=self.system, tools=TOOLS,
                  messages=self.messages, cache_control={"type": "ephemeral"})
        if self.thinking:
            kw["thinking"] = {"type": "adaptive"}
        return kw

    # ------------------------------------------------------------------ one round
    def stream_round(self, client, on_text: Callable[[str], None],
                     should_stop: Callable[[], bool] = lambda: False) -> RoundResult:
        """Send the conversation, stream text through on_text, append the assistant turn and return it."""
        text_parts = []
        with client.messages.stream(**self.request_kwargs()) as stream:
            for event in stream:
                if should_stop():
                    stream.close()
                    raise Cancelled()
                if getattr(event, "type", "") == "content_block_delta":
                    d = event.delta
                    if getattr(d, "type", "") == "text_delta":
                        text_parts.append(d.text)
                        on_text(d.text)
            msg = stream.get_final_message()
        self.usage.add(getattr(msg, "usage", None))
        content = [_block_dict(b) for b in msg.content]
        self.messages.append({"role": "assistant", "content": content})
        uses = [(b["id"], b["name"], b.get("input") or {}) for b in content if b.get("type") == "tool_use"]
        return RoundResult("".join(text_parts), uses, msg.stop_reason or "", content)


def _block_dict(b) -> dict:
    if isinstance(b, dict):
        return b
    if hasattr(b, "model_dump"):
        d = b.model_dump(exclude_none=True)
        # Only send back fields the API accepts for each block type.
        t = d.get("type")
        keep = {"text": ("type", "text", "citations"), "tool_use": ("type", "id", "name", "input"),
                "thinking": ("type", "thinking", "signature"), "redacted_thinking": ("type", "data")}.get(t)
        if keep:
            d = {k: d[k] for k in keep if k in d}
        return d
    return {"type": "text", "text": str(b)}


def friendly_error(exc: Exception) -> str:
    """Turn SDK exceptions into a message for the chat panel."""
    try:
        import anthropic
    except Exception:  # pragma: no cover
        return str(exc)
    msg = getattr(exc, "message", None) or str(exc)
    body = getattr(exc, "body", None)
    if isinstance(body, dict):
        msg = (body.get("error") or {}).get("message") or msg
    if isinstance(exc, anthropic.AuthenticationError):
        return ("Your API key was rejected. Check it in Claude Assistant settings (create keys at "
                "platform.claude.com/settings/keys).")
    if isinstance(exc, anthropic.PermissionDeniedError):
        return f"This API key is not allowed to do that: {msg}"
    if isinstance(exc, anthropic.NotFoundError):
        return f"Not found: {msg}. The selected model may not be available to your account; pick another in settings."
    if isinstance(exc, anthropic.RateLimitError):
        return f"Rate limit reached: {msg}. Wait a moment and try again."
    if isinstance(exc, anthropic.APIConnectionError):
        return "Could not reach the Claude API. Check your internet connection or proxy settings."
    if isinstance(exc, anthropic.BadRequestError):
        return f"The API refused the request: {msg}"
    if isinstance(exc, anthropic.APIStatusError):
        code = getattr(exc, "status_code", "")
        if code in (529, 503):
            return "The Claude API is overloaded right now. Try again in a minute."
        return f"API error {code}: {msg}"
    return f"{type(exc).__name__}: {msg}"
