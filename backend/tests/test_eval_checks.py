from app.eval.cases import Expect, check_turn, detect_language, load_suites
from app.models import ConversationStatus

BOT = ConversationStatus.bot


def test_suites_load_and_cover_both_businesses() -> None:
    suites = {s.business: s for s in load_suites()}
    assert len(suites["restaurant"].cases) >= 20
    assert len(suites["clinic"].cases) >= 20
    tags = {t for s in suites.values() for c in s.cases for t in c.tags}
    for required in ("order", "booking", "handoff", "out_of_scope", "missing_info", "eg", "sa"):
        assert required in tags


def test_include_is_normalized() -> None:
    expect = Expect(include=["أسعار", "45"], include_any=["إجازة", "مغلق"])
    assert check_turn(expect, "الاسعار: ٤٥ جنيه، والجمعه اجازه", [], BOT, 0, 0) == []


def test_failures_are_reported() -> None:
    expect = Expect(
        tools=["list_catalog"],
        not_tools=["create_order"],
        exclude=["ببلاش"],
        orders=0,
        status=ConversationStatus.human,
        language="en",
    )
    failures = check_turn(expect, "الكشري ببلاش", ["create_order"], BOT, 1, 0)
    assert len(failures) == 6


def test_any_tools() -> None:
    expect = Expect(any_tools=["check_availability", "book_appointment"])
    assert check_turn(expect, "x", ["book_appointment"], BOT, 0, 0) == []
    assert check_turn(expect, "x", [], BOT, 0, 0) != []


def test_detect_language() -> None:
    assert detect_language("We deliver within Zagazig only, 15 EGP") == "en"
    assert detect_language("بنوصّل الزقازيق بس، التوصيل 15 جنيه") == "ar"
