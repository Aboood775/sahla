from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.loop import Agent
from app.config import get_settings
from app.models import ConversationStatus, Message, MessageSender, UsageEvent
from tests.agent_helpers import ScriptedChat, call, last_tool_result, say, seeded_context


async def _messages(session: AsyncSession, conversation_id: object) -> list[Message]:
    return list(
        await session.scalars(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at)
        )
    )


async def test_tool_loop_reply_and_usage(db_session: AsyncSession) -> None:
    ctx = await seeded_context(db_session, "restaurant")

    def answer_with_price(messages: list[dict]) -> object:  # type: ignore[type-arg]
        items = last_tool_result(messages)["items"]
        price = next(i["price"] for i in items if i["name"] == "كشري كبير")
        return say(f"الكشري الكبير بـ {price[:-3]} جنيه")(messages)

    chat = ScriptedChat(call("list_catalog", {"query": "كشري"}), answer_with_price)  # type: ignore[arg-type]
    result = await Agent(chat, get_settings()).respond(ctx, "بكام الكشري الكبير؟")

    assert result.reply == "الكشري الكبير بـ 45 جنيه"
    assert [t["name"] for t in result.trace] == ["list_catalog"]
    system = chat.requests[0][0]
    assert system["role"] == "system" and "مطعم أبو علي" in system["content"]
    assert "Egyptian" in system["content"]
    # Second request carries the tool result back to the model.
    assert chat.requests[1][-1]["role"] == "tool"

    msgs = await _messages(db_session, ctx.conversation.id)
    assert [(m.sender, m.content) for m in msgs] == [
        (MessageSender.customer, "بكام الكشري الكبير؟"),
        (MessageSender.bot, "الكشري الكبير بـ 45 جنيه"),
    ]
    # Saved in one transaction, yet strictly ordered (clock_timestamp, not now()).
    assert msgs[0].created_at < msgs[1].created_at
    kinds = list(
        await db_session.scalars(
            select(UsageEvent.kind).where(UsageEvent.business_id == ctx.business.id)
        )
    )
    assert sorted(kinds) == ["llm", "llm", "tool:list_catalog"]
    assert result.tokens_in == 20


async def test_history_is_sent_on_next_turn(db_session: AsyncSession) -> None:
    ctx = await seeded_context(db_session, "restaurant")
    agent = Agent(ScriptedChat(say("أهلاً! تحب تطلب إيه؟")), get_settings())
    await agent.respond(ctx, "السلام عليكم")
    chat = ScriptedChat(say("تمام"))
    await Agent(chat, get_settings()).respond(ctx, "عايز أطلب")
    roles = [(m["role"], m.get("content")) for m in chat.requests[0][1:]]
    assert roles == [
        ("user", "السلام عليكم"),
        ("assistant", "أهلاً! تحب تطلب إيه؟"),
        ("user", "عايز أطلب"),
    ]


async def test_human_mode_skips_llm(db_session: AsyncSession) -> None:
    ctx = await seeded_context(db_session, "restaurant")
    ctx.conversation.status = ConversationStatus.human
    chat = ScriptedChat()  # any call would fail
    result = await Agent(chat, get_settings()).respond(ctx, "في حد هنا؟")
    assert result.reply is None
    assert chat.requests == []
    msgs = await _messages(db_session, ctx.conversation.id)
    assert [m.sender for m in msgs] == [MessageSender.customer]


async def test_handoff_keyword_short_circuits(db_session: AsyncSession) -> None:
    ctx = await seeded_context(db_session, "restaurant")
    chat = ScriptedChat()
    result = await Agent(chat, get_settings()).respond(ctx, "لو سمحت عايز اكلم حد من المطعم")
    assert result.status is ConversationStatus.human
    assert result.reply and "فريقنا" in result.reply
    assert chat.requests == []


async def test_llm_failure_gives_polite_fallback(db_session: AsyncSession) -> None:
    ctx = await seeded_context(db_session, "clinic")
    result = await Agent(ScriptedChat(fail=True), get_settings()).respond(ctx, "متى الدوام؟")
    assert result.reply and "مرة ثانية" in result.reply  # Saudi fallback


async def test_rolling_summary_trims_history(db_session: AsyncSession) -> None:
    ctx = await seeded_context(db_session, "restaurant")
    settings = get_settings().model_copy(
        update={"agent_history_messages": 4, "agent_summary_trigger": 6}
    )
    for i in range(3):  # 6 stored messages: the next inbound one crosses the trigger (6)
        await Agent(ScriptedChat(say(f"رد {i}")), settings).respond(ctx, f"سؤال {i}")

    chat = ScriptedChat(say("- العميل سأل 3 أسئلة"), say("تمام"))
    await Agent(chat, settings).respond(ctx, "سؤال أخير")

    summary_request, main_request = chat.requests
    assert "سؤال 0" in summary_request[1]["content"]
    assert ctx.conversation.summary == "- العميل سأل 3 أسئلة"
    assert "العميل سأل 3 أسئلة" in main_request[0]["content"]
    assert len(main_request) == 1 + 4  # system + last 4 messages only


def test_promises_handoff_detection() -> None:
    from app.agent.loop import promises_handoff

    assert promises_handoff("حقك عليا. هحولك حالاً بحد من الإدارة.")
    assert promises_handoff("أبشر، بحوّلك لأحد من الفريق")
    assert promises_handoff("I'll connect you with a team member now.")
    assert not promises_handoff("معنديش المعلومة دي. تحب أحولك لحد من الفريق؟")
    assert not promises_handoff("الكشري الكبير بـ 45 جنيه")


async def test_promised_handoff_is_enforced(db_session: AsyncSession) -> None:
    ctx = await seeded_context(db_session, "restaurant")
    chat = ScriptedChat(say("آسفين جداً، هحولك حالاً لحد من الإدارة."))
    result = await Agent(chat, get_settings()).respond(ctx, "الأكل وصل بارد!!")
    assert result.status is ConversationStatus.human
    assert result.trace[-1]["result"]["auto"] is True
