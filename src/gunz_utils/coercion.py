"""Dynamic type coercion, schema normalization, and detailed conversion diagnostics."""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

import math
import re
from collections.abc import Callable, Iterable, Mapping
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from enum import Enum
from pathlib import Path
from typing import Any, Literal, TypeVar, Union, get_args, get_origin
from uuid import UUID

T = TypeVar("T")


class CoercionError(ValueError):
    """Raised when value cannot be coerced into the target type."""

    def __init__(self,
        message: str,
        *,
        value: Any = None,
        target_type: type | None = None,
        field_path: str = "",
    ) -> None:
        super().__init__(message)
        self.value = value
        self.target_type = target_type
        self.field_path = field_path


def format_coercion_error(
    exc: CoercionError,
    path: str = "",
) -> str:
    """Format a CoercionError with hierarchical path details."""
    effective_path = path or exc.field_path or "<root>"
    return f"coercion error at '{effective_path}': {exc}"


def coerce_bool(
    value: Any,
) -> bool:
    """Coerce boolean values from strings, integers, or booleans."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        if isinstance(value, float) and math.isnan(value):
            raise CoercionError(
                "cannot coerce NaN to bool",
                value=value,
                target_type=bool,
            )
        return value != 0
    if isinstance(value, str):
        v = value.strip().lower()
        if v in ("true", "1", "yes", "y", "t", "on"):
            return True
        if v in ("false", "0", "no", "n", "f", "off"):
            return False
    raise CoercionError(
    f"cannot coerce {value!r} to bool",
    value=value,
     target_type=bool)


def coerce_int(
    value: Any,
) -> int:
    """Coerce integer values rejecting booleans and non-finite floats."""
    if isinstance(value, bool):
        raise CoercionError(
    "boolean is not accepted as int",
    value=value,
     target_type=int)
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise CoercionError(
    f"cannot coerce non-finite float {value} to int",
    value=value,
     target_type=int)
        return int(value)
    if isinstance(value, str):
        try:
            return int(value.strip())
        except ValueError:
            pass
    raise CoercionError(f"cannot coerce {value!r} to int", value=value, target_type=int)


def coerce_float(
    value: Any,
    *,
    allow_nan: bool = False,
    allow_inf: bool = False,
) -> float:
    """Coerce floating-point values rejecting booleans."""
    if isinstance(value, bool):
        raise CoercionError(
    "boolean is not accepted as float",
    value=value,
     target_type=float)
    if isinstance(value, (int, float)):
        val = float(value)
    elif isinstance(value, str):
        try:
            val = float(value.strip())
        except ValueError:
            raise CoercionError(
    f"cannot coerce {value!r} to float",
    value=value,
     target_type=float) from None
    else:
        raise CoercionError(
    f"cannot coerce {value!r} to float",
    value=value,
     target_type=float)

    if math.isnan(val) and not allow_nan:
        raise CoercionError("NaN is not allowed", value=value, target_type=float)
    if math.isinf(val) and not allow_inf:
        raise CoercionError("Infinity is not allowed", value=value, target_type=float)
    return val


def coerce_datetime(
    value: Any,
) -> datetime:
    """Coerce ISO formatted strings, integers (unix epoch), or datetimes."""
    if isinstance(value, datetime):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if not math.isfinite(float(value)):
            raise CoercionError(
                f"cannot coerce non-finite timestamp {value!r} to datetime",
                value=value,
                target_type=datetime,
            )
        return datetime.fromtimestamp(value, tz=UTC)
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            pass
    raise CoercionError(
    f"cannot coerce {value!r} to datetime",
    value=value,
     target_type=datetime)


def coerce_path(
    value: Any,
) -> Path:
    """Coerce strings or paths to a Path instance."""
    if isinstance(value, (str, Path)):
        return Path(value)
    raise CoercionError(
    f"cannot coerce {value!r} to Path",
    value=value,
     target_type=Path)


class MultiCoercionError(CoercionError):
    """Raised when collect_all_errors=True finds one or more field coercion failures."""

    def __init__(self,
        errors: list[CoercionError],
    ) -> None:
        summary = "; ".join(format_coercion_error(e) for e in errors)
        super().__init__(summary)
        self.errors = errors


def coerce_uuid(
    value: Any,
) -> UUID:
    """Coerce string or bytes to UUID."""
    if isinstance(value, UUID):
        return value
    try:
        if isinstance(value, bytes):
            return UUID(bytes=value)
        return UUID(str(value).strip())
    except Exception as exc:
        raise CoercionError(
            f"cannot coerce {value!r} to UUID", value=value, target_type=UUID
        ) from exc


def coerce_decimal(
    value: Any,
) -> Decimal:
    """Coerce string, int, or finite float to Decimal."""
    if isinstance(value, bool):
        raise CoercionError(
            "boolean is not accepted as Decimal", value=value, target_type=Decimal
        )
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise CoercionError(
                "non-finite Decimal not allowed", value=value, target_type=Decimal
            )
        return value
    if isinstance(value, float) and not math.isfinite(value):
        raise CoercionError(
            "non-finite float not allowed as Decimal",
            value=value,
            target_type=Decimal,
        )
    try:
        d = Decimal(str(value).strip())
        if not d.is_finite():
            raise CoercionError(
                "non-finite Decimal not allowed", value=value, target_type=Decimal
            )
        return d
    except (InvalidOperation, ValueError) as exc:
        raise CoercionError(
            f"cannot coerce {value!r} to Decimal", value=value, target_type=Decimal
        ) from exc


def coerce_date(
    value: Any,
) -> date:
    """Coerce ISO date string or datetime to date."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value.strip())
        except ValueError:
            pass
    raise CoercionError(
        f"cannot coerce {value!r} to date", value=value, target_type=date
    )


