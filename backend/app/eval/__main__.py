"""Agent evaluation: replays YAML conversations against the real LLM and prints a pass rate.

    uv run python -m app.eval                 # all cases
    uv run python -m app.eval --only booking  # case ids or tags containing "booking"
    uv run python -m app.eval --limit 5 --sleep 4

Each run seeds fresh demo businesses (deleted afterwards), uses a fixed clock
(Saturday 2030-01-05 13:00 local) and a new customer per case.
"""

import argparse
import asyncio
import json
import sys
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.agent.context import AgentContext
from app.agent.loop import Agent
from app.config import get_settings
from app.core.db import get_sessionmaker
from app.eval.cases import EVAL_DIR, Case, Suite, check_turn, load_suites
from app.llm.chat import get_chat
from app.llm.embeddings import get_embeddings
from app.models import (
    Booking,
    BookingStatus,
    Business,
    Conversation,
    Customer,
    Order,
)
from app.seed import seed_business

FIXED_LOCAL = datetime(2030, 1, 5, 13, 0)
ACTIVE = (BookingStatus.booked, BookingStatus.confirmed)


class _MemoryStorage:
    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}

    async def upload(self, path: str, data: bytes, content_type: str) -> None:
        self.files[path] = data

    async def download(self, path: str) -> bytes:
        return self.files[path]

    async def delete(self, path: str) -> None:
        self.files.pop(path, None)


@dataclass
class TurnResult:
    user: str
    reply: str | None
    tools: list[str]
    failures: list[str]


@dataclass
class CaseResult:
    id: str
    business: str
    tags: list[str]
    passed: bool
    turns: list[TurnResult] = field(default_factory=list)
    llm_retries: int = 0
    seconds: float = 0.0


class LLMUnavailableError(RuntimeError):
    pass


async def _counts(session: AsyncSession, customer_id: uuid.UUID) -> tuple[int, int]:
    orders = await session.scalar(
        select(func.count()).select_from(Order).where(Order.customer_id == customer_id)
    )
    bookings = await session.scalar(
        select(func.count())
        .select_from(Booking)
        .where(Booking.customer_id == customer_id, Booking.status.in_(ACTIVE))
    )
    return orders or 0, bookings or 0


async def _run_case(
    case: Case,
    business_id: uuid.UUID,
    sessionmaker: async_sessionmaker[AsyncSession],
    agent: Agent,
    sleep: float,
    attempt: int,
) -> list[TurnResult]:
    embeddings = get_embeddings()
    async with sessionmaker() as session:
        business = await session.scalar(select(Business).where(Business.id == business_id))
        if business is None:
            raise RuntimeError("seeded business disappeared")
        tz = ZoneInfo(business.timezone)
        customer = Customer(business_id=business.id, wa_id=f"eval{attempt}-{case.id}"[:32])
        session.add(customer)
        await session.flush()
        conversation = Conversation(business_id=business.id, customer_id=customer.id)
        session.add(conversation)
        for b in case.setup_bookings:
            session.add(
                Booking(
                    business_id=business.id,
                    customer_id=customer.id,
                    service=b.service,
                    starts_at=datetime.fromisoformat(b.starts_at).replace(tzinfo=tz),
                )
            )
        await session.commit()

        turns: list[TurnResult] = []
        for turn in case.turns:
            ctx = AgentContext(
                session=session,
                business=business,
                customer=customer,
                conversation=conversation,
                embeddings=embeddings,
                now=FIXED_LOCAL.replace(tzinfo=tz),
            )
            result = await agent.respond(ctx, turn.user)
            await session.commit()
            if result.llm_error:
                raise LLMUnavailableError(case.id)
            orders, bookings = await _counts(session, customer.id)
            tools = [t["name"] for t in result.trace]
            failures = check_turn(
                turn.expect, result.reply or "", tools, result.status, orders, bookings
            )
            turns.append(TurnResult(turn.user, result.reply, tools, failures))
            if sleep:
                await asyncio.sleep(sleep)
        return turns


def _matches(case: Case, only: str | None) -> bool:
    return not only or only in case.id or any(only in t for t in case.tags)


