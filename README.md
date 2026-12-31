<div id="toc">
  <img src="/images/icon-dark-128.png" alt="PixelFlasher Icon" align="left" />
  <ul style="list-style: none;">
    <summary>
      <h1>PixelFlasher</h1>
    </summary>
  </ul>
</div>

[![License](https://img.shields.io/badge/License-GPLv3-blue.svg)](https://www.gnu.org/licenses/gpl-3.0) [![Github Releases](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fbadabing2005%2FPixelFlasher%2Fbadges%2Fdownloads.json&style=flat)](https://github.com/badabing2005/PixelFlasher/releases)

<BR>

## Table of contents

- [Table of contents](#table-of-contents)
- [Description / Features](#description--features)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
  - [Release Files](#release-files)
  - [Supported platforms](#supported-platforms)
- [Status](#status)
- [Build it yourself](#build-it-yourself)
- [Usage](#usage)
  - [Basic Mode](#basic-mode)
  - [Expert Mode](#expert-mode)
- [Translations](#translations)
  - [Contributing Translations](#contributing-translations)
  - [Translation Limitations](#translation-limitations)
  - [Available languages](#available-languages)
- [Credits](#credits)
- [Troubleshooting](#troubleshooting)
- [Disclaimer](#disclaimer)

## Description / Features

As the name suggests this is an application to flash (update) Pixel™ phones (possibly all Google™ made phones/tablets, YMMV.)  
PixelFlasher at its core is a UI layer (with bells and whistles) on top of adb / fastboot commands, hence **many of its features can be used on non Pixel devices as well.** (YMMV).  
The executable which can be found in [releases section](https://github.com/badabing2005/PixelFlasher/releases) is self contained single file and does not require Python™ to be installed on the system.

The application has two modes, normal mode (basic) and advanced mode (expert).

**Basic mode:** Should suit most users. Some of the features in basic mode are:

- Simple UI interface, click and go. No more command line, no more placing all files in one directory.
- `boot.img` / `init_boot.img` management UI, select the boot / init_boot file to patch and click the patch button.
Fully Automated patching with Magisk, Apatch, KernelSU, KernelSU-Next, SukiSU, Wild_KSU, BakaSU (without manual steps) and perform upgrades without losing root.  
No more manually extracting files transferring to the phone, patching / re-flashing and doing multiple reboots.  
No more setting airplane mode and clearing storage to retain Play Integrity passing.
- Display details of `boot.img`, `init_boot.img`, `vendor_boot.img`
  - SHA1 checksum.
  - Origin (file it was extracted from).
  - Whether it is patched or not, and if it is patched.
    - What version of Magisk was used to patch it.
    - On what device it was patched.
    - Date of patching.
    - The SHA1 of the source boot.img file.
    - Image size
    - Hash algorithm
    - Prop: *.os_version
    - Prop: fingerprint
    - Prop: secuirty_patch
    - Kernel build / date
  - Option to Live boot from a choice of stock image or patched image.
  - Flash just the selected boot / init_boot / vendor_boot image (stock or patched).
- Choose to keep data or wipe data while flashing (Full OTA flashing always keeps data).
- Ability to flash even if multiple devices are connected to the computer.
- Option to flash to inactive slot (Full OTA always flashes to inactive slot).
- Display information about the phone.
  - ID
  - Hardware model.
  - Device architecture.
  - Current installed firmware (build).
  - If it is rooted and with which tool and version.
  - Which of the supported rooting applications are installed and their respective versions.
  - List installed Magisk modules.
  - Connection mode (Adb | Fastboot | Sideload | Recovery).
  - Bootloader version.
  - Active slot.
  - Android OS API version.
  - Convenient quick links to download Android platform tools or device firmware.
  - And a lot more...
- In app download of all Pixel phone / watch firmware images, full OTA images, beta images and canary images (past an present).
- Rooting Application installation UI, [screenshot](images/Magisk-Installer.png). Supported versions:
  - Magisk stable (official)
  - Magisk beta (official)
  - Magisk debug (official)
  - Magisk Release (official)
  - Magisk Pre-Release (official)
  - KernelSU
  - KernelSU-Next
  - Apatch
  - SukiSU
  - Wild_KSU
  - BakaSU
  - Magisk zygote64_32 canary
  - Special builds that disable modules (used to recover from bootloops due to bad modules).
    - Magisk special v31100
    - Magisk special v30600
    - Magisk special v27001
    - Magisk special v26401
    - Magisk special v25203
- Magisk Backup Manager, [screenshot](images/Magisk-Backup-Manager.png).
  - List all Magisk backups currently on the device.
  - Highlight the one that is backup of the current installed version.
  - Delete backups.
  - Manually add backup from PC.
  - Auto Backup: PixelFlasher figures out what needs to be backed up, and if it finds it on the PC, it creates the backup.
- Magisk settings management, [screenshot](images/magisk-settings.png):
  - Enable / disable Magisk modules, this comes in handy to disable suspect modules before an upgrade.
  - Install Magisk module (zip selection).
  - Direct install common Magisk modules:
    - osm0sis [PlayintegrityFork](https://github.com/osm0sis/PlayIntegrityFork)
    - [TrickyStore](https://github.com/5ec1cff/TrickyStore)
    - [TrickyStoreOSS](https://github.com/beakthoven/TrickyStoreOSS)
    - [TeeSimulator](https://github.com/JingMatrix/TEESimulator)
    - [TeeSimulator-RS](https://github.com/Enginex0/TEESimulator-RS/releases)
    - [TargetedFix](https://github.com/VisionR1/TargetedFix)
    - [ZygiskNext](https://github.com/Dr-TSNG/ZygiskNext)
    - Systemless Hosts
  - Enable / disable Zygisk.
  - Enable / disable Magisk denylist.
  - Add / remove application to Magisk denylist (through PixelFlasher's App Manager).
  - Grant / deny / SU permissions to an app, with control of (through PixelFlasher's App Manager):
    - Enable / disable notifications
    - Enable / disable logging
    - Grant until (Forever, 10 min, 20 min, 30 min, 60 min)
  - Revoke SU permissions
- Display Android Platform Tools (SDK) version and warn / block if the version is old or has known issues.
- Install APK (an app) file from the computer onto the device with optional:
  - Set ownership to Play Store Market
  - Bypass low target sdk block
- Wireless Manager, to wirelessly connect to adb debug or adb wireless with pairing support.
- Advanced features are hidden to keep the interface simple and easy to follow.
- Easily open ADB shell to the device.
- Support for Genymotion Scrcpy to mirror Android devices (video and audio) via USB or over TCP/IP, and allows to control the device with the keyboard and the mouse of the computer.
- A lot of checks and validations for smooth operation with quite verbose console output to inform about every step of the operation.
- Automatic check for program and Magisk module updates.
- App Manager, [screenshot](images/Package-Manager.png):
  - Disable (Freeze)
  - Enable
  - Uninstall
  - Add to Magisk Denylist
  - Remove from Magisk Denylist
  - SU Permissions
  - Install APK
  - Download APK
  - Launch
  - View Application Permissions
  - Kill
  - Clear Application Data
  - Multi-Select
  - Show Package Details.
  - Add / remove app to Magisk denylist.
  - Control app's superuser permissions, [screenshot](images/su-permissions.png).
  - Export Application list
  - Filtering
- Configurable Toolbar
- Pif Manager (see a bit outdated but still valid [UI Workflow](https://xdaforums.com/t/pixelflasher-a-gui-tool-for-flashing-updating-rooting-managing-pixel-phones.4415453/post-87412305))
  - Automatically detect Pif related installed modules and manage.
    - Pull / Modify / Push Pif prints to device
    - Cleanup DroidGuard
    - Push keybox.xml
    - Edit TrickyStore Target
    - Edit TrickyStore SP
    - Process an image file to extract Pif print
    - Process build prop(s) to extract Pif Print
    - Check / Auto-check Play Integrity.
      - Play Integrity API Checker
      - Simple Play Integrity Checker
      - Android Integrity Checker
      - TB Checker
      - Play Store
    - Automatically get Pixel Beta Pif ()
    - Get the Canary miner
    - Get TheFreeman193 random Pif
    - Conversion tools
    - Built in json validation
  - Automatically detect TargetedFix module and manage.
    - Add TF Target
    - Delete TF Target
    - Edit TF Targets
    - Push TF Prop
- PI (Play Integrity) Analysis Report to troubleshoot PI related issues.
  - Device state and other device related details
  - Magisk (if available):
    - modules list.
    - denylist.
  - TrickyStore (if available):
    - `/data/adb/tricky_store/spoof_build_vars`
    - `/data/adb/tricky_store/keybox.xml` (Not the contents, just if the certificates are revoked or not)
    - `/data/adb/tricky_store/target.txt`
    - `/data/adb/tricky_store/security_patch.txt`
    - `/data/adb/tricky_store/tee_status`
  - TEESimulator (if available):
    - `/data/adb/teesim/keybox.xml` (Not the contents, just if the certificates are revoked or not)
    - `/data/adb/teesim/config.json`
    - `/data/adb/teesim/overrides.json`
    - `/data/adb/teesim/harvested.json`
  - PlayIntegrity Fork (if available):
    - `/data/adb/modules/playintegrityfix/custom.pif.json`
    - `/data/adb/modules/playintegrityfix/custom.pif.prop`
    - `/data/adb/modules/playintegrityfix/custom.app_replace.list`
    - `/data/adb/modules/playintegrityfix/scripts-only-mode`
  - TargetedFix (if available):
    - `/data/adb/modules/targetedfix/pif.json`
    - Contents of evert app json configuration referenced in target.txt
  - PlayIntegrityFix (if available):
    - `/data/adb/modules/playintegrityfix/pif.json`
    - `/data/adb/pif.json`
  - HMA-OSS (if available):
    - `/data/misc/hide_my_applist_*/status.json`
    - `/data/misc/hide_my_applist_*/preset_cache*.json`
    - `/data/misc/hide_my_applist_*/config.json`
    - `/data/misc/hide_my_applist_*/log/runtime.log` (last 50 lines)
  - Whether a testkey ROM is used or not.
  - logcat for PlayIntegrity and TrickyStore related logs.
  - Playstore and GMS versions.
  - Droidguard VM list.
  - If any custom ROM injection apps are installed from:
    - Xiaomi.eu
    - EliteRoms
    - helluvaOS
    - hentaiOS
    - Evolution X
    - PixelOS
  - Check overlays (if contents of /debug_ramdisk is visible without root)
- My Tools, add / remove and manage personal tools to be launched from within the app.
- Dev Tools
  - Check keybox validity (one or many)
    - If the certificates in the keybox are on revocation list.
    - If they are AOSP certificates
    - If they are expired or expiring soon.
    - If they are long chained.
    - If any of the certificate issuers are on shadow banned list.
  - Decode Binary XML
  - AVB Image info tool
- Devices, to manage when multiple devices are connected to the PC

**Expert mode:** (should only be turned on by experienced users). In addition to the basic features, you get:

- The ability to flash custom ROM (with or without patching `boot` / `init_boot`)
- Option to flash to both slots.
- Option to flash to inactive slot.
- Options to disable verity and or verification.
- Ability to change the active slot.
- Ability to live boot to custom `boot` (temporary stock or root).
- Ability to boot to recovery, fastbootd, safe mode, download mode and sideload.
- Ability to flash custom image: boot, recovery, radio, kernel, ...
- Ability to sideload an image.
- Lock / Unlock bootloader.
- Option to gain temporary root (good for testing or checking things out).
- SOS Disable Magisk modules to get out of bootloop.
- Force option when flashing.
- Option to skip rebooting.
- Option to wipe.
- Partition Manager:
  - Erase single or multi partitions.
  - Dump / create backup of single or multi partitions and save to PC.

## Prerequisites

- [Android SDK Platform-Tools](https://developer.android.com/studio/releases/platform-tools.html).
- USB Debug turned on in Developer Options and authorized for your computer. (see excellent guide links in credits section below).
- Android Pixel phone [factory image](https://developers.google.com/android/images) or Android Pixel phone [full OTA image](https://developers.google.com/android/ota) (recommended).
- Bootloader unlocked phone if you want to root or flash Factory image (see excellent guide links in credits section below).
  **Note:** Stock OTA sideloading does not require an unlocked bootloader.
- On Windows: The latest [Google USB drivers](https://developer.android.com/studio/run/win-usb?authuser=1%2F) installed in adb and fastboot modes.
- On MacOS: [Allow USB Accessory to connect](https://support.apple.com/en-us/102282) (very important!).
- On Linux: [User needs to be added](https://developer.android.com/studio/run/device#setting-up) to `plugdev` group.
  Arch distro users, you might want to check [this](https://github.com/badabing2005/PixelFlasher/issues/283).

## Installation

PixelFlasher doesn't have to be installed, just double-click it and it'll start.  
Check the [releases section](https://github.com/badabing2005/PixelFlasher/releases) for downloads.  

### Release Files

[![Windows](https://img.shields.io/badge/-Windows_x64-blue.svg?style=for-the-badge&logo=windows)](https://github.com/badabing2005/PixelFlasher/releases/latest/download/PixelFlasher.exe)[![Linux](https://img.shields.io/badge/-Linux-red.svg?style=for-the-badge&logo=linux)](https://github.com/badabing2005/PixelFlasher/releases/latest/download/PixelFlasher_Ubuntu_24_04)[![MacOS](https://img.shields.io/badge/-MacOS-black.svg?style=for-the-badge&logo=apple)](https://github.com/badabing2005/PixelFlasher/releases/latest/download/PixelFlasher_macos.dmg)[![Other variants](https://img.shields.io/badge/-Other-grey.svg?style=for-the-badge)](#release-files)[![All versions](https://img.shields.io/badge/-All_Versions-lightgrey.svg?style=for-the-badge)](https://github.com/badabing2005/PixelFlasher/releases)

File|Description
:---|:---
[PixelFlasher.exe](https://github.com/badabing2005/PixelFlasher/releases/latest/download/PixelFlasher.exe)|Windows standalone x64 binary (recommended for **Windows**)
[PixelFlasher-arm64.exe](https://github.com/badabing2005/PixelFlasher/releases/latest/download/PixelFlasher-arm64.exe)|Windows standalone arm64 binary (recommended for **Windows arm64**)
[PixelFlasher_win_2019.exe](https://github.com/badabing2005/PixelFlasher/releases/latest/download/PixelFlasher_win_2019.exe)|Built with Windows 2019, to be used on older Windows)
[PixelFlasher_MacOS.dmg](https://github.com/badabing2005/PixelFlasher/releases/latest/download/PixelFlasher_MacOS.dmg)|Universal MacOS (11+) standalone executable (recommended for **MacOS**)
[PixelFlasher_MacOS_legacy.dmg](https://github.com/badabing2005/PixelFlasher/releases/latest/download/PixelFlasher_MacOS_legacy.dmg)|x86_64 MacOS standalone executable (to be used on older MacOS devices)
[PixelFlasher_Ubuntu_24_04](https://github.com/badabing2005/PixelFlasher/releases/latest/download/PixelFlasher_Ubuntu_24_04)|Built on Ubuntu 24.04 Linux standalone x64 binary (recommended for **Linux**)
[PixelFlasher_Ubuntu_24_04_arm64](https://github.com/badabing2005/PixelFlasher/releases/latest/download/PixelFlasher_Ubuntu_24_04_arm64)|Built on Ubuntu 24.04 Linux standalone arm64 binary (for **Linux arm64 / aarch64**, e.g. Raspberry Pi)
[PixelFlasher_Ubuntu_22_04](https://github.com/badabing2005/PixelFlasher/releases/latest/download/PixelFlasher_Ubuntu_22_04)|Built on Ubuntu 22.04 Linux standalone x64 binary

### Supported platforms  

- Windows
- macOS. Download the DMG or Install via [Homebrew](https://brew.sh) by a single command:

  ```bash
  brew install badabing2005/pixelflasher/pixelflasher
  ```

- Linux (See [this](https://github.com/badabing2005/PixelFlasher/issues/23) if you're having issues with a Linux build.)

## Status

Scan the [list of open issues](https://github.com/badabing2005/PixelFlasher/issues) for bugs and pending features.

**Note**
This is my first wxPython based project. I got ideas and inspiration from [nodemcu-pyflasher](https://github.com/marcelstoer/nodemcu-pyflasher).  
If you have constructive feedback as for how to improve the code please do reach out to me.

## Build it yourself

If you want to build this application yourself you need to:
**Setup**

- Download or clone the repository.
- Install [Python 3.x](https://www.python.org/downloads/) and [Pip](https://pip.pypa.io/en/stable/installing/) (it comes with Python™ if installed from `python.org`)  
_See note below if building on MacOS._
- Install virtualenv `pip3 install virtualenv`
- Create a virtual environment with:
  - On Windows: `virtualenv --python <PATH_TO_PYTHON_EXE> venv`
  - On Linux / MacOS: `python3 -m venv venv`
- Activate the virtual environment with:
  - On Windows: `.\venv\Scripts\activate`
  - On Linux / MacOS: `. venv/bin/activate`
- Run `pip3 install -r requirements.txt`

**A note on Linux:** As described on the [downloads section of `wxPython`](https://www.wxpython.org/pages/downloads/), wheels for Linux are not published on PyPI, and `extras.wxpython.org` is slow and unreliable, so `pip` often times out against it (and a fallback would build wxPython from source, which takes a very long time).

The project CI uses a fast mirror of that server (clone of [badabing2005/wxpython-wheels](https://github.com/badabing2005/wxpython-wheels)) — create a local `wheels/` directory in the repository root, download the wheel for your Python version and Ubuntu release into it, and it will be picked up automatically by `pip` (the `--find-links wheels` line in `requirements.txt`):

```bash
mkdir -p wheels
# Ubuntu 24.04 with Python 3.13 (adjust cp313 / ubuntu-22.04 / version as needed):
wget -c --tries=30 --timeout=30 \
  https://github.com/badabing2005/wxpython-wheels/releases/download/ubuntu-24.04/wxPython-4.2.2-cp313-cp313-linux_x86_64.whl \
  -P wheels/

pip3 install -r requirements.txt    # uses ./wheels, no slow server access
```

Alternatively, you can still download directly from `extras.wxpython.org` (`wget -c` handles the flaky server much better than `pip`, and skips pip's 15 s timeout + retry loops):

```bash
# Assuming you are running it on Ubuntu 20.04 LTS with GTK3
wget -c https://extras.wxpython.org/wxPython4/extras/linux/gtk3/ubuntu-20.04/wxPython-<version>-cp<xx>-cp<xx>-linux_x86_64.whl -P wheels/
```

If you're building on Fedora, take a look at [this](https://github.com/badabing2005/PixelFlasher/issues/262) (Credit to @xChAmeLIoNz).

**A note on Windows**
If you run into troubles installing wxPython on Windows, you can download wxPython wheel file matching your version of Python™ from wxpython [snapshot-builds](https://wxpython.org/Phoenix/snapshot-builds/?C=M;O=D)
Look for `cp310` if your python™ version is 3.10
You install it with `pip`, for example this would be the command to install 3.10 version.

```bash
pip install wxPython-4.1.2a1.dev5308+2258f215-cp310-cp310-win_amd64.whl
```

**A Note on MacOS**
Don't install Python™ on MacOS, instead
`brew install wxpython`, this will install Python™ 3.9.12, the installed wxPython will only work with this version of Python.
If python 3.9.12 is not in the system path, you can find it here:  
`/usr/local/Cellar/python@3.9/3.9.12/Frameworks/Python.framework/Versions/3.9/bin`  
It is advised that you add this to your system `PATH`
On MacOS, you should also install `create-dmg`

```bash
brew install node graphicsmagick imagemagick 
npm install --global create-dmg
```

**Build**
Run `build.bat` on Windows or `build.sh` on Linux / MacOS.

## Usage

### Basic Mode

![Image of PixelFlasher GUI](/images/basic-gui.png)

1. First thing to do is select Android™ Platform Tools, you'd have to select where it is installed (unpacked).
You can download the latest Android™ Platform Tools by clicking the ![Image of link](/images/open-link-16.png) next to it.  
If you have multiple versions, you can select another version, although it is best to always use the most recent version (The selected version will be identified and displayed.)  
2. Hit the `Scan` button to detect connected devices, the application will detect all connected devices  
(in adb, fastboot, sideload, recovery modes) and populate the combo box (2).
3. Select your device from the list in the combo box.
The following information about the connected device is displayed.  
    - (1st field) Rooted devices will be identified with a checkmark ✓.
    **Note:** If you want PixelFlasher to detect root, or automatically use Magisk to patch boot.img, you need to grant root permissions to `shell` in Magisk.  
    ![Image of shell root access](/images/shell-root.png)
    - (1st field) Non-Rooted devices will be identified with a ✗.
    - (1st field) Devices in fastboot mode will be identified with a ? (in fastboot mode, root status cannot be determined).
    - (2nd field) (adb), (f.b), (sid) or (rec) to indicate connection mode adb / fastboot / sideload / recovery.
    - (3rd field) Device ID.
    - (4th field) Device hardware.
    - (5th field) Current running firmware (in fastboot mode current firmware cannot be determined).
4. Next select the full OTA (recommended) or factory zip file (don't unzip), the application will recognize the phone model from the image name and validate the SHA-256 checksum.  
You can download both OTA and factory images by clicking the ![Image of link](/images/open-link-16.png) next to it.
**Note:** Because both firmware package and full OTA are complete images, you can upgrade to any newer version without worrying about jumping versions (downgrades with factory image are possible only with wipe data).
⚠️ Do not rename the downloaded file or extract parts of it, just point to the downloaded zip. PixelFlasher does validations to ensure you don't accidentally flash the wrong image to your device.
5. Process the full OTA or factory image.
PixelFlasher will extract `boot.img`, `init_boot.img` `vendor_boot.img`, `vbmeta.img` from the image (if present in the image) and populate the boot list with an entry (5). This entry represent the stock boot / init_boot / vendor_boot.  
6. Select the stock entry from step 5 in the boot list, the selected file can be patched (6), or flashed (10).
7. Optional: Select this option if you want to patch the with Magisk, Apatch, KernelSU, KernelSU-Next, SukiSU, WildKSU or BakaSU. If rooting application is not already installed on your phone, PixelFlasher will install it for you and will automatically select the right image to patch (`boot.img`, `init_boot.img`, `vendor_boot.img`)
Your phone does not need to be rooted to create a patched file.
This would be the typical choice for monthly updates.  
This option will allow updating the phone without losing root (not even temporarily).  
**Note:** See note above for granting root permissions to `shell`.  
Whether the phone is rooted or not, the whole process is without any manual step.  
8. If you want to flash (10) a patched file select the newly added entry.  
The following details are listed.  
    - ![Image of patched-boot](/images/patched-16.png) Indicates that the selection is patched.
    - **SHA1** is (shortened for display only) is sha1 of the selected item.
    - **Source SHA1** (shortened for display only) SHA1 of source (stock image) used to create a patch.
    - **Package Fingerprint** is just the filename portion of the image (without the extension).
    - **Patched with Version** indicates the version of patching app used to patch the image (if applicable).
    - **Patched Method** indicates what method PixelFlasher used to create a patch (possible options: `root`, `app`, `uiautomator`, `manual`)
    - **Patched on Device** indicates the device model that performed the patching. You should always use patched images that match the model of the device that it will be flashed on.
    - **Date** is the item extraction or creation date.
    - **Package Path** indicates the image file from which the stock image was extracted.
9. Select the Flash Mode, PixelFlasher will automatically select applicable flash mode based on the selected image type.
    - If full OTA image is selected in step 4:
      - **Full OTA**: Will flash full OTA image in sideload mode.
      Features of this mode:
        - This will always flash to **inactive slot only**, (hence why the option to flash to both slots is disabled) similar to how OTA updates happen on the phone.
        - It will always be **Keep Data**, there is no option for **Wipe**, hence why the option is disabled.
        - If something goes wrong during flashing, the active slot is unaffected and the phone boots back to active functional slot.
        - If you flash to both slots (ie flash twice in a row) then both slots would be bootable (recommended).
        - Your phone's bootloader does not have to be unlocked to be able to flash full OTA image (stock boot only).
        - You cannot downgrade with OTA, the version being installed has to be equal or higher.
    - If factory firmware is selected in step 4:
      - **Keep Data**: In this mode `-w` flag is removed from the flash scripts so that data is not wiped. This is commonly known as `dirty flashing`.
      - **WIPE all data**: As the text suggests, this will wipe your data, use it with caution!  
      If this mode is selected PixelFlasher will ask for confirmation during the flashing phase.
      - **Dry Run**: In this mode, the phone will reboot to bootloader, and then mimic the flash actions (i.e. reboot into bootloader) without actually flashing anything (it prints to the console the steps it would have performed if dry run was not chosen).
      This is handy for testing to check if the PixelFlasher properly is able to control fastboot commands.
10. Optional: Open Magisk Modules Manager (works with most rooting apps that PixelFlasher supports) and disable (uncheck) modules known to cause issues during upgrades (highly recommended). (The list below has never caused issues for me, so I keep them enabled YMMV).  
![Image of PixelFlasher GUI](/images/magisk-modules-manager.png)
11. **Sideload OTA** or **Flash Device** This is the final step, to actually flash the phone in the selected `Flash Mode`.  
**Note**: Unlike the previous versions of the PixelFlasher, all the options are dynamic, i.e. depending on what you select before clicking the Flash button, there is no more concept of prepared package.
PixelFlasher will first present you the selected options and ask for your confirmation if you want to proceed with flashing.
12. Monitor the **console** output and observe the performed actions and their outcomes.
13. After successful flashing of OTA or factory image, it is recommended that you wait 10 minutes after the system loads to allow it to complete the merge.
14. In case of trouble, click on **Support** button to generate encrypted and optionally sanitized (redacted) support logs archive.

### Expert Mode

To enable the export mode use the **File Menu | Advanced Configuration** and select `Enable Advanced Options`
![Image of PixelFlasher GUI](/images/advanced-options.png)
![Image of PixelFlasher GUI](/images/advanced-gui.png)

In this mode the following additional options are exposed (green bounding boxes), below notes are more for enumeration than a guide, as they should be trivial and obvious to an expert.

1. Option to Change the Active Slot (the inactive slot is automatically selected).  
Options to reboot to Recovery, Download, Safe Mode.
2. Options to Lock / Unlock bootloader, Option to disable Magisk modules when bootlooping, partitions manager.
3. Apply Custom ROM. This replaces the factory ROM image with the selected file.  
PixelFlasher extracts `boot.img` (or `init_boot.img` for Pixel 7 or newer devices) from the ROM image and displays below for selection or patching.
Please make sure to read the documentation of the chosen ROM, as each custom ROM instructions could be different.  
To be clear, this is what PixelFlasher does internally when this mode is selected, please understand it, and don't use it if the selected ROM guide does not fit the bill.
You've been warned!
    - Keeps stock bootloader and radio images.
    - Replaces the stock ROM image with the selected custom ROM image.
    - Flashes in the chosen `Flash Mode` just like a stock image, i.e. bootloader, custom ROM and radio images in the original order that they were in the stock firmware.
    - Patching `boot.img` (or `init_boot.img` for Pixel 7 or newer devices) can be performed if the option is selected. You can select any of the listed files.
    - Flash Mode is similar to basic flash mode described above in step 7.  
4. Custom Flash. select this to switch from flashing a Factory Image to flashing a single file.
5. Browse to select a a valid image file (.img or .zip).
Or select a boot.img from the list above and click on the paste button to paste the selected boot.img into the file selection.
Choose the dropdown to select image type.  
    - boot (can be flashed to Live or boot) - Expected file type .img
    - bootloader - Expected file type .img
    - init_boot - Expected file type .img
    - dtbo - Expected file type .img
    - product - Expected file type .img
    - radio - Expected file type .img
    - recovery - Expected file type .img
    - super_empty - Expected file type .img
    - system - Expected file type .img
    - system_ext - Expected file type .img
    - system_other - Expected file type .img
    - vbmeta - Expected file type .img
    - vbmeta_system - Expected file type .img
    - vbmeta_vendor - Expected file type .img
    - vendor - Expected file type .img
    - vendor_boot - Expected file type .img
    - vendor_dlkm (the device will be put into fastbootd mode during this operation) - Expected file type .img
    - image - Expected file type .zip
    - SIDELOAD - Expected file type .zip  
Select the appropriate flash options.
**Note:** For Tensor devices (Pixel 6 or newer devices) When `Flash to both slots` option is selected, Pixelflasher flashes each slot individually to overcome a Google bug that fails with the option `--slot=all`

## Translations

PixelFlasher currently includes French and Spanish translations, which were created using online translation tools. While these translations are functional, they may contain inaccuracies or awkward phrasing.

### Contributing Translations

If you'd like to help improve existing translations or add support for a new language:

- Use `locale\en\LC_MESSAGES\pixelflasher.po` as your template for translation.
- Submit your corrections or new language translations as a pull request.

### Translation Limitations

Please note the following about translations in PixelFlasher:

- Not all strings are translated; some will never be translated while others may be added in the future.
- Standard output (stdout) and console logs will never be translated.
- UI sizes and positions may be disrupted by languages that require more space (or much less space) for text elements - these UI adjustments won't be made to accommodate different languages.

Your help improving translations is greatly appreciated!

### Available languages

- French `fr`, used online translation (it could be imperfect)
- Spanish `es`, used online translation (it could be imperfect)
- Traditional Chinese `zh-rTW`, thanks to [EdwardWu](https://github.com/bluehomewu)
- Simplified Chinese `zh_CN`, thanks to [LittlenineEnnea](https://github.com/LittlenineEnnea)
- Italian `it`, thanks to [bandrea83](https://github.com/bandrea83)
- Brazilian Portuguese `pt_BR`, thanks to [AstralunaProject](https://github.com/AstralunaProject)

## Credits

- First and foremost [Magisk](https://github.com/topjohnwu/Magisk/releases) by [John Wu](https://github.com/topjohnwu) which made rooting Pixel™ phones possible, without it none of this would have mattered.
- Big thanks to [[ryder203]](https://www.t-ryder.de/), [[t-ryder]](https://xdaforums.com/m/t-ryder.3705546/) for his valuable ideas, feedback and testing. Your contributions are very much appreciated.
- [[Homeboy76]](https://xdaforums.com/m/homeboy76.4810220/), [[v0latyle]](https://xdaforums.com/m/v0latyle.3690504/) and [[roirraW-edor-ehT]](https://xdaforums.com/m/roirraw-edor-eht.2560614/) at [xda](https://xdaforums.com/) for their excellent guides [[guide](https://xdaforums.com/t/guide-november-6-2023-root-pixel-8-pro-unlock-bootloader-pass-safetynet-both-slots-bootable-more.4638510/#post-89128833/), [guide](https://xdaforums.com/t/guide-pixel-6-oriole-unlock-bootloader-update-root-pass-safetynet.4356233/) and [guide](https://xdaforums.com/t/november-6-2023-ud1a-231105-004-magisk-stable-v26-4-released-unlock-bootloader-root-pixel-8-pro-husky-safetynet.4633839/) and many more] on Pixel™ series phones (The guide concepts are generic and can be applied to any Pixel devices).
This program could not have been possible without their easy to follow guides.  
I strongly encourage all beginners to follow those guides rather than use this program, it is important to understand the basic steps involved before diving into one click tools or advanced tasks.
- Marcel Stör's [nodemcu-pyflasher](https://github.com/marcelstoer/nodemcu-pyflasher) source code which jump started my introduction to [wxPython](https://www.wxpython.org/) and eventually this program.
- [wxPython Team](https://wxpython.org/) for their cross-platform GUI toolkit for Python.
- [JackMcKew](https://github.com/JackMcKew) for pyinstaller Github Actions.
- Endless counts of [xda](https://xdaforums.com/) members and their posts that tirelessly answer questions and share tools. Too many to enumerate.
- Artwork / graphics / icons, designed and supplied by: [[ryder203]](https://www.t-ryder.de/), [[t-ryder]](https://xdaforums.com/m/t-ryder.3705546/) based on [material-design-icons](https://github.com/google/material-design-icons/blob/master/LICENSE)
- vm03's [payload_dumper](https://github.com/vm03/payload_dumper) source code to extract images from payload.bin files.
- [osm0sis](https://github.com/osm0sis) for the creative and pioneer approach to beta pif print extraction, [banned kernel list](https://xdaforums.com/t/module-play-integrity-fix-safetynet-fix.4607985/page-518#post-89308909) and endless other contributions that are too many to enumerate.
- [capntrips](https://github.com/capntrips) for code / tools and mentoring provided to create features like `Cancel OTA Update`.
- [Vagelis1608](https://github.com/Vagelis1608) for building [canary / beta factory image catalog](https://github.com/Vagelis1608/get_the_canary_miner/blob/stable/catalog.json) and graciously sharing.
- [capntrips](https://github.com/capntrips) - Streaming utilities to locate and extract files from large images, improving image-processing throughput by approximately 20×.
- [go-erofs](https://github.com/erofs/go-erofs) and [capntrips](https://github.com/capntrips) - Used by `erofs-builder` to build the EROFS extractor; see `erofs-builder/` for the builder source and follow the upstream projects' licenses.
- [PixelPlucker](https://github.com/capntrips/PixelPlucker) by [capntrips](https://github.com/capntrips) - Used to surgically extract partitions and files out of remote Pixel factory images without downloading the entire archive.

## Troubleshooting

If you need support or assistance, please first [search Github issues](https://github.com/badabing2005/PixelFlasher/issues?q=) and [XDA Forums](https://xdaforums.com/search/) to see if it is already reported / resolved, if not, please **generate and provide a support file** from within PixelFlasher.
You can hit that big Support button on the main screen, or select it from the Help menu.
The generated support.zip file is encrypted and optionally sanitized (redacted) to keep your sensitive information (username device id ...) private.

- If your anti-virus program is telling you that PixelFlasher is a malware, or you are concerned in any way, please check [this post](https://xdaforums.com/t/pixelflasher-a-gui-tool-for-flashing-updating-rooting-managing-pixel-phones.4415453/post-89090938) about false positives.

## Disclaimer

```text
********************************************************************************
PLEASE DO YOUR PART AND READ / SEARCH / RESEARCH BEFORE USING THIS PROGRAM
AND/OR ATTEMPTING ANY MODIFICATIONS ON YOUR DEVICE.
THIS PROGRAM ASSUMES THAT YOU ALREADY KNOW HOW TO AND HAVE ALREADY UNLOCKED
YOUR BOOTLOADER, ALREADY ROOTED YOUR DEVICE, AND KNOW HOW TO USE ANDROID SDK
PLATFORM-TOOLS, ETC.
THIS TOOL IS SIMPLY MY QUICK WAY OF UPDATING THE FIRMWARE WHILE ROOTED WITH
MAGISK, WITHOUT LOSING DATA / REQUIRING A WIPE.

MODIFYING YOUR DEVICE COMES WITH INHERENT RISKS, AND IT'S NOT MY RESPONSIBILITY
IF YOU LOSE YOUR DATA OR BRICK YOUR DEVICE. THE TOOL I SHARE HAVE WORKED FOR ME,
BUT THAT DOESN'T MEAN THAT YOU MAY NOT RUN INTO PROBLEMS. **BACKUP YOUR DATA.**
********************************************************************************
```
