"""Agent loop: history + summary -> LLM with tools -> execute tools -> reply. Logs usage."""

import json
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.agent.context import AgentContext
from app.agent.prompts import FALLBACK_REPLY, HANDOFF_REPLY, SUMMARY_PROMPT, build_system_prompt
from app.agent.tools import TOOL_SPECS, run_tool
from app.config import Settings
from app.llm.chat import ChatProvider, ChatResult, Message
from app.models import (
    ConversationStatus,
    MessageDirection,
    MessageSender,
    UsageEvent,
)
from app.models import (
    Message as MessageRow,
)
from app.rag.text import normalize

log = logging.getLogger(__name__)


@dataclass
class AgentResult:
    reply: str | None
    status: ConversationStatus
    trace: list[dict[str, Any]] = field(default_factory=list)
    tokens_in: int = 0
    tokens_out: int = 0
    llm_error: bool = False  # the LLM failed and a canned fallback reply was sent
    reply_message_id: Any = None  # id of the stored bot message (to attach the WhatsApp id)

    @property
    def awaiting_confirmation(self) -> bool:
        """This turn prepared an order/booking that the customer still has to confirm."""
        return any(
            isinstance(t.get("result"), dict)
            and t["result"].get("status") == "awaiting_confirmation"
            for t in self.trace
        )


# Replies that tell the customer they are being transferred. If the model says this without
# calling handoff_to_human, nobody would ever answer: the loop performs the handoff itself.
_PROMISED_HANDOFF = re.compile(
    r"(هحول|هوصل|بحول|بوصل|راح احول|راح اوصل|سأحول|ساحول|جاري تحويل|حولتك|حوّلتك|حولناك)"
    r"|(i'?ll (connect|transfer) you|i'?m (connecting|transferring) you|transferring you)",
    re.IGNORECASE,
)


def promises_handoff(reply: str) -> bool:
    """True for statements like «هحولك لحد من الفريق», not offers like «تحب أحولك؟»."""
    for sentence in re.split(r"(?<=[.!؟?\n])", normalize(reply).replace("ّ", "")):
        if _PROMISED_HANDOFF.search(sentence) and not sentence.strip().endswith(("?", "؟")):
            return True
    return False


def _matches_handoff_keyword(text: str, keywords: list[str]) -> bool:
    norm = f" {normalize(text)} "
    return any(f" {normalize(k)} " in norm or normalize(k) in norm for k in keywords if k.strip())


def _tool_json(result: dict[str, Any]) -> str:
    return json.dumps(result, ensure_ascii=False, default=str)


