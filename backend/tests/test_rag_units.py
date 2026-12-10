import pytest

from app.llm.embeddings import FakeEmbeddings
from app.rag.chunking import chunk_text
from app.rag.loaders import EmptyDocumentError, UnsupportedFileError, extract_text
from app.rag.retrieval import keyword_query
from app.rag.text import normalize, tokenize
from tests.rag_helpers import FIXTURES, clinic_docx, simple_pdf


def test_normalize_arabic_variants() -> None:
    assert normalize("أسعارُ") == normalize("اسعار")
    assert normalize("إستشارة") == normalize("استشاره")
    assert normalize("مستشفى") == normalize("مستشفي")
    assert normalize("الوجبـــات") == "الوجبات"
    assert normalize("١٢٣") == "123"
    assert normalize("PIZZA") == "pizza"


def test_tokenize_drops_stopwords() -> None:
    assert tokenize("بكام الكشري في المطعم؟") == ["بكام", "الكشري", "المطعم"]


def test_keyword_query_is_or_of_unique_tokens() -> None:
    assert keyword_query("كشري كشري كبير") == "كشري | الكشري | كبير | الكبير"
    assert keyword_query("الكشري pizza") == "الكشري | كشري | pizza"
    assert keyword_query("في من هو") is None


def test_chunking_respects_size_and_overlaps() -> None:
    sentences = [f"الجملة رقم {i} فيها معلومة مهمة عن المطعم." for i in range(60)]
    chunks = chunk_text(" ".join(sentences), size=300, overlap=80)
    assert len(chunks) > 3
    assert all(len(c) <= 300 for c in chunks)
    # Overlap: each chunk starts with the tail of the previous one.
    assert chunks[1].split("\n")[0] in chunks[0]


def test_chunking_splits_on_arabic_question_mark() -> None:
    chunks = chunk_text("عندكم توصيل؟ أيوه عندنا توصيل.", size=20, overlap=0)
    assert chunks[0] == "عندكم توصيل؟"


def test_chunking_hard_splits_long_sentence() -> None:
    chunks = chunk_text("كلمة " * 400, size=100, overlap=0)
    assert all(len(c) <= 100 for c in chunks)


def test_extract_txt_utf8_and_cp1256() -> None:
    text = (FIXTURES / "menu_restaurant_ar.txt").read_text(encoding="utf-8")
    assert "كشري" in extract_text("menu.txt", text.encode("utf-8"))
    assert "كشري" in extract_text("menu.txt", "كشري كبير".encode("cp1256"))


def test_extract_docx_includes_tables() -> None:
    text = extract_text("clinic.docx", clinic_docx())
    assert "مواعيد العيادة" in text
    assert "تنظيف أسنان | 350 ريال" in text


def test_extract_pdf() -> None:
    assert "Free delivery above 300 EGP" in extract_text(
        "policy.pdf", simple_pdf("Free delivery above 300 EGP")
    )


def test_extract_rejects_unsupported_and_empty() -> None:
    with pytest.raises(UnsupportedFileError):
        extract_text("photo.jpg", b"...")
    with pytest.raises(EmptyDocumentError):
        extract_text("blank.txt", b"   \n  ")


async def test_fake_embeddings_similarity() -> None:
    emb = FakeEmbeddings()
    [a, b, c] = await emb.embed(
        ["سعر الكشري الكبير", "الكشري الكبير بكام", "مواعيد العيادة"], "query"
    )

    def cos(x: list[float], y: list[float]) -> float:
        return sum(i * j for i, j in zip(x, y, strict=True))

    assert cos(a, b) > cos(a, c)
