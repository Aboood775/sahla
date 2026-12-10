"""Chat LLM provider abstraction (OpenAI-compatible chat completions with tool calling)."""

import json
import logging
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Protocol

from openai import APIConnectionError, APIStatusError, AsyncOpenAI, RateLimitError

from app.config import Settings, get_settings

log = logging.getLogger(__name__)

_PRESETS: dict[str, tuple[str, str]] = {
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/", "gemini-3.5-flash"),
    "openai": ("https://api.openai.com/v1", "gpt-5-mini"),
}

Message = dict[str, Any]
ToolSpec = dict[str, Any]


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]
    raw_arguments: str = ""


@dataclass
class ChatResult:
    content: str | None
    tool_calls: list[ToolCall] = field(default_factory=list)
    tokens_in: int = 0
    tokens_out: int = 0
    model: str = ""
    # The assistant message exactly as the API returned it. Must be sent back verbatim on the
    # next turn: Gemini 3 attaches thought signatures to tool calls and rejects them otherwise.
    raw_message: Message = field(default_factory=dict)


class ChatProvider(Protocol):
    model: str

    async def complete(
        self, messages: list[Message], tools: list[ToolSpec] | None = None, temperature: float = 0.3
    ) -> ChatResult: ...


def _parse_args(raw: str) -> dict[str, Any]:
    try:
        value = json.loads(raw or "{}")
    except json.JSONDecodeError:
        return {"_invalid_json": raw[:500]}
    return value if isinstance(value, dict) else {"_value": value}


class OpenAICompatibleChat:
    def __init__(self, base_url: str, api_key: str, model: str, max_retries: int = 2) -> None:
        self.model = model
        self._client = AsyncOpenAI(
            base_url=base_url, api_key=api_key, max_retries=max_retries, timeout=90
        )

    async def complete(
        self, messages: list[Message], tools: list[ToolSpec] | None = None, temperature: float = 0.3
    ) -> ChatResult:
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"
        response = await self._client.chat.completions.create(**kwargs)
        choice = response.choices[0].message
        calls = [
            ToolCall(
                id=c.id or f"call_{i}",
                name=c.function.name,
                arguments=_parse_args(c.function.arguments),
                raw_arguments=c.function.arguments or "",
            )
            for i, c in enumerate(choice.tool_calls or [])
            if c.type == "function"
        ]
        usage = response.usage
        return ChatResult(
            content=choice.content,
            tool_calls=calls,
            tokens_in=usage.prompt_tokens if usage else 0,
            tokens_out=usage.completion_tokens if usage else 0,
            model=self.model,
            raw_message=choice.model_dump(exclude_none=True),
        )


class FallbackChat:
    """Tries the primary model; on rate limits / server errors retries once on a lighter model.

    Free tiers rate-limit per model, so a second model keeps the bot answering.
    """

    def __init__(self, primary: ChatProvider, fallback: ChatProvider) -> None:
        self.primary = primary
        self.fallback = fallback
        self.model = primary.model

    async def complete(
        self, messages: list[Message], tools: list[ToolSpec] | None = None, temperature: float = 0.3
    ) -> ChatResult:
        try:
            return await self.primary.complete(messages, tools, temperature)
        except (RateLimitError, APIConnectionError) as exc:
            log.warning(
                "llm: %s on %s, using %s",
                type(exc).__name__,
                self.primary.model,
                self.fallback.model,
            )
        except APIStatusError as exc:
            if exc.status_code < 500:
                raise
            log.warning(
                "llm: HTTP %s on %s, using %s",
                exc.status_code,
                self.primary.model,
                self.fallback.model,
            )
        return await self.fallback.complete(messages, tools, temperature)


def build_chat(settings: Settings) -> ChatProvider:
    provider = settings.llm_provider
    base_url, default_model = _PRESETS[provider]
    api_key = settings.gemini_api_key if provider == "gemini" else settings.openai_api_key
    if not api_key:
        raise RuntimeError(f"{provider.upper()}_API_KEY is not set")
    primary = OpenAICompatibleChat(base_url, api_key, settings.llm_model or default_model)
    if not settings.llm_fallback_model:
        return primary
    return FallbackChat(
        primary, OpenAICompatibleChat(base_url, api_key, settings.llm_fallback_model)
    )


@lru_cache
def get_chat() -> ChatProvider:
    return build_chat(get_settings())
