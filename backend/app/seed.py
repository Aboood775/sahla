"""Demo data: a restaurant in Zagazig (Egyptian) and a dental clinic in Riyadh (Saudi).

Usage:
    uv run python -m app.seed restaurant --owner-email you@example.com [--replace]
    uv run python -m app.seed clinic --owner-id <uuid>
Knowledge documents are stored and ingested inline (no worker needed).
"""

import argparse
import asyncio
import uuid
from datetime import time
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal

from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings, get_settings
from app.core.db import get_sessionmaker
from app.llm.embeddings import EmbeddingProvider, get_embeddings
from app.models import Business, BusinessType, CatalogItem, Dialect, Document, SlotRule
from app.rag.ingest import ingest_document
from app.rag.storage import Storage, get_storage

Kind = Literal["restaurant", "clinic"]
DATA = Path(__file__).parent / "seed_data"


def _h(open_: str, close: str) -> list[dict[str, str]]:
    return [{"open": f"{open_}:00", "close": f"{close}:00"}]


RESTAURANT: dict[str, Any] = {
    "business": {
        "name": "مطعم أبو علي",
        "type": BusinessType.restaurant,
        "dialect": Dialect.eg,
        "tone": "friendly",
        "timezone": "Africa/Cairo",
        "hours": {
            **{d: _h("12:00", "23:30") for d in ("sat", "sun", "mon", "tue", "wed", "thu")},
            "fri": _h("14:00", "23:30"),
        },
        "handoff_keywords": ["موظف", "المدير", "شكوى", "عايز اكلم حد", "human"],
    },
    "catalog": [
        ("كشري صغير", "Small Koshari", "30", "كشري", "عدس ورز ومكرونة وصلصة ودقة"),
        ("كشري وسط", "Medium Koshari", "38", "كشري", None),
        ("كشري كبير", "Large Koshari", "45", "كشري", None),
        ("كشري عائلي", "Family Koshari", "120", "كشري", "يكفي 4 أفراد"),
        ("طاجن مكرونة بالسجق", "Pasta & Sausage Tagine", "70", "طواجن", None),
        ("طاجن مكرونة باللحمة", "Pasta & Beef Tagine", "85", "طواجن", None),
        ("فرخة مشوية كاملة", "Whole Grilled Chicken", "220", "مشويات", "مع رز وسلطة وعيش"),
        ("نص فرخة مشوية", "Half Grilled Chicken", "120", "مشويات", "مع رز وسلطة وعيش"),
        ("أرز باللبن", "Rice Pudding", "25", "حلويات", None),
        ("أم علي", "Om Ali", "40", "حلويات", None),
        ("شاي", "Tea", "10", "مشروبات", None),
        ("عصير مانجا فريش", "Fresh Mango Juice", "35", "مشروبات", None),
        ("بيبسي", "Pepsi", "15", "مشروبات", None),
    ],
    "currency": "EGP",
    "slots": [],
    "docs": [("معلومات المطعم.md", "restaurant_faq.md")],
}

CLINIC: dict[str, Any] = {
    "business": {
        "name": "عيادة د. سارة لطب الأسنان",
        "type": BusinessType.clinic,
        "dialect": Dialect.sa,
        "tone": "polite and reassuring",
        "timezone": "Asia/Riyadh",
        "hours": {d: _h("16:00", "22:00") for d in ("sat", "sun", "mon", "tue", "wed", "thu")},
        "handoff_keywords": ["موظف", "الاستقبال", "شكوى", "ابي اكلم احد", "human"],
    },
    "catalog": [
        ("كشف واستشارة", "Consultation", "200", "خدمات", "فحص شامل مع خطة علاج"),
        ("تنظيف أسنان", "Teeth Cleaning", "350", "خدمات", None),
        ("حشوة تجميلية", "Composite Filling", "450", "خدمات", "للسن الواحد"),
        ("علاج عصب", "Root Canal", "1200", "خدمات", "للسن الواحد"),
        ("خلع سن", "Tooth Extraction", "300", "خدمات", None),
        ("تبييض أسنان", "Teeth Whitening", "1500", "تجميل", "جلسة واحدة بالليزر"),
        ("تقويم معدني", "Metal Braces", "9000", "تقويم", "شامل المتابعة لمدة سنة ونصف"),
    ],
    "currency": "SAR",
    # weekday: 0=Mon ... 5=Sat, 6=Sun
    "slots": [(wd, time(16, 0), time(22, 0), 30, 1) for wd in (5, 6, 0, 1, 2, 3)],
    "docs": [("معلومات العيادة.md", "clinic_faq.md")],
}

