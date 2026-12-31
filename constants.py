#!/usr/bin/env python

# This file is part of PixelFlasher https://github.com/badabing2005/PixelFlasher
#
# Copyright (C) 2026 Badabing2005
# SPDX-FileCopyrightText: 2025 Badabing2005
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# This program is free software: you can redistribute it and/or modify it under
# the terms of the GNU Affero General Public License as published by the Free
# Software Foundation, either version 3 of the License, or (at your option) any
# later version.
#
# This program is distributed in the hope that it will be useful, but WITHOUT
# ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
# FITNESS FOR A PARTICULAR PURPOSE. See the GNU Affero General Public License
# for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program. If not, see <https://www.gnu.org/licenses/>.
#
# Also add information on how to contact you by electronic and paper mail.
#
# If your software can interact with users remotely through a computer network,
# you should also make sure that it provides a way for users to get its source.
# For example, if your program is a web application, its interface could
# display a "Source" link that leads users to an archive of the code. There are
# many ways you could offer source, and different solutions will be better for
# different programs; see section 13 for the specific requirements.
#
# You should also get your employer (if you work as a programmer) or school, if
# any, to sign a "copyright disclaimer" for the program, if necessary. For more
# information on this, and how to apply and follow the GNU AGPL, see
# <https://www.gnu.org/licenses/>.

APPNAME = 'PixelFlasher'
CONFIG_FILE_NAME = 'PixelFlasher.json'
VERSION = '12.5.0.0'
SDKVERSION = '33.0.3'
MAIN_WIDTH = 1100
MAIN_HEIGHT = 820
MAGISK_WIDTH = 1050
MAGISK_HEIGHT = 760
PIF_WIDTH = 1050
PIF_HEIGHT = 760
POS_X = 40
POS_Y = 40

KNOWN_BAD_MAGISKS = ['7dbfba76:25207', 'e5641d5b:25208', '2717feac:25209', '981ccabb:25210', '69529ac5:25211', 'e2545e57:26001', '26.0:26000', 'a8c4a33e:26103']
PIF_UPDATE_URL = 'https://raw.githubusercontent.com/chiteroman/PlayIntegrityFix/main/update.json'
OSM0SIS_PIF_UPDATE_URL = 'https://raw.githubusercontent.com/osm0sis/PlayIntegrityFork/main/update.json'
TRICKYSTORE_UPDATE_URL = 'https://raw.githubusercontent.com/5ec1cff/TrickyStore/main/update.json' # non-existent, just a placeholder
TARGETEDFIX_UPDATE_URL = 'https://raw.githubusercontent.com/VisionR1/TargetedFix/main/update.json'
PIF_JSON_PATH = '/data/adb/pif.json'
TRICKY_STORE_KEYBOX_PATH = '/data/adb/tricky_store/keybox.xml'
TEESIM_DIR = '/data/adb/teesim'
TEESIM_CONFIG_PATH = '/data/adb/teesim/config.json'
TEESIM_KEYBOX_PATH = '/data/adb/teesim/keybox.xml'
TRICKY_STORE_MODULE_IDS = ('tricky_store', 'trickystore', 'teesimulator-rs', 'teesimulator_rs')
TEESIM_MODULE_IDS = ('teesim', 'teesimulator')
XIAOMI_URL = "https://sourceforge.net/projects/xiaomi-eu-multilang-miui-roms/rss?path=/xiaomi.eu/Xiaomi.eu-app"
FREEMANURL = "https://codeload.github.com/TheFreeman193/PIFS/zip/refs/heads/main"
SCRCPYURL = "https://github.com/Genymobile/scrcpy/releases/latest"
ZYGISK_NEXT_UPDATE_URL = 'https://api.nullptr.icu/android/zygisk-next/static/update.json'
REZYGISK_UPDATE_URL = 'https://raw.githubusercontent.com/ThePedroo/RemoteFiles/refs/heads/main/ReZygisk/update.json'
NEOZYGISK_UPDATE_URL = 'https://raw.githubusercontent.com/JingMatrix/NeoZygisk/master/module/zygisk.json'
ANDROID_CANARY_VERSION = 'CANARY_r03'
TARGETEDFIX_CONFIG_PATH = '/data/adb/modules/targetedfix/config'
HMA_OSS_MODULE_PATH = '/data/adb/modules/hma_oss_zygisk'
HMA_OSS_DATA_GLOB = '/data/misc/hide_my_applist_*'
HMA_OSS_WORK_MODES = {
    1: '✅ System service loaded',
    2: '⚠️ Sick mode - Disabled hooks',
    3: '⏳ Loading',
    4: '❌ System service crashed',
}

# https://xdaforums.com/t/module-play-integrity-fix-safetynet-fix.4607985/page-518#post-89308909
BANNED_KERNELS = [
    '-AICP',
    '-arter97',
    '-blu_spark',
    '-CAF',
    '-cm-',
    '-crDroid',
    '-crdroid',
    '-CyanogenMod',
    '-Deathly',
    '-EAS-',
    '-eas-',
    '-ElementalX',
    '-Elite',
    '-franco',
    '-hadesKernel',
    '-Lineage-',
    '-lineage-',
    '-LineageOS',
    '-lineageos',
    '-mokee'
    '-MoRoKernel',
    '-Noble',
    '-Optimus',
    '-SlimRoms',
    '-Sultan',
    '-sultan'
]

SHADOW_BANNED_ISSUERS = [
    'DUMMY_PLACEHOLDER_FOR_FUTURE_USE'
]

# Language names for the language selection menu
LANGUAGE_NAMES = {
    'en': 'English',
    'ar': 'العربية (Arabic)',
    'cs': 'Čeština (Czech)',
    'da': 'Dansk (Danish)',
    'de': 'Deutsch (German)',
    'el': 'Ελληνικά (Greek)',
    'es': 'Español (Spanish)',
    'fr': 'Français (French)',
    'he': 'עברית (Hebrew)',
    'hu': 'Magyar (Hungarian)',
    'it': 'Italiano (Italian)',
    'ja': '日本語 (Japanese)',
    'ko': '한국어 (Korean)',
    'nl': 'Nederlands (Dutch)',
    'pl': 'Polski (Polish)',
    'pt': 'Português (Portuguese)',
    'pt_BR': 'Português do Brasil (Brazilian Portuguese)',
    'ro': 'Română (Romanian)',
    'ru': 'Русский (Russian)',
    'sv': 'Svenska (Swedish)',
    'uk': 'Українська (Ukrainian)',
    'vi': 'Tiếng Việt (Vietnamese)',
    'zh_CN': '简体中文 (Simplified Chinese)',
    'zh_TW': '繁體中文 (Traditional Chinese)'
}

# Minimum safe bootloader version to avoid ARB issues.
MIN_SAFE_BOOTLOADER_VERSIONS = {
    "bluejay": "15.3-13239612",
    "oriole": "15.3-13239612",
    "raven": "15.3-13239612",
    "akita": "15.3-13266201",
    "shiba": "15.3-13272266",
    "husky": "15.3-13272266",
    "frankel": "17.1-15016913",
    "blazer": "17.1-15016913",
    "mustang": "17.1-15016913",
    "rango": "17.1-15016913"
}

