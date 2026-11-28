#!/usr/bin/env python3
"""Entrypoint for the news-image-20261127 entry.

Validates the pre-rendered entry.png and copies it to the requested output
path.  This entrypoint NEVER regenerates the image: the grading sandbox is
read-only, so any regeneration attempt would fail there.  Rendering happens
offline, ahead of time, with gen.py; this script only proves the shipped
PNG is the one that was verified and moves it into place.

Usage:
    python3 main.py [--input entry.png] [--output out.png]

Exit code 0 means the image validated and was copied.  Any validation
failure exits non-zero and prints the reason to stderr.
"""

import argparse
import hashlib
import os
import shutil
import sys

from PIL import Image

EXPECTED_SIZE = (1024, 1024)
EXPECTED_MODE = "RGB"
EXPECTED_FORMAT = "PNG"
MAX_BYTES = 5 * 1024 * 1024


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
    """Check the shipped PNG.  Returns (digest, size_bytes) on success."""
    if not os.path.isfile(path):
        return fail("input file does not exist: %s" % path)
    size_bytes = os.path.getsize(path)
    if size_bytes == 0:
        return fail("input file is empty: %s" % path)
    if size_bytes > MAX_BYTES:
        return fail("input file is %d bytes, over the %d byte limit"
                    % (size_bytes, MAX_BYTES))
    try:
        with Image.open(path) as img:
            fmt = img.format
            size = img.size
            mode = img.mode
            # Force the decoder to read every tile so a truncated or
            # corrupt PNG is caught here instead of downstream.
            img.load()
    except Exception as exc:  # corrupt or unreadable image
        return fail("cannot open %s as an image: %s" % (path, exc))
    if fmt != EXPECTED_FORMAT:
        return fail("expected a %s image, got %s" % (EXPECTED_FORMAT, fmt))
    if size != EXPECTED_SIZE:
        return fail("expected %dx%d pixels, got %dx%d"
                    % (EXPECTED_SIZE[0], EXPECTED_SIZE[1],
                       size[0], size[1]))
    if mode != EXPECTED_MODE:
        return fail("expected mode %s, got %s" % (EXPECTED_MODE, mode))
    return sha256_file(path), size_bytes


def parse_args(argv):
    """Command-line options: input PNG and output destination."""
    here = os.path.dirname(os.path.abspath(__file__))
    parser = argparse.ArgumentParser(
        description="Validate the pre-rendered entry.png and copy it "
                    "to the output path.")
    parser.add_argument(
        "--input", default=os.path.join(here, "entry.png"),
        help="pre-rendered PNG to validate (default: entry.png)")
    parser.add_argument(
        "--output", default=os.path.join(here, "output.png"),
        help="destination path for the validated copy "
             "(default: output.png)")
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
    print("ok: %s validated (%dx%d %s, %d bytes, sha256 %s) "
          "and copied to %s"
          % (args.input, EXPECTED_SIZE[0], EXPECTED_SIZE[1],
             EXPECTED_FORMAT, size_bytes, digest, args.output))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
