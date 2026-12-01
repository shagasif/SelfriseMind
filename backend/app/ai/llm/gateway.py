import json
from collections.abc import AsyncIterator
from typing import Any

import httpx

from app.core.config import settings


class OllamaUnavailableError(Exception):
    """Raised when the local Ollama service is unreachable or returns an error."""


async def stream_chat(
    messages: list[dict[str, str]],
    model: str | None = None,
    temperature: float = 0.2,
) -> AsyncIterator[str]:
    """Stream assistant tokens from the local Ollama /api/chat endpoint."""
    target_model = model or settings.ollama_chat_model
    url = f"{settings.ollama_base_url.rstrip('/')}/api/chat"
    payload: dict[str, Any] = {
        "model": target_model,
        "messages": messages,
        "stream": True,
        "options": {"temperature": temperature, "num_ctx": settings.ollama_num_ctx},
    }

    timeout = httpx.Timeout(
        connect=5.0,
        read=float(settings.ollama_timeout_seconds),
        write=10.0,
        pool=5.0,
    )
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            async with client.stream("POST", url, json=payload) as response:
                if response.status_code >= 500:
                    raise OllamaUnavailableError(
                        f"Ollama returned HTTP {response.status_code}."
                    )
                if response.status_code >= 400:
                    body = await response.aread()
                    raise OllamaUnavailableError(
                        f"Ollama request rejected ({response.status_code}): {body.decode('utf-8', errors='replace')[:200]}"
                    )
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    msg = chunk.get("message") or {}
                    content = msg.get("content")
                    if content:
                        yield content
                    if chunk.get("done"):
                        break
    except httpx.HTTPError as exc:
        raise OllamaUnavailableError(f"Could not reach local Ollama: {exc}") from exc


async def complete_chat(
    messages: list[dict[str, str]],
    model: str | None = None,
    temperature: float = 0.1,
) -> str:
    """Non-streaming completion from local Ollama (e.g. short query rewrite)."""
    parts: list[str] = []
    async for token in stream_chat(messages, model=model, temperature=temperature):
        parts.append(token)
    return "".join(parts).strip()
