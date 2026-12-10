"""Eval case schema (YAML in backend/tests/eval/*.yaml) and per-turn checks."""

import re
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

from app.models import ConversationStatus
from app.rag.text import normalize

EVAL_DIR = Path(__file__).resolve().parents[2] / "tests" / "eval"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Expect(Strict):
    tools: list[str] = Field(default_factory=list, description="all must be called this turn")
    any_tools: list[str] = Field(default_factory=list, description="at least one called")
    not_tools: list[str] = Field(default_factory=list, description="none may be called")
    include: list[str] = Field(default_factory=list, description="all must appear in the reply")
    include_any: list[str] = Field(default_factory=list, description="at least one appears")
    exclude: list[str] = Field(default_factory=list, description="none may appear")
    status: ConversationStatus | None = None
    orders: int | None = Field(default=None, description="orders placed by this customer so far")
    bookings: int | None = Field(default=None, description="active bookings of this customer")
    language: Literal["ar", "en"] | None = None


class Turn(Strict):
    user: str
    expect: Expect = Field(default_factory=Expect)


class SetupBooking(Strict):
    starts_at: str  # local YYYY-MM-DDTHH:MM
    service: str


class Case(Strict):
    id: str
    tags: list[str] = Field(default_factory=list)
    setup_bookings: list[SetupBooking] = Field(default_factory=list)
    turns: list[Turn]


class Suite(Strict):
    business: Literal["restaurant", "clinic"]
    cases: list[Case]


def load_suites(directory: Path = EVAL_DIR) -> list[Suite]:
    suites = []
    for path in sorted(directory.glob("*.yaml")):
        suites.append(Suite.model_validate(yaml.safe_load(path.read_text(encoding="utf-8"))))
    ids = [c.id for s in suites for c in s.cases]
    duplicates = {i for i in ids if ids.count(i) > 1}
    if duplicates:
        raise ValueError(f"duplicate case ids: {sorted(duplicates)}")
    return suites


_LATIN = re.compile(r"[A-Za-z]")
_ARABIC = re.compile(r"[؀-ۿ]")


def detect_language(text: str) -> Literal["ar", "en"]:
    return "ar" if len(_ARABIC.findall(text)) >= len(_LATIN.findall(text)) else "en"


_THOUSANDS = re.compile(r"(?<=\d)[,\u066C](?=\d{3})")


def _text(value: str) -> str:
    """Normalized for matching: Arabic letter variants, digits, and 9,000 -> 9000."""
    return _THOUSANDS.sub("", normalize(value))


def _has(haystack: str, needle: str) -> bool:
    return _text(needle) in haystack


def check_turn(
    expect: Expect,
    reply: str,
    tools_called: list[str],
    status: ConversationStatus,
    orders: int,
    bookings: int,
) -> list[str]:
    """Return human-readable failures (empty list = pass)."""
    failures: list[str] = []
    text = _text(reply)
    for tool in expect.tools:
        if tool not in tools_called:
            failures.append(f"expected tool {tool}, got {tools_called or 'none'}")
    if expect.any_tools and not set(expect.any_tools) & set(tools_called):
        failures.append(f"expected one of {expect.any_tools}, got {tools_called or 'none'}")
    for tool in expect.not_tools:
        if tool in tools_called:
            failures.append(f"must not call {tool}")
    for phrase in expect.include:
        if not _has(text, phrase):
            failures.append(f"reply missing {phrase!r}")
    if expect.include_any and not any(_has(text, p) for p in expect.include_any):
        failures.append(f"reply has none of {expect.include_any}")
    for phrase in expect.exclude:
        if _has(text, phrase):
            failures.append(f"reply must not contain {phrase!r}")
    if expect.status is not None and status != expect.status:
        failures.append(f"status {status.value}, expected {expect.status.value}")
    if expect.orders is not None and orders != expect.orders:
        failures.append(f"orders {orders}, expected {expect.orders}")
    if expect.bookings is not None and bookings != expect.bookings:
        failures.append(f"bookings {bookings}, expected {expect.bookings}")
    if expect.language is not None and reply and detect_language(reply) != expect.language:
        failures.append(f"reply language {detect_language(reply)}, expected {expect.language}")
    return failures
