"""Shared low-level python utilities for the Gunz ecosystem."""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

from typing import Any

# =============================================================================
# LOCAL APPLICATION IMPORTS
# =============================================================================
from .async_utils import cancel_and_wait, with_timeout
from .cache import CacheInfo, SingleFlight, async_ttl_cache, ttl_cache
from .collections import group_by, index_by, partition, unique
from .concurrency import (
    gather_limited,
    map_concurrent,
    map_unordered,
    process_imap,
    process_map,
)
from .config import env_overrides, merge_configs
from .context import (
    correlation_id,
    ensure_correlation_id,
    operation_context,
    reset_correlation_id,
    set_correlation_id,
)
from .deprecation import GunzDeprecationWarning, deprecated
from .diagnostics import exception_dict
from .dict_utils import deep_get, deep_merge, deep_pop, deep_set
from .enums import BaseIntEnum, BaseStrEnum, OptionalBaseStrEnum
from .env import env, env_bool, env_float, env_int, env_list
from .faults import FailAfter, FaultSequence
from .formatting import format_bytes, format_count, format_duration
from .hashing import (
    DEFAULT_ALGO,
    DEFAULT_CHUNK_SIZE,
    SUPPORTED_ALGOS,
    content_hash,
    file_hash,
    short_hash,
)
from .identifiers import deterministic_id, is_valid_uuid, new_id, short_id
from .io import atomic_write
from .iteration import batched, chunked, first, flatten, windowed
from .parsing import parse_bool, safe_bool, safe_float, safe_int
from .rate_limit import AsyncRateLimiter
from .redaction import SECRET_PATTERNS, redact, redact_dict
from .resilience import (
    AsyncBulkhead,
    AsyncCircuitBreaker,
    CircuitOpenError,
    CircuitState,
)
from .result import Result
from .retry import async_retry, retry
from .security import (
    is_safe_relative_path,
    open_path_under_base,
    safe_path_join,
    sanitize_filename,
)
from .sentinels import UNSET, UnsetType, default, is_unset
from .serialization import canonical_json, json_dumps, json_loads, to_jsonable
from .spec import coerce_spec_sequence, from_object_or_fields
from .subprocess import (
    CommandError,
    CommandOutputLimitError,
    CommandResult,
    run_command,
    run_command_async,
)
from .testing import eventually, eventually_async, temporary_env
from .text import blank_spans, deduplicate_spans, strip_problematic_chars, word_pattern
from .time_utils import expired, monotonic_deadline, remaining, utc_now
from .timing import Timer, timer
from .upstream_protocol import (
    BaseUpstream,
    PolicyUpstream,
    UpstreamAuthError,
    UpstreamClient,
    UpstreamError,
    UpstreamNotFoundError,
    UpstreamTimeoutError,
    UpstreamUnavailableError,
)


def _resolve_package_version() -> str:
    """Return the shared installed-distribution version.

    Returns
    -------
    str
        The result of the operation.
    """
    from ._version import __version__

    return __version__


__version__ = _resolve_package_version()


_LAZY: dict[str, str] = {
    "GunzBaseModel": ".models",
    "HealthStatus": ".health",
    "type_checked": ".ext.validation_pydantic",
    "resolve_project_root": ".ext.project_gitpython",
    "setup_notebook": ".notebook",
    "ArtifactCache": ".notebook_assets",
    "NotebookAssets": ".notebook_assets",
    "apply_plot_style": ".notebook_assets",
    "autolink_terms": ".notebook_assets",
    "display_figure_card": ".notebook_assets",
    "display_run_info": ".notebook_assets",
    "display_table": ".notebook_assets",
    "file_fingerprint": ".notebook_assets",
    "find_terms_markdown": ".notebook_assets",
    "parse_terms_markdown": ".notebook_assets",
    "render_with_glossary": ".notebook_assets",
    "resolve_data_root": ".notebook_assets",
    "run_notebook": ".notebook_assets",
    "summarize_caption": ".notebook_assets",
    "sync_term_tooltips": ".notebook_assets",
    "setup_logging": ".ext.observability_loguru",
    "encrypt": ".ext.secure_crypto",
    "decrypt": ".ext.secure_crypto",
    "get_derived_key": ".ext.secure_crypto",
    "get_system_passphrase": ".ext.secure_crypto",
    "SecureStore": ".ext.secure_store",
    "SecretMetadata": ".ext.secure_store",
}


