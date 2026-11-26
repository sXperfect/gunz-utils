"""Magic-byte format detection, bounded decompression guards, and stream compression."""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

import bz2
import gzip
import io
import lzma
import math
import tarfile
import zlib
from enum import StrEnum
from pathlib import Path
from typing import Any, BinaryIO


class CompressionFormat(StrEnum):
    """Supported archive and compression formats."""

    GZIP = "GZIP"
    BZIP2 = "BZIP2"
    XZ = "XZ"
    ZLIB = "ZLIB"
    RAW = "RAW"


class DecompressionLimitExceeded(ValueError):
    """Raised when decompression exceeds the configured maximum byte bound."""


def detect_compression_format(
    header_bytes: bytes,
) -> CompressionFormat:
    """Detect compression format from leading magic bytes."""
    if len(header_bytes) >= 2 and header_bytes[:2] == b"\x1f\x8b":
        return CompressionFormat.GZIP
    if len(header_bytes) >= 3 and header_bytes[:3] == b"BZh":
        return CompressionFormat.BZIP2
    if len(header_bytes) >= 6 and header_bytes[:6] == b"\xfd7zXZ\x00":
        return CompressionFormat.XZ
    if (
        len(header_bytes) >= 2
        and header_bytes[0] == 0x78
        and header_bytes[1] in (0x01, 0x5E, 0x9C, 0xDA)
    ):
        return CompressionFormat.ZLIB
    return CompressionFormat.RAW


def compress_gzip(
    data: bytes,
    level: int = 6,
) -> bytes:
    """Compress bytes using gzip."""
    return gzip.compress(data, compresslevel=level)


def _resolve_max_bytes(
    max_bytes: int | None,
    default: int,
) -> int:
    limit = default if max_bytes is None else max_bytes
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 0:
        raise ValueError("max_bytes must be a non-negative integer or None")
    return limit


def decompress_gzip(
    data: bytes,
    max_bytes: int | None = None,
) -> bytes:
    """Decompress gzip bytes with optional size bound."""
    limit = _resolve_max_bytes(max_bytes, 100 * len(data) + 1024 * 1024)
    return decompress_bounded(data, max_output_bytes=limit)


def compress_zlib(
    data: bytes,
    level: int = 6,
) -> bytes:
    """Compress bytes using zlib."""
    return zlib.compress(data, level=level)


def decompress_zlib(
    data: bytes,
    max_bytes: int | None = None,
) -> bytes:
    """Decompress zlib bytes with optional size bound."""
    limit = _resolve_max_bytes(max_bytes, 100 * len(data) + 1024 * 1024)
    return decompress_bounded(data, max_output_bytes=limit)


def decompress_bounded(
    data: bytes,
    max_output_bytes: int = 10_485_760,
) -> bytes:
    """Decompress data with zip-bomb protection and format autodetection."""
    if (
        isinstance(max_output_bytes, bool)
        or not isinstance(max_output_bytes, int)
        or max_output_bytes < 0
    ):
        raise ValueError("max_output_bytes must be a non-negative integer")
    fmt = detect_compression_format(data)
    if fmt == CompressionFormat.RAW:
        if len(data) > max_output_bytes:
            raise DecompressionLimitExceeded(
                "uncompressed payload exceeds maximum bound"
            )
        return data

    out = bytearray()
    chunk_size = 65536

    if fmt == CompressionFormat.GZIP:
        decompressor = gzip.GzipFile(fileobj=io.BytesIO(data))
        while True:
            remaining = max_output_bytes - len(out) + 1
            to_read = min(chunk_size, remaining)
            chunk = decompressor.read(to_read)
            if not chunk:
                break
            out.extend(chunk)
            if len(out) > max_output_bytes:
                raise DecompressionLimitExceeded(
                    f"decompression output exceeded limit ({max_output_bytes} bytes)"
                )
        return bytes(out)

    if fmt == CompressionFormat.ZLIB:
        decomp = zlib.decompressobj()
        chunk = decomp.decompress(data, max_output_bytes + 1)
        if len(chunk) > max_output_bytes or decomp.unconsumed_tail:
            raise DecompressionLimitExceeded(
                f"decompression output exceeded limit ({max_output_bytes} bytes)"
            )
        return chunk

    if fmt == CompressionFormat.BZIP2:
        decomp_bz = bz2.BZ2Decompressor()
        chunk = decomp_bz.decompress(data, max_output_bytes + 1)
        if len(chunk) > max_output_bytes or not decomp_bz.eof:
            raise DecompressionLimitExceeded(
                f"decompression output exceeded limit ({max_output_bytes} bytes)"
            )
        return chunk

    if fmt == CompressionFormat.XZ:
        decomp_xz = lzma.LZMADecompressor()
        chunk = decomp_xz.decompress(data, max_output_bytes + 1)
        if len(chunk) > max_output_bytes or not decomp_xz.eof:
            raise DecompressionLimitExceeded(
                f"decompression output exceeded limit ({max_output_bytes} bytes)"
            )
        return chunk

    return bytes(out)


