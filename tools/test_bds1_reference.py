import json
import struct
import unittest
import zlib
from bds1_reference import Bds1Error, parse_bds1


def fixture(symbols, sample_rate=44_100, osr=32, metadata=None):
    metadata = metadata or {"codec": "BDS", "profile": "BDS4" if osr == 32 else "BDS8", "osr": osr}
    metadata_bytes = json.dumps(metadata, separators=(",", ":")).encode("utf-8")
    padded = list(symbols)
    while len(padded) % 5:
        padded.append(0)
    payload = bytearray()
    for start in range(0, len(padded), 5):
        d = [value + 1 for value in padded[start:start + 5]]
        payload.append(d[0] * 81 + d[1] * 27 + d[2] * 9 + d[3] * 3 + d[4])
    frames = len(symbols) // (2 * osr)
    header = bytearray(44)
    header[:4] = b"BDS1"
    struct.pack_into("<HHI", header, 4, 1, 44, sample_rate)
    header[12:14] = bytes((24, 2))
    struct.pack_into("<H", header, 14, osr)
    struct.pack_into("<I", header, 16, 0)
    struct.pack_into("<QQII", header, 20, frames, len(payload),
                     zlib.crc32(payload) & 0xFFFFFFFF, len(metadata_bytes))
    return bytes(header) + metadata_bytes + bytes(payload)


def packed_guard_hex(symbols):
    padded = list(symbols)
    while len(padded) % 5:
        padded.append(0)
    packed = bytearray()
    for start in range(0, len(padded), 5):
        digits = [value + 1 for value in padded[start:start + 5]]
        packed.append(digits[0] * 81 + digits[1] * 27 + digits[2] * 9
                      + digits[3] * 3 + digits[4])
    return packed.hex()


class Bds1ReferenceTests(unittest.TestCase):
    def test_valid_fixture_decodes_exact_radix3_symbols(self):
        symbols = [(-1, 0, 1)[index % 3] for index in range(64)]
        parsed = parse_bds1(fixture(symbols))
        self.assertEqual(list(parsed.iter_symbols()), symbols)
        self.assertEqual(parsed.header.frame_count, 1)
        self.assertEqual(parsed.header.osr, 32)

    def test_bds8_high_rate_fixture_is_accepted(self):
        parsed = parse_bds1(fixture([0] * 128, sample_rate=1_536_000, osr=64))
        self.assertEqual(parsed.header.sample_rate_hz, 1_536_000)

    def test_rejects_crc_and_radix_corruption(self):
        bad_crc = bytearray(fixture([0] * 64))
        bad_crc[-1] ^= 1
        with self.assertRaisesRegex(Bds1Error, "CRC32"):
            parse_bds1(bad_crc)
        bad_radix = bytearray(fixture([0] * 64))
        bad_radix[-1] = 243
        struct.pack_into("<I", bad_radix, 36, zlib.crc32(bad_radix[-13:]) & 0xFFFFFFFF)
        with self.assertRaisesRegex(Bds1Error, "Radix-3 byte"):
            parse_bds1(bad_radix)

    def test_rejects_non_neutral_padding_and_geometry(self):
        bad_padding = bytearray(fixture([0] * 64))
        bad_padding[-1] = 120
        struct.pack_into("<I", bad_padding, 36, zlib.crc32(bad_padding[-13:]) & 0xFFFFFFFF)
        with self.assertRaisesRegex(Bds1Error, "padding"):
            parse_bds1(bad_padding)
        wrong_size = bytearray(fixture([0] * 64))
        struct.pack_into("<Q", wrong_size, 28, 12)
        with self.assertRaisesRegex(Bds1Error, "geometry"):
            parse_bds1(wrong_size)

    def test_validates_paired_pre_and_post_roll_metadata(self):
        guard = {
            "encoding": "radix3-5-trits-per-byte-hex",
            "symbols_per_channel": 9,
            "left": packed_guard_hex([0] * 9),
            "right": packed_guard_hex([1, -1, 0, 1, -1, 0, 1, -1, 0]),
        }
        metadata = {
            "codec": "BDS", "profile": "BDS4", "osr": 32,
            "interpolator_filter": {"group_delay_output_samples": 9},
            "pre_roll": guard, "post_roll": guard,
        }
        parsed = parse_bds1(fixture([0] * 64, metadata=metadata))
        self.assertEqual(parsed.metadata["pre_roll"]["symbols_per_channel"], 9)

    def test_rejects_unpaired_or_non_neutral_boundary_guards(self):
        guard = {
            "encoding": "radix3-5-trits-per-byte-hex",
            "symbols_per_channel": 9,
            "left": packed_guard_hex([0] * 9),
            "right": packed_guard_hex([0] * 9),
        }
        metadata = {
            "codec": "BDS", "profile": "BDS4", "osr": 32,
            "interpolator_filter": {"group_delay_output_samples": 9},
            "pre_roll": guard, "post_roll": guard,
        }
        unpaired = dict(metadata)
        unpaired.pop("post_roll")
        with self.assertRaisesRegex(Bds1Error, "must be paired"):
            parse_bds1(fixture([0] * 64, metadata=unpaired))
        bad_padding = json.loads(json.dumps(metadata))
        bad_padding["post_roll"]["left"] = bad_padding["post_roll"]["left"][:-2] + "78"
        with self.assertRaisesRegex(Bds1Error, "padding"):
            parse_bds1(fixture([0] * 64, metadata=bad_padding))

    def test_rejects_metadata_identity_and_reserved_field_mismatch(self):
        bad_metadata = fixture([0] * 64, metadata={"codec": "BDS", "profile": "BDS8", "osr": 64})
        with self.assertRaisesRegex(Bds1Error, "metadata profile"):
            parse_bds1(bad_metadata)
        reserved = bytearray(fixture([0] * 64))
        struct.pack_into("<I", reserved, 16, 1)
        with self.assertRaisesRegex(Bds1Error, "reserved"):
            parse_bds1(reserved)


if __name__ == "__main__":
    unittest.main()
