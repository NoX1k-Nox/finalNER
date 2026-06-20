import re
import unicodedata

_NON_ALNUM = re.compile(r'[^A-Za-z0-9_]+')
_LEADING_DIGIT = re.compile(r'^[0-9]')


def to_python_identifier(value: str, fallback_prefix: str = 'X') -> str:
    """Coerce an arbitrary string into a valid Python class-name identifier.

    Strips diacritics, replaces non-alphanumerics with underscores, prefixes
    leading digits, and never returns an empty string.
    """
    if not value:
        return f'{fallback_prefix}_unnamed'
    normalized = unicodedata.normalize('NFKD', value)
    ascii_str = normalized.encode('ascii', 'ignore').decode('ascii')
    cleaned = _NON_ALNUM.sub('_', ascii_str).strip('_')
    if not cleaned:
        return f'{fallback_prefix}_unnamed'
    if _LEADING_DIGIT.match(cleaned):
        cleaned = f'_{cleaned}'
    return cleaned
