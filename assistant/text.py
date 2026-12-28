"""Reversible offsets into a single page, paragraph or line. Never join unrelated rows."""

import re
import unicodedata

PROFILE = "blocks-1050-90-ru-simple-v1"
WIDTH = 1050
OVERLAP = 90
DASHES = str.maketrans({ch: "-" for ch in "‑–—−‒‐"})
CODE = re.compile(
    r"(?<!\w)(?:"
    r"гост\s*(?:р\s*)?\d+(?:\.\d+)*(?:\s*-\s*\d+)?"
    r"|(?:кнс|нс|скв|dn|ду)\s*-?\s*\d+(?:[а-яa-z])?"
    r"|\d+(?:[.,]\d+)?\s*(?:квт|м[³3]/ч|мм|мпа)"
    r"|[a-zа-яёіў]{1,10}-\d+(?:[-.]\d+)*(?:[a-zа-яёіў])?"
    r")(?!\w)",
    re.IGNORECASE,
)


def codes_in(text):
    source = text.translate(DASHES)
    for match in CODE.finditer(source):
        value = re.sub(r"\s+", "", match.group().lower()).replace(",", ".").replace("³", "3")
        value = re.sub(r"^(кнс|нс|скв|dn|ду)-", r"\1", value)
        yield match.start(), match.end(), value


def analyze(query):
    normalized = unicodedata.normalize("NFC", query).translate(DASHES)
    found = list(codes_in(normalized))
    codes = sorted({code for _, _, code in found})
    words = CODE.sub(" ", normalized)
    return codes, words.strip()


def segments(text):
    # Compute full designations once, before a boundary can split their number or year.
    codes = iter(codes_in(text))
    current = next(codes, None)
    overlaps = []
    start = 0
    while start < len(text):
        end = min(start + WIDTH, len(text))
        if end < len(text):
            boundary = text.rfind(" ", end - 150, end)
            if boundary > start:
                end = boundary
        part = text[start:end]
        if part.strip():
            overlaps = [span for span in overlaps if span[0] >= start]
            while current and current[0] < end:
                overlaps.append(current)
                current = next(codes, None)
            keys = sorted(
                {code for left, right, code in overlaps if left >= start and right <= end}
            )
            yield start, end, part, keys
        if end == len(text):
            break
        start = end - OVERLAP
