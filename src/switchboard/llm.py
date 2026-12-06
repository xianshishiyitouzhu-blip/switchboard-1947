"""Optional multi-provider LLM persona polish adapter (OpenAI / Anthropic / Gemini)
with zero-dependency stdlib HTTP calls and deterministic noir engine fallback.

When no API key is configured, the grounded TurnResult text from `engine.py` is
streamed directly in natural speech chunks so the project runs completely free ($0).
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from typing import Iterator


def detect_provider() -> str:
    """Return active LLM provider name or 'deterministic' if no API key is set."""
    explicit = os.environ.get("LLM_PROVIDER", "").strip().lower()
    if explicit in ("openai", "anthropic", "gemini", "deterministic"):
        return explicit
    if os.environ.get("OPENAI_API_KEY"):
        return "openai"
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "anthropic"
    if os.environ.get("GEMINI_API_KEY"):
        return "gemini"
    return "deterministic"


def chunk_for_voice(text: str, max_words_per_chunk: int = 6) -> Iterator[tuple[str, bool]]:
    """Split a reply into low-latency streaming tokens suitable for ConversationRelay TTS."""
    tokens = re.findall(r"\S+\s*", text.strip())
    if not tokens:
        yield ("", True)
        return
    for i in range(0, len(tokens), max_words_per_chunk):
        piece = "".join(tokens[i : i + max_words_per_chunk])
        is_last = i + max_words_per_chunk >= len(tokens)
        yield (piece, is_last)


def enhance_in_character(
    *,
    system_prompt: str,
    caller_utterance: str,
    canonical_reply: str,
    timeout_sec: float = 6.0,
) -> tuple[str, str]:
    """Optionally polish `canonical_reply` using the configured LLM while preserving
    all factual clues. Always fails gracefully back to `canonical_reply`.

    Returns `(final_text, provider_used)`.
    """
    provider = detect_provider()
    if provider == "deterministic":
        return canonical_reply, "deterministic"

    instruction = (
        f"Caller just said: {caller_utterance!r}\n"
        f"Required factual beat (preserve every timestamp, name, room number, and clue verbatim): "
        f"{canonical_reply!r}\n"
        "Deliver this beat in crisp 1947 noir phone dialogue (<= 50 words, no stage directions, no markdown)."
    )

    try:
        if provider == "openai":
            key = os.environ.get("OPENAI_API_KEY", "")
            model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
            body = json.dumps(
                {
                    "model": model,
                    "temperature": 0.4,
                    "max_tokens": 110,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": instruction},
                    ],
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1/chat/completions"),
                data=body,
                headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                out = data["choices"][0]["message"]["content"].strip()
                return (out or canonical_reply), "openai"

        if provider == "anthropic":
            key = os.environ.get("ANTHROPIC_API_KEY", "")
            model = os.environ.get("ANTHROPIC_MODEL", "claude-3-5-haiku-latest")
            body = json.dumps(
                {
                    "model": model,
                    "max_tokens": 110,
                    "system": system_prompt,
                    "messages": [{"role": "user", "content": instruction}],
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                "https://api.anthropic.com/v1/messages",
                data=body,
                headers={
                    "x-api-key": key,
                    "anthropic-version": "2023-06-01",
                    "Content-Type": "application/json",
                },
            )
            with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                out = data["content"][0]["text"].strip()
                return (out or canonical_reply), "anthropic"

        if provider == "gemini":
            key = os.environ.get("GEMINI_API_KEY", "")
            model = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            body = json.dumps(
                {
                    "systemInstruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"parts": [{"text": instruction}]}],
                    "generationConfig": {"maxOutputTokens": 110, "temperature": 0.4},
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=body,
                headers={"x-goog-api-key": key, "Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                out = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                return (out or canonical_reply), "gemini"
    except (urllib.error.URLError, KeyError, IndexError, ValueError, TimeoutError):
        return canonical_reply, "deterministic-fallback"

    return canonical_reply, "deterministic"