def __getattr__(
    name: str,
) -> Any:
    """Resolve lazily imported optional package attributes."""
    if name not in _LAZY:
        raise AttributeError(f"module 'gunz_utils' has no attribute {name!r}")
    import importlib

    #? _LAZY is a static allowlist of literal module names, so this lazy
    #? import is not an arbitrary dynamic import (GS045 is a false positive).
    return getattr(
        importlib.import_module(_LAZY[name], __name__),  # gunz-style: ignore[GS045]
        name,
    )


def __dir__() -> list[str]:
    return sorted(list(globals().keys()) + list(_LAZY.keys()))


__all__ = [
    "cancel_and_wait",
    "with_timeout",
    "group_by",
    "index_by",
    "partition",
    "unique",
    "env_overrides",
    "correlation_id",
    "ensure_correlation_id",
    "operation_context",
    "reset_correlation_id",
    "set_correlation_id",
    "merge_configs",
    "GunzDeprecationWarning",
    "deprecated",
    "exception_dict",
    "HealthStatus",
    "env",
    "env_bool",
    "env_float",
    "env_int",
    "env_list",
    "deterministic_id",
    "is_valid_uuid",
    "new_id",
    "short_id",
    "AsyncRateLimiter",
    "AsyncBulkhead",
    "AsyncCircuitBreaker",
    "CircuitOpenError",
    "CircuitState",
    "Result",
    "eventually",
    "eventually_async",
    "temporary_env",
    "expired",
    "monotonic_deadline",
    "remaining",
    "utc_now",
    "CacheInfo",
    "SingleFlight",
    "async_ttl_cache",
    "ttl_cache",
    "gather_limited",
    "map_concurrent",
    "map_unordered",
    "process_imap",
    "process_map",
    "retry",
    "async_retry",
    "canonical_json",
    "json_dumps",
    "json_loads",
    "to_jsonable",
    "CommandError",
    "CommandOutputLimitError",
    "CommandResult",
    "run_command",
    "run_command_async",
    "BaseIntEnum",
    "BaseStrEnum",
    "OptionalBaseStrEnum",
    "atomic_write",
    "batched",
    "chunked",
    "content_hash",
    "DEFAULT_ALGO",
    "DEFAULT_CHUNK_SIZE",
    "deep_get",
    "deep_merge",
    "deep_pop",
    "deep_set",
    "file_hash",
    "first",
    "flatten",
    "FailAfter",
    "FaultSequence",
    "format_bytes",
    "format_count",
    "format_duration",
    "parse_bool",
    "safe_bool",
    "safe_float",
    "safe_int",
    "is_safe_relative_path",
    "sanitize_filename",
    "open_path_under_base",
    "safe_path_join",
    "SECRET_PATTERNS",
    "redact",
    "redact_dict",
    "UNSET",
    "UnsetType",
    "default",
    "is_unset",
    "from_object_or_fields",
    "coerce_spec_sequence",
    "short_hash",
    "SUPPORTED_ALGOS",
    "Timer",
    "timer",
    "UpstreamClient",
    "BaseUpstream",
    "PolicyUpstream",
    "UpstreamError",
    "UpstreamTimeoutError",
    "UpstreamAuthError",
    "UpstreamNotFoundError",
    "UpstreamUnavailableError",
    "GunzBaseModel",
    "type_checked",
    "resolve_project_root",
    "setup_notebook",
    "ArtifactCache",
    "NotebookAssets",
    "apply_plot_style",
    "autolink_terms",
    "display_figure_card",
    "display_run_info",
    "display_table",
    "file_fingerprint",
    "find_terms_markdown",
    "parse_terms_markdown",
    "render_with_glossary",
    "resolve_data_root",
    "run_notebook",
    "summarize_caption",
    "sync_term_tooltips",
    "setup_logging",
    "encrypt",
    "decrypt",
    "get_derived_key",
    "get_system_passphrase",
    "SecureStore",
    "SecretMetadata",
    "blank_spans",
    "deduplicate_spans",
    "strip_problematic_chars",
    "windowed",
    "word_pattern",
    "__version__",
]
