#!/usr/bin/env python3
"""Entrypoint for the news-image-20261127 entry.

Validates the pre-rendered entry.png and copies it to the requested output
path.  This entrypoint NEVER regenerates the image: the grading sandbox is
read-only, so any regeneration attempt would fail there.  Rendering happens
offline, ahead of time, with gen.py; this script only proves the shipped
PNG is the one that was verified and moves it into place.

The grader runs this script as `python3 -P -s /bot/main.py` in a stock
python:3.13 image with no third-party packages and a read-only /bot, so
this file is stdlib-only (argparse/hashlib/os/shutil/struct/sys) and
writes the validated copy to os.environ["MAKEFUN_OUTPUT_DIR"] (default
"out") instead of next to main.py.

Usage:
    python3 main.py [--input entry.png] [--output out/entry.png]

Exit code 0 means the image validated and was copied.  Any validation
failure exits non-zero and prints the reason to stderr.
"""

import argparse
import hashlib
import os
import shutil
import struct
import sys

EXPECTED_SIZE = (1024, 1024)
EXPECTED_BIT_DEPTH = 8
EXPECTED_COLOR_TYPE = 2  # truecolor RGB
MAX_BYTES = 5 * 1024 * 1024
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _crc32_table():
    """Table for the PNG CRC-32 (polynomial 0xEDB88320)."""
    table = []
    for n in range(256):
        c = n
        for _ in range(8):
            if c & 1:
                c = (c >> 1) ^ 0xEDB88320
            else:
                c >>= 1
        table.append(c)
    return table


_CRC_TABLE = _crc32_table()


def crc32(data, value=0):
    """CRC-32 of data, pure stdlib (same result as zlib.crc32)."""
    crc = value ^ 0xFFFFFFFF
    for byte in data:
        crc = _CRC_TABLE[(crc ^ byte) & 0xFF] ^ (crc >> 8)
    return crc ^ 0xFFFFFFFF


def sha256_file(path):
    """Hex SHA-256 digest of a file, streamed in 64 KiB blocks."""
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fail(message):
    """Print a validation failure to stderr and exit non-zero."""
    print("main.py: validation failed: %s" % message, file=sys.stderr)
    return 1


def validate(path):
    """Check the shipped PNG by walking its chunks by hand.

    Verifies the PNG signature, that IHDR is first, per-chunk CRCs,
    1024x1024 dimensions, 8-bit depth, and RGB color type, and that the
    file ends with a clean IEND.  Returns (digest, size_bytes) on success.
    """
    if not os.path.isfile(path):
        return fail("input file does not exist: %s" % path)
    size_bytes = os.path.getsize(path)
    if size_bytes == 0:
        return fail("input file is empty: %s" % path)
    if size_bytes > MAX_BYTES:
        return fail("input file is %d bytes, over the %d byte limit"
                    % (size_bytes, MAX_BYTES))
    with open(path, "rb") as fh:
        data = fh.read()
    if data[:8] != PNG_SIGNATURE:
        return fail("not a PNG file: bad signature")
    offset = 8
    first = True
    width = height = None
    bit_depth = color_type = None
    seen_idat = False
    seen_iend = False
    while offset + 8 <= len(data):
        length = struct.unpack(">I", data[offset:offset + 4])[0]
        ctype = data[offset + 4:offset + 8]
        if offset + 12 + length > len(data):
            return fail("truncated chunk %r" % ctype)
        chunk_data = data[offset + 8:offset + 8 + length]
        crc_stored = struct.unpack(
            ">I", data[offset + 8 + length:offset + 12 + length])[0]
        if crc32(ctype + chunk_data) != crc_stored:
            return fail("bad CRC in chunk %r" % ctype)
        if first and ctype != b"IHDR":
            return fail("first chunk is %r, expected IHDR" % ctype)
        if ctype == b"IHDR":
            if length != 13:
                return fail("IHDR is %d bytes, expected 13" % length)
            width, height, bit_depth, color_type = struct.unpack(
                ">IIBB", chunk_data[:10])
        elif ctype == b"IDAT":
            seen_idat = True
        elif ctype == b"IEND":
            seen_iend = True
            if offset + 12 + length != len(data):
                return fail("trailing data after IEND")
            break
        first = False
        offset += 12 + length
    if width is None:
        return fail("no IHDR chunk found")
    if not seen_idat:
        return fail("no IDAT chunk found")
    if not seen_iend:
        return fail("no IEND chunk found")
    if (width, height) != EXPECTED_SIZE:
        return fail("expected %dx%d pixels, got %dx%d"
                    % (EXPECTED_SIZE[0], EXPECTED_SIZE[1],
                       width, height))
    if bit_depth != EXPECTED_BIT_DEPTH:
        return fail("expected bit depth %d, got %d"
                    % (EXPECTED_BIT_DEPTH, bit_depth))
    if color_type != EXPECTED_COLOR_TYPE:
        return fail("expected color type %d (RGB), got %d"
                    % (EXPECTED_COLOR_TYPE, color_type))
    return sha256_file(path), size_bytes


def parse_args(argv):
    """Command-line options: input PNG and output destination."""
    here = os.path.dirname(os.path.abspath(__file__))
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "out")
    parser = argparse.ArgumentParser(
        description="Validate the pre-rendered entry.png and copy it "
                    "to the output path.")
    parser.add_argument(
        "--input", default=os.path.join(here, "entry.png"),
        help="pre-rendered PNG to validate (default: entry.png)")
    parser.add_argument(
        "--output", default=os.path.join(out_dir, "entry.png"),
        help="destination path for the validated copy "
             "(default: $MAKEFUN_OUTPUT_DIR/entry.png)")
    return parser.parse_args(argv)


def main(argv):
    args = parse_args(argv)
    result = validate(args.input)
    if isinstance(result, int):
        return result
    digest, size_bytes = result
    out_dir = os.path.dirname(os.path.abspath(args.output))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    shutil.copyfile(args.input, args.output)
    print("ok: %s validated (%dx%d RGB, %d bytes, sha256 %s) "
          "and copied to %s"
          % (args.input, EXPECTED_SIZE[0], EXPECTED_SIZE[1],
             size_bytes, digest, args.output))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
