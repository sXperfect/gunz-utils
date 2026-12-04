"""Standardized service health-check model."""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

# =============================================================================
# THIRD-PARTY IMPORTS
# =============================================================================
from pydantic import BaseModel, Field

__all__ = ["HealthStatus"]


class HealthStatus(BaseModel):
    """Standardized diagnostic payload returned by ``check_health`` tools.

    ``status`` gives the overall verdict (``"HEALTHY"`` or ``"UNHEALTHY"``).
    ``message`` explains it. ``checks`` maps individual probes to boolean
    results, and ``version`` identifies the reporting server.
    """

    status: str
    message: str
    checks: dict[str, bool] = Field(default_factory=dict)
    version: str