def compression_ratio(
    uncompressed_size: int,
    compressed_size: int,
) -> float:
    """Compute compression ratio: uncompressed / compressed."""
    if compressed_size <= 0:
        return 1.0
    return float(uncompressed_size) / float(compressed_size)


def estimate_entropy(
    data: bytes,
) -> float:
    """Calculate Shannon entropy of byte data in bits per symbol [0.0, 8.0]."""
    if not data:
        return 0.0
    counts: dict[int, int] = {}
    for byte in data:
        counts[byte] = counts.get(byte, 0) + 1
    total = len(data)
    entropy = 0.0
    for count in counts.values():
        p = count / total
        entropy -= p * math.log2(p)
    return entropy


def compress_stream(
    in_stream: BinaryIO,
    out_stream: BinaryIO,
    format: CompressionFormat = CompressionFormat.GZIP,
) -> int:
    """Compress input stream into output stream. Returns uncompressed bytes read."""
    total_written = 0
    if format == CompressionFormat.GZIP:
        with gzip.GzipFile(fileobj=out_stream, mode="wb") as gz:
            while chunk := in_stream.read(65536):
                gz.write(chunk)
                total_written += len(chunk)
    elif format == CompressionFormat.ZLIB:
        comp = zlib.compressobj()
        while chunk := in_stream.read(65536):
            total_written += len(chunk)
            out = comp.compress(chunk)
            if out:
                out_stream.write(out)
        tail = comp.flush()
        if tail:
            out_stream.write(tail)
    elif format == CompressionFormat.BZIP2:
        comp_bz = bz2.BZ2Compressor()
        while chunk := in_stream.read(65536):
            total_written += len(chunk)
            out = comp_bz.compress(chunk)
            if out:
                out_stream.write(out)
        tail = comp_bz.flush()
        if tail:
            out_stream.write(tail)
    elif format == CompressionFormat.XZ:
        comp_xz = lzma.LZMACompressor()
        while chunk := in_stream.read(65536):
            total_written += len(chunk)
            out = comp_xz.compress(chunk)
            if out:
                out_stream.write(out)
        tail = comp_xz.flush()
        if tail:
            out_stream.write(tail)
    else:
        # ? RAW fallback
        while chunk := in_stream.read(65536):
            out_stream.write(chunk)
            total_written += len(chunk)
    return total_written


