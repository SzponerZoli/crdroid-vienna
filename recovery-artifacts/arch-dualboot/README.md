# crDroid 13 r2 + Arch dual boot (slot A)

Built 2026-10-26 on the host from the r2 set (`../crdroid13/README.md`), not by a
full crDroid build. Purpose: crDroid's `/data` ends 128 GB before the end of the
`userdata` partition, so Arch Linux (mainline kernel, slot B, `../../../arch-vienna`)
can use the rest without any GPT change. **Do not edit the GPT on this phone**: a
hand-made table relocked the bootloader on 2026-10-26.

## What changed against r2

| Image | Change |
| --- | --- |
| `system-arch.img` | r2 `system.img` (`aced8595…`) extracted with `fsck.erofs` and re-packed by the build's own `build_image` and `system_image_info.txt`, plus `/system/etc/fstab.arch` (`../../device/motorola/vienna/rootdir/etc/fstab.arch`: stock `fstab.mt6878` with `length=102835945472` on `userdata`). A control pack without the file matched r2 byte for byte except the erofs build time. Extracted trees differ only by `fstab.arch`. Label `system_file`. |
| `vbmeta_system-arch.img` | Same recipe as r2 (test key, rollback 25, `KERN_PROT_META`/`HAB_META`, padding 65536; it regenerates r2 exactly), with the new system descriptor. |
| `vendor_boot-arch.img` | `../clean/` recovery fragment with only `system/etc/recovery.fstab` replaced (same `length=`), `tools/replace_cpio_file.py`, assembled by `tools/assemble_recovery_vendorboot.py --extra-cmdline androidboot.fstab_suffix=arch`. The same tool without the extras reproduces `../clean/clean-vendor_boot.img` exactly. |
| `vbmeta-arch.img` | `../crdroid13/vbmeta-crdroid13.img` with only the vendor_boot digest replaced (`tools/make_matching_recovery_vbmeta.py`). |

`avbtool verify_image --follow_chain_partitions --expected_chain_partition
vbmeta_system:2:<testkey>` passed with these four plus stock boot, init_boot, dtbo,
vendor, vendor_dlkm, system_dlkm, target-files product and r2 system_ext.

How it works: fs_mgr's default fstab search (`system/fs/fs_mgr/libfstab/fstab.cpp`,
`GetFstabPath`) tries the `fstab_suffix` boot config first, in `/odm/etc`,
`/vendor/etc`, then `/system/etc`; first-stage init finds no `fstab.arch` in its
ramdisk and falls back to `fstab.mt6878`. vold formats `/data` with make_f2fs and
`length/4096` sectors; make_f2fs trims only that range. AOSP 17 ignores the
`resize` flag.

## Flash (slot A, from Android, needs owner approval)

```sh
adb reboot fastboot                         # userspace fastbootd
fastboot getvar is-userspace                # yes
fastboot getvar current-slot                # a
fastboot flash system system-arch.img
fastboot flash vbmeta_system vbmeta_system-arch.img
fastboot flash vendor_boot vendor_boot-arch.img
fastboot flash vbmeta vbmeta-arch.img
fastboot -w        # ONLY this first time, while the Arch area is still empty
fastboot reboot
```

Check afterwards: `getprop ro.boot.fstab_suffix` = `arch`, `/data` about 95 GiB.

**Never `fastboot -w` / `erase userdata` once Arch exists**: the bootloader discards
the whole partition. A factory reset from Settings or recovery only formats
crDroid's part.

## Return to r2

`system`, `system_ext`, `vbmeta_system` from `crdroid17/out/target/product/vienna/`
(r2 hashes in `../crdroid13/README.md`), `vendor_boot` = `../clean/clean-vendor_boot.img`,
`vbmeta` = `../crdroid13/vbmeta-crdroid13.img`; then a data wipe (the f2fs would
grow back only through a format).