_DURATION_RE = re.compile(r"^\s*(?:(\d+(?:\.\d+)?)\s*(ms|s|m|h|d)\s*)+$")
_DURATION_PART_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(ms|s|m|h|d)")
_DURATION_MULT = {"ms": 0.001, "s": 1.0, "m": 60.0, "h": 3600.0, "d": 86400.0}


def coerce_timedelta(
    value: Any,
) -> timedelta:
    """Coerce seconds or duration strings (e.g. '5m', '2h30m', '500ms') to timedelta."""
    if isinstance(value, timedelta):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if not math.isfinite(float(value)):
            raise CoercionError(
                "non-finite timedelta", value=value, target_type=timedelta
            )
        return timedelta(seconds=float(value))
    if isinstance(value, str) and _DURATION_RE.match(value):
        total_s = sum(
            float(num) * _DURATION_MULT[unit]
            for num, unit in _DURATION_PART_RE.findall(value)
        )
        return timedelta(seconds=total_s)
    raise CoercionError(
        f"cannot coerce {value!r} to timedelta", value=value, target_type=timedelta
    )


class CoercionRegistry:
    """Extensible registry of type coercers."""

    def __init__(self) -> None:
        self._coercers: dict[type, Callable[[Any], Any]] = {
            bool: coerce_bool,
            int: coerce_int,
            float: coerce_float,
            str: str,
            datetime: coerce_datetime,
            date: coerce_date,
            timedelta: coerce_timedelta,
            Decimal: coerce_decimal,
            UUID: coerce_uuid,
            Path: coerce_path,
        }

    def register(self,
        target_type: type,
        coercer: Callable[[Any], Any],
    ) -> None:
        """Register a custom coercer for a type."""
        self._coercers[target_type] = coercer

    def coerce(self,
        value: Any,
        target_type: Any,
    ) -> Any:
        """Coerce value to target_type using registered coercers and generic hints."""
        if value is None:
            return None
        origin = get_origin(target_type)
        if origin is Union or str(origin) == "<class 'types.UnionType'>":
            args = get_args(target_type)
            for arg in args:
                if arg is type(None):
                    continue
                try:
                    return self.coerce(value, arg)
                except CoercionError:
                    continue
            raise CoercionError(
                f"cannot coerce {value!r} to {target_type}",
                value=value,
                target_type=None,
            )
        if origin is Literal:
            allowed = get_args(target_type)
            if value in allowed:
                return value
            raise CoercionError(
                f"value {value!r} not in {allowed!r}",
                value=value,
                target_type=None,
            )
        if origin is list:
            elem_args = get_args(target_type)
            elem_type = elem_args[0] if elem_args else Any
            if isinstance(value, (str, bytes, bytearray)) or not isinstance(
                value, Iterable
            ):
                raise CoercionError(
                    f"cannot coerce {value!r} to list",
                    value=value,
                    target_type=list,
                )
            return [
                self.coerce(item, elem_type) if elem_type is not Any else item
                for item in value
            ]
        if isinstance(target_type, type) and issubclass(target_type, Enum):
            if isinstance(value, target_type):
                return value
            try:
                return target_type(value)
            except ValueError:
                if isinstance(value, str) and value in target_type.__members__:
                    return target_type.__members__[value]
                raise CoercionError(
                    f"cannot coerce {value!r} to Enum {target_type.__name__}",
                    value=value,
                    target_type=target_type,
                ) from None

        coercer = self._coercers.get(target_type)
        if coercer is not None:
            return coercer(value)
        if isinstance(target_type, type) and isinstance(value, target_type):
            return value
        try:
            return target_type(value)
        except Exception as exc:
            tname = getattr(target_type, "__name__", repr(target_type))
            raise CoercionError(
                f"failed to coerce {value!r} to {tname}: {exc}",
                value=value,
                target_type=target_type if isinstance(target_type, type) else None,
            ) from exc


