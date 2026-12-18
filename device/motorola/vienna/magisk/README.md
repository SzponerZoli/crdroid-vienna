# Magisk app preinstalled in the product partition

The ROM ships the official Magisk release APK so root can be set up without
side-loading it first. The APK itself is git-ignored, like the microG APKs.

```sh
curl -fLo device/motorola/vienna/magisk/Magisk.apk \
  https://github.com/topjohnwu/Magisk/releases/download/v31.1/Magisk-v31.1.apk
echo '89cefac0a318afa39fb3880c45c87b036c05bc1ebf02a7a715b7f8d7c26ac6e7  Magisk.apk' | sha256sum -c -
```

Root comes from the patched `init_boot` image built by `tools/magisk_patch_init_boot.sh`,
not from the preinstalled app: the app on its own does not grant root. The
patched image is produced from the stock `init_boot.img` with Magisk's own
`boot_patch.sh` and `magiskboot`, so the ramdisk layout matches what the Magisk
app would produce on-device.
