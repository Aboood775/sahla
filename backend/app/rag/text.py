"""Arabic-aware text normalization and tokenization shared by chunking, FTS and fake embeddings."""

import re
import unicodedata

# Harakat, tanween, shadda, sukun, superscript alef, Quranic marks.
_DIACRITICS = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭ]")
_TATWEEL = "ـ"
_LETTER_MAP = str.maketrans(
    {
        "أ": "ا",
        "إ": "ا",
        "آ": "ا",
        "ٱ": "ا",
        "ى": "ي",
        "ة": "ه",
        "ؤ": "و",
        "ئ": "ي",
        # Arabic-Indic and Persian digits -> ASCII
        **{chr(0x0660 + i): str(i) for i in range(10)},
        **{chr(0x06F0 + i): str(i) for i in range(10)},
    }
)
_TOKEN = re.compile(r"\w+", re.UNICODE)
_WS = re.compile(r"[ \t ]+")

# Very common words that hurt keyword matching (Egyptian/Saudi/MSA + English).
STOPWORDS = frozenset(
    """
    في من الى الي عن مع هو هي هم انا انت احنا ده دي دا اللي الذي التي ما ماذا هل لو يا و او ثم
    كان كانت يكون عند عندكم عندك فيه فيها بس كده كدا ايه اية ازاي فين امتى قد لا لم لن ان انه انها
    the a an is are was were be to of in on at for and or with by it this that what how do does
    """.split()
)
# "على" is left out on purpose: normalized it equals the common name "علي".


def _normalized_stopwords() -> frozenset[str]:
    return frozenset(normalize(w) for w in STOPWORDS)


def normalize(text: str) -> str:
    """Canonical matching form: NFKC, no diacritics/tatweel, unified alef/yaa/taa, lowercase."""
    text = unicodedata.normalize("NFKC", text)
    text = _DIACRITICS.sub("", text).replace(_TATWEEL, "")
    return text.translate(_LETTER_MAP).lower()


def tokenize(text: str, *, drop_stopwords: bool = True) -> list[str]:
    tokens = _TOKEN.findall(normalize(text))
    if drop_stopwords:
        tokens = [t for t in tokens if t not in _NORMALIZED_STOPWORDS and len(t) > 1]
    return tokens


def clean_whitespace(text: str) -> str:
    """Collapse runs of spaces and blank lines while keeping paragraph breaks."""
    lines = [_WS.sub(" ", line).strip() for line in text.replace("\r\n", "\n").split("\n")]
    out: list[str] = []
    for line in lines:
        if line or (out and out[-1]):
            out.append(line)
    return "\n".join(out).strip()


_NORMALIZED_STOPWORDS = _normalized_stopwords()
