import re

_PARAGRAPH_SEPARATOR = re.compile(r'\n\s*\n')


def first_n_paragraphs(text: str, n: int | None) -> str:
    """Return the first `n` paragraphs of `text` (split by blank lines).

    If `n` is None or non-positive, return the original text unchanged.
    """
    if not n or n <= 0:
        return text
    paragraphs = _PARAGRAPH_SEPARATOR.split(text.strip())
    return '\n\n'.join(paragraphs[:n]).strip()
