"""Arbitrary-length bit array with memory-efficient limb storage and bitwise algebra."""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations


class BitSet:
    """Arbitrary-length bitset with O(1) operations and full bitwise algebra."""

    _LIMB_BITS = 64

    def __init__(self,
        size: int = 0,
    ) -> None:
        if size < 0:
            raise ValueError("size must be non-negative")
        self._size = size
        num_limbs = (size + self._LIMB_BITS - 1) // self._LIMB_BITS
        self._limbs: list[int] = [0] * num_limbs

    def __len__(self) -> int:
        return self._size

    def _ensure_capacity(self,
        index: int,
    ) -> None:
        if index >= self._size:
            self._size = index + 1
            needed_limbs = (self._size + self._LIMB_BITS - 1) // self._LIMB_BITS
            while len(self._limbs) < needed_limbs:
                self._limbs.append(0)

    def set(self,
        index: int,
        value: bool = True,
    ) -> None:
        """Set or clear the bit at index."""
        if index < 0:
            raise IndexError("negative bit index not allowed")
        self._ensure_capacity(index)
        limb_idx = index // self._LIMB_BITS
        bit_idx = index % self._LIMB_BITS
        if value:
            self._limbs[limb_idx] |= 1 << bit_idx
        else:
            self._limbs[limb_idx] &= ~(1 << bit_idx)

    def get(self,
        index: int,
    ) -> bool:
        """Get the boolean value of the bit at index."""
        if index < 0:
            raise IndexError("negative bit index not allowed")
        if index >= self._size:
            return False
        limb_idx = index // self._LIMB_BITS
        bit_idx = index % self._LIMB_BITS
        return bool(self._limbs[limb_idx] & (1 << bit_idx))

    def flip(self,
        index: int,
    ) -> None:
        """Invert the bit at index."""
        self.set(index, not self.get(index))

    def popcount(self) -> int:
        """Return the number of set (1) bits."""
        return sum(limb.bit_count() for limb in self._limbs)

    def __getitem__(self,
        index: int,
    ) -> bool:
        return self.get(index)

    def __setitem__(self,
        index: int,
        value: bool,
    ) -> None:
        self.set(index, value)

    def __and__(self,
        other: BitSet,
    ) -> BitSet:
        max_size = max(self._size, other._size)
        res = BitSet(max_size)
        min_limbs = min(len(self._limbs), len(other._limbs))
        for i in range(min_limbs):
            res._limbs[i] = self._limbs[i] & other._limbs[i]
        return res

    def __or__(self,
        other: BitSet,
    ) -> BitSet:
        max_size = max(self._size, other._size)
        res = BitSet(max_size)
        for i in range(len(res._limbs)):
            v1 = self._limbs[i] if i < len(self._limbs) else 0
            v2 = other._limbs[i] if i < len(other._limbs) else 0
            res._limbs[i] = v1 | v2
        return res

    def __xor__(self,
        other: BitSet,
    ) -> BitSet:
        max_size = max(self._size, other._size)
        res = BitSet(max_size)
        for i in range(len(res._limbs)):
            v1 = self._limbs[i] if i < len(self._limbs) else 0
            v2 = other._limbs[i] if i < len(other._limbs) else 0
            res._limbs[i] = v1 ^ v2
        return res

    def __invert__(self) -> BitSet:
        res = BitSet(self._size)
        mask = (1 << self._LIMB_BITS) - 1
        for i in range(len(self._limbs)):
            res._limbs[i] = (~self._limbs[i]) & mask
        # ? Mask off extra bits in last limb
        extra = self._size % self._LIMB_BITS
        if extra != 0 and res._limbs:
            res._limbs[-1] &= (1 << extra) - 1
        return res

    def __eq__(self,
        other: object,
    ) -> bool:
        if not isinstance(other, BitSet):
            return NotImplemented
        return self._size == other._size and self._limbs == other._limbs

    def __repr__(self) -> str:
        return f"BitSet(size={self._size}, set_bits={self.popcount()})"

    def clear(self) -> None:
        """Clear all bits to zero."""
        for i in range(len(self._limbs)):
            self._limbs[i] = 0

    def iter_set_bits(self) -> list[int]:
        """Return sorted indices of all set bits using least-significant-bit
        isolation.
        """
        out: list[int] = []
        for limb_idx, limb in enumerate(self._limbs):
            base = limb_idx * self._LIMB_BITS
            w = limb
            while w:
                lsb = w & -w
                out.append(base + lsb.bit_length() - 1)
                w ^= lsb
        return out

    def next_set_bit(self,
        start: int = 0,
    ) -> int:
        """Return the lowest set bit index >= start, or -1 if none."""
        if start < 0:
            start = 0
        if start >= self._size:
            return -1
        limb_idx = start // self._LIMB_BITS
        bit_off = start % self._LIMB_BITS
        w = self._limbs[limb_idx] & (~0 << bit_off)
        while True:
            if w:
                lsb = w & -w
                return limb_idx * self._LIMB_BITS + lsb.bit_length() - 1
            limb_idx += 1
            if limb_idx >= len(self._limbs):
                return -1
            w = self._limbs[limb_idx]

    def issubset(self,
        other: BitSet,
    ) -> bool:
        """Return True if every set bit in self is also set in other."""
        for i, limb in enumerate(self._limbs):
            other_limb = other._limbs[i] if i < len(other._limbs) else 0
            if (limb & ~other_limb) != 0:
                return False
        return True

    def issuperset(self,
        other: BitSet,
    ) -> bool:
        """Return True if every set bit in other is also set in self."""
        return other.issubset(self)

    def isdisjoint(self,
        other: BitSet,
    ) -> bool:
        """Return True if self and other share no set bits."""
        for i in range(min(len(self._limbs), len(other._limbs))):
            if self._limbs[i] & other._limbs[i]:
                return False
        return True

    def __lshift__(self,
        shift: int,
    ) -> BitSet:
        if shift < 0:
            raise ValueError("negative shift count")
        res = BitSet(self._size + shift)
        for idx in self.iter_set_bits():
            res.set(idx + shift, True)
        return res

    def __rshift__(self,
        shift: int,
    ) -> BitSet:
        if shift < 0:
            raise ValueError("negative shift count")
        new_size = max(0, self._size - shift)
        res = BitSet(new_size)
        for idx in self.iter_set_bits():
            if idx >= shift:
                res.set(idx - shift, True)
        return res

    def to_bytes(self) -> bytes:
        """Serialize bitset to compact little-endian bytes."""
        byte_len = (self._size + 7) // 8
        if byte_len == 0:
            return b""
        out = bytearray()
        for limb in self._limbs:
            out.extend(limb.to_bytes(8, "little"))
        del out[byte_len:]
        extra_bits = self._size % 8
        if extra_bits and out:
            out[-1] &= (1 << extra_bits) - 1
        return bytes(out)

    @classmethod
    def from_bytes(cls,
        data: bytes,
        size: int | None = None,
    ) -> BitSet:
        """Deserialize bitset from compact little-endian bytes."""
        effective_size = len(data) * 8 if size is None else size
        bs = cls(effective_size)
        byte_len = (effective_size + 7) // 8
        src = data[:byte_len]
        for limb_idx, pos in enumerate(range(0, len(src), 8)):
            bs._limbs[limb_idx] = int.from_bytes(src[pos : pos + 8], "little")
        extra_bits = effective_size % cls._LIMB_BITS
        if extra_bits and bs._limbs:
            bs._limbs[-1] &= (1 << extra_bits) - 1
        return bs


__all__ = ["BitSet"]
