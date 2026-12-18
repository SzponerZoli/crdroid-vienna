#!/usr/bin/env python3
"""Replace one small LZ4-compressed file's contents inside an erofs image in
place, keeping its size: same blocks, same inode, same metadata.

  erofs_lz4_patch.py find   IMAGE OLD_FILE
  erofs_lz4_patch.py patch  IMAGE OLD_FILE NEW_FILE OUT_IMAGE

For erofs images whose only incompatible feature is ZERO_PADDING (legacy
LZ4, one 4 KiB block per physical cluster, no fragments, no tail packing,
no deduplication), as Motorola's vendor.img. `find` lists the blocks whose
LZ4 stream decodes to exactly OLD_FILE (it must be exactly one, holding the
whole file). `patch` recompresses NEW_FILE (same length as OLD_FILE) into that
block, zero-padded at the front like mkfs.erofs does, and checks that it
decodes back. Everything outside that block is copied unchanged; an AVB
footer, if any, is left stale and must be regenerated.
"""

import ctypes
import shutil
import struct
import sys

BLOCK = 4096
lz4 = ctypes.CDLL("liblz4.so.1")
lz4.LZ4_decompress_safe_partial.argtypes = [ctypes.c_char_p, ctypes.c_char_p,
                                            ctypes.c_int, ctypes.c_int, ctypes.c_int]
lz4.LZ4_compress_HC.argtypes = [ctypes.c_char_p, ctypes.c_char_p,
                                ctypes.c_int, ctypes.c_int, ctypes.c_int]


def decode(block, want):
    src = block.lstrip(b"\0")
    if not src:
        return None
    out = ctypes.create_string_buffer(want + 64)
    n = lz4.LZ4_decompress_safe_partial(src, out, len(src), want, want + 64)
    return out.raw[:n] if n > 0 else None


def check_sb(f):
    f.seek(1024)
    sb = f.read(128)
    magic, = struct.unpack_from("<I", sb, 0)
    incompat, = struct.unpack_from("<I", sb, 0x50)
    if magic != 0xE0F5E1E2 or sb[12] != 12:
        sys.exit("not an erofs image with 4 KiB blocks")
    if incompat != 0x1:
        sys.exit(f"unsupported erofs features {incompat:#x} (only ZERO_PADDING)")
    blocks, = struct.unpack_from("<I", sb, 36)
    return blocks


def find(image, old):
    hits = []
    with open(image, "rb") as f:
        blocks = check_sb(f)
        head = old[:64]
        for b in range(blocks):
            f.seek(b * BLOCK)
            block = f.read(BLOCK)
            data = decode(block, len(old))
            if data is not None and data[:64] == head:
                hits.append((b, data == old))
    return hits


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "find":
        old = open(sys.argv[3], "rb").read()
        for b, exact in find(sys.argv[2], old):
            print(f"block {b} (offset {b * BLOCK:#x}): {'exact' if exact else 'prefix only'}")
        return 0
    if len(sys.argv) == 6 and sys.argv[1] == "patch":
        image, old_path, new_path, out = sys.argv[2:]
        old, new = open(old_path, "rb").read(), open(new_path, "rb").read()
        if len(old) != len(new):
            sys.exit("the new file must have the old file's length")
        hits = find(image, old)
        exact = [b for b, ok in hits if ok]
        # Other files made from the same template may share a prefix.
        if len(exact) != 1:
            sys.exit(f"expected exactly one block holding the file, found {hits}")
        b = exact[0]
        dst = ctypes.create_string_buffer(BLOCK)
        n = lz4.LZ4_compress_HC(new, dst, len(new), BLOCK, 12)
        if n <= 0:
            sys.exit("new contents do not compress into one block")
        block = b"\0" * (BLOCK - n) + dst.raw[:n]
        if decode(block, len(new)) != new:
            sys.exit("recompressed block does not decode back")
        shutil.copyfile(image, out)
        with open(out, "r+b") as f:
            f.seek(b * BLOCK)
            f.write(block)
        print(f"patched block {b}: {n} compressed bytes (was "
              f"{BLOCK - len(open(image, 'rb').read()[b * BLOCK:(b + 1) * BLOCK].lstrip(bytes(1)))} "
              f"leading zero bytes before)")
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
