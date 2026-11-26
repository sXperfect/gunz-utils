"""Secret masking utilities for safe logging and display.

Provides functions to partially mask credential values (API keys, tokens,
passwords) so they can be safely printed, logged, or included in error
reports without leaking the underlying secret. The two main entry points
are :func:`redact` for masking a single value and :func:`redact_dict` for
recursively walking a nested configuration structure and masking only the
values whose keys match a known secret pattern.
"""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

import functools
import re
from collections.abc import Mapping, Set

# =============================================================================
# LOCAL APPLICATION IMPORTS
# =============================================================================
from ._version import __version__ as __version__

__author__ = "Yeremia Gunawan Adhisantoso"
__email__ = "yeremiag@gmail.com"
__license__ = "Clear BSD"
__all__ = ["redact", "redact_dict", "redact_text", "SECRET_PATTERNS"]

# ? Case-insensitive substring match against dict keys. A frozenset is used
# ? so membership tests are O(1) and the collection itself is immutable
# ? and hashable, preventing accidental mutation at runtime.
SECRET_PATTERNS: frozenset[str] = frozenset(
    {
        "access_key",
        "api_key",
        "apikey",
        "auth",
        "authorization",
        "bearer",
        "credential",
        "credentials",
        "id_token",
        "jwt",
        "passwd",
        "password",
        "private_key",
        "refresh_token",
        "secret",
        "secret_key",
        "session_token",
        "token",
    }
)

# ? Single canonical mask string. Reusing one constant avoids accidental
# ? format drift across callers (e.g. mixing '*' and '•' in log output)
# ? and keeps the redaction footprint short in tight log lines.
_MASK = "****"


def _validate_show_chars(
    show_chars: int,
) -> None:
    """_validate_show_chars() function.

    Parameters
    ----------
    show_chars : int
        show_chars parameter.
    """
    if (
        isinstance(show_chars, bool)
        or not isinstance(show_chars, int)
        or show_chars < 0
    ):
        raise ValueError("show_chars must be a non-negative integer")


def redact(
    value: object,
    *,
    show_chars: int = 2,
) -> object:
    """Mask a string value, preserving ``show_chars`` characters on each end.

    The default ``show_chars=2`` exposes only a small prefix/suffix while
    hiding the bulk of the secret; for very short strings this would
    reveal too much, so values whose length is ``<= 2 * show_chars`` are
    fully masked instead.

    Parameters
    ----------
    value : object
        The value to mask. Non-string inputs are returned unchanged so
        callers can pass arbitrary config dicts through without
        pre-filtering.
    show_chars : int, optional
        Number of characters to leave visible at the start and the end
        of the string. Must be non-negative. Defaults to ``2``.

    Returns
    -------
    object
        Either the masked string (same length preserved) or the
        original value if it was not a string.

    Examples
    --------
    >>> redact("hunter2")
    'h****2'
    >>> redact("hunter2", show_chars=4)
    'hunte****er2'
    >>> redact("hi")
    '****'
    >>> redact(12345)
    12345
    """
    _validate_show_chars(show_chars)
    if not isinstance(value, str):
        return value
    if show_chars == 0:
        return _MASK
    # ? Strings at or below the "reveal both ends" threshold contain
    # ? almost no hidden material, so we collapse them to the full mask
    # ? rather than exposing prefix == suffix.
    if len(value) <= 2 * show_chars:
        return _MASK
    return f"{value[:show_chars]}{_MASK}{value[-show_chars:]}"


@functools.lru_cache(maxsize=32)
def _get_patterns_regex(
    patterns: frozenset[str],
) -> re.Pattern[str]:
    """Compile a combined regular expression for fast secret key matching."""
    escaped = [re.escape(p) for p in sorted(patterns) if p]
    if not escaped:
        return re.compile(r"(?!)")
    return re.compile("|".join(escaped), re.IGNORECASE)


def _is_secret_key(
    key: object,
    patterns: frozenset[str],
) -> bool:
    """Return True if ``key`` (case-insensitively) contains any pattern.

    Parameters
    ----------
    key : object
        The dict key to inspect. Non-string keys (e.g. ``int``) are
        treated as non-secret.
    patterns : frozenset[str]
        Lower-case substrings to look for inside the key name.

    Returns
    -------
    bool
        ``True`` when at least one pattern appears in the lower-cased
        key, otherwise ``False``.
    """
    if not isinstance(key, str):
        return False
    return bool(_get_patterns_regex(patterns).search(key))


