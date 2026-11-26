"""Tests for security, cryptography, and filesystem hardening guards."""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

import hashlib
import io
import subprocess
import sys
import tarfile
import threading
from pathlib import Path

# =============================================================================
# THIRD-PARTY IMPORTS
# =============================================================================
import pytest

# =============================================================================
# LOCAL APPLICATION IMPORTS
# =============================================================================
from gunz_utils.compression import (
    CompressionFormat,
    compress_stream,
    decompress_stream,
    extract_tar_bounded,
)
from gunz_utils.fs import TemporaryDirectoryPool, copy_file_atomic, safe_remove
from gunz_utils.hashing import MerkleTree
from gunz_utils.network import reject_private_host
from gunz_utils.redaction import redact_text
from gunz_utils.subprocess import CommandOutputLimitError, stream_command_output


def test_merkle_tree_rfc6962_domain_separation():
    mt = MerkleTree([b"a", b"b"])
    leaf_a = hashlib.sha256(b"\x00a").hexdigest()
    leaf_b = hashlib.sha256(b"\x00b").hexdigest()
    expected_root = hashlib.sha256(
        b"\x01" + (leaf_a + leaf_b).encode("ascii")
    ).hexdigest()
    assert mt.root == expected_root
    proof = mt.get_proof(0)
    assert MerkleTree.verify_proof(b"a", proof, mt.root)

    #? Internal concatenated hash cannot masquerade as a single leaf
    MerkleTree([b"a", b"b"])
    #? Verify single leaf with raw internal bytes does not match root
    assert not MerkleTree.verify_proof((leaf_a + leaf_b).encode("ascii"), [], mt.root)


def test_compress_stream_all_formats_and_tar_bounded(
    tmp_path: Path,
):
    payload = b"wave8-compression-payload-" * 50
    for fmt in (
        CompressionFormat.GZIP,
        CompressionFormat.ZLIB,
        CompressionFormat.BZIP2,
        CompressionFormat.XZ,
    ):
        compressed = io.BytesIO()
        written = compress_stream(io.BytesIO(payload), compressed, format=fmt)
        assert written == len(payload)
        compressed.seek(0)
        decompressed = io.BytesIO()
        decompress_stream(compressed, decompressed)
        assert decompressed.getvalue() == payload

    #? Safe tar extraction
    tar_buf = io.BytesIO()
    with tarfile.open(fileobj=tar_buf, mode="w:gz") as tf:
        info = tarfile.TarInfo("sub/ok.txt")
        data = b"safe-content"
        info.size = len(data)
        tf.addfile(info, io.BytesIO(data))
    tar_buf.seek(0)
    extracted = extract_tar_bounded(tar_buf, tmp_path / "out")
    assert len(extracted) == 1
    assert extracted[0].read_bytes() == b"safe-content"

    #? Zip-slip rejection
    evil_buf = io.BytesIO()
    with tarfile.open(fileobj=evil_buf, mode="w") as tf:
        info = tarfile.TarInfo("../escape.txt")
        info.size = 4
        tf.addfile(info, io.BytesIO(b"evil"))
    evil_buf.seek(0)
    with pytest.raises(ValueError, match="unsafe"):
        extract_tar_bounded(evil_buf, tmp_path / "out2")


def test_fs_pool_thread_safety_and_safe_remove_symlink(
    tmp_path: Path,
):
    pool = TemporaryDirectoryPool(max_dirs=3)
    errors: list[BaseException] = []

    def worker(
        i: int,
    ) -> None:
        try:
            with pool.acquire() as d:
                (d / f"f{i}.txt").write_text("ok", encoding="utf-8")
        except BaseException as exc:
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    pool.cleanup()
    assert not errors

    src = tmp_path / "src.txt"
    src.write_text("hello", encoding="utf-8")
    dst = tmp_path / "dst.txt"
    copy_file_atomic(src, dst)
    assert dst.read_text(encoding="utf-8") == "hello"

    link = tmp_path / "link.txt"
    link.symlink_to(dst)
    with pytest.raises(ValueError, match="symlink"):
        safe_remove(link, follow_symlinks=False)
    assert dst.exists()


def test_stream_command_output_timeout_and_byte_limit():
    with pytest.raises(subprocess.TimeoutExpired):
        list(
            stream_command_output(
                [sys.executable, "-c", "import time; time.sleep(2)"],
                timeout=0.05,
            )
        )

    with pytest.raises(CommandOutputLimitError):
        list(
            stream_command_output(
                [sys.executable, "-c", "print('X' * 500)"],
                max_output_bytes=50,
            )
        )


def test_network_ssrf_and_redaction_text():
    assert reject_private_host("8.8.8.8") == "8.8.8.8"
    for bad in (
        "127.0.0.1",
        "localhost",
        "169.254.169.254",
        "10.0.0.1",
        "::ffff:127.0.0.1",
    ):
        with pytest.raises(ValueError):
            reject_private_host(bad)

    raw = (
        "token=github_pat_1234567890abcdef123456 "
        "aws=AKIAIOSFODNN7EXAMPLE "
        "url=https://admin:supersecret@db.example.com/app "
        "-----BEGIN RSA PRIVATE KEY-----\nMIIE...\n-----END RSA PRIVATE KEY-----"
    )
    cleaned = redact_text(raw)
    assert "github_pat_" not in cleaned
    assert "AKIAIOSFODNN7EXAMPLE" not in cleaned
    assert "supersecret" not in cleaned
    assert "MIIE" not in cleaned
    assert "[REDACTED PRIVATE KEY]" in cleaned