def extract_tar_bounded(
    archive: str | Path | BinaryIO,
    dest_dir: str | Path,
    *,
    max_files: int = 1000,
    max_bytes: int = 10_485_760,
) -> list[Path]:
    """Safely extract a tar archive with Zip-Slip, symlink, and tar-bomb protections."""
    if isinstance(max_files, bool) or not isinstance(max_files, int) or max_files < 1:
        raise ValueError("max_files must be a positive integer")
    if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes < 0:
        raise ValueError("max_bytes must be a non-negative integer")

    root = Path(dest_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    extracted: list[Path] = []
    total_files = 0
    total_bytes = 0

    open_kwargs: dict[str, Any] = {"mode": "r:*"}
    if isinstance(archive, (str, Path)):
        open_kwargs["name"] = archive
    else:
        open_kwargs["fileobj"] = archive

    with tarfile.open(**open_kwargs) as tf:
        for member in tf.getmembers():
            member_path = Path(member.name)
            if (
                member_path.is_absolute()
                or ".." in member_path.parts
                or "\x00" in member.name
            ):
                raise ValueError(f"unsafe archive member path: {member.name!r}")
            target = (root / member_path).resolve()
            try:
                target.relative_to(root)
            except ValueError:
                raise ValueError(
                    f"archive member escapes destination: {member.name!r}"
                ) from None

            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            if not member.isreg():
                raise ValueError(
                    f"unsupported non-regular archive member: {member.name!r}"
                )

            total_files += 1
            if total_files > max_files:
                raise DecompressionLimitExceeded(
                    f"archive exceeds max_files ({max_files})"
                )
            if member.size < 0 or total_bytes + member.size > max_bytes:
                raise DecompressionLimitExceeded(
                    f"archive exceeds max_bytes ({max_bytes})"
                )

            src_obj = tf.extractfile(member)
            if src_obj is None:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            written = 0
            with src_obj, target.open("wb") as out_f:
                while chunk := src_obj.read(65536):
                    written += len(chunk)
                    if total_bytes + written > max_bytes:
                        raise DecompressionLimitExceeded(
                            f"archive exceeds max_bytes ({max_bytes})"
                        )
                    out_f.write(chunk)
            total_bytes += written
            extracted.append(target)

    return extracted


def decompress_stream(
    in_stream: BinaryIO,
    out_stream: BinaryIO,
    max_bytes: int | None = None,
) -> int:
    """Stream decompression with bounded incremental memory and output limit."""
    limit = _resolve_max_bytes(max_bytes, 100_000_000)
    header = in_stream.read(16)
    if not header:
        return 0
    fmt = detect_compression_format(header)
    if fmt == CompressionFormat.RAW:
        total = 0
        chunk: bytes = header
        while chunk:
            total += len(chunk)
            if total > limit:
                raise DecompressionLimitExceeded(
                    f"decompression output exceeded limit ({limit} bytes)"
                )
            out_stream.write(chunk)
            chunk = in_stream.read(65536)
        return total

    decomp: Any
    if fmt == CompressionFormat.GZIP:
        decomp = zlib.decompressobj(wbits=16 + zlib.MAX_WBITS)
    elif fmt == CompressionFormat.ZLIB:
        decomp = zlib.decompressobj()
    elif fmt == CompressionFormat.BZIP2:
        decomp = bz2.BZ2Decompressor()
    else:
        decomp = lzma.LZMADecompressor()

    total_written = 0
    chunk_data: bytes = header
    while chunk_data:
        remaining = limit - total_written
        if isinstance(decomp, zlib.decompressobj().__class__):
            out_chunk = decomp.decompress(chunk_data, remaining + 1)
            has_leftover = bool(decomp.unconsumed_tail)
        else:
            out_chunk = decomp.decompress(chunk_data, max_length=remaining + 1)
            has_leftover = not decomp.eof and len(out_chunk) > remaining
        total_written += len(out_chunk)
        if total_written > limit or has_leftover:
            raise DecompressionLimitExceeded(
                f"decompression output exceeded limit ({limit} bytes)"
            )
        if out_chunk:
            out_stream.write(out_chunk)
        chunk_data = in_stream.read(65536)
    return total_written


__all__ = [
    "CompressionFormat",
    "DecompressionLimitExceeded",
    "compress_gzip",
    "compress_stream",
    "compress_zlib",
    "compression_ratio",
    "decompress_bounded",
    "decompress_gzip",
    "decompress_stream",
    "decompress_zlib",
    "detect_compression_format",
    "estimate_entropy",
    "extract_tar_bounded",
]