_DEFAULT_REGISTRY = CoercionRegistry()


def coerce_type(
    value: Any,
    target_type: Any,
) -> Any:
    """Coerce a value to target_type using the default registry."""
    return _DEFAULT_REGISTRY.coerce(value, target_type)


def coerce_sequence(
    target_elem_type: type,
    items: Iterable[Any],
) -> list[Any]:
    """Coerce all elements of an iterable to target_elem_type."""
    return [_DEFAULT_REGISTRY.coerce(item, target_elem_type) for item in items]


def coerce_mapping(
    schema: Mapping[str, Any],
    data: Mapping[str, Any],
    *,
    strict: bool = False,
    collect_all_errors: bool = False,
) -> dict[str, Any]:
    """Coerce dictionary values according to a field-to-type schema."""
    result: dict[str, Any] = {}
    errors: list[CoercionError] = []

    for key, target_type in schema.items():
        if key in data:
            try:
                result[key] = _DEFAULT_REGISTRY.coerce(data[key], target_type)
            except CoercionError as exc:
                exc.field_path = key
                if collect_all_errors:
                    errors.append(exc)
                else:
                    raise

    if strict:
        extra_keys = set(data.keys()) - set(schema.keys())
        if extra_keys:
            extra_err = CoercionError(
                f"unexpected extra keys in data: {sorted(extra_keys)}"
            )
            if collect_all_errors:
                errors.append(extra_err)
            else:
                raise extra_err

    if collect_all_errors and errors:
        raise MultiCoercionError(errors)

    #? Copy non-schema keys if not strict
    if not strict:
        for k, v in data.items():
            if k not in result:
                result[k] = v

    return result


__all__ = [
    "CoercionError",
    "CoercionRegistry",
    "MultiCoercionError",
    "coerce_bool",
    "coerce_date",
    "coerce_datetime",
    "coerce_decimal",
    "coerce_float",
    "coerce_int",
    "coerce_mapping",
    "coerce_path",
    "coerce_sequence",
    "coerce_timedelta",
    "coerce_type",
    "coerce_uuid",
    "format_coercion_error",
]