PRESETS: dict[Kind, dict[str, Any]] = {"restaurant": RESTAURANT, "clinic": CLINIC}


async def seed_business(
    kind: Kind,
    owner_id: uuid.UUID,
    *,
    sessionmaker: async_sessionmaker[AsyncSession],
    storage: Storage,
    embeddings: EmbeddingProvider,
    settings: Settings,
    replace: bool = False,
) -> uuid.UUID:
    preset = PRESETS[kind]
    async with sessionmaker() as session:
        existing = await session.scalar(select(Business).where(Business.owner_user_id == owner_id))
        if existing is not None:
            if not replace:
                raise SystemExit("This owner already has a business (use --replace).")
            await session.execute(delete(Business).where(Business.id == existing.id))
        business = Business(owner_user_id=owner_id, **preset["business"])
        session.add(business)
        await session.flush()
        for name_ar, name_en, price, category, description in preset["catalog"]:
            session.add(
                CatalogItem(
                    business_id=business.id,
                    name_ar=name_ar,
                    name_en=name_en,
                    price=Decimal(price),
                    currency=preset["currency"],
                    category=category,
                    description=description,
                )
            )
        for weekday, start, end, minutes, capacity in preset["slots"]:
            session.add(
                SlotRule(
                    business_id=business.id,
                    weekday=weekday,
                    start_time=start,
                    end_time=end,
                    slot_minutes=minutes,
                    capacity=capacity,
                )
            )
        doc_ids = []
        for display_name, file_name in preset["docs"]:
            doc = Document(business_id=business.id, filename=display_name)
            doc.storage_path = f"{business.id}/{uuid.uuid4()}.md"
            await storage.upload(doc.storage_path, (DATA / file_name).read_bytes(), "text/markdown")
            session.add(doc)
            await session.flush()
            doc_ids.append(doc.id)
        await session.commit()
        business_id = business.id

    for doc_id in doc_ids:
        await ingest_document(
            doc_id,
            sessionmaker=sessionmaker,
            storage=storage,
            embeddings=embeddings,
            settings=settings,
        )
    return business_id


async def _owner_by_email(email: str) -> uuid.UUID:
    async with get_sessionmaker()() as session:
        owner = await session.scalar(
            text("select id from auth.users where lower(email) = lower(:e)"), {"e": email}
        )
    if owner is None:
        raise SystemExit("No user with that email. Sign up in the dashboard first.")
    return uuid.UUID(str(owner))


async def _main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=list(PRESETS))
    who = parser.add_mutually_exclusive_group(required=True)
    who.add_argument("--owner-email")
    who.add_argument("--owner-id", type=uuid.UUID)
    parser.add_argument("--replace", action="store_true", help="delete the owner's business first")
    args = parser.parse_args()

    owner = args.owner_id or await _owner_by_email(args.owner_email)
    business_id = await seed_business(
        args.kind,
        owner,
        sessionmaker=get_sessionmaker(),
        storage=get_storage(),
        embeddings=get_embeddings(),
        settings=get_settings(),
        replace=args.replace,
    )
    print(f"Seeded {args.kind} business {business_id}")


if __name__ == "__main__":
    asyncio.run(_main())
