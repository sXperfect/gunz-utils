"""Zero-dependency command-line argument parser for options, flags, and help
formatting.
"""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

import os
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, TextIO

# =============================================================================
# LOCAL APPLICATION IMPORTS
# =============================================================================
from .coercion import coerce_bool

_NUMERIC_ARG_RE = re.compile(r"^-\d+(?:\.\d+)?$")


@dataclass(slots=True)
class _ArgRule:
    name: str
    short: str | None
    is_flag: bool
    type: type
    default: Any
    help: str
    nargs: str  # ? "0", "1", "?", "*", "+"
    required: bool = False
    choices: Sequence[Any] | None = None
    env_var: str | None = None
    action: str = "store"


class SimpleArgParser:
    """Lightweight command-line parser with zero third-party dependencies."""

    def __init__(self,
        prog: str = "",
        description: str = "",
        *,
        exit_on_help: bool = True,
        output: TextIO | None = None,
    ) -> None:
        self.prog = prog or (sys.argv[0] if sys.argv else "app")
        self.description = description
        self.exit_on_help = exit_on_help
        self._output = output
        self._flags_and_options: dict[str, _ArgRule] = {}
        self._short_map: dict[str, str] = {}
        self._positionals: list[_ArgRule] = []
        self._subparsers: dict[str, SimpleArgParser] = {}
        self._subparser_help: dict[str, str] = {}

    def add_flag(self,
        name: str,
        short: str | None = None,
        default: bool = False,
        help: str = "",
        *,
        env_var: str | None = None,
    ) -> SimpleArgParser:
        """Register a boolean flag (e.g. --verbose or -v)."""
        clean_name = name.lstrip("-")
        rule = _ArgRule(
            name=clean_name,
            short=short.lstrip("-") if short else None,
            is_flag=True,
            type=bool,
            default=default,
            help=help,
            nargs="0",
            env_var=env_var,
            action="store_true",
        )
        self._flags_and_options[clean_name] = rule
        if rule.short:
            self._short_map[rule.short] = clean_name
        return self

    def add_option(self,
        name: str,
        short: str | None = None,
        type: type = str,
        default: Any = None,
        help: str = "",
        *,
        required: bool = False,
        choices: Sequence[Any] | None = None,
        env_var: str | None = None,
        action: str = "store",
    ) -> SimpleArgParser:
        """Register a key-value option (e.g. --port 8080 or -p 8080)."""
        if action not in ("store", "append"):
            raise ValueError(f"unsupported action: {action!r}")
        clean_name = name.lstrip("-")
        effective_default = [] if (action == "append" and default is None) else default
        rule = _ArgRule(
            name=clean_name,
            short=short.lstrip("-") if short else None,
            is_flag=False,
            type=type,
            default=effective_default,
            help=help,
            nargs="1",
            required=required,
            choices=tuple(choices) if choices is not None else None,
            env_var=env_var,
            action=action,
        )
        self._flags_and_options[clean_name] = rule
        if rule.short:
            self._short_map[rule.short] = clean_name
        return self

    def add_argument(self,
        name: str,
        nargs: str = "1",
        default: Any = None,
        help: str = "",
        *,
        type: type = str,
        required: bool = False,
        choices: Sequence[Any] | None = None,
    ) -> SimpleArgParser:
        """Register a positional argument."""
        rule = _ArgRule(
            name=name,
            short=None,
            is_flag=False,
            type=type,
            default=default,
            help=help,
            nargs=nargs,
            required=required,
            choices=tuple(choices) if choices is not None else None,
        )
        self._positionals.append(rule)
        return self

    def add_subparser(self,
        name: str,
        *,
        help: str = "",
    ) -> SimpleArgParser:
        """Register and return a subcommand parser."""
        sub = SimpleArgParser(prog=f"{self.prog} {name}".strip(), description=help)
        self._subparsers[name] = sub
        self._subparser_help[name] = help
        return sub

    @staticmethod
    def _validate_choices(
        rule: _ArgRule,
        val: Any,
    ) -> None:
        if rule.choices is None or val is None:
            return
        if isinstance(val, list):
            for item in val:
                if item not in rule.choices:
                    raise ValueError(
                        f"invalid choice {item!r} for {rule.name!r}; "
                        f"expected one of {rule.choices}"
                    )
        elif val not in rule.choices:
            raise ValueError(
                f"invalid choice {val!r} for {rule.name!r}; "
                f"expected one of {rule.choices}"
            )

    def parse_args(self,
        args: Sequence[str] | None = None,
    ) -> dict[str, Any]:
        """Parse arguments into a dictionary of names and values."""
        argv = list(sys.argv[1:] if args is None else args)
        result: dict[str, Any] = {
            r.name: (
                list(r.default)
                if r.action == "append" and isinstance(r.default, list)
                else r.default
            )
            for r in self._flags_and_options.values()
        }
        provided: set[str] = set()
        for pos in self._positionals:
            result[pos.name] = [] if pos.nargs in ("*", "+") else pos.default

        positional_vals: list[str] = []
        after_double_dash = False
        i = 0
        while i < len(argv):
            arg = argv[i]
            if after_double_dash:
                positional_vals.append(arg)
                i += 1
                continue

            if arg == "--":
                after_double_dash = True
                i += 1
                continue

            if arg in ("-h", "--help"):
                stream = self._output if self._output is not None else sys.stdout
                stream.write(self.format_help() + "\n")
                if self.exit_on_help:
                    sys.exit(0)
                return {"help": True}

            if (
                self._subparsers
                and not arg.startswith("-")
                and arg in self._subparsers
                and not positional_vals
            ):
                sub_result = self._subparsers[arg].parse_args(argv[i + 1 :])
                result["command"] = arg
                result.update(sub_result)
                #? Resolve env vars / required for parent flags/options before
                #? returning
                self._finalize_options(result, provided)
                return result

            if arg.startswith("--"):
                key = arg[2:]
                val: Any = None
                if "=" in key:
                    key, val = key.split("=", 1)
                rule = self._flags_and_options.get(key)
                if rule is None:
                    raise ValueError(f"unknown option: --{key}")
                provided.add(key)
                if rule.is_flag:
                    result[key] = not rule.default if val is None else coerce_bool(val)
                else:
                    if val is None:
                        i += 1
                        if i >= len(argv):
                            raise ValueError(f"option --{key} requires an argument")
                        val = argv[i]
                    parsed = rule.type(val)
                    self._validate_choices(rule, parsed)
                    if rule.action == "append":
                        if not isinstance(result[key], list):
                            result[key] = []
                        result[key].append(parsed)
                    else:
                        result[key] = parsed
            elif (
                arg.startswith("-")
                and len(arg) > 1
                and not (_NUMERIC_ARG_RE.match(arg) and arg[1:] not in self._short_map)
            ):
                short_key = arg[1:]
                short_option = self._short_map.get(short_key)
                if short_option is None:
                    raise ValueError(f"unknown short option: -{short_key}")
                rule = self._flags_and_options[short_option]
                provided.add(short_option)
                if rule.is_flag:
                    result[short_option] = not rule.default
                else:
                    i += 1
                    if i >= len(argv):
                        raise ValueError(f"option -{short_key} requires an argument")
                    parsed = rule.type(argv[i])
                    self._validate_choices(rule, parsed)
                    if rule.action == "append":
                        if not isinstance(result[short_option], list):
                            result[short_option] = []
                        result[short_option].append(parsed)
                    else:
                        result[short_option] = parsed
            else:
                positional_vals.append(arg)
            i += 1

        self._finalize_options(result, provided)

        # ? Match positionals
        pos_idx = 0
        for rule in self._positionals:
            if rule.nargs in ("1", "?"):
                if pos_idx < len(positional_vals):
                    val = rule.type(positional_vals[pos_idx])
                    self._validate_choices(rule, val)
                    result[rule.name] = val
                    pos_idx += 1
                elif rule.required and rule.nargs == "1":
                    raise ValueError(
                        f"missing required positional argument: {rule.name}"
                    )
            elif rule.nargs in ("*", "+"):
                items = [rule.type(v) for v in positional_vals[pos_idx:]]
                self._validate_choices(rule, items)
                if (rule.nargs == "+" or rule.required) and not items:
                    raise ValueError(
                        f"missing required positional argument: {rule.name}"
                    )
                result[rule.name] = items
                pos_idx = len(positional_vals)

        return result

    def _finalize_options(self,
        result: dict[str, Any],
        provided: set[str],
    ) -> None:
        for rule in self._flags_and_options.values():
            if (
                rule.name not in provided
                and rule.env_var
                and rule.env_var in os.environ
            ):
                raw_env = os.environ[rule.env_var]
                if rule.is_flag:
                    result[rule.name] = coerce_bool(raw_env)
                else:
                    parsed = rule.type(raw_env)
                    self._validate_choices(rule, parsed)
                    if rule.action == "append":
                        result[rule.name] = [parsed]
                    else:
                        result[rule.name] = parsed
                provided.add(rule.name)
            if (
                rule.required
                and rule.name not in provided
                and result.get(rule.name) is None
            ):
                raise ValueError(f"missing required option: --{rule.name}")

    def format_help(self) -> str:
        """Format an informative help message."""
        lines = [f"Usage: {self.prog} [OPTIONS]"]
        if self._positionals:
            lines[0] += " " + " ".join(f"<{p.name}>" for p in self._positionals)
        if self._subparsers:
            lines[0] += " <command>"
        if self.description:
            lines.append(f"\n{self.description}\n")

        lines.append("Options:")
        for rule in sorted(self._flags_and_options.values(), key=lambda r: r.name):
            short_str = f"-{rule.short}, " if rule.short else "    "
            flag_str = f"{short_str}--{rule.name}"
            help_str = f": {rule.help}" if rule.help else ""
            default_str = (
                f" (default: {rule.default})" if rule.default is not None else ""
            )
            lines.append(f"  {flag_str:<25} {help_str}{default_str}")

        if self._subparsers:
            lines.append("\nCommands:")
            for cmd in sorted(self._subparsers):
                cmd_help = self._subparser_help.get(cmd, "")
                lines.append(f"  {cmd:<25} {cmd_help}")

        return "\n".join(lines)


_CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")


def sanitize_terminal_text(
    text: str,
) -> str:
    """Escape ASCII C0/C1 control characters (including ANSI ESC) for terminal output.

    Preserves printable characters, tabs (``\\t``), newlines (``\\n``), and
    carriage returns (``\\r``) while rendering ESC and other control bytes as
    explicit ``\\xNN`` escapes so untrusted filenames or messages cannot inject
    terminal escape sequences.
    """
    if not isinstance(text, str):
        raise TypeError(f"text must be str, got {type(text).__name__}")
    return _CONTROL_CHAR_RE.sub(lambda m: f"\\x{ord(m.group(0)):02x}", text)


__all__ = ["SimpleArgParser", "sanitize_terminal_text"]