class Agent:
    def __init__(self, chat: ChatProvider, settings: Settings) -> None:
        self.chat = chat
        self.settings = settings

    async def _log_usage(self, ctx: AgentContext, kind: str, result: ChatResult | None) -> None:
        ctx.session.add(
            UsageEvent(
                business_id=ctx.business.id,
                kind=kind[:48],
                tokens_in=result.tokens_in if result else 0,
                tokens_out=result.tokens_out if result else 0,
            )
        )

    async def _save(
        self,
        ctx: AgentContext,
        sender: MessageSender,
        text: str,
        wa_message_id: str | None = None,
        message_type: str = "text",
    ) -> MessageRow:
        row = MessageRow(
            business_id=ctx.business.id,
            conversation_id=ctx.conversation.id,
            direction=MessageDirection.inbound
            if sender is MessageSender.customer
            else MessageDirection.outbound,
            sender=sender,
            content=text,
            wa_message_id=wa_message_id,
            type=message_type,
        )
        ctx.session.add(row)
        await ctx.session.flush()
        await ctx.session.refresh(row, ["created_at"])
        ctx.conversation.last_message_at = row.created_at
        return row

    async def _history(self, ctx: AgentContext) -> list[Message]:
        """Recent messages verbatim; older ones folded into the rolling summary."""
        conv = ctx.conversation
        stmt = select(MessageRow).where(MessageRow.conversation_id == conv.id)
        if conv.summary_upto is not None:
            stmt = stmt.where(MessageRow.created_at > conv.summary_upto)
        rows = list(await ctx.session.scalars(stmt.order_by(MessageRow.created_at)))

        keep = self.settings.agent_history_messages
        if len(rows) > self.settings.agent_summary_trigger:
            older, rows = rows[:-keep], rows[-keep:]
            await self._summarize(ctx, older)
        return [
            {
                "role": "user" if r.sender is MessageSender.customer else "assistant",
                "content": r.content,
            }
            for r in rows
        ]

    async def _summarize(self, ctx: AgentContext, older: list[MessageRow]) -> None:
        transcript = "\n".join(
            f"{'Customer' if r.sender is MessageSender.customer else 'Business'}: {r.content}"
            for r in older
        )
        previous = ctx.conversation.summary or ""
        messages: list[Message] = [
            {"role": "system", "content": SUMMARY_PROMPT},
            {
                "role": "user",
                "content": f"Previous summary:\n{previous}\n\nNew messages:\n{transcript}",
            },
        ]
        try:
            result = await self.chat.complete(messages, tools=None, temperature=0)
        except Exception:
            log.exception("agent: summary failed; keeping previous summary")
            return
        await self._log_usage(ctx, "llm:summary", result)
        if result.content:
            ctx.conversation.summary = result.content.strip()[:4000]
            ctx.conversation.summary_upto = older[-1].created_at

    async def respond(
        self,
        ctx: AgentContext,
        text: str,
        *,
        wa_message_id: str | None = None,
        message_type: str = "text",
    ) -> AgentResult:
        conv = ctx.conversation
        await self._save(ctx, MessageSender.customer, text, wa_message_id, message_type)

        if conv.status is ConversationStatus.human:
            # A person owns this chat: store the message, don't answer.
            return AgentResult(reply=None, status=conv.status)

        if _matches_handoff_keyword(text, ctx.business.handoff_keywords):
            conv.status = ConversationStatus.human
            handoff = HANDOFF_REPLY[ctx.business.dialect]
            row = await self._save(ctx, MessageSender.bot, handoff)
            await self._log_usage(ctx, "tool:handoff_keyword", None)
            ctx.trace.append(
                {
                    "type": "tool",
                    "name": "handoff_to_human",
                    "arguments": {"reason": "keyword"},
                    "result": {"status": "handed_off"},
                }
            )
            return AgentResult(
                reply=handoff, status=conv.status, trace=ctx.trace, reply_message_id=row.id
            )

        history = await self._history(ctx)
        messages: list[Message] = [
            {"role": "system", "content": build_system_prompt(ctx.business, ctx.now, conv.summary)},
            *history,
        ]
        result = AgentResult(reply=None, status=conv.status, trace=ctx.trace)
        reply: str | None = None
        for _step in range(self.settings.agent_max_steps):
            try:
                llm = await self.chat.complete(messages, tools=TOOL_SPECS)
            except Exception:
                log.exception("agent: LLM call failed")
                result.llm_error = True
                break
            await self._log_usage(ctx, "llm", llm)
            result.tokens_in += llm.tokens_in
            result.tokens_out += llm.tokens_out
            if not llm.tool_calls:
                reply = (llm.content or "").strip() or None
                break
            messages.append(llm.raw_message or {"role": "assistant", "tool_calls": []})
            for call in llm.tool_calls:
                tool_result = await run_tool(ctx, call.name, call.arguments)
                await self._log_usage(ctx, f"tool:{call.name}", None)
                ctx.trace.append(
                    {
                        "type": "tool",
                        "name": call.name,
                        "arguments": call.arguments,
                        "result": tool_result,
                    }
                )
                messages.append(
                    {"role": "tool", "tool_call_id": call.id, "content": _tool_json(tool_result)}
                )

        handed_off = any(t.get("name") == "handoff_to_human" for t in ctx.trace)
        if reply and not handed_off and promises_handoff(reply):
            conv.status = ConversationStatus.human

            await self._log_usage(ctx, "tool:handoff_auto", None)

            ctx.trace.append(
                {
                    "type": "tool",
                    "name": "handoff_to_human",
                    "arguments": {"reason": "reply promised a human"},
                    "result": {"status": "handed_off", "auto": True},
                }
            )

        if reply is None:
            reply = (
                HANDOFF_REPLY[ctx.business.dialect]
                if any(t.get("name") == "handoff_to_human" for t in ctx.trace)
                else FALLBACK_REPLY[ctx.business.dialect]
            )
        row = await self._save(ctx, MessageSender.bot, reply)
        result.reply_message_id = row.id
        result.reply = reply
        result.status = conv.status
        return result


def local_now(timezone: str) -> datetime:
    return datetime.now(ZoneInfo(timezone))
