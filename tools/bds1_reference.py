"""Independent Python BDS1 v1 container reader for cross-implementation validation."""
from __future__ import annotations
from dataclasses import dataclass
import json
import math
import re
import struct
import sys
import zlib
from pathlib import Path

HEADER_SIZE = 44
MAX_METADATA_SIZE = 1024 * 1024


class Bds1Error(ValueError):
    pass


@dataclass(frozen=True)
class Bds1Header:
    version: int
    header_size: int
    sample_rate_hz: int
    bit_depth: int
    channels: int
    osr: int
    frame_count: int
    payload_size: int
    payload_crc32: int
    metadata_size: int


@dataclass(frozen=True)
class ParsedBds1:
    header: Bds1Header
    metadata: dict
    payload: bytes

    def iter_symbols(self):
        expected = self.header.frame_count * self.header.channels * self.header.osr
        emitted = 0
        for byte in self.payload:
            digits = (byte // 81, (byte // 27) % 3, (byte // 9) % 3,
                      (byte // 3) % 3, byte % 3)
            for digit in digits:
                if emitted < expected:
                    yield digit - 1
                    emitted += 1
                elif digit != 1:
                    raise Bds1Error("non-neutral final Radix-3 padding")
        if emitted != expected:
            raise Bds1Error("payload contains fewer symbols than declared")


def _validate_boundary_guards(metadata: dict) -> None:
    has_pre = "pre_roll" in metadata
    has_post = "post_roll" in metadata
    if has_pre != has_post:
        raise Bds1Error("BDS1 pre-roll and post-roll metadata must be paired")
    if not has_pre:
        return
    descriptor = metadata.get("interpolator_filter")
    delay = descriptor.get("group_delay_output_samples") if isinstance(descriptor, dict) else None
    if (not isinstance(delay, (int, float)) or not math.isfinite(delay)
            or delay <= 0 or int(delay) != delay):
        raise Bds1Error("BDS1 boundary guards require an integer interpolator group delay")
    expected_symbols = int(delay)
    expected_hex_length = ((expected_symbols + 4) // 5) * 2
    padding_count = (5 - expected_symbols % 5) % 5
    for name in ("pre_roll", "post_roll"):
        guard = metadata[name]
        if (not isinstance(guard, dict)
                or guard.get("encoding") != "radix3-5-trits-per-byte-hex"
                or guard.get("symbols_per_channel") != expected_symbols):
            raise Bds1Error(f"BDS1 {name} descriptor is invalid")
        for channel in ("left", "right"):
            encoded = guard.get(channel)
            if (not isinstance(encoded, str) or len(encoded) != expected_hex_length
                    or re.fullmatch(r"[0-9a-fA-F]+", encoded) is None):
                raise Bds1Error(f"BDS1 {name} {channel} channel has invalid packed hex data")
            packed = bytes.fromhex(encoded)
            if len(packed) != (expected_symbols + 4) // 5 or any(byte > 242 for byte in packed):
                raise Bds1Error(f"BDS1 {name} contains an invalid Radix-3 byte")
            if padding_count:
                final_byte = packed[-1]
                for digit_index in range(5 - padding_count, 5):
                    power = 3 ** (4 - digit_index)
                    if (final_byte // power) % 3 != 1:
                        raise Bds1Error(f"BDS1 {name} has non-neutral Radix-3 padding")


def parse_bds1(data: bytes | bytearray | memoryview) -> ParsedBds1:
    raw = memoryview(data)
    if len(raw) < HEADER_SIZE:
        raise Bds1Error("truncated BDS1 header")
    if bytes(raw[0:4]) != b"BDS1":
        raise Bds1Error("invalid BDS1 magic")
    version, header_size = struct.unpack_from("<HH", raw, 4)
    sample_rate = struct.unpack_from("<I", raw, 8)[0]
    bit_depth, channels = raw[12], raw[13]
    osr = struct.unpack_from("<H", raw, 14)[0]
    reserved = struct.unpack_from("<I", raw, 16)[0]
    frames, payload_size = struct.unpack_from("<QQ", raw, 20)
    crc, metadata_size = struct.unpack_from("<II", raw, 36)
    if version != 1 or header_size != HEADER_SIZE:
        raise Bds1Error("unsupported BDS1 version/header size")
    if reserved != 0:
        raise Bds1Error("BDS1 reserved header field must be zero")
    if sample_rate == 0 or frames == 0:
        raise Bds1Error("sample rate and frame count must be positive")
    if bit_depth not in (16, 24) or channels != 2:
        raise Bds1Error("unsupported BDS1 PCM precision/channel count")
    if osr not in (32, 64):
        raise Bds1Error("unsupported BDS1 OSR")
    if osr == 32 and not 44_100 <= sample_rate <= 96_000:
        raise Bds1Error("BDS4 OSR32 requires 44.1–96 kHz")
    if metadata_size == 0 or metadata_size > MAX_METADATA_SIZE:
        raise Bds1Error("BDS1 metadata size is outside the permitted range")
    symbols = frames * channels * osr
    expected_payload = (symbols + 4) // 5
    if payload_size != expected_payload:
        raise Bds1Error("BDS1 payload size does not match frame/channel/OSR geometry")
    if len(raw) != HEADER_SIZE + metadata_size + payload_size:
        raise Bds1Error("BDS1 file length does not match header")
    metadata_bytes = bytes(raw[HEADER_SIZE:HEADER_SIZE + metadata_size])
    try:
        metadata = json.loads(metadata_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise Bds1Error("invalid BDS1 UTF-8 JSON metadata") from exc
    if not isinstance(metadata, dict):
        raise Bds1Error("BDS1 metadata must be a JSON object")
    expected_profile = "BDS4" if osr == 32 else "BDS8"
    if "codec" in metadata and metadata["codec"] != "BDS":
        raise Bds1Error("BDS1 metadata codec identity mismatch")
    if "profile" in metadata and metadata["profile"] != expected_profile:
        raise Bds1Error("BDS1 metadata profile mismatch")
    if "osr" in metadata and metadata["osr"] != osr:
        raise Bds1Error("BDS1 metadata OSR mismatch")
    _validate_boundary_guards(metadata)
    payload = bytes(raw[HEADER_SIZE + metadata_size:])
    if zlib.crc32(payload) & 0xFFFFFFFF != crc:
        raise Bds1Error("BDS1 payload CRC32 mismatch")
    if any(byte > 242 for byte in payload):
        raise Bds1Error("BDS1 payload contains an invalid Radix-3 byte")
    header = Bds1Header(version, header_size, sample_rate, bit_depth, channels,
                        osr, frames, payload_size, crc, metadata_size)
    parsed = ParsedBds1(header, metadata, payload)
    for _ in parsed.iter_symbols():
        pass
    return parsed


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: bds1_reference.py <file.bds>")
    path = Path(sys.argv[1])
    parsed = parse_bds1(path.read_bytes())
    print(json.dumps({
        "valid": True, "file": path.name,
        "sample_rate_hz": parsed.header.sample_rate_hz,
        "bit_depth": parsed.header.bit_depth, "channels": parsed.header.channels,
        "osr": parsed.header.osr, "frame_count": parsed.header.frame_count,
        "payload_size": parsed.header.payload_size,
        "payload_crc32": f"{parsed.header.payload_crc32:08x}",
        "metadata": parsed.metadata,
        "symbol_count": parsed.header.frame_count * parsed.header.channels * parsed.header.osr,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
