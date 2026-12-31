# -*- mode: python ; coding: utf-8 -*-
import os
import platform

block_cipher = None

arch = platform.machine().lower()
if arch in ('aarch64', 'arm64'):
    linux_binaries = [
        ('bin/7zzs-linux-arm64', 'bin'),
    ]
    for optional_bin in ('bin/erofs-extract-linux-arm64', 'bin/pluck-linux-arm64'):
        if os.path.exists(optional_bin):
            linux_binaries.append((optional_bin, 'bin'))
        else:
            print(f"WARNING: {optional_bin} not found; skipping from aarch64 bundle")
else:
    linux_binaries = [
        ('bin/7zzs', 'bin'),
        ('bin/erofs-extract-linux-amd64', 'bin'),
        ('bin/pluck-linux-amd64', 'bin'),
    ]

a = Analysis(['PixelFlasher.py'],
             pathex=['.'],
             binaries=linux_binaries,
             datas=[
                ("images/icon-64.png", "images"),
                ("images/icon-dark-64.png", "images"),
                ('bin/busybox_arm64-v8a', 'bin'),
                ('bin/busybox_armeabi-v7a', 'bin'),
                ('bin/busybox_x86', 'bin'),
                ('bin/busybox_x86_64', 'bin'),
                ('bin/aapt2_arm64-v8a', 'bin'),
                ('bin/aapt2_armeabi-v7a', 'bin'),
                ('bin/aapt2_x86', 'bin'),
                ('bin/aapt2_x86_64', 'bin'),
                ('bin/aapt2_armeabi-v7a', 'bin'),
                ('bin/pluck-android-arm64', 'bin'),
                ('bin/avbctl', 'bin'),
                ('bin/update_engine_client_r28', 'bin'),
                ('bin/update_engine_client_r72', 'bin'),
                ('android_versions.json', '.'),
                ('android_devices.json', '.'),
                ('locale', 'locale')
             ],
             hiddenimports=['_cffi_backend', 'payload_dumper', 'payload_dumper.dumper', 'payload_dumper.update_metadata_pb2', 'enlighten'],
             hookspath=[],
             runtime_hooks=[],
             excludes=[
                'bin/busybox_arm64-v8a',
                'bin/busybox_armeabi-v7a',
                'bin/busybox_x86',
                'bin/busybox_x86_64',
                'bin/aapt2_arm64-v8a',
                'bin/aapt2_armeabi-v7a',
                'bin/aapt2_x86',
                'bin/aapt2_x86_64',
                'bin/pluck-android-arm64',
                'bin/avbctl',
                'bin/update_engine_client_r28',
                'bin/update_engine_client_r72'
             ],
             win_no_prefer_redirects=False,
             win_private_assemblies=False,
             cipher=block_cipher,
             noarchive=False)

_host_lib_prefixes = ('libreadline.so', 'libtinfo.so', 'libncursesw.so', 'libncurses.so')
a.binaries = [
    entry for entry in a.binaries
    if not os.path.basename(entry[0]).startswith(_host_lib_prefixes)
]

pyz = PYZ(a.pure, a.zipped_data,
             cipher=block_cipher)
exe = EXE(pyz,
        a.scripts,
        a.binaries,
        a.zipfiles,
        a.datas,
        name='PixelFlasher',
        debug=False,
        strip=False,
        upx=True,
        console=False,
        icon='images\\icon-dark-256.ico',
        bootloader_ignore_signals=False,
        disable_windowed_traceback=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None)
