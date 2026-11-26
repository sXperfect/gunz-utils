"""Wave 8 Sub-Wave 8 deterministic fuzz & fault-injection regression tests."""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

import io
import random
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

# =============================================================================
# LOCAL APPLICATION IMPORTS
# =============================================================================
from gunz_utils.compression import (
    CompressionFormat,
    compress_stream,
    extract_tar_bounded,
)
from gunz_utils.diff import apply_json_patch, deep_diff, to_json_patch
from gunz_utils.fs import copy_file_atomic


def _random_json_dict(
    rng: random.Random,
    depth: int = 0,
) -> dict:
    out: dict = {}
    keys = [f"k{i}" for i in range(rng.randint(1, 5))]
    for k in keys:
        choice = rng.randint(0, 3 if depth < 2 else 1)
        if choice == 0:
            out[k] = rng.randint(-50, 50)
        elif choice == 1:
            out[k] = rng.choice(["a", "b", "c", ""])
        elif choice == 2:
            out[k] = [rng.randint(0, 9) for _ in range(rng.randint(0, 4))]
        else:
            out[k] = _random_json_dict(rng, depth + 1)
    return out


class TestFuzzAndFaultInjection(unittest.TestCase):
    def test_diff_patch_deterministic_fuzz_roundtrips(self) -> None:
        rng = random.Random(20261118)
        for _ in range(40):
            left = _random_json_dict(rng)
            right = _random_json_dict(rng)
            patch = to_json_patch(deep_diff(left, right))
            self.assertEqual(apply_json_patch(left, patch), right)

    def test_compression_4_formats_and_tar_boundaries(self) -> None:
        sample = b"gunz-utils-compression-check-" * 20
        for fmt in (
            CompressionFormat.RAW,
            CompressionFormat.ZLIB,
            CompressionFormat.BZIP2,
            CompressionFormat.XZ,
        ):
            src = io.BytesIO(sample)
            dst = io.BytesIO()
            compress_stream(src, dst, fmt)
            self.assertGreater(len(dst.getvalue()), 0)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tar_path = root / "archive.tar"
            payload = b"x" * 100
            with tarfile.open(tar_path, "w") as tf:
                info = tarfile.TarInfo("data.bin")
                info.size = len(payload)
                tf.addfile(info, io.BytesIO(payload))

            #? limit - 1 fails; limit and limit + 1 succeed
            out_fail = root / "out_fail"
            with self.assertRaises(ValueError):
                extract_tar_bounded(tar_path, out_fail, max_bytes=99)

            out_exact = root / "out_exact"
            extracted = extract_tar_bounded(tar_path, out_exact, max_bytes=100)
            self.assertEqual(len(extracted), 1)
            self.assertEqual((out_exact / "data.bin").read_bytes(), payload)

    def test_copy_file_atomic_cleans_temp_on_oserror(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "src.txt"
            dst = root / "dst.txt"
            src.write_bytes(b"important-data")
            dst.write_bytes(b"existing-target")

            with mock.patch("os.replace", side_effect=OSError("simulated disk error")):
                with self.assertRaises(OSError):
                    copy_file_atomic(src, dst)

            self.assertEqual(dst.read_bytes(), b"existing-target")
            remaining = {p.name for p in root.iterdir()}
            self.assertEqual(remaining, {"src.txt", "dst.txt"})


if __name__ == "__main__":
    unittest.main()
