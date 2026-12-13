# -*- mode: python -*-

block_cipher = None

a = Analysis(['PixelFlasher.py'],
            pathex=['.'],
            binaries=[('bin/7zz', 'bin'), ('bin/erofs-extract-macos-amd64', 'bin'), ('bin/pluck-darwin-amd64', 'bin')],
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
                'bin/update_engine_client_r72',
                'wcwidth._wcwidth_c',
            ],
            win_no_prefer_redirects=False,
            win_private_assemblies=False,
            cipher=block_cipher)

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
          icon='images/icon-dark-256.icns')
app = BUNDLE(exe,
             name='PixelFlasher.app',
             version='12.3.0.0',
             icon='./images/icon-dark-256.icns',
             bundle_identifier='com.badabing.pixelflasher',
             info_plist={
                 'NSHighResolutionCapable': True,
             })
