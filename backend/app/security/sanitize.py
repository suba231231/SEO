import html
from typing import Any

FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def escape_html(value: Any) -> str:
    """Escape untrusted crawled or user-supplied strings for safe HTML rendering."""
    if value is None:
        return ""
    return html.escape(str(value), quote=True)


def neutralize_csv_cell(value: Any) -> str:
    """Prevent spreadsheet formula injection (CWE-1236) in CSV exports."""
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in FORMULA_PREFIXES:
        return f"'{text}"
    return text