def redact_dict(
    d: object,
    *,
    patterns: frozenset[str] | None = None,
    show_chars: int = 2,
) -> object:
    """Recursively mask string values whose keys match secret patterns.

    Dicts and mappings are walked key by key; for each key that matches ``patterns``
    the associated value is passed through :func:`redact`, otherwise
    the value is recursed into so nested dicts and lists are handled.
    Lists, tuples, sets and frozensets are walked element by element. Anything else
    is returned unchanged. Cyclic structures are rejected with ValueError.

    Parameters
    ----------
    d : object
        The structure to redact. Typically a ``dict``; scalars and other
        non-collection types are returned as-is.
    patterns : frozenset[str] | None, optional
        Substring patterns used by :func:`_is_secret_key`. When ``None``
        (the default) the module-level :data:`SECRET_PATTERNS` is used.
    show_chars : int, optional
        Forwarded to :func:`redact` for every masked leaf value.

    Returns
    -------
    object
        A new structure with the same shape as ``d`` but with secret
        leaves masked. The input ``d`` is not mutated.
    """
    if patterns is None:
        patterns = SECRET_PATTERNS
    _validate_show_chars(show_chars)
    seen_ids: set[int] = set()

    def _walk(
        value: object,
        secret_context: bool = False,
    ) -> object:
        if isinstance(value, (Mapping, list, tuple, Set)):
            if id(value) in seen_ids:
                raise ValueError("cyclic structure detected in redact_dict")
            seen_ids.add(id(value))
            try:
                return _walk_collection(value, secret_context)
            finally:
                seen_ids.remove(id(value))
        return _walk_scalar(value, secret_context)

    def _walk_scalar(
        value: object,
        secret_context: bool,
    ) -> object:
        if secret_context:
            if isinstance(value, (str, bytes, bytearray, memoryview)):
                return _MASK
            return value
        return value

    def _walk_collection(
        value: object,
        secret_context: bool,
    ) -> object:
        if secret_context:
            if isinstance(value, Mapping):
                return {key: _walk(item, True) for key, item in value.items()}
            if isinstance(value, list):
                return [_walk(item, True) for item in value]
            if isinstance(value, tuple):
                return tuple(_walk(item, True) for item in value)
            if isinstance(value, frozenset):
                return frozenset(_walk(item, True) for item in value)
            if isinstance(value, Set):
                return {_walk(item, True) for item in value}
            return value

        if isinstance(value, Mapping):
            out: dict[object, object] = {}
            for key, item in value.items():
                secret = _is_secret_key(key, patterns)
                if secret:
                    if isinstance(item, str):
                        out[key] = redact(item, show_chars=show_chars)
                    elif isinstance(item, (Mapping, list, tuple, Set)):
                        out[key] = _walk(item, True)
                    elif item is None:
                        out[key] = None
                    else:
                        out[key] = _MASK
                else:
                    out[key] = _walk(item)
            return out
        if isinstance(value, list):
            return [_walk(item) for item in value]
        if isinstance(value, tuple):
            return tuple(_walk(item) for item in value)
        if isinstance(value, frozenset):
            return frozenset(_walk(item) for item in value)
        if isinstance(value, Set):
            return {_walk(item) for item in value}
        return value

    return _walk(d)


_SECRET_TEXT_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?"
            r"-----END [A-Z0-9 ]*PRIVATE KEY-----"
        ),
        "[REDACTED PRIVATE KEY]",
    ),
    (
        re.compile(r"\b(?:github_pat_[A-Za-z0-9_]{20,}|gh[pousr]_[A-Za-z0-9]{20,})\b"),
        _MASK,
    ),
    (re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), _MASK),
    (re.compile(r"(?i)\b(Bearer\s+)[A-Za-z0-9._\-+/=]{8,}"), r"\1" + _MASK),
    (re.compile(r"(https?://[^:/\s]+:)[^@/\s]+(@)"), r"\1" + _MASK + r"\2"),
)


def redact_text(
    text: str,
) -> str:
    """Redact common embedded secret tokens, PEM private keys, and URL passwords from
    text.
    """
    if not isinstance(text, str):
        raise TypeError(f"expected str, got {type(text).__name__}")
    out = text
    for pattern, repl in _SECRET_TEXT_PATTERNS:
        out = pattern.sub(repl, out)
    return out
