"""Split text into overlapping chunks on paragraph/sentence boundaries (Arabic-aware)."""

import re

# Sentence ends: . ! ? plus Arabic question mark (؟), semicolon (؛) and full stop (۔).
_SENTENCE_END = re.compile(r"(?<=[.!?؟؛۔])\s+")


def _units(text: str) -> list[str]:
    """Paragraphs, further split into sentences when a paragraph is long."""
    units: list[str] = []
    for para in (p.strip() for p in text.split("\n")):
        if not para:
            continue
        units.extend(s.strip() for s in _SENTENCE_END.split(para) if s.strip())
    return units


def _hard_split(unit: str, size: int) -> list[str]:
    """Last resort for a single very long sentence: split on spaces near `size`."""
    pieces: list[str] = []
    while len(unit) > size:
        cut = unit.rfind(" ", 0, size)
        cut = cut if cut > size // 2 else size
        pieces.append(unit[:cut].strip())
        unit = unit[cut:].strip()
    if unit:
        pieces.append(unit)
    return pieces


def chunk_text(text: str, size: int = 900, overlap: int = 150) -> list[str]:
    if size <= 0 or not 0 <= overlap < size:
        raise ValueError("need size > 0 and 0 <= overlap < size")
    units: list[str] = []
    for unit in _units(text):
        units.extend(_hard_split(unit, size) if len(unit) > size else [unit])

    chunks: list[str] = []
    current: list[str] = []
    length = 0
    for unit in units:
        if current and length + len(unit) + 1 > size:
            chunks.append("\n".join(current))
            # Carry trailing units as overlap so facts at a boundary stay retrievable.
            carry: list[str] = []
            carried = 0
            for prev in reversed(current):
                if carried + len(prev) > overlap:
                    break
                carry.insert(0, prev)
                carried += len(prev) + 1
            current, length = carry, carried
        current.append(unit)
        length += len(unit) + 1
    if current:
        chunks.append("\n".join(current))
    return chunks
