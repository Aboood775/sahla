"""Scripted LLM and fixtures for agent tests."""

import json
import uuid
from collections.abc import Callable
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.context import AgentContext
from app.config import get_settings
from app.llm.chat import ChatResult, Message, ToolCall, ToolSpec
from app.llm.embeddings import FakeEmbeddings
from app.models import Business, Conversation, Customer
from app.seed import Kind, seed_business
from tests.rag_helpers import MemoryStorage, SameSession

Step = Callable[[list[Message]], ChatResult]


def say(text: str) -> Step:
    return lambda _messages: ChatResult(content=text, tokens_in=10, tokens_out=5)


def call(name: str, args: dict[str, Any] | Callable[[list[Message]], dict[str, Any]]) -> Step:
    def step(messages: list[Message]) -> ChatResult:
        arguments = args(messages) if callable(args) else args
        tc = ToolCall(id=f"c_{name}", name=name, arguments=arguments)
        raw = {
            "role": "assistant",
            "tool_calls": [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {"name": name, "arguments": json.dumps(arguments)},
                }
            ],
        }
        return ChatResult(
            content=None, tool_calls=[tc], tokens_in=10, tokens_out=5, raw_message=raw
        )

    return step


def last_tool_result(messages: list[Message]) -> dict[str, Any]:
    tool_msgs = [m for m in messages if m.get("role") == "tool"]
    result: dict[str, Any] = json.loads(tool_msgs[-1]["content"])
    return result


class ScriptedChat:
    """Plays back steps in order; records every request it receives."""

    model = "scripted"

    def __init__(self, *steps: Step, fail: bool = False) -> None:
        self.steps = list(steps)
        self.requests: list[list[Message]] = []
        self.fail = fail

    async def complete(
        self, messages: list[Message], tools: list[ToolSpec] | None = None, temperature: float = 0.3
    ) -> ChatResult:
        self.requests.append(list(messages))
        if self.fail:
            raise RuntimeError("LLM down")
        if not self.steps:
            raise AssertionError("ScriptedChat ran out of steps")
        return self.steps.pop(0)(messages)


# Saturday 10:00 in both Cairo and Riyadh: clinic opens 16:00 the same day.
FIXED_NOW = datetime(2030, 1, 5, 10, 0)


async def seeded_context(
    session: AsyncSession, kind: Kind, wa_id: str = "201000000000"
) -> AgentContext:
    business_id = await seed_business(
        kind,
        uuid.uuid4(),
        sessionmaker=SameSession(session),  # type: ignore[arg-type]
        storage=MemoryStorage(),
        embeddings=FakeEmbeddings(),
        settings=get_settings(),
    )
    business = await session.scalar(select(Business).where(Business.id == business_id))
    assert business is not None
    customer = Customer(business_id=business.id, wa_id=wa_id)
    session.add(customer)
    await session.flush()
    conversation = Conversation(business_id=business.id, customer_id=customer.id)
    session.add(conversation)
    await session.flush()
    return AgentContext(
        session=session,
        business=business,
        customer=customer,
        conversation=conversation,
        embeddings=FakeEmbeddings(),
        now=FIXED_NOW.replace(tzinfo=ZoneInfo(business.timezone)),
    )
