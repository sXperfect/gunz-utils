"""Tests for the standardized HealthStatus model."""

from __future__ import annotations

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

# =============================================================================
# THIRD-PARTY IMPORTS
# =============================================================================
import pytest
from pydantic import ValidationError

# =============================================================================
# LOCAL APPLICATION IMPORTS
# =============================================================================
from gunz_utils import HealthStatus


def test_health_status_round_trip() -> None:
    """The model serializes to the JSON shape check_health tools emit."""
    payload = HealthStatus(
        status="HEALTHY",
        message="All systems operational.",
        checks={"api_reachable": True, "auth_valid": True},
        version="0.1.0",
    )
    data = payload.model_dump(mode="json")
    assert data["status"] == "HEALTHY"
    assert data["checks"]["api_reachable"] is True
    assert data["version"] == "0.1.0"


def test_health_status_defaults_checks_to_empty() -> None:
    """``checks`` defaults to an empty mapping."""
    payload = HealthStatus(status="UNHEALTHY", message="boom", version="0.1.0")
    assert payload.checks == {}


@pytest.mark.parametrize(
    ("missing"),
    ["status", "message", "version"],
)
def test_health_status_requires_core_fields(
    missing: str,
) -> None:
    """Core fields are required."""
    kwargs: dict[str, str] = {
        "status": "HEALTHY",
        "message": "ok",
        "version": "0.1.0",
    }
    del kwargs[missing]
    with pytest.raises(ValidationError):
        HealthStatus(**kwargs)  # type: ignore[arg-type]
