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

    Attributes
    ----------
    status : str
        Overall health verdict, ``"HEALTHY"`` or ``"UNHEALTHY"``.
    message : str
        Human-readable summary of the verdict.
    checks : dict[str, bool]
        Individual boolean probe results (API reachability, auth, ...).
    version : str
        Version of the reporting server.
    """

    status: str
    message: str
    checks: dict[str, bool] = Field(default_factory=dict)
    version: str
