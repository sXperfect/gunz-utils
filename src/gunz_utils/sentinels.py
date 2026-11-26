"""
Sentinel values for distinguishing "not supplied" from an explicit value.

An unset/missing sentinel answers a different question from ``None``: it means
"the caller did not pass this argument", whereas ``None`` is a genuine value a
caller may legitimately want to store. Use the singleton ``UNSET`` in default
positions and test with ``value is UNSET`` (or the ``is_unset`` helper).
"""

from __future__ import annotations

# =============================================================================
# METADATA
# =============================================================================
__author__ = "Yeremia Gunawan Adhisantoso"
__email__ = "yeremiag@gmail.com"
__license__ = "Clear BSD"

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================
from collections.abc import Callable, Mapping
from typing import Any, TypeVar, cast

T = TypeVar("T")


class UnsetType:
    """Singleton type whose only instance is the ``UNSET`` sentinel.

    ``UNSET`` is safe to use as a default because identity comparison
    (``value is UNSET``) can never collide with any caller-supplied value,
    including ``None``, booleans, and other falsy values.
    """

    __slots__ = ()
    _instance: UnsetType | None = None

    def __new__(
        cls,
    ) -> UnsetType:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __copy__(self) -> UnsetType:
        return self

    def __deepcopy__(self,
        memo: object,
    ) -> UnsetType:
        return self

    def __repr__(
        self,
    ) -> str:
        return "UNSET"

    def __bool__(
        self,
    ) -> bool:
        return False

    def __reduce__(
        self,
    ) -> tuple[type, tuple]:
        #? Return (class, ()) so pickling and unpickling reconstruct the same
        #? singleton across process boundaries (e.g. training workers).
        return (UnsetType, ())


UNSET = UnsetType()


def is_unset(
    value: object,
) -> bool:
    """Return True when ``value`` is the ``UNSET`` sentinel.

    Parameters
    ----------
    value : object
        The value to test.

    Returns
    -------
    bool
        True when ``value`` is the ``UNSET`` sentinel, False otherwise.
    """
    return value is UNSET


def default(
    value: T | UnsetType,
    fallback: T,
) -> T:
    """Return ``fallback`` when ``value`` is unset, else ``value``.

    Parameters
    ----------
    value : T or UnsetType
        A value or the ``UNSET`` sentinel.
    fallback : T
        The value to return when ``value`` is ``UNSET``.

    Returns
    -------
    T
        ``fallback`` if ``value`` is ``UNSET``, otherwise ``value``.
    """
    return fallback if value is UNSET else cast(T, value)


def default_factory(
    value: T | UnsetType,
    factory: Callable[[], T],
) -> T:
    """Return factory() when value is UNSET, else value.

    Parameters
    ----------
    value : T or UnsetType
        A value or the UNSET sentinel.
    factory : Callable[[], T]
        Callable returning a default value when value is UNSET.

    Returns
    -------
    T
        The computed or supplied value.
    """
    if not callable(factory):
        raise TypeError("factory must be callable")
    return factory() if value is UNSET else cast(T, value)


def omit_unset(
    mapping: Mapping[str, Any],
) -> dict[str, Any]:
    """Return a shallow copy of ``mapping`` excluding entries whose value is ``UNSET``.

    Explicit ``None`` values are preserved so callers can distinguish
    "not supplied" from "explicitly disabled".
    """
    return {key: val for key, val in mapping.items() if val is not UNSET}


def merge_non_unset(
    base: Mapping[str, Any],
    override: Mapping[str, Any],
) -> dict[str, Any]:
    """Overlay non-``UNSET`` keys from ``override`` onto ``base``.

    Explicit ``None`` values in ``override`` overwrite ``base`` entries,
    whereas ``UNSET`` entries leave ``base`` untouched.
    """
    merged = dict(base)
    for key, val in override.items():
        if val is not UNSET:
            merged[key] = val
    return merged


__all__ = [
    "UNSET",
    "UnsetType",
    "default",
    "default_factory",
    "is_unset",
    "merge_non_unset",
    "omit_unset",
]
