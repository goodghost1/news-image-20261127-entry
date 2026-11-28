"""Entrypoint for the news-image-20261127 entry: The World Today.

Friday 27 November 2026, drawn in advance by gen.py and shipped in
this repository as entry.png. All this program does is prove the
shipped file is a whole, well-formed image of the right size and
then copy it to the output directory. It draws nothing, downloads
nothing and regenerates nothing, so running it on the grader's
read-only copy yields exactly the bytes we shipped.

Checks, in order: the file exists next to this script; it is under
the 1 MiB limit; its first bytes say PNG (or JPEG); for a PNG, the
chunk list walks cleanly to IEND, every chunk's CRC matches, the
IHDR says 1024x1024, and the file ends with the IEND trailer; for
a JPEG, the EOI marker is present at the end. The copy is then
re-hashed and compared with the original before we report success.
"""

import hashlib
import os
import shutil
import struct
import sys
import zlib

NAME = "entry.png"
MAX_BYTES = 1048576
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
JPG_MAGIC = b"\xff\xd8\xff"
JPG_END = b"\xff\xd9"


def fail(message):
    sys.stderr.write("error: %s\n" % message)
    raise SystemExit(1)


def chunk_crc(kind, payload, stored):
    """CRC of a PNG chunk: the 4-byte type plus its data bytes."""
    return zlib.crc32(kind + payload) & 0xFFFFFFFF == stored


def inspect_png(blob):
    """Walk the chunk list; returns (width, height) or fails."""
    if blob[:8] != PNG_MAGIC:
        fail("bad PNG signature")
    if blob[12:16] != b"IHDR":
        fail("first chunk is not IHDR")
    width, height = struct.unpack(">II", blob[16:24])
    if (width, height) != (1024, 1024):
        fail("image is %dx%d, expected 1024x1024" % (width, height))
    pos = 8
    saw_iend = False
    while pos + 12 <= len(blob):
        size, kind = struct.unpack(">I4s", blob[pos:pos + 8])
        end = pos + 12 + size
        if end > len(blob):
            fail("chunk %r runs past the end of the file" % kind)
        stored = struct.unpack(">I", blob[pos + 8 + size:pos + 12 + size])[0]
        if not chunk_crc(kind, blob[pos + 8:pos + 8 + size], stored):
            fail("chunk %r has a bad CRC" % kind)
        if kind == b"IEND":
            saw_iend = True
            if end != len(blob):
                fail("trailing bytes after the IEND chunk")
            break
        pos = end
    if not saw_iend:
        fail("no IEND chunk found")
    return width, height


def inspect_jpeg(blob):
    if blob[:3] != JPG_MAGIC:
        fail("not a PNG or JPEG by its first bytes")
    if not blob.endswith(JPG_END):
        fail("JPEG is missing its EOI marker")


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    source = os.path.join(here, NAME)
    if not os.path.isfile(source):
        fail("missing %s next to main.py" % NAME)
    with open(source, "rb") as handle:
        blob = handle.read()
    if len(blob) > MAX_BYTES:
        fail("%s is %d bytes, over the 1048576 limit" % (NAME, len(blob)))
    if blob.startswith(PNG_MAGIC):
        inspect_png(blob)
    elif blob.startswith(JPG_MAGIC):
        inspect_jpeg(blob)
    else:
        fail("not a PNG or JPEG by its first bytes")
    digest = hashlib.sha256(blob).hexdigest()
    print("%s: %d bytes sha256 %s" % (NAME, len(blob), digest))
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "out")
    os.makedirs(out_dir, exist_ok=True)
    target = os.path.join(out_dir, NAME)
    shutil.copyfile(source, target)
    with open(target, "rb") as handle:
        copied = handle.read()
    if hashlib.sha256(copied).hexdigest() != digest:
        fail("copy mismatch after writing " + target)
    print("wrote " + target)


if __name__ == "__main__":
    main()
