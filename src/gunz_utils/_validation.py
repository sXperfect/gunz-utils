"""Shared internal domain validation helpers for zero-dependency gunz_utils modules."""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

import math


def require_positive_int(
    value: int,
    name: str,
) -> int:
    """Validate that ``value`` is a strict integer >= 1."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{name} must be a positive integer")
    return value


def require_non_negative_int(
    value: int,
    name: str,
) -> int:
    """Validate that ``value`` is a strict integer >= 0."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{name} must be a non-negative integer")
    return value


def require_finite_float(
    value: float,
    name: str,
) -> float:
    """Validate that ``value`` is a finite real number."""
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(float(value))
    ):
        raise ValueError(f"{name} must be a finite float")
    return float(value)


def require_non_empty_str(
    value: str,
    name: str,
) -> str:
    """Validate that ``value`` is a non-empty string."""
    if not isinstance(value, str) or not value:
        raise ValueError(f"{name} must be a non-empty str")
    return value


def require_probability(
    value: float,
    name: str,
) -> float:
    """Validate that ``value`` is a finite float in ``[0.0, 1.0]``."""
    val = require_finite_float(value, name)
    if val < 0.0 or val > 1.0:
        raise ValueError(f"{name} must be between 0.0 and 1.0")
    return val
