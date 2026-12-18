#!/usr/bin/env bash
# Patch a stock init_boot image with Magisk, host-side, using Magisk's own
# boot_patch.sh + magiskboot so the result matches what the Magisk app would
# produce on the device.
#
# Usage: tools/magisk_patch_init_boot.sh <stock-init_boot.img> <Magisk.apk> <out.img>
#
# The Magisk release APK ships the pieces this needs:
#   lib/x86_64/libmagiskboot.so   -> host magiskboot
#   lib/arm64-v8a/libmagiskinit.so, libmagisk.so, libinit-ld.so  -> ramdisk payload
#   assets/boot_patch.sh, assets/util_functions.sh               -> the patcher
#
# KEEPVERITY/KEEPFORCEENCRYPT default to true: this port keeps Motorola's stock
# verity layout and boots a custom vbmeta, so AVB must not be restructured here.
set -euo pipefail

device_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source_img="${1:?usage: $0 <stock-init_boot.img> <Magisk.apk> <out.img>}"
magisk_apk="${2:?usage: $0 <stock-init_boot.img> <Magisk.apk> <out.img>}"
out_img="${3:?usage: $0 <stock-init_boot.img> <Magisk.apk> <out.img>}"

for f in "$source_img" "$magisk_apk"; do
    [ -f "$f" ] || { echo "error: missing $f" >&2; exit 1; }
done

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

echo "Magisk APK: $(sha256sum "$magisk_apk" | cut -d' ' -f1)"
unzip -q "$magisk_apk" 'assets/*' 'lib/x86_64/*' 'lib/arm64-v8a/*' -d "$work/apk"

cp "$work/apk/assets/boot_patch.sh" "$work/apk/assets/util_functions.sh" "$work/"
cp "$work/apk/lib/arm64-v8a/libmagiskinit.so" "$work/magiskinit"
cp "$work/apk/lib/arm64-v8a/libmagisk.so" "$work/magisk"
cp "$work/apk/lib/arm64-v8a/libinit-ld.so" "$work/init-ld"
cp "$work/apk/lib/x86_64/libmagiskboot.so" "$work/magiskboot"
chmod 755 "$work/magiskboot" "$work/magiskinit" "$work/magisk" "$work/init-ld"

cp "$source_img" "$work/init_boot.img"
(
    cd "$work"
    KEEPVERITY=true KEEPFORCEENCRYPT=true bash boot_patch.sh init_boot.img
)

[ -f "$work/new-boot.img" ] || { echo "error: boot_patch.sh produced no image" >&2; exit 1; }

# Verify the Magisk payload really made it into the ramdisk before publishing.
(
    cd "$work"
    ./magiskboot unpack -h new-boot.img >/dev/null 2>&1
    entries="$(./magiskboot cpio ramdisk.cpio 'ls -r' 2>/dev/null)"
    for want in .backup/.magisk overlay.d/sbin/magisk.xz overlay.d/sbin/init-ld.xz; do
        grep -q -- "$want" <<<"$entries" || { echo "error: $want missing from patched ramdisk" >&2; exit 1; }
    done
)

mkdir -p "$(dirname "$out_img")"
cp "$work/new-boot.img" "$out_img"
echo "wrote $out_img"
echo "  size:   $(stat -c %s "$out_img") bytes (stock: $(stat -c %s "$source_img"))"
echo "  sha256: $(sha256sum "$out_img" | cut -d' ' -f1)"
