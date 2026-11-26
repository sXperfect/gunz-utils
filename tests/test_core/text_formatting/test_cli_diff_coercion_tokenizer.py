"""Tests for CLI parsing, diff/patch, coercion, spec validation, and tokenizer."""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

import datetime
import decimal
import enum
import os
import re
import unittest
import uuid
from typing import Literal

# =============================================================================
# LOCAL APPLICATION IMPORTS
# =============================================================================
from gunz_utils.cli_utils import SimpleArgParser
from gunz_utils.coercion import (
    MultiCoercionError,
    coerce_date,
    coerce_decimal,
    coerce_mapping,
    coerce_timedelta,
    coerce_type,
    coerce_uuid,
)
from gunz_utils.diff import apply_json_patch, deep_diff, to_json_patch
from gunz_utils.spec import validate_constraints
from gunz_utils.tokenizer import RegexTokenizer, TokenStream, glob_to_regex


class _Color(enum.Enum):
    RED = "red"
    BLUE = "blue"


class TestCliDiffCoercionTokenizer(unittest.TestCase):
    def test_cli_utils_enhancements(self) -> None:
        parser = SimpleArgParser(prog="tool")
        parser.add_option("env", choices=("dev", "prod"), env_var="GUNZ_TEST_ENV")
        parser.add_option("tag", action="append")
        parser.add_argument("value", type=int, required=True)
        parser.add_argument("rest", nargs="*")

        os.environ["GUNZ_TEST_ENV"] = "prod"
        try:
            parsed = parser.parse_args(
                ["--tag", "a", "--tag", "b", "-5", "--", "--literal"]
            )
        finally:
            os.environ.pop("GUNZ_TEST_ENV", None)

        self.assertEqual(parsed["env"], "prod")
        self.assertEqual(parsed["tag"], ["a", "b"])
        self.assertEqual(parsed["value"], -5)
        self.assertEqual(parsed["rest"], ["--literal"])

        with self.assertRaises(ValueError):
            parser.parse_args(["--env", "staging", "1"])
        with self.assertRaises(ValueError):
            parser.parse_args([])

        sub_root = SimpleArgParser(prog="app")
        sub_root.add_flag("verbose", short="v")
        build = sub_root.add_subparser("build", help="Build artifacts")
        build.add_option("target", required=True)
        res = sub_root.parse_args(["-v", "build", "--target", "wheel"])
        self.assertTrue(res["verbose"])
        self.assertEqual(res["command"], "build")
        self.assertEqual(res["target"], "wheel")

    def test_diff_ignore_and_json_patch(self) -> None:
        left = {"id": 1, "ts": "old", "nested": {"x": 1, "y": [1, 2]}}
        right = {"id": 1, "ts": "new", "nested": {"x": 2, "y": [1, 2, 3], "z": True}}

        filtered = deep_diff(left, right, ignore_keys={"ts"})
        self.assertNotIn("ts", str(filtered))

        patch = to_json_patch(deep_diff(left, right))
        applied = apply_json_patch(left, patch)
        self.assertEqual(applied, right)

    def test_coercion_types_generics_and_multi_error(self) -> None:
        uid = uuid.uuid4()
        self.assertEqual(coerce_uuid(str(uid)), uid)
        self.assertEqual(coerce_decimal("12.34"), decimal.Decimal("12.34"))
        self.assertEqual(coerce_date("2026-11-18"), datetime.date(2026, 11, 18))
        self.assertEqual(
            coerce_timedelta("1h30m"), datetime.timedelta(hours=1, minutes=30)
        )
        self.assertEqual(coerce_type("42", int | None), 42)
        self.assertEqual(coerce_type("fast", Literal["fast", "slow"]), "fast")
        self.assertEqual(coerce_type(["1", "2"], list[int]), [1, 2])
        self.assertEqual(coerce_type("red", _Color), _Color.RED)

        with self.assertRaises(MultiCoercionError) as ctx:
            coerce_mapping(
                {"a": int, "b": uuid.UUID},
                {"a": "nope", "b": "bad-uuid", "extra": 1},
                strict=True,
                collect_all_errors=True,
            )
        self.assertEqual(len(ctx.exception.errors), 3)

    def test_spec_nested_constraints(self) -> None:
        schema = {
            "score": {"type": float, "exclusive_min": 0.0, "exclusive_max": 10.0},
            "code": {"type": str, "pattern": r"^[A-Z]{3}$"},
            "tags": {"type": list, "items": {"type": str, "min_len": 2}},
            "meta": {
                "type": dict,
                "properties": {"owner": {"type": str, "min_len": 2}},
            },
        }
        self.assertEqual(
            validate_constraints(
                schema,
                {"score": 5.0, "code": "ABC", "tags": ["ok"], "meta": {"owner": "me"}},
            ),
            [],
        )
        errs = validate_constraints(
            schema,
            {"score": 0.0, "code": "ab", "tags": ["x"], "meta": {"owner": "a"}},
        )
        self.assertGreaterEqual(len(errs), 4)

    def test_tokenizer_stream_and_glob_braces(self) -> None:
        tok = RegexTokenizer()
        tok.add_rule("WS", r"\s+", ignore=True)
        tok.add_rule("NUM", r"\d+")
        tok.add_rule("ID", r"[a-z]+")
        stream = TokenStream(tok.tokenize("foo 42 bar"))
        self.assertEqual(stream.peek().type, "ID")
        self.assertEqual(stream.expect("ID").value, "foo")
        self.assertIsNotNone(stream.expect("NUM"))
        self.assertEqual(stream.expect("ID").value, "bar")
        self.assertTrue(stream.is_eos())

        rx = re.compile(glob_to_regex(r"src/*.{py,pyi}"))
        self.assertIsNotNone(rx.match("src/main.py"))
        self.assertIsNotNone(rx.match("src/main.pyi"))
        self.assertIsNone(rx.match("src/main.txt"))

        escaped_rx = re.compile(glob_to_regex(r"a\*b.txt"))
        self.assertIsNotNone(escaped_rx.match("a*b.txt"))
        self.assertIsNone(escaped_rx.match("axxxb.txt"))


if __name__ == "__main__":
    unittest.main()