async def run(args: argparse.Namespace) -> int:
    settings = get_settings()
    sessionmaker = get_sessionmaker()
    suites: list[Suite] = load_suites()
    agent = Agent(get_chat(), settings)
    storage = _MemoryStorage()

    selected = [(s, c) for s in suites for c in s.cases if _matches(c, args.only)]
    if args.limit:
        selected = selected[: args.limit]
    kinds = sorted({s.business for s, _ in selected})
    print(f"Eval: {len(selected)} cases, model {agent.chat.model}", flush=True)

    businesses: dict[str, uuid.UUID] = {}
    results: list[CaseResult] = []
    try:
        for kind in kinds:
            businesses[kind] = await seed_business(
                kind,
                uuid.uuid4(),
                sessionmaker=sessionmaker,
                storage=storage,
                embeddings=get_embeddings(),
                settings=settings,
            )
        for index, (suite, case) in enumerate(selected, start=1):
            started = time.monotonic()
            retries = 0
            while True:
                try:
                    turns = await _run_case(
                        case, businesses[suite.business], sessionmaker, agent, args.sleep, retries
                    )
                    break
                except LLMUnavailableError:
                    retries += 1
                    if retries > args.retries:
                        turns = [TurnResult("-", None, [], ["LLM unavailable (rate limit?)"])]
                        break
                    print(f"   ... LLM unavailable, waiting {args.backoff}s", flush=True)
                    await asyncio.sleep(args.backoff)
            passed = all(not t.failures for t in turns)
            result = CaseResult(
                case.id,
                suite.business,
                case.tags,
                passed,
                turns,
                retries,
                round(time.monotonic() - started, 1),
            )
            results.append(result)
            mark = "PASS" if passed else "FAIL"
            print(f"[{index:>2}/{len(selected)}] {mark} {suite.business}/{case.id}", flush=True)
            for t in turns:
                for f in t.failures:
                    reply = (t.reply or "").replace("\n", " / ")[:160]
                    print(
                        f"        - {f}\n          user: {t.user}\n          bot:  {reply}",
                        flush=True,
                    )
    finally:
        if not args.keep:
            async with sessionmaker() as session:
                await session.execute(delete(Business).where(Business.id.in_(businesses.values())))
                await session.commit()

    return _report(results, args)


def _report(results: list[CaseResult], args: argparse.Namespace) -> int:
    if not results:
        print("No cases selected.")
        return 1
    print("\n=== Results ===")
    rows: list[dict[str, Any]] = []
    for kind in sorted({r.business for r in results}):
        group = [r for r in results if r.business == kind]
        passed = sum(r.passed for r in group)
        rows.append({"business": kind, "passed": passed, "total": len(group)})
        print(f"{kind:<11} {passed:>3}/{len(group):<3} {passed / len(group):6.1%}")
    total_passed = sum(r.passed for r in results)
    rate = total_passed / len(results)
    print(f"{'overall':<11} {total_passed:>3}/{len(results):<3} {rate:6.1%}")

    tags: dict[str, list[bool]] = {}
    for r in results:
        for tag in r.tags:
            tags.setdefault(tag, []).append(r.passed)
    print("\nBy tag: " + ", ".join(f"{t} {sum(v)}/{len(v)}" for t, v in sorted(tags.items())))

    report = {
        "model": get_settings().llm_model or "default",
        "pass_rate": round(rate, 4),
        "summary": rows,
        "cases": [asdict(r) for r in results],
    }
    Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nReport written to {args.report}")
    ok = rate >= args.min_pass
    print(f"{'PASS' if ok else 'BELOW TARGET'}: {rate:.1%} (target {args.min_pass:.0%})")
    return 0 if ok else 1


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--only", help="run cases whose id or a tag contains this text")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument(
        "--sleep", type=float, default=2.0, help="seconds between turns (rate limits)"
    )
    parser.add_argument("--retries", type=int, default=2, help="case retries when the LLM is down")
    parser.add_argument("--backoff", type=float, default=30.0)
    parser.add_argument("--min-pass", type=float, default=0.9)
    parser.add_argument("--report", default=str(EVAL_DIR / "last_report.json"))
    parser.add_argument("--keep", action="store_true", help="keep the seeded businesses")
    sys.exit(asyncio.run(run(parser.parse_args())))


if __name__ == "__main__":
    main()
