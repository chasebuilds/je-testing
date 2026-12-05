"""Cross-platform path handling and spreadsheet formula-injection guard."""

from __future__ import annotations

import re
from pathlib import Path, PurePath

# Leading characters that make Excel, LibreOffice or Sheets treat a cell as a formula.
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r", "\n", "＝", "＋", "－", "＠")

_WIN_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}
_BAD_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def guard_cell(value: object) -> object:
    """Prefix text that a spreadsheet would run as a formula. Numbers pass through."""
    if isinstance(value, str) and value.startswith(FORMULA_PREFIXES):
        return "'" + value
    return value


def safe_name(name: str, default: str = "file") -> str:
    """A file name that is valid on both Windows and POSIX (no separators, no reserved names)."""
    cleaned = _BAD_CHARS.sub("_", name).strip().rstrip(". ")
    cleaned = cleaned.lstrip(".") or default
    if cleaned.split(".")[0].upper() in _WIN_RESERVED:
        cleaned = "_" + cleaned
    return cleaned[:120]


def child_path(base: PurePath, name: str) -> PurePath:
    """Join a sanitised name under base. Works with any PurePath flavour, never escapes base."""
    child = base / safe_name(name)
    if child.parent != base:
        raise ValueError(f"refusing path outside {base}: {name!r}")
    return child


def user_path(text: str) -> Path:
    """Expand ~ and normalise a user-supplied path for the running OS."""
    return Path(text).expanduser()
