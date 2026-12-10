"""
Enhance chat via Fal's OpenRouter endpoint.

OpenAI-compatible chat completions:

    POST https://fal.run/openrouter/router/openai/v1/chat/completions
    Authorization: Key <FAL_KEY>

Documented on https://fal.ai/models/openrouter/router (OpenAI client example,
checked 10 Dec 2026). The queue OpenAPI for this route only lists image_urls;
the live docs are the chat-completions body: model, messages, temperature,
max_tokens, and optional response_format.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import httpx

CHAT_URL = "https://fal.run/openrouter/router/openai/v1/chat/completions"


class EnhanceConfigError(RuntimeError):
    """Fal key missing, so Enhance cannot run."""


@dataclass(frozen=True)
class ChatResult:
    text: str
    model: str
    elapsed_s: float
    prompt_tokens: int | None
    completion_tokens: int | None


def auth_headers(fal_key: str) -> dict[str, str]:
    return {
        "Authorization": f"Key {fal_key.strip()}",
        "Content-Type": "application/json",
    }


def _fal_key() -> str:
    from app.fal.client import FalConfigError, get_fal_key

    try:
        key = get_fal_key()
    except FalConfigError as exc:
        raise EnhanceConfigError(
            "Enhance needs a Fal key. Open Settings (gear icon) and paste a key "
            "from https://fal.ai/dashboard/keys. Enhance is billed on that Fal account."
        ) from exc
    if not key:
        raise EnhanceConfigError(
            "Enhance needs a Fal key. Open Settings (gear icon) and paste a key "
            "from https://fal.ai/dashboard/keys. Enhance is billed on that Fal account."
        )
    return key


def complete_chat(
    *,
    model: str,
    messages: list[dict[str, Any]],
    temperature: float = 0.4,
    max_tokens: int = 2048,
    json_object: bool = True,
    timeout_s: float = 120.0,
) -> ChatResult:
    """POST one chat completion. Does not log the Fal key."""
    key = _fal_key()
    body: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if json_object:
        body["response_format"] = {"type": "json_object"}
    started = time.perf_counter()
    try:
        response = httpx.post(
            CHAT_URL,
            headers=auth_headers(key),
            json=body,
            timeout=timeout_s,
        )
    except httpx.HTTPError as exc:
        raise RuntimeError(f"Enhance could not reach Fal: {exc}") from exc
    elapsed = time.perf_counter() - started
    if response.status_code >= 400 and json_object:
        # Some models reject response_format. Retry once without it.
        body.pop("response_format", None)
        started = time.perf_counter()
        try:
            response = httpx.post(
                CHAT_URL,
                headers=auth_headers(key),
                json=body,
                timeout=timeout_s,
            )
        except httpx.HTTPError as exc:
            raise RuntimeError(f"Enhance could not reach Fal: {exc}") from exc
        elapsed = time.perf_counter() - started
    if response.status_code >= 400:
        detail = response.text.strip().replace("\n", " ")
        if len(detail) > 400:
            detail = detail[:400] + "…"
        raise RuntimeError(
            f"Enhance failed ({response.status_code}) on {model}. {detail}"
        )
    try:
        payload = response.json()
    except ValueError as exc:
        raise RuntimeError("Enhance returned a response that was not JSON.") from exc
    choices = payload.get("choices") if isinstance(payload, dict) else None
    if not isinstance(choices, list) or not choices:
        raise RuntimeError(
            f"{model} returned no reply. Pick another Enhance model in Settings, or try again."
        )
    message = choices[0].get("message") if isinstance(choices[0], dict) else None
    content = _message_text(message)
    if not content:
        raise RuntimeError(
            f"{model} returned an empty reply. Pick another Enhance model in Settings, or try again."
        )
    usage = payload.get("usage") if isinstance(payload, dict) else None
    prompt_tokens = None
    completion_tokens = None
    if isinstance(usage, dict):
        prompt_tokens = _as_int(usage.get("prompt_tokens"))
        completion_tokens = _as_int(usage.get("completion_tokens"))
    return ChatResult(
        text=content,
        model=str(payload.get("model") or model),
        elapsed_s=elapsed,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
    )


def chat_json(
    *,
    system: str,
    user: str,
    model: str,
    temperature: float = 0.4,
    max_tokens: int = 2048,
) -> str:
    result = complete_chat(
        model=model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        temperature=temperature,
        max_tokens=max_tokens,
    )
    return result.text


def chat_json_vision(
    *,
    system: str,
    user_text: str,
    image_paths: list[str] | None = None,
    model: str,
    temperature: float = 0.35,
    max_tokens: int = 2500,
) -> str:
    from app.xai_client import still_data_url

    data_urls: list[str] = []
    for raw in (image_paths or [])[:3]:
        url = still_data_url(raw)
        if url:
            data_urls.append(url)
    if not data_urls:
        return chat_json(
            system=system,
            user=user_text,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
        )
    content: list[dict[str, Any]] = [{"type": "text", "text": user_text}]
    for url in data_urls:
        content.append({"type": "image_url", "image_url": {"url": url}})
    result = complete_chat(
        model=model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": content},
        ],
        temperature=temperature,
        max_tokens=max_tokens,
    )
    return result.text


def _message_text(message: Any) -> str:
    """Assistant text. A list of content parts is joined. Empty means no prompt."""
    if not isinstance(message, dict):
        return ""
    content = message.get("content")
    if isinstance(content, list):
        bits: list[str] = []
        for part in content:
            if isinstance(part, str) and part.strip():
                bits.append(part.strip())
            elif isinstance(part, dict):
                text = part.get("text") or part.get("content")
                if isinstance(text, str) and text.strip():
                    bits.append(text.strip())
        return "\n".join(bits).strip()
    if isinstance(content, str):
        return content.strip()
    return ""


def _as_int(value: Any) -> int | None:
    try:
        if value is None or value == "":
            return None
        return int(value)
    except (TypeError, ValueError):
        return None
