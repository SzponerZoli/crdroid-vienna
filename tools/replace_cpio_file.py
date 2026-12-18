#!/usr/bin/env python3
"""Replace one regular file's contents in an lz4-compressed newc cpio
(a vendor_boot ramdisk fragment), keeping every other entry byte-identical.

  replace_cpio_file.py IN.cpio.lz4 PATH NEW_CONTENT_FILE OUT.cpio.lz4

PATH is the archive member (e.g. system/etc/recovery.fstab). Mode, owner and
timestamps of the member stay; only its size and data change.
"""

import pathlib
import subprocess
import sys

HDR = 110


def align4(n):
    return (n + 3) & ~3


def main():
    if len(sys.argv) != 5:
        print(__doc__, file=sys.stderr)
        return 2
    src, member, new_file, out = sys.argv[1:]
    raw = subprocess.run(["lz4", "-dc", src], check=True, capture_output=True).stdout
    new = pathlib.Path(new_file).read_bytes()
    result = bytearray()
    pos = 0
    found = False
    while True:
        hdr = raw[pos:pos + HDR]
        if hdr[:6] != b"070701":
            sys.exit(f"bad cpio header at {pos}")
        fields = [int(hdr[6 + 8 * i:14 + 8 * i], 16) for i in range(13)]
        mode, filesize, namesize = fields[1], fields[6], fields[11]
        name_end = pos + HDR + namesize
        name = raw[pos + HDR:name_end - 1].decode()
        data_start = align4(name_end)
        data_end = data_start + filesize
        next_pos = align4(data_end)
        if name == member:
            if mode & 0o170000 != 0o100000:
                sys.exit(f"{member} is not a regular file")
            fields[6] = len(new)
            hdr = b"070701" + b"".join(b"%08X" % f for f in fields)
            result += hdr + raw[pos + HDR:data_start] + new
            result += b"\0" * (align4(len(result)) - len(result))
            found = True
        else:
            result += raw[pos:next_pos]
        pos = next_pos
        if name == "TRAILER!!!":
            result += raw[pos:]
            break
    if not found:
        sys.exit(f"{member} not in the archive")
    subprocess.run(["lz4", "-l", "-12", "-q", "-f", "-", out], input=bytes(result), check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
