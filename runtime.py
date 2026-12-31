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

import apk
import binascii
import codecs
import contextlib
import chardet
import fnmatch
import hashlib
import html
import io
import ipaddress
import json
import json5
import logging
import math
import ntpath
import os
import platform
import posixpath
import queue
import re
import shlex
import shutil
import signal
import sqlite3 as sl
import subprocess
import sys
import random
import tarfile
import tempfile
import concurrent.futures
import threading
import time
import traceback
import zipfile
import psutil
import xml.etree.ElementTree as ET
import urllib3
import warnings
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from os import path
from urllib.parse import urlparse, quote
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup
from cryptography import x509
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa, ec
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.backends import default_backend
from cryptography.x509 import KeyUsage
from cryptography.x509.oid import ExtensionOID
from i18n import _, set_language
import lz4.frame
import requests
import wx
from typing import Any, Literal, TYPE_CHECKING, Optional, cast, overload
if TYPE_CHECKING:
    from config import Config
from packaging.version import parse
from platformdirs import user_data_dir

from constants import *
from ksu_asset_selector import show_ksu_asset_selector
import cProfile, pstats, io
import avbtool
import struct

app_language = 'en'  # Default language is English
_verbose = False
_adb = None
_fastboot = None
_adb_sha256 = None
_fastboot_sha256 = None
_phones = []
_device_list = []
_phone_id = None
# _advanced_options = False
# _update_check = True
_firmware_model = None
_firmware_id = None
_custom_rom_id = None
_logfile = None
_pumlfile = None
_sdk_version = None
_image_mode = None
_image_path = None
_custom_rom_file = None
_message_box_title = None
_message_box_message = None
# _version = None
_db = None
_boot = None
_system_code_page = None
# _codepage_setting = False
# _codepage_value = ''
_rooting_app_packages = {}
# _file_explorer = ''
_linux_shell = ''
_macos_terminal = ''
MACOS_TERMINAL_PRESETS = [
    "Terminal",
    "iTerm2",
    "Ghostty",
    "Kitty",
    "Alacritty",
    "WezTerm",
    "Warp",
]
_patched_with = ''
# _customize_font = False
# _pf_font_face = ''
# _pf_font_size = 12
_app_labels = {}
_xiaomi_list = {}
_favorite_pifs = {}
_a_only = False
# _offer_patch_methods = False
# _use_busybox_shell = False
_firmware_hash_valid = False
_firmware_has_init_boot = False
_rom_has_init_boot = False
_dlg_checkbox_values = None
# _recovery_patch = False
_config_path = ''
_android_versions = {}
_android_devices = {}
_env_variables: dict | None = None
_is_ota = False
_sdk_is_ok = False
_low_memory = False
_config: Any = {}
_config_file_path = ''
_unlocked_devices = []
_window_shown = False
_console_widget = None
_puml_enabled = True
_rooting_app_apks = None
_selected_boot_partition = None
_async_console_lock = threading.RLock()
_operation_busy = False
_selection_generation = 0
_deferred_console_queue = []
_busy_state_listeners = []

ROOTING_APP_PACKAGE_FALLBACKS = {
    'sukisu': ('com.sukisu.nova', 'com.sukisu.ultra'),
    'bakasu': ('com.resukisu.resukisu', 'org.bakasu.bakasu'),
}
KSU_SU_MARKERS = ('kernelsu', 'ksu-next', 'sukisu', 'wild_ksu', 'wildksu', 'bakasu')
RKP_PROVISIONING_INFO_OID = "1.3.6.1.4.1.11129.2.1.30"
MAGISK_SPECIAL_CHANNELS = [
    "Magisk special 31100",
    "Magisk special 30600",
    "Magisk special 27001",
    "Magisk special 26401",
    "Magisk special 25203",
]

MAGISK_SPECIAL_KNOWN_VERSIONS = {
    ("f9e82c9e", "25203"),
    ("76aef836", "26401"),
    ("79fd3e40", "27001"),
    ("0d63870f", "30600"),
    ("81c9719", "31100"),
    ("81c9719b", "31100"),
}


# ============================================================================
#                      Flashstation API Beta Helpers
# ============================================================================
FLASHSTATION_DEFAULT_PIXEL_DEVICES = [
    ('bluejay', 'Pixel 6a'),
    ('panther', 'Pixel 7'),
    ('cheetah', 'Pixel 7 Pro'),
    ('lynx', 'Pixel 7a'),
    ('felix', 'Pixel Fold'),
    ('tangorpro', 'Pixel Tablet'),
    ('shiba', 'Pixel 8'),
    ('husky', 'Pixel 8 Pro'),
    ('akita', 'Pixel 8a'),
    ('tokay', 'Pixel 9'),
    ('caiman', 'Pixel 9 Pro'),
    ('komodo', 'Pixel 9 Pro XL'),
    ('comet', 'Pixel 9 Pro Fold'),
    ('tegu', 'Pixel 9a'),
    ('frankel', 'Pixel 10'),
    ('blazer', 'Pixel 10 Pro'),
    ('mustang', 'Pixel 10 Pro XL'),
    ('rango', 'Pixel 10 Pro Fold'),
    ('stallion', 'Pixel 10a'),
    ('cubs', 'Pixel 11'),
    ('grizzly', 'Pixel 11 Pro'),
    ('kodiak', 'Pixel 11 Pro XL'),
    ('yogi', 'Pixel 11 Pro Fold'),
]

_FLASHSTATION_PAGE_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
}

_FLASHSTATION_API_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 6.0; Nexus 5 Build/MRA58N) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Mobile Safari/537.36",
    "Accept": "application/json",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://flash.android.com",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
}


# ============================================================================
#                               Class Boot
# ============================================================================
class Boot():
    def __init__(self):
        self.boot_id: int | None = None
        self.boot_hash: str | None = None
        self.boot_path: str | None = None
        self.is_patched: int | None = None
        self.patch_method: str | None = None
        self.magisk_version: str | None = None
        self.hardware: str | None = None
        self.boot_epoch: float | None = None
        self.package_id: int | None = None
        self.package_boot_hash: str | None = None
        self.package_type: str | None = None
        self.package_sig: str | None = None
        self.package_path: str | None = None
        self.package_epoch: float | None = None
        self.is_odin: int | None = None
        self.is_stock_boot: int | None = None
        self.is_init_boot: int | None = None
        self.patch_source_sha1: str | None = None
        self.spl: str | None = None
        self.fingerprint: str | None = None


# ============================================================================
#                               Class BetaData
# ============================================================================
class BetaData:
    def __init__(self, release_date, build, emulator_support, security_patch_level, google_play_services, beta_expiry_date, incremental, security_patch, devices):
        self.release_date = release_date
        self.build = build
        self.emulator_support = emulator_support
        self.security_patch_level = security_patch_level
        self.google_play_services = google_play_services
        self.beta_expiry_date = beta_expiry_date
        self.incremental = incremental
        self.security_patch = security_patch
        self.devices = devices
        self.model_list: list | None = None
        self.product_list: list | None = None
        self.release_href: str | None = None
        self.flashstation_api_key: str | None = None
        self.flashstation_preview_id: str | None = None
        self.flashstation_track: str | None = None
        self.flashstation_version_name: str | None = None
        self.flashstation_major_version: int = 0
        self.flashstation_qpr_version: int = 0
        self.flashstation_candidates: list[tuple[str, str]] | None = None
        self.flashstation_devices_populated: bool = False


# ============================================================================
#                               Class Coords
# ============================================================================
class Coords:
    def __init__(self):
        self.file_path = get_coords_file_path()
        self.data = self.load_data()

    def load_data(self):
        with contextlib.suppress(Exception):
            if path.exists(self.file_path):
                with open(self.file_path, "r", encoding='ISO-8859-1', errors="replace") as file:
                    return json.load(file)
        return {}

    def save_data(self):
        with open(self.file_path, 'w', encoding='ISO-8859-1', errors="replace", newline='\n') as file:
            json.dump(self.data, file, indent=4)

    def query_entry(self, device, package):
        if device in self.data and package in self.data[device]:
            return self.data[device][package]
        return None

    def query_nested_entry(self, device, package, nested_key):
        if device in self.data and package in self.data[device] and nested_key in self.data[device][package]:
            return self.data[device][package][nested_key]
        return None

    def update_entry(self, device, package, coordinates):
        if device not in self.data:
            self.data[device] = {}
        self.data[device][package] = coordinates
        self.save_data()

    def update_nested_entry(self, device, package, nested_key, nested_value):
        if device not in self.data:
            self.data[device] = {}
        if package not in self.data[device]:
            self.data[device][package] = {}
        self.data[device][package][nested_key] = nested_value
        self.save_data()


# ============================================================================
#                               Class ModuleUpdate
# ============================================================================
class ModuleUpdate():
    def __init__(self, url):
        self.url = url
        self.version: str | None = None
        self.versionCode: str | int | None = None
        self.zipUrl: str | None = None
        self.changelog: str | None = None


# ============================================================================
#                               Class MagiskApk
# ============================================================================
class MagiskApk():
    def __init__(self, type):
        self.type = type
        self.note_link = None
        self.version: str | None = None
        self.versionCode: str | None = None
        self.link: str | None = None
        self.package: str | None = None
        self.release_notes: str | None = None


# ============================================================================
#                               Class DownloadState
# ============================================================================
class DownloadState:
    def __init__(self):
        self.stop_event = threading.Event()
        self.downloaded_bytes = 0
        self.file_size = 0
        self.download_complete = False
        self.download_error = False
        self.fingerprint: Optional[str] = None
        self.security_patch: Optional[str] = None


# ============================================================================
#                               Function _is_posix_subpath
# ============================================================================
def _is_posix_subpath(path: str, base_dir: str) -> bool:
    """Return True if POSIX `path` equals `base_dir` or is nested inside it."""
    if not path or not base_dir:
        return False
    norm_base = posixpath.normpath(base_dir)
    if norm_base in ('', '/', '.'):
        return False
    norm_path = posixpath.normpath(path)
    return norm_path == norm_base or norm_path.startswith(norm_base + '/')


# ============================================================================
#                               Function sanitize_subprocess_env
# ============================================================================
def sanitize_subprocess_env(env=None, *, platform=None, frozen=None, meipass=None) -> dict:
    """
    Return a copy of `env` safe for spawning external child processes.

    On frozen Linux builds (PyInstaller / AppImage), PyInstaller prepends its
    `_MEIPASS` extraction directory to `LD_LIBRARY_PATH` and saves the original
    value in `LD_LIBRARY_PATH_ORIG`. Restoring `LD_LIBRARY_PATH_ORIG` and
    stripping `_MEIPASS` / `APPDIR` prevents bundled shared libraries (e.g.,
    `libreadline`, `libtinfo`, `libgdk`) from shadowing host libraries in
    `/bin/sh`, `adb`, `fastboot`, `xdg-open`, and terminal emulators.
    """
    clean_env = dict(os.environ if env is None else env)
    target_platform = sys.platform if platform is None else platform
    is_frozen = getattr(sys, 'frozen', False) if frozen is None else frozen

    if not (target_platform.startswith('linux') and is_frozen):
        return clean_env

    bundle_dir = getattr(sys, '_MEIPASS', None) if meipass is None else meipass
    strip_dirs = [d for d in (bundle_dir, clean_env.get('APPDIR')) if d]

    if 'LD_LIBRARY_PATH_ORIG' in clean_env:
        raw_ld = clean_env.pop('LD_LIBRARY_PATH_ORIG')
    else:
        raw_ld = clean_env.get('LD_LIBRARY_PATH', '')

    filtered_paths = [
        entry for entry in raw_ld.split(':')
        if entry and not any(_is_posix_subpath(entry, d) for d in strip_dirs)
    ]
    if filtered_paths:
        clean_env['LD_LIBRARY_PATH'] = ':'.join(filtered_paths)
    else:
        clean_env.pop('LD_LIBRARY_PATH', None)

    return clean_env


# ============================================================================
#                               Function get_app_language
# ============================================================================
def get_app_language() -> str:
    global _app_language
    return _app_language


# ============================================================================
#                               Function set_app_language
# ============================================================================
def set_app_language(value) -> None:
    global _app_language
    _app_language = value
    # Update the actual translation system
    set_language(value)

# ============================================================================
#                               Function get_config
# ============================================================================
def get_config() -> 'Config':
    global _config
    return _config


# ============================================================================
#                               Function set_config
# ============================================================================
def set_config(value) -> None:
    global _config
    _config = value


# ============================================================================
#                               Function get_window_shown
# ============================================================================
def get_window_shown() -> bool:
    global _window_shown
    return _window_shown


# ============================================================================
#                               Function set_window_shown
# ============================================================================
def set_window_shown(value) -> None:
    global _window_shown
    _window_shown = value


# ============================================================================
#                               Function check_for_unlocked
# ============================================================================
def check_for_unlocked(item):
    global _unlocked_devices
    if item in _unlocked_devices:
        return True
    else:
        return False


# ============================================================================
#                               Function add_unlocked_device
# ============================================================================
def add_unlocked_device(item):
    global _unlocked_devices
    if item not in _unlocked_devices:
        _unlocked_devices.append(item)


# ============================================================================
#                               Function remove_unlocked_device
# ============================================================================
def remove_unlocked_device(item):
    global _unlocked_devices
    if item in _unlocked_devices:
        _unlocked_devices.remove(item)


# ============================================================================
#                               Function get_unlocked_device
# ============================================================================
def get_unlocked_device() -> list:
    global _unlocked_devices
    return _unlocked_devices


# ============================================================================
#                               Function set_console_widget
# ============================================================================
def set_console_widget(widget) -> None:
    global _console_widget
    _console_widget = widget


def _is_main_thread() -> bool:
    return threading.current_thread() is threading.main_thread()


# ============================================================================
#                Function update_stc_horizontal_scrollbar
# ============================================================================
def update_stc_horizontal_scrollbar(stc_ctrl) -> None:
    """Show a wx.stc.StyledTextCtrl horizontal scrollbar only when the longest line
    exceeds the visible width, accounting for margins and vertical scrollbar width."""
    if not stc_ctrl:
        return
    try:
        import wx.stc as stc
        text = stc_ctrl.GetText()
        if not text:
            stc_ctrl.SetScrollWidth(1)
            stc_ctrl.SetUseHorizontalScrollBar(False)
            stc_ctrl.SetXOffset(0)
            return

        tab_spaces = ' ' * max(1, stc_ctrl.GetTabWidth())
        max_line_w = 0
        for line in text.splitlines():
            if line:
                w = stc_ctrl.TextWidth(stc.STC_STYLE_DEFAULT, line.replace('\t', tab_spaces))
                if w > max_line_w:
                    max_line_w = w

        # Sum all Scintilla margins (e.g. line numbers) plus internal left/right text padding
        margins_w = sum(stc_ctrl.GetMarginWidth(i) for i in range(5))
        margins_w += stc_ctrl.GetMarginLeft() + stc_ctrl.GetMarginRight()

        client_w = stc_ctrl.GetClientSize().GetWidth()
        total_w = stc_ctrl.GetSize().GetWidth()
        lines_on_screen = stc_ctrl.LinesOnScreen()
        needs_vscroll = lines_on_screen > 0 and stc_ctrl.GetLineCount() > lines_on_screen
        vscroll_w = wx.SystemSettings.GetMetric(wx.SYS_VSCROLL_X) if needs_vscroll else 0
        if vscroll_w < 0:
            vscroll_w = 0

        # If client_w hasn't already subtracted the vertical scrollbar width, subtract it explicitly
        if needs_vscroll and (total_w - client_w) < vscroll_w:
            available_w = client_w - vscroll_w - margins_w
        else:
            available_w = client_w - margins_w

        needed_w = max_line_w + 16
        if available_w > 0 and needed_w > available_w:
            stc_ctrl.SetScrollWidth(needed_w)
            stc_ctrl.SetUseHorizontalScrollBar(True)
        else:
            stc_ctrl.SetScrollWidth(1)
            stc_ctrl.SetUseHorizontalScrollBar(False)
            stc_ctrl.SetXOffset(0)
    except Exception:
        pass


# ============================================================================
#                               Function flush_output
# ============================================================================
def flush_output():
    global _console_widget
    is_main = _is_main_thread()
    if get_window_shown() and is_main:
        wx.YieldIfNeeded()
    if _console_widget:
        with contextlib.suppress(Exception):
            sys.stdout.flush()
        def _safe_update(widget):
            try:
                if widget:
                    widget.Update()
            except Exception:
                # Widget may have been destroyed; ignore update errors
                pass

        with contextlib.suppress(Exception):
            wx.CallAfter(_safe_update, _console_widget)
        if get_window_shown() and is_main:
            wx.YieldIfNeeded()


# ============================================================================
#                  Function is_operation_busy
# ============================================================================
def is_operation_busy() -> bool:
    with _async_console_lock:
        return _operation_busy


# ============================================================================
#                  Function register_busy_state_listener
# ============================================================================
def register_busy_state_listener(listener) -> None:
    with _async_console_lock:
        if listener not in _busy_state_listeners:
            _busy_state_listeners.append(listener)


# ============================================================================
#                  Function unregister_busy_state_listener
# ============================================================================
def unregister_busy_state_listener(listener) -> None:
    with _async_console_lock:
        with contextlib.suppress(ValueError):
            _busy_state_listeners.remove(listener)


# ============================================================================
#                  Function set_operation_busy
# ============================================================================
def set_operation_busy(busy: bool) -> None:
    global _operation_busy
    should_flush = False
    listeners = []
    changed = False
    with _async_console_lock:
        was_busy = _operation_busy
        _operation_busy = bool(busy)
        changed = (was_busy != _operation_busy)
        if changed:
            listeners = list(_busy_state_listeners)
        if was_busy and not _operation_busy and _deferred_console_queue:
            should_flush = True
        elif not _operation_busy and _deferred_console_queue:
            should_flush = True
    if should_flush:
        _schedule_deferred_console_flush()
    if changed:
        for listener in listeners:
            with contextlib.suppress(Exception):
                listener(_operation_busy)


# ============================================================================
#                  Function next_selection_generation
# ============================================================================
def next_selection_generation() -> int:
    global _selection_generation
    with _async_console_lock:
        _selection_generation += 1
        current_gen = _selection_generation
        # Drop any queued messages tied to an older device selection
        if _deferred_console_queue:
            _deferred_console_queue[:] = [
                entry for entry in _deferred_console_queue
                if entry.get('generation') is None or entry.get('generation') == current_gen
            ]
        return current_gen


# ============================================================================
#                  Function get_selection_generation
# ============================================================================
def get_selection_generation() -> int:
    with _async_console_lock:
        return _selection_generation


# ============================================================================
#                  Function _schedule_deferred_console_flush
# ============================================================================
def _schedule_deferred_console_flush() -> None:
    try:
        app = wx.App.Get()
    except Exception:
        app = None
    if app is None:
        flush_deferred_console_output()
        return
    try:
        if _is_main_thread():
            flush_deferred_console_output()
        else:
            wx.CallAfter(flush_deferred_console_output)
    except Exception:
        flush_deferred_console_output()


# ============================================================================
#                  Function emit_or_defer_console
# ============================================================================
def emit_or_defer_console(message: str, puml_note: str | None = None, device_id: str | None = None, generation: int | None = None, callback=None) -> bool:
    """Queue console output from a background task and emit it only when no operation is active.

    If `generation` is provided and no longer matches the current selection generation,
    the output is silently discarded so stale background tasks never pollute a newer selection.
    """
    should_flush = False
    with _async_console_lock:
        if generation is not None and generation != _selection_generation:
            return False
        _deferred_console_queue.append({
            'message': message,
            'puml_note': puml_note,
            'device_id': device_id,
            'generation': generation,
            'callback': callback,
        })
        if not _operation_busy:
            should_flush = True
    if should_flush:
        _schedule_deferred_console_flush()
    return True


# ============================================================================
#                  Function flush_deferred_console_output
# ============================================================================
def flush_deferred_console_output() -> int:
    """Flush queued async console output on the main thread when no operation is busy."""
    try:
        app = wx.App.Get()
    except Exception:
        app = None
    if app is not None:
        try:
            if not _is_main_thread():
                wx.CallAfter(flush_deferred_console_output)
                return 0
        except Exception:
            pass

    entries_to_emit = []
    with _async_console_lock:
        if _operation_busy or not _deferred_console_queue:
            return 0
        current_gen = _selection_generation
        current_phone_id = get_phone_id()
        for entry in _deferred_console_queue:
            gen = entry.get('generation')
            if gen is not None and gen != current_gen:
                continue
            dev_id = entry.get('device_id')
            if dev_id is not None and current_phone_id is not None and dev_id != current_phone_id:
                continue
            entries_to_emit.append(entry)
        _deferred_console_queue.clear()

    emitted = 0
    for entry in entries_to_emit:
        msg = entry.get('message')
        if msg:
            print(msg)
        puml_note = entry.get('puml_note')
        if puml_note:
            with contextlib.suppress(Exception):
                puml(puml_note)
        cb = entry.get('callback')
        if callable(cb):
            with contextlib.suppress(Exception):
                cb()
        emitted += 1
    if emitted:
        flush_output()
    return emitted


# ============================================================================
#                               Function get_boot
# ============================================================================
def get_boot() -> Boot | None:
    global _boot
    return _boot


# ============================================================================
#                               Function set_boot
# ============================================================================
def set_boot(value) -> None:
    global _boot
    _boot = value


# ============================================================================
#                               Function get_labels
# ============================================================================
def get_labels() -> dict:
    global _app_labels
    return _app_labels


# ============================================================================
#                               Function set_labels
# ============================================================================
def set_labels(value) -> None:
    global _app_labels
    _app_labels = value


# ============================================================================
#                               Function get_xiaomi
# ============================================================================
def get_xiaomi() -> dict:
    global _xiaomi_list
    return _xiaomi_list


# ============================================================================
#                               Function set_xiaomi
# ============================================================================
def set_xiaomi(value) -> None:
    global _xiaomi_list
    _xiaomi_list = value


# ============================================================================
#                               Function get_favorite_pifs
# ============================================================================
def get_favorite_pifs() -> dict:
    global _favorite_pifs
    return _favorite_pifs


# ============================================================================
#                               Function set_favorite_pifs
# ============================================================================
def set_favorite_pifs(value) -> None:
    global _favorite_pifs
    _favorite_pifs = value


# ============================================================================
#                               Function get_low_memory
# ============================================================================
def get_low_memory() -> bool:
    global _low_memory
    return _low_memory


# ============================================================================
#                               Function set_low_memory
# ============================================================================
def set_low_memory(value) -> None:
    global _low_memory
    _low_memory = value


# ============================================================================
#                               Function get_android_versions
# ============================================================================
def get_android_versions() -> dict:
    global _android_versions
    return _android_versions


# ============================================================================
#                               Function set_android_versions
# ============================================================================
def set_android_versions(value) -> None:
    global _android_versions
    _android_versions = value


# ============================================================================
#                               Function get_android_devices
# ============================================================================
def get_android_devices() -> dict:
    global _android_devices
    return _android_devices


# ============================================================================
#                               Function set_android_devices
# ============================================================================
def set_android_devices(value) -> None:
    global _android_devices
    _android_devices = value


# ============================================================================
#                               Function get_env_variables
# ============================================================================
def get_env_variables() -> dict:
    global _env_variables
    if _env_variables is None:
        _env_variables = sanitize_subprocess_env(os.environ)
    return _env_variables


# ============================================================================
#                               Function set_env_variables
# ============================================================================
def set_env_variables(value) -> None:
    global _env_variables
    _env_variables = sanitize_subprocess_env(value) if isinstance(value, dict) else value


# ============================================================================
#                               Function get_patched_with
# ============================================================================
def get_patched_with() -> str:
    global _patched_with
    return _patched_with


# ============================================================================
#                               Function set_patched_with
# ============================================================================
def set_patched_with(value) -> None:
    global _patched_with
    _patched_with = value


# ============================================================================
#                               Function get_db
# ============================================================================
def get_db() -> Any | None:
    global _db
    return _db


# ============================================================================
#                               Function set_db
# ============================================================================
def set_db(value) -> None:
    global _db
    _db = value


# ============================================================================
#                               Function get_boot_images_dir
# ============================================================================
def get_boot_images_dir() -> str:
    # boot_images did not change at version 5, so we can keep on using 4
    if parse(VERSION) < parse('4.0.0'):
        return 'boot_images'
    else:
        return 'boot_images4'


# ============================================================================
#                               Function get_factory_images_dir
# ============================================================================
def get_factory_images_dir() -> str:
    # factory_images only changed after version 5
    if parse(VERSION) < parse('9.0.0'):
        return 'factory_images'
    else:
        return 'factory_images9'


# ============================================================================
#                   Function load_bootloader_image_metadata
# ============================================================================
def load_bootloader_image_metadata(package_dir: str) -> dict:
    metadata_path = os.path.join(package_dir, 'bootloader_metadata.json')
    try:
        with open(metadata_path, 'r', encoding='utf-8') as metadata_file:
            metadata = json.load(metadata_file)
        if isinstance(metadata, dict) and isinstance(metadata.get('ar'), dict):
            return metadata
    except (OSError, json.JSONDecodeError):
        pass
    return {}


# ============================================================================
#                  Function save_bootloader_image_metadata
# ============================================================================
def save_bootloader_image_metadata(package_dir: str, metadata: dict) -> bool:
    if not metadata or not isinstance(metadata.get('ar'), dict):
        return False
    try:
        os.makedirs(package_dir, exist_ok=True)
        metadata_path = os.path.join(package_dir, 'bootloader_metadata.json')
        with open(metadata_path, 'w', encoding='utf-8') as metadata_file:
            json.dump(metadata, metadata_file, indent=2)
        return True
    except OSError:
        return False


# ============================================================================
#                               Function get_pf_db
# ============================================================================
def get_pf_db() -> str:
    # we have different db schemas for each of these versions
    if parse(VERSION) < parse('4.0.0'):
        return 'PixelFlasher.db'
    elif parse(VERSION) < parse('99.0.0'):
        return 'PixelFlasher4.db'
    else:
        return 'PixelFlasher99.db'


# ============================================================================
#                               Function get_verbose
# ============================================================================
def get_verbose() -> bool:
    global _verbose
    return _verbose


# ============================================================================
#                               Function set_verbose
# ============================================================================
def set_verbose(value) -> None:
    global _verbose
    _verbose = value


# ============================================================================
#                               Function get_a_only
# ============================================================================
def get_a_only() -> bool:
    global _a_only
    return _a_only


# ============================================================================
#                               Function set_a_only
# ============================================================================
def set_a_only(value) -> None:
    global _a_only
    _a_only = value


# ============================================================================
#                   Function get_selected_boot_partition
# ============================================================================
def get_selected_boot_partition() -> str | None:
    global _selected_boot_partition
    return _selected_boot_partition


# ============================================================================
#                   Function set_selected_boot_partition
# ============================================================================
def set_selected_boot_partition(value) -> None:
    global _selected_boot_partition
    _selected_boot_partition = value


# ============================================================================
#                               Function get_adb
# ============================================================================
def get_adb() -> str | None:
    global _adb
    return _adb


# ============================================================================
#                               Function set_adb
# ============================================================================
def set_adb(value) -> None:
    global _adb
    _adb = value


# ============================================================================
#                               Function get_puml_state
# ============================================================================
def get_puml_state() -> bool:
    global _puml_enabled
    return _puml_enabled


# ============================================================================
#                               Function set_puml_state
# ============================================================================
def set_puml_state(value) -> None:
    global _puml_enabled
    _puml_enabled = value


# ============================================================================
#                               Function get_fastboot
# ============================================================================
def get_fastboot() -> str | None:
    global _fastboot
    return _fastboot


# ============================================================================
#                               Function set_fastboot
# ============================================================================
def set_fastboot(value) -> None:
    global _fastboot
    _fastboot = value


# ============================================================================
#                               Function get_adb_sha256
# ============================================================================
def get_adb_sha256() -> str | None:
    global _adb_sha256
    return _adb_sha256


# ============================================================================
#                               Function set_adb_sha256
# ============================================================================
def set_adb_sha256(value) -> None:
    global _adb_sha256
    _adb_sha256 = value


# ============================================================================
#                               Function get_fastboot_sha256
# ============================================================================
def get_fastboot_sha256() -> str | None:
    global _fastboot_sha256
    return _fastboot_sha256


# ============================================================================
#                               Function set_fastboot_sha256
# ============================================================================
def set_fastboot_sha256(value) -> None:
    global _fastboot_sha256
    _fastboot_sha256 = value


# ============================================================================
#                               Function get_phones
# ============================================================================
def get_phones() -> list:
    global _phones
    return _phones


# ============================================================================
#                               Function set_phones
# ============================================================================
def set_phones(value) -> None:
    global _phones
    _phones = value


# ============================================================================
#                               Function get_device_list
# ============================================================================
def get_device_list() -> list:
    global _device_list
    return _device_list


# ============================================================================
#                               Function set_device_list
# ============================================================================
def set_device_list(value) -> None:
    global _device_list
    _device_list = value


# ============================================================================
#                               Function get_phone_id
# ============================================================================
def get_phone_id() -> str | None:
    global _phone_id
    return _phone_id


# ============================================================================
#                               Function set_phone_id
# ============================================================================
def set_phone_id(value) -> None:
    global _phone_id
    _phone_id = value


# ============================================================================
#                               Function get_phone
# ============================================================================
def get_phone(make_sure_connected=False) -> Any | None:
    devices = get_phones()
    phone_id = get_phone_id()
    if phone_id and devices:
        for phone in devices:
            if phone.id == phone_id:
                if make_sure_connected and not phone.is_connected(phone_id):
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Device: {phone_id} is not connected.")
                    return None
                return phone


# ============================================================================
#                      Function get_system_codepage
# ============================================================================
def get_system_codepage() -> int | None:
    global _system_code_page
    return _system_code_page


# ============================================================================
#                     Function set_system_codepage
# ============================================================================
def set_system_codepage(value) -> None:
    global _system_code_page
    _system_code_page = value


# ============================================================================
#                    Function get_rooting_app_package
# ============================================================================
def get_rooting_app_package(package_key) -> str:
    return _rooting_app_packages.get(package_key, '')


# ============================================================================
#               Function get_rooting_app_package_candidates
# ============================================================================
def get_rooting_app_package_candidates(package_key) -> list[str]:
    candidates = []
    configured = get_rooting_app_package(package_key)
    if configured:
        candidates.append(configured)
    for fallback_pkg in ROOTING_APP_PACKAGE_FALLBACKS.get(package_key, ()):
        if fallback_pkg and fallback_pkg not in candidates:
            candidates.append(fallback_pkg)
    return candidates


# ============================================================================
#                     Function set_rooting_app_packages
# ============================================================================
def set_rooting_app_packages(packages) -> None:
    global _rooting_app_packages, _rooting_app_apks
    _rooting_app_packages = dict(packages or {})
    _rooting_app_apks = None
    for phone in _phones or []:
        if hasattr(phone, '_sukisu_package'):
            phone._sukisu_package = None
        if hasattr(phone, '_bakasu_package'):
            phone._bakasu_package = None
        if hasattr(phone, '_rooting_app_packages_info'):
            phone._rooting_app_packages_info = None


# ============================================================================
#                     Function get_rooting_app_package_key
# ============================================================================
def get_rooting_app_package_key(channel):
    if channel.startswith('Magisk'):
        return 'magisk'
    base_channel = channel.removesuffix(' Spoofed').strip()
    return {
        'KernelSU': 'kernelsu',
        'KernelSU-Next': 'ksu_next',
        'SukiSU': 'sukisu',
        'Wild_KSU': 'wild_ksu',
        'BakaSU': 'bakasu',
        'APatch': 'apatch',
        'APatch Next': 'apatch_next'
    }.get(base_channel)


# ============================================================================
#                     Function is_ksu_su_version
# ============================================================================
def is_ksu_su_version(su_version) -> bool:
    if not su_version:
        return False
    su_lower = str(su_version).lower()
    return any(marker in su_lower for marker in KSU_SU_MARKERS)


# ============================================================================
#                               Function get_linux_shell
# ============================================================================
def get_linux_shell() -> str:
    global _linux_shell
    return _linux_shell


# ============================================================================
#                               Function set_linux_shell
# ============================================================================
def set_linux_shell(value) -> None:
    global _linux_shell
    _linux_shell = value


# ============================================================================
#                             Function get_macos_terminal
# ============================================================================
def get_macos_terminal() -> str:
    global _macos_terminal
    return _macos_terminal


# ============================================================================
#                             Function set_macos_terminal
# ============================================================================
def set_macos_terminal(value) -> None:
    global _macos_terminal
    _macos_terminal = (value or '').strip()


# ============================================================================
#                  Function _escape_applescript_string
# ============================================================================
def _escape_applescript_string(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


# ============================================================================
#                 Function _parse_macos_terminal_setting
# ============================================================================
def _parse_macos_terminal_setting(terminal_setting: Optional[str]) -> tuple[str, str, bool, bool]:
    """Classify a macOS terminal setting into (key, target, is_app_bundle, is_cli_binary)."""
    raw = (terminal_setting or "").strip()
    if not raw:
        return ("terminal", "Terminal", False, False)

    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in ("'", '"'):
        raw = raw[1:-1].strip()
    if not raw:
        return ("terminal", "Terminal", False, False)

    expanded = os.path.expanduser(raw)
    if expanded.lower().endswith(".app/"):
        expanded = expanded.rstrip("/")

    # If the user pointed inside a GUI-only .app bundle (e.g. iTerm.app/Contents/MacOS/iTerm2),
    # normalize back to the .app root so AppleScript / `open -a` launches it cleanly.
    lower_expanded = expanded.lower()
    marker = ".app/contents/macos/"
    if marker in lower_expanded:
        app_root = expanded[:lower_expanded.index(marker) + 4]
        app_key = os.path.basename(app_root).lower()[:-4]
        if app_key in ("terminal", "iterm", "iterm2", "warp"):
            expanded = app_root

    is_app_bundle = expanded.lower().endswith(".app")
    is_cli_binary = ("/" in expanded) and not is_app_bundle
    base_name = os.path.basename(expanded).lower()
    key = base_name[:-4] if base_name.endswith(".app") else base_name
    return (key, expanded, is_app_bundle, is_cli_binary)


# ============================================================================
#                  Function macos_terminal_uses_command_suffix
# ============================================================================
def macos_terminal_uses_command_suffix(terminal_setting: Optional[str]) -> bool:
    """Return True when the macOS terminal launches scripts via `open -a <app> <script>`."""
    raw = (terminal_setting or "").strip()
    if "{script}" in raw:
        return False
    key, _target, _is_app_bundle, is_cli_binary = _parse_macos_terminal_setting(raw)
    if key in ("terminal", "iterm", "iterm2", "ghostty", "kitty", "alacritty", "wezterm", "wezterm-gui"):
        return False
    if is_cli_binary:
        return False
    return True


# ============================================================================
#                 Function build_macos_terminal_script_command
# ============================================================================
def build_macos_terminal_script_command(terminal_setting: Optional[str], script_path: str) -> list[str]:
    """Build argv to execute a shell script in the configured macOS terminal."""
    raw = (terminal_setting or "").strip()
    if "{script}" in raw:
        tokens = shlex.split(raw)
        if not tokens:
            raise ValueError("Empty macOS terminal command template.")
        argv = [token.replace("{script}", script_path) for token in tokens]
        argv[0] = os.path.expanduser(argv[0])
        return argv

    key, target, is_app_bundle, is_cli_binary = _parse_macos_terminal_setting(raw)
    quoted_script = shlex.quote(script_path)

    if key == "terminal":
        app_target = target if is_app_bundle else "Terminal"
        return [
            "osascript",
            "-e",
            f'tell application "{_escape_applescript_string(app_target)}" to do script "{_escape_applescript_string(quoted_script)}"',
        ]

    if key in ("iterm", "iterm2"):
        if is_app_bundle:
            tell_target = f'tell application "{_escape_applescript_string(target)}"'
        else:
            tell_target = 'tell application id "com.googlecode.iterm2"'
        return [
            "osascript",
            "-e",
            tell_target,
            "-e",
            "activate",
            "-e",
            f'create window with default profile command "{_escape_applescript_string(quoted_script)}"',
            "-e",
            "end tell",
        ]

    if key == "ghostty":
        if is_cli_binary:
            return [target, "-e", script_path]
        app_target = target if is_app_bundle else "Ghostty"
        return ["open", "-na", app_target, "--args", "-e", script_path]

    if key == "kitty":
        if is_cli_binary:
            return [target, script_path]
        app_target = target if is_app_bundle else "kitty"
        return ["open", "-na", app_target, "--args", script_path]

    if key == "alacritty":
        if is_cli_binary:
            return [target, "-e", script_path]
        app_target = target if is_app_bundle else "Alacritty"
        return ["open", "-na", app_target, "--args", "-e", script_path]

    if key in ("wezterm", "wezterm-gui"):
        if is_cli_binary:
            return [target, "start", "--", script_path]
        app_target = target if is_app_bundle else "WezTerm"
        return ["open", "-na", app_target, "--args", "start", "--", script_path]

    if key == "warp":
        app_target = target if is_app_bundle else "Warp"
        return ["open", "-a", app_target, script_path]

    if is_cli_binary:
        return [target, "-e", script_path]

    return ["open", "-a", target, script_path]


# ============================================================================
#               Function build_macos_terminal_dir_command
# ============================================================================
def build_macos_terminal_dir_command(terminal_setting: Optional[str], dir_path: str) -> tuple[list[str], Optional[str]]:
    """Build (argv, cwd) to open a directory in the configured macOS terminal."""
    raw = (terminal_setting or "").strip()
    if "{dir}" in raw:
        tokens = shlex.split(raw)
        if not tokens:
            raise ValueError("Empty macOS terminal command template.")
        argv = [token.replace("{dir}", dir_path) for token in tokens]
        argv[0] = os.path.expanduser(argv[0])
        return (argv, None)

    key, target, is_app_bundle, is_cli_binary = _parse_macos_terminal_setting(raw)

    if key == "terminal":
        app_target = target if is_app_bundle else "Terminal"
        return (["open", "-a", app_target, dir_path], None)

    if key in ("iterm", "iterm2"):
        if is_app_bundle:
            return (["open", "-a", target, dir_path], None)
        return (["open", "-b", "com.googlecode.iterm2", dir_path], None)

    if key == "ghostty":
        if is_cli_binary:
            return ([target, f"--working-directory={dir_path}"], None)
        app_target = target if is_app_bundle else "Ghostty"
        return (["open", "-na", app_target, "--args", f"--working-directory={dir_path}"], None)

    if key == "kitty":
        if is_cli_binary:
            return ([target, "--directory", dir_path], None)
        app_target = target if is_app_bundle else "kitty"
        return (["open", "-na", app_target, "--args", "--directory", dir_path], None)

    if key == "alacritty":
        if is_cli_binary:
            return ([target, "--working-directory", dir_path], None)
        app_target = target if is_app_bundle else "Alacritty"
        return (["open", "-na", app_target, "--args", "--working-directory", dir_path], None)

    if key in ("wezterm", "wezterm-gui"):
        if is_cli_binary:
            return ([target, "start", "--cwd", dir_path], None)
        app_target = target if is_app_bundle else "WezTerm"
        return (["open", "-na", app_target, "--args", "start", "--cwd", dir_path], None)

    if key == "warp":
        app_target = target if is_app_bundle else "Warp"
        return (["open", "-a", app_target, dir_path], None)

    if is_cli_binary:
        return ([target], dir_path)

    return (["open", "-a", target, dir_path], None)


# ============================================================================
#                    Function _resolve_macos_terminal
# ============================================================================
def _resolve_macos_terminal(terminal: Optional[str] = None) -> str:
    if terminal is not None:
        return terminal
    configured = get_macos_terminal()
    if configured:
        return configured
    cfg = get_config()
    return getattr(cfg, "macos_terminal", "") if cfg else ""


# ============================================================================
#                    Function run_in_macos_terminal
# ============================================================================
def run_in_macos_terminal(
    cmd: str,
    detached: bool = True,
    shell_method: Optional[str] = None,
    env: Optional[dict] = None,
    directory: Optional[str] = None,
    terminal: Optional[str] = None,
):
    """Create a temporary launcher script and run `cmd` in the configured macOS terminal."""
    terminal_setting = _resolve_macos_terminal(terminal)
    proc_env = get_env_variables() if env is None else env
    suffix = ".command" if macos_terminal_uses_command_suffix(terminal_setting) else ".sh"

    script_file = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    try:
        lines = ["#!/bin/bash"]
        if directory:
            lines.append(f"cd {shlex.quote(directory)}")
        lines.append(cmd)
        lines.append(f"rm -f {shlex.quote(script_file.name)}")
        script_file_content = "\n".join(lines) + "\n"
        debug(script_file_content)
        script_file.write(script_file_content.encode("utf-8"))
        script_file.close()
        os.chmod(script_file.name, 0o755)
        argv = build_macos_terminal_script_command(terminal_setting, script_file.name)
    except Exception:
        with contextlib.suppress(Exception):
            script_file.close()
        with contextlib.suppress(Exception):
            os.unlink(script_file.name)
        raise

    cmd_str = shlex.join(argv)
    debug(cmd_str)
    if shell_method in (None, "run_shell4"):
        return subprocess.Popen(argv, start_new_session=detached, env=proc_env)
    if shell_method == "run_shell3":
        return run_shell3(cmd_str, detached=detached, env=proc_env)
    if shell_method == "run_shell2":
        return run_shell2(cmd_str, detached=detached)
    if shell_method == "run_shell":
        return run_shell(cmd_str)
    return globals()[shell_method](cmd_str, detached=detached, env=proc_env)


# ============================================================================
#                       Function open_macos_terminal
# ============================================================================
def open_macos_terminal(dir_path: str, terminal: Optional[str] = None, env: Optional[dict] = None):
    """Open `dir_path` in the configured macOS terminal."""
    terminal_setting = _resolve_macos_terminal(terminal)
    proc_env = get_env_variables() if env is None else env

    if "{script}" in terminal_setting and "{dir}" not in terminal_setting:
        return run_in_macos_terminal(
            f'cd {shlex.quote(dir_path)} && exec "${{SHELL:-/bin/zsh}}" -l',
            detached=True,
            env=proc_env,
            terminal=terminal_setting,
        )

    argv, cwd = build_macos_terminal_dir_command(terminal_setting, dir_path)
    debug(shlex.join(argv))
    return subprocess.Popen(argv, cwd=cwd, env=proc_env)


# ============================================================================
#                               Function get_is_ota
# ============================================================================
def get_ota() -> bool:
    global _is_ota
    return _is_ota


# ============================================================================
#                               Function set_ota
# ============================================================================
def set_ota(self, value) -> None:
    global _is_ota
    _is_ota = value
    self.config.firmware_is_ota = value
    if value:
        self.enable_disable_radio_button('OTA', True, selected=True, just_select=True)
        self.config.flash_mode = 'OTA'
        if hasattr(self, '_update_custom_flash_options'):
            self._update_custom_flash_options()
    elif self.config.flash_mode == 'OTA':
        self.config.flash_mode = 'dryRun'
        self.enable_disable_radio_button('dryRun', True, selected=True, just_select=True)
        if hasattr(self, '_update_custom_flash_options'):
            self._update_custom_flash_options()


# ============================================================================
#                               Function get_sdk_state
# ============================================================================
def get_sdk_state() -> bool:
    global _sdk_is_ok
    return _sdk_is_ok


# ============================================================================
#                               Function set_sdk_state
# ============================================================================
def set_sdk_state(value) -> None:
    global _sdk_is_ok
    _sdk_is_ok = value


# ============================================================================
#                               Function get_firmware_hash_validity
# ============================================================================
def get_firmware_hash_validity() -> bool:
    global _firmware_hash_valid
    return _firmware_hash_valid


# ============================================================================
#                               Function set_firmware_hash_validity
# ============================================================================
def set_firmware_hash_validity(value) -> None:
    global _firmware_hash_valid
    _firmware_hash_valid = value


# ============================================================================
#                               Function get_firmware_has_init_boot
# ============================================================================
def get_firmware_has_init_boot() -> bool:
    global _firmware_has_init_boot
    return _firmware_has_init_boot


# ============================================================================
#                               Function set_firmware_has_init_boot
# ============================================================================
def set_firmware_has_init_boot(value) -> None:
    global _firmware_has_init_boot
    _firmware_has_init_boot = value


# ============================================================================
#                               Function get_rom_has_init_boot
# ============================================================================
def get_rom_has_init_boot() -> bool:
    global _rom_has_init_boot
    return _rom_has_init_boot


# ============================================================================
#                               Function set_rom_has_init_boot
# ============================================================================
def set_rom_has_init_boot(value) -> None:
    global _rom_has_init_boot
    _rom_has_init_boot = value


# ============================================================================
#                               Function get_dlg_checkbox_values
# ============================================================================
def get_dlg_checkbox_values() -> Any | None:
    global _dlg_checkbox_values
    return _dlg_checkbox_values


# ============================================================================
#                               Function set_dlg_checkbox_values
# ============================================================================
def set_dlg_checkbox_values(value) -> None:
    global _dlg_checkbox_values
    _dlg_checkbox_values = value


# ============================================================================
#                               Function get_firmware_model
# ============================================================================
def get_firmware_model() -> str | None:
    global _firmware_model
    return _firmware_model


# ============================================================================
#                               Function set_firmware_model
# ============================================================================
def set_firmware_model(value) -> None:
    global _firmware_model
    _firmware_model = value


# ============================================================================
#                               Function get_firmware_id
# ============================================================================
def get_firmware_id() -> str | None:
    global _firmware_id
    return _firmware_id


# ============================================================================
#                               Function set_firmware_id
# ============================================================================
def set_firmware_id(value) -> None:
    global _firmware_id
    _firmware_id = value


# ============================================================================
#                               Function get_custom_rom_id
# ============================================================================
def get_custom_rom_id() -> str | None:
    global _custom_rom_id
    return _custom_rom_id


# ============================================================================
#                               Function set_custom_rom_id
# ============================================================================
def set_custom_rom_id(value) -> None:
    global _custom_rom_id
    _custom_rom_id = value


# ============================================================================
#                               Function get_logfile
# ============================================================================
def get_logfile() -> str | None:
    global _logfile
    return _logfile


# ============================================================================
#                               Function set_logfile
# ============================================================================
def set_logfile(value) -> None:
    global _logfile
    _logfile = value


# ============================================================================
#                               Function get_pumlfile
# ============================================================================
def get_pumlfile() -> str | None:
    global _pumlfile
    return _pumlfile


# ============================================================================
#                               Function set_pumlfile
# ============================================================================
def set_pumlfile(value) -> None:
    global _pumlfile
    _pumlfile = value


# ============================================================================
#                               Function get_sdk_version
# ============================================================================
def get_sdk_version() -> str | None:
    global _sdk_version
    return _sdk_version


# ============================================================================
#                               Function set_sdk_version
# ============================================================================
def set_sdk_version(value) -> None:
    global _sdk_version
    _sdk_version = value


# ============================================================================
#                               Function get_image_mode
# ============================================================================
def get_image_mode() -> str | None:
    global _image_mode
    return _image_mode


# ============================================================================
#                               Function set_image_mode
# ============================================================================
def set_image_mode(value) -> None:
    global _image_mode
    _image_mode = value


# ============================================================================
#                               Function get_image_path
# ============================================================================
def get_image_path() -> str | None:
    global _image_path
    return _image_path


# ============================================================================
#                               Function set_image_path
# ============================================================================
def set_image_path(value) -> None:
    global _image_path
    _image_path = value


# ============================================================================
#                               Function get_custom_rom_file
# ============================================================================
def get_custom_rom_file() -> str | None:
    global _custom_rom_file
    return _custom_rom_file


# ============================================================================
#                               Function set_custom_rom_file
# ============================================================================
def set_custom_rom_file(value) -> None:
    global _custom_rom_file
    _custom_rom_file = value


# ============================================================================
#                               Function get_message_box_title
# ============================================================================
def get_message_box_title() -> str | None:
    global _message_box_title
    return _message_box_title


# ============================================================================
#                               Function set_message_box_title
# ============================================================================
def set_message_box_title(value) -> None:
    global _message_box_title
    _message_box_title = value


# ============================================================================
#                               Function get_message_box_message
# ============================================================================
def get_message_box_message() -> str | None:
    global _message_box_message
    return _message_box_message


# ============================================================================
#                               Function set_message_box_message
# ============================================================================
def set_message_box_message(value) -> None:
    global _message_box_message
    _message_box_message = value


# ============================================================================
#                               Function has_init_boot
# ============================================================================
def has_init_boot(device_codename) -> bool:
    try:
        android_devices = get_android_devices()
        if not android_devices or device_codename not in android_devices:
            return False
        return android_devices[device_codename]['has_init_boot']
    except Exception as e:
        return False


# ============================================================================
#                               Function is_pixel_watch
# ============================================================================
def is_pixel_watch(device_codename) -> bool:
    try:
        android_devices = get_android_devices()
        if not android_devices or device_codename not in android_devices:
            return False
        return android_devices[device_codename]['is_pixel_watch']
    except Exception as e:
        return False


# ============================================================================
#                               Function puml
# ============================================================================
def puml(message='', left_ts = False, mode='a'):
    # # Normalize deprecated color-prefix syntax (#color:Message) to
    # # the new PlantUML colour tag syntax (:Message;<<#color>>)
    # try:
    #     import re
    #     if isinstance(message, str):
    #         m = re.match(r"^\s*#(?P<color>[A-Za-z0-9]+):(.*)$", message, re.DOTALL)
    #         if m:
    #             color = m.group('color')
    #             rest = m.group(2)
    #             # preserve trailing newlines
    #             trailing_newlines = ''
    #             while rest.endswith('\n'):
    #                 trailing_newlines = '\n' + trailing_newlines
    #                 rest = rest[:-1]
    #             rest = rest.rstrip()
    #             # ensure message ends with a single semicolon before colour tag
    #             if not rest.endswith(';'):
    #                 rest = rest + ';'
    #             # prepend ':' as PlantUML requires and append colour tag using <<#color>>
    #             message = f":{rest};<<#{color}>>{trailing_newlines}"
    # except Exception:
    #     # normalization is best-effort; fall back to original message
    #     pass

    if get_puml_state():
        pumlfile = get_pumlfile()
        if not pumlfile:
            return
        with open(pumlfile, mode, encoding="ISO-8859-1", errors="replace") as puml_file:
            puml_file.write(message)
            if left_ts:
                puml_file.write(f"note left:{datetime.now():%Y-%m-%d %H:%M:%S}\n")


# ============================================================================
#                               Function init_config_path
# ============================================================================
def init_config_path(config_file_path=''):
    try:
        config_path = get_sys_config_path()
        set_config_path(config_path)
        with contextlib.suppress(Exception):
            if config_file_path == '':
                config_file_path = os.path.join(config_path, CONFIG_FILE_NAME)
            print(f"config_file_path: {config_file_path}")
            set_config_file_path(config_file_path)
            if os.path.exists(config_file_path):
                encoding = detect_encoding(config_file_path)
                with open(config_file_path, 'r', encoding=encoding, errors="replace") as f:
                    data = json.load(f)
                pf_home = data['pf_home']
                if pf_home and os.path.exists(pf_home):
                    set_config_path(pf_home)
        config_path = get_config_path()
        directories = ['logs', 'factory_images', get_boot_images_dir(), 'tmp', 'puml']
        for directory in directories:
            full_path = os.path.join(config_path, directory)
            if not os.path.exists(full_path):
                os.makedirs(full_path, exist_ok=True)
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while init_config_path")
        traceback.print_exc()


# ============================================================================
#                               Function init_db
# ============================================================================
def init_db():
    try:
        global _db
        config_path = get_sys_config_path()
        # connect / create db
        _db = sl.connect(os.path.join(config_path, get_pf_db()))
        _db.execute("PRAGMA foreign_keys = ON")
        # create tables
        with _db:
            # PACKAGE Table
            _db.execute("""
                CREATE TABLE IF NOT EXISTS PACKAGE (
                    id INTEGER NOT NULL PRIMARY KEY,
                    boot_hash TEXT NOT NULL,
                    type TEXT CHECK (type IN ('firmware', 'rom')) NOT NULL,
                    package_sig TEXT NOT NULL,
                    file_path TEXT NOT NULL UNIQUE,
                    epoch INTEGER NOT NULL
                );
            """)
            # BOOT Table
            _db.execute("""
                CREATE TABLE IF NOT EXISTS BOOT (
                    id INTEGER NOT NULL PRIMARY KEY,
                    boot_hash TEXT NOT NULL UNIQUE,
                    file_path TEXT NOT NULL,
                    is_patched INTEGER CHECK (is_patched IN (0, 1)),
                    magisk_version TEXT,
                    hardware TEXT,
                    epoch INTEGER NOT NULL,
                    patch_method TEXT
                );
            """)
            # PACKAGE_BOOT Table
            _db.execute("""
                CREATE TABLE IF NOT EXISTS PACKAGE_BOOT (
                    package_id INTEGER,
                    boot_id INTEGER,
                    epoch INTEGER NOT NULL,
                    PRIMARY KEY (package_id, boot_id),
                    FOREIGN KEY (package_id) REFERENCES PACKAGE(id),
                    FOREIGN KEY (boot_id) REFERENCES BOOT(id)
                );
            """)

            # Check if the patch_method and is_odin column already exists in the BOOT table
            # Added in version 5.1
            cursor = _db.execute("PRAGMA table_info(BOOT)")
            columns = cursor.fetchall()
            column_names = [column[1] for column in columns]

            if 'patch_method' not in column_names:
                # Add the patch_method column to the BOOT table
                _db.execute("ALTER TABLE BOOT ADD COLUMN patch_method TEXT;")
            if 'is_odin' not in column_names:
                # Add the is_odin column to the BOOT table
                _db.execute("ALTER TABLE BOOT ADD COLUMN is_odin INTEGER;")
            # Added in version 5.4
            if 'is_stock_boot' not in column_names:
                # Add the is_stock_boot column to the BOOT table
                _db.execute("ALTER TABLE BOOT ADD COLUMN is_stock_boot INTEGER;")
            if 'is_init_boot' not in column_names:
                # Add the is_init_boot column to the BOOT table
                _db.execute("ALTER TABLE BOOT ADD COLUMN is_init_boot INTEGER;")
            if 'patch_source_sha1' not in column_names:
                # Add the patch_source_sha1 column to the BOOT table
                _db.execute("ALTER TABLE BOOT ADD COLUMN patch_source_sha1 TEXT;")

            # Check if the full_ota column already exists in the PACKAGE table
            # Added in version 5.8
            cursor = _db.execute("PRAGMA table_info(PACKAGE)")
            columns = cursor.fetchall()
            column_names = [column[1] for column in columns]

            if 'full_ota' not in column_names:
                # Add the full_ota column to the BOOT table (values: 0:Not Full OTA, 1:Full OTA NULL:UNKNOWN)
                _db.execute("ALTER TABLE PACKAGE ADD COLUMN full_ota INTEGER;")
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while init_db")
        traceback.print_exc()


# ============================================================================
#                               Function get_config_file_path
# ============================================================================
def get_config_file_path() -> str | None:
    # return os.path.join(get_sys_config_path(), CONFIG_FILE_NAME).strip()
    global _config_file_path
    return _config_file_path


# ============================================================================
#                           Function set_config
# ============================================================================
def set_config_file_path(value) -> None:
    global _config_file_path
    _config_file_path = value


# ============================================================================
#                       Function get_sys_config_path
# ============================================================================
def get_sys_config_path() -> str:
    return user_data_dir(APPNAME, appauthor=False, roaming=True)


# ============================================================================
#                         Function get_config_path
# ============================================================================
def get_config_path() -> str:
    global _config_path
    return _config_path


# ============================================================================
#                       Function set_config_path
# ============================================================================
def set_config_path(value) -> None:
    global _config_path
    _config_path = value


# ============================================================================
#                      Function get_labels_file_path
# ============================================================================
def get_labels_file_path() -> str:
    return os.path.join(get_config_path(), "labels.json").strip()


# ============================================================================
#                     Function get_xiaomi_file_path
# ============================================================================
def get_xiaomi_file_path() -> str:
    return os.path.join(get_config_path(), "xiaomi.json").strip()


# ============================================================================
#                    Function get_favorite_pifs_file_path
# ============================================================================
def get_favorite_pifs_file_path() -> str:
    return os.path.join(get_config_path(), "favorite_pifs.json").strip()


# ============================================================================
#                 Function get_device_images_history_file_path
# ============================================================================
def get_device_images_history_file_path() -> str:
    return os.path.join(get_config_path(), "device_images_history.json").strip()


# ============================================================================
#                        Function get_coords_file_path
# ============================================================================
def get_coords_file_path() -> str:
    return os.path.join(get_config_path(), "coords.json").strip()


# ============================================================================
#                        Function get_skip_urls_file_path
# ============================================================================
def get_skip_urls_file_path() -> str:
    return os.path.join(get_config_path(), "skip_urls.txt").strip()


# ============================================================================
#                        Function get_wifi_history_file_path
# ============================================================================
def get_wifi_history_file_path() -> str:
    return os.path.join(get_config_path(), "wireless.json").strip()


# ============================================================================
#                        Function get_mytools_file_path
# ============================================================================
def get_mytools_file_path() -> str:
    return os.path.join(get_config_path(), "mytools.json").strip()


# ============================================================================
#                        Function get_devices_file_path
# ============================================================================
def get_devices_file_path() -> str:
    return os.path.join(get_config_path(), "devices.json").strip()


_devices_json_cache = None
_devices_json_cache_mtime = 0
_devices_json_cache_path = None

# ============================================================================
#                       Function normalize_device_id
# ============================================================================
def normalize_device_id(device_id: str) -> str:
    """Normalize a device ID for persistent storage in devices.json.

    For network/wireless ADB devices identified by IP:port (IPv4 or bracketed IPv6),
    strip the ephemeral port so the same IP is always tracked as a single device
    across port changes. Non-IP device IDs (USB serials, emulators, mDNS names, etc.)
    are returned unchanged.
    """
    if not isinstance(device_id, str):
        return device_id
    raw = device_id.strip()
    if not raw or ':' not in raw:
        return raw

    # Already a bare valid IP address (e.g. IPv6 without port)
    try:
        ipaddress.ip_address(raw)
        return raw
    except ValueError:
        pass

    # Bracketed IPv6 with port: [2001:db8::1]:34519 or [fe80::1%eth0]:5555
    if raw.startswith('['):
        bracket_end = raw.find(']')
        if bracket_end > 1 and bracket_end + 1 < len(raw) and raw[bracket_end + 1] == ':':
            host = raw[1:bracket_end]
            port_str = raw[bracket_end + 2:]
            if port_str.isdigit() and 1 <= int(port_str) <= 65535:
                try:
                    ipaddress.ip_address(host)
                    return host
                except ValueError:
                    pass
        return raw

    # IPv4 with port: 10.1.1.18:34519
    if raw.count(':') == 1:
        host, port_str = raw.split(':', 1)
        if port_str.isdigit() and 1 <= int(port_str) <= 65535:
            try:
                ipaddress.IPv4Address(host)
                return host
            except ValueError:
                pass

    return raw


# ============================================================================
#             Function _consolidate_devices_by_normalized_id
# ============================================================================
def _consolidate_devices_by_normalized_id(devices: dict) -> tuple[dict, bool]:
    """Consolidate legacy IP:port entries in devices.json under their normalized IP key.

    Returns (consolidated_dict, changed). Preserves custom_label, earliest first_detected,
    latest last_seen, and richest model/hardware/device_name metadata across merged ports.
    """
    if not isinstance(devices, dict):
        return {}, False

    needs_migration = any(normalize_device_id(k) != k for k in devices)
    if not needs_migration:
        return devices, False

    grouped: dict[str, list[tuple[str, dict]]] = {}
    for raw_id, entry in devices.items():
        norm_id = normalize_device_id(raw_id)
        if not norm_id:
            continue
        grouped.setdefault(norm_id, []).append((raw_id, entry if isinstance(entry, dict) else {}))

    consolidated: dict[str, dict] = {}
    for norm_id, group in grouped.items():
        if len(group) == 1:
            consolidated[norm_id] = dict(group[0][1])
            continue

        # Sort oldest -> newest by last_seen; exact normalized key wins ties
        group_sorted = sorted(
            group,
            key=lambda item: ((item[1].get('last_seen') or ''), item[0] == norm_id)
        )
        newest_entry = group_sorted[-1][1]
        merged = dict(newest_entry)

        # Enabled: prefer exact normalized entry if present, else False if any port entry was disabled
        exact_entries = [e for raw_id, e in group if raw_id == norm_id]
        if exact_entries:
            merged['enabled'] = bool(exact_entries[0].get('enabled', True))
        else:
            merged['enabled'] = all(bool(e.get('enabled', True)) for _, e in group)

        merged['connected'] = any(bool(e.get('connected', False)) for _, e in group)

        first_detected_vals = [
            (e.get('first_detected') or '').strip()
            for _, e in group
            if (e.get('first_detected') or '').strip()
        ]
        last_seen_vals = [
            (e.get('last_seen') or '').strip()
            for _, e in group
            if (e.get('last_seen') or '').strip()
        ]
        if first_detected_vals:
            merged['first_detected'] = min(first_detected_vals)
        elif last_seen_vals:
            merged['first_detected'] = min(last_seen_vals)
        if last_seen_vals:
            merged['last_seen'] = max(last_seen_vals)

        # Prefer non-empty custom_label (exact normalized key first if set, else newest non-empty)
        custom_label = ''
        if exact_entries and (exact_entries[0].get('custom_label') or '').strip():
            custom_label = (exact_entries[0].get('custom_label') or '').strip()
        else:
            for _, e in reversed(group_sorted):
                lbl = (e.get('custom_label') or '').strip()
                if lbl:
                    custom_label = lbl
                    break
        merged['custom_label'] = custom_label

        # Prefer newest non-empty model, hardware, device_name
        for field in ('model', 'hardware', 'device_name'):
            val = ''
            for _, e in reversed(group_sorted):
                candidate = (e.get(field) or '').strip()
                if candidate:
                    val = candidate
                    break
            merged[field] = val

        if not merged.get('device_name'):
            merged['device_name'] = format_device_model_display(
                merged.get('model', ''), merged.get('hardware', '')
            ) or merged.get('hardware', '')

        consolidated[norm_id] = merged

    return consolidated, True


# ============================================================================
#                      Function _resolve_device_key
# ============================================================================
def _resolve_device_key(device_id, devices: dict):
    """Return the matching key in `devices` for `device_id` (preferring normalized ID)."""
    if not device_id or not isinstance(devices, dict):
        return None
    norm_id = normalize_device_id(device_id)
    if norm_id in devices:
        return norm_id
    if device_id in devices:
        return device_id
    return None


# ============================================================================
#                       Function get_device_entry
# ============================================================================
def get_device_entry(device_id, devices=None):
    """Look up a device's entry in devices.json, normalizing IP:port to IP."""
    try:
        if not device_id:
            return None
        if devices is None:
            devices = load_devices_json()
        key = _resolve_device_key(device_id, devices)
        if key is not None:
            return devices[key]
        return None
    except Exception:
        return None


# ============================================================================
#                    Function get_device_custom_label
# ============================================================================
def get_device_custom_label(device_id, devices=None) -> str:
    """Return the user-defined custom label for a device (empty string if none)."""
    entry = get_device_entry(device_id, devices=devices)
    if isinstance(entry, dict):
        return (entry.get('custom_label') or '').strip()
    return ''


# ============================================================================
#                    Function _clone_devices_dict
# ============================================================================
def _clone_devices_dict(devices: dict) -> dict:
    """Return a defensive copy of a devices.json dict so callers cannot alias the cache."""
    if not isinstance(devices, dict):
        return {}
    return {k: (dict(v) if isinstance(v, dict) else v) for k, v in devices.items()}


# ============================================================================
#                           Function load_devices_json
# Cache for devices.json to avoid repeated file I/O
# ============================================================================
def load_devices_json() -> dict:
    # Load devices.json with caching to improve performance.
    # The file is cached in memory and only reloaded if the file has been modified.
    # This reduces I/O overhead when multiple operations need device data.
    global _devices_json_cache, _devices_json_cache_mtime, _devices_json_cache_path

    try:
        file_path = get_devices_file_path()

        # Check if we have a valid cached version
        if (_devices_json_cache is not None and
            _devices_json_cache_path == file_path and
            os.path.exists(file_path)):

            current_mtime = os.path.getmtime(file_path)
            if current_mtime == _devices_json_cache_mtime:
                return _clone_devices_dict(_devices_json_cache)

        # Load from disk
        if os.path.exists(file_path):
            encoding = detect_encoding(file_path)
            with open(file_path, 'r', encoding=encoding, errors="replace") as f:
                data = json.load(f)
                devices = data.get('devices', {})

            if isinstance(devices, dict):
                devices, migrated = _consolidate_devices_by_normalized_id(devices)
                if migrated:
                    debug("Consolidated IP:port device entries in devices.json")
                    save_devices_json(devices)
            else:
                devices = {}

            # Update cache
            _devices_json_cache = _clone_devices_dict(devices)
            _devices_json_cache_mtime = os.path.getmtime(file_path) if os.path.exists(file_path) else 0
            _devices_json_cache_path = file_path

            return _clone_devices_dict(_devices_json_cache)
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Error loading devices.json: {e}")
    return {}


# ============================================================================
#                         Function invalidate_devices_json_cache
# ============================================================================
def invalidate_devices_json_cache():
    # Invalidate the devices.json cache. Call this after saving devices.json.
    global _devices_json_cache, _devices_json_cache_mtime, _devices_json_cache_path
    _devices_json_cache = None
    _devices_json_cache_mtime = 0
    _devices_json_cache_path = None


# ============================================================================
#                         Function save_devices_json
# ============================================================================
def save_devices_json(devices_data):
    try:
        file_path = get_devices_file_path()
        data = {'devices': devices_data}
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())

        # Invalidate cache since file has been modified
        invalidate_devices_json_cache()

        return True
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Error saving devices.json: {e}")
        return False


# ============================================================================
#                  Function format_device_model_display
# ============================================================================
def format_device_model_display(model='', hardware='') -> str:
    """Format human-friendly device model + codename string, e.g. 'Pixel 7 Pro (cheetah)'."""
    model_str = (model or '').strip()
    hw_str = (hardware or '').strip()
    if model_str and hw_str:
        if model_str.lower() == hw_str.lower() or f"({hw_str.lower()})" in model_str.lower():
            return model_str
        return f"{model_str} ({hw_str})"
    return model_str or hw_str or ''


# ============================================================================
#                    Function add_or_update_device
# ============================================================================
def add_or_update_device(device_id, device_name='', hardware='', connected=True, model=''):
    try:
        devices = load_devices_json()
        now = datetime.now().isoformat()
        norm_id = normalize_device_id(device_id)

        if norm_id not in devices:
            # New device - add with enabled=True by default
            devices[norm_id] = {
                'enabled': True,
                'device_name': device_name or format_device_model_display(model, hardware) or hardware,
                'hardware': hardware,
                'model': model,
                'custom_label': '',  # Empty by default, user can set via Manage Devices
                'first_detected': now,
                'last_seen': now,
                'connected': connected
            }
            label_info = format_device_model_display(model, hardware) or device_name
            print(f"New device detected and added to devices.json: {norm_id} ({label_info})")
        else:
            # Update existing device
            devices[norm_id]['last_seen'] = now
            devices[norm_id]['connected'] = connected
            if device_name:
                devices[norm_id]['device_name'] = device_name
            if hardware:
                devices[norm_id]['hardware'] = hardware
            if model:
                devices[norm_id]['model'] = model

        save_devices_json(devices)
        return True
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Error updating device {device_id}: {e}")
        return False


# ============================================================================
#                    Function sync_scanned_devices
# ============================================================================
def sync_scanned_devices(detected_devices: dict) -> list:
    """Batch-sync all detected devices and connection flags to devices.json in one load+save.

    Args:
        detected_devices: Mapping of device_id -> dict with optional keys:
            'device_name', 'hardware', 'model'.

    Returns:
        List of (device_id, label) tuples for newly added devices.
    """
    newly_added = []
    try:
        devices = dict(load_devices_json() or {})
        now = datetime.now().isoformat()

        # Normalize and coalesce detected devices by canonical ID (e.g. IP:port -> IP)
        normalized_detected: dict[str, dict] = {}
        for raw_id, info in detected_devices.items():
            norm_id = normalize_device_id(raw_id)
            if not norm_id:
                continue
            info = info or {}
            hardware = (info.get('hardware') or '').strip()
            model = (info.get('model') or '').strip()
            device_name = (info.get('device_name') or '').strip() or format_device_model_display(model, hardware) or hardware

            existing_det = normalized_detected.get(norm_id)
            if existing_det is None:
                normalized_detected[norm_id] = {
                    'hardware': hardware,
                    'model': model,
                    'device_name': device_name,
                }
            else:
                if hardware:
                    existing_det['hardware'] = hardware
                if model:
                    existing_det['model'] = model
                if device_name:
                    existing_det['device_name'] = device_name

        detected_ids = set(normalized_detected.keys())

        for device_id, info in normalized_detected.items():
            hardware = info['hardware']
            model = info['model']
            device_name = info['device_name']

            if device_id not in devices:
                devices[device_id] = {
                    'enabled': True,
                    'device_name': device_name,
                    'hardware': hardware,
                    'model': model,
                    'custom_label': '',
                    'first_detected': now,
                    'last_seen': now,
                    'connected': True
                }
                newly_added.append((device_id, device_name))
            else:
                entry = devices[device_id]
                entry['last_seen'] = now
                entry['connected'] = True
                if device_name:
                    entry['device_name'] = device_name
                if hardware:
                    entry['hardware'] = hardware
                if model:
                    entry['model'] = model

        for device_id in devices:
            if device_id not in detected_ids:
                devices[device_id]['connected'] = False

        save_devices_json(devices)
        for device_id, label in newly_added:
            print(f"New device detected and added to devices.json: {device_id} ({label})")
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Error syncing scanned devices: {e}")
    return newly_added


# ============================================================================
#                     Function is_device_enabled
# ============================================================================
def is_device_enabled(device_id, devices=None):
    try:
        if devices is None:
            devices = load_devices_json()
        entry = get_device_entry(device_id, devices=devices)
        if entry is not None:
            return entry.get('enabled', True)
        # If device not in file, it's considered enabled (will be added as enabled)
        return True
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Error checking device {device_id}: {e}")
        return True


# ============================================================================
#                     Function toggle_device_enabled
# ============================================================================
def toggle_device_enabled(device_id):
    try:
        devices = load_devices_json()
        key = _resolve_device_key(device_id, devices)
        if key is not None:
            current_state = devices[key].get('enabled', True)
            devices[key]['enabled'] = not current_state
            save_devices_json(devices)
            return devices[key]['enabled']
        return None
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Error toggling device {device_id}: {e}")
        return None


# ============================================================================
#                     Function get_device_display_name
# ============================================================================
def get_device_display_name(device_id, device_info=None, devices=None):
    # Get display name for a device. Format: device_id : custom_label or device_id : Model (codename)
    # Priority: custom_label > Model (codename) > hardware > device_name > device_id
    try:
        if devices is None:
            devices = load_devices_json()
        entry = get_device_entry(device_id, devices=devices)
        if entry is not None:
            # Priority 1: custom_label (user-defined)
            custom_label = entry.get('custom_label', '')
            if custom_label:
                return f"{device_id} : {custom_label}"

            # Priority 2: Model + codename (hardware)
            model = entry.get('model', '')
            hardware = entry.get('hardware', '')
            formatted = format_device_model_display(model, hardware)
            if formatted:
                return f"{device_id} : {formatted}"

            # Priority 3: device_name
            device_name = entry.get('device_name', '')
            if device_name:
                return f"{device_id} : {device_name}"

        # Fallback to device_info if provided
        if device_info:
            display = getattr(device_info, 'display_model', '') or getattr(device_info, 'hardware', '')
            if display:
                return f"{device_id} : {display}"
        return device_id
    except Exception:
        return device_id


# ============================================================================
#                     Function update_device_custom_label
# ============================================================================
def update_device_custom_label(device_id, custom_label):
    try:
        devices = load_devices_json()
        key = _resolve_device_key(device_id, devices)
        if key is not None:
            devices[key]['custom_label'] = custom_label.strip()
            save_devices_json(devices)
            return True
        return False
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Error updating custom label for device {device_id}: {e}")
        return False


# ============================================================================
#                         Function delete_device
# ============================================================================
def delete_device(device_id):
    try:
        devices = load_devices_json()
        key = _resolve_device_key(device_id, devices)
        if key is not None:
            del devices[key]
            save_devices_json(devices)
            return True
        return False
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Error deleting device {device_id}: {e}")
        return False


# ============================================================================
#                Function update_all_devices_connection_status
# ============================================================================
def update_all_devices_connection_status(connected_device_ids):
    try:
        devices = load_devices_json()
        connected_keys = {normalize_device_id(d) for d in connected_device_ids}
        for device_id in devices:
            devices[device_id]['connected'] = normalize_device_id(device_id) in connected_keys
        save_devices_json(devices)
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Error updating device connection status: {e}")


# ============================================================================
#                        Function get_path_to_7z
# ============================================================================
def get_path_to_7z() -> str | None:
    bundle_dir = get_bundle_dir()
    if sys.platform == "win32":
        path_to_7z = os.path.join(bundle_dir, 'bin', '7z.exe')
    elif sys.platform == "darwin":
        path_to_7z = os.path.join(bundle_dir, 'bin', '7zz')
    else:
        arch = platform.machine().lower()
        if arch in ('aarch64', 'arm64'):
            candidates = ('7zzs-linux-arm64', '7zz-linux-arm64')
        else:
            candidates = ('7zzs',)

        path_to_7z = os.path.join(bundle_dir, 'bin', candidates[0])
        for name in candidates:
            candidate_path = os.path.join(bundle_dir, 'bin', name)
            if os.path.exists(candidate_path):
                return candidate_path

        for sys_name in ('7zzs', '7zz', '7z'):
            found = shutil.which(sys_name)
            if found:
                return found

    if not os.path.exists(path_to_7z):
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: {path_to_7z} is not found")
        return None
    return path_to_7z


# ============================================================================
#                               Function delete_bundled_library
# ============================================================================
# Example usage
# delete_bundled_library("libreadline.so.8, libgtk*")
def delete_bundled_library(library_names):
    try:
        if not getattr(sys, 'frozen', False):
            return
        bundle_dir = getattr(sys, '_MEIPASS', '')
        debug(f"Bundle Directory: {bundle_dir}")
        if bundle_dir:
            names = library_names.split(",")
            for file_name in os.listdir(bundle_dir):
                for name in names:
                    if fnmatch.fnmatch(file_name, name.strip()):
                        file_path = os.path.join(bundle_dir, file_name)
                        print(f"Found library and deleted: {file_path}")
                        os.remove(file_path)
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while deleting bundled library")
        traceback.print_exc()


# ============================================================================
#                               Function get_bundle_dir
# ============================================================================
# set by PyInstaller, see http://pyinstaller.readthedocs.io/en/v3.2/runtime-information.html
# https://stackoverflow.com/questions/7674790/bundling-data-files-with-pyinstaller-onefile
def get_bundle_dir() -> str:
    if getattr(sys, 'frozen', False):
        # noinspection PyUnresolvedReferences,PyProtectedMember
        # running in a bundle
        return getattr(sys, '_MEIPASS', '')
    else:
        # running live
        return os.path.dirname(os.path.abspath(__file__))


# ============================================================================
#                               Function check_latest_version
# ============================================================================
def check_latest_version():
    try:
        url = 'https://github.com/badabing2005/PixelFlasher/releases/latest'
        response = request_with_fallback(method='GET', url=url)
        if isinstance(response, str):
            return
        # look in history to find the 302, and get the location header
        location = response.history[0].headers['Location']
        # split by '/' and get the last item
        l_version = location.split('/')[-1]
        # If it starts with v, remove it
        if l_version[:1] == "v":
            version = l_version[1:]
        else:
            version = l_version
        if version.count('.') == 2:
            version = f"{version}.0"
    except Exception:
        version = '0.0.0.0'
    return version


# ============================================================================
#                               Function enabled_disabled
# ============================================================================
def enabled_disabled(data):
    if data:
        return "Enabled"
    else:
        return "Disabled"


# ============================================================================
#                               Function grow_column
# ============================================================================
def grow_column(list, col, value = 20):
    w = list.GetColumnWidth(col)
    pad = list.FromDIP(value) if hasattr(list, "FromDIP") else value
    list.SetColumnWidth(col, w + pad)


# ============================================================================
#                               Function open_folder
# ============================================================================
def open_folder(self, path, isFile = False):
    try:
        if not path:
            return
        if isFile:
            dir_path = os.path.dirname(path)
        else:
            dir_path = path
        if not os.path.exists(dir_path):
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: {dir_path} does not exist.")
            return
        if sys.platform == "darwin":
            subprocess.Popen(["open", dir_path], env=get_env_variables())
        elif sys.platform == "win32":
            os.startfile(dir_path)
        # linux
        elif self.config.linux_file_explorer:
            try:
                explorer_name = os.path.basename(self.config.linux_file_explorer.lower())

                # Handle specific file managers that need special treatment
                if explorer_name in ["dolphin", "nautilus"]:
                    try:
                        # Try with --new-window flag first
                        subprocess.Popen([self.config.linux_file_explorer, "--new-window", dir_path], env=get_env_variables())
                        return
                    except:
                        # Fallback to basic launch
                        subprocess.Popen([self.config.linux_file_explorer, dir_path], env=get_env_variables())
                        return
                else:
                    try:
                        # All other file managers work with just the path
                        subprocess.Popen([self.config.linux_file_explorer, dir_path], env=get_env_variables())
                        return
                    except:
                        # Fallback to --new-window launch
                        subprocess.Popen([self.config.linux_file_explorer, "--new-window", dir_path], env=get_env_variables())
                        return

            except FileNotFoundError:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Configured file explorer '{self.config.linux_file_explorer}' not found.")
                return
            except Exception as e:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to launch configured file explorer: {e}")
                return
        else:
            # No file explorer configured, try automatic detection
            # Try xdg-open first as it's the standard way
            try:
                subprocess.Popen(["xdg-open", dir_path], env=get_env_variables())
            except FileNotFoundError:
                # Fallback to common file managers with proper handling
                file_managers = [
                    ("dolphin", ["--new-window"]),
                    ("nautilus", ["--new-window"]),
                    ("thunar", []),
                    ("pcmanfm", []),
                    ("nemo", [])
                ]
                for fm, args in file_managers:
                    try:
                        cmd = [fm] + args + [dir_path]
                        subprocess.Popen(cmd, env=get_env_variables())
                        return  # Success, exit the function
                    except FileNotFoundError:
                        continue
                # If all fail
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: No suitable file explorer found. Please install xdg-utils or set linux_file_explorer in settings.")
                return
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while opening a folder.")
        traceback.print_exc()


# ============================================================================
#                               Function open_terminal
# ============================================================================
def open_terminal(self, path, isFile=False):
    try:
        if path:
            if isFile:
                dir_path = os.path.dirname(path)
            else:
                dir_path = path
            if sys.platform.startswith("win"):
                subprocess.Popen(["start", "cmd.exe", "/k", "cd", "/d", dir_path], shell=True, env=get_env_variables())
            elif sys.platform.startswith("linux"):
                if self.config.linux_shell:
                    # Handle different terminal applications with their specific arguments
                    terminal_name = os.path.basename(self.config.linux_shell.lower())
                    if terminal_name in ["konsole"]:
                        subprocess.Popen([self.config.linux_shell, "--workdir", dir_path], env=get_env_variables())
                    elif terminal_name in ["gnome-terminal", "xfce4-terminal", "terminator", "alacritty"]:
                        subprocess.Popen([self.config.linux_shell, "--working-directory", dir_path], env=get_env_variables())
                    elif terminal_name in ["kitty"]:
                        subprocess.Popen([self.config.linux_shell, "--directory", dir_path], env=get_env_variables())
                    else:
                        # Fallback: try common arguments or just launch without directory
                        try:
                            subprocess.Popen([self.config.linux_shell, "--working-directory", dir_path], env=get_env_variables())
                        except:
                            try:
                                subprocess.Popen([self.config.linux_shell, "--workdir", dir_path], env=get_env_variables())
                            except:
                                try:
                                    subprocess.Popen([self.config.linux_shell, "--directory", dir_path], env=get_env_variables())
                                except:
                                    # Last resort: change directory then launch terminal
                                    subprocess.Popen(f"cd '{dir_path}' && {self.config.linux_shell}", shell=True, env=get_env_variables())
                else:
                    try:
                        subprocess.Popen(["gnome-terminal", "--working-directory", dir_path], env=get_env_variables())
                    except FileNotFoundError:
                        try:
                            subprocess.Popen(["konsole", "--workdir", dir_path], env=get_env_variables())
                        except FileNotFoundError:
                            try:
                                subprocess.Popen(["xfce4-terminal", "--working-directory", dir_path], env=get_env_variables())
                            except FileNotFoundError:
                                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: No suitable terminal found. Please set linux_shell in config.")
                                return
            elif sys.platform.startswith("darwin"):
                configured_terminal = getattr(getattr(self, "config", None), "macos_terminal", None)
                open_macos_terminal(dir_path, terminal=configured_terminal if configured_terminal else None, env=get_env_variables())
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while opening a terminal.")
        traceback.print_exc()


# ============================================================================
#                      Function get_compression_method
# ============================================================================
def get_compression_method(zip_path, file_to_replace):
    try:
        path_to_7z = get_path_to_7z()
        theCmd = f"\"{path_to_7z}\" l -slt \"{zip_path}\""
        result = subprocess.run(theCmd, shell=True, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=get_env_variables())
        output = result.stdout.decode()

        # Parse the output to find the compression method
        in_file_section = False
        for line in output.splitlines():
            if line.startswith("Path = "):
                in_file_section = file_to_replace in line
            if in_file_section and line.startswith("Method = "):
                return line.split(" = ")[1]
        return None
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in function get_compression_method.")
        traceback.print_exc()
        return None


# ============================================================================
#                               Function extract_from_nested_tgz
# ============================================================================
def extract_from_nested_tgz(archive_path, file_paths, output_dir):
    """
    Extract files from nested archives (like tgz -> tar -> folder structure).

    Args:
        archive_path: Path to the outer archive file
        file_paths: List of filenames to extract
        output_dir: Directory to extract files to

    Returns:
        True if all files were successfully extracted, False otherwise
    """

    temp_dir = tempfile.mkdtemp(dir=tempfile.gettempdir())
    success = True

    try:
        path_to_7z = get_path_to_7z()

        # First extract the outer archive (tgz) to get the inner archive (tar)
        debug(f"Extracting outer archive to {temp_dir}")

        cmd = f"\"{path_to_7z}\" x -bd -y -o\"{temp_dir}\" \"{archive_path}\""
        debug(f"{cmd}")
        result = run_shell(cmd)
        if result.returncode != 0:
            print(f"❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to extract outer archive")
            return False

        # Find the inner tar file
        tar_file = None
        for root, _, files in os.walk(temp_dir):
            for file in files:
                if file.endswith('.tar'):
                    tar_file = os.path.join(root, file)
                    break
            if tar_file:
                break

        if not tar_file:
            print(f"❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not find inner tar archive")
            return False

        # Extract the tar file to the temp directory
        debug(f"Extracting inner archive {tar_file}")

        inner_extract_dir = os.path.join(temp_dir, "inner")
        os.makedirs(inner_extract_dir, exist_ok=True)

        cmd = f"\"{path_to_7z}\" x -bd -y -o\"{inner_extract_dir}\" \"{tar_file}\""
        debug(f"{cmd}")
        result = run_shell(cmd)
        if result.returncode != 0:
            print(f"❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to extract inner archive")
            return False
        # delete the tar file
        os.remove(tar_file)

        # Copy each needed file to the output directory
        for file_name in file_paths.split():
            found = False
            file_path = None

            for root, _, files in os.walk(inner_extract_dir):
                for file in files:
                    if file == file_name:
                        file_path = os.path.join(root, file)
                        found = True
                        break
                if found:
                    break

            if file_path and os.path.exists(file_path):
                output_file = os.path.join(output_dir, file_name)
                shutil.copy2(file_path, output_file)
                debug(f"Extracted {file_name} to {output_file}")
            else:
                print(f"❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not find {file_name} in extracted content")
                success = False

    except Exception as e:
        print(f"❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to extract from nested archive: {str(e)}")
        traceback.print_exc()
        success = False
    finally:
        try:
            shutil.rmtree(temp_dir)
        except Exception as e:
            debug(f"❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: cleaning up temp directory: {str(e)}")
    return success


# ============================================================================
#                   Function replace_file_in_zip_with_7zip
# ============================================================================
def replace_file_in_zip_with_7zip(zip_path, file_to_replace, new_file_path):
    try:
        path_to_7z = get_path_to_7z()

        # Delete the existing file
        theCmd = f"\"{path_to_7z}\" d \"{zip_path}\" \"{file_to_replace}\""
        debug(theCmd)
        res = run_shell2(theCmd)

        # add the replacement file
        theCmd = f"\"{path_to_7z}\" a \"{zip_path}\" \"{new_file_path}\" -m0=Deflate -mx=0"
        debug(theCmd)
        res = run_shell2(theCmd)
        if res.returncode == 0:
            debug(f"Successfully replaced {file_to_replace} in {zip_path}")
            return True
        else:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to replace {file_to_replace} in {zip_path}")
            print(res.stderr)
            return False
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in function replace_file_in_zip_with_7zip.")
        traceback.print_exc()
        return False


# ============================================================================
#                          Function _normalize_archive_file_requests
# ============================================================================
def _normalize_archive_file_requests(file_requests):
    if isinstance(file_requests, str):
        file_requests = [file_requests]

    normalized = []
    for item in file_requests:
        if isinstance(item, dict):
            file_name = item.get('file_to_check') or item.get('file') or item.get('name')
            if not file_name:
                continue
            normalized.append({
                'file_to_check': file_name,
                'nested': bool(item.get('nested', False)),
                'is_recursive': bool(item.get('is_recursive', False)),
            })
        else:
            normalized.append({
                'file_to_check': item,
                'nested': False,
                'is_recursive': False,
            })
    return normalized


# ============================================================================
#                               Function check_archive_contains_file
# ============================================================================
def check_archive_contains_file(archive_file_path, file_to_check, nested=False, is_recursive=False) -> str:
    try:
        debug(f"Looking for {file_to_check} in file {archive_file_path} with nested: {nested}")
        wx.Yield()

        file_ext = os.path.splitext(archive_file_path)[1].lower()

        if file_ext in ['.zip']:
            return check_zip_contains_file(archive_file_path, file_to_check, get_low_memory(), nested, is_recursive)
        elif file_ext in ['.img']:
            return check_img_contains_file(archive_file_path, file_to_check)
        elif file_ext in ['.tgz', '.gz', '.tar', '.md5']:
            return check_tar_contains_file(archive_file_path, file_to_check, nested, is_recursive)
        else:
            debug("Unsupported file format.")
            return ''
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while check_archive_contains_file.")
        traceback.print_exc()
        return ''


# ============================================================================
#                           Function check_archive_contains_files
# ============================================================================
def check_archive_contains_files(archive_file_path, file_requests) -> dict[str, str]:
    requests = _normalize_archive_file_requests(file_requests)
    if not requests:
        return {}

    try:
        debug(f"Looking for {len(requests)} files in {archive_file_path}")
        wx.Yield()

        file_ext = os.path.splitext(archive_file_path)[1].lower()
        if file_ext in ['.zip']:
            return check_zip_contains_files(archive_file_path, requests)
        elif file_ext in ['.img']:
            results = {}
            for request in requests:
                request_name = request['file_to_check']
                results[request_name] = check_img_contains_file(archive_file_path, request_name)
            return results
        elif file_ext in ['.tgz', '.gz', '.tar', '.md5']:
            results = {}
            for request in requests:
                request_name = request['file_to_check']
                results[request_name] = check_tar_contains_file(archive_file_path, request_name, request['nested'], request['is_recursive'])
            return results
        else:
            debug("Unsupported file format.")
            return {request['file_to_check']: '' for request in requests}
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while check_archive_contains_files.")
        traceback.print_exc()
        return {request['file_to_check']: '' for request in requests}


# ============================================================================
#                               Function check_zip_contains_file
# ============================================================================
def check_zip_contains_file(zip_file_path, file_to_check, low_mem, nested=False, is_recursive=False) -> str:
    # The stream-based fast path is the default and does not require the legacy
    # low-memory fallback. Keep the parameter for API compatibility, but ignore it.
    return check_zip_contains_file_fast(zip_file_path, file_to_check, nested, is_recursive)


# ============================================================================
#                           Function check_zip_contains_files
# ============================================================================
def check_zip_contains_files(zip_file_path, file_requests):
    requests = _normalize_archive_file_requests(file_requests)
    if not requests:
        return {}

    try:
        # Keep the legacy low-memory mode as a compatibility fallback for now, but
        # the default stream-based fast path is the only one used in production.
        return check_zip_contains_files_fast(zip_file_path, requests)
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to check_zip_contains_files. Reason: {e}")
        traceback.print_exc()
        return {request['file_to_check']: '' for request in requests}


# ============================================================================
#                 Function check_zip_contains_files_fast_inner
# ============================================================================
def check_zip_contains_files_fast_inner(zip_file, file_requests, nested=False, is_recursive=False):
    requests = _normalize_archive_file_requests(file_requests)
    if not requests:
        return {}

    results = {request['file_to_check']: '' for request in requests}
    pending = {request['file_to_check']: request for request in requests}

    while True:
        header = zip_file.read(4)
        if header in (b'', b"PK\x01\x02", b"PK\x05\x06", b"PK\x06\x06"):
            break
        if header == b"PK\x07\x08":
            # Data descriptor trailer. It is a trailing record for the previous entry,
            # so we skip it without relying on the size variables from the current header.
            zip_file.seek(12, os.SEEK_CUR)
            continue
        if header != b"PK\x03\x04":
            raise Exception("Unexpected outer file header.")

        header_data = zip_file.read(26)
        if len(header_data) < 26:
            raise Exception("Incomplete outer file header.")

        (
            minimum_version,
            flags,
            compression_method,
            modified_time,
            modified_date,
            crc32,
            compressed_size,
            uncompressed_size,
            name_len,
            extra_len,
        ) = struct.unpack("<HHHHHIIIHH", header_data)

        name = zip_file.read(name_len).decode("utf-8", errors="ignore")

        for target in list(pending):
            if name.endswith(f'/{target}') or name == target:
                if not is_recursive:
                    debug(f"Found: {name}\n")
                results[target] = name
                del pending[target]

        if not pending:
            return results

        if compressed_size == 0xFFFFFFFF or uncompressed_size == 0xFFFFFFFF:
            extra = io.BytesIO(zip_file.read(extra_len))
            while True:
                header_data = extra.read(4)
                if len(header_data) < 4:
                    raise Exception("Incomplete extra block header.")

                header_id, data_size = struct.unpack("<HH", header_data)
                if header_id == 0x0001:
                    block_data = extra.read(data_size)
                    if len(block_data) != data_size:
                        raise Exception("Incomplete extra block data.")

                    pos = 0
                    if uncompressed_size == 0xFFFFFFFF:
                        if pos + 8 > data_size:
                            raise Exception("Incomplete ZIP64 uncompressed size.")
                        uncompressed_size = struct.unpack_from("<Q", block_data, pos)[0]
                        pos += 8
                    if compressed_size == 0xFFFFFFFF:
                        if pos + 8 > data_size:
                            raise Exception("Incomplete ZIP64 compressed size.")
                        compressed_size = struct.unpack_from("<Q", block_data, pos)[0]
                        pos += 8
                    break
                else:
                    extra.seek(data_size, os.SEEK_CUR)

                if extra.tell() == extra_len:
                    break

            if compressed_size == 0xFFFFFFFF or uncompressed_size == 0xFFFFFFFF:
                raise Exception("Failed to read ZIP64 header.")
        else:
            zip_file.seek(extra_len, os.SEEK_CUR)

        if flags & 0x08:
            descriptor_sig = zip_file.read(4)
            if descriptor_sig == b"PK\x07\x08":
                zip_file.seek(12 if (compressed_size < 0xFFFFFFFF and uncompressed_size < 0xFFFFFFFF) else 16, os.SEEK_CUR)
            elif descriptor_sig:
                zip_file.seek(-4, os.SEEK_CUR)

        should_descend_nested = (nested or any(request.get('nested') for request in pending.values())) and name.endswith('.zip')
        if should_descend_nested:
            nested_pending = {target: request for target, request in pending.items() if request.get('nested')}
            if nested_pending:
                debug(f"Entering nested zip: {name}")
                compressed_offset = zip_file.tell()
                nested_results = check_zip_contains_files_fast_inner(zip_file, list(nested_pending.values()), nested=True, is_recursive=True)
                for nested_target, nested_path in nested_results.items():
                    if nested_path:
                        if not is_recursive:
                            debug(f"Found: {name}/{nested_path}\n")
                        results[nested_target] = f'{name}/{nested_path}'
                        if nested_target in pending:
                            del pending[nested_target]
                zip_file.seek(compressed_size - (zip_file.tell() - compressed_offset), os.SEEK_CUR)
                if not pending:
                    return results
                continue

        zip_file.seek(compressed_size, os.SEEK_CUR)

    return results


# ============================================================================
#                       Function check_zip_contains_files_fast
# ============================================================================
def check_zip_contains_files_fast(zip_file_path, file_requests):
    requests = _normalize_archive_file_requests(file_requests)
    if not requests:
        return {}

    empty_results = {request['file_to_check']: '' for request in requests}

    try:
        with open(zip_file_path, 'rb') as zip_file:
            return check_zip_contains_files_fast_inner(zip_file, requests, nested=False, is_recursive=False)
    except Exception as e:
        debug(f"Fast ZIP batch scan failed for {zip_file_path}: {e}. Falling back to zipfile API.")
        try:
            with zipfile.ZipFile(zip_file_path, 'r') as zip_file:
                results = dict(empty_results)
                for name in zip_file.namelist():
                    for request in requests:
                        target = request['file_to_check']
                        if name.endswith(f'/{target}') or name == target:
                            results[target] = name
                            break
                    if not any(value == '' for value in results.values()):
                        break

                for request in requests:
                    target = request['file_to_check']
                    if results[target]:
                        continue
                    if not request.get('nested'):
                        continue
                    temp_zip_path = ''
                    for name in zip_file.namelist():
                        if not name.endswith('.zip'):
                            continue
                        try:
                            with zip_file.open(name, 'r') as nested_zip_file:
                                with tempfile.NamedTemporaryFile(delete=False) as temp_zip_file:
                                    while True:
                                        chunk = nested_zip_file.read(1024 * 1024)
                                        if not chunk:
                                            break
                                        temp_zip_file.write(chunk)
                                    temp_zip_path = temp_zip_file.name

                            nested_file_path = check_zip_contains_file_fast(temp_zip_path, target, nested=True, is_recursive=True)
                            if nested_file_path:
                                results[target] = f'{name}/{nested_file_path}'
                                break
                        finally:
                            try:
                                if temp_zip_path:
                                    os.remove(temp_zip_path)
                            except Exception:
                                pass
                return results
        except zipfile.BadZipFile:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: File {zip_file_path} is not a zip file or is corrupt, skipping this file ...")
            return empty_results
        except MemoryError:
            print(f"\n⚠️ {datetime.now():%Y-%m-%d %H:%M:%S} WARNING: Memory issue while scanning {zip_file_path} for multiple files.")
            return empty_results


# ============================================================================
#                       Function check_zip_contains_files_lowmem
# ============================================================================
def check_zip_contains_files_lowmem(zip_file_path, file_requests):
    requests = _normalize_archive_file_requests(file_requests)
    if not requests:
        return {}

    results = {request['file_to_check']: '' for request in requests}

    def scan_zip(current_zip_path, current_prefix='', remaining_requests=None):
        if remaining_requests is None:
            remaining_requests = list(requests)

        try:
            with zipfile.ZipFile(current_zip_path, 'r') as zip_file:
                for name in zip_file.namelist():
                    full_name = f"{current_prefix}/{name}" if current_prefix else name
                    for request in list(remaining_requests):
                        target = request['file_to_check']
                        if os.path.basename(full_name) == target or name.endswith(f'/{target}') or name == target:
                            if not request['is_recursive']:
                                debug(f"Found: {full_name}")
                            results[target] = full_name
                            remaining_requests.remove(request)
                    if not remaining_requests:
                        return
                    for request in list(remaining_requests):
                        should_descend_nested = (request['nested'] or any(item.get('nested') for item in remaining_requests)) and name.endswith('.zip')
                        if should_descend_nested:
                            nested_zip_data = zip_file.read(name)
                            with tempfile.NamedTemporaryFile(delete=False) as temp_zip_file:
                                temp_zip_file.write(nested_zip_data)
                                temp_zip_path = temp_zip_file.name
                            nested_results = scan_zip(temp_zip_path, full_name, [nested_request for nested_request in remaining_requests if nested_request['nested']])
                            for nested_request in [nested_request for nested_request in remaining_requests if nested_request['nested']]:
                                target = nested_request['file_to_check']
                                if results.get(target):
                                    remaining_requests[:] = [item for item in remaining_requests if item['file_to_check'] != target]
                            os.remove(temp_zip_path)
        except zipfile.BadZipFile:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: File {current_zip_path} is not a zip file or is corrupt, skipping this file ...")

    scan_zip(zip_file_path)
    return results


# ============================================================================
#                   Function check_zip_contains_file_fast_inner
# ============================================================================
def check_zip_contains_file_fast_inner(zip_file, file_to_check, nested=False, is_recursive=False) -> str:
    # https://docs.fileformat.com/compression/zip/#local-file-header
    # This code is based on a pull request from @capntrips, all credit goes to him for the original implementation.
    # https://github.com/badabing2005/PixelFlasher/pull/372
    while True:
        header = zip_file.read(4)
        if header == b"PK\x01\x02":
            break  # end of files

        if header != b"PK\x03\x04":
            raise Exception("Unexpected outer file header.")

        header_data = zip_file.read(26)
        if len(header_data) < 26:
            raise Exception("Incomplete outer file header.")

        (
            minimum_version,
            flags,
            compression_method,
            modified_time,
            modified_date,
            crc32,
            compressed_size,
            uncompressed_size,
            name_len,
            extra_len,
        ) = struct.unpack("<HHHHHIIIHH", header_data)
        # "<HHHHHIIIHH" - the format string:
        # < - little-endian byte order (least significant byte first)
        # H - unsigned short (2 bytes, 0 to 65535)
        # I - unsigned int (4 bytes, 0 to 4,294,967,295)

        name = zip_file.read(name_len).decode("utf-8", errors="ignore")
        if name.endswith(f'/{file_to_check}') or name == file_to_check:
            if not is_recursive:
                debug(f"Found: {name}\n")
            return name
        else:
            if compressed_size == 0xFFFFFFFF or uncompressed_size == 0xFFFFFFFF:
                extra = io.BytesIO(zip_file.read(extra_len))
                while True:
                    header_data = extra.read(4)
                    if len(header_data) < 4:
                        raise Exception("Incomplete extra block header.")

                    (
                        header_id,
                        data_size,
                    ) = struct.unpack("<HH", header_data)
                    if header_id == 0x0001:  # ZIP64
                        block_data = extra.read(data_size)
                        if len(block_data) != data_size:
                            raise Exception("Incomplete extra block data.")

                        pos = 0
                        if uncompressed_size == 0xFFFFFFFF:
                            if pos + 8 > data_size:
                                raise Exception("Incomplete ZIP64 uncompressed size.")
                            uncompressed_size = struct.unpack_from("<Q", block_data, pos)[0]
                            pos += 8
                        if compressed_size == 0xFFFFFFFF:
                            if pos + 8 > data_size:
                                raise Exception("Incomplete ZIP64 compressed size.")
                            compressed_size = struct.unpack_from("<Q", block_data, pos)[0]
                            pos += 8
                        break
                    else:
                        extra.seek(data_size, os.SEEK_CUR)  # skip block data

                    if extra.tell() == extra_len:
                        break

                if compressed_size == 0xFFFFFFFF or uncompressed_size == 0xFFFFFFFF:
                    raise Exception("Failed to read ZIP64 header.")
            else:
                zip_file.seek(extra_len, os.SEEK_CUR)  # skip extra

            if nested and name.endswith('.zip'):
                # TODO: Add support for deflate?
                if compression_method != 0:
                    raise Exception("Unexpected nested image compression")

                debug(f"Entering nested zip: {name}")
                compressed_offset = zip_file.tell()
                nested_file_path = check_zip_contains_file_fast_inner(zip_file, file_to_check, nested=True, is_recursive=True)
                if nested_file_path:
                    if not is_recursive:
                        debug(f"Found: {name}/{nested_file_path}\n")
                    return f'{name}/{nested_file_path}'
                zip_file.seek(compressed_size - (zip_file.tell() - compressed_offset), os.SEEK_CUR)  # skip compressed remainder
            else:
                zip_file.seek(compressed_size, os.SEEK_CUR)  # skip compressed

            if flags & 0x08:
                descriptor_sig = zip_file.read(4)
                if descriptor_sig == b"PK\x07\x08":
                    zip_file.seek(12 if (compressed_size < 0xFFFFFFFF and uncompressed_size < 0xFFFFFFFF) else 16, os.SEEK_CUR)
                elif descriptor_sig:
                    zip_file.seek(-4, os.SEEK_CUR)

    return ''


# ============================================================================
#                               Function check_zip_contains_file_fast
# ============================================================================
def check_zip_contains_file_fast(zip_file_path, file_to_check, nested=False, is_recursive=False) -> str:
    def show_low_memory_hint():
        if get_low_memory():
            return
        message = _(
            "The archive is too large for the fast in-memory ZIP scan. "
            "Enable the 'System has low memory' option and try again. "
            "This slower mode uses disk instead of memory for nested archives."
        )
        print(f"\n⚠️ {datetime.now():%Y-%m-%d %H:%M:%S} WARNING: Low memory mode recommended because the ZIP file is too large for the fast scan.")
        try:
            wx.MessageBox(message, _("Low memory mode recommended"), wx.OK | wx.ICON_WARNING)
        except Exception:
            pass

    try:
        if not is_recursive:
            debug(f"Looking for {file_to_check} in zipfile {zip_file_path} with zip-nested: {nested}")
            wx.Yield()
        try:
            with open(zip_file_path, 'rb') as zip_file:
                return check_zip_contains_file_fast_inner(zip_file, file_to_check, nested, is_recursive)
        except Exception as e:
            debug(f"Fast ZIP single-file scan failed for {zip_file_path}: {e}. Falling back to zipfile API.")
            try:
                with zipfile.ZipFile(zip_file_path, 'r') as zip_file:
                    for name in zip_file.namelist():
                        if name.endswith(f'/{file_to_check}') or name == file_to_check:
                            return name
                        if nested and name.endswith('.zip'):
                            with zip_file.open(name, 'r') as nested_zip_file:
                                with tempfile.NamedTemporaryFile(delete=False) as temp_zip_file:
                                    while True:
                                        chunk = nested_zip_file.read(1024 * 1024)
                                        if not chunk:
                                            break
                                        temp_zip_file.write(chunk)
                                    temp_zip_path = temp_zip_file.name
                            try:
                                nested_file_path = check_zip_contains_file_fast(temp_zip_path, file_to_check, nested=True, is_recursive=True)
                                if nested_file_path:
                                    return f'{name}/{nested_file_path}'
                            finally:
                                try:
                                    os.remove(temp_zip_path)
                                except Exception:
                                    pass
                    return ''
            except zipfile.BadZipFile:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: File {zip_file_path} is not a zip file or is corrupt, skipping this file ...")
                return ''
            except MemoryError:
                show_low_memory_hint()
                debug(f"file: {file_to_check} was NOT found in checked zip on stack due to memory constraints\n")
                return ''
        debug(f"file: {file_to_check} was NOT found in checked zip on stack\n")
        return ''
    except MemoryError:
        show_low_memory_hint()
        debug(f"file: {file_to_check} was NOT found in checked zip on stack due to memory constraints\n")
        return ''
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to check_zip_contains_file_fast. Reason: {e}")
        traceback.print_exc()
        return ''


# ============================================================================
#                               Function check_file_pattern_in_zip_file
# ============================================================================
def check_file_pattern_in_zip_file(zip_file_path, pattern, return_all_matches=False):
    try:
        with zipfile.ZipFile(zip_file_path, 'r') as myzip:
            if return_all_matches:
                matches = [file for file in myzip.namelist() if fnmatch.fnmatch(file, pattern)]
                return matches
            else:
                for file in myzip.namelist():
                    if fnmatch.fnmatch(file, pattern):
                        return file
        if return_all_matches:
            return []
        else:
            return ''
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to check_file_pattern_in_zip_file. Reason: {e}")
        traceback.print_exc()
        if return_all_matches:
            return []
        else:
            return ''


# ============================================================================
#                     Function get_erofs_extractor_path
# ============================================================================
def get_erofs_extractor_path() -> str:
    bundle_dir = get_bundle_dir()
    candidates = []

    if sys.platform.startswith('win'):
        names = [
            'erofs-extract-windows-amd64.exe',
            'erofs-extract.exe',
            'erofs-extract',
        ]
    elif sys.platform == 'darwin':
        arch = platform.machine().lower()
        if arch in ('arm64', 'aarch64'):
            names = [
                'erofs-extract-macos-arm64',
                'erofs-extract-macos-amd64',
                'erofs-extract',
            ]
        else:
            names = [
                'erofs-extract-macos-amd64',
                'erofs-extract-macos-arm64',
                'erofs-extract',
            ]
    else:
        arch = platform.machine().lower()
        if arch in ('arm64', 'aarch64'):
            names = [
                'erofs-extract-linux-arm64',
                'erofs-extract',
            ]
        else:
            names = [
                'erofs-extract-linux-amd64',
                'erofs-extract',
            ]

    for name in names:
        candidates.append(os.path.join(bundle_dir, 'bin', name))
        candidates.append(os.path.join(bundle_dir, name))
        found = shutil.which(name)
        if found:
            candidates.append(found)

    seen = set()
    for candidate in candidates:
        if not candidate or candidate in seen:
            continue
        seen.add(candidate)
        if os.path.exists(candidate):
            return candidate

    # Final fallback for PATH-only lookups if no bundled copy exists.
    for name in names:
        resolved = shutil.which(name)
        if resolved:
            return resolved

    return ''


# ============================================================================
#                     Function get_pluck_path
# ============================================================================
def get_pluck_path() -> str:
    bundle_dir = get_bundle_dir()
    candidates = []

    if sys.platform.startswith('win'):
        names = [
            'pluck-windows-amd64.exe',
            'pluck.exe',
            'pluck',
        ]
    elif sys.platform == 'darwin':
        arch = platform.machine().lower()
        if arch in ('arm64', 'aarch64'):
            names = [
                'pluck-darwin-arm64',
                'pluck-darwin-amd64',
                'pluck',
            ]
        else:
            names = [
                'pluck-darwin-amd64',
                'pluck-darwin-arm64',
                'pluck',
            ]
    else:
        arch = platform.machine().lower()
        if arch in ('arm64', 'aarch64'):
            names = [
                'pluck-linux-arm64',
                'pluck',
            ]
        else:
            names = [
                'pluck-linux-amd64',
                'pluck',
            ]

    for name in names:
        candidates.append(os.path.join(bundle_dir, 'bin', name))
        candidates.append(os.path.join(bundle_dir, name))
        found = shutil.which(name)
        if found:
            candidates.append(found)

    seen = set()
    for candidate in candidates:
        if not candidate or candidate in seen:
            continue
        seen.add(candidate)
        if os.path.exists(candidate):
            return candidate

    # Final fallback for PATH-only lookups if no bundled copy exists.
    for name in names:
        resolved = shutil.which(name)
        if resolved:
            return resolved

    return ''


# ============================================================================
#                     Function get_bootloader_image_ar
# ============================================================================
def get_bootloader_image_ar(image_path):
    pluck_path = get_pluck_path()
    if not pluck_path or not os.path.exists(image_path):
        return {}
    try:
        result = subprocess.run(
            [pluck_path, 'list-bootloader-image-ar', image_path],
            capture_output=True,
            encoding='ISO-8859-1',
            errors='replace',
            env=get_env_variables(),
        )
        return _parse_bootloader_ar_output(result)
    except Exception:
        return {}


# ============================================================================
#                     Function get_bootloader_version_from_image
# ============================================================================
def get_bootloader_version_from_image(image_path):
    codenames = {
        str(device_data.get('bootloader_codename', '')).strip().rstrip('-')
        for device_data in get_android_devices().values()
        if isinstance(device_data, dict) and device_data.get('bootloader_codename')
    }
    prefixes = [f'{codename}-'.encode('utf-8') for codename in codenames]
    if not prefixes:
        return ''
    try:
        with open(image_path, 'rb') as image_file:
            image_data = image_file.read()
        matches = [
            (start, prefix)
            for prefix in prefixes
            if (start := image_data.find(prefix)) != -1
        ]
        if not matches:
            return ''
        start, _ = min(matches, key=lambda match: (match[0], -len(match[1])))
        end = image_data.find(b'\x00', start)
        if end != -1:
            return image_data[start:end].decode('utf-8', errors='replace')
    except OSError:
        pass
    return ''


# ============================================================================
#                     Function get_factory_bootloader_ar
# ============================================================================
def get_factory_bootloader_ar(factory_path, partition):
    pluck_path = get_pluck_path()
    if not pluck_path or not os.path.exists(factory_path):
        return {}
    try:
        result = subprocess.run(
            [
                pluck_path, 'passthrough-factory', factory_path,
                'bootloader.img', 'list-bootloader-ar', partition,
            ],
            capture_output=True,
            encoding='ISO-8859-1',
            errors='replace',
            env=get_env_variables(),
        )
        return _parse_bootloader_ar_output(result)
    except Exception:
        return {}


# ============================================================================
#                Function get_factory_bootloader_partitions
# ============================================================================
def get_factory_bootloader_partitions(factory_path):
    pluck_path = get_pluck_path()
    if not pluck_path or not os.path.exists(factory_path):
        return set()
    try:
        result = subprocess.run(
            [pluck_path, 'passthrough-factory', factory_path, 'bootloader.img', 'list-bootloader'],
            capture_output=True,
            encoding='ISO-8859-1',
            errors='replace',
            env=get_env_variables(),
        )
        output = f'{result.stdout}\n{result.stderr}'
        return {
            line.split(':', 1)[1].strip()
            for line in output.splitlines()
            if line.strip().startswith('name:')
        }
    except Exception:
        return set()


# ============================================================================
#                  Function _parse_bootloader_ar_output
# ============================================================================
def _parse_bootloader_ar_output(result):
    output = f'{result.stdout}\n{result.stderr}'
    values = {}
    for line in output.splitlines():
        if '=' in line:
            key, value = line.split('=', 1)
            if key.strip() in ('sec_ar', 'nonsec_ar'):
                values[key.strip()] = value.strip()
    return values


# ============================================================================
#                  Function lookup_boot_image_by_sha1
# ============================================================================
def lookup_boot_image_by_sha1(sha1_map: dict[str, str]) -> dict[str, dict]:
    """Look up partition SHA1 hashes in PixelFlasher's SQLite database (thread-safe).

    Args:
        sha1_map: Mapping of partition_name -> 40-char lowercase hex sha1.

    Returns:
        Mapping of partition_name -> match metadata dict (if matched in DB).
    """
    if not sha1_map:
        return {}
    config_path = get_sys_config_path()
    if not config_path:
        return {}
    db_path = os.path.join(config_path, get_pf_db())
    if not os.path.exists(db_path):
        return {}

    matches: dict[str, dict] = {}
    unique_hashes = {h.lower() for h in sha1_map.values() if h}
    if not unique_hashes:
        return {}

    try:
        with contextlib.closing(sl.connect(db_path, timeout=5)) as conn:
            conn.row_factory = sl.Row
            placeholders = ','.join('?' for _ in unique_hashes)
            params = tuple(unique_hashes)

            # 1. Direct match on BOOT.boot_hash
            direct_rows = conn.execute(
                f"""
                SELECT
                    BOOT.boot_hash AS boot_hash,
                    BOOT.file_path AS boot_file_path,
                    BOOT.is_patched AS is_patched,
                    BOOT.patch_method AS patch_method,
                    BOOT.magisk_version AS magisk_version,
                    BOOT.hardware AS hardware,
                    BOOT.patch_source_sha1 AS patch_source_sha1,
                    PACKAGE.package_sig AS package_sig,
                    PACKAGE.file_path AS package_file_path
                FROM BOOT
                LEFT JOIN PACKAGE_BOOT ON BOOT.id = PACKAGE_BOOT.boot_id
                LEFT JOIN PACKAGE ON PACKAGE.id = PACKAGE_BOOT.package_id
                WHERE LOWER(BOOT.boot_hash) IN ({placeholders})
                ORDER BY BOOT.epoch DESC, PACKAGE.epoch DESC
                """,
                params,
            ).fetchall()

            by_boot_hash: dict[str, dict] = {}
            for row in direct_rows:
                bh = (row['boot_hash'] or '').lower()
                if not bh:
                    continue
                if bh not in by_boot_hash:
                    raw_src = row['patch_source_sha1']
                    patch_src = raw_src.strip().lower() if isinstance(raw_src, str) else ''
                    by_boot_hash[bh] = {
                        'match_type': 'boot_hash',
                        'boot_hash': bh,
                        'file_path': row['boot_file_path'] or '',
                        'file_name': os.path.basename(row['boot_file_path']) if row['boot_file_path'] else '',
                        'is_patched': bool(row['is_patched']),
                        'patch_method': row['patch_method'] or '',
                        'magisk_version': str(row['magisk_version'] or ''),
                        'hardware': row['hardware'] or '',
                        'patch_source_sha1': patch_src,
                        'package_sigs': [],
                    }
                pkg_sig = row['package_sig'] or ''
                if pkg_sig and pkg_sig not in by_boot_hash[bh]['package_sigs']:
                    by_boot_hash[bh]['package_sigs'].append(pkg_sig)

            # 2. Fallback match on BOOT.patch_source_sha1 (identifies a stock partition used as patch source)
            unmatched_hashes = unique_hashes - set(by_boot_hash.keys())
            by_source_hash: dict[str, dict] = {}
            if unmatched_hashes:
                src_rows = conn.execute(
                    """
                    SELECT
                        BOOT.patch_source_sha1 AS patch_source_sha1,
                        BOOT.file_path AS boot_file_path,
                        BOOT.hardware AS hardware,
                        PACKAGE.package_sig AS package_sig
                    FROM BOOT
                    LEFT JOIN PACKAGE_BOOT ON BOOT.id = PACKAGE_BOOT.boot_id
                    LEFT JOIN PACKAGE ON PACKAGE.id = PACKAGE_BOOT.package_id
                    WHERE BOOT.patch_source_sha1 IS NOT NULL AND BOOT.patch_source_sha1 != ''
                    ORDER BY BOOT.epoch DESC, PACKAGE.epoch DESC
                    """
                ).fetchall()
                for row in src_rows:
                    raw_src = row['patch_source_sha1']
                    if not isinstance(raw_src, str):
                        continue
                    sh = raw_src.strip().lower()
                    if sh not in unmatched_hashes:
                        continue
                    if sh not in by_source_hash:
                        by_source_hash[sh] = {
                            'match_type': 'patch_source_sha1',
                            'boot_hash': sh,
                            'file_path': '',
                            'file_name': '',
                            'is_patched': False,
                            'patch_method': '',
                            'magisk_version': '',
                            'hardware': row['hardware'] or '',
                            'patch_source_sha1': '',
                            'package_sigs': [],
                        }
                    pkg_sig = row['package_sig'] or ''
                    if pkg_sig and pkg_sig not in by_source_hash[sh]['package_sigs']:
                        by_source_hash[sh]['package_sigs'].append(pkg_sig)

            for partition, digest in sha1_map.items():
                if not digest:
                    continue
                d_low = digest.lower()
                if d_low in by_boot_hash:
                    matches[partition] = dict(by_boot_hash[d_low])
                elif d_low in by_source_hash:
                    matches[partition] = dict(by_source_hash[d_low])
    except Exception:
        pass

    return matches


# ============================================================================
#                     Function is_erofs_image
# ============================================================================
def is_erofs_image(img_file_path) -> bool:
    try:
        if not os.path.exists(img_file_path):
            return False
        with open(img_file_path, 'rb') as img_file:
            img_file.seek(0x400)
            magic = img_file.read(4)
            if len(magic) < 4:
                return False
            return magic == struct.pack('<I', 0xE0F5E1E2)
    except Exception:
        return False


# ============================================================================
#                     Function check_erofs_contains_file
# ============================================================================
def check_erofs_contains_file(img_file_path, file_to_check) -> str:
    try:
        erofs_extract = get_erofs_extractor_path()
        if not erofs_extract:
            debug(f"EROFS extractor not found for {img_file_path}")
            return ''

        result = subprocess.run([erofs_extract, 'l', img_file_path, file_to_check], capture_output=True, text=True, env=get_env_variables())
        output = (result.stdout or '') + (result.stderr or '')
        if not output:
            return ''

        for line in output.splitlines():
            candidate = line.strip()
            if not candidate:
                continue

            # erofs-extract can prefix entries with a timestamp, for example:
            # "2026/09/20 08:39:42 system/build.prop"
            candidate = re.sub(r'^\d{4}/\d{2}/\d{2}\s+\d{2}:\d{2}:\d{2}\s+', '', candidate)
            candidate = candidate.strip()
            candidate = candidate.replace('\\', '/')

            if candidate.endswith(file_to_check):
                debug(f"Found EROFS entry: {candidate}\n")
                return candidate

        if "not found" in output.lower() or "no such file" in output.lower() or 'not exist' in output.lower():
            debug(f"file: {file_to_check} was NOT found in EROFS image\n")
            return ''

        if result.returncode != 0 and not output.strip():
            return ''

        return ''
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to check_erofs_contains_file. Reason: {e}")
        traceback.print_exc()
        return ''


# ============================================================================
#                               Function extract_file_from_archive
# ============================================================================
def extract_file_from_archive(archive_path, file_to_extract, output_dir=None) -> bool:
    try:
        output_dir = output_dir or os.path.dirname(archive_path) or os.getcwd()
        archive_ext = os.path.splitext(archive_path)[1].lower()

        if archive_ext == '.img' and is_erofs_image(archive_path):
            erofs_extract = get_erofs_extractor_path()
            if not erofs_extract:
                debug(f"EROFS extractor not found for {archive_path}")
                return False
            result = subprocess.run([erofs_extract, 'x', archive_path, file_to_extract], cwd=output_dir, capture_output=True, text=True, env=get_env_variables())
            if result.returncode != 0:
                debug(f"erofs-extract failed for {archive_path}: {result.stderr or result.stdout}")
                return False
            return True

        path_to_7z = get_path_to_7z()
        if not path_to_7z:
            return False

        result = subprocess.run([path_to_7z, 'x', '-bd', '-y', f'-o{output_dir}', archive_path, file_to_extract], capture_output=True, text=True, env=get_env_variables())
        if result.returncode != 0:
            debug(f"7z failed for {archive_path}: {result.stderr or result.stdout}")
            return False
        return True
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to extract {file_to_extract} from {archive_path}. Reason: {e}")
        traceback.print_exc()
        return False


# ============================================================================
#                               Function check_img_contains_file
# ============================================================================
def check_img_contains_file(img_file_path, file_to_check) -> str:
    try:
        if is_erofs_image(img_file_path):
            return check_erofs_contains_file(img_file_path, file_to_check)

        path_to_7z = get_path_to_7z()
        if not path_to_7z:
            return ''
        result = subprocess.run([path_to_7z, 'l', img_file_path], capture_output=True, text=True, env=get_env_variables())

        if "Unexpected end of archive" in result.stderr:
            print(f"⚠️ Warning: Unexpected end of archive in {img_file_path}")
            return ''

        file_list = result.stdout.split('\n')

        for line in file_list:
            columns = line.split()
            if len(columns) < 6:  # Skip lines with less than 6 columns
                continue
            file_path = columns[5].replace('\\\\', '\\')
            if file_path.endswith(file_to_check):
                debug(f"Found: {file_path}\n")
                return file_path

        debug(f"file: {file_to_check} was NOT found\n")
        return ''
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to check_img_contains_file. Reason: {e}")
        traceback.print_exc()
        return ''


# ============================================================================
#                               Function check_zip_contains_file_lowmem
# ============================================================================
def check_zip_contains_file_lowmem(zip_file_path, file_to_check, nested=False, is_recursive=False) -> str:
    try:
        if not is_recursive:
            debug(f"Looking for {file_to_check} in zipfile {zip_file_path} with zip-nested: {nested} Low Memory version.")
            wx.Yield()

        stack = [(zip_file_path, '')]
        temp_files = []

        while stack:
            current_zip, current_path = stack.pop()

            try:
                with zipfile.ZipFile(current_zip, 'r') as zip_file:
                    # Check for corrupted files
                    corrupted_file = zip_file.testzip()
                    if corrupted_file is not None:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Corrupted file found: {corrupted_file} in {current_zip} - skipping this zip file ...")
                        continue

                    for name in zip_file.namelist():
                        full_name = os.path.join(current_path, name)
                        debug(f"Checking: {full_name}")

                        if os.path.basename(full_name) == file_to_check:
                            debug(f"Found: {full_name}")
                            return full_name
                        elif nested and name.endswith('.zip'):
                            debug(f"Entering nested zip: {full_name}")
                            with tempfile.NamedTemporaryFile(delete=False) as temp_zip_file:
                                with zip_file.open(name, 'r') as nested_zip_file:
                                    while True:
                                        chunk = nested_zip_file.read(1024 * 1024)
                                        if not chunk:
                                            break
                                        temp_zip_file.write(chunk)
                                temp_zip_path = temp_zip_file.name

                            stack.append((temp_zip_path, full_name))
                            temp_files.append(temp_zip_path)
                            if is_recursive:
                                stack.append((temp_zip_path, full_name))  # Add the nested zip to be processed recursively
            except zipfile.BadZipFile:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: File {current_zip} is not a zip file or is corrupt, skipping this file ...")
                continue

        debug(f"File {file_to_check} was NOT found")

        # Clean up the temporary zip files
        for temp_file in temp_files:
            os.remove(temp_file)

        return ''
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to check_zip_contains_file_lowmem. Reason: {e}")
        traceback.print_exc()
        return ''


# ============================================================================
#                               Function check_tar_contains_file
# ============================================================================
def check_tar_contains_file(tar_file_path, file_to_check, nested=False, is_recursive=False) -> str:
    try:
        if not is_recursive:
            debug(f"Looking for {file_to_check} in tarfile {tar_file_path} with tar-nested: {nested}")
            wx.Yield()
        with tarfile.open(tar_file_path, 'r') as tar_file:
            for member in tar_file.getmembers():
                if member.name.endswith(f'/{file_to_check}') or member.name == file_to_check:
                    if not is_recursive:
                        debug(f"Found: {member.name}\n")
                    return member.name
                elif nested and member.name.endswith('.tar'):
                    nested_tar_file = tar_file.extractfile(member)
                    if nested_tar_file is None:
                        continue

                    with tempfile.NamedTemporaryFile(delete=False) as temp_tar_file:
                        while True:
                            chunk = nested_tar_file.read(1024 * 1024)
                            if not chunk:
                                break
                            temp_tar_file.write(chunk)
                        temp_tar_path = temp_tar_file.name

                    nested_file_path = check_tar_contains_file(temp_tar_path, file_to_check, nested=True, is_recursive=True)
                    if nested_file_path:
                        if not is_recursive:
                            debug(f"Found: {member.name}/{nested_file_path}\n")
                        os.remove(temp_tar_path)
                        return f'{member.name}/{nested_file_path}'

                    os.remove(temp_tar_path)
                elif nested and member.name.endswith('.zip'):
                    nested_zip_file = tar_file.extractfile(member)
                    if nested_zip_file is None:
                        continue

                    with tempfile.NamedTemporaryFile(delete=False) as temp_zip_file:
                        while True:
                            chunk = nested_zip_file.read(1024 * 1024)
                            if not chunk:
                                break
                            temp_zip_file.write(chunk)
                        temp_zip_path = temp_zip_file.name

                    nested_file_path = check_zip_contains_file(temp_zip_path, file_to_check, False, nested=True, is_recursive=True)
                    if nested_file_path:
                        if not is_recursive:
                            debug(f"Found: {member.name}/{nested_file_path}\n")
                        os.remove(temp_zip_path)
                        return f'{member.name}/{nested_file_path}'

                    # Clean up the temporary zip file
                    os.remove(temp_zip_path)
            debug(f"File {file_to_check} was NOT found\n")
            return ''
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while check_tar_contains_file.")
        traceback.print_exc()
        return ''


# ============================================================================
#                               Function get_zip_file_list
# ============================================================================
def get_zip_file_list(zip_file_path):
    try:
        with zipfile.ZipFile(zip_file_path, 'r') as zip_file:
            file_list = zip_file.namelist()
        return file_list
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while getting sip file list.")
        traceback.print_exc()


# ============================================================================
#                               Function get_filenames_in_dir
# ============================================================================
def get_filenames_in_dir(directory, isFile = False):
    # sourcery skip: inline-immediately-returned-variable, list-comprehension
    if not directory:
        return
    if isFile:
        dir_path = os.path.dirname(directory)
    else:
        dir_path = directory
    file_names = []
    for file in os.listdir(dir_path):
        if os.path.isfile(os.path.join(dir_path, file)):
            file_names.append(file)
    return file_names


# ============================================================================
#                               Function find_file_by_prefix
# ============================================================================
def find_file_by_prefix(directory, prefix):
    for filename in os.listdir(directory):
        if filename.startswith(prefix):
            return os.path.join(directory, filename)
    return None


# ============================================================================
#                               Function get_ui_coordinates
# ============================================================================
def get_ui_cooridnates(xmlfile, search):
    with open(xmlfile, "r", encoding='ISO-8859-1', errors="replace") as fin:
        data = fin.read()
    regex = re.compile(rf'{search}.*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]".+')

    m = re.findall(regex, data)
    if m:
        debug(f"Found Bounds: {m[0][0]} {m[0][1]} {m[0][2]} {m[0][3]}")
        x = int((int(m[0][0]) + int(m[0][2])) / 2)
        y = int((int(m[0][1]) + int(m[0][3])) / 2)
        debug(f"Click Coordinates: {x} {y}")
        return f"{x} {y}"


# ============================================================================
#                               Function get_playstore_user_coords
# ============================================================================
def get_playstore_user_coords(xmlfile):
    with open(xmlfile, "r", encoding='ISO-8859-1', errors="replace") as fin:
        xml_content = fin.read()

    # Find the position of "Voice Search"
    user_search_position = xml_content.find('Voice Search')

    # Check if "Voice Search" is found
    if user_search_position == -1:
        # Fallback to old version.
        user_search_position = xml_content.find('Show notifications and offers')

    if user_search_position != -1:
        node = xml_content.find('/node', user_search_position)

        if node != -1:
            bounds_pos = xml_content.find('bounds=', node)

            if bounds_pos != -1:
                value_start_pos = xml_content.find('"', bounds_pos) + 1
                value_end_pos = xml_content.find('"', value_start_pos)
                bounds = xml_content[value_start_pos:value_end_pos]

                bounds_values = re.findall(r'\d+', bounds)
                x = (int(bounds_values[0]) + int(bounds_values[2])) // 2
                y = (int(bounds_values[1]) + int(bounds_values[3])) // 2

                debug(f"Found Bounds: {bounds}")
                debug(f"Click Coordinates: {x} {y}")
                return f"{x} {y}"


# ============================================================================
#                               Function extract_sha1
# ============================================================================
def extract_sha1(binfile, length=8):
    with open(binfile, 'rb') as f:
        s = f.read()
        # Find SHA1=
        pos = s.find(b'\x53\x48\x41\x31\x3D')
        # Move to that location
        if pos != -1:
            # move to 5 characters from the found position
            f.seek(pos + 5, 0)
            # read length bytes
            byte_string = f.read(length)
            # convert byte string to hex string
            hex_string = binascii.hexlify(byte_string).decode('ascii')
            # convert hex string to ASCII string
            ascii_string = binascii.unhexlify(hex_string).decode('ascii', errors='replace')
            # replace non-decodable characters with ~
            ascii_string = ascii_string.replace('\ufffd', '~')
            # replace non-printable characters with !
            ascii_string = ''.join(['!' if ord(c) < 32 or ord(c) > 126 else c for c in ascii_string])
            return ascii_string
        else:
            return None


# ============================================================================
#                               Function compare_sha1
# ============================================================================
def compare_sha1(SHA1, Extracted_SHA1) -> float | None:
    try:
        if len(SHA1) != len(Extracted_SHA1):
            print("⚠️ Warning!: The SHA1 values have different lengths")
            return 0
        else:
            num_match = 0
            max_shift = 4  # Maximum allowed shift

            for i in range(len(SHA1)):
                if SHA1[i] == Extracted_SHA1[i]:
                    num_match += 1
                else:
                    shift_count = 0
                    j = 1
                    while j <= max_shift:
                        # Check if there is a match within the allowed shift range
                        if i + j < len(SHA1) and SHA1[i] == Extracted_SHA1[i + j]:
                            num_match += 1
                            shift_count = j
                            break
                        elif i - j >= 0 and SHA1[i] == Extracted_SHA1[i - j]:
                            num_match += 1
                            shift_count = -j
                            break
                        j += 1

                    # Adjust the position for the next iteration based on the shift count
                    i += shift_count

            # return confidence level
            return num_match / len(SHA1)
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while comparing sha1.")
        traceback.print_exc()


# ============================================================================
#                               Function extract_fingerprint
# ============================================================================
def extract_fingerprint(binfile):
    try:
        with open(binfile, 'rb') as f:
            s = f.read()
            # Find fingerprint=
            pos = s.find(b'\x66\x69\x6E\x67\x65\x72\x70\x72\x69\x6E\x74')
            # Move to that location
            if pos == -1:
                return None
            # move to 12 characters from the found position
            f.seek(pos + 12, 0)
            # read 65 bytes
            byte_string = f.read(65)
            # convert byte string to hex string
            hex_string = binascii.hexlify(byte_string).decode('ascii')
            # convert hex string to ASCII string
            ascii_string = binascii.unhexlify(hex_string).decode('ascii', errors='replace')
            # replace non-decodable characters with ~
            ascii_string = ascii_string.replace('\ufffd', '~')
            # replace non-printable characters with !
            ascii_string = ''.join(['!' if ord(c) < 32 or ord(c) > 126 else c for c in ascii_string])
            return ascii_string
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while extracting fingerprint.")
        traceback.print_exc()


# ============================================================================
#                               Function debug
# ============================================================================
def debug(message):
    if get_verbose():
        print(f"debug: {message}", flush=True)


# ============================================================================
#                               Function print_user_interaction_message
# ============================================================================
def print_user_interaction_message(mode):
    message = f'''
\n%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
Programmatic reboot to mode {mode} is failing.
There could be several reasons for this.
- Your device bootloader is locked.
- The device / platform tools does not support this option.
- Your phone is not connected / detected.

Is your device is waiting for interaction? if so perform the actions manually.
- Using volume keys, scroll up and down and select the proper option.
- Press the power button to apply.
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%\n
'''
    print(message)


# ============================================================================
#                               Function md5
# ============================================================================
def md5(fname) -> str:
    try:
        hash_md5 = hashlib.md5()
        with open(fname, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error computing md5.")
        traceback.print_exc()
        return "NA Error"


# ============================================================================
#                               Function json_hexdigest
# ============================================================================
def json_hexdigest(json_string):
    # Convert the JSON string to a dictionary to eliminate space being a factor
    dictionary = json5.loads(json_string)

    # Convert the dictionary to a JSON string with sorted keys to keep them consistent
    sorted_json_string = json.dumps(dictionary, sort_keys=True)

    # Create a hash object using md5
    hash_object = hashlib.md5()

    # Update the hash object with the sorted JSON string
    hash_object.update(sorted_json_string.encode('utf-8'))

    # Get the hexadecimal representation of the hash
    return hash_object.hexdigest()


# ============================================================================
#                               Function sha1
# ============================================================================
def sha1(fname) -> str:
    try:
        if not fname or not os.path.exists(fname):
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: File [{fname}] does not exist, cannot compute sha1")
            return "NA Error"
        hash_sha1 = hashlib.sha1()
        with open(fname, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_sha1.update(chunk)
        return hash_sha1.hexdigest()
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while computing sha1")
        traceback.print_exc()
        return "NA Error"


# ============================================================================
#                               Function sha256
# ============================================================================
def sha256(fname) -> str:
    try:
        hash_sha256 = hashlib.sha256()
        with open(fname, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_sha256.update(chunk)
                # wx.Yield()  # Yield to the GUI to keep it responsive
        return hash_sha256.hexdigest()
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while computing sha256")
        traceback.print_exc()
        return "NA Error"


# ============================================================================
#                               Function unpack_lz4
# ============================================================================
def unpack_lz4(source, dest):
    try:
        with open(source, 'rb') as file:
            compressed_data = file.read()
        decompressed_data = lz4.frame.decompress(compressed_data)
        with open(dest, 'wb') as file:
            file.write(decompressed_data)
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while unpacking lz4")
        traceback.print_exc()


# ============================================================================
#                               Function create_boot_tar
# ============================================================================
def create_boot_tar(dir, source='boot.img', dest='boot.tar'):
    original_dir = os.getcwd()
    try:
        os.chdir(dir)
        with tarfile.open(dest, 'w', format=tarfile.GNU_FORMAT) as tar:
            tar.add(source, arcname=source)
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while creating boot.tar")
        traceback.print_exc()
    finally:
        os.chdir(original_dir)


# ============================================================================
#                               Function get_batch_code_page
# ============================================================================
def get_batch_code_page(config=None) -> str:
    if config and getattr(config, 'force_codepage', False):
        code_page = getattr(config, 'custom_codepage', None)
        if code_page is not None and str(code_page).strip():
            return str(int(code_page))
    return str(get_system_codepage() or 65001)


# ============================================================================
#                               Function get_batch_encoding
# ============================================================================
def get_batch_encoding(code_page='65001') -> str:
    encoding = 'utf-8' if str(code_page) == '65001' else f'cp{code_page}'
    return codecs.lookup(encoding).name


# ============================================================================
#                               Function open_batch_file
# ============================================================================
def open_batch_file(file_path, code_page='65001', mode='w'):
    return open(file_path, mode, encoding=get_batch_encoding(code_page), errors='strict')


# ============================================================================
#                               Function register_batch_path
# ============================================================================
def register_batch_path(path, environment, variable_name):
    environment[variable_name] = os.fspath(path)
    return f'%{variable_name}%'


# ============================================================================
#                               Function escape_batch_comment
# ============================================================================
def escape_batch_comment(value):
    return str(value).encode('ascii', errors='backslashreplace').decode('ascii')


# ============================================================================
#                               Function get_batch_file_encoding
# ============================================================================
def get_batch_file_encoding(file_path) -> str:
    with open(file_path, 'rb') as batch_file:
        header = batch_file.read(512)
    match = re.search(rb'(?im)^\s*::\s*PixelFlasher encoding:\s*([\w-]+)', header)
    if match:
        return codecs.lookup(match.group(1).decode('ascii')).name
    return 'ISO-8859-1'


# ============================================================================
#                               Function get_code_page
# ============================================================================
def get_code_page() -> int:
    try:
        if sys.platform != "win32":
            return 0
        cp = get_system_codepage()
        if cp:
            print(f"Active code page: {cp}")
        else:
            theCmd = "chcp"
            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                # extract the code page portion
                try:
                    debug(f"CP: {res.stdout}")
                    cp = res.stdout.split(":")
                    cp = cp[1].strip()
                    cp = int(cp.replace('.',''))
                    print(f"Active code page: {cp}")
                    set_system_codepage(cp)
                except Exception:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unable to get Active code page.\n")
                    traceback.print_exc()
                    print(f"{res.stderr}")
                    print(f"{res.stdout}")
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unable to get Active code page.\n")
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while getting codepage.")
        traceback.print_exc()
    return 0


# ============================================================================
#                               Function Which
# ============================================================================
def which(program) -> str | None:
    def is_exe(fpath):
        return os.path.isfile(fpath) and os.access(fpath, os.X_OK)

    fpath, fname = os.path.split(program)
    if fpath:
        if is_exe(program):
            return program
    else:
        for path in os.environ["PATH"].split(os.pathsep):
            exe_file = os.path.join(path, program)
            if is_exe(exe_file):
                return exe_file

    return None


# ============================================================================
#                               Function remove_quotes
# ============================================================================
def remove_quotes(string) -> str:
    if string and string.startswith('"') and string.endswith('"'):
        # Remove existing double quotes
        string = string[1:-1]
    return string


# ============================================================================
#                               Function create_support_zip
# ============================================================================
def create_support_zip():
    try:
        print(f"\nℹ️ {datetime.now():%Y-%m-%d %H:%M:%S} Creating support.zip file ...")
        config_path = get_config_path()
        sys_config_path = get_sys_config_path()
        config = get_config()
        tmp_dir_full = os.path.join(config_path, 'tmp')
        support_dir_full = os.path.join(config_path, 'support')
        support_zip = os.path.join(tmp_dir_full, 'support.zip')
        temp_dir = tempfile.gettempdir()

        # if a previous support dir exist delete it along with support.zip
        if os.path.exists(support_dir_full):
            debug("Deleting old support files ...")
            delete_all(support_dir_full)
        if os.path.exists(support_zip):
            debug("Deleting old support.zip ...")
            os.remove(support_zip)

        # create support folder if it does not exist
        if not os.path.exists(support_dir_full):
            os.makedirs(support_dir_full, exist_ok=True)

        # copy the default PixelFlasher.json to tmp\support folder
        to_copy = os.path.join(sys_config_path, 'PixelFlasher.json')
        if os.path.exists(to_copy):
            debug(f"Copying {to_copy} to {support_dir_full}")
            shutil.copy(to_copy, support_dir_full, follow_symlinks=True)

        # copy the loaded config json if it is different
        current_config = get_config_file_path()
        if to_copy != current_config and current_config:
            filename = ntpath.basename(current_config)
            folder = os.path.dirname(current_config)
            if filename.lower() == "pixelflasher.json":
                filename = "PixelFlasher_Custom.json"
            custom_config_file = os.path.join(folder, filename)
            debug(f"Copying {custom_config_file} to {support_dir_full}")
            shutil.copy(current_config, os.path.join(support_dir_full, filename), follow_symlinks=True)

        # copy PixelFlasher.db to tmp\support folder
        to_copy = os.path.join(sys_config_path, get_pf_db())
        if os.path.exists(to_copy):
            debug(f"Copying {to_copy} to {support_dir_full}")
            shutil.copy(to_copy, support_dir_full, follow_symlinks=True)

        # copy labels.json to tmp\support folder
        to_copy = os.path.join(config_path, 'labels.json')
        if os.path.exists(to_copy):
            debug(f"Copying {to_copy} to {support_dir_full}")
            shutil.copy(to_copy, support_dir_full, follow_symlinks=True)

        # copy logs to support folder
        to_copy = os.path.join(config_path, 'logs')
        logs_dir = os.path.join(support_dir_full, 'logs')
        if os.path.exists(to_copy):
            debug(f"Copying {to_copy} to {support_dir_full}")
            shutil.copytree(to_copy, logs_dir)

        # copy puml to support folder
        to_copy = os.path.join(config_path, 'puml')
        puml_dir = os.path.join(support_dir_full, 'puml')
        if os.path.exists(to_copy):
            debug(f"Copying {to_copy} to {support_dir_full}")
            shutil.copytree(to_copy, puml_dir)

        # create directory/file listing
        if sys.platform == "win32":
            theCmd = f"dir /s /b \"{config_path}\" > \"{os.path.join(support_dir_full, 'files.txt')}\""
        else:
            theCmd = f"ls -lRgn \"{config_path}\" > \"{os.path.join(support_dir_full, 'files.txt')}\""
        debug(f"{theCmd}")
        res = run_shell(theCmd)

        # sanitize json
        file_path = os.path.join(support_dir_full, 'PixelFlasher.json')
        if os.path.exists(file_path) and config.sanitize_support_files:
            sanitize_file(file_path)
        # sanitize files.txt
        file_path = os.path.join(support_dir_full, 'files.txt')
        if os.path.exists(file_path) and config.sanitize_support_files:
            sanitize_file(file_path)

        # for each file in logs, sanitize
        if config.sanitize_support_files:
            for filename in os.listdir(logs_dir):
                file_path = os.path.join(logs_dir, filename)
                if os.path.exists(file_path):
                    sanitize_file(file_path)

            # for each file in logs, sanitize
            for filename in os.listdir(puml_dir):
                file_path = os.path.join(puml_dir, filename)
                if os.path.exists(file_path):
                    sanitize_file(file_path)

        # sanitize db
        file_path = os.path.join(support_dir_full, get_pf_db())
        if os.path.exists(file_path) and config.sanitize_support_files:
            sanitize_db(file_path)

        # create symmetric key
        session_key = Fernet.generate_key()

        # zip support folder
        debug(f"Zipping {support_dir_full} ...")
        zip_file_path = shutil.make_archive(support_dir_full, 'zip', support_dir_full)

        # delete support folder
        if not config.keep_temporary_support_files:
            delete_all(support_dir_full)

        # encrypt support.zip with session key
        symmetric_cipher = Fernet(session_key)
        with open(zip_file_path, 'rb') as f:
            encrypted_data = symmetric_cipher.encrypt(f.read())
        encrypted_zip_file_path = zip_file_path + '.pf'
        with open(encrypted_zip_file_path, 'wb') as f:
            f.write(encrypted_data)

        # delete unencrypted support.zip
        os.remove(zip_file_path)

        # encrypt session key with RSA public key
        encrypted_session_key_path = os.path.join(tmp_dir_full, 'pf.dat')
        encrypt_sk(session_key=session_key, output_file_name=encrypted_session_key_path, public_key=None)

        # zip encrypted support.zip and session key
        final_zip_file_path = zip_file_path
        with zipfile.ZipFile(final_zip_file_path, 'w') as final_zip:
            final_zip.write(encrypted_zip_file_path, arcname='support.pf')
            final_zip.write(encrypted_session_key_path, arcname='pf.dat')

        # delete encrypted support.zip and session key
        os.remove(encrypted_zip_file_path)
        os.remove(encrypted_session_key_path)

    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while creating support.zip.")
        traceback.print_exc()


# ============================================================================
#                               Function sanitize_filename
# ============================================================================
def sanitize_filename(filepath) -> str | None:
    try:
        # Check if the file exists
        if not os.path.exists(filepath):
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: File {filepath} does not exist.")
            return None

        filename = os.path.basename(filepath)
        suspect_chars = '<>:"|?*()&;'

        # Check if filename needs sanitization
        if not any(char in filename for char in suspect_chars):
            return filepath

        # Create sanitized filename by replacing suspect chars with underscore
        sanitized_filename = filename
        for char in suspect_chars:
            sanitized_filename = sanitized_filename.replace(char, '_')

        # Copy the original file to a temp location with the sanitized name
        temp_filepath = os.path.join(tempfile.gettempdir(), sanitized_filename)
        shutil.copy2(filepath, temp_filepath)
        return temp_filepath

    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while sanitizing filepath {filepath}")
        traceback.print_exc()
        return None


# ============================================================================
#                               Function sanitize_file
# ============================================================================
def sanitize_file(filename) -> str:
    try:
        debug(f"Sanitizing {filename} ...")
        with contextlib.suppress(Exception):
            with open(filename, "rt", encoding='ISO-8859-1', errors="replace") as fin:
                data = fin.read()
            data = re.sub(r'(\\Users\\+)(?:.*?)(\\+)', r'\1REDACTED\2', data, flags=re.IGNORECASE)
            data = re.sub(r'(\/Users\/+)(?:.*?)(\/+)', r'\1REDACTED\2', data, flags=re.IGNORECASE)
            data = re.sub(r'(\"device\":\s+)(\"\w+?\")', r'\1REDACTED', data, flags=re.IGNORECASE)
            data = re.sub(r'(device\sid:\s+)(\w+)', r'\1REDACTED', data, flags=re.IGNORECASE)
            data = re.sub(r'(device:\s+)(\w+)', r'\1REDACTED', data, flags=re.IGNORECASE)
            data = re.sub(r'(device\s+\')(\w+)', r'\1REDACTED', data, flags=re.IGNORECASE)
            data = re.sub(r'(\(usb\)\s+)(\w+)', r'\1REDACTED', data, flags=re.IGNORECASE)
            data = re.sub(r'(superkey:\s+)(\w+)', r'\1REDACTED', data, flags=re.IGNORECASE)
            data = re.sub(r'(./boot_patch.sh\s+)(\w+)', r'\1REDACTED', data, flags=re.IGNORECASE)
            data = re.sub(r'(Rebooting device\s+)(\w+)', r'\1REDACTED', data, flags=re.IGNORECASE)
            data = re.sub(r'(Flashing device\s+)(\w+)', r'\1REDACTED', data, flags=re.IGNORECASE)
            data = re.sub(r'(waiting for\s+)(\w+)', r'\1REDACTED', data, flags=re.IGNORECASE)
            data = re.sub(r'(Serial\sNumber\.+\:\s+)(\w+)', r'\1REDACTED', data, flags=re.IGNORECASE)
            data = re.sub(r'(fastboot(.exe)?\"? -s\s+)(\w+)', r'\1REDACTED', data, flags=re.IGNORECASE)
            data = re.sub(r'(adb(.exe)?\"? -s\s+)(\w+)', r'\1REDACTED', data, flags=re.IGNORECASE)
            data = re.sub(r'(\S\  \((?:adb|f\.b|rec|sid)\)   )(.+?)(\s+.*)', r'\1REDACTED\3', data, flags=re.IGNORECASE)
            data = re.sub(r'(?<=List of devices attached\n)((?:\S+[ \t]+(?:device|recovery|sideload|rescue|unauthorized|offline)[^\n]*\n)+)', lambda m: re.sub(r'^(\S+)([ \t]+(?:device|recovery|sideload|rescue|unauthorized|offline)\b)', r'REDACTED\2', m.group(0), flags=re.MULTILINE), data, flags=re.MULTILINE)
            data = re.sub(r'(?<=Stdout: )(\S+)([ \t]+fastboot\b)', r'REDACTED\2', data)
            data = re.sub(r'^(\S+)(\tfastboot\b|[ ]{2,}fastboot\b)', r'REDACTED\2', data, flags=re.MULTILINE)
            with open(filename, "wt", encoding='ISO-8859-1', errors="replace") as fin:
                fin.write(data)
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while sanitizing {filename}")
        traceback.print_exc()
    return ""


# ============================================================================
#                               Function sanitize_db
# ============================================================================
def sanitize_db(filename) -> str:
    try:
        debug(f"Sanitizing {filename} ...")
        con = sl.connect(filename)
        con.execute("PRAGMA secure_delete = ON;")
        cursor = con.cursor()
        with con:
            data = con.execute("SELECT id, file_path FROM BOOT")
            for row in data:
                id = row[0]
                file_path = row[1]
                if sys.platform == "win32":
                    file_path_sanitized = re.sub(r'(\\Users\\+)(?:.*?)(\\+)', r'\1REDACTED\2', file_path, flags=re.IGNORECASE)
                else:
                    file_path_sanitized = re.sub(r'(\/Users\/+)(?:.*?)(\/+)', r'\1REDACTED\2', file_path, flags=re.IGNORECASE)
                cursor.execute("Update BOOT set file_path = ? where id = ?", (file_path_sanitized, id,))
                con.commit()
        with con:
            data = con.execute("SELECT id, file_path FROM PACKAGE")
            for row in data:
                id = row[0]
                file_path = row[1]
                if sys.platform == "win32":
                    file_path_sanitized = re.sub(r'(\\Users\\+)(?:.*?)(\\+)', r'\1REDACTED\2', file_path, flags=re.IGNORECASE)
                else:
                    file_path_sanitized = re.sub(r'(\/Users\/+)(?:.*?)(\/+)', r'\1REDACTED\2', file_path, flags=re.IGNORECASE)
                cursor.execute("Update PACKAGE set file_path = ? where id = ?", (file_path_sanitized, id,))
                con.commit()
        # Wipe the Write-Ahead log data
        con.execute("VACUUM;")
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while sanitizing db {filename}.")
        traceback.print_exc()
    return ""


# ============================================================================
#                               Function encrypt_file
# ============================================================================
def encrypt_sk(session_key, output_file_name, public_key=None):
    try:
        if public_key is None:
            public_key = serialization.load_pem_public_key(
                b"""-----BEGIN PUBLIC KEY-----
                MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAj/OLsTAnmLVDR0tpTCEF
                TrEi0touCGRCRPmScmZpyY0+b+Iv52gFJMmYaqC+HUbd3F9tdLWFwWmRFSYXFXaV
                STb1F8DbG+dqWMTG6HtilVl8yfX/ihftlfl/Zj6mtMj3BmMNe475GohwZTdfXXkF
                hPRxrx2WIVlzrZAozVdfLCj6o7iCq27Wbsuis7x5LtlM5ojraK7lYPMlCXigR+2N
                VDsaAzCaYZAxn2YXNrtLRcmwsRxEH1YnJgQiH7CqJz8w10ArkOxvZ/vbLq3Yrokd
                JPcPqPWn9Zu0Rb9q3U42ghuO7f5Laqt0ANf4nHaMK+Q3sWZvf/rVpOIlrLVCaa/H
                swIDAQAB
                -----END PUBLIC KEY-----""",
                backend=default_backend()
            )

        encrypted_session_key = cast('Any', public_key).encrypt(
            session_key,
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None
            )
        )

        with open(output_file_name, 'wb') as f:
            f.write(encrypted_session_key)
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an in function encrypt_sk")
        traceback.print_exc()


# ============================================================================
#                               Function purge
# ============================================================================
# This function delete multiple files matching a pattern
def purge(dir, pattern):
    for f in os.listdir(dir):
        if re.search(pattern, f):
            os.remove(os.path.join(dir, f))


# ============================================================================
#                               Function delete_all
# ============================================================================
# This function delete multiple files matching a pattern
def delete_all(dir):
    for filename in os.listdir(dir):
        file_path = os.path.join(dir, filename)
        try:
            if os.path.isfile(file_path) or os.path.islink(file_path):
                os.unlink(file_path)
            elif os.path.isdir(file_path):
                shutil.rmtree(file_path)
        except Exception as e:
            print(f"Failed to delete {file_path}. Reason: {e}")
            traceback.print_exc()


# ============================================================================
#                               Function get_size_from_url
# ============================================================================
def get_size_from_url(url):
    try:
        response = requests.head(url, allow_redirects=True, timeout=10)
        if 'Content-Length' in response.headers:
            file_size = int(response.headers['Content-Length'])
            debug(f"Size of {url} is {file_size} bytes")
            return file_size
        else:
            debug("Could not determine file size from headers")
            return None
    except Exception as e:
        print(f"Error getting file size: {e}")
        return None


# ============================================================================
#                               Function check_module_update
# ============================================================================
def _http_get_quiet(url, headers=None, timeout=8):
    """Quiet, thread-safe GET with SSL verification fallback (no stdout prints or wx calls)."""
    try:
        return requests.get(url, headers=headers or {}, timeout=timeout)
    except requests.exceptions.SSLError:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", urllib3.exceptions.InsecureRequestWarning)
                return requests.get(url, headers=headers or {}, timeout=timeout, verify=False)
        except Exception:
            return 'ERROR'
    except Exception:
        return 'ERROR'


def check_module_update(url, interactive=True, quiet=False, timeout=8, skiplist_urls=None):
    try:
        skiplist = get_skip_urls_file_path()
        if skiplist_urls is None:
            skiplist_urls = set()
            if os.path.exists(skiplist):
                with open(skiplist, 'r', encoding='ISO-8859-1', errors="replace") as f:
                    skiplist_urls = set(f.read().splitlines())
        if url in skiplist_urls:
            if not quiet:
                print(f"\nℹ️ {datetime.now():%Y-%m-%d %H:%M:%S} Skipping update check for {url}")
            return None
        payload = {}
        headers = {
            'Content-Type': "application/json"
        }
        if quiet:
            response = _http_get_quiet(url, headers=headers, timeout=timeout)
        else:
            response = request_with_fallback(method='GET', url=url, headers=headers, data=payload)
        if response != 'ERROR':
            if response.status_code == 404:
                if not quiet:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Module update not found for URL: {url}")
                return None
            with contextlib.suppress(Exception):
                data = response.json()
                mu = ModuleUpdate(url)
                setattr(mu, 'version', data['version'])
                setattr(mu, 'versionCode', data['versionCode'])
                setattr(mu, 'zipUrl', data['zipUrl'])
                setattr(mu, 'changelog', data.get('changelog', ''))
                if mu.changelog:
                    cl_resp = _http_get_quiet(mu.changelog, headers={}, timeout=timeout) if quiet else request_with_fallback(method='GET', url=mu.changelog, headers={}, data=payload)
                    if not isinstance(cl_resp, str):
                        setattr(mu, 'changelog', cl_resp.text)
                return mu
            if not quiet:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Module update URL has issues, inform the module author: {url}")
            can_prompt = interactive and _is_main_thread()
            if can_prompt:
                dlg = wx.MessageDialog(None, _("Module update URL has issues, inform the module author: %s\nDo you want to skip checking updates for this module?") % url, _("Error"), wx.YES_NO | wx.ICON_ERROR)
                result = dlg.ShowModal()
                if result == wx.ID_YES:
                    # add url to a list of failed urls
                    with open(skiplist, 'a') as f:
                        f.write(url + '\n')
                    print(f"\nℹ️ {datetime.now():%Y-%m-%d %H:%M:%S} Added {url} to update check skip list.")
            return None
        return None
    except Exception as e:
        if not quiet:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during getUpdateDetails url: {url} processing")
            traceback.print_exc()
        return None


# ============================================================================
#                    Function check_modules_updates_parallel
# ============================================================================
def check_modules_updates_parallel(modules, max_workers=6, interactive=False, quiet=True, timeout=8) -> dict:
    """Check updateJson endpoints for a list of module objects in parallel.

    Mutates each module's `updateDetails` and `updateAvailable` in place and returns
    a summary dict with keys: 'checked', 'updates', 'skipped', 'errors'.
    """
    summary = {
        'checked': 0,
        'updates': [],
        'skipped': [],
        'errors': [],
    }
    if not modules:
        return summary

    skiplist_urls = set()
    with contextlib.suppress(Exception):
        skiplist = get_skip_urls_file_path()
        if skiplist and os.path.exists(skiplist):
            with open(skiplist, 'r', encoding='ISO-8859-1', errors="replace") as f:
                skiplist_urls = set(f.read().splitlines())

    targets = []
    for m in modules:
        url = getattr(m, 'updateJson', '') or ''
        if not url:
            continue
        if url in skiplist_urls:
            summary['skipped'].append((m, url))
            continue
        targets.append(m)

    if not targets:
        return summary

    def _check_one(module):
        url = module.updateJson
        details = check_module_update(
            url,
            interactive=interactive,
            quiet=quiet,
            timeout=timeout,
            skiplist_urls=skiplist_urls,
        )
        return module, details

    workers = max(1, min(len(targets), max_workers))
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [executor.submit(_check_one, m) for m in targets]
        for future in concurrent.futures.as_completed(futures):
            try:
                module, details = future.result()
                summary['checked'] += 1
                setattr(module, 'updateDetails', details)
                setattr(module, 'updateAvailable', False)
                if details is None:
                    setattr(module, 'updateIssue', True)
                    summary['errors'].append((module, module.updateJson))
                else:
                    setattr(module, 'updateIssue', False)
                    with contextlib.suppress(Exception):
                        if module.versionCode and details.versionCode and int(details.versionCode) > int(module.versionCode):
                            module.updateAvailable = True
                            summary['updates'].append(module)
            except Exception as e:
                summary['errors'].append((None, str(e)))

    return summary


# ============================================================================
#                               Function get_free_space
# ============================================================================
def get_free_space(path='') -> int:
    try:
        path_to_check = path or tempfile.gettempdir()
        path_to_check = os.path.realpath(path_to_check)

        total, used, free = shutil.disk_usage(path_to_check)

        debug(f"Path: {path_to_check} - Total: {round(total / (1024 ** 3), 2)} GB, Used: {round(used / (1024 ** 3), 2)} GB, Free: {round(free / (1024 ** 3), 2)} GB")

        return int(round(free / (1024 ** 3)))
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while getting free space.")
        traceback.print_exc()
    return 0


# ============================================================================
#                               Function get_free_memory
# ============================================================================
def get_free_memory() -> tuple[int, int]:
    memory = psutil.virtual_memory()
    free_memory = memory.available
    total_memory = memory.total
    return free_memory, total_memory


# ============================================================================
#                               Function format_memory_size
# ============================================================================
def format_memory_size(size_bytes) -> str:
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024
    return ""


# ============================================================================
#                               Function parse_device_list_html
# ============================================================================
def parse_device_list_html(ul_content):
    """
    Parse HTML ul content of device names and return both model_list and product_list.

    Args:
        ul_content (str or Tag): HTML ul element with device names, can be a string or BeautifulSoup Tag

    Returns:
        tuple: (model_list, product_list)
    """

    device_data = get_android_devices()
    # Create reverse lookup from display name to codename
    device_to_product = {}
    for product, info in device_data.items():
        device_to_product[info['device'].lower()] = product

    li_items = []

    # Check if ul_content is a BeautifulSoup Tag
    if hasattr(ul_content, 'find_all'):
        # It's a BeautifulSoup Tag, use find_all to extract list items
        li_tags = ul_content.find_all('li')
        li_items = [li.get_text() for li in li_tags]
    else:
        # It's a string, use regex to extract list items
        li_pattern = r'<li>(.*?)</li>'
        li_items = re.findall(li_pattern, ul_content)

    model_list = []
    product_list = []

    for item in li_items:
        # Handle different list item formats
        parts = []

        # Example: "Pixel 9, 9 Pro, 9 Pro XL, and 9 Pro Fold" should be split into 4 devices
        if ',' in item and ('and' in item or '&' in item):
            # Split by commas first
            comma_parts = [p.strip() for p in item.split(',')]
            # Last part might contain "and" or "&"
            last_part = comma_parts.pop()
            if ' and ' in last_part:
                and_parts = last_part.split(' and ')
            elif 'and ' in last_part:
                and_parts = last_part.split('and ')
            elif ' & ' in last_part:
                and_parts = last_part.split(' & ')
            elif '& ' in last_part:
                and_parts = last_part.split('& ')
            else:
                and_parts = [last_part]
            # Remove empty parts from and_parts
            and_parts = [part for part in and_parts if part.strip()]
            # Combine comma parts with and parts
            parts = comma_parts + and_parts

        # Example: "Pixel 6 and 6 Pro" - no commas but has "and"
        elif ' and ' in item or ' & ' in item:
            if ' and ' in item:
                and_parts = item.split(' and ')
            else:
                and_parts = item.split(' & ')

            # Remove empty parts from and_parts
            and_parts = [part for part in and_parts if part.strip()]
            parts = and_parts

        # Simple case example "Pixel 6a" and nothing else.
        else:
            parts = [item]

        # Process all parts to add to model and product lists
        for part in parts:
            part = part.strip()

            # Handle missing 'Pixel' like "9 Pro" -> "Pixel 9 Pro"
            if not part.lower().startswith("pixel"):
                # Find the prefix from the last full device name
                for i in range(len(model_list) - 1, -1, -1):
                    prev_model = model_list[i]
                    if prev_model.lower().startswith("pixel"):
                        prefix = prev_model.split(' ')[0]  # Example: "Pixel"
                        part = f"{prefix} {part}"
                        break

            # Add to model list
            model_list.append(part)

            # Find matching product name
            device_name = part.lower()
            product = None

            # Try exact match
            if device_name in device_to_product:
                product = device_to_product[device_name]
            else:
                # Try partial match for cases like "Pixel 6" -> "Google Pixel 6"
                for display_name, prod_name in device_to_product.items():
                    if device_name in display_name or display_name.endswith(device_name):
                        product = prod_name
                        break

            if product:
                product_list.append(f"{product}_beta")
            else:
                # Fallback for unrecognized devices as UNKNOWN
                print(f"\n⚠️ {datetime.now():%Y-%m-%d %H:%M:%S} WARNING! Could not find product name for {part}")
                product_list.append(f"UNKNOWN")

    return model_list, product_list


# ============================================================================
#                 Function get_gsi_data
# ============================================================================
def get_gsi_data(force_version=None, latest_version_url=None) -> tuple[BetaData | None, bool | None, str | None]:
    try:
        error = False
        # URLs
        gsi_url = "https://developer.android.com/topic/generic-system-image/releases"
        debug(f"Fetching GSI data from {gsi_url} ...")

        # Fetch GSI HTML
        response = request_with_fallback('GET', gsi_url)
        if response == 'ERROR' or response.status_code != 200:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to fetch GSI HTML")
            return None, False, None
        gsi_html = response.text

        # Parse GSI HTML
        soup = BeautifulSoup(gsi_html, 'html.parser')

        force_version_norm = None
        if force_version:
            force_version_norm = str(force_version).replace('/', '-').replace('\'', '-')
            id_to_find = f"android-gsi-{force_version_norm}"
            # get the position of id_to_find
            pos = gsi_html.find(id_to_find)
            if pos == -1:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: GSI version {force_version_norm} not found in HTML")
                return None, False, None
        else:
            # Latest mode: find the newest available GSI section (highest major version, then highest QPR)
            candidates = []
            for m in re.finditer(r'id=["\'](android-gsi-(\d+)(?:-qpr(\d+))?)["\']', gsi_html, re.IGNORECASE):
                gsi_id = m.group(1)
                major = int(m.group(2))
                qpr = int(m.group(3)) if m.group(3) else 0
                candidates.append((major, qpr, m.start(), gsi_id))
            if not candidates:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: No GSI versions found in HTML")
                return None, False, None
            candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
            _, _, pos, id_to_find = candidates[0]
            debug(f"Selected latest available GSI section: {id_to_find}")
        # Move to that position
        gsi_html = gsi_html[pos:]
        # Parse the HTML again with the new gsi_html
        soup = BeautifulSoup(gsi_html, 'html.parser')
        # find the first <ul> tag in the new soup
        ul_content = soup.find('ul')
        # use it to extract model_list and product_list
        model_list, product_list = parse_device_list_html(ul_content)

        # Find the anchor tag with the text 'corresponding Google Pixel builds'
        release = soup.find('a', string=lambda x: bool(x and 'corresponding Google Pixel builds' in x))
        if not release:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Release version not found")
            return None, False, None

        href = str(release.get('href', ''))
        release_version = ''
        href_parts = href.split('/')
        if len(href_parts) > 3:
            release_version = href_parts[3]
        else:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Release version not found in href")
            return None, False, None
        release_qpr = ''
        if len(href_parts) > 4:
            release_qpr = href_parts[4]
            if release_qpr == 'get':
                release_qpr = ''
        if force_version_norm:
            fetched_full = f"{release_version}-{release_qpr}" if release_qpr else release_version
            if force_version_norm.lower() not in (release_version.lower(), fetched_full.lower()):
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Fetched Release version {fetched_full} does not match requested version {force_version_norm}")

        # Find the build ID inside <code> blocks
        build_id_text = None
        security_patch_level_text = None
        google_play_services = None
        for code in soup.find_all('code'):
            code_text = code.get_text()
            if 'Build:' in code_text:
                build_id_text = code_text
                if 'Security patch level:' in code_text:
                    security_patch_level_text = code_text
                if 'Google Play Services:' in code_text:
                    google_play_services = code_text.split('Google Play Services: ')[1].split('\n')[0]
                break
        if build_id_text:
            build_id = build_id_text.split('Build: ')[1].split()[0]
            # Extract date portion from the build ID (typically in format like BP1A.250405.005.C1)
            # The date part is in the middle segment (YYMMDD format, example: 250405 for April 5, 2025)
            date_match = re.search(r'\.(\d{6})\.', build_id)
            if date_match:
                build_date_str = date_match.group(1)
                build_year = 2000 + int(build_date_str[:2])
                build_month = int(build_date_str[2:4])
                build_day = int(build_date_str[4:6])
                try:
                    build_date = datetime(build_year, build_month, build_day)
                except ValueError:
                    # Invalid date in build ID
                    print(f"\n⚠️ {datetime.now():%Y-%m-%d %H:%M:%S} WARNING: Invalid date in build ID: {build_date_str}")
                    build_date = None
            else:
                build_date = None
                print(f"\n⚠️ {datetime.now():%Y-%m-%d %H:%M:%S} WARNING: Could not extract date from build ID: {build_id}")
        else:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Build ID not found")
            return None, False, None

        if security_patch_level_text:
            security_patch_level_date = security_patch_level_text.split('Security patch level: ')[1].split('\n')[0]
            release_date = security_patch_level_text.split('Date: ')[1].split('\n')[0]
            beta_release_date = datetime.strptime(release_date, '%B %d, %Y').strftime('%Y-%m-%d')
            # verify if the beta_release_date falls correctly within the build date with a 30-day margin
            if build_date:
                published_date = datetime.strptime(beta_release_date, '%Y-%m-%d')
                delta_days = abs((published_date - build_date).days)
                if delta_days > 60:
                    print(f"\n⚠️ {datetime.now():%Y-%m-%d %H:%M:%S} WARNING: Large discrepancy between published GSI release date ({release_date}) and build ID date ({build_date.strftime('%Y-%m-%d')}). Difference: {delta_days} days")
                    error = True
            beta_expiry = datetime.strptime(beta_release_date, '%Y-%m-%d') + timedelta(weeks=6)
            beta_expiry_date = beta_expiry.strftime('%Y-%m-%d')
        else:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Security patch level date not found")
            return None, False, None

        # Find the incremental value
        incremental = None
        match = re.search(rf'{build_id}-(\d+)-', gsi_html)
        if match:
            incremental = match.group(1)
        else:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Incremental not found")
            return None, False, None

        devices = []
        table = soup.find('table')
        if table:
            # Skip the header row
            rows = table.find_all('tr')[1:]
            for row in rows:
                cols = row.find_all('td')
                # Ensure we have at least 2 columns
                if len(cols) >= 2:
                    device = cols[0].text.strip()
                    button = cols[1].find('button')
                    if button and 'data-category' in button.attrs:
                        category = button['data-category']
                        zip_filename = button.text.strip()
                        hashcode = cols[1].find('code')
                        if hashcode:
                            hashcode = hashcode.text.strip()
                        else:
                            hashcode = ""
                        devices.append({
                            'device': device,
                            'category': category,
                            'zip_filename': zip_filename,
                            'hash': hashcode,
                            'url': None  # Placeholder for URL
                        })

        # Find all hrefs and match with zip_filename
        for a_tag in soup.find_all('a', href=True):
            href = a_tag['href']
            for device in devices:
                if device['zip_filename'] in href:
                    device['url'] = href
                    break

        emulator_support = ""
        security_patch = ""
        ret_obj = BetaData(release_date, build_id, emulator_support, security_patch_level_date, google_play_services, beta_expiry_date, incremental, security_patch, devices)
        # append the model_list and product_list to ret_obj
        ret_obj.model_list = model_list
        ret_obj.product_list = product_list
        # append the release href to ret_obj
        release_href = release.get("href")
        ret_obj.release_href = release_href if isinstance(release_href, str) else None
        return ret_obj, error, f"{release_version}/{release_qpr}" if release_qpr else release_version

    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while getting GSI data.")
        traceback.print_exc()
        return None, None, None


# ============================================================================
#                 Function get_beta_links
# ============================================================================
def get_beta_links() -> tuple[BetaData | None, BetaData | None, bool | None, bool | None]:
    try:
        url_base = "https://developer.android.com/about/versions"

        # Get the latest Android version
        latest_version, latest_version_url = get_latest_android_version(None)
        ota_data = None
        factory_data = None
        if latest_version == -1:
            return None, None, False, False


        # Fetch OTA HTML
        ota_url = f"{url_base}/{latest_version}/download-ota"
        if latest_version_url:
            ota_url = f"{latest_version_url}/download-ota"
        ota_data, ota_error = get_beta_data(ota_url)

        # Fetch Factory HTML
        factory_url = f"{url_base}/{latest_version}/download"
        if latest_version_url:
            factory_url = f"{latest_version_url}/download"
        factory_data, factory_error = get_beta_data(factory_url)

        return ota_data, factory_data, ota_error, factory_error
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while getting beta links.")
        traceback.print_exc()
        return None, None, False, False


# ============================================================================
#                 Function get_telegram_factory_images
# ============================================================================
def get_telegram_factory_images(max_pages=3):
    try:
        base_url = "https://t.me/s/pixelfactoryimagestracker"
        config_path = get_config_path()
        telegram_factory_images_file = os.path.join(config_path, 'telegram_factory_images.json')

        # Load existing cached data
        cached_images = []
        cached_message_ids = set()
        cached_by_uid = {}
        if os.path.exists(telegram_factory_images_file):
            try:
                with open(telegram_factory_images_file, 'r', encoding='utf-8') as f:
                    cached_data = json.load(f)
                    cached_images = cached_data
                    debug(f"Loaded {len(cached_images)} cached factory images")
                    for image in cached_images:
                        # Create a unique identifier from device, build_id, and url
                        unique_id = f"{image.get('device', '')}|{image.get('build_id', '')}|{image.get('url', '')}"
                        cached_message_ids.add(unique_id)
                        if unique_id not in cached_by_uid:
                            cached_by_uid[unique_id] = image
            except (json.JSONDecodeError, KeyError) as e:
                debug(f"Could not load cached data: {e}, starting fresh")
                cached_images = []
                cached_message_ids = set()
                cached_by_uid = {}

        # ============================================
        # Sub Function    _extract_telegram_image_type
        # ============================================
        def _extract_telegram_image_type(msg_html: str) -> str | None:
            type_match = re.search(r'<b>Type:<\/b>\s*([^<]+)', msg_html)
            if type_match and type_match.group(1).strip():
                return type_match.group(1).strip()
            android_ver_match = re.search(r'<b>Android Version:<\/b>\s*([^<]+)', msg_html)
            release_track_match = re.search(r'<b>Release Track:<\/b>\s*([^<]+)', msg_html)
            type_parts = [
                m.group(1).strip()
                for m in (android_ver_match, release_track_match)
                if m and m.group(1).strip()
            ]
            return " ".join(type_parts) if type_parts else None

        factory_images = []
        all_message_ids = set()
        found_cached_content = False
        new_images_count = 0
        updated_cached_count = 0

        # Start with the first page
        current_url: str = base_url
        page_count = 0

        while page_count < max_pages:
            debug(f"Fetching page {page_count + 1} from Telegram channel...")

            response = requests.get(str(current_url))
            if response.status_code != 200:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to fetch URL: {current_url}")
                break

            telegram_html = response.text
            soup = BeautifulSoup(telegram_html, 'html.parser')

            # Find all message containers
            message_containers = soup.find_all('div', class_='tgme_widget_message')
            if not message_containers:
                debug(f"No more messages found on page {page_count + 1}")
                break

            page_has_new_messages = False
            page_updated_cached = 0
            for container in message_containers:
                # Get message ID to avoid duplicates
                message_id = container.get('data-post')
                if message_id in all_message_ids:
                    continue

                all_message_ids.add(message_id)

                # Find the message text within this container
                message_text_div = container.find('div', class_='tgme_widget_message_text')
                if not message_text_div:
                    continue

                # Check if we've reached content that's already in our cache
                # Create unique identifier for this message
                current_unique_id = None
                if "New Pixel Factory Image Detected" in message_text_div.get_text():
                    # Extract basic info to create unique identifier
                    msg_html = str(message_text_div)
                    device_match = re.search(r'<b>Device:<\/b>\s*([^<]+)<br', msg_html)
                    build_id_match = re.search(r'<b>Build ID:<\/b>\s*<code>([^<]+)<\/code>', msg_html)
                    link = message_text_div.find('a', href=True)

                    if device_match and link:
                        device = device_match.group(1).strip()
                        build_id = build_id_match.group(1).strip() if build_id_match else ''
                        download_url = link['href']
                        current_unique_id = f"{device}|{build_id}|{download_url}"

                        # Check if this content is already cached, but don't break yet
                        # Continue processing the rest of the page since newest entries are at the bottom
                        if current_unique_id in cached_message_ids:
                            found_cached_content = True
                            cached_entry = cached_by_uid.get(current_unique_id)
                            if cached_entry and not cached_entry.get('type'):
                                parsed_type = _extract_telegram_image_type(msg_html)
                                if parsed_type:
                                    cached_entry['type'] = parsed_type
                                    page_updated_cached += 1
                                    updated_cached_count += 1
                            debug(f"Found cached content for {device}, but continuing to process rest of page")
                            continue

                page_has_new_messages = True

                # Check if this is a factory image announcement
                if "New Pixel Factory Image Detected" in message_text_div.get_text():
                    device = None
                    image_type = None
                    build_id = None
                    download_url = None
                    msg_html = str(message_text_div)

                    # Extract device info
                    device_match = re.search(r'<b>Device:<\/b>\s*([^<]+)<br', msg_html)
                    if device_match:
                        device = device_match.group(1).strip()

                    # Extract type info
                    image_type = _extract_telegram_image_type(msg_html)

                    # Extract build ID
                    build_id_match = re.search(r'<b>Build ID:<\/b>\s*<code>([^<]+)<\/code>', msg_html)
                    if build_id_match:
                        build_id = build_id_match.group(1).strip()

                    # Extract download URL
                    link = message_text_div.find('a', href=True)
                    if link:
                        download_url = link['href']

                    # Add to the array if we have all the required fields
                    if device and download_url:
                        factory_images.append({
                            "device": device,
                            "type": image_type,
                            "build_id": build_id,
                            "url": download_url,
                            "message_id": message_id
                        })
                        new_images_count += 1

            # If we found cached content or no new messages, break (unless we are still backfilling missing cached types)
            if not page_has_new_messages and page_updated_cached == 0:
                debug(f"No new messages found on page {page_count + 1}, stopping pagination")
                break
            elif found_cached_content and new_images_count == 0 and page_updated_cached == 0:
                debug(f"Stopped fetching at page {page_count + 1} due to reaching only cached content")
                break

            # Look for "Load more" link or pagination
            next_page_url = None

            # Method 1: Look for "before" parameter in existing links
            before_links = soup.find_all('a', href=True)
            for link in before_links:
                href = str(link.get('href', ''))
                if 'before=' in href and 'pixelfactoryimagestracker' in href:
                    next_page_url = href
                    if not next_page_url.startswith('http'):
                        next_page_url = f"https://t.me{next_page_url}"
                    break

            # Method 2: If no pagination link is found, try to construct one using the oldest message ID
            if not next_page_url and message_containers:
                oldest_message = message_containers[-1]
                oldest_message_id = oldest_message.get('data-post')
                if oldest_message_id:
                    # Extract just the message number part. The value may be a
                    # BeautifulSoup AttributeValueList rather than a plain str.
                    oldest_message_id_str = str(oldest_message_id)
                    message_num = oldest_message_id_str.split('/')[-1] if '/' in oldest_message_id_str else oldest_message_id_str
                    next_page_url = f"{base_url}?before={message_num}"

            if not next_page_url:
                debug(f"No pagination link found on page {page_count + 1}, stopping")
                break

            current_url = next_page_url
            page_count += 1

            # Add a small delay to be respectful to the server
            time.sleep(1)

        # Merge new images with cached images
        # New images go first (they're newer), then cached images
        combined_images = factory_images + cached_images

        # Remove duplicates based on unique identifier while preserving order
        seen_unique_ids = set()
        deduplicated_images = []
        for image in combined_images:
            # Create unique identifier for deduplication
            unique_id = f"{image.get('device', '')}|{image.get('build_id', '')}|{image.get('url', '')}"
            if unique_id not in seen_unique_ids:
                seen_unique_ids.add(unique_id)
                deduplicated_images.append(image)

        # Sort all images by message_id in descending order (newest first)
        # Handle both regular message IDs and entries without message_id
        def sort_key(image):
            msg_id = image.get('message_id')
            if not msg_id:
                # For entries without message_id (cached entries), use a very low number
                return 0
            try:
                return int(msg_id.split('/')[-1])
            except (ValueError, AttributeError):
                return 0

        deduplicated_images.sort(key=sort_key, reverse=True)

        # Remove message_id from final output as it's just for sorting
        for image in deduplicated_images:
            image.pop('message_id', None)

        # Save merged telegram factory_images to file
        if deduplicated_images:
            with open(telegram_factory_images_file, 'w', encoding='utf-8') as f:
                json.dump(deduplicated_images, f, indent=4, ensure_ascii=False)

            if new_images_count > 0:
                debug(f"Found {new_images_count} new factory images, merged with {len(cached_images)} cached images")
                debug(f"Total {len(deduplicated_images)} factory images saved to cache")
            else:
                debug(f"No new images found, using {len(cached_images)} cached factory images")
        else:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} No factory images found in Telegram channel.")

        return deduplicated_images
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while getting Telegram factory images.")
        traceback.print_exc()
        return -1


# ============================================================================
#                 Function get_api_level
# ============================================================================
def get_api_level(android_version) -> int:
    try:
        version_data = get_android_versions()
        # Create reverse lookup from API version to Android version
        version_to_api = {}
        for api_version, info in version_data.items():
            version_to_api[info['Version'].lower()] = api_version
        api_level = version_to_api[str(android_version)]
        return int(api_level)
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get API level for Android version {android_version}")
        traceback.print_exc()
        return 0


# ============================================================================
#                 Function _get_flashstation_api_key
# ============================================================================
def _get_flashstation_api_key(session=None) -> str | None:
    try:
        http_client = session or requests
        response = http_client.get("https://flash.android.com", headers=_FLASHSTATION_PAGE_HEADERS, timeout=20)
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")
        body_tag = soup.body
        if body_tag is None:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not locate body tag on flash.android.com")
            return None

        raw_client_config = body_tag.get("data-client-config", "")
        if not raw_client_config:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Missing data-client-config attribute on flash.android.com body")
            return None

        client_config = html.unescape(str(raw_client_config))
        key_match = re.search(r"\"(AIza[0-9A-Za-z\-_]+)\"", client_config)
        if not key_match:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unable to extract key from flash.android.com")
            return None

        return key_match.group(1)
    except Exception as e:
        debug(f"Failed to retrieve Flashstation API key: {e}")
        return None


# ============================================================================
#                 Function _get_flashstation_builds_for_product
# ============================================================================
def _get_flashstation_builds_for_product(product: str, api_key: str, session=None) -> dict | None:
    try:
        if 'beta' not in product:
            product += '_beta'
        api_url = f"https://content-flashstation-pa.googleapis.com/v1/builds?key={api_key}&product={product}"
        debug(f"Querying Flashstation API: {api_url}")
        http_client = session or requests
        api_response = http_client.get(api_url, headers=_FLASHSTATION_API_HEADERS, timeout=30)
        api_response.raise_for_status()
        return api_response.json()
    except Exception as e:
        debug(f"Failed to query Flashstation builds for {product}: {e}")
        return None


# ============================================================================
#                 Function _parse_flashstation_release_version
# ============================================================================
def _parse_flashstation_release_version(build: dict) -> tuple[int, int]:
    preview = build.get("previewMetadata") or {}
    track_name = str(preview.get("releaseTrackName") or "")
    preview_id = str(preview.get("id") or "")

    major = 0
    qpr = 0
    major_match = re.search(r'\bAndroid\s+(\d+)\b', track_name, re.IGNORECASE)
    if major_match:
        major = int(major_match.group(1))
    qpr_match = re.search(r'\bQPR(\d+)\b', track_name, re.IGNORECASE) or re.search(r'(?:^|-)qpr(\d+)(?:-|$)', preview_id, re.IGNORECASE)
    if qpr_match:
        qpr = int(qpr_match.group(1))
    return major, qpr


# ============================================================================
#                 Function _match_flashstation_build
# ============================================================================
def _match_flashstation_build(builds: list[dict], force_version=None) -> dict | None:
    if not builds:
        return None

    active_betas = []
    for build in builds:
        if not isinstance(build, dict):
            continue
        preview = build.get("previewMetadata") or {}
        if not preview.get("active"):
            continue
        if preview.get("canary"):
            continue
        if not build.get("factoryImageDownloadUrl"):
            continue
        active_betas.append(build)

    if not active_betas:
        return None

    matched = active_betas
    if force_version is not None and str(force_version).strip():
        force_str = str(force_version).strip()
        structured = re.fullmatch(r'(\d+)(?:/qpr(\d+))?', force_str, re.IGNORECASE)
        if structured:
            forced_major = int(structured.group(1))
            forced_qpr = int(structured.group(2)) if structured.group(2) else None
            matched = []
            for build in active_betas:
                major, qpr = _parse_flashstation_release_version(build)
                if major != forced_major:
                    continue
                if forced_qpr is not None and qpr != forced_qpr:
                    continue
                matched.append(build)
        else:
            needle = force_str.lower()
            matched = []
            for build in active_betas:
                preview = build.get("previewMetadata") or {}
                haystack = " ".join([
                    str(preview.get("id") or ""),
                    str(preview.get("releaseTrackName") or ""),
                    str(preview.get("releaseTrackVersionName") or ""),
                    str(build.get("releaseCandidateName") or ""),
                    str(build.get("factoryImageDownloadUrl") or ""),
                ]).lower()
                if needle in haystack:
                    matched.append(build)

    if not matched:
        return None

    # ============================================
    # Sub Function                       _sort_key
    # ============================================
    def _sort_key(entry: dict):
        major, qpr = _parse_flashstation_release_version(entry)
        try:
            build_num = int(entry.get("buildId", "0"))
        except (TypeError, ValueError):
            build_num = 0
        return (major, qpr, build_num)

    matched.sort(key=_sort_key, reverse=True)
    selected = matched[0].copy()
    selected.pop("licenseText", None)
    return selected


# ============================================================================
#                 Function _get_flashstation_build_release_date
# ============================================================================
def _get_flashstation_build_release_date(build: dict, session=None) -> str:
    url = build.get("factoryImageDownloadUrl")
    if url:
        try:
            http_client = session or requests
            head_resp = http_client.head(url, allow_redirects=True, timeout=10)
            last_mod = head_resp.headers.get("Last-Modified")
            if last_mod:
                dt = parsedate_to_datetime(last_mod)
                return f"{dt.strftime('%B')} {dt.day}, {dt.year}"
        except Exception as e:
            debug(f"Could not read Last-Modified header for {url}: {e}")

    rc_name = str(build.get("releaseCandidateName") or "")
    date_match = re.search(r'\.(\d{6})\.', rc_name)
    if date_match:
        d = date_match.group(1)
        try:
            dt = datetime(2000 + int(d[:2]), int(d[2:4]), int(d[4:6]))
            return f"{dt.strftime('%B')} {dt.day}, {dt.year}"
        except ValueError:
            pass

    now = datetime.now()
    return f"{now.strftime('%B')} {now.day}, {now.year}"


# ============================================================================
#                 Function _get_flashstation_candidate_devices
# ============================================================================
def _get_flashstation_candidate_devices(ota_data=None, factory_data=None) -> list[tuple[str, str]]:
    seen: dict[str, str] = {}

    def _add_device(codename: str, display_name: str):
        code = codename.strip().lower()
        if code.endswith('_beta'):
            code = code[:-5]
        elif code.startswith('beta_'):
            code = code[5:]
        if not code:
            return
        if code not in seen:
            seen[code] = display_name.strip() or code

    for source in (ota_data, factory_data):
        if source and isinstance(source, BetaData) and getattr(source, 'devices', None):
            for dev in source.devices:
                zip_name = str(dev.get('zip_filename') or '')
                code = zip_name.split('-')[0] if zip_name else ''
                name = str(dev.get('device') or code)
                _add_device(code, name)

    try:
        config_path = get_config_path()
        if config_path:
            catalog_path = os.path.join(config_path, 'canary_miner_catalog.json')
            if os.path.exists(catalog_path):
                with open(catalog_path, 'r', encoding='utf-8') as f:
                    catalog = json.load(f)
                if isinstance(catalog, dict):
                    for section_name in ('betas', 'canaries'):
                        section = catalog.get(section_name, {})
                        if isinstance(section, dict):
                            for code, info in section.items():
                                name = info.get('name') if isinstance(info, dict) else code
                                _add_device(str(code), str(name or code))
    except Exception:
        pass

    for code, name in FLASHSTATION_DEFAULT_PIXEL_DEVICES:
        _add_device(code, name)

    return list(seen.items())


# ============================================================================
#                 Function get_flashstation_beta_data
# ============================================================================
def get_flashstation_beta_data(force_version=None, ota_data=None, factory_data=None, probe_device=None) -> tuple[BetaData | None, str | None]:
    try:
        session = requests.Session()
        api_key = _get_flashstation_api_key(session=session)
        if not api_key:
            return None, None

        candidates = _get_flashstation_candidate_devices(ota_data=ota_data, factory_data=factory_data)
        candidate_map = dict(candidates)

        probe_codenames: list[str] = []
        if probe_device and str(probe_device).strip().lower() not in ('random', 'all', '_select_'):
            probe_codenames.append(str(probe_device).strip().lower().replace('_beta', ''))
        for default_probe in ('tokay', 'caiman', 'stallion'):
            if default_probe not in probe_codenames:
                probe_codenames.append(default_probe)
        if candidates and candidates[-1][0] not in probe_codenames:
            probe_codenames.append(candidates[-1][0])

        matched_build = None
        matched_codename = None
        for code in probe_codenames:
            data = _get_flashstation_builds_for_product(code, api_key, session=session)
            if not data:
                continue
            builds = data.get("flashstationBuild", [])
            matched_build = _match_flashstation_build(builds, force_version=force_version)
            if matched_build:
                matched_codename = code
                break

        if not matched_build or not matched_codename:
            return None, None

        preview = matched_build.get("previewMetadata") or {}
        preview_id = str(preview.get("id") or "")
        track_name = str(preview.get("releaseTrackName") or "")
        version_name = str(preview.get("releaseTrackVersionName") or "")
        build_rc = str(matched_build.get("releaseCandidateName") or "")
        incremental = str(matched_build.get("buildId") or "")
        url = str(matched_build.get("factoryImageDownloadUrl") or "")

        release_date = _get_flashstation_build_release_date(matched_build, session=session)
        beta_expiry_date = ""
        try:
            rel_dt = datetime.strptime(release_date, "%B %d, %Y")
            beta_expiry_date = (rel_dt + timedelta(weeks=6)).strftime("%Y-%m-%d")
        except Exception:
            pass

        category = f"{track_name} {version_name}".strip() or "Beta"
        display_name = candidate_map.get(matched_codename, matched_codename)
        probe_entry = {
            'device': display_name,
            'category': category,
            'zip_filename': os.path.basename(urlparse(url).path),
            'hash': '',
            'url': url,
            'error': False,
        }

        major, qpr = _parse_flashstation_release_version(matched_build)
        beta_data = BetaData(
            release_date,
            build_rc,
            "",
            "",
            "",
            beta_expiry_date,
            incremental,
            "",
            [probe_entry],
        )
        beta_data.flashstation_api_key = api_key
        beta_data.flashstation_preview_id = preview_id
        beta_data.flashstation_track = track_name
        beta_data.flashstation_version_name = version_name
        beta_data.flashstation_major_version = major
        beta_data.flashstation_qpr_version = qpr
        beta_data.flashstation_candidates = candidates
        beta_data.flashstation_devices_populated = False

        version_parts = [p for p in (track_name, version_name) if p]
        version_string = " ".join(version_parts)
        if preview_id:
            version_string = f"{version_string} ({preview_id})" if version_string else preview_id
        elif not version_string:
            version_string = build_rc

        return beta_data, version_string
    except Exception as e:
        debug(f"Error probing Flashstation beta data: {e}")
        return None, None


# ============================================================================
#                 Function populate_flashstation_beta_devices
# ============================================================================
def populate_flashstation_beta_devices(flashstation_data: BetaData) -> list[dict]:
    if not flashstation_data or not isinstance(flashstation_data, BetaData):
        return []
    if getattr(flashstation_data, 'flashstation_devices_populated', False):
        return flashstation_data.devices

    api_key = getattr(flashstation_data, 'flashstation_api_key', None)
    candidates = getattr(flashstation_data, 'flashstation_candidates', None) or list(FLASHSTATION_DEFAULT_PIXEL_DEVICES)
    target_preview_id = getattr(flashstation_data, 'flashstation_preview_id', '') or ''
    target_build = flashstation_data.build or ''
    track_name = getattr(flashstation_data, 'flashstation_track', '') or ''
    version_name = getattr(flashstation_data, 'flashstation_version_name', '') or ''
    category = f"{track_name} {version_name}".strip() or "Beta"

    if not api_key:
        api_key = _get_flashstation_api_key()
        if not api_key:
            return flashstation_data.devices

    def _fetch_one(item: tuple[str, str]):
        codename, display_name = item
        data = _get_flashstation_builds_for_product(codename, api_key)
        if not data:
            return None
        builds = data.get("flashstationBuild", [])
        for build in builds:
            if not isinstance(build, dict):
                continue
            preview = build.get("previewMetadata") or {}
            if not preview.get("active") or preview.get("canary"):
                continue
            url = build.get("factoryImageDownloadUrl")
            if not url:
                continue
            pid = str(preview.get("id") or "")
            rc = str(build.get("releaseCandidateName") or "")
            if (target_preview_id and pid == target_preview_id) or (not target_preview_id and target_build and rc == target_build):
                return {
                    'device': display_name,
                    'category': category,
                    'zip_filename': os.path.basename(urlparse(url).path),
                    'hash': '',
                    'url': url,
                    'error': False,
                }
        return None

    populated: list[dict] = []
    try:
        max_workers = min(8, max(1, len(candidates)))
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            for result in executor.map(_fetch_one, candidates):
                if result:
                    populated.append(result)
    except Exception as e:
        debug(f"Error populating Flashstation beta devices: {e}")

    if populated:
        flashstation_data.devices = populated
        flashstation_data.flashstation_devices_populated = True

    return flashstation_data.devices


# ============================================================================
#                               Function get_beta_factory_object
# ============================================================================
def get_beta_factory_object(product, canary = True, active = True, latest = True):
    try:
        debug(f"Retrieving canary data for product: {product}")

        api_key = _get_flashstation_api_key()
        if not api_key:
            return None

        data = _get_flashstation_builds_for_product(product, api_key)
        if data is None:
            return None

        if not latest:
            return data

        builds = data.get("flashstationBuild", [])
        debug(f"Received {len(builds)} builds for {product}")

        filtered_builds = []
        for build in builds:
            preview = build.get("previewMetadata") or {}
            canary_flag = preview.get("canary")
            active_flag = preview.get("active")

            if canary is not None and bool(canary_flag) != bool(canary):
                continue
            if active is not None and bool(active_flag) != bool(active):
                continue

            filtered_builds.append(build)

        if not filtered_builds:
            debug("No builds matched the requested criteria")
            return None

        def build_sort_key(entry):
            build_id = entry.get("buildId", "0")
            try:
                return int(build_id)
            except (TypeError, ValueError):
                return 0

        filtered_builds.sort(key=build_sort_key, reverse=True)

        latest_build = filtered_builds[0].copy()
        latest_build.pop("licenseText", None)
        return latest_build

    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to retrieve canary URL for {product}")
        traceback.print_exc()
        return None


# ============================================================================
#                               Function find_canary_url
# ============================================================================
def find_canary_url(api_level=37):
    try:
        for i in range(9, 0, -1):
            url = f"https://dl.google.com/android/repository/sys-img/google_apis/arm64-v8a-{api_level}.0-CANARY_r{i:02d}.zip"
            #debug(f"Checking: {url}")
            response = requests.head(url, allow_redirects=True, timeout=5)
            if response.status_code == 200:
                return url
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in find_canary_url function")
        traceback.print_exc()
    return None


# ============================================================================
#                       Function get_canary_miner
# ============================================================================
def get_canary_miner(branch: str,
                        release_type: str,
                        default_selection: str | None = None,
                        device_model: str = 'random',
                        owner: str = 'Vagelis1608',
                        repo: str = 'get_the_canary_miner',
                        fetch_dates: bool = False,
                        github_token: str | None = None) -> dict | str | None | int:
    api_url = f"https://api.github.com/repos/{owner}/{repo}/git/trees/{branch}?recursive=1"

    try:
        r = requests.get(api_url, timeout=15)
        r.raise_for_status()
    except requests.exceptions.HTTPError as he:
        status = getattr(he.response, 'status_code', None)
        if status == 403:
            msg = f"ERROR: GitHub API rate limit exceeded for url: {api_url} ({he})"
            print(msg)
            return msg
        print(f"ERROR: Failed to fetch tree from GitHub: {he}")
        return f"ERROR: {he}"
    except Exception as e:
        print(f"ERROR: Failed to fetch tree from GitHub: {e}")
        return f"ERROR: {e}"

    data = r.json()
    if 'tree' not in data:
        print("ERROR: Unexpected response structure from GitHub API")
        debug(data)
        return -1

    entries = data['tree']
    prefix = release_type.rstrip('/') + '/'

    filtered = [e for e in entries if e.get('path', '').startswith(prefix)]
    if not filtered:
        msg = f"No entries found under top-level folder '{release_type}'"
        print(msg)
        return msg

    # Build per-file data structures for the selector UI
    devices = []
    for e in filtered:
        # Only consider blob entries (files). 'tree' entries are directories
        # and should not be treated as selectable files, treating them as
        # files caused folders like 'baklava' to appear as child filenames.
        if e.get('type') != 'blob':
            continue
        rel = e['path'][len(prefix):]
        if not rel:
            continue
        parts = rel.split('/')
        if len(parts) == 1:
            group = ''
            filename = parts[0]
        else:
            group = parts[0]
            filename = '/'.join(parts[1:])

        raw_url = f"https://raw.githubusercontent.com/{owner}/{repo}/refs/heads/{branch}/{quote(e['path'])}"
        devices.append({
            'device': group or release_type,
            'zip_filename': filename,
            'url': raw_url,
            'repo_path': e['path'],
        })

    # Fetch last-updated dates via GitHub commits API (optional).
    if devices and fetch_dates:
        parsed_owner = owner
        parsed_repo = repo

        def _fetch_commit_date(item):
            try:
                commits_url = f"https://api.github.com/repos/{parsed_owner}/{parsed_repo}/commits"
                r = requests.get(commits_url, params={'path': item['repo_path'], 'per_page': 1}, timeout=10)
                if r.status_code == 200:
                    data = r.json()
                    if isinstance(data, list) and data:
                        item['last_updated'] = data[0]['commit']['committer']['date'][:10]
            except Exception:
                pass

    # Print grouped tree for debug
    groups: dict[str, list[dict]] = {}
    for d in devices:
        key = d['device']
        groups.setdefault(key, []).append(d)

    # # For debug purposes, print the grouped structure
    # print(f"{release_type}\\")
    # for group in sorted(groups.keys()):
    #     print(f"  {group}\\")
    #     for item in sorted(groups[group], key=lambda x: x['zip_filename']):
    #         lu = item.get('last_updated', '')
    #         print(f"    {item['zip_filename']}\t{lu}")

    # Build a nested nodes structure and show a Tree dialog
    try:
        from factory_image_selector import show_factory_image_dialog

        # Build nodes so that subfolders (first path segment under <release_type>)
        # become grouped nodes. If there are files directly under the release
        # folder and there are also subfolders, those root-level files are placed
        # under a special "(root files)" node so they don't appear as a duplicate
        # of the release root name.
        nodes = []
        root_files = []
        subgroups: dict[str, list[dict]] = {}

        for group_name in sorted(groups.keys()):
            for f in groups[group_name]:
                # derive the path relative to the release_type prefix
                rel = f['repo_path'][len(prefix):]
                parts = rel.split('/')
                if len(parts) == 1:
                    root_files.append(f)
                else:
                    sub = parts[0]
                    subgroups.setdefault(sub, []).append(f)

        # If there are subfolders, show them as top-level child nodes.
        # If root-level files exist alongside subfolders, put them under
        # a "(root files)" node so they aren't mixed with the root label.
        if subgroups:
            for sub in sorted(subgroups.keys()):
                children = []
                for f in sorted(subgroups[sub], key=lambda x: x['zip_filename']):
                    data = {
                        'url': f['url'],
                        'repo_path': f['repo_path'],
                        'last_updated': f.get('last_updated'),
                        'filename': f['zip_filename'],
                    }
                    children.append({'label': f['zip_filename'], 'data': data})
                nodes.append({'label': sub, 'children': children})

            if root_files:
                root_children = []
                for f in sorted(root_files, key=lambda x: x['zip_filename']):
                    data = {
                        'url': f['url'],
                        'repo_path': f['repo_path'],
                        'last_updated': f.get('last_updated'),
                        'filename': f['zip_filename'],
                    }
                    root_children.append({'label': f['zip_filename'], 'data': data})
                nodes.append({'label': '(root files)', 'children': root_children})
        else:
            # No subfolders -> show root files directly under root
            for f in sorted(root_files, key=lambda x: x['zip_filename']):
                data = {
                    'url': f['url'],
                    'repo_path': f['repo_path'],
                    'last_updated': f.get('last_updated'),
                    'filename': f['zip_filename'],
                }
                nodes.append({'label': f['zip_filename'], 'data': data})

        title = _("Select a %s file") % release_type
        instruction = _("Select a file from %s to fetch") % release_type
        root_label = release_type
        selected = show_factory_image_dialog(
            None,
            title,
            instruction,
            root_label,
            nodes,
            size=(700, 600),
            download_button=False,
            geometry_key="factory_image_selector_canary_miner",
        )
        if not selected:
            return "Selection cancelled."
        else:
            if isinstance(selected, dict):
                filename = selected.get('filename')
                if filename:
                    print(f"Selected: {filename}")
                else:
                    print("Selected item (no filename)")
            else:
                print("Selected item")


        sel_url = selected.get('url') if isinstance(selected, dict) else None
        if not sel_url:
            print("No URL for selected item")
            return -1
        r = requests.get(sel_url, timeout=15)
        r.raise_for_status()
        return r.text
    except Exception as e:
        print(f"ERROR showing tree selector or fetching file: {e}")
        traceback.print_exc()
        return -1


# ============================================================================
#                 Function select_pif_device
# ============================================================================
def select_pif_device(devices_data, default_selection=None, device_type="", show_filename=True) -> tuple[str, str] | tuple[None, bool] | None:
    try:
        from device_selector import show_device_selector
        type_slug = re.sub(r"[^a-z0-9]+", "_", (device_type or "").lower()).strip("_")
        geom_key = f"device_selector_{type_slug}" if type_slug else "device_selector_pif"
        selected_device = show_device_selector(
            parent=None,
            devices=devices_data,
            title=_("Select %s Device") % device_type if device_type else _("Select Device"),
            message=_("Select a %s device:") % device_type if device_type else _("Select a device:"),
            select_device=default_selection,
            show_filename=show_filename,
            geometry_key=geom_key,
        )
        if selected_device:
            pif_url = selected_device['path']
            pif_device = selected_device['device']
            print(f"  Selected: {pif_device}")
            return pif_url, pif_device
        else:
            print("Selection cancelled.")
            return None, False
    except ImportError:
        return None, False


# ============================================================================
#                 Function get_beta_pif
# ============================================================================
def get_beta_pif(device_model='random', force_version=None, state=None):
    canary_url: str | None = None
    canary_device: str | bool | None = None
    # Get the latest Android version
    latest_version, latest_version_url = get_latest_android_version(force_version)
    print(f"Selected Version:         {latest_version}")
    devsite_failed = (latest_version == -1)
    if devsite_failed:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to get the latest Android version from developer.android.com")

    canary_data = False
    beta_type = "Beta"
    fingerprint = None
    security_patch = None
    ota_data: BetaData | None = None
    factory_data: BetaData | None = None
    gsi_data: BetaData | None = None
    flashstation_data: BetaData | None = None
    ota_error = False
    factory_error = False
    gsi_error = False
    ota_url = ''
    factory_url = ''
    ota_version_string = ''
    factory_version_string = ''
    gsi_version_string = None
    flashstation_version_string = None
    model_list = []
    product_list = []
    build_id = ''
    incremental = ''
    expiry_date = ''
    if force_version and str(force_version).startswith('CANARY'):
        # moved this logic to pif manager
        # the code should never get here
        pass
    else:
        if not devsite_failed:
            def _format_devsite_version_string(ver, ver_url):
                if ver_url:
                    tail = ver_url.rstrip('/').split('/')[-1]
                    if tail and tail.lower() != str(ver).lower():
                        return f"{ver}/{tail}"
                return str(ver)

            # If force_version is provided but no valid latest version is found, use the forced version
            if force_version and latest_version == 0:
                latest_version = force_version
            # set the url to the latest version url or the default url if not available
            if latest_version_url:
                ota_url = f"{latest_version_url}/download-ota"
                factory_url = f"{latest_version_url}/download"
                ota_version_string = _format_devsite_version_string(latest_version, latest_version_url)
                factory_version_string = _format_devsite_version_string(latest_version, latest_version_url)
            else:
                ota_url = f"https://developer.android.com/about/versions/{latest_version}/download-ota"
                factory_url = f"https://developer.android.com/about/versions/{latest_version}/download"
                ota_version_string = str(latest_version)
                factory_version_string = str(latest_version)
            if force_version:
                ota_version_string = str(force_version)
                factory_version_string = str(force_version)

            # Fetch OTA HTML
            ota_data, ota_error = get_beta_data(ota_url)
            if not ota_data:
                print(f"❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to get beta or Developer Preview OTA data for Android {latest_version}")
            # print(ota_data.__dict__)

            # Fetch Factory HTML
            factory_data, factory_error = get_beta_data(factory_url)
            if not factory_data:
                print(f"❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to get beta or Developer Preview Factory data for Android {latest_version}")
            # print(factory_data.__dict__)

            # In Latest mode, if OTA or Factory is not published for latest_version yet,
            # fall back to the previous major Android version for whichever path is unavailable.
            if not force_version and (not ota_data or not factory_data) and isinstance(latest_version, int) and latest_version > 1:
                prev_version, prev_version_url = get_latest_android_version(latest_version - 1)
                if prev_version not in (-1, 0):
                    prev_base = prev_version_url or f"https://developer.android.com/about/versions/{prev_version}"
                    prev_ver_str = _format_devsite_version_string(prev_version, prev_version_url)
                    if not ota_data:
                        fallback_ota_url = f"{prev_base}/download-ota"
                        fallback_ota_data, fallback_ota_error = get_beta_data(fallback_ota_url)
                        if fallback_ota_data:
                            ota_data = fallback_ota_data
                            ota_error = fallback_ota_error
                            ota_url = fallback_ota_url
                            ota_version_string = prev_ver_str
                    if not factory_data:
                        fallback_factory_url = f"{prev_base}/download"
                        fallback_factory_data, fallback_factory_error = get_beta_data(fallback_factory_url)
                        if fallback_factory_data:
                            factory_data = fallback_factory_data
                            factory_error = fallback_factory_error
                            factory_url = fallback_factory_url
                            factory_version_string = prev_ver_str

        # Fetch GSI HTML (in Latest mode, pass force_version=None to get newest available GSI)
        gsi_data, gsi_error, gsi_version_string = get_gsi_data(force_version=force_version, latest_version_url=latest_version_url)
        if not gsi_data:
            print(f"❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to get beta or Developer Preview GSI data for Android {force_version or 'latest'}")
        # print(gsi_data.__dict__)

        # Probe Android Flash Tool (Flashstation API) for beta factory images
        probe_dev = device_model if device_model not in ('random', 'all', '_select_', None, '') else None
        flashstation_data, flashstation_version_string = get_flashstation_beta_data(
            force_version=force_version,
            ota_data=ota_data,
            factory_data=factory_data,
            probe_device=probe_dev,
        )

        if not ota_data and not factory_data and not gsi_data and not flashstation_data and not canary_data:
            return -1
        if not ota_data and not factory_data and not flashstation_data and not canary_data:
            print(f"Getting beta print from GSI data, version {latest_version} ...")

        ota_date_object = None
        factory_date_object = None
        gsi_date_object = None
        flashstation_date_object = None
        model_list = []
        product_list = []
        if ota_data:
            ota_date = ota_data.__dict__['release_date']
            ota_date_object = datetime.strptime(ota_date, "%B %d, %Y")
            if ota_error:
                print(f"Beta OTA Date:            {ota_date} (❌ Problems with download links or hashes)")
            else:
                print(f"Beta OTA Date:            {ota_date}")
        else:
            print(f"Beta OTA:                 Unavailable")
        print(f"Beta OTA URL:             {ota_url}")
        print(f"Beta OTA Version:         {ota_version_string}")

        if factory_data:
            factory_date = factory_data.__dict__['release_date']
            factory_date_object = datetime.strptime(factory_date, "%B %d, %Y")
            if factory_error:
                print(f"Beta Factory Date:        {factory_date} (❌ Problems with download links or hashes)")
            else:
                print(f"Beta Factory Date:        {factory_date}")
        else:
            print(f"Beta Factory:             Unavailable")
        print(f"Beta Factory URL:         {factory_url}")
        print(f"Beta Factory Version:     {factory_version_string}")

        if gsi_data:
            gsi_date = gsi_data.__dict__['release_date']
            gsi_date_object = datetime.strptime(gsi_date, "%B %d, %Y")
            if gsi_error:
                print(f"Beta GSI Date:            {gsi_date} (❌ Possible problems with GSI date)")
            else:
                print(f"Beta GSI Date:            {gsi_date}")
            print(f"Beta GSI Version:         {gsi_version_string}")
        else:
            print(f"Beta GSI:                 Unavailable")
        print(f"Beta GSI URL:             https://developer.android.com/topic/generic-system-image/releases")

        if flashstation_data:
            flashstation_date = flashstation_data.__dict__['release_date']
            flashstation_date_object = datetime.strptime(flashstation_date, "%B %d, %Y")
            print(f"Beta Flash Tool Date:     {flashstation_date}")
            print(f"Beta Flash Tool Version:  {flashstation_version_string}")
            print(f"Beta Flash Tool Build:    {flashstation_data.build}")
        else:
            print(f"Beta Flash Tool:          Unavailable")

        # Determine the latest date(s)
        newest_data = []
        dates = []
        if ota_date_object and not ota_error:
            dates.append((ota_date_object, 'ota'))
        if factory_date_object and not factory_error:
            dates.append((factory_date_object, 'factory'))
        if flashstation_date_object:
            dates.append((flashstation_date_object, 'flashstation'))
        if gsi_date_object and not gsi_error:
            dates.append((gsi_date_object, 'gsi'))
        if ota_date_object and ota_error:
            dates.append((ota_date_object, 'ota_error'))
        if factory_date_object and factory_error:
            dates.append((factory_date_object, 'factory_error'))
        if gsi_date_object and gsi_error:
            dates.append((gsi_date_object, 'gsi_error'))

        source_priority = {
            'ota': 0,
            'factory': 1,
            'flashstation': 2,
            'gsi': 3,
            'ota_error': 4,
            'factory_error': 5,
            'gsi_error': 6,
        }
        def _leading_major(ver_str) -> int:
            m = re.match(r'(\d+)', str(ver_str or ''))
            return int(m.group(1)) if m else 0

        flashstation_major_version = getattr(flashstation_data, 'flashstation_major_version', 0) or 0

        def _source_major(src: str) -> int:
            base = src.replace('_error', '')
            if base == 'ota':
                return _leading_major(ota_version_string)
            if base == 'factory':
                return _leading_major(factory_version_string)
            if base == 'gsi':
                return _leading_major(gsi_version_string)
            if base == 'flashstation':
                return flashstation_major_version
            return _leading_major(latest_version)

        # Sort descending by date, then major Android version, then source priority (ota > factory > flashstation > gsi)
        dates.sort(key=lambda x: (x[0], _source_major(x[1]), -source_priority[x[1]]), reverse=True)

        if not dates:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to determine the latest date")
            return -1

        latest_date = dates[0][0]
        newest_data = [source for _date, source in dates]

        def get_model_and_prod_list(data):
            for device in data.__dict__['devices']:
                model_list.append(device['device'])
                zip_filename = device['zip_filename']
                product = zip_filename.split('-')[0]
                product_list.append(product)
            return model_list, product_list

        # Show a dialog to list the dates and their sources
        # recommend to select the first one (newest)
        # let the user have the option to select another source if they want

        # setup the dialog options
        title = _("Select Beta print source")
        message = ""
        size = (640, 380)
        button_texts = [_('Automatic'), _('OTA Image'), _('Factory Image'), _('GSI Image'), _('Flash Tool'), _("Cancel")]
        default_button = 1
        disable_buttons = []
        if not ota_data:
            disable_buttons.append(2)
        if not factory_data:
            disable_buttons.append(3)
        if not gsi_data:
            disable_buttons.append(4)
        if not flashstation_data:
            disable_buttons.append(5)

        message = _('''
# Available Beta sources<br/>
- **Automatic:** PixelFlasher automatically chooses the most recent option.
- **OTA:** Sourced from Pixel beta OTA images.
- **Factory:** Sourced from Pixel beta factory images.
- **GSI:** Sourced from Pixel GSI images.
- **Flash Tool:** Sourced from Android Flash Tool (Flashstation API) beta factory images.
''')

        # Additional message details
        message += f"<pre>"
        for item in dates:
            the_date = item[0]
            source = item[1]
            source = source.replace("_error", "")
            source_label = source
            # message += f"{source}:  {the_date}\n"
            if source == 'ota':
                version_string = ota_version_string
            elif source == 'factory':
                version_string = factory_version_string
            elif source == 'gsi':
                version_string = gsi_version_string
            elif source == 'flashstation':
                source_label = 'flash tool'
                version_string = flashstation_version_string
            else:
                version_string = ''
            message += f"{source_label:<10}: {the_date.strftime('%B %d, %Y')}  [{version_string}]\n"
        message += f"</pre>"

        clean_message = message.replace("<br/>", "").replace("</pre>", "").replace("<pre>", "")
        print(f"\n*** Dialog ***\n{clean_message}\n______________\n")
        puml(":Dialog;\n", True)
        puml(f"note right\n{clean_message}\nend note\n")
        from message_box_ex import MessageBoxEx
        dlg = MessageBoxEx(
            parent=None,
            title=title,
            message=message,
            button_texts=button_texts,
            default_button=default_button,
            disable_buttons=disable_buttons or None,
            is_md=True,
            size=size,
            checkbox_labels=None,
            checkbox_initial_values=None,
            disable_checkboxes=None,
            vertical_checkboxes=False,
            checkbox_labels2=None,
            checkbox_initial_values2=None,
            disable_checkboxes2=None,
            radio_labels=None,
            radio_initial_value=0,
            disable_radios=None,
            vertical_radios=False,
            geometry_key="msg_select_beta_print_source",
        )
        result = dlg.ShowModal()

        dlg.Destroy()
        if 1 <= result <= len(button_texts):
            print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed {button_texts[result - 1]}")

        if result == 1:
            # User selected Automatic
            pass # keep newest_data intact
        elif result == 2:
            # User selected OTA
            newest_data = ['ota']
        elif result == 3:
            # User selected Factory
            newest_data = ['factory']
        elif result == 4:
            # User selected GSI
            newest_data = ['gsi']
        elif result == 5:
            # User selected Flash Tool
            newest_data = ['flashstation']
        else:
            # result = 6 (Cancel) or closed
            return -1

        fingerprint = None
        security_patch = None
        model_list = []
        product_list = []
        build_id = ''
        incremental = ''
        expiry_date = ''
        model = ''
        product = ''
        device = ''
        for data in newest_data:
            if data in ['ota', 'ota_error'] and ota_data:
                print("  Extracting PIF from Beta OTA ...")
                selected_url = None
                if device_model == '_select_':
                    try:
                        from device_selector import show_device_selector
                        devices = ota_data.__dict__['devices']
                        selected_device = show_device_selector(
                            parent=None,
                            devices=devices,
                            title=_("Select OTA Device"),
                            message=_("Select an OTA device:"),
                            geometry_key="device_selector_ota",
                        )

                        if selected_device:
                            selected_url = selected_device['url']
                            # Extract codename from zip filename (format: codename-buildid-*.zip)
                            zip_filename = selected_device['zip_filename']
                            device_model = zip_filename.split('-')[0]
                            device_model = device_model.lower().replace('_beta', '').replace('beta_', '')
                            print(f"  Selected: {selected_device['device']} - {selected_device['zip_filename']}")
                        else:
                            print("Selection cancelled.")
                            return "Selection cancelled."
                    except ImportError:
                        selected_url = None
                elif device_model != 'random':
                    # Try to find a device that matches the requested device model
                    for device in ota_data.__dict__['devices']:
                        if device_model.lower() in device['zip_filename'].lower():
                            selected_url = device['url']
                            debug(f"  Found matching OTA device: {device['zip_filename']}")
                            break
                # Fall back to last device if no match found or if random was requested
                if selected_url is None:
                    selected_url = ota_data.__dict__['devices'][-1]['url']
                    debug(f"  Using last OTA device: {ota_data.__dict__['devices'][-1]['zip_filename']}")
                # Grab fp and sp from selected OTA zip
                fingerprint, security_patch, _expiry = url2fpsp(selected_url, "ota", state=state)
                if not security_patch:
                    security_patch = normalize_security_patch_level(ota_data.__dict__.get('security_patch_level'))
                # Check if abort was triggered (but not if we got valid results - stop_event is set on success too)
                if state and state.stop_event.is_set() and (not fingerprint or not security_patch):
                    debug("Processing aborted by user in OTA")
                    return -1
                if beta_data_is_usable(fingerprint, security_patch):
                    model_list = []
                    product_list = []
                    model_list, product_list = get_model_and_prod_list(ota_data)
                    expiry_date = ota_data.__dict__['beta_expiry_date']
                    if model_list and product_list:
                        break
            elif data in ['factory', 'factory_error'] and factory_data:
                print("  Extracting PIF from Beta Factory ...")
                selected_url = None
                if device_model == '_select_':
                    try:
                        from device_selector import show_device_selector
                        devices = factory_data.__dict__['devices']
                        selected_device = show_device_selector(
                            parent=None,
                            devices=devices,
                            title=_("Select Factory Device"),
                            message=_("Select a Factory device:"),
                            geometry_key="device_selector_factory",
                        )
                        if selected_device:
                            selected_url = selected_device['url']
                            # Extract codename from zip filename (format: codename-buildid-*.zip)
                            zip_filename = selected_device['zip_filename']
                            device_model = zip_filename.split('-')[0]
                            device_model = device_model.lower().replace('_beta', '').replace('beta_', '')
                            print(f"  Selected: {selected_device['device']} - {selected_device['zip_filename']}")
                            print(f"  Selected image url: {selected_url}")
                        else:
                            print("Selection cancelled.")
                            return "Selection cancelled."
                    except ImportError:
                        selected_url = None
                elif device_model != 'random':
                    # Try to find a device that matches the requested model
                    for device in factory_data.__dict__['devices']:
                        if device_model.lower() in device['zip_filename'].lower():
                            selected_url = device['url']
                            debug(f"  Found matching Factory device: {device['zip_filename']}")
                            break
                # Fall back to last device if no match found or if random was requested
                if selected_url is None:
                    selected_url = factory_data.__dict__['devices'][-1]['url']
                    debug(f"  Using last Factory device: {factory_data.__dict__['devices'][-1]['zip_filename']}")
                # Grab fp and sp from selected Factory zip
                fingerprint, security_patch, _expiry = url2fpsp(selected_url, "factory", state=state)
                if not security_patch:
                    security_patch = normalize_security_patch_level(factory_data.__dict__.get('security_patch_level'))
                # Check if abort was triggered (but not if we got valid results - stop_event is set on success too)
                if state and state.stop_event.is_set() and (not fingerprint or not security_patch):
                    debug("Processing aborted by user in Factory")
                    return -1
                if beta_data_is_usable(fingerprint, security_patch):
                    model_list = []
                    product_list = []
                    model_list, product_list = get_model_and_prod_list(factory_data)
                    expiry_date = factory_data.__dict__['beta_expiry_date']
                    if model_list and product_list:
                        break
            elif data == 'flashstation' and flashstation_data:
                print(f"  Extracting PIF from Android Flash Tool ({flashstation_version_string}) ...")
                populate_flashstation_beta_devices(flashstation_data)
                selected_url = None
                if device_model == '_select_':
                    try:
                        from device_selector import show_device_selector
                        devices = flashstation_data.__dict__['devices']
                        selected_device = show_device_selector(
                            parent=None,
                            devices=devices,
                            title=_("Select Flash Tool Beta Device"),
                            message=_("Select a Flash Tool Beta device:"),
                            geometry_key="device_selector_flash_tool_beta",
                        )
                        if selected_device:
                            selected_url = selected_device['url']
                            zip_filename = selected_device['zip_filename']
                            device_model = zip_filename.split('-')[0]
                            device_model = device_model.lower().replace('_beta', '').replace('beta_', '')
                            print(f"  Selected: {selected_device['device']} - {selected_device['zip_filename']}")
                            print(f"  Selected image url: {selected_url}")
                        else:
                            print("Selection cancelled.")
                            return "Selection cancelled."
                    except ImportError:
                        selected_url = None
                elif device_model != 'random':
                    for device in flashstation_data.__dict__['devices']:
                        if device_model.lower() in device['zip_filename'].lower():
                            selected_url = device['url']
                            debug(f"  Found matching Flash Tool device: {device['zip_filename']}")
                            break
                if selected_url is None and flashstation_data.__dict__['devices']:
                    selected_url = flashstation_data.__dict__['devices'][-1]['url']
                    debug(f"  Using last Flash Tool device: {flashstation_data.__dict__['devices'][-1]['zip_filename']}")
                if not selected_url:
                    continue
                fingerprint, security_patch, _expiry = url2fpsp(selected_url, "factory", state=state)
                if state and state.stop_event.is_set() and (not fingerprint or not security_patch):
                    debug("Processing aborted by user in Flash Tool")
                    return -1
                if beta_data_is_usable(fingerprint, security_patch):
                    model_list = []
                    product_list = []
                    model_list, product_list = get_model_and_prod_list(flashstation_data)
                    expiry_date = flashstation_data.__dict__['beta_expiry_date']
                    if model_list and product_list:
                        break
            elif data in ['gsi', 'gsi_error'] and gsi_data:
                print(f"  Extracting beta print from GSI data version {gsi_version_string or latest_version} ...")
                fingerprint, security_patch, _expiry = url2fpsp(gsi_data.__dict__['devices'][0]['url'], "gsi", state=state)
                # Check if abort was triggered (but not if we got valid results - stop_event is set on success too)
                if state and state.stop_event.is_set() and (not fingerprint or not security_patch):
                    debug("Processing aborted by user in GSI")
                    return -1
                incremental = gsi_data.__dict__['incremental']
                expiry_date = gsi_data.__dict__['beta_expiry_date']
                model_list = gsi_data.__dict__['model_list']
                product_list = gsi_data.__dict__['product_list']
                security_patch_level = gsi_data.__dict__['security_patch_level']
                if not model_list or not product_list:
                    model_list = []
                    product_list = []
                    if factory_data:
                        model_list, product_list = get_model_and_prod_list(factory_data)
                if not model_list or not product_list:
                    model_list = []
                    product_list = []
                    if ota_data:
                        model_list, product_list = get_model_and_prod_list(ota_data)
                if model_list and product_list:
                    if not security_patch:
                        # Make sur security_patch_level to YYYY-MM-DD format
                        try:
                            if security_patch_level:
                                # Handle month name format like "September 2020"
                                try:
                                    date_obj = datetime.strptime(security_patch_level, "%B %Y")
                                    security_patch = date_obj.strftime("%Y-%m-05")
                                except ValueError:
                                    # Try other common formats
                                    try:
                                        # handle YYYY-MM format
                                        if re.match(r'^\d{4}-\d{2}$', security_patch_level):
                                            security_patch = f"{security_patch_level}-05"
                                        # handle YYYY-MM-DD format already
                                        elif re.match(r'^\d{4}-\d{2}-\d{2}$', security_patch_level):
                                            security_patch = security_patch_level
                                        else:
                                            # fallback
                                            security_patch = security_patch_level
                                    except:
                                        security_patch = security_patch_level
                            else:
                                security_patch = ""
                        except Exception as e:
                            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to parse security patch level: {security_patch_level}")
                            security_patch = security_patch_level  # Fallback to original value
                    if not fingerprint:
                        build_id = gsi_data.__dict__['build']
                        gsi_ver = gsi_version_string or str(latest_version)
                        if gsi_ver and str(gsi_ver).startswith("18"):
                            # for Android 18, the version in the fingerprint is "Daifuku" (Android 18's codename), not "18"
                            AndroidCode = "Daifuku"
                        elif gsi_ver and str(gsi_ver).startswith("17"):
                            # for Android 17, the version in the fingerprint is "CinnamonBun" (Android 17's codename), not "17"
                            AndroidCode = "CinnamonBun"
                        else:
                            AndroidCode = str(gsi_ver).split('/')[0]
                        fingerprint = f"google/gsi_gms_arm64/gsi_arm64:{AndroidCode}/{build_id}/{incremental}:user/release-keys"
                    if beta_data_is_usable(fingerprint, security_patch):
                        break

    build_type = 'user'
    build_tags = 'release-keys'
    if not security_patch:
        selected_data = None
        if ota_data and isinstance(ota_data, BetaData):
            selected_data = ota_data
        elif factory_data and isinstance(factory_data, BetaData):
            selected_data = factory_data
        elif gsi_data and isinstance(gsi_data, BetaData):
            selected_data = gsi_data
        if selected_data:
            security_patch = normalize_security_patch_level(selected_data.__dict__.get('security_patch_level'))
    if beta_data_is_usable(fingerprint, security_patch):
        print(f"Security Patch:           {security_patch}")
        # Extract props from fingerprint
        if fingerprint is not None:
            pattern = r'([^\/]*)\/([^\/]*)\/([^:]*):([^\/]*)\/([^\/]*)\/([^:]*):([^\/]*)\/([^\/]*)$'
            match = re.search(pattern, fingerprint)
            if match and match.lastindex == 8:
                # product_brand = match[1]
                # product_name = match[2]
                # product_device = match[3]
                latest_version = match[4]
                build_id = match[5]
                incremental = match[6]
                if not canary_data:
                    build_type = match[7]
                    build_tags = match[8]

    def set_random_beta():
        list_count = len(model_list)
        list_rand = random.randint(0, list_count - 1)
        model = model_list[list_rand]
        product = product_list[list_rand]
        device = product.replace('_beta', '')
        return model, product, device

    def get_pif_data(model, product, device, latest_version, build_id, incremental, security_patch, build_type='user', build_tags='release-keys'):
        pif_data = {
            "MANUFACTURER": "Google",
            "MODEL": model,
            "FINGERPRINT": f"google/{product}/{device}:{latest_version}/{build_id}/{incremental}:{build_type}/{build_tags}",
            "PRODUCT": product,
            "DEVICE": device,
            "SECURITY_PATCH": security_patch,
            "DEVICE_INITIAL_SDK_INT": "32"
        }
        return pif_data

    if device_model and product_list and f"{device_model}_beta" in product_list:
        product = f"{device_model}_beta"
        model = model_list[product_list.index(product)]
        device = device_model
    elif device_model == 'all':
        json_string = ""
        i = 0
        for item in model_list:
            model = item
            product = product_list[i]
            device = product.replace('_beta', '')
            pif_data = get_pif_data(model, product, device, latest_version, build_id, incremental, security_patch, build_type, build_tags)
            # {
            #     "MANUFACTURER": "Google",
            #     "MODEL": model,
            #     "FINGERPRINT": f"google/{product}/{device}:{latest_version}/{build_id}/{incremental}:{build_type}/{build_tags}",
            #     "PRODUCT": product,
            #     "DEVICE": device,
            #     "SECURITY_PATCH": security_patch,
            #     "DEVICE_INITIAL_SDK_INT": "32"
            # }
            json_string += json.dumps(pif_data, indent=4) + "\n"
            i = i + 1
        print(f"Beta Print Expiry Date:   {expiry_date}")
        print(f"Pixel Beta Profile/Fingerprint:\n{json_string}")
        return json_string
    else:
        model = ''
        product = ''
        device = ''
        if model_list and product_list:
            model, product, device = set_random_beta()
        else:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: No beta data found.")
            return "No beta print found for the selected version."

    # Dump values to pif.json
    pif_data = get_pif_data(model, product, device, latest_version, build_id, incremental, security_patch, build_type, build_tags)
    # pif_data = {
    #     "MANUFACTURER": "Google",
    #     "MODEL": model,
    #     "FINGERPRINT": f"google/{product}/{device}:{latest_version}/{build_id}/{incremental}:{build_type}/{build_tags}",
    #     "PRODUCT": product,
    #     "DEVICE": device,
    #     "SECURITY_PATCH": security_patch,
    #     "DEVICE_INITIAL_SDK_INT": "32"
    # }

    random_print_json = json.dumps(pif_data, indent=4)
    print(f"{beta_type} Print Expiry Date:   {expiry_date}")
    print(f"Random {beta_type} Profile/Fingerprint:\n{random_print_json}\n")
    return random_print_json


# ============================================================================
#                               Function get_beta_data
# ============================================================================
def get_beta_data(url) -> tuple[BetaData | None, bool | None]:
    try:
        debug(f"Fetching beta data from URL: {url}")
        response = requests.get(url)
        if response.status_code != 200:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to fetch URL: {url}")
            return None, False
        ota_html = response.text

        soup = BeautifulSoup(ota_html, 'html.parser')

        # check if the page has beta in it.
        if 'beta' not in soup.get_text().lower():
            # print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: 'Beta' not found For URL: {url}")
            return None, False

        # Extract information from the first table
        table = soup.find('table', class_='responsive fixed')

        # If metadata table is missing, try to fetch it from alternate pages
        if not table:
            # Determine base URL to construct alternates
            # Typical URLs:
            # .../versions/16/qpr3/download-ota
            # .../versions/16/qpr3/download
            # .../versions/16/download-ota

            base_url = url.rsplit('/', 1)[0]
            current_endpoint = url.rsplit('/', 1)[1]

            alternates = []

            # 1. Try the counterpart (download <-> download-ota)
            if 'download-ota' in current_endpoint:
                alternates.append(f"{base_url}/download")
            elif 'download' in current_endpoint:
                alternates.append(f"{base_url}/download-ota")

            # 2. Try release notes
            alternates.append(f"{base_url}/release-notes")

            for alt_url in alternates:
                debug(f"ℹ️ Metadata table not found, checking alternate URL: {alt_url}")
                try:
                    alt_resp = requests.get(alt_url)
                    if alt_resp.status_code == 200:
                        alt_soup = BeautifulSoup(alt_resp.text, 'html.parser')
                        table = alt_soup.find('table', class_='responsive fixed')
                        if table:
                            debug(f"  ✅ Found metadata table at {alt_url}")
                            break
                except Exception as e:
                    print(f"  ❌ Failed to fetch alternate metadata from {alt_url}: {e}")

        release_date = None
        build = None
        emulator_support = None
        security_patch_level = None
        google_play_services = None
        beta_expiry_date = None

        if table:
            rows = table.find_all('tr')
            data = {}
            for row in rows:
                cols = row.find_all('td')
                if len(cols) >= 2:
                    key = cols[0].text.strip().lower().replace(' ', '_')
                    value = cols[1].text.strip()
                    data[key] = value

            release_date = data.get('release_date')
            build = data.get('build')
            if not build:
                wx.Yield()
                # try again to get the build, this time looking for builds
                build = data.get('builds')
            if not build:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Build(s) not found in the data.")
                return None, False
            else:
                # We may see values like:
                #  - "CP41.260828.004.A8 CP41.260828.005.A6"
                #  - "BP31.250610.004\nBP31.250610.004.A1 (Pixel 6, 6 Pro)"
                # Use the first valid build ID while preserving the rest for later matching.
                builds = extract_builds_from_metadata(build)
                if not builds:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: No valid build IDs found in the metadata.")
                    return None, False

                if len(builds) > 1:
                    print(f"ℹ️ Multiple Builds are found, selecting the first one: {builds[0]}")
                    build = builds[0]
                    print(f"ℹ️ Selected Build:           {build}")
                else:
                    print(f"ℹ️ Single Build is found: {builds[0]}")
                    build = builds[0]
            emulator_support = data.get('emulator_support')
            security_patch_level = data.get('security_patch_level')
            google_play_services = data.get('google_play_services')

            if release_date:
                try:
                    beta_release_date = datetime.strptime(release_date, '%B %d, %Y').strftime('%Y-%m-%d')
                    beta_expiry = datetime.strptime(beta_release_date, '%Y-%m-%d') + timedelta(weeks=6)
                    beta_expiry_date = beta_expiry.strftime('%Y-%m-%d')
                except:
                    pass
        elif soup.find('table', id='images'):
            debug(f"⚠️ {datetime.now():%Y-%m-%d %H:%M:%S} WARNING: Metadata table not found, using dummy metadata.")
            release_date = datetime.now().strftime("%B %d, %Y")
            build = "Unknown"
            emulator_support = "Unknown"
            security_patch_level = "Unknown"
            google_play_services = "Unknown"
            beta_expiry_date = (datetime.now() + timedelta(weeks=6)).strftime('%Y-%m-%d')
        else:
            # print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Required table is not found on the page.")
            return None, False

        # Extract information from the second table
        devices = []
        table = soup.find('table', id='images')
        if table is None:
            return None, False
        rows = table.find_all('tr')[1:]  # Skip the header row
        error = False
        for row in rows:
            cols = row.find_all('td')
            if len(cols) < 2:
                continue

            device = cols[0].text.strip()
            button = cols[1].find('button')
            category = button.get('data-category') if button is not None else 'Unknown'
            zip_filename = button.get_text(strip=True) if button is not None else cols[1].text.strip()
            hashcode_element = cols[1].find('code')
            hashcode = hashcode_element.text.strip() if hashcode_element is not None else ''

            # Check if the build is present in the zip_filename, if not print a warning
            if not build:
                # If we have no build info, we can't verify, but we shouldn't fail the whole process
                pass
            if build and build != "Unknown" and not build_matches_filename(build, zip_filename):
                print(f"⚠️ {datetime.now():%Y-%m-%d %H:%M:%S} WARNING: Build '{build}' not found in zip filename '{zip_filename}' for device '{device}'")
                error = True

            # check if the first 8 characters of the hashcode is not in the zip_filename, if not print a warning
            if hashcode and hashcode[:8].lower() not in zip_filename.lower():
                print(f"⚠️ {datetime.now():%Y-%m-%d %H:%M:%S} WARNING: Hashcode '{hashcode[:8]}' not found in zip filename '{zip_filename}' for device '{device}'")
                error = True

            devices.append({
                'device': device,
                'category': category,
                'zip_filename': zip_filename,
                'hash': hashcode,
                'url': None,  # Placeholder for URL
                'error': error
            })

        # Find all hrefs and match with zip_filename
        for a_tag in soup.find_all('a', href=True):
            href = a_tag['href']
            for device in devices:
                if device['zip_filename'] in href:
                    device['url'] = href
                    break
        incremental = ""
        security_patch = ""
        beta_data = BetaData(release_date, build, emulator_support, security_patch_level, google_play_services, beta_expiry_date, incremental, security_patch, devices)
        return beta_data, error
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in get_beta_data function")
        traceback.print_exc()
        return None, None


# ============================================================================
#                               Function get_latest_android_version
# ============================================================================
def get_latest_android_version(force_version=None):
    versions_url = "https://developer.android.com/about/versions"
    forced_version_match = None
    if force_version and not str(force_version).startswith('CANARY'):
        forced_version_match = re.fullmatch(r'(\d+)(?:/qpr(\d+))?', str(force_version), re.IGNORECASE)
    forced_version = int(forced_version_match.group(1)) if forced_version_match else None
    forced_qpr = int(forced_version_match.group(2)) if forced_version_match and forced_version_match.group(2) else None
    response = request_with_fallback('GET', versions_url)
    if response == 'ERROR' or response.status_code != 200:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to fetch VERSIONS HTML")
        return -1, ''
    versions_html = response.text

    soup = BeautifulSoup(versions_html, 'html.parser')
    version = 0
    beta_link_url = ''
    beta_links = {}
    found_versions = []  # Track all found versions for debugging

    debug(f"Parsing versions page for Android versions and beta links, for version {force_version if force_version else 'latest'} ...")
    for link in soup.find_all('a'):
        # Look for Android Beta link
        span = link.find('span', class_='devsite-nav-text')
        if span and span.get_text(strip=True) == 'Android Beta':
            beta_href = link.get('href')
            if isinstance(beta_href, (list, tuple)):
                beta_href = beta_href[0] if beta_href else ''
            if beta_href:
                beta_href = str(beta_href)
                # Convert relative URL to absolute if needed
                if beta_href.startswith('/'):
                    full_url = f"https://developer.android.com{beta_href}"
                else:
                    full_url = beta_href

                # Extract version from URL
                match = re.search(r'about/versions/(\d+)', full_url)
                if match:
                    ver = int(match.group(1))
                    debug(f"Found Android Beta link: version {ver}, URL: {full_url}")
                    # Only store if not already present (assuming descending order on page, first is newest)
                    if ver not in beta_links:
                        beta_links[ver] = full_url

        # Look for version links
        href = link.get('href')
        if isinstance(href, (list, tuple)):
            href = href[0] if href else ''
        if href:
            href = str(href)
            # Check if it matches the pattern and log details
            if 'about/versions' in href and re.search(r'about/versions/(\d+)', href):
                match = re.search(r'about/versions/(\d+)', href)
                link_version = int(match.group(1)) if match else 0
                if link_version > 0:
                    # Convert relative URL to absolute if needed
                    absolute_url = href
                    if href.startswith('/'):
                        absolute_url = f"https://developer.android.com{href}"
                    debug(f"Found version link: {link_version}, full URL: {absolute_url}")
                    found_versions.append(link_version)
                    if forced_version is not None:
                        if link_version == forced_version:
                            version = link_version
                    elif not force_version or str(force_version).startswith('CANARY'):
                        if link_version > version:
                            version = link_version

    if found_versions:
        debug(f"Found Android versions: {sorted(set(found_versions), reverse=True)}")
        debug(f"Selected latest version: {version}")

    debug(f"Beta links found: {beta_links}")

    # Determine best beta link
    if forced_version is not None:
        if version == 0:
            version = forced_version
        # Try to find beta link for forced version
        if forced_version in beta_links:
            beta_link_url = beta_links[forced_version]
    elif not force_version or str(force_version).startswith('CANARY'):
        # Find highest version in beta_links
        if beta_links:
            max_ver = max(beta_links.keys())
            beta_link_url = beta_links[max_ver]
            debug(f"Using beta link for version {max_ver}: {beta_link_url}")

    # Probe for a newer major Android version page that isn't linked on /about/versions yet
    if not force_version and version > 0:
        next_version = version + 1
        while True:
            candidate_ver_url = f"https://developer.android.com/about/versions/{next_version}"
            try:
                candidate_response = requests.get(candidate_ver_url, timeout=15)
            except requests.RequestException:
                break
            if candidate_response.status_code != 200:
                break
            candidate_soup = BeautifulSoup(candidate_response.text, 'html.parser')
            page_title = candidate_soup.title.get_text(' ', strip=True) if candidate_soup.title else ''
            if not re.search(rf'\bAndroid\s+{next_version}\b', page_title, re.IGNORECASE):
                break
            print(f"Found newer Android version page: Android {next_version}")
            version = next_version
            beta_link_url = candidate_ver_url
            next_version += 1

    # Check for QPR updates on the specific version page
    if version > 0:
        if forced_qpr is not None:
            beta_link_url = f"https://developer.android.com/about/versions/{version}/qpr{forced_qpr}"
        else:
            version_page_url = f"https://developer.android.com/about/versions/{version}"
            print(f"Checking for QPR updates on {version_page_url}...")
            try:
                v_response = request_with_fallback('GET', version_page_url)
                max_qpr = 0
                qpr_url = ""
                if v_response != 'ERROR' and v_response.status_code == 200:
                    v_soup = BeautifulSoup(v_response.text, 'html.parser')

                    for link in v_soup.find_all('a'):
                        href = link.get('href')
                        if href:
                            href_str = href if isinstance(href, str) else str(href)
                            match = re.search(rf'about/versions/{version}/qpr(\d+)', href_str)
                            if match:
                                qpr_num = int(match.group(1))
                                if qpr_num > max_qpr:
                                    max_qpr = qpr_num
                                    qpr_url = f"https://developer.android.com/about/versions/{version}/qpr{qpr_num}"

                next_qpr = max_qpr + 1
                while True:
                    candidate_url = f"https://developer.android.com/about/versions/{version}/qpr{next_qpr}"
                    try:
                        candidate_response = requests.get(candidate_url, timeout=15)
                    except requests.RequestException:
                        break
                    if candidate_response.status_code != 200:
                        break
                    candidate_soup = BeautifulSoup(candidate_response.text, 'html.parser')
                    page_title = candidate_soup.title.get_text(' ', strip=True) if candidate_soup.title else ''
                    if not re.search(rf'\bQPR{next_qpr}\b', page_title, re.IGNORECASE):
                        break
                    max_qpr = next_qpr
                    qpr_url = candidate_url
                    next_qpr += 1

                if max_qpr > 0:
                    print(f"Found newer QPR version:  QPR{max_qpr}")
                    beta_link_url = qpr_url
            except Exception as e:
                print(f"Failed to check for QPR updates: {e}")

    # Resolve any redirects in the beta_link_url
    if beta_link_url and 'qpr' not in beta_link_url.lower():
        beta_link_url = resolve_url_redirects(beta_link_url)

    return version, beta_link_url


# ============================================================================
#                               Function resolve_url_redirects
# ============================================================================
def resolve_url_redirects(url, max_redirects=5):
    try:
        if not url:
            return url

        current_url = url
        redirect_count = 0

        while redirect_count < max_redirects:
            response = request_with_fallback('HEAD', current_url)
            if response == 'ERROR':
                debug(f"Failed to check redirects for URL: {current_url}")
                return current_url

            if response.history:
                # There was a redirect, use the final URL
                new_url = response.url
                debug(f"URL redirected from {current_url} to: {new_url}")

                # Check if we've reached a stable URL (no more redirects)
                if new_url == current_url:
                    break

                current_url = new_url
                redirect_count += 1
            else:
                # No redirect, we've found the final URL
                break

        if redirect_count >= max_redirects:
            debug(f"Maximum redirect limit ({max_redirects}) reached for URL: {url}")

        return current_url

    except Exception as e:
        debug(f"Failed to resolve redirects for URL {url}: {e}")
        return url


# ============================================================================
#                Function get_fp_sp_from_ota_http_range
# ============================================================================
def get_fp_sp_from_ota_http_range(url, state=None, chunk_size=8*1024*1024, overlap=200) -> tuple[str | None, str | None]:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", urllib3.exceptions.InsecureRequestWarning)

            # Get the file size
            total_size = get_size_from_url(url)
            if total_size is None:
                print(f"⚠️ Could not determine file size for {url}.")
                return None, None

            fingerprint = None
            security_patch = None

            # Set up regex patterns for OTA
            fp_pattern_complete = r"post-build=(.+?)(\s|$)"
            sp_pattern_complete = r"security-patch-level=(.+?)(\s|$)"

            debug(f"Starting OTA chunked download with chunk_size=0x{chunk_size:x}, overlap=0x{overlap:x}")
            i = 0
            while fingerprint is None or security_patch is None:
                # Check if abort was triggered
                if state and state.stop_event.is_set():
                    debug("OTA processing aborted by user")
                    return None, None

                # Calculate start and end ranges with overlap
                start_range = i * chunk_size
                end_range = ((i + 1) * chunk_size) + overlap

                # Check if we've reached the end of the file
                if start_range >= total_size:
                    debug(f"Reached end of file at position {start_range}")
                    break

                # Adjust end_range if it exceeds file size
                if end_range > total_size:
                    end_range = total_size

                # Request range of bytes
                headers = {
                    "Range": f"bytes={start_range}-{end_range - 1}",
                    "Accept-Encoding": "identity"  # Disable compression to avoid gzip issues
                }
                # debug(f"Fetching bytes {start_range} to {end_range - 1} from {url}")
                debug(f"Fetching bytes 0x{start_range:x} to 0x{(end_range - 1):x}")
                wx.Yield()

                try:
                    response = requests.get(url, headers=headers, stream=True, verify=False, timeout=30)

                    if response.status_code == 206:  # Partial content success
                        ## Optional save each binary chunk to file for debugging
                        #
                        # config_path = get_config_path()
                        # debug_dir = os.path.join(config_path, 'debug_chunks')
                        # os.makedirs(debug_dir, exist_ok=True)
                        # chunk_filename = os.path.join(debug_dir, f"chunk_{start_range}_{end_range - 1}.bin")
                        # with open(chunk_filename, 'wb') as chunk_file:
                        #     chunk_file.write(response.content)
                        # print(f"Saved chunk to {chunk_filename}")

                        content = response.content.decode('utf-8', errors='ignore')

                        # Search for fingerprint
                        if fingerprint is None:
                            fp_match = re.search(fp_pattern_complete, content)
                            if fp_match:
                                fingerprint = fp_match.group(1).strip('\x00')
                                debug(f"Found fingerprint: {fingerprint}")
                                wx.Yield()

                        # Search for security patch
                        if security_patch is None:
                            sp_match = re.search(sp_pattern_complete, content)
                            if sp_match:
                                security_patch = sp_match.group(1).strip('\x00')
                                debug(f"Found security patch: {security_patch}")
                                wx.Yield()

                        i += 1
                    else:
                        debug(f"Server returned status {response.status_code}, cannot use partial content")
                        break

                except Exception as e:
                    debug(f"Error fetching range {start_range}-{end_range}: {e}")
                    break

            return fingerprint, security_patch

    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in get_fp_sp_from_ota_http_range function")
        traceback.print_exc()
        return None, None


# ============================================================================
#                Function parse_fp_sp_from_plucked_factory_output
# ============================================================================
def parse_fp_sp_from_plucked_factory_output(output: str) -> tuple[str | None, str | None]:
    if not output:
        return None, None

    props: dict[str, str] = {}
    for raw_line in output.splitlines():
        line = raw_line.strip()
        if not line or '=' not in line:
            continue
        key, value = line.split('=', 1)
        key = key.strip()
        value = value.strip().strip('"')
        if key and value:
            props[key] = value

    priority = [
        ('com.android.build.system.fingerprint', 'com.android.build.system.security_patch'),
        ('com.android.build.product.fingerprint', 'com.android.build.product.security_patch'),
        ('com.android.build.system_ext.fingerprint', 'com.android.build.system_ext.security_patch'),
    ]

    exclude_values = ['generic', 'mainline', 'unknown']

    for fp_key, sp_key in priority:
        fingerprint = props.get(fp_key, '').strip()
        security_patch = props.get(sp_key, '').strip()
        if fingerprint and security_patch:
            if any(excl in fingerprint.lower() for excl in exclude_values):
                debug(f"Skipping fingerprint from {fp_key} (contains excluded value)")
                continue
            debug(f"Found factory fingerprint/security_patch from {fp_key}")
            return fingerprint, security_patch

    for key in props:
        if key.endswith('.fingerprint'):
            fingerprint = props[key].strip()
            if not fingerprint:
                continue
            if any(excl in fingerprint.lower() for excl in exclude_values):
                debug(f"Skipping fingerprint from {key} (contains excluded value)")
                continue
            base_key = key.removesuffix('.fingerprint')
            security_patch = props.get(f'{base_key}.security_patch', '').strip()
            if security_patch:
                debug(f"Found factory fallback fingerprint/security_patch from {key}")
                return fingerprint, security_patch

    for key in props:
        if key.endswith('.security_patch'):
            security_patch = props[key].strip()
            if not security_patch:
                continue
            base_key = key.removesuffix('.security_patch')
            fingerprint = props.get(f'{base_key}.fingerprint', '').strip()
            if fingerprint:
                if any(excl in fingerprint.lower() for excl in exclude_values):
                    debug(f"Skipping fingerprint from {base_key}.fingerprint (contains excluded value)")
                    continue
                debug(f"Found factory fallback fingerprint/security_patch from {key}")
                return fingerprint, security_patch

    return None, None


# ============================================================================
#                Function pluck_fp_sp_from_factory
# ============================================================================
def pluck_fp_sp_from_factory(source) -> tuple[str | None, str | None]:
    """
    Extract fingerprint and security patch from a factory image (URL or local file) using PixelPlucker.

    Args:
        source: URL or local file path to the factory image

    Returns:
        Tuple of (fingerprint, security_patch) or (None, None) on failure
    """
    try:
        pluck = get_pluck_path()
        if not pluck:
            print(f"❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: PixelPlucker binary not found for {source}")
            return None, None

        try:
            result = subprocess.run([pluck, 'passthrough-factory', source, 'vbmeta_system.img', 'list-avb-props'], capture_output=True, text=True, env=get_env_variables())
        except OSError as os_error:
            msg = str(os_error)
            if 'virus' in msg.lower() or 'potentially unwanted software' in msg.lower() or 'winerror 225' in msg.lower():
                print(f"❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: PixelPlucker launch was blocked by Windows security for {pluck}: {msg}")
                return None, None
            raise

        output = (result.stdout or '') + (result.stderr or '')
        if not output:
            print(f"❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: PixelPlucker call did not return any output for {source}")
            return None, None

        fingerprint, security_patch = parse_fp_sp_from_plucked_factory_output(output)
        if fingerprint and security_patch:
            print(f"✅ {datetime.now():%Y-%m-%d %H:%M:%S} SUCCESS: Parsed factory fingerprint: {fingerprint}")
            print(f"✅ {datetime.now():%Y-%m-%d %H:%M:%S} SUCCESS: Parsed factory security_patch: {security_patch}")
            return fingerprint, security_patch

        if result.returncode != 0:
            print(f"❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: PixelPlucker returned {result.returncode} for {source} without usable fingerprint/security_patch data")

        return None, None

    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in pluck_fp_sp_from_factory function")
        traceback.print_exc()
        return None, None


# Alias for backward compatibility
# pluck_fp_sp_from_factory_url = pluck_fp_sp_from_factory


# ============================================================================
#                               Function url2fpsp
# ============================================================================
def url2fpsp(url, image_type, override_size_limit=None, state=None) -> tuple[str | None, str | None, str | None]:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", urllib3.exceptions.InsecureRequestWarning)

            fingerprint: str | None = None
            security_patch: str | None = None
            expiry_date: str | None = None

            # For OTA images, use HTTP Range requests (more efficient for smaller files)
            if image_type == 'ota':
                chunk_size = override_size_limit if override_size_limit is not None else 8*1024*1024
                fingerprint, security_patch = get_fp_sp_from_ota_http_range(url, state=state, chunk_size=chunk_size)

            # For factory images, use streaming download
            elif image_type == 'factory':
                chunk_size = override_size_limit if override_size_limit is not None else None
                fingerprint, security_patch = pluck_fp_sp_from_factory(url)
                if not fingerprint or not security_patch:
                    print(f"⚠️ Could not extract fingerprint/security_patch from factory image using PixelPlucker, falling back to incremental download method")
                    fingerprint, security_patch = get_fp_sp_from_incremental_remote_file(url, image_type, chunk_size, state=state)

            elif image_type == 'gsi':
                response = requests.head(url)
                file_size = int(response.headers["Content-Length"])
                start_byte = max(0, file_size - 8192)
                headers = {
                    "Range": f"bytes={start_byte}-{file_size - 1}",
                    "Accept-Encoding": "identity"  # Disable compression
                }
                response = requests.get(url, headers=headers, stream=True, verify=False)
                end_content = response.content
                content = partial_extract(end_content, "build.prop")
                if content is None:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to extract build.prop from GSI content")
                    return None, None, None
                content_str = content.decode('utf-8', errors='ignore')
                fingerprint_match = re.search(r"ro\.system\.build\.fingerprint=(.+)", content_str)
                security_patch_match = re.search(r"ro\.build\.version\.security_patch=(.+)", content_str)

                fingerprint = fingerprint_match.group(1).strip('\x00') if fingerprint_match else None
                security_patch = security_patch_match.group(1).strip('\x00') if security_patch_match else None

            elif image_type == 'canary':
                response = requests.get(url, stream=True, verify=False)
                content = response.content.decode('utf-8', errors='ignore')
                fingerprint_match = re.search(r"^FINGERPRINT=(.+)", content, re.MULTILINE)
                security_patch_match = re.search(r"^SECURITY_PATCH=(.+)", content, re.MULTILINE)
                expiry_date_match = re.search(r"^#\sEstimated\sExpiry:\s(.+)", content, re.MULTILINE)
                if fingerprint_match:
                    fingerprint = fingerprint_match.group(1).strip()
                if security_patch_match:
                    security_patch = security_patch_match.group(1).strip()
                if expiry_date_match:
                    expiry_date = expiry_date_match.group(1).strip()
                return fingerprint, security_patch, expiry_date

            else:
                print(f"Invalid image type: {image_type}")
                return None, None, None

            # debug("FINGERPRINT:", fingerprint)
            # debug("SECURITY_PATCH:", security_patch)
            return fingerprint, security_patch, None
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in url2fpsp function")
        traceback.print_exc()
        return None, None, None


# ============================================================================
#                Function get_fp_sp_from_incremental_remote_file
# ============================================================================
def get_fp_sp_from_incremental_remote_file(url, image_type, chunk_size=None, overlap=None, fallback_size=60*1024*1024, state=None) -> tuple[str | None, str | None]:
    temp_file_path = None
    try:
        # Use provided state or create new one
        if state is None:
            state = DownloadState()
        config = get_config()

        # Use config values if not provided
        if chunk_size is None:
            chunk_size = config.pif_chunk_size
        if overlap is None:
            overlap = config.pif_chunk_overlap

        fingerprint = None
        security_patch = None

        # Set up regex patterns based on image type
        if image_type == 'ota':
            fp_pattern_complete = r"post-build=(.+?)(\s|$)"
            sp_pattern_complete = r"security-patch-level=(.+?)(\s|$)"
        elif image_type == 'factory':
            fp_pattern_complete = r"(?:com\.android\.build\.(?:boot|system)\.fingerprint|ro\.build\.fingerprint)\s*=\s*(.+?)(?:\x00|\r|\n|$)"
            sp_pattern_complete = r"(?:com\.android\.build\.(?:boot|system)\.security_patch|ro\.build\.version\.security_patch)\s*=\s*(.+?)(?:\x00|\r|\n|$)"
        else:
            print(f"Unsupported image type: {image_type}")
            return None, None

        # Extract filename from URL for temp file
        filename = url.split('/')[-1]
        if not filename:
            filename = "downloaded_image.zip"
        temp_file_path = os.path.join(tempfile.gettempdir(), filename)
        debug(f"Streaming download to temp file: {temp_file_path}")

        # Start download thread (daemon)
        debug(f"Starting download thread")
        download_t = threading.Thread(target=download_thread, args=(state, url, temp_file_path), daemon=True)
        download_t.start()

        # Processing in MAIN THREAD
        i = 0
        while not state.stop_event.is_set():
            wx.Yield()
            start_pos = i * chunk_size
            end_pos = start_pos + chunk_size + overlap

            # Wait for enough data to be downloaded
            while state.downloaded_bytes < end_pos:
                if state.download_complete:
                    break
                if state.stop_event.is_set():
                    break
                # debug(f"Waiting for download... Downloaded {state.downloaded_bytes} bytes, need at least {end_pos} bytes")
                time.sleep(0.1)

            if state.stop_event.is_set():
                break

            # Check if we've processed everything
            if state.download_complete and start_pos >= state.downloaded_bytes:
                break

            # Read chunk from file
            try:
                with open(temp_file_path, 'rb') as f:
                    f.seek(start_pos)
                    chunk_data = f.read(chunk_size + overlap)
            except Exception as e:
                debug(f"Error reading chunk: {e}")
                time.sleep(0.1)
                continue

            if not chunk_data:
                if state.download_complete:
                    break
                time.sleep(0.1)
                continue

            # Determine actual end position
            actual_end = start_pos + len(chunk_data)

            # Search in the chunk
            content = chunk_data.decode('utf-8', errors='ignore')

            # Search for fingerprint
            if fingerprint is None:
                fp_match = re.search(fp_pattern_complete, content)
                if fp_match:
                    fingerprint = fp_match.group(1).strip('\x00')
                    state.fingerprint = fingerprint
                    debug(f"Found fingerprint: {fingerprint}")

            # Search for security patch
            if security_patch is None:
                sp_match = re.search(sp_pattern_complete, content)
                if sp_match:
                    security_patch = sp_match.group(1).strip('\x00')
                    state.security_patch = security_patch
                    debug(f"Found security patch: {security_patch}")

            # Stop only if BOTH are found
            if fingerprint and security_patch:
                debug(f"Found both fingerprint and security patch, stopping")
                state.stop_event.set()
                break

            # Progress reporting
            if state.file_size > 0:
                # Always show processing progress
                percent = (actual_end * 100) // state.file_size
                print(f"Processing bytes 0x{start_pos:x} to 0x{actual_end:x} ({percent}%)")

                # Show download progress only if not 100% complete
                if state.downloaded_bytes < state.file_size:
                    percent_dl = (state.downloaded_bytes * 100) // state.file_size
                    print(f"Downloaded {state.downloaded_bytes}/{state.file_size} bytes ({percent_dl}%)")
            else:
                debug(f"Processing bytes 0x{start_pos:x} to 0x{actual_end:x}")

            i += 1

        # Wait for download thread to finish
        download_t.join(timeout=5)

        # If found, return (delete temp file on early exit)
        if fingerprint and security_patch:
            debug(f"Found fingerprint: {fingerprint}, security_patch: {security_patch}")
            try:
                os.remove(temp_file_path)
                debug(f"Deleted temp file after early exit")
            except Exception as e:
                debug(f"Failed to delete temp file: {e}")
            return fingerprint, security_patch

        # If not found after processing all chunks, try fallback
        if fingerprint is None or security_patch is None:
            # Check if we were aborted
            if state.stop_event.is_set():
                debug("Processing aborted by user, skipping fallback")
                return None, None

            # Check if download is complete before attempting fallback
            if not state.download_complete:
                debug(f"Download incomplete ({state.downloaded_bytes}/{state.file_size} bytes), cannot use fallback")
                return None, None

            # Check if download ended with an error (e.g. timeout after all retries)
            if state.download_error:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Download did not complete successfully ({state.downloaded_bytes}/{state.file_size} bytes). Skipping full-file processing.")
                return None, None

            if os.path.exists(temp_file_path):
                debug(f"Processing full file with get_pif_from_image: {temp_file_path}")
                try:
                    props_dir = get_pif_from_image(temp_file_path)
                    if props_dir and os.path.exists(props_dir):
                        # Read prop files from the props directory
                        prop_files = [os.path.join(props_dir, f) for f in os.listdir(props_dir) if os.path.isfile(os.path.join(props_dir, f))]
                        if prop_files:
                            # Parse prop files into a dictionary
                            processed_dict = {}
                            for pathname in reversed(prop_files):
                                with open(pathname, 'r', encoding='ISO-8859-1', errors="replace") as f:
                                    content = f.readlines()
                                contentList = [x.strip().split('#')[0].split('=', 1) for x in content if '=' in x.split('#')[0]]
                                contentDict = dict(contentList)
                                processed_dict.update(contentDict)

                                # Apply the substitution to the values in processed_dict
                                for k, v in contentDict.items():
                                    for x in v.split('$')[1:]:
                                        key = re.findall(r'\w+', x)[0]
                                        v = v.replace(f'${key}', processed_dict[key])
                                    processed_dict[k] = v.strip()

                            # Extract fingerprint
                            if fingerprint is None:
                                fp_keys = ['ro.build.fingerprint', 'ro.system.build.fingerprint', 'ro.product.build.fingerprint', 'ro.vendor.build.fingerprint']
                                fingerprint = get_first_match(processed_dict, fp_keys, exclude_values=['generic', 'mainline', 'unknown'])
                                debug(f"Found fingerprint from build.prop: {fingerprint}")

                            # Extract security_patch
                            if security_patch is None:
                                sp_keys = ['ro.build.version.security_patch', 'ro.system.build.version.security_patch', 'ro.vendor.build.version.security_patch']
                                security_patch = get_first_match(processed_dict, sp_keys, exclude_values=['generic', 'mainline', 'unknown'])
                                debug(f"Found security_patch from build.prop: {security_patch}")

                            if fingerprint and security_patch:
                                debug(f"Successfully extracted from full file processing")
                                # Keep temp file for debugging
                                return fingerprint, security_patch
                except Exception as e:
                    debug(f"Error processing with get_pif_from_image: {e}")

        # If still not found
        if fingerprint is None or security_patch is None:
            print(f"⚠️ Could not extract required information.")

        # Clean up temp file if it still exists
        if os.path.exists(temp_file_path):
            try:
                os.remove(temp_file_path)
                debug(f"Deleted temp file: {temp_file_path}")
            except Exception as e:
                debug(f"Failed to delete temp file: {e}")

        return fingerprint, security_patch

    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in get_fp_sp_from_incremental_remote_file")
        traceback.print_exc()
        # Clean up temp file on exception
        if 'temp_file_path' in locals() and temp_file_path and os.path.exists(temp_file_path):
            try:
                os.remove(temp_file_path)
                debug(f"Deleted temp file after exception: {temp_file_path}")
            except Exception:
                pass
        return None, None


# ============================================================================
#                Function extract_builds_from_metadata
# ============================================================================
def extract_builds_from_metadata(build_text):
    if build_text is None:
        return []

    text = str(build_text).replace('\r', '\n').strip()
    if not text:
        return []

    matches = []
    for line in text.split('\n'):
        stripped_line = re.sub(r'\s*\(.*?\)', '', line).strip()
        if not stripped_line or stripped_line.lower() in {'build', 'builds'}:
            continue

        # The Android beta metadata can contain either:
        #  - multiple build IDs on the same line: "CP41...A8 CP41...A6"
        #  - concatenated build IDs with no separator: "CP41...A8CP41...A6"
        #  - a final build entry with comments: "BP31...A1 (Pixel 6)"
        chunks = re.split(r'(?<=[A-Za-z0-9])(?=[A-Z]{2}\d{2}\.)', stripped_line)
        for chunk in chunks:
            chunk = chunk.strip()
            if not chunk:
                continue
            found = re.findall(r'[A-Z]{2}\d{2}\.\d{6}\.\d{3}(?:\.[A-Z0-9]+)*', chunk, flags=re.IGNORECASE)
            if found:
                matches.extend(found)
                continue

            sanitized = re.sub(r'[^A-Za-z0-9.]+', '', chunk)
            if sanitized and sanitized.lower() not in {'build', 'builds'}:
                matches.append(sanitized)

    unique_matches = []
    seen = set()
    for match in matches:
        normalized = match.strip()
        lowered = normalized.lower()
        if not normalized or lowered in seen:
            continue
        seen.add(lowered)
        unique_matches.append(normalized)

    return unique_matches


# ============================================================================
#                Function build_matches_filename
# ============================================================================
def build_matches_filename(build_text, zip_filename):
    if not build_text or not zip_filename:
        return False

    zip_name = str(zip_filename).lower()
    for build in extract_builds_from_metadata(build_text):
        if build.lower() in zip_name:
            return True
    return False


# ============================================================================
#                Function normalize_security_patch_level
# ============================================================================
def normalize_security_patch_level(value):
    if value is None:
        return ""

    text = str(value).strip()
    if not text or text.lower() in {'unknown', 'n/a', 'none'}:
        return ""

    # Reject property-name strings like "com.android.build.system.security_patch"
    # which are not valid patch dates and should not be used as a PIF field.
    if '.security_patch' in text or '.build.' in text:
        if not re.match(r'^\d{4}-\d{2}-\d{2}$', text):
            return ""

    if re.match(r'^\d{4}-\d{2}-\d{2}$', text):
        return text
    if re.match(r'^\d{4}-\d{2}$', text):
        return f"{text}-05"

    try:
        return datetime.strptime(text, '%B %Y').strftime('%Y-%m-05')
    except ValueError:
        pass

    try:
        return datetime.strptime(text, '%B %d, %Y').strftime('%Y-%m-%d')
    except ValueError:
        pass

    return text if re.match(r'^\d{4}-\d{2}-\d{2}$', text) else ""


# ============================================================================
#                Function beta_data_is_usable
# ============================================================================
def beta_data_is_usable(fingerprint, security_patch):
    return bool(fingerprint) and bool(str(security_patch or '').strip())


# ============================================================================
#                Function download_thread
# ============================================================================
def download_thread(state, url, temp_file_path):
    max_retries = 3
    attempt = 0
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", urllib3.exceptions.InsecureRequestWarning)

            while attempt < max_retries and not state.stop_event.is_set():
                attempt += 1
                resume_pos = state.downloaded_bytes
                if resume_pos > 0:
                    debug(f"Resuming download from byte {resume_pos} (attempt {attempt}/{max_retries})")
                else:
                    debug(f"Starting download (attempt {attempt}/{max_retries})")

                try:
                    # Open temp file — append if resuming, write fresh otherwise
                    file_mode = 'ab' if resume_pos > 0 else 'wb'
                    headers = {"Accept-Encoding": "identity"}
                    if resume_pos > 0:
                        headers["Range"] = f"bytes={resume_pos}-"

                    response = requests.get(url, headers=headers, stream=True, verify=False, timeout=60)

                    if resume_pos > 0:
                        content_range = response.headers.get('Content-Range', '')
                        # Content-Range: bytes 1234-5678/9999
                        cr_match = re.search(r'/(\d+)$', content_range)
                        if cr_match:
                            state.file_size = int(cr_match.group(1))
                    else:
                        cl = response.headers.get('Content-Length', 0)
                        if cl:
                            state.file_size = int(cl)
                    debug(f"File size: {state.file_size} bytes")

                    with open(temp_file_path, file_mode) as temp_file:
                        while not state.stop_event.is_set():
                            data = response.raw.read(8192)

                            if not data:
                                # Check if we've reached end of stream
                                time.sleep(0.1)
                                data = response.raw.read(8192)
                                if not data:
                                    break

                            temp_file.write(data)
                            state.downloaded_bytes += len(data)

                    # If we reach here without exception the download finished
                    state.download_complete = True
                    debug(f"Download thread complete: {state.downloaded_bytes} bytes")
                    return

                except Exception as e:
                    debug(f"Download thread error on attempt {attempt}/{max_retries}: {e}")
                    if attempt >= max_retries:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Download failed after {max_retries} attempts: {e}")
                        state.download_error = True
                    else:
                        debug(f"Retrying download...")
                        time.sleep(2)

    except Exception as e:
        debug(f"Download thread fatal error: {e}")
        state.download_error = True
    finally:
        # Always mark complete so the main loop is not left waiting
        state.download_complete = True


# ============================================================================
#                               Function partial_extract
# ============================================================================
def partial_extract(content, extract_file):
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zip_file:
            debug(f"Files in the partial ZIP content:")
            debug(zip_file.namelist())
            # Extracting a specific file by name
            with zip_file.open(extract_file) as file:
                content = file.read()
                return content
    except zipfile.BadZipFile as e:
        print("Unable to read ZIP file:", e)
    except KeyError:
        print("Target file not found in ZIP content.")
    except Exception as e:
        print("An error occurred:", e)


# ============================================================================
#                               Function format_memory_size
# ============================================================================
def get_printable_memory():
    try:
        free_memory, total_memory = get_free_memory()
        formatted_free_memory = format_memory_size(free_memory)
        formatted_total_memory = format_memory_size(total_memory)
        return f"Available Free Memory: {formatted_free_memory} / {formatted_total_memory}"
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in get_printable_memory function")
        traceback.print_exc()


# ============================================================================
#                               Function device_has_update
# ============================================================================
def device_has_update(data, device_id, target_date):
    try:
        if not data:
            return False
        if device_id in data:
            device_data = data[device_id]

            for download_type in ['ota', 'factory']:
                for download_entry in device_data[download_type]:
                    download_date = download_entry['date']
                    # Compare the download date with the target date
                    if download_date > target_date:
                        return True
        return False
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in device_has_update function")
        traceback.print_exc()


# ============================================================================
#                     Function fetch_canary_miner_catalog
# ============================================================================
def fetch_canary_miner_catalog(catalog_path=None):
    if catalog_path is None:
        catalog_path = os.path.join(get_config_path(), 'canary_miner_catalog.json').strip()

    try:
        catalog_url = f'https://raw.githubusercontent.com/Vagelis1608/get_the_canary_miner/refs/heads/{get_config().canary_miner_channel}/catalog.json'
        if 'github.com' in catalog_url and '/blob/' in catalog_url:
            catalog_url = catalog_url.replace('https://github.com/', 'https://raw.githubusercontent.com/').replace('/blob/', '/')

        res = request_with_fallback(method='GET', url=catalog_url)
        if res == 'ERROR':
            return None, catalog_path

        content = res.content if hasattr(res, 'content') else res.text
        text = content if isinstance(content, str) else (bytes(content).decode('utf-8', errors='replace') if isinstance(content, (bytes, memoryview)) else str(content))

        try:
            catalog_json = json.loads(text)
            with open(catalog_path, 'w', encoding='utf-8') as f:
                json.dump(catalog_json, f, indent=2)
            return catalog_json, catalog_path
        except Exception:
            with open(catalog_path, 'w', encoding='utf-8') as f:
                f.write(text)
            return None, catalog_path
    except Exception:
        return (None, catalog_path) if catalog_path else (None, None)


# ============================================================================
#                               Function get_google_images
# ============================================================================
def get_google_images(save_to=None):
    try:
        COOKIE = {'Cookie': 'devsite_wall_acks=nexus-ota-tos,nexus-image-tos,watch-image-tos,watch-ota-tos'}
        data = {}

        if save_to is None:
            save_to = os.path.join(get_config_path(), "google_images.json").strip()

        # Fetch the Beta OTA and Beta Factory image data
        ota_beta_data, factory_beta_data, ota_error, factory_error = get_beta_links()
        if ota_beta_data and ota_beta_data.build:
            ota_build_id = ota_beta_data.build
        else:
            ota_build_id = ''
        if factory_beta_data and factory_beta_data.build:
            factory_build_id = factory_beta_data.build
        else:
            factory_build_id = ''

        for image_type in ['ota', 'factory', 'ota-watch', 'factory-watch']:
            url = ''
            download_type = ''
            device_type = ''
            if image_type == 'ota':
                url = "https://developers.google.com/android/ota"
                download_type = "ota"
                device_type = "phone"
            elif image_type == 'factory':
                url = "https://developers.google.com/android/images"
                download_type = "factory"
                device_type = "phone"
            elif image_type == 'ota-watch':
                url = "https://developers.google.com/android/ota-watch"
                download_type = "ota"
                device_type = "watch"
            elif image_type == 'factory-watch':
                url = "https://developers.google.com/android/images-watch"
                download_type = "factory"
                device_type = "watch"

            response = request_with_fallback(method='GET', url=url, headers=COOKIE)
            marlin_flag = False
            if response != 'ERROR':
                html = response.text
                soup = BeautifulSoup(html, 'html.parser')

                # Find all the <h2> elements containing device names
                device_elements = soup.find_all('h2')
            else:
                device_elements = []

            # Iterate through the device elements
            for device_element in device_elements:
                # Check if the text of the <h2> element should be skipped
                if device_element.text.strip() in [
                        "Terms and conditions",
                        "Updating instructions",
                        "Updating Pixel 6, Pixel 6 Pro, and Pixel 6a devices to Android 13 for the first time",
                        "Use Android Flash Tool",
                        "Flashing instructions",
                        "Special instructions for updating Pixel 6, Pixel 6 Pro, and Pixel 6a devices to Android 13 for the first time",
                        "Manual flashing instructions",
                        "Special instructions for updating Pixel devices to the May 2025 monthly release"
                    ]:
                    continue

                # Extract the device name from the 'id' attribute
                device_id = device_element.get('id')

                # Skip if device_id is None or empty or one of the known invalid ids
                if not device_id or device_id in [
                        "key-takeaways-panel-title"
                    ]:
                    continue

                                # Extract the device name from the 'id' attribute
                device_class = device_element.get('class')
                if device_class and ("no-link" in device_class or "hide-from-toc" in device_class):
                    # debug(f"Skipping element with class: {device_class} and id: {device_id}")
                    continue

                # Extract the device label from the text and strip "id", if it fails, skip it
                try:
                    data_text = device_element.get('data-text')
                    if data_text is None:
                        raise ValueError("missing data-text attribute")

                    data_text = str(data_text).strip('"')
                    parts = data_text.split('" for ')
                    if len(parts) < 2:
                        raise ValueError(f"unexpected device format: {data_text}")

                    device_label = parts[1]
                except Exception:
                    print(f"⚠️ {datetime.now():%Y-%m-%d %H:%M:%S} WARNING: Skipping element [{device_id}] with unexpected device format: {device_element.get('data-text')}")
                    continue

                # Initialize a dictionary to store the device's downloads for both OTA and Factory
                downloads_dict = {'ota': [], 'factory': []}

                # Find the <table> element following the <h2> for each device
                table = device_element.find_next('table')
                if table is None:
                    print(f"⚠️ {datetime.now():%Y-%m-%d %H:%M:%S} WARNING: Skipping device [{device_id}] because no table was found for this section")
                    continue

                # Find all <tr> elements in the table
                rows = table.find_all('tr')

                # For factory images, the table format changes from Marlin onwards
                if device_id == 'marlin':
                    marlin_flag = True

                for row in rows:
                    # Extract the fields from each <tr> element
                    columns = row.find_all('td')
                    version = ''
                    with contextlib.suppress(Exception):
                        version = columns[0].text.strip()

                    # Different extraction is necessary per type
                    download_url = ''
                    sha256_checksum = ''
                    if image_type in ['ota', 'ota-watch'] or (marlin_flag and image_type == "factory"):
                        with contextlib.suppress(Exception):
                            if len(columns) > 2:
                                sha256_checksum = columns[2].text.strip()
                        with contextlib.suppress(Exception):
                            if len(columns) > 1:
                                link = columns[1].find('a')
                                if link is not None and 'href' in link.attrs:
                                    download_url = link['href']
                    elif image_type in ['factory', 'factory-watch']:
                        with contextlib.suppress(Exception):
                            if len(columns) > 2:
                                link = columns[2].find('a')
                                if link is not None and 'href' in link.attrs:
                                    download_url = link['href']
                        with contextlib.suppress(Exception):
                            if len(columns) > 3:
                                sha256_checksum = columns[3].text.strip()

                    date = ''
                    with contextlib.suppress(Exception):
                        date_match = re.search(r'\b(\d{6})\b', version)
                        date = None
                        if date_match:
                            date = date_match[1]
                        else:
                            date = extract_date_from_google_version(version)

                    # Create a dictionary for each download
                    download_info = {
                        'version': version,
                        'url': download_url,
                        'sha256': sha256_checksum,
                        'date': date
                    }

                    # Check if the download entry already exists, and only add it if it's a new entry
                    if download_info not in downloads_dict[download_type]:
                        downloads_dict[download_type].append(download_info)

                # Add the device name (using 'device_id') and device label (using 'device_label') to the data dictionary
                if device_id not in data:
                    data[device_id] = {
                        'label': device_label,
                        'type': device_type,
                        'ota': [],
                        'factory': []
                    }

                # Append the downloads to the corresponding list based on download_type
                data[device_id]['ota'].extend(downloads_dict['ota'])
                data[device_id]['factory'].extend(downloads_dict['factory'])

                beta_entries = []

                # Check if we have valid beta data for OTA
                if ota_beta_data and isinstance(ota_beta_data, BetaData) and hasattr(ota_beta_data, 'devices'):
                    for beta_item in ota_beta_data.devices:
                        if device_label == beta_item['device']:
                            if beta_item['error']:
                                the_version = f"⚠️ OTA - {beta_item['category']} ({ota_build_id}) - Problem with wrong build or hash"
                            else:
                                the_version = f"OTA - {beta_item['category']} ({ota_build_id})"
                            beta_info = {
                                'version': the_version,
                                'url': beta_item['url'],
                                'sha256': beta_item['hash'],
                                'date': datetime.now().strftime('%y%m%d')
                            }
                            beta_entries.append(beta_info)

                # Check if we have valid beta data for Factory
                if factory_beta_data and isinstance(factory_beta_data, BetaData) and hasattr(factory_beta_data, 'devices'):
                    for beta_item in factory_beta_data.devices:
                        if device_label == beta_item['device']:
                            if beta_item['error']:
                                the_version = f"⚠️ Factory - {beta_item['category']} ({factory_build_id}) - Problem with wrong build or hash"
                            else:
                                the_version = f"Factory - {beta_item['category']} ({factory_build_id})"
                            beta_info = {
                                'version': f"Factory - {beta_item['category']} ({factory_build_id})",
                                'url': beta_item['url'],
                                'sha256': beta_item['hash'],
                                'date': datetime.now().strftime('%y%m%d')
                            }
                            beta_entries.append(beta_info)

                # Only add beta list if there are actual beta entries
                if beta_entries:
                    data[device_id]['beta'] = beta_entries

        # Attempt to fetch and incorporate canary miner catalog if available
        try:
            catalog, catalog_path = fetch_canary_miner_catalog()
            if not catalog_path:
                catalog_path = os.path.join(get_config_path(), 'canary_miner_catalog.json').strip()

            if not catalog and catalog_path and os.path.exists(catalog_path):
                try:
                    with open(catalog_path, 'r', encoding='utf-8') as f:
                        catalog = json.load(f)
                except Exception:
                    catalog = None

            if catalog:
                def extract_sha256_from_url(u):
                    if not u:
                        return ''
                    m = re.search(r"([a-fA-F0-9]{64})", u)
                    if m:
                        return m.group(1)
                    # fallback: last path segment without extension
                    try:
                        name = os.path.basename(urlparse(u).path)
                        # strip extension
                        name = os.path.splitext(name)[0]
                        return name
                    except Exception:
                        return ''

                # Build by_device from catalog structure. Catalog typically has top-level 'canaries' and 'betas'.
                by_device = {}
                if isinstance(catalog, dict):
                    for section_name in ('canaries', 'betas'):
                        section = catalog.get(section_name, {})
                        if not isinstance(section, dict):
                            continue
                        for device_key, device_obj in section.items():
                            releases = []
                            try:
                                releases = device_obj.get('releases', [])
                            except Exception:
                                continue
                            for rel in releases:
                                try:
                                    releaseId = rel.get('releaseId', '') if isinstance(rel, dict) else ''
                                    buildName = rel.get('buildName', '') if isinstance(rel, dict) else ''
                                    url_field = rel.get('url', '') if isinstance(rel, dict) else ''
                                    typ = 'canaries' if section_name == 'canaries' else 'betas'
                                    version = ''
                                    if releaseId and buildName:
                                        version = f"{releaseId} - {buildName}"
                                    elif releaseId:
                                        version = str(releaseId)
                                    elif buildName:
                                        version = str(buildName)
                                    sha = extract_sha256_from_url(url_field)
                                    date = None
                                    if buildName:
                                        m = re.search(r"(\d{6})", str(buildName))
                                        if m:
                                            date = m.group(1)
                                    entry = {'version': version, 'url': url_field, 'sha256': sha, 'date': date}
                                    if device_key not in by_device:
                                        by_device[device_key] = {'canaries': [], 'betas': []}
                                    by_device[device_key][typ].append(entry)
                                except Exception:
                                    continue
                elif isinstance(catalog, list):
                    # fallback: try to process list items
                    for item in catalog:
                        try:
                            if not isinstance(item, dict):
                                continue
                            device_key = get_first_match(item, ['device', 'codename', 'product', 'device_codename'])
                            releaseId = get_first_match(item, ['releaseId', 'release', 'channel'])
                            buildName = get_first_match(item, ['buildName', 'build', 'name'])
                            url_field = get_first_match(item, ['url', 'downloadUrl', 'link'])
                            typ = 'betas'
                            lower = (str(releaseId) + ' ' + str(buildName)).lower()
                            if 'canary' in lower or 'canary' in str(releaseId).lower():
                                typ = 'canaries'
                            version = ''
                            if releaseId and buildName:
                                version = f"{releaseId} - {buildName}"
                            elif releaseId:
                                version = str(releaseId)
                            elif buildName:
                                version = str(buildName)
                            sha = extract_sha256_from_url(url_field)
                            date = None
                            if buildName:
                                m = re.search(r"(\d{6})", str(buildName))
                                if m:
                                    date = m.group(1)
                            entry = {'version': version, 'url': url_field, 'sha256': sha, 'date': date}
                            if device_key not in by_device:
                                by_device[device_key] = {'canaries': [], 'betas': []}
                            by_device[device_key][typ].append(entry)
                        except Exception:
                            continue

                # merge into existing data
                for dev_key, lists in by_device.items():
                    # try to find matching device id in data; device ids in data are keys like 'redfin'.
                    # If device_key matches any of device label or id, attach; otherwise skip.
                    target_key = None
                    if dev_key in data:
                        target_key = dev_key
                    else:
                        # try match by label
                        for did, dval in data.items():
                            label = dval.get('label', '')
                            if label and dev_key and dev_key.lower() in label.lower():
                                target_key = did
                                break
                    if not target_key:
                        # if blank device_key, skip
                        continue

                    # sort newest first by date (None treated as 0)
                    def sort_key(e):
                        try:
                            return int(e['date']) if e.get('date') else 0
                        except Exception:
                            return 0

                    if lists.get('canaries'):
                        sorted_can = sorted(lists['canaries'], key=sort_key, reverse=True)
                        data[target_key]['canaries'] = sorted_can
                    if lists.get('betas'):
                        sorted_bet = sorted(lists['betas'], key=sort_key, reverse=True)
                        # Preserve existing 'beta' key used elsewhere; also add 'betas' for All Betas submenu
                        data[target_key]['betas'] = sorted_bet
        except Exception:
            pass

        # Convert to JSON
        json_data = json.dumps(data, indent=2)

        # Save
        with open(save_to, 'w', encoding='utf-8') as json_file:
            json_file.write(json_data)
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in get_google_images function")
        traceback.print_exc()


# ============================================================================
#                         extract_date_from_google_version
# ============================================================================
def extract_date_from_google_version(version_string):
    try:
        # pattern to find a 3-letter month followed by a year
        pattern = re.compile(r'(\b[A-Za-z]{3}\s\d{4}\b)')
        match = pattern.search(version_string)

        if match:
            date_str = match.group()
            date_obj = datetime.strptime(date_str, '%b %Y')
            # convert to yymm01
            return date_obj.strftime('%y%m01')
        return None
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in extract_date_from_google_version function")
        traceback.print_exc()


# ============================================================================
#                               Function download_file
# ============================================================================
def download_file(url, filename=None, callback=None, stream=True):
    if not url:
        return
    print(f"\n{datetime.now():%Y-%m-%d %H:%M:%S} Downloading: {url} ...")
    start = time.time()

    try:
        response = request_with_fallback(method='GET', url=url, stream=stream)
        config_path = get_config_path()
        if not filename:
            filename = os.path.basename(urlparse(url).path)
        downloaded_file_path = os.path.join(config_path, 'tmp', filename)
        if isinstance(response, str):
            return 'ERROR'
        with open(downloaded_file_path, "wb") as fd:
            for chunk in response.iter_content(chunk_size=131072):
                fd.write(chunk)
        # check if filename got downloaded
        if not os.path.exists(downloaded_file_path):
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to download file from  {url}\n")
            print("Aborting ...\n")
            return 'ERROR'
        end = time.time()
        print(f"\nℹ️ {datetime.now():%Y-%m-%d %H:%M:%S} Download: {filename} completed! in {math.ceil(end - start)} seconds")
        # Call the callback function if provided
        if callback:
            callback()
        return downloaded_file_path
    except Exception:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to download file from  {url}\n")
        traceback.print_exc()
        return 'ERROR'


# ============================================================================
#                               Function get_first_match
# ============================================================================
def get_first_match(dictionary, keys, exclude_values=None):
    try:
        for key in keys:
            if key in dictionary:
                value = dictionary[key]
                if exclude_values and any(str(v).lower() in str(value).lower() for v in exclude_values):
                    continue
                break
        else:
            value = ''
        return value
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in get_first_match function")
        traceback.print_exc()


# ============================================================================
#                               Function delete_keys_from_dict
# ============================================================================
def delete_keys_from_dict(dictionary, keys):
    try:
        for key in keys:
            if key in dictionary:
                del dictionary[key]
        return dictionary
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in delete_keys_from_dict function")
        traceback.print_exc()


# ============================================================================
#                               Function is_valid_json
# ============================================================================
def is_valid_json(json_str) -> bool:
    try:
        json.loads(json_str)
        return True
    except Exception:
        try:
            json5.loads(json_str)
            return True
        except Exception:
            return False


# ============================================================================
#                               Function process_dict
# ============================================================================
def process_dict(the_dict, add_missing_keys=False, pif_flavor='', set_first_api=None, sort_data=False, keep_all=False):
    try:
        module_versionCode = 0
        module_flavor = None
        config = get_config()
        with contextlib.suppress(Exception):
            module_flavor = pif_flavor.split('_')[0]
            module_versionCode = int(pif_flavor.split('_')[1])
        if module_flavor is None or module_flavor == '':
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unable to determine module flavor.")
            return ''
        if module_versionCode == 0:
            module_versionCode = 9999999
        android_devices = get_android_devices()
        device_dict = {}
        autofill = False
        if add_missing_keys:
            device = get_phone()
            if device:
                device_dict = device.props.property
                autofill = True
            else:
                print("ERROR: Device is unavailable to add missing fields from device.")

        # FINGERPRINT
        fp_ro_product_brand = ''
        fp_ro_product_name = ''
        fp_ro_product_device = ''
        fp_ro_build_version_release = ''
        fp_ro_build_id = ''
        fp_ro_build_version_incremental = ''
        fp_ro_build_type = ''
        fp_ro_build_tags = ''
        keys = ['ro.build.fingerprint', 'ro.system.build.fingerprint', 'ro.product.build.fingerprint', 'ro.vendor.build.fingerprint']
        ro_build_fingerprint = get_first_match(the_dict, keys, exclude_values=['generic', 'mainline', 'unknown'])
        if ro_build_fingerprint != '':
            the_dict = delete_keys_from_dict(the_dict, keys)
        if autofill and ro_build_fingerprint == '':
            ro_build_fingerprint = get_first_match(device_dict, keys, exclude_values=['generic', 'mainline', 'unknown'])
        if ro_build_fingerprint:
            # Let's extract props from fingerprint in case we need them
            pattern = r'([^\/]*)\/([^\/]*)\/([^:]*):([^\/]*)\/([^\/]*)\/([^:]*):([^\/]*)\/([^\/]*)$'
            match = re.search(pattern, ro_build_fingerprint)
            if match and match.lastindex == 8:
                fp_ro_product_brand = match[1]
                fp_ro_product_name = match[2]
                fp_ro_product_device = match[3]
                fp_ro_build_version_release = match[4]
                fp_ro_build_id = match[5]
                fp_ro_build_version_incremental = match[6]
                fp_ro_build_type = match[7]
                fp_ro_build_tags = match[8]

        # PRODUCT
        keys = ['ro.product.name', 'ro.product.system.name', 'ro.product.product.name', 'ro.product.vendor.name', 'ro.vendor.product.name']
        ro_product_name = get_first_match(the_dict, keys, exclude_values=['generic', 'mainline', 'unknown'])
        if ro_product_name != '':
            the_dict = delete_keys_from_dict(the_dict, keys)
        if (not ro_product_name or any(keyword in ro_product_name.lower() for keyword in ['mainline', 'generic'])) and fp_ro_product_name:
            debug(f"Properties for PRODUCT are extracted from FINGERPRINT: {fp_ro_product_name}")
            ro_product_name = fp_ro_product_name
        if autofill and ro_product_name == '':
            ro_product_name = get_first_match(device_dict, keys, exclude_values=['generic', 'mainline', 'unknown'])

        # DEVICE (ro.build.product os fallback, keep it last)
        keys = ['ro.product.device', 'ro.product.system.device', 'ro.product.product.device', 'ro.product.vendor.device', 'ro.vendor.product.device', 'ro.build.product']
        ro_product_device = get_first_match(the_dict, keys, exclude_values=['generic', 'mainline', 'unknown'])
        if ro_product_device != '':
            the_dict = delete_keys_from_dict(the_dict, keys)
        if (not ro_product_device or any(keyword in ro_product_device.lower() for keyword in ['mainline', 'generic'])) and fp_ro_product_device:
            debug(f"Properties for DEVICE are extracted from FINGERPRINT: {fp_ro_product_device}")
            ro_product_device = fp_ro_product_device
        if autofill and ro_product_device == '':
            ro_product_device = get_first_match(device_dict, keys, exclude_values=['generic', 'mainline', 'unknown'])

        # MANUFACTURER
        keys = ['ro.product.manufacturer', 'ro.product.system.manufacturer', 'ro.product.product.manufacturer', 'ro.product.vendor.manufacturer', 'ro.vendor.product.manufacturer']
        ro_product_manufacturer = get_first_match(the_dict, keys, exclude_values=['generic', 'mainline', 'unknown'])
        if ro_product_manufacturer != '':
            the_dict = delete_keys_from_dict(the_dict, keys)
        if autofill and ro_product_manufacturer == '':
            ro_product_manufacturer = get_first_match(device_dict, keys, exclude_values=['generic', 'mainline', 'unknown'])

        # BRAND
        keys = ['ro.product.brand', 'ro.product.system.brand', 'ro.product.product.brand', 'ro.product.vendor.brand', 'ro.vendor.product.brand']
        ro_product_brand = get_first_match(the_dict, keys, exclude_values=['generic', 'mainline', 'unknown'])
        if ro_product_brand != '':
            the_dict = delete_keys_from_dict(the_dict, keys)
        if (ro_product_brand is None or ro_product_brand == '') and fp_ro_product_brand != '':
            debug(f"Properties for BRAND are not found, using value from FINGERPRINT: {fp_ro_product_brand}")
            ro_product_brand = fp_ro_product_brand
        if autofill and ro_product_brand == '':
            ro_product_brand = get_first_match(device_dict, keys, exclude_values=['generic', 'mainline', 'unknown'])

        # MODEL
        keys = ['ro.product.model', 'ro.product.system.model', 'ro.product.product.model', 'ro.product.vendor.model', 'ro.vendor.product.model']
        ro_product_model = get_first_match(the_dict, keys, exclude_values=['generic', 'mainline', 'unknown'])
        if (not ro_product_model or any(keyword in ro_product_model.lower() for keyword in ['mainline', 'generic'])):
            ro_product_model_bak = ro_product_model
            # get it from vendor/build.prop (ro.product.vendor.model)
            ro_product_vendor_model = get_first_match(the_dict, ['ro.product.vendor.model'], exclude_values=['generic', 'mainline', 'unknown'])
            if ro_product_vendor_model and ro_product_vendor_model != '':
                ro_product_model = ro_product_vendor_model
            else:
                # If it is a Google device
                if ro_product_manufacturer == 'Google':
                # get model from android_devices if it is a Google device
                    try:
                        ro_product_model = android_devices[ro_product_device]['device']
                    except KeyError:
                        ro_product_model = ro_product_model_bak
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Key '{ro_product_device}' not found in android_devices.\nMODEL field could be wrong")
        if ro_product_model != '':
            the_dict = delete_keys_from_dict(the_dict, keys)
        if autofill and ro_product_model == '':
            ro_product_model = get_first_match(device_dict, keys, exclude_values=['generic', 'mainline', 'unknown'])

        # SECURITY_PATCH
        keys = ['ro.build.version.security_patch', 'ro.vendor.build.security_patch']
        ro_build_version_security_patch = get_first_match(the_dict, keys, exclude_values=['generic', 'mainline', 'unknown'])
        if ro_build_version_security_patch != '':
            the_dict = delete_keys_from_dict(the_dict, keys)
        if autofill and ro_build_version_security_patch == '':
            ro_build_version_security_patch = get_first_match(device_dict, keys, exclude_values=['generic', 'mainline', 'unknown'])

        # FIRST_API_LEVEL
        keys = ['ro.product.first_api_level', 'ro.board.first_api_level', 'ro.board.api_level', 'ro.build.version.sdk', 'ro.system.build.version.sdk', 'ro.build.version.sdk', 'ro.system.build.version.sdk', 'ro.vendor.build.version.sdk', 'ro.product.build.version.sdk']
        if set_first_api:
            ro_product_first_api_level = set_first_api
        else:
            ro_product_first_api_level = get_first_match(the_dict, keys, exclude_values=['generic', 'mainline', 'unknown'])
            if ro_product_first_api_level and int(ro_product_first_api_level) > 32:
                ro_product_first_api_level = '32'
            if autofill and ro_product_first_api_level == '':
                ro_product_first_api_level = get_first_match(device_dict, keys, exclude_values=['generic', 'mainline', 'unknown'])
        if ro_product_first_api_level != '':
            the_dict = delete_keys_from_dict(the_dict, keys)

        # BUILD_ID
        keys = ['ro.build.id']
        ro_build_id = get_first_match(the_dict, keys, exclude_values=['generic', 'mainline', 'unknown'])
        if ro_build_id != '':
            the_dict = delete_keys_from_dict(the_dict, keys)
        if (ro_build_id is None or ro_build_id == '') and fp_ro_build_id != '':
            debug(f"Properties for ID are not found, using value from FINGERPRINT: {fp_ro_build_id}")
            ro_build_id = fp_ro_build_id
        if autofill and ro_build_id == '':
            ro_build_id = get_first_match(device_dict, keys, exclude_values=['generic', 'mainline', 'unknown'])

        # RELEASE
        keys = ['ro.build.version.release']
        ro_build_version_release = get_first_match(the_dict, keys, exclude_values=['generic', 'mainline', 'unknown'])
        if ro_build_version_release != '':
            the_dict = delete_keys_from_dict(the_dict, keys)
        if (ro_build_version_release is None or ro_build_version_release == '') and fp_ro_build_version_release != '':
            debug(f"Properties for RELEASE are not found, using value from FINGERPRINT: {fp_ro_build_version_release}")
            ro_build_version_release = fp_ro_build_version_release
        if autofill and ro_build_version_release == '':
            ro_build_version_release = get_first_match(device_dict, keys, exclude_values=['generic', 'mainline', 'unknown'])

        # INCREMENTAL
        keys = ['ro.build.version.incremental']
        ro_build_version_incremental = get_first_match(the_dict, keys, exclude_values=['generic', 'mainline', 'unknown'])
        if ro_build_version_incremental != '':
            the_dict = delete_keys_from_dict(the_dict, keys)
        if (ro_build_version_incremental is None or ro_build_version_incremental == '') and fp_ro_build_version_incremental != '':
            debug(f"Properties for INCREMENTAL are not found, using value from FINGERPRINT: {fp_ro_build_version_incremental}")
            ro_build_version_incremental = fp_ro_build_version_incremental
        if autofill and ro_build_version_incremental == '':
            ro_build_version_incremental = get_first_match(device_dict, keys, exclude_values=['generic', 'mainline', 'unknown'])

        # TYPE
        keys = ['ro.build.type']
        ro_build_type = get_first_match(the_dict, keys, exclude_values=['generic', 'mainline', 'unknown'])
        if ro_build_type != '':
            the_dict = delete_keys_from_dict(the_dict, keys)
        if (ro_build_type is None or ro_build_type == '') and fp_ro_build_type != '':
            debug(f"Properties for TYPE are not found, using value from FINGERPRINT: {fp_ro_build_type}")
            ro_build_type = fp_ro_build_type
        if autofill and ro_build_type == '':
            ro_build_type = get_first_match(device_dict, keys, exclude_values=['generic', 'mainline', 'unknown'])

        # TAGS
        keys = ['ro.build.tags']
        ro_build_tags = get_first_match(the_dict, keys, exclude_values=['generic', 'mainline', 'unknown'])
        if ro_build_tags != '':
            the_dict = delete_keys_from_dict(the_dict, keys)
        if (ro_build_tags is None or ro_build_tags == '') and fp_ro_build_tags != '':
            debug(f"Properties for TAGS are not found, using value from FINGERPRINT: {fp_ro_build_tags}")
            ro_build_tags = fp_ro_build_tags
        if autofill and ro_build_tags == '':
            ro_build_tags = get_first_match(device_dict, keys, exclude_values=['generic', 'mainline', 'unknown'])

        # VNDK_VERSION
        keys = ['ro.vndk.version', 'ro.product.vndk.version']
        ro_vndk_version = get_first_match(the_dict, keys, exclude_values=['generic', 'mainline', 'unknown'])
        if ro_vndk_version != '':
            the_dict = delete_keys_from_dict(the_dict, keys)
        if autofill and ro_vndk_version == '':
            ro_vndk_version = get_first_match(device_dict, keys, exclude_values=['generic', 'mainline', 'unknown'])

        # Get any missing FINGERPRINT fields
        ffp_ro_product_brand = fp_ro_product_brand if fp_ro_product_brand != '' else ro_product_brand
        ffp_ro_product_name = fp_ro_product_name if fp_ro_product_name != '' else ro_product_name
        ffp_ro_product_device = fp_ro_product_device if fp_ro_product_device != '' else ro_product_device
        ffp_ro_build_version_release = fp_ro_build_version_release if fp_ro_build_version_release != '' else ro_build_version_release
        ffp_ro_build_id = fp_ro_build_id if fp_ro_build_id != '' else ro_build_id
        ffp_ro_build_version_incremental = fp_ro_build_version_incremental if fp_ro_build_version_incremental != '' else ro_build_version_incremental
        ffp_ro_build_type = fp_ro_build_type if fp_ro_build_type != '' else ro_build_type
        ffp_ro_build_tags = fp_ro_build_tags if fp_ro_build_tags != '' else ro_build_tags
        # Rebuild the FINGERPRINT
        if ffp_ro_product_brand and ffp_ro_product_name and ffp_ro_product_device and ffp_ro_build_version_release and ffp_ro_build_id and ffp_ro_build_version_incremental and ffp_ro_build_type and ffp_ro_build_tags:
            ro_build_fingerprint = f"{ffp_ro_product_brand}/{ffp_ro_product_name}/{ffp_ro_product_device}:{ffp_ro_build_version_release}/{ffp_ro_build_id}/{ffp_ro_build_version_incremental}:{ffp_ro_build_type}/{ffp_ro_build_tags}"

        # Global Common
        donor_data = {
            "MANUFACTURER": ro_product_manufacturer,
            "MODEL": ro_product_model,
            "FINGERPRINT": ro_build_fingerprint,
            "BRAND": ro_product_brand,
            "PRODUCT": ro_product_name,
            "DEVICE": ro_product_device,
            "RELEASE": ro_build_version_release,
            "ID": ro_build_id,
            "INCREMENTAL": ro_build_version_incremental,
            "TYPE": ro_build_type,
            "TAGS": ro_build_tags,
            "SECURITY_PATCH": ro_build_version_security_patch,
            # "BOARD": ro_product_board,
            # "HARDWARE": ro_product_hardware,
            "DEVICE_INITIAL_SDK_INT": ro_product_first_api_level
        }

        # Play Integrity Fork
        if module_flavor == 'playintegrityfork':
            # Common in Play Integrity Fork (v4 and newer)
            # donor_data["INCREMENTAL"] = ro_build_version_incremental
            # donor_data["TYPE"] = ro_build_type
            # donor_data["TAGS"] = ro_build_tags
            # donor_data["RELEASE"] = ro_build_version_release
            # donor_data["DEVICE_INITIAL_SDK_INT"] = ro_product_first_api_level
            # donor_data["ID"] = ro_build_id

            # v5 or newer
            if module_versionCode >= 5000 and module_flavor != 'trickystore':
                donor_data["*api_level"] = ro_product_first_api_level
                donor_data["*.security_patch"] = ro_build_version_security_patch
                donor_data["*.build.id"] = ro_build_id
                if module_versionCode <= 7000:
                    donor_data["VERBOSE_LOGS"] = "0"
            if module_versionCode > 9000 and module_flavor != 'trickystore':
                spoofBuild_value = config.pif.get('spoofBuild', True)
                donor_data["spoofBuild"] = "1" if spoofBuild_value else "0"
                spoofProps_value = config.pif.get('spoofProps', False)
                donor_data["spoofProps"] = "1" if spoofProps_value else "0"
                spoofProvider_value = config.pif.get('spoofProvider', False)
                donor_data["spoofProvider"] = "1" if spoofProvider_value else "0"
                spoofSignature_value = config.pif.get('spoofSignature', False)
                donor_data["spoofSignature"] = "1" if spoofSignature_value else "0"
                spoofVendingSdk_value = config.pif.get('spoofVendingSdk', False)
                donor_data["spoofVendingSdk"] = "1" if spoofVendingSdk_value else "0"
                spoofVendingFinger_value = config.pif.get('spoofVendingFinger', False)
                donor_data["spoofVendingFinger"] = "1" if spoofVendingFinger_value else "0"
            if module_versionCode > 7000 and module_flavor != 'trickystore':
                donor_data["verboseLogs"] = "0"
            # donor_data["*.vndk_version"] = ro_vndk_version

            # Discard keys with empty values if the flag is set
            modified_donor_data = {key: value for key, value in donor_data.items() if value != ""}

        # Chit's module and other forks
        elif module_flavor == 'playintegrityfix':
            donor_data["FIRST_API_LEVEL"] = ro_product_first_api_level
            donor_data["BUILD_ID"] = ro_build_id
            donor_data["VNDK_VERSION"] = ro_vndk_version
            donor_data["FORCE_BASIC_ATTESTATION"] = "true"
            # donor_data["KERNEL"] = "Goolag-perf"

            # No discard keys with empty values on chit's module
            modified_donor_data = donor_data
        else:
            modified_donor_data = donor_data

        # Keep unknown props if the flag is set
        if keep_all and the_dict:
            for key, value in the_dict.items():
                if key not in modified_donor_data:
                    modified_donor_data[key] = value

        if not keep_all:
            filtered_data = {}
            for key, value in modified_donor_data.items():
                if value:
                    filtered_data[key] = value
            modified_donor_data = filtered_data

        if not sort_data:
            return json.dumps(modified_donor_data, indent=4)
        sorted_donor_data = dict(sorted(modified_donor_data.items()))
        return json.dumps(sorted_donor_data, indent=4)
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception in function process_dict.")
        traceback.print_exc()
        return ''


# ============================================================================
#                               Function detect_encoding
# ============================================================================
def detect_encoding(filename) -> str:
    try:
        with open(filename, 'rb') as file:
            result = chardet.detect(file.read())
        return result['encoding'] or 'utf-8'
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in detect_encoding function")
        traceback.print_exc()
        return "utf-8"


# ============================================================================
#                               Function process_pi_xml_piac
# ============================================================================
def process_pi_xml_piac(filename):
    try:
        encoding = detect_encoding(filename)
        with open(filename, 'r', encoding=encoding, errors="replace") as file:
            xml_string = file.read()

        # Parse the XML string
        root = ET.fromstring(xml_string)

        # Specify the resource-ids to identify the nodes of interest
        resource_ids_list = [
            'gr.nikolasspyr.integritycheck:id/basic_integrity_icon',
            'gr.nikolasspyr.integritycheck:id/device_integrity_icon',
            'gr.nikolasspyr.integritycheck:id/strong_integrity_icon'
        ]

        # Check if the XML contains the specific string
        if 'The calling app is making too many requests to the API' in xml_string:
            return "Quota Reached.\nPlay Integrity API Checker\nis making too many requests to the Google API."

        # Print the 'content-desc' values along with a modified version of the resource-id
        result = ''
        for resource_id in resource_ids_list:
            nodes = root.findall(f'.//node[@resource-id="{resource_id}"]')
            for node in nodes:
                value = node.get('content-desc', '')
                modified_resource_id = resource_id.replace('gr.nikolasspyr.integritycheck:id/', '').replace('_icon', '')
                result += f"{modified_resource_id}:\t{value}\n"
        if result == '':
            return -1
        debug(result)
        return result
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in process_pi_xml_piac function")
        traceback.print_exc()
        return -1


# ============================================================================
#                               Function process_pi_xml_spic
# ============================================================================
def process_pi_xml_spic(filename):
    try:
        encoding = detect_encoding(filename)
        with open(filename, 'r', encoding=encoding, errors="replace") as file:
            xml_content = file.read()

        # Check if the XML contains the specific string
        if 'Integrity API error (-8)' in xml_content:
            return "Quota Reached.\nSimple Play Integrity Checker\nis making too many requests to the Google API."

        # Find the position of "Play Integrity Result:"
        play_integrity_result_pos = xml_content.find("Play Integrity Result:")

        # If "Play Integrity Result:" is found, continue searching for index="3"
        if play_integrity_result_pos != -1:
            index_3_pos = xml_content.find('index="3"', play_integrity_result_pos)

            # If index="3" is found, extract the value after it
            if index_3_pos != -1:
                # Adjust the position to point at the end of 'index="3"' and then get the next value between double quotes.
                index_3_pos += len('index="3"')
                value_start_pos = xml_content.find('"', index_3_pos) + 1
                value_end_pos = xml_content.find('"', value_start_pos)
                value_after_index_3 = xml_content[value_start_pos:value_end_pos]
                debug(value_after_index_3)
                result = ''
                if value_after_index_3 == "NO_INTEGRITY":
                    result = "[✗] [✗] [✗]"
                elif value_after_index_3 == "MEETS_BASIC_INTEGRITY":
                    result = "[✓] [✗] [✗]"
                elif value_after_index_3 == "MEETS_DEVICE_INTEGRITY":
                    result = "[✓] [✓] [✗]"
                elif value_after_index_3 == "MEETS_STRONG_INTEGRITY":
                    result = "[✓] [✓] [✓]"
                elif value_after_index_3 == "MEETS_VIRTUAL_INTEGRITY":
                    result = "[o] [o] [o]"
                return f"{result} {value_after_index_3}"
            else:
                print("Error")
                return -1
        else:
            print("'Play Integrity Result:' not found")
            return -1
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in process_pi_xml_spic function")
        traceback.print_exc()
        return -1


# ============================================================================
#                               Function process_pi_xml_aic
# ============================================================================
def process_pi_xml_aic(filename):
    try:
        encoding = detect_encoding(filename)
        with open(filename, 'r', encoding=encoding, errors="replace") as file:
            xml_content = file.read()

        # Check if the XML contains the specific string
        if 'Integrity API error' in xml_content:
            return "Quota Reached.\nAndroid Integrity Checker\nis making too many requests to the Google API."

        # Find the position of "Play Integrity Result:"
        device_recognition_verdict_pos = xml_content.find("Device recognition verdict")

        # If "Device recognition verdict" is found, continue searching for index="3"
        if device_recognition_verdict_pos != -1:
            index_6_pos = xml_content.find('index="6"', device_recognition_verdict_pos)

            # If index="6" is found, extract the value after it
            if index_6_pos != -1:
                # Adjust the position to point at the end of 'index="3"' and then get the next value between double quotes.
                index_6_pos += len('index="6"')
                value_start_pos = xml_content.find('"', index_6_pos) + 1
                value_end_pos = xml_content.find('"', value_start_pos)
                value_after_index_6 = xml_content[value_start_pos:value_end_pos]
                debug(value_after_index_6)
                result = ''
                if 'MEETS_BASIC_INTEGRITY' in value_after_index_6:
                    result += '[✓]'
                else:
                    result += '[✗]'

                if 'MEETS_DEVICE_INTEGRITY' in value_after_index_6:
                    result += ' [✓]'
                else:
                    result += ' [✗]'

                if 'MEETS_STRONG_INTEGRITY' in value_after_index_6:
                    result += ' [✓]'
                else:
                    result += ' [✗]'

                return f"{result}\n{value_after_index_6}"
            else:
                print("Error")
                return -1
        else:
            print("'Play Integrity Result:' not found")
            return -1
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in process_pi_xml_spic function")
        traceback.print_exc()
        return -1


# ============================================================================
#                               Function process_pi_xml_tb
# ============================================================================
def process_pi_xml_tb(filename):
    try:
        encoding = detect_encoding(filename)
        with open(filename, 'r', encoding=encoding, errors="replace") as file:
            xml_content = file.read()

        # Find the position of "Play Integrity Result:"
        play_integrity_result_pos = xml_content.find("Result Play integrity")

        # If "Result Play integrity" is found, continue searching for index="3"
        if play_integrity_result_pos != -1:
            basic_integrity_pos = xml_content.find('"Basic integrity"', play_integrity_result_pos)

            # If "Basic integrity" is found, continue looking for text=
            if basic_integrity_pos != -1:
                # find next text= position
                basic_integrity_result_pos = xml_content.find('text=', basic_integrity_pos)

                # Adjust the position to point at the end of 'text=' and then get the next value between double quotes.
                basic_integrity_result_pos += len('text=')

                value_start_pos = xml_content.find('"', basic_integrity_result_pos) + 1
                value_end_pos = xml_content.find('"', value_start_pos)
                basic_integrity = xml_content[value_start_pos:value_end_pos]

                device_integrity_pos = xml_content.find('"Device integrity"', value_end_pos)
                # If "Device integrity" is found, continue looking for text=
                if device_integrity_pos != -1:
                    # find next text= position
                    device_integrity_result_pos = xml_content.find('text=', device_integrity_pos)

                    # Adjust the position to point at the end of 'text=' and then get the next value between double quotes.
                    device_integrity_result_pos += len('text=')

                    value_start_pos = xml_content.find('"', device_integrity_result_pos) + 1
                    value_end_pos = xml_content.find('"', value_start_pos)
                    device_integrity = xml_content[value_start_pos:value_end_pos]


                    strong_integrity = ''
                    strong_integrity_pos = xml_content.find('"Strong integrity"', value_end_pos)
                    # If "Device integrity" is found, continue looking for text=
                    if strong_integrity_pos != -1:
                        # find next text= position
                        strong_integrity_result_pos = xml_content.find('text=', strong_integrity_pos)

                        # Adjust the position to point at the end of 'text=' and then get the next value between double quotes.
                        strong_integrity_result_pos += len('text=')

                        value_start_pos = xml_content.find('"', strong_integrity_result_pos) + 1
                        value_end_pos = xml_content.find('"', value_start_pos)
                        strong_integrity = xml_content[value_start_pos:value_end_pos]

                    result = f"Basic integrity:  {basic_integrity}\n"
                    result += f"Device integrity: {device_integrity}\n"
                    result += f"Strong integrity: {strong_integrity}\n"

                    debug(result)
                    return result
            else:
                print("Error")
                return -1
        else:
            print("'Result Play integrity' not found")
            return -1
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in process_pi_xml_tb function")
        traceback.print_exc()
        return -1


# ============================================================================
#                               Function process_pi_xml_ps
# ============================================================================
def process_pi_xml_ps(filename):
    try:
        encoding = detect_encoding(filename)
        with open(filename, 'r', encoding=encoding, errors="replace") as file:
            xml_content = file.read()

        # Find the position of text="Labels:
        labels_pos = xml_content.find('text="Labels:')

        # If found
        if labels_pos != -1:

            # Adjust the position to point at the end of 'text=' and then get the next value between [ ].
            labels_pos += len('text="Labels:')

            value_start_pos = xml_content.find('[', labels_pos) + 1
            value_end_pos = xml_content.find(']', value_start_pos)
            result = xml_content[value_start_pos:value_end_pos]
            debug(result)
            return result
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in process_pi_xml_ps function")
        traceback.print_exc()
        return -1


# ============================================================================
#                               Function process_pi_xml_yasnac
# ============================================================================
def process_pi_xml_yasnac(filename):
    try:
        encoding = detect_encoding(filename)
        with open(filename, 'r', encoding=encoding, errors="replace") as file:
            xml_content = file.read()

        # Find the position of text="Result"
        yasnac_result_pos = xml_content.find('text="Result"')

        # If found, continue searching for text="Basic integrity"
        if yasnac_result_pos != -1:
            basic_integrity_pos = xml_content.find('"Basic integrity"', yasnac_result_pos)

            # If "Basic integrity" is found, continue looking for text=
            if basic_integrity_pos != -1:
                # find next text= position
                basic_integrity_result_pos = xml_content.find('text=', basic_integrity_pos)

                # Adjust the position to point at the end of 'text=' and then get the next value between double quotes.
                basic_integrity_result_pos += len('text=')

                value_start_pos = xml_content.find('"', basic_integrity_result_pos) + 1
                value_end_pos = xml_content.find('"', value_start_pos)
                basic_integrity = xml_content[value_start_pos:value_end_pos]

                cts_profile_match_pos = xml_content.find('"CTS profile match"', value_end_pos)
                # If "CTS profile match" is found, continue looking for text=
                if cts_profile_match_pos != -1:
                    # find next text= position
                    cts_profile_match_result_pos = xml_content.find('text=', cts_profile_match_pos)

                    # Adjust the position to point at the end of 'text=' and then get the next value between double quotes.
                    cts_profile_match_result_pos += len('text=')

                    value_start_pos = xml_content.find('"', cts_profile_match_result_pos) + 1
                    value_end_pos = xml_content.find('"', value_start_pos)
                    cts_profile_match = xml_content[value_start_pos:value_end_pos]


                    evaluation_type = ''
                    evaluation_type_pos = xml_content.find('"Evaluation type"', value_end_pos)
                    # If "Evaluation type" is found, continue looking for text=
                    if evaluation_type_pos != -1:
                        # find next text= position
                        evaluation_type_result_pos = xml_content.find('text=', evaluation_type_pos)

                        # Adjust the position to point at the end of 'text=' and then get the next value between double quotes.
                        evaluation_type_result_pos += len('text=')

                        value_start_pos = xml_content.find('"', evaluation_type_result_pos) + 1
                        value_end_pos = xml_content.find('"', value_start_pos)
                        evaluation_type = xml_content[value_start_pos:value_end_pos]

                    result = f"Basic integrity:   {basic_integrity}\n"
                    result += f"CTS profile match: {cts_profile_match}\n"
                    result += f"Evaluation type:   {evaluation_type}\n"

                    debug(result)
                    return result
            else:
                print("Error")
                return -1
        else:
            print("'Result' not found")
            return -1
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in process_pi_xml_yasnac function")
        traceback.print_exc()
        return -1


# ============================================================================
#                               Function get_xiaomi_apk
# ============================================================================
def get_xiaomi_apk(filename):
    try:
        xiaomi_pifs = get_xiaomi()
        # Fetch RSS feed and extract the latest link
        print("Checking for latest xiaomi apk link ...")
        response = request_with_fallback(method='GET', url=XIAOMI_URL)
        if isinstance(response, str):
            return
        latest_link = response.text.split('<link>')[2].split('</link>')[0]
        print(f"Xiaomi apk link: {latest_link}")
        match = re.search(r'([^/]+\.apk)', latest_link)
        key = ''
        value = None
        if match:
            apk_name = match[1]
            key = os.path.splitext(apk_name)[0]
            value = xiaomi_pifs.get(key)

        if not value:
            print("Downloading xiaomi apk ...")
            download_file(url=latest_link, filename=filename)
        else:
            print("No new Xiaomi update!")
        return key
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in get_xiaomi_apk function")
        traceback.print_exc()
        return None


# ============================================================================
#                               Function extract_from_zip
# ============================================================================
def extract_from_zip(zip_path, to_extract, extracted_file_path, quiet=False):
    try:
        print(f"Extracting {to_extract} from {zip_path}...")
        if quiet:
            with contextlib.suppress(Exception):
                with zipfile.ZipFile(zip_path, "r") as archive:
                    archive.extract(to_extract, extracted_file_path)
        else:
            with zipfile.ZipFile(zip_path, "r") as archive:
                archive.extract(to_extract, extracted_file_path)
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in extract_from_zip function")
        traceback.print_exc()


# ============================================================================
#                               Function axml2xml
# ============================================================================
def axml2xml(inputfile, outputfile=None):
    try:
        print(f"Decoding extracted xml file: {inputfile} ...")
        buff = ""
        if path.exists(inputfile):
            ap = apk.AXMLPrinter(open(inputfile, "rb").read())
            if ap is None:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to parse the AXML file {inputfile}.")
                return
            # Check if the buffer is empty (happens for Android packages binary format)
            if not ap.get_buff():
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unable to decode {inputfile} - unsupported format.")
                return
            buff = ap.get_xml_obj()
            if buff is None:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to get XML object from {inputfile}.")
                return
            buff = buff.toprettyxml()
        else:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: XML input file {inputfile} is not found.")
            return

        if outputfile:
            with open(outputfile, "w") as fd:
                fd.write( buff )
        return(buff)
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in axml2xml function")
        traceback.print_exc()


# ============================================================================
#                               Function get_apk_package_name
# ============================================================================
def get_apk_package_name(apk_path):
    try:
        with zipfile.ZipFile(apk_path, "r") as archive:
            manifest = archive.read("AndroidManifest.xml")
        manifest_xml = apk.AXMLPrinter(manifest).get_xml_obj()
        if manifest_xml is None:
            return None
        return ET.fromstring(manifest_xml.toxml()).attrib.get("package")
    except Exception:
        traceback.print_exc()
        return None


# ============================================================================
#                               Function xiaomi_xml_to_json
# ============================================================================
def xiaomi_xml_to_json(decoded_xml, json_path=None):
    # sourcery skip: use-dictionary-union
    try:
        print(f"Extracting pif data from {decoded_xml} ...")
        # Parse the XML string
        root = ET.fromstring(decoded_xml)

        # Extract key-value pairs under android.os.Build
        build_data = {}
        build_class = root.find(".//class[@name='android.os.Build']")
        if build_class:
            for field in build_class.iter("field"):
                field_name = field.get("name")
                field_value = field.get("value")
                build_data[field_name] = field_value

        # Extract key-value pairs under android.os.Build$VERSION
        version_data = {}
        version_class = root.find(".//class[@name='android.os.Build$VERSION']")
        if version_class:
            for field in version_class.iter("field"):
                field_name = field.get("name")
                field_value = field.get("value")
                version_data[field_name] = field_value

        # Flatten the key-value pairs
        flattened_data = {**build_data, **version_data}
        # flattened_data = build_data | version_data

        # Save the data as JSON
        if json_path:
            with open(json_path, "w") as json_file:
                json.dump(flattened_data, json_file, indent=4)

        return json.dumps(flattened_data, indent=4)
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in xiaomi_xml_to_json function")
        traceback.print_exc()


# ============================================================================
#                               Function get_xiaomi_pif
# ============================================================================
def get_xiaomi_pif():  # sourcery skip: move-assign
    try:
        xiaomi_pifs = get_xiaomi()
        config_path = get_config_path()
        tmp_dir_full = os.path.join(config_path, 'tmp')
        xiaomi_dir_full = os.path.join(config_path, 'xiaomi')
        xiaomi_apk = os.path.join(tmp_dir_full, 'xiaomi.apk')
        to_extract = "res/xml/inject_fields.xml"

        # download apk if we need to download
        key = get_xiaomi_apk(xiaomi_apk)
        xiaomi_axml = os.path.join(xiaomi_dir_full, f"{key}")
        xiaomi_xml = os.path.join(xiaomi_dir_full, f"{key}.xml")
        xiaomi_json = os.path.join(xiaomi_dir_full, f"{key}.json")
        if key in xiaomi_pifs:
            pif_object = xiaomi_pifs.get(key)
            if pif_object is not None:
                pif_value = pif_object.get("pif")
                if pif_value is not None:
                    print("Xiaomi Pif:")
                    print(json.dumps(pif_value, indent=4))
                    return json.dumps(pif_value, indent=4)
            del xiaomi_pifs[key]

        # Extract res/xml/inject_fields.xml
        if path.exists(xiaomi_apk):
            extract_from_zip(xiaomi_apk, to_extract, xiaomi_axml)
            xiaomi_pifs.setdefault(key, {})["axml_path"] = xiaomi_axml
        else:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Xiaomi download failed.")

        # Decode xml
        xiaomi_xml_content = None
        if path.exists(xiaomi_axml):
            xiaomi_xml_content = axml2xml(os.path.join(xiaomi_axml, to_extract), xiaomi_xml)
            xiaomi_pifs.setdefault(key, {})["xml_path"] = xiaomi_xml
        else:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Xiaomi axml not found")

        # Extract the build fields and convert to json
        xiaomi_json = xiaomi_xml_to_json(xiaomi_xml_content, xiaomi_json)
        if xiaomi_json:
            xiaomi_pifs.setdefault(key, {})["pif"] = json.loads(xiaomi_json)
            set_xiaomi(xiaomi_pifs)

            print("Caching data ...")
            with open(get_xiaomi_file_path(), "w", encoding='ISO-8859-1', errors="replace") as f:
                # Write the dictionary to the file in JSON format
                json.dump(xiaomi_pifs, f, indent=4)
        return xiaomi_json

    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in get_xiaomi_pif function")
        traceback.print_exc()


# ============================================================================
#                               Function get_freeman_pif
# ============================================================================
def get_freeman_pif(abi_list=None):
    print("\n===== PIFS Random Profile/Fingerprint Picker =====\nCopyright (C) MIT License 2023 Nicholas Bissell (TheFreeman193)")

    try:
        config_path = get_config_path()
        tmp_dir_full = os.path.join(config_path, 'tmp')
        freeman_dir_full = os.path.join(config_path, 'TheFreeman193_JSON')
        zip_file = os.path.join(tmp_dir_full, 'PIFS.zip')

        if not os.path.exists(freeman_dir_full):
            if not os.path.exists(zip_file):
                print("Downloading profile/fingerprint repo from GitHub...")
                download_file(FREEMANURL, zip_file)
            temp_dir = tempfile.mkdtemp()
            with zipfile.ZipFile(zip_file, 'r') as zip_ref:
                zip_ref.extractall(temp_dir)
            # Move the extracted 'JSON' directory contents directly to the target directory
            json_contents_path = os.path.join(temp_dir, "PIFS-main", "JSON")
            shutil.move(json_contents_path, freeman_dir_full)
            # Remove the temporary directory
            shutil.rmtree(temp_dir)

        if abi_list:
            if abi_list == "arm64-v8a":
                abi_list = "arm64-v8a,armeabi-v7a,armeabi"
            print(f"Will use profile/fingerprint with ABI list '{abi_list}'")
            file_list = [os.path.join(root, file) for root, dirs, files in os.walk(f"{freeman_dir_full}/{abi_list}") for file in files]
        else:
            print("Couldn't detect ABI list. Will use profile/fingerprint from anywhere.")
            file_list = [os.path.join(root, file) for root, dirs, files in os.walk(f"{freeman_dir_full}") for file in files]

            if not file_list:
                print("Couldn't find any profiles/fingerprints. Is the JSON directory empty?")
                return

        f_count = len(file_list)
        debug(f"Matching json count: {f_count}")
        if f_count == 0:
            print("Couldn't parse JSON file list!")
            return

        print("Picking a random profile/fingerprint...")
        random_fp_num = random.randint(1, f_count)
        rand_fp = file_list[random_fp_num - 1]

        print(f"\nRandom profile/fingerprint file: '{os.path.basename(rand_fp)}'\n")
        with open(rand_fp, "r") as file:
            json_content = json.load(file)
            return json.dumps(json_content, indent=4)

    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in get_freeman_pif function")
        traceback.print_exc()


# ============================================================================
#                               Function extract_payload
# ============================================================================
def extract_payload(payload_file_path, out='output', diff=False, old='old', images=''):
    enlighten = None
    original_get_manager = None
    null_stream = None

    try:
        import enlighten

        # In PyInstaller GUI mode (console=False), sys.stdout/stderr are None
        # blessed/enlighten need a valid stream with fileno()
        # Create a dummy stream that has a valid fileno()
        class NullStream:
            def __init__(self):
                self._fd = os.open(os.devnull, os.O_WRONLY)
            def write(self, data):
                if isinstance(data, str):
                    data = data.encode('utf-8', errors='ignore')
                os.write(self._fd, data)
                return len(data)
            def flush(self):
                pass
            def fileno(self):
                return self._fd
            def close(self):
                if self._fd >= 0:
                    os.close(self._fd)
                    self._fd = -1

        # Suppress enlighten progress bars by redirecting to null stream
        # Must be done BEFORE importing payload_dumper.dumper because
        # Dumper.__init__ calls get_manager() at class initialization time
        null_stream = NullStream()
        original_get_manager = enlighten.get_manager

        def get_manager_no_output(*args, **kwargs):
            kwargs['stream'] = null_stream
            return original_get_manager(*args, **kwargs)

        enlighten.get_manager = get_manager_no_output

        # Now import payload_dumper - the monkey-patch is in place
        import payload_dumper.dumper as payload_dumper_main

        debug(f"Extracting payload: {payload_file_path} -> {out}")
        with open(payload_file_path, 'rb') as f:
            dumper = payload_dumper_main.Dumper(
                payloadfile=f,
                out=out,
                diff=diff,
                old=old,
                images=images,
                workers=max(1, os.cpu_count() or 1)
            )
            dumper.run()
        debug("Payload extraction completed successfully")
        return 0
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in extract_payload function")
        traceback.print_exc()
        return -1
    finally:
        # Restore original get_manager
        try:
            if enlighten is not None and original_get_manager is not None:
                enlighten.get_manager = original_get_manager
            if null_stream is not None:
                null_stream.close()
        except:
            pass


# ============================================================================
#                               Function get_pif_from_image
# ============================================================================
def get_pif_from_image(image_file):
    config_path = get_config_path()
    config = get_config()
    path_to_7z = get_path_to_7z()
    temp_dir = tempfile.TemporaryDirectory()
    temp_dir_path = temp_dir.name
    # create props folder
    props_folder = os.path.join(config_path, "props")
    package_sig = os.path.splitext(os.path.basename(image_file))[0]
    props_path = os.path.join(props_folder, package_sig)
    if os.path.exists(props_path):
        shutil.rmtree(props_path)
    os.makedirs(props_path, exist_ok=True)

    file_to_process = image_file
    basename = ntpath.basename(image_file)
    filename, extension = os.path.splitext(basename)
    extension = extension.lower()

    # ==================================================
    # Sub Function  process_system_vendor_product_images
    # ==================================================
    def process_system_vendor_product_images():
        image_targets = [
            ("system.img", "system-build.prop"),
            ("vendor.img", "vendor-build.prop"),
            ("product.img", "product-build.prop"),
        ]
        for image_name, output_name in image_targets:
            try:
                img_archive = os.path.join(temp_dir_path, image_name)
                if not os.path.exists(img_archive):
                    continue

                found_build_prop = check_archive_contains_files(
                    archive_file_path=img_archive,
                    file_requests=[{'file_to_check': 'build.prop', 'nested': False, 'is_recursive': False}],
                ).get('build.prop', '')

                if isinstance(found_build_prop, str) and found_build_prop:
                    print(f"Extracting build.prop from {img_archive} ...")
                    extracted = extract_file_from_archive(img_archive, found_build_prop, props_path)
                    if extracted:
                        extracted_path = os.path.join(props_path, os.path.basename(found_build_prop))
                        if os.path.exists(extracted_path):
                            os.rename(extracted_path, os.path.join(props_path, output_name))
                    else:
                        print(f"build.prop not found in {img_archive}")
                else:
                    print(f"build.prop not found in {img_archive}")
            except Exception:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while processing {image_name}:")
                traceback.print_exc()

    # ==================================================
    # Sub Function  check_for_system_vendor_product_imgs
    # ==================================================
    def check_for_system_vendor_product_imgs(filename):
        # check if image file is included and contains what we need
        if not os.path.exists(filename):
            return

        file_requests = [
            {'file_to_check': 'system.img', 'nested': False, 'is_recursive': False},
            {'file_to_check': 'vendor.img', 'nested': False, 'is_recursive': False},
            {'file_to_check': 'product.img', 'nested': False, 'is_recursive': False},
        ]
        found_images = check_archive_contains_files(archive_file_path=filename, file_requests=file_requests)
        matching_images = [image_name for image_name in ['system.img', 'vendor.img', 'product.img'] if found_images.get(image_name)]
        if not matching_images:
            return

        print(f"Extracting {', '.join(matching_images)} from {filename} ...")
        for image_name in matching_images:
            if not extract_file_from_archive(filename, image_name, temp_dir_path):
                print(f"Failed to extract {image_name} from {filename}")

    try:
        # .img file
        if extension == ".img":
            if filename in ["system", "vendor", "product"]:
                # copy the image file to the temp directory
                shutil.copy2(file_to_process, temp_dir_path)
            else:
                shutil.copy2(file_to_process, os.path.join(temp_dir_path, "system.img"))
            process_system_vendor_product_images()
            return props_path

        found_flash_all = check_archive_contains_files(
            archive_file_path=file_to_process,
            file_requests=[
                {'file_to_check': 'flash-all.bat', 'nested': False, 'is_recursive': False},
                {'file_to_check': 'flash-all.sh', 'nested': False, 'is_recursive': False},
            ]
        )
        found_flash_all_bat = found_flash_all.get('flash-all.bat', '')
        found_flash_all_sh = found_flash_all.get('flash-all.sh', '')

        if found_flash_all_bat and found_flash_all_sh:
            # -----------------------------
            # Pixel factory file
            # -----------------------------
            bat_path = found_flash_all_bat if isinstance(found_flash_all_bat, str) else (found_flash_all_bat[0] if found_flash_all_bat else '')
            package_sig = bat_path.split('/')[0]
            if not package_sig:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not extract package signature from {found_flash_all_bat}")
                return
            package_dir_full = os.path.join(temp_dir_path, package_sig)
            image_file_path = os.path.join(package_dir_full, f"image-{package_sig}.zip")
            # Unzip the factory image
            debug(f"Unzipping Image: {file_to_process} into {package_dir_full} ...")
            theCmd = f"\"{path_to_7z}\" x -bd -y -o\"{temp_dir_path}\" \"{file_to_process}\""
            debug(theCmd)
            res = run_shell2(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess):
                debug(f"Return Code: {res.returncode}")
                debug(f"Stdout: {res.stdout}")
                debug(f"Stderr: {res.stderr}")
                if res.returncode != 0:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not extract {file_to_process}")
                    print("Aborting ...\n")
                    return
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not extract {file_to_process}")
                print("Aborting ...\n")
                return

            # check if image file is included and contains what we need
            if os.path.exists(image_file_path):
                check_for_system_vendor_product_imgs(image_file_path)
                process_system_vendor_product_images()
                return props_path

        elif check_zip_contains_file(file_to_process, "payload.bin", config.low_mem):
            # -----------------------------
            # Firmware with payload.bin
            # -----------------------------
            print("Detected a firmware, with payload.bin")
            # extract the payload.bin into a temporary directory
            print(f"Extracting payload.bin from {file_to_process} ...")
            theCmd = f"\"{path_to_7z}\" x -bd -y -o\"{temp_dir_path}\" \"{file_to_process}\" payload.bin"
            debug(f"{theCmd}")
            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess) and res.returncode != 0:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not extract payload.bin.")
                print(f"Return Code: {res.returncode}.")
                print(f"Stdout: {res.stdout}.")
                print(f"Stderr: {res.stderr}.")
                print("Aborting ...\n")
                return

            payload_file_path = os.path.join(temp_dir_path, "payload.bin")
            if os.path.exists(payload_file_path):
                extract_payload(payload_file_path, out=temp_dir_path, diff=False, old='old', images='system,vendor,product')
                process_system_vendor_product_images()
                return props_path
            return

        elif check_zip_contains_file(file_to_process, "servicefile.xml", config.low_mem):
            # -----------------------------
            # Motorola Firmware
            # -----------------------------
            sparse_chunk_pattern = "system.img_sparsechunk.*"
            sparse_chunks = check_file_pattern_in_zip_file(file_to_process, sparse_chunk_pattern, return_all_matches=True)
            if sparse_chunks:
                print("Detected a Motorola firmware")
                # # Extract sparse chunks
                # for chunk in sparse_chunks:
                #     print(f"Extracting {chunk} from {file_to_process} ...")
                #     theCmd = f"\"{path_to_7z}\" x -bd -y -o\"{temp_dir_path}\" \"{file_to_process}\" \"{chunk}\""
                #     debug(theCmd)
                #     res = run_shell2(theCmd)
                #     if res.returncode != 0:
                #         print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not extract {chunk}.")
                #         print(f"Return Code: {res.returncode}")
                #         print(f"Stdout: {res.stdout}")
                #         print(f"Stderr: {res.stderr}")
                #         print("Aborting ...\n")
                #         return
                # # Combine sparse chunks
                # combined_sparse_path = os.path.join(temp_dir_path, "combined_system.img")
                # with open(combined_sparse_path, 'wb') as combined_file:
                #     for chunk in sparse_chunks:
                #         chunk_path = os.path.join(temp_dir_path, chunk)
                #         with open(chunk_path, 'rb') as chunk_file:
                #             combined_file.write(chunk_file.read())
                # # converting to raw image
                # raw_image_path = os.path.join(temp_dir_path, "system.img")
                # subprocess.run(["simg2img", combined_sparse_path, raw_image_path], check=True)

        elif check_zip_contains_file(file_to_process, "system.img", config.low_mem):
            check_for_system_vendor_product_imgs(file_to_process)
            process_system_vendor_product_images()
            return props_path

        elif check_zip_contains_file(file_to_process, "vendor.img", config.low_mem):
            check_for_system_vendor_product_imgs(file_to_process)
            process_system_vendor_product_images()
            return props_path

        elif check_zip_contains_file(file_to_process, "product.img", config.low_mem):
            check_for_system_vendor_product_imgs(file_to_process)
            process_system_vendor_product_images()
            return props_path

        else:
            found_ap = check_file_pattern_in_zip_file(file_to_process, "AP_*.tar.md5")
            if isinstance(found_ap, str) and found_ap:
                # -----------------------------
                # Samsung firmware
                # -----------------------------
                print("Detected a Samsung firmware")

                # extract AP file
                print(f"Extracting {found_ap} from {image_file} ...")
                theCmd = f"\"{path_to_7z}\" x -bd -y -o\"{temp_dir_path}\" \"{image_file}\" {found_ap}"
                debug(theCmd)
                res = run_shell2(theCmd)
                if res and isinstance(res, subprocess.CompletedProcess):
                    debug(f"Return Code: {res.returncode}")
                    debug(f"Stdout: {res.stdout}")
                    debug(f"Stderr: {res.stderr}")
                    if res.returncode != 0:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not extract {found_ap}.")
                        print("Aborting ...\n")
                        return
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not extract {found_ap}.")
                    print("Aborting ...\n")
                    return
                image_file_path = os.path.join(temp_dir_path, found_ap)
                if not os.path.exists(image_file_path):
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not find {image_file_path}.")
                    return
                # extract image file
                print(f"Extracting {image_file_path} ...")
                theCmd = f"\"{path_to_7z}\" x -bd -y -o\"{temp_dir_path}\" \"{image_file_path}\" \"meta-data\""
                debug(theCmd)
                res = run_shell2(theCmd)
                if res and isinstance(res, subprocess.CompletedProcess):
                    debug(f"Return Code: {res.returncode}")
                    debug(f"Stdout: {res.stdout}")
                    debug(f"Stderr: {res.stderr}")
                    if res.returncode != 0:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not extract meta-data.")
                        print("Aborting ...\n")
                        return
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not extract meta-data.")
                    print("Aborting ...\n")
                    return

                # get a file listing
                file_list = get_file_list_from_directory(temp_dir_path)
                found_fota_zip = False
                file_path = ''
                if file_list:
                    for file_path in file_list:
                        if "fota.zip" in file_path:
                            found_fota_zip = True
                            break

                if found_fota_zip:
                    # extract fota.zip
                    print(f"Extracting fota.zip from {image_file_path} ...")
                    theCmd = f"\"{path_to_7z}\" x -bd -y -o\"{temp_dir_path}\" \"{file_path}\" \"SYSTEM\" \"VENDOR\""
                    debug(theCmd)
                    res = run_shell2(theCmd)

                    source_path = os.path.join(temp_dir_path, "VENDOR", "build.prop")
                    destination_path = os.path.join(props_path, "system-build.prop")
                    if os.path.exists(source_path):
                        shutil.copy(source_path, destination_path)

                    source_path = os.path.join(temp_dir_path, "SYSTEM", "build.prop")
                    destination_path = os.path.join(props_path, "vendor-build.prop")
                    if os.path.exists(source_path):
                        shutil.copy(source_path, destination_path)

                    return props_path

                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unexpected image layout for {file_to_process}")
                return

    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while processing ota/firmware file:")
        traceback.print_exc()
    finally:
        temp_dir.cleanup()


# ============================================================================
#                               Function extract_motorola_image
# ============================================================================
def extract_motorola_image(moto_img_path, output_img_path):
    """
    Extracts a Motorola image file, skipping its custom header.

    :param moto_img_path: Path to the Motorola image file.
    :param output_img_path: Path where the extracted raw image will be saved.
    """
    # Motorola header signature for identification
    moto_header_signature = b"MOTO\x13W\x9b\x00MOT_PIV_FULL256"
    header_length = len(moto_header_signature)  # Adjust based on actual header length

    try:
        with open(moto_img_path, 'rb') as moto_file:
            # check for the Motorola header
            header = moto_file.read(header_length)
            if header.startswith(moto_header_signature):
                print("Motorola image detected, proceeding with extraction...")
                # Skip the header to get to the actual image data
                # moto_file.seek(header_length, os.SEEK_SET)  # Uncomment if additional bytes need to be skipped
                # Read the rest of the file
                image_data = moto_file.read()
                # Save the extracted data to a new file
                with open(output_img_path, 'wb') as output_file:
                    output_file.write(image_data)
                print(f"Motorola Extraction complete. Raw image saved to {output_img_path}")
            else:
                print("File does not have the expected Motorola header.")
    except IOError as e:
        print(f"Error opening or reading file: {e}")


# ============================================================================
#                               Function get_file_list_from_directory
# ============================================================================
def get_file_list_from_directory(directory):
    try:
        file_list = []
        for dirpath, dirnames, filenames in os.walk(directory):
            for filename in filenames:
                file_list.append(os.path.join(dirpath, filename))
        return file_list
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in get_file_list_from_directory function")
        traceback.print_exc()


# ============================================================================
#                               Function patch_binary_file
# ============================================================================
def patch_binary_file(file_path, hex_offset, text, output_file_path=None):
    try:
        with open(file_path, 'rb') as f:
            data = f.read()
        # convert to decimal
        offset = int(hex_offset, 16)
        # Patch the data
        data = data[:offset] + text.encode() + data[offset + len(text):]

        if output_file_path is None:
            output_file_path = file_path

        with open(output_file_path, 'wb') as f:
            f.write(data)
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in patch_binary_file function")
        traceback.print_exc()


# ============================================================================
#                 Function bootloader_issue_message
# ============================================================================
def bootloader_issue_message():
    print("ℹ️ This issue is most likely related to communication between your device and your computer.")
    print("Please ensure that you have installed the latest Google USB Drivers in both adb and bootloader (fastboot) modes.")
    print("If the problem persists, try using a different USB cable or port.")
    print("USB 2.0 ports are reportedly more stable than USB 3.0 ports.\n")


# ============================================================================
#                 Function download_ksu_latest_release_asset
# ============================================================================
def download_ksu_latest_release_asset(
        user,
        repo,
        asset_name=None,
        anykernel=True,
        custom_kernel=None,
        include_prerelease = False,
        latest_any=False,
        version_choice=False,
        get_all=False,
        all_releases=False
    ):
    try:
        if asset_name:
            look_for = asset_name
        else:
            look_for = "[all entries]"

        debug(f"Fetching release(s) from {user}/{repo} matching {look_for} (include_prerelease: {include_prerelease}, all_releases: {all_releases})...")
        # debug(f"URL: https://api.github.com/repos/{user}/{repo}/releases")
        debug(f"URL: https://github.com/{user}/{repo}/releases")
        wx.Yield()

        if all_releases:
            releases_data = get_gh_release_object(user=user, repo=repo, include_prerelease=include_prerelease, latest_any=latest_any, get_all_releases=True)
            if not releases_data:
                print(f"No releases found for {user}/{repo}")
                return None
        else:
            response_data = get_gh_release_object(user=user, repo=repo, include_prerelease=include_prerelease, latest_any=latest_any)
            if response_data is None:
                # No releases found for selected type - prompt the user
                prompt_msg = (
                    _("No pre-releases found for %s/%s.\n\nWould you like to search in all releases (including older ones)?") % (user, repo)
                    if include_prerelease
                    else _("No releases found for %s/%s.\n\nWould you like to search in all releases (including older ones)?") % (user, repo)
                )
                response = wx.MessageBox(prompt_msg, _("No Releases Found"), wx.YES_NO | wx.ICON_QUESTION)
                if response == wx.YES:
                    return download_ksu_latest_release_asset(
                        user=user, repo=repo, asset_name=asset_name,
                        anykernel=anykernel, custom_kernel=custom_kernel,
                        include_prerelease=True, latest_any=True,
                        version_choice=version_choice, get_all=get_all, all_releases=True
                    )
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to fetch release data from {user}/{repo}")
                return None
            releases_data = [response_data]

        assets_with_release = []
        for release in releases_data:
            release_tag = release.get('tag_name', 'unknown')
            release_date = release.get('published_at', '')[:10] if release.get('published_at') else ''
            for asset in release.get('assets', []):
                asset_copy = asset.copy()
                asset_copy['release_tag'] = release_tag
                asset_copy['release_date'] = release_date
                assets_with_release.append(asset_copy)

        assets = assets_with_release
        if not asset_name:
            return assets

        # Split the asset_name into parts
        parts = asset_name.split('-')
        base_name = parts[0]
        version_parts = parts[1].split('.')
        fixed_version = '.'.join(version_parts[:-1])
        variable_version = int(version_parts[-1])

        # Prepare the regular expression pattern
        if anykernel:
            if get_all:
                version_choice = True
                pattern = re.compile(rf"^.*\.zip$")
                debug(f"Using pattern for all assets of {custom_kernel}: {pattern.pattern}")
            elif custom_kernel:
                if custom_kernel in ["MiRinFork", 'ShirkNeko']:
                    # MiRinFork format: android14-6.1.145-2025-08-AnyKernel3.zip
                    # ShirkNeko format:  android14-6.1.124-2025-02-AnyKernel3.zip
                    pattern = re.compile(rf"^{base_name}-{fixed_version}\.([0-9]+)-.*-AnyKernel3\.zip$")
                    debug(f"Using pattern for {custom_kernel}: {pattern.pattern}")
                elif custom_kernel == "WildKernels":
                    # Latest format: 6.1.57-android14-2023-12-Normal-AnyKernel3.zip
                    #                6.1.57-android14-2024-01-Bypass-AnyKernel3.zip
                    #                5.10.101-android12-2022-05-BakaSU-AnyKernel3.zip
                    #                5.10.101-android12-2022-05-KernelSU-AnyKernel3.zip
                    #                5.10.101-android12-2022-05-KernelSU-Next-AnyKernel3.zip
                    # version_choice = True
                    pattern = re.compile(rf"^{fixed_version}\.([0-9]+)-{base_name}-[0-9]{{4}}-[0-9]{{2}}-(?:Normal|Bypass|BakaSU|KernelSU|KernelSU-Next)-AnyKernel3\.zip$")
                    debug(f"Using pattern for {custom_kernel}: {pattern.pattern}")
                else:
                    # Fallback pattern for other custom kernels
                    pattern = re.compile(rf"^{base_name}-{fixed_version}\.([0-9]+)-.*-AnyKernel3\.zip$")
                    debug(f"Using fallback pattern for {custom_kernel}: {pattern.pattern}")
            else:
                pattern = re.compile(rf"^AnyKernel3-{base_name}-{fixed_version}\.([0-9]+)(_.*|)\.zip$")
                debug(f"Using AnyKernel pattern: {pattern.pattern}")
        else:
            pattern = re.compile(rf"^{base_name}-{fixed_version}\.([0-9]+)(_.*|)-boot\.img\.gz$")
            debug(f"Using boot.img pattern: {pattern.pattern}")

        # Find the best match based on configuration
        config = get_config()
        selection_mode = getattr(config, 'ksu_asset_selection_mode', 0)
        if version_choice:
            selection_mode = 2  # Force user selectable mode

        # ----------------------------------
        # Sub Function  clean_version
        # ----------------------------------
        def clean_version(ver_str):
            # Remove .zip extension and anything after underscore.
            return ver_str.replace('.zip', '').split('_')[0]

        # ----------------------------------
        # Sub Function  extract_asset_info
        # ----------------------------------
        def extract_asset_info(asset_name, pattern_match, custom_kernel, get_all_flag):
            """
            Extract base_name, version, and major_minor from asset filename.
            Returns: (version, base_name, major_minor)
            """
            try:
                # Extract base_name and major.minor based on kernel type
                if custom_kernel == "WildKernels":
                    # 6.1.134-android14-... -> base_name at index 1, version at index 0
                    asset_base_name = asset_name.split('-')[1]
                    ver_str = clean_version(asset_name.split('-')[0])
                elif custom_kernel in ["MiRinFork", 'ShirkNeko']:
                    # android14-6.1.134-... -> base_name at index 0, version at index 1
                    asset_base_name = asset_name.split('-')[0]
                    ver_str = clean_version(asset_name.split('-')[1])
                elif custom_kernel is None:
                    # AnyKernel3-android14-6.1.134... -> base_name at index 1, version at index 2
                    asset_base_name = asset_name.split('-')[1]
                    parts = asset_name.split('-')
                    ver_str = clean_version(parts[2] if len(parts) > 2 else '0')
                else:
                    return (0, '', '')

                # Extract version and major.minor from version string
                ver_parts = ver_str.split('.')
                asset_version = int(ver_parts[-1]) if ver_parts else 0
                asset_major_minor = f"{ver_parts[0]}.{ver_parts[1]}" if len(ver_parts) >= 2 else ''

                return (asset_version, asset_base_name, asset_major_minor)
            except (IndexError, ValueError):
                return (0, '', '')

        best_match = None
        best_version = -1
        matching_assets = []
        fallback_match = None
        fallback_version = float('inf')
        all_matching_assets = []

        # For WildKernels, track Normal and Bypass builds separately for prioritization
        normal_assets = []
        bypass_assets = []

        for asset in assets:
            match = pattern.match(asset['name'])
            if match:
                asset_version, asset_base_name, asset_major_minor = extract_asset_info(
                    asset['name'], match, custom_kernel, get_all
                )

                matching_assets.append((asset['name'], asset_version))
                asset_info = {
                    'asset': asset,
                    'version': asset_version,
                    'base_name': asset_base_name,
                    'major_minor': asset_major_minor,
                    'release_tag': asset.get('release_tag', 'unknown'),
                    'release_date': asset.get('release_date', '')
                }
                all_matching_assets.append(asset_info)

                # For WildKernels, categorize by build type for prioritization
                if custom_kernel == "WildKernels":
                    if '-Normal-' in asset['name']:
                        normal_assets.append(asset_info)
                    elif '-Bypass-' in asset['name']:
                        bypass_assets.append(asset_info)

        # Create prioritized asset list
        if all_releases:
            # When searching all releases, prioritize exact base_name AND major.minor match first, then by version
            exact_base_name_matches = [a for a in all_matching_assets if a.get('base_name') == base_name and a.get('major_minor') == fixed_version]
            other_matches = [a for a in all_matching_assets if not (a.get('base_name') == base_name and a.get('major_minor') == fixed_version)]
            prioritized_assets = exact_base_name_matches + other_matches
        else:
            # Type priority: Normal first, then Bypass, then all others
            prioritized_assets = normal_assets + bypass_assets + all_matching_assets

        # Process assets in priority order - always prioritize exact base_name AND major.minor match
        exact_base_name_matches = []
        other_matches = []
        for asset_info in prioritized_assets:
            asset = asset_info['asset']
            asset_version = asset_info['version']
            asset_base_name = asset_info.get('base_name', '')
            asset_major_minor = asset_info.get('major_minor', '')

            # Must match both base_name (android14) AND major.minor (6.1)
            is_exact_match = (asset_base_name == base_name and asset_major_minor == fixed_version)

            if is_exact_match:
                exact_base_name_matches.append(asset_info)
                # Only consider exact base_name+major.minor matches for best_match
                if asset_version <= variable_version and asset_version > best_version:
                    best_match = asset
                    best_version = asset_version
                    if asset_version == variable_version and selection_mode == 0:
                        pass  # Don't break yet, still need to collect all
                elif asset_version > variable_version and asset_version < fallback_version:
                    fallback_match = asset
                    fallback_version = asset_version
            else:
                other_matches.append(asset_info)

        # Apply selection logic based on mode
        if selection_mode == 1:  # Highest Available
            if exact_base_name_matches:
                highest_asset = max(exact_base_name_matches, key=lambda x: x['version'])
                best_match = highest_asset['asset']
                best_version = highest_asset['version']
                print(f"ℹ️ Using highest available version: {best_version}")
        elif selection_mode == 2:  # User selectable
            if exact_base_name_matches or other_matches:
                try:
                    # Sort: exact base_name matches first (by version descending, then by release tag for same version)
                    # Use release_tag as secondary sort to prefer newer releases
                    sorted_exact = sorted(exact_base_name_matches, key=lambda x: (x['version'], x.get('release_tag', '')), reverse=True)
                    sorted_other = sorted(other_matches, key=lambda x: (x['version'], x.get('release_tag', '')), reverse=True)
                    sorted_assets = sorted_exact + sorted_other

                    # Determine suggested asset - ONLY from exact base_name matches
                    if best_match:
                        # Find the matching asset_info from sorted_assets to get full info
                        suggested_asset = None
                        for item in sorted_assets:
                            if item['asset']['name'] == best_match.get('name', best_match.get('browser_download_url', '').split('/')[-1]):
                                suggested_asset = item['asset']
                                break
                        if suggested_asset is None:
                            suggested_asset = best_match
                    elif fallback_match:
                        suggested_asset = fallback_match
                    else:
                        suggested_asset = None

                    debug(f"Suggested asset for user selection: {suggested_asset['name'] if suggested_asset else 'None'} (version: {best_version if best_match else 'N/A'})")
                    wx.Yield()
                    selected_asset = show_ksu_asset_selector(
                        parent=None,
                        assets=[item['asset'] for item in sorted_assets],
                        title=_("Select KernelSU Asset"),
                        message=_("Multiple KernelSU assets found for %s-%s.x\nRequested version: %s") % (base_name, fixed_version, variable_version),
                        suggested_asset=suggested_asset,
                        initial_filter=f"{fixed_version}."
                    )

                    if selected_asset:
                        best_match = selected_asset
                        selected_version, _unused1, _unused2 = extract_asset_info(
                            selected_asset['name'], pattern, custom_kernel, get_all
                        )
                        best_version = selected_version
                        print(f"ℹ️ User selected version: {best_version}")
                    else:
                        print("ℹ️ User cancelled selection, using suggested asset, aborting ...")
                        return None
                except ImportError:
                    print("⚠️ Asset selector not available, falling back to default selection")

        wx.Yield()
        # Default mode (0) or fallback logic
        if selection_mode == 0 or (selection_mode == 2 and not best_match):
            # If no version <= requested found, use the closest higher version
            if not best_match and fallback_match:
                best_match = fallback_match
                best_version = fallback_version
                print(f"⚠️ No version <= {variable_version} found, using closest higher version: {fallback_version}")

        # Debug: Show all assets being considered for suggestion
        if exact_base_name_matches:
            print(f"Exact matches for '{base_name}' '{fixed_version}': {len(exact_base_name_matches)} assets")
            for a in exact_base_name_matches:
                debug(f"  - {a['asset']['name']} (release: {a.get('release_tag', 'unknown')} {a.get('release_date', 'unknown')})")
                wx.Yield()
        elif other_matches:
            print(f"Other base_name matches (different major.minor): {len(other_matches)} assets")
            for a in other_matches[:5]:  # Show first 5
                debug(f"  - {a['asset']['name']} (release: {a.get('release_tag', 'unknown')} {a.get('release_date', 'unknown')})")
                wx.Yield()


        if best_match:
            print(f"ℹ️ Best Match: {best_match['name']} (release: {best_match.get('release_tag', 'unknown')} {best_match.get('release_date', '')})")
        elif fallback_match:
            print(f"ℹ️ fallback_match: {fallback_match['name']} (release: {fallback_match.get('release_tag', 'unknown')} {fallback_match.get('release_date', '')})")
        wx.Yield()

        if all_matching_assets:
            print(f"Assets found {len(all_matching_assets)} assets:")
            # for asset_info in all_matching_assets:
            #     name = asset_info['asset']['name']
            #     release_tag = asset_info.get('release_tag', 'unknown')
            #     release_date = asset_info.get('release_date', '')
            #     debug(f"  - {name} (release: {release_tag} {release_date})")
            #     wx.Yield()

        if best_match:
            if all_releases:
                print(f"ℹ️ Found matching asset: {best_match['name']}")
            else:
                print(f"Selected best match KernelSU: {best_match['name']}")
            download_file(best_match['browser_download_url'])
            print(f"Downloaded {best_match['name']}")
            return best_match['name']

        if not all_releases:
            print(f"⚠️ Automatic good match for asset {asset_name} not found in the latest release of {user}/{repo}")
            prompt_msg = _("The asset '%s' was not found in the latest release of %s/%s.\n\nWould you like to search in older releases?") % (asset_name, user, repo)
            response = wx.MessageBox(prompt_msg, _("Asset Not Found"), wx.YES_NO | wx.ICON_QUESTION)
            if response == wx.YES:
                return download_ksu_latest_release_asset(
                    user=user, repo=repo, asset_name=asset_name,
                    anykernel=anykernel, custom_kernel=custom_kernel,
                    include_prerelease=include_prerelease, latest_any=latest_any,
                    version_choice=version_choice, get_all=get_all, all_releases=True
                )
            print("ℹ️ You can also select 'All releases (including older ones)' from the radio options to search automatically.\n")
        else:
            print(f"⚠️ No matching asset found in any release for {asset_name}")
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in download_ksu_latest_release_asset function")
        traceback.print_exc()


# ============================================================================
#                 Function download_gh_pre_release_asset_regex
# ============================================================================
def download_gh_pre_release_asset_regex(user, repo, asset_name_pattern):
    try:
        release_object = get_gh_release_object(user=user, repo=repo, include_prerelease=True, latest_any=False)
        if release_object is None:
            print(f"No releases found for {user}/{repo}")
            return
        asset = gh_asset_utility(release_object=release_object, asset_name_pattern=asset_name_pattern, download=True)
        if asset:
            print(f"Downloaded asset: {asset}")
            return asset
        else:
            print(f"No asset matches the pattern {asset_name_pattern} in the latest pre-release of {user}/{repo}")
            return None
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in download_gh_pre_release_asset_regex function")
        traceback.print_exc()
        return None


# ============================================================================
#                 Function download_gh_latest_release_asset_regex
# ============================================================================
def download_gh_latest_release_asset_regex(user, repo, asset_name_pattern):
    try:
        release_object = get_gh_release_object(user=user, repo=repo, include_prerelease=False, latest_any=False)
        if release_object is None:
            print(f"No releases found for {user}/{repo}")
            return None
        asset = gh_asset_utility(release_object=release_object, asset_name_pattern=asset_name_pattern, download=True)
        if asset:
            print(f"Downloaded asset: {asset}")
            return asset
        else:
            print(f"No asset matches the pattern {asset_name_pattern} in the latest release of {user}/{repo}")
            return None
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in download_gh_latest_release_asset_regex function")
        traceback.print_exc()
        return None


# ============================================================================
#                 Function download_gh_latest_any_asset_regex
# ============================================================================
def download_gh_latest_any_asset_regex(user, repo, asset_name_pattern):
    try:
        release_object = get_gh_release_object(user=user, repo=repo, include_prerelease=True, latest_any=True)
        if release_object is None:
            print(f"No releases found for {user}/{repo}")
            return
        asset = gh_asset_utility(release_object=release_object, asset_name_pattern=asset_name_pattern, download=True)
        if asset:
            print(f"Downloaded asset: {asset}")
            return asset
        else:
            print(f"No asset matches the pattern {asset_name_pattern} in the latest pre-release of {user}/{repo}")
            return None
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in download_gh_pre_release_asset_regex function")
        traceback.print_exc()
        return None


# ============================================================================
#                 Function get_gh_pre_release_asset_regex
# ============================================================================
def get_gh_pre_release_asset_regex(user, repo, asset_name_pattern):
    try:
        release_object = get_gh_release_object(user=user, repo=repo, include_prerelease=True, latest_any=False)
        if release_object is None:
            print(f"No releases found for {user}/{repo}")
            return
        asset = gh_asset_utility(release_object=release_object, asset_name_pattern=asset_name_pattern, download=False)
        if asset:
            print(f"Found asset: {asset}")
            return asset
        else:
            print(f"No asset matches the pattern {asset_name_pattern} in the latest pre-release of {user}/{repo}")
            return None
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in get_gh_pre_release_asset_regex function")
        traceback.print_exc()
        return None


# ============================================================================
#                 Function get_gh_latest_release_asset_regex
# ============================================================================
def get_gh_latest_release_asset_regex(user, repo, asset_name_pattern):
    try:
        release_object = get_gh_release_object(user=user, repo=repo, include_prerelease=False, latest_any=False)
        if release_object is None:
            print(f"No releases found for {user}/{repo}")
            return
        asset = gh_asset_utility(release_object=release_object, asset_name_pattern=asset_name_pattern, download=False)
        if asset:
            print(f"Found asset: {asset}")
            return asset
        else:
            print(f"No asset matches the pattern {asset_name_pattern} in the latest release of {user}/{repo}")
            return None
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in get_gh_latest_release_asset_regex function")
        traceback.print_exc()
        return None


# ============================================================================
#                 Function gh_asset_utility
# ============================================================================
def gh_asset_utility(release_object, asset_name_pattern, download):
    try:
        if not release_object:
            print(f"No release object provided.")
            return

        assets = release_object.get('assets', [])

        # Prepare the regular expression pattern
        pattern = re.compile(asset_name_pattern)

        # Find the best match
        best_match = None
        for asset in assets:
            match = pattern.match(asset['name'])
            if match:
                best_match = asset
                break

        if best_match:
            print(f"Found match: {best_match['name']}")
            if not download:
                return best_match['browser_download_url']
            download_file(best_match['browser_download_url'])
            print(f"Downloaded {best_match['name']}")
            return best_match['name']
        else:
            print(f"No asset matches the pattern {asset_name_pattern} in the latest release of the provided release object")
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in gh_asset_utility function")
        traceback.print_exc()


# ============================================================================
#                   Function get_gh_latest_release_notes
# ============================================================================
def get_gh_latest_release_notes(owner, repo):
    try:
        url = f"https://api.github.com/repos/{owner}/{repo}/releases/latest"
        response = requests.get(url)
        data = response.json()

        if 'body' in data:
            return data['body']
        else:
            return "# No release notes found for the latest release."
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in get_gh_latest_release_notes function")
        traceback.print_exc()


# ============================================================================
#                   Function get_gh_latest_release_version
# ============================================================================
def get_gh_latest_release_version(user, repo, include_prerelease=False):
    try:
        # Get all releases
        url = f"https://api.github.com/repos/{user}/{repo}/releases"
        response = request_with_fallback(method='GET', url=url)
        if isinstance(response, str):
            return None
        releases = response.json()

        # Filter releases based on the include_prerelease flag
        if not include_prerelease:
            releases = [release for release in releases if not release['prerelease']]
        else:
            releases = [release for release in releases if release['prerelease']]

        # Get the latest release
        latest_release = releases[0] if releases else None

        if not latest_release:
            print(f"No releases found for {user}/{repo}")
            return ''

        return latest_release.get('tag_name', '')
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in get_gh_latest_release_version function")
        traceback.print_exc()
        return ''


# ============================================================================
#                   Function get_gh_release_object
# ============================================================================
def get_gh_release_object(user, repo, include_prerelease=False, latest_any=False, get_all_releases=False):
    try:
        # Get everything about releases
        url = f"https://api.github.com/repos/{user}/{repo}/releases"
        response = request_with_fallback(method='GET', url=url)
        if isinstance(response, str):
            return None
        if response.status_code != 200:
            print(f"Failed to fetch releases from {user}/{repo}. HTTP Status Code: {response.status_code}")
            return None
        releases = response.json()

        # Filter releases based on the flags
        if latest_any:
            # Don't filter - use all releases to pick the absolute latest
            filtered_releases = releases
        elif not include_prerelease:
            filtered_releases = [release for release in releases if not release['prerelease']]
        else:
            filtered_releases = [release for release in releases if release['prerelease']]

        if get_all_releases:
            return filtered_releases

        # Get the latest release
        latest_release = filtered_releases[0] if filtered_releases else None

        if not latest_release:
            release_type = "any releases" if latest_any else ("pre-releases" if include_prerelease else "releases")
            print(f"No {release_type} found for {user}/{repo}")
            return None

        return latest_release
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in get_gh_release_object function")
        traceback.print_exc()
        return None


# ============================================================================
#                               Function extract_magiskboot
# ============================================================================
def extract_magiskboot(apk_path, architecture, output_path):
    try:
        path_to_7z = get_path_to_7z()
        file_path_in_apk = f"lib/{architecture}/libmagiskboot.so"
        output_file_path = os.path.join(output_path, "magiskboot")

        cmd = f"\"{path_to_7z}\" e \"{apk_path}\" -o\"{output_path}\" -r {file_path_in_apk} -y"
        debug(cmd)
        res = run_shell2(cmd)
        if res and isinstance(res, subprocess.CompletedProcess):
            debug(f"Return Code: {res.returncode}")
            debug(f"Stdout: {res.stdout}")
            debug(f"Stderr: {res.stderr}")
            if res.returncode != 0:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not extract from {apk_path}")
                puml(":ERROR: Could not extract image;<<#red>>\n")
                print("Aborting ...\n")
                return
        else:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not extract from {apk_path}")
            puml(":ERROR: Could not extract image;<<#red>>\n")
            print("Aborting ...\n")
            return

        if os.path.exists(output_file_path):
            os.remove(output_file_path)
        os.rename(os.path.join(output_path, "libmagiskboot.so"), output_file_path)
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in extract_magiskboot function")
        traceback.print_exc()


# ============================================================================
#                               Function request_with_fallback
# ============================================================================
def request_with_fallback(method, url, headers=None, data=None, stream=False, nocache=False, timeout=(10, 60)):
    response = 'ERROR'
    # Initialize headers if None
    headers = headers or {}

    # Add nocache headers only when requested
    if nocache:
        headers.update({
            'Cache-Control': 'no-cache, max-age=0',
            'Pragma': 'no-cache'
        })

    try:
        if check_internet():
            with requests.Session() as session:
                response = session.request(method, url, headers=headers, data=data, stream=stream, timeout=timeout)
                response.raise_for_status()
    except requests.exceptions.SSLError:
        print(f"⚠️ WARNING! Encountered SSL certification error while connecting to: {url}")
        print("Retrying with SSL certificate verification disabled. ...")
        print("For security, you should double check and make sure your system or communication is not compromised.")
        if check_internet():
            with requests.Session() as session:
                response = session.request(method, url, headers=headers, data=data, verify=False, stream=stream, timeout=timeout)
    except requests.exceptions.HTTPError as err:
        print(f"HTTP error occurred: {err}")
    except requests.exceptions.Timeout:
        print("The request timed out")
    except requests.exceptions.TooManyRedirects:
        print("Too many redirects")
    except requests.exceptions.RequestException as err:
        print(f"An error occurred: {err}")
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
    return response


# ============================================================================
#                               Function check_internet
# ============================================================================
def check_internet() -> bool:
    url = "http://www.google.com"
    timeout = 5
    try:
        unused = requests.get(url, timeout=timeout)
        return True
    except requests.ConnectionError as e:
        print("No internet connection available.")
        print(e)
    return False


# ============================================================================
#                               Function load_kb_index
# ============================================================================
def load_kb_index():
    try:
        kb_index_path = os.path.join(get_config_path(), 'kb_index.json')
        if os.path.exists(kb_index_path):
            with open(kb_index_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to load kb_index.json: {e}")
        return {}


# ============================================================================
#                               Function save_kb_index
# ============================================================================
def save_kb_index(kb_index):
    try:
        kb_index_path = os.path.join(get_config_path(), 'kb_index.json')
        with open(kb_index_path, 'w', encoding='utf-8') as f:
            json.dump(kb_index, f, indent=2)
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to save kb_index.json: {e}")


# ============================================================================
#                               Function check_kb
# Credit to hldr4  for the original suggestion
# https://gist.github.com/hldr4/b933f584b2e2c3088bcd56eb056587f8
# ============================================================================
def check_kb(filename, force_fresh=False):
    url = "https://android.googleapis.com/attestation/status"
    headers = {
        'Cache-Control': 'no-cache, max-age=0',
        'Pragma': 'no-cache'
    }

    try:
        # Load kb_index
        config = get_config()
        kb_index = {}
        if config.kb_index:
            kb_index = load_kb_index()

        # Check for cached CRL data first to avoid multiple network requests
        config_path = get_config_path()
        crl_cache_path = os.path.join(config_path, 'tmp', 'crl_cache.json')
        crl_data = None
        last_modified = 'Unknown'
        content_date = 'Unknown'
        use_cache = False

        # Check if cached file exists and is fresh (less than 15 minute old), unless force_fresh is True
        if not force_fresh and os.path.exists(crl_cache_path):
            cache_age = time.time() - os.path.getmtime(crl_cache_path)
            if cache_age < 900:  # 15 minutes
                try:
                    with open(crl_cache_path, 'r', encoding='utf-8') as f:
                        cached_data = json.load(f)
                        crl_data = cached_data['crl_data']
                        last_modified = cached_data.get('last_modified', 'Unknown')
                        content_date = cached_data.get('content_date', 'Unknown')
                        use_cache = True
                        debug(f"Using cached CRL data (age: {cache_age:.1f} seconds)")
                except (json.JSONDecodeError, KeyError, IOError) as e:
                    debug(f"Failed to load cached CRL data: {e}")

        # If no valid cache, fetch from server
        if not use_cache:
            # Add timestamp to URL to ensure fresh data
            timestamp = int(time.time())
            cache_bust_url = f"{url}?_t={timestamp}"

            # Enhanced cache-busting headers
            fresh_headers = headers.copy()
            fresh_headers.update({
                'Cache-Control': 'no-cache, no-store, must-revalidate, max-age=0',
                'Pragma': 'no-cache',
                'Expires': '0',
                'If-Modified-Since': 'Thu, 01 Jan 1970 00:00:00 GMT',
                'Accept-Encoding': 'identity'
            })

            crl = request_with_fallback(method='GET', url=cache_bust_url, headers=fresh_headers, nocache=True)
            if crl is not None and crl != 'ERROR':
                last_modified = crl.headers.get('last-modified', 'Unknown')
                content_date = crl.headers.get('date', 'Unknown')
                crl_data = crl.json()

                # Cache the data
                try:
                    cache_data = {
                        'crl_data': crl_data,
                        'last_modified': last_modified,
                        'content_date': content_date,
                        'cached_at': datetime.now().isoformat()
                    }
                    with open(crl_cache_path, 'w', encoding='utf-8') as f:
                        json.dump(cache_data, f, indent=2)
                    debug("CRL data cached successfully")
                except IOError as e:
                    debug(f"Failed to cache CRL data: {e}")
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not fetch CRL from {url}")
                return ['invalid']

        # Display CRL info
        print("------------------------------------------------------------------------")
        print(f"CRL Last Modified:     {last_modified}")
        print(f"Server Response Date:  {content_date}")
        crl = crl_data

        print(f"\nChecking keybox: {filename} ...")

        # Calculate file hash for kb_index
        file_hash = ''
        if config.kb_index:
            file_hash = sha1(filename)

        shadow_banned_list = SHADOW_BANNED_ISSUERS
        is_sw_signed = False
        is_google_signed = False
        is_expired = False
        expiring_soon = False
        is_revoked = False
        is_shadow_banned = False
        long_chain = False
        results = []
        ecdsa_root_ca_sn = None
        rsa_root_ca_sn = None

        # Parse keybox XML
        try:
            cleaned_path = filename
            cleanup_result = remove_xml_comments(filename, input_type='file')
            if isinstance(cleanup_result, tuple):
                cleaned_path, cleanup_target = cleanup_result
                if cleanup_target:
                    cleaned_path = cleanup_target
            else:
                cleaned_path = cleanup_result or filename
            tree = ET.parse(cleaned_path)
            root = tree.getroot()
        except Exception as e:
            print(f"❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not parse keybox XML {filename}")
            print(e)
            results.append('invalid')
            return results

        # 1. Validate root element is AndroidAttestation
        if root.tag != 'AndroidAttestation':
            print(f"❌ ERROR: Root element is not AndroidAttestation, found: {root.tag}")
            results.append('invalid_structure')
            return results

        # 2. Check NumberOfKeyboxes
        num_keyboxes = root.find('NumberOfKeyboxes')
        if num_keyboxes is None:
            print("❌ ERROR: Missing NumberOfKeyboxes element")
            results.append('invalid_structure')
            return results
        expected_keyboxes = int(num_keyboxes.text or '0')
        print(f"Expected number of keyboxes: {expected_keyboxes}")

        # 3. Process each Keybox
        keyboxes = root.findall('Keybox')
        if not keyboxes:
            print("❌ ERROR: No Keybox elements found")
            results.append('invalid_structure')
            return results

        if len(keyboxes) != expected_keyboxes:
            print(f"⚠️ WARNING: NumberOfKeyboxes ({expected_keyboxes}) does not match actual keyboxes found ({len(keyboxes)})")

        k = 1
        keybox_data_collection = {}
        RKP_Keybox = False
        for keybox in keyboxes:
            wx.Yield()
            device_id = keybox.get('DeviceID')
            if not device_id:
                print("❌ ERROR: Keybox missing DeviceID attribute")
                results.append('invalid_structure')
            print(f"\nProcessing Keybox {k}/{expected_keyboxes} for Device ID: {device_id}")

            if config.kb_index:
                # Initialize keybox data collection for this specific keybox
                keybox_data_collection = {}

            # 4. Verify both RSA and ECDSA algorithms are present
            required_algorithms = {'rsa', 'ecdsa'}
            found_algorithms = set()

            ecdsa_chain = 'valid'
            rsa_chain = 'valid'
            RKP_Keybox = False
            rkp_cbor_results = []
            for key_element in keybox.findall('Key'):
                wx.Yield()
                algorithm = key_element.get('algorithm')
                if not algorithm:
                    print("  ❌ ERROR: Key element missing algorithm attribute")
                    continue

                # Process the Chain
                algorithm = algorithm.lower()
                print(f"\n→ Processing {algorithm} chain:")
                found_algorithms.add(algorithm)

                # 5. Check PrivateKey
                private_key = key_element.find('PrivateKey')
                if private_key is None:
                    print(f"  ❌ ERROR: No PrivateKey found for {algorithm} key")
                    results.append('missing_private_key')
                    continue

                # 6. Check CertificateChain
                cert_chain = key_element.find('CertificateChain')
                if cert_chain is None:
                    print(f"  ❌ ERROR: No CertificateChain found for {algorithm} key")
                    results.append('missing_chain')
                    continue

                # 7. Verify number of certificates matches
                num_certs_elem = cert_chain.find('NumberOfCertificates')
                if num_certs_elem is None:
                    print(f"  ❌ ERROR: Missing NumberOfCertificates for {algorithm} chain")
                    results.append('invalid_chain')
                    continue

                expected_certs = int(num_certs_elem.text or '0')
                actual_certs = len(cert_chain.findall('Certificate'))
                if actual_certs != expected_certs:
                    print(f"  ⚠️ WARNING: NumberOfCertificates ({expected_certs}) does not match actual certificates found ({actual_certs})")

                # 8. Process certificates
                certs = cert_chain.findall('Certificate')
                if len(certs) < 2:
                    print(f"  ❌ ERROR: {algorithm} chain must have at least 2 certificates (leaf and root)")
                    results.append('invalid_chain')
                    continue

                # Store chain length for kb_index
                chain_length = len(certs)

                # Validate certificate chain
                try:
                    cert_chain = []
                    # Parse private key from the keybox
                    private_key_text = (private_key.text or '').strip()
                    private_key_text = re.sub(re.compile(r'^\s+', re.MULTILINE), '', private_key_text)
                    private_key_text = clean_pem_key(private_key_text)
                    private_key_obj = None

                    try:
                        private_key_obj = serialization.load_pem_private_key(
                            private_key_text.encode(),
                            password=None
                        )
                    except Exception as e:
                        if "EC curves with explicit parameters" in str(e) or "unsupported" in str(e).lower():
                            # Set private_key_obj to a special sentinel value to indicate skipped validation.
                            private_key_obj = "UNSUPPORTED_CURVE"
                        else:
                            print(f"  ❌ ERROR: Failed to parse private key for {algorithm} key: {e}")
                            results.append('invalid_private_key')

                    # Parse certificates in the chain
                    if len(certs) > 4:
                        long_chain = True
                    tab_text = ""
                    for cert in certs:
                        wx.Yield()
                        cert_text = (cert.text or '').strip()
                        parsed_cert = x509.load_pem_x509_certificate(cert_text.encode())
                        cert_chain.append(parsed_cert)
                        ecdsa_leaf = "valid"
                        rsa_leaf = "valid"
                        cert_status = "valid"

                        cert_sn, cert_issuer, cert_subject, sig_algo, expiry, key_usages, parsed, crl_distribution_points = parse_cert(cert.text)

                        # Format the issuer field
                        formatted_issuer, issuer_sn = format_dn(cert_issuer)

                        if issuer_sn in shadow_banned_list:
                            is_shadow_banned = True

                        # Format the issued to field
                        formatted_issued_to, issued_to_sn = format_dn(cert_subject)

                        # indent the chain
                        tab_text += "  "

                        # redact if verbose is not set
                        if get_verbose():
                            cert_sn_text = cert_sn
                            formatted_issued_to_text = formatted_issued_to
                            formatted_issuer_text = formatted_issuer
                        else:
                            cert_sn_text = "REDACTED"
                            formatted_issued_to_text = "REDACTED"
                            formatted_issuer_text = "REDACTED"

                        print(f'{tab_text}Certificate SN:          {cert_sn_text}')
                        print(f'{tab_text}Issued to:               {formatted_issued_to_text}')
                        print(f'{tab_text}Issuer:                  {formatted_issuer_text}')
                        print(f'{tab_text}Signature Algorithm:     {sig_algo}')
                        print(f'{tab_text}Key Usage:               {key_usages}')
                        if crl_distribution_points:
                            print(f'{tab_text}CRL Distribution Points: {crl_distribution_points}')
                        expired_text = ""
                        if expiry and expiry < datetime.now(timezone.utc):
                            expired_text = " (EXPIRED)"
                        print(f"{tab_text}Validity:                {parsed.not_valid_before_utc.date()} to {expiry.date() if expiry else 'Unknown'} {expired_text}\n")

                        if cert_issuer and "Software Attestation" in cert_issuer:
                            is_sw_signed = True
                            cert_status = "sw_signed"

                        if issuer_sn in ['f92009e853b6b045']:
                            is_google_signed = True

                        if cert_sn and cert_sn.strip().lower() in ['84a9d0297b0eb58ae7ff0e80de760605']:
                            is_google_signed = True
                            required_algorithms = {'ecdsa'}
                            RKP_Keybox = True

                        try:
                            cbor_info = decode_cert_cbor_extension(parsed, json_compatible=True)
                            if cbor_info is not None:
                                RKP_Keybox = True
                                required_algorithms = {'ecdsa'}
                                rkp_cbor_results.append((algorithm, cbor_info))
                        except Exception as e:
                            print(f"{tab_text}⚠️ WARNING: Failed to decode RKP CBOR extension ({RKP_PROVISIONING_INFO_OID}): {e}")

                        if expiry and expiry < datetime.now(timezone.utc):
                            is_expired = True
                            print(f"{tab_text}❌❌❌ Certificate is EXPIRED")
                            cert_status = "expired"
                        elif expiry and expiry < datetime.now(timezone.utc) + timedelta(days=30):
                            expiring_soon = True
                            print(f"{tab_text}⚠️ Certificate is EXPIRING SOON")

                        if crl and cert_sn and cert_sn.strip().lower() in (sn.strip().lower() for sn in crl["entries"].keys()):
                            print(f"{tab_text}❌❌❌ Certificate is REVOKED")
                            print(f"{tab_text}❌❌❌ Reason: {crl['entries'][cert_sn]['reason']} ***")
                            is_revoked = True
                            cert_status = "revoked"

                        # Collect status
                        if algorithm == "ecdsa":
                            if tab_text == "  ":
                                ecdsa_leaf = cert_status
                            else:
                                if ecdsa_chain == 'valid':
                                    ecdsa_chain = cert_status
                            if is_google_signed:
                                ecdsa_root_ca_sn = cert_sn
                        elif algorithm == "rsa":
                            if tab_text == "  ":
                                rsa_leaf = cert_status
                            else:
                                if rsa_chain == 'valid':
                                    rsa_chain = cert_status
                            if is_google_signed:
                                rsa_root_ca_sn = cert_sn

                        if config.kb_index:
                            # Add the leaf cert details to keybox_data_collection
                            if algorithm == "ecdsa" and tab_text == "  ":
                                keybox_data_collection["ecdsa_sn"] = cert_sn
                                keybox_data_collection["ecdsa_issuer"] = formatted_issuer
                                keybox_data_collection["ecdsa_leaf"] = ecdsa_leaf
                                keybox_data_collection["ecdsa_length"] = chain_length
                                keybox_data_collection["ecdsa_not_before"] = parsed.not_valid_before_utc.strftime("%Y-%m-%d %H:%M:%S UTC")
                                keybox_data_collection["ecdsa_not_after"] = expiry.strftime("%Y-%m-%d %H:%M:%S UTC") if expiry else ''
                            elif algorithm == "rsa" and tab_text == "  ":
                                keybox_data_collection["rsa_sn"] = cert_sn
                                keybox_data_collection["rsa_issuer"] = formatted_issuer
                                keybox_data_collection["rsa_leaf"] = rsa_leaf
                                keybox_data_collection["rsa_length"] = chain_length
                                keybox_data_collection["rsa_not_before"] = parsed.not_valid_before_utc.strftime("%Y-%m-%d %H:%M:%S UTC")
                                keybox_data_collection["rsa_not_after"] = expiry.strftime("%Y-%m-%d %H:%M:%S UTC") if expiry else ''

                    if config.kb_index:
                        keybox_data_collection["ecdsa_chain"] = ecdsa_chain
                        keybox_data_collection["rsa_chain"] = rsa_chain

                    # First is leaf, last is root
                    leaf_cert = cert_chain[0] if cert_chain else None
                    root_cert = cert_chain[-1] if cert_chain else None
                    intermediate_certs = cert_chain[1:-1] if len(cert_chain) > 1 else []

                    if leaf_cert is None or root_cert is None:
                        print(f"  ❌ ERROR: Certificate chain is empty or incomplete for {algorithm}")
                        results.append('invalid_chain')
                        continue

                    # Verify the private key matches the leaf certificate's public key
                    if private_key_obj is not None and private_key_obj != "UNSUPPORTED_CURVE" and leaf_cert is not None:
                        try:
                            leaf_public_key = leaf_cert.public_key()

                            # For RSA keys
                            if isinstance(private_key_obj, rsa.RSAPrivateKey) and isinstance(leaf_public_key, rsa.RSAPublicKey):
                                priv_public_numbers = private_key_obj.public_key().public_numbers()
                                leaf_public_numbers = leaf_public_key.public_numbers()

                                if (priv_public_numbers.n == leaf_public_numbers.n and
                                    priv_public_numbers.e == leaf_public_numbers.e):
                                    print(f"  ✅ Private key matches leaf certificate for {algorithm} chain")
                                else:
                                    print(f"  ❌ ERROR: Private key does not match leaf certificate for {algorithm} chain")
                                    results.append('key_mismatch')

                            # For ECDSA keys
                            elif isinstance(private_key_obj, ec.EllipticCurvePrivateKey) and isinstance(leaf_public_key, ec.EllipticCurvePublicKey):
                                priv_public_key = private_key_obj.public_key()

                                priv_public_bytes = priv_public_key.public_bytes(
                                    encoding=serialization.Encoding.PEM,
                                    format=serialization.PublicFormat.SubjectPublicKeyInfo
                                )

                                leaf_public_bytes = leaf_public_key.public_bytes(
                                    encoding=serialization.Encoding.PEM,
                                    format=serialization.PublicFormat.SubjectPublicKeyInfo
                                )

                                if priv_public_bytes == leaf_public_bytes:
                                    print(f"  ✅ Private key matches leaf certificate for {algorithm} chain")
                                else:
                                    print(f"  ❌ ERROR: Private key does not match leaf certificate for {algorithm} chain")
                                    results.append('key_mismatch')
                            else:
                                print(f"  ❌ ERROR: Mismatched key types between private key and certificate for {algorithm} chain")
                                results.append('key_mismatch')
                        except Exception as e:
                            print(f"  ❌ ERROR: Failed to verify key pair match: {e}")
                            results.append('key_mismatch')
                    elif private_key_obj == "UNSUPPORTED_CURVE":
                        print(f"  ⚠️ WARNING: Skipped private key validation due to unsupported curve format")

                    # Validate the certificate chain
                    try:
                        # Verify leaf is signed by first intermediate (or root if no intermediates)
                        current_cert = leaf_cert
                        next_cert = intermediate_certs[0] if intermediate_certs else root_cert

                        # Verify leaf cert is signed by next cert in chain
                        if next_cert is None or current_cert is None:
                            results.append('invalid_chain')
                        else:
                            public_key = next_cert.public_key()
                            sig_hash_algo = current_cert.signature_hash_algorithm
                            if sig_hash_algo is None:
                                print(f"  ❌ ERROR: Missing signature hash algorithm for {algorithm}")
                                results.append('invalid_chain')
                            elif isinstance(public_key, rsa.RSAPublicKey):
                                try:
                                    public_key.verify(
                                        current_cert.signature,
                                        current_cert.tbs_certificate_bytes,
                                        padding.PKCS1v15(),
                                        sig_hash_algo
                                    )
                                except Exception as e:
                                    print(f"  ❌ ERROR: RSA Certificate chain validation failed for {algorithm}: {e}")
                                    results.append('invalid_chain')
                            elif isinstance(public_key, ec.EllipticCurvePublicKey):
                                try:
                                    public_key.verify(
                                        current_cert.signature,
                                        current_cert.tbs_certificate_bytes,
                                        ec.ECDSA(sig_hash_algo)
                                    )
                                except Exception as e:
                                    print(f"  ❌ ERROR: ECDSA Certificate chain validation failed for {algorithm}: {e}")
                                    results.append('invalid_chain')

                        # Verify the rest of the chain
                        for i in range(len(intermediate_certs)):
                            wx.Yield()
                            current_cert = intermediate_certs[i]
                            next_cert = intermediate_certs[i + 1] if i + 1 < len(intermediate_certs) else root_cert

                            if current_cert is None or next_cert is None:
                                print(f"  ❌ ERROR: Missing intermediate certificate in chain validation for {algorithm}")
                                results.append('invalid_chain')
                                continue

                            # Verify current_cert was signed by next_cert
                            public_key = next_cert.public_key()
                            if isinstance(public_key, rsa.RSAPublicKey):
                                try:
                                    public_key.verify(
                                        current_cert.signature,
                                        current_cert.tbs_certificate_bytes,
                                        padding.PKCS1v15(),
                                        current_cert.signature_hash_algorithm
                                    )
                                except Exception as e:
                                    print(f"  ❌ RSA Certificate chain validation failed for {algorithm}: {e}")
                                    results.append('invalid_chain')
                            elif isinstance(public_key, ec.EllipticCurvePublicKey):
                                try:
                                    public_key.verify(
                                        current_cert.signature,
                                        current_cert.tbs_certificate_bytes,
                                        ec.ECDSA(current_cert.signature_hash_algorithm)
                                    )
                                except Exception as e:
                                    print(f"  ❌ ECDSA Certificate chain validation failed for {algorithm}: {e}")
                                    results.append('invalid_chain')
                            else:
                                print(f"  ❌ ERROR: Unsupported public key type for {algorithm}")
                                results.append('invalid_chain')
                                # raise ValueError("Unsupported public key type")

                        # Finally verify root signed the last intermediate (if any intermediates exist)
                        if intermediate_certs and root_cert is not None:
                            last_intermediate = intermediate_certs[-1]
                            if last_intermediate is not None:
                                public_key = root_cert.public_key()
                                if isinstance(public_key, rsa.RSAPublicKey):
                                    public_key.verify(
                                        last_intermediate.signature,
                                        last_intermediate.tbs_certificate_bytes,
                                        padding.PKCS1v15(),
                                        last_intermediate.signature_hash_algorithm
                                    )
                                elif isinstance(public_key, ec.EllipticCurvePublicKey):
                                    public_key.verify(
                                        last_intermediate.signature,
                                        last_intermediate.tbs_certificate_bytes,
                                        ec.ECDSA(last_intermediate.signature_hash_algorithm)
                                    )

                        print(f"  ✅ Certificate chain validation successful for {algorithm}")

                    except Exception as e:
                        print(f"  ❌ Certificate chain validation failed for {algorithm}: {e}")
                        results.append('invalid_chain')

                except Exception as e:
                    print(f"❌ ERROR validating certificate chain: {e}")
                    results.append('invalid_chain')

            # Check if all required algorithms were found
            missing_algorithms = required_algorithms - found_algorithms
            if missing_algorithms:
                print(f"\n❌ Missing required algorithm chains: {', '.join(missing_algorithms)}")
                results.append('missing_algorithms')

            if RKP_Keybox:
                print(f"\n✅ Keybox {filename} is RKP keybox")
                if rkp_cbor_results:
                    for algo, cbor_info in rkp_cbor_results:
                        print(f"   RKP Provisioning Info ({algo.upper()}, CBOR {RKP_PROVISIONING_INFO_OID}):")
                        print(format_rkp_cbor_info(cbor_info, indent="    "))
                else:
                    print(f"  ℹ️ No RKP CBOR Provisioning Info extension ({RKP_PROVISIONING_INFO_OID}) found in certificate chain.")

            if config.kb_index:
                # Update kb_index, use ECDSA serial number as the key.
                file_key = filename
                if len(keyboxes) > 1:
                    file_key = f"{filename}__{k}"

                ecdsa_sn = keybox_data_collection.get("ecdsa_sn")
                if ecdsa_sn:
                    # Check if this is a new keybox or existing one
                    is_new_keybox = ecdsa_sn not in kb_index
                    is_new_file = True

                    if is_new_keybox:
                        # Initialize new keybox entry
                        kb_index[ecdsa_sn] = {
                            "ecdsa_sn": ecdsa_sn,
                            "files": []
                        }
                        print(f"  🆕 New keybox detected with ECDSA SN: {ecdsa_sn}")
                    else:
                        # Check if current file is already in the files list
                        for file_entry in kb_index[ecdsa_sn]["files"]:
                            if file_entry["path"] == file_key:
                                is_new_file = False
                                break

                        if is_new_file:
                            print(f"  🔄 Duplicate keybox detected - same ECDSA SN ({ecdsa_sn}) but new file: {file_key}")

                    # Track changes in root level values for existing keyboxes
                    changes_detected = []
                    if not is_new_keybox:
                        # Compare current values with existing ones
                        fields_to_check = [
                            ("ecdsa_issuer", "ECDSA Issuer"),
                            ("ecdsa_leaf", "ECDSA Leaf Status"),
                            ("ecdsa_chain", "ECDSA Chain Status"),
                            ("ecdsa_length", "ECDSA Chain Length"),
                            ("ecdsa_not_before", "ECDSA Not Before"),
                            ("ecdsa_not_after", "ECDSA Not After"),
                            ("rsa_sn", "RSA Serial Number"),
                            ("rsa_issuer", "RSA Issuer"),
                            ("rsa_leaf", "RSA Leaf Status"),
                            ("rsa_chain", "RSA Chain Status"),
                            ("rsa_length", "RSA Chain Length"),
                            ("rsa_not_before", "RSA Not Before"),
                            ("rsa_not_after", "RSA Not After")
                        ]

                        for field_key, field_name in fields_to_check:
                            old_value = kb_index[ecdsa_sn].get(field_key)
                            new_value = keybox_data_collection.get(field_key)

                            if old_value != new_value:
                                changes_detected.append(f"       - {field_name}: '{old_value}' → '{new_value}'")

                    # Report changes if any were detected
                    if changes_detected:
                        print(f"  🔑 Changes detected for ECDSA SN {ecdsa_sn}:")
                        for change in changes_detected:
                            print(change)

                    # Update certificate details
                    kb_index[ecdsa_sn].update({
                        "ecdsa_issuer": keybox_data_collection.get("ecdsa_issuer"),
                        "ecdsa_leaf": keybox_data_collection.get("ecdsa_leaf"),
                        "ecdsa_chain": keybox_data_collection.get("ecdsa_chain"),
                        "ecdsa_length": keybox_data_collection.get("ecdsa_length"),
                        "ecdsa_not_before": keybox_data_collection.get("ecdsa_not_before"),
                        "ecdsa_not_after": keybox_data_collection.get("ecdsa_not_after"),
                        "rsa_sn": keybox_data_collection.get("rsa_sn"),
                        "rsa_issuer": keybox_data_collection.get("rsa_issuer"),
                        "rsa_leaf": keybox_data_collection.get("rsa_leaf"),
                        "rsa_chain": keybox_data_collection.get("rsa_chain"),
                        "rsa_length": keybox_data_collection.get("rsa_length"),
                        "rsa_not_before": keybox_data_collection.get("rsa_not_before"),
                        "rsa_not_after": keybox_data_collection.get("rsa_not_after"),
                        "last_updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    })

                    # Add new file entry if it doesn't exist
                    if is_new_file:
                        kb_index[ecdsa_sn]["files"].append({
                            "path": file_key,
                            "hash": file_hash,
                            "ecdsa_root_ca_sn": ecdsa_root_ca_sn,
                            "rsa_root_ca_sn": rsa_root_ca_sn
                        })
                    else:
                        # Update existing file entry hash
                        for i, file_entry in enumerate(kb_index[ecdsa_sn]["files"]):
                            if file_entry["path"] == file_key:
                                kb_index[ecdsa_sn]["files"][i]["hash"] = file_hash
                                kb_index[ecdsa_sn]["files"][i]["ecdsa_root_ca_sn"] = ecdsa_root_ca_sn
                                kb_index[ecdsa_sn]["files"][i]["rsa_root_ca_sn"] = rsa_root_ca_sn
                                break

            k += 1

        if is_revoked:
            print(f"\n❌❌❌ Keybox {filename} contains revoked certificates!")
            results.append('revoked')
        else:
            print(f"\n✅ certificates in Keybox {filename} are not on the revocation list")
            results.append('valid')
        if is_expired:
            print(f"\n❌❌❌ Keybox {filename} contains expired certificates!")
            results.append('expired')
        if is_sw_signed or not is_google_signed:
            print(f"⚠️ Keybox {filename} is possibly software signed! This is not a hardware-backed keybox!")
            results.append('aosp')
        if expiring_soon:
            print(f"⚠️ Keybox {filename} contains certificates that are expiring soon!")
            results.append('expiring_soon')
        if long_chain:
            print(f"⚠️ Keybox {filename} contains certificates longer chain than normal, this may no work.")
            results.append('long_chain')
        if is_shadow_banned:
            print(f"\n❌❌❌ Keybox {filename} has certificate(s) issued by an authority in shadow banned list!")
            results.append('shadow_banned')
        print('')

        # Save kb_index if it was used
        if config.kb_index:
            save_kb_index(kb_index)

        return results
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in check_kb function")
        print(e)
        traceback.print_exc()


# ============================================================================
#                               Function to clean_pem_key
# ============================================================================
def clean_pem_key(key_text):
    # Key with spaces instead of newlines (common in XML)
    if '-----BEGIN' in key_text and '\n' not in key_text:
        # Split at the BEGIN marker
        parts = re.split(r'(-----BEGIN [^-]+-----)', key_text)
        if len(parts) >= 3:
            header = parts[1]
            # Split at the END marker
            content_parts = re.split(r'(-----END [^-]+-----)', parts[2])
            if len(content_parts) >= 2:
                # Extract the base64 content and format with newlines
                content = content_parts[0].strip()
                content_chunks = content.split()
                formatted_content = '\n'.join(content_chunks)
                footer = content_parts[1]
                # Reassemble the key
                key_text = f"{header}\n{formatted_content}\n{footer}"
    return key_text


# ============================================================================
#                               Function to parse the certificate
# ============================================================================
def parse_cert(cert):
    cert = "\n".join(line.strip() for line in cert.strip().split("\n"))
    parsed = x509.load_pem_x509_certificate(cert.encode(), default_backend())
    issuer = None
    subject = None
    serial_number = None
    sig_algo = None
    expiry = None
    key_usages = 'None'
    crl_distribution_points = None

    try:
        issuer = parsed.issuer.rfc4514_string()
    except Exception as e:
        logging.error(f"Issuer extraction failed: {e}")
    try:
        subject = parsed.subject.rfc4514_string()
    except Exception as e:
        logging.error(f"Subject extraction failed: {e}")
    try:
        serial_number = f'{parsed.serial_number:x}'
    except Exception as e:
        logging.error(f"Serial number extraction failed: {e}")
    try:
        sig_algo = parsed.signature_algorithm_oid._name
    except Exception as e:
        logging.error(f"Signature algorithm extraction failed: {e}")
    try:
        expiry = parsed.not_valid_after_utc
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
    except Exception as e:
        logging.error(f"Expiry extraction failed: {e}")
    try:
        key_usage_ext = parsed.extensions.get_extension_for_oid(ExtensionOID.KEY_USAGE)
        key_usage_typed: KeyUsage = cast(KeyUsage, key_usage_ext.value)
        allowed_usages = []
        if key_usage_typed.digital_signature:
            allowed_usages.append("Digital Signature")
        if key_usage_typed.content_commitment:
            allowed_usages.append("Content Commitment")
        if key_usage_typed.key_encipherment:
            allowed_usages.append("Key Encipherment")
        if key_usage_typed.data_encipherment:
            allowed_usages.append("Data Encipherment")
        if key_usage_typed.key_agreement:
            allowed_usages.append("Key Agreement")
            # Only check encipher_only and decipher_only if key_agreement is True
            if key_usage_typed.encipher_only:
                allowed_usages.append("Encipher Only")
            if key_usage_typed.decipher_only:
                allowed_usages.append("Decipher Only")
        if key_usage_typed.key_cert_sign:
            allowed_usages.append("Certificate Signing")
        if key_usage_typed.crl_sign:
            allowed_usages.append("CRL Signing")
        if allowed_usages:
            key_usages = ", ".join(allowed_usages)
    except Exception as e:
        logging.error(f"Key usage extraction failed: {e}")

    # Extract CRL Distribution Points
    try:
        crl_ext = parsed.extensions.get_extension_for_oid(ExtensionOID.CRL_DISTRIBUTION_POINTS)
        if crl_ext:
            crl_points = []
            for point in cast(list, crl_ext.value):
                if point.full_name:
                    for name in point.full_name:
                        if name.value:
                            crl_points.append(name.value)
            if crl_points:
                crl_distribution_points = crl_points
    except Exception as e:
        if not "ObjectIdentifier(oid=2.5.29.31" in str(e):
            logging.error(f"CRL distribution points extraction failed: {e}")

    return serial_number, issuer, subject, sig_algo, expiry, key_usages, parsed, crl_distribution_points


# ============================================================================
#                      Function _to_json_compatible_cbor
# ============================================================================
def _to_json_compatible_cbor(value: Any) -> Any:
    # Recursively convert decoded CBOR objects into JSON-serializable values.
    if isinstance(value, dict):
        result = {}
        for k, v in value.items():
            if isinstance(k, (bytes, bytearray)):
                key_str = bytes(k).hex()
            elif isinstance(k, bool):
                key_str = "true" if k else "false"
            elif k is None:
                key_str = "null"
            else:
                key_str = str(k)
            result[key_str] = _to_json_compatible_cbor(v)
        return result
    if isinstance(value, list):
        return [_to_json_compatible_cbor(item) for item in value]
    if isinstance(value, (bytes, bytearray)):
        return bytes(value).hex()
    return value


# ============================================================================
#                               Function decode_cbor
# ============================================================================
def decode_cbor(data: bytes | bytearray | memoryview | str, json_compatible: bool = False) -> Any:
    """Decode RFC 8949 CBOR data.

    Args:
        data: Raw CBOR bytes (or a hex string with optional spaces/newlines/colons/0x).
        json_compatible: If True, convert dict keys to strings and byte strings to hex
            strings so the result can be passed directly to json.dumps().

    Returns:
        The decoded Python value (dict, list, int, float, str, bytes, bool, or None).

    Raises:
        TypeError: If data is not bytes-like or str.
        ValueError: If the CBOR payload is empty, truncated, malformed, or has trailing bytes.
    """
    if isinstance(data, str):
        cleaned_hex = re.sub(r'[\s:]+', '', data)
        if cleaned_hex.lower().startswith('0x'):
            cleaned_hex = cleaned_hex[2:]
        try:
            buf = bytes.fromhex(cleaned_hex)
        except ValueError as exc:
            raise ValueError(f"Invalid hex string for CBOR input: {exc}") from exc
    elif isinstance(data, (bytes, bytearray, memoryview)):
        buf = bytes(data)
    else:
        raise TypeError(f"Expected bytes-like object or hex str, got {type(data).__name__}")

    total_len = len(buf)
    if total_len == 0:
        raise ValueError("Empty CBOR payload")

    max_depth = 64

    # --------------------------------------------
    # Sub Function                     _read_bytes
    # --------------------------------------------
    def _read_bytes(pos: int, count: int) -> tuple[bytes, int]:
        end = pos + count
        if count < 0 or end > total_len:
            raise ValueError(f"Unexpected end of CBOR data at offset {pos} (needed {count} bytes)")
        return buf[pos:end], end

    # --------------------------------------------
    # Sub Function                      _read_uint
    # --------------------------------------------
    def _read_uint(ai: int, pos: int) -> tuple[int, int]:
        if ai < 24:
            return ai, pos
        if ai == 24:
            chunk, pos = _read_bytes(pos, 1)
            return chunk[0], pos
        if ai == 25:
            chunk, pos = _read_bytes(pos, 2)
            return struct.unpack('>H', chunk)[0], pos
        if ai == 26:
            chunk, pos = _read_bytes(pos, 4)
            return struct.unpack('>I', chunk)[0], pos
        if ai == 27:
            chunk, pos = _read_bytes(pos, 8)
            return struct.unpack('>Q', chunk)[0], pos
        raise ValueError(f"Invalid CBOR additional info {ai} at offset {pos - 1}")

    # --------------------------------------------
    # Sub Function                    _decode_item
    # --------------------------------------------
    def _decode_item(pos: int, depth: int) -> tuple[Any, int]:
        if depth > max_depth:
            raise ValueError("Maximum CBOR nesting depth exceeded")
        if pos >= total_len:
            raise ValueError(f"Unexpected end of CBOR data at offset {pos}")

        initial = buf[pos]
        pos += 1
        major = initial >> 5
        ai = initial & 0x1F

        # Major type 0: unsigned integer
        if major == 0:
            return _read_uint(ai, pos)

        # Major type 1: negative integer
        if major == 1:
            val, pos = _read_uint(ai, pos)
            return -1 - val, pos

        # Major type 2: byte string
        if major == 2:
            if ai == 31:
                parts = []
                while True:
                    if pos >= total_len:
                        raise ValueError("Unterminated indefinite-length CBOR byte string")
                    if buf[pos] == 0xFF:
                        return b"".join(parts), pos + 1
                    chunk_initial = buf[pos]
                    if (chunk_initial >> 5) != 2 or (chunk_initial & 0x1F) == 31:
                        raise ValueError(f"Invalid chunk inside indefinite-length CBOR byte string at offset {pos}")
                    chunk, pos = _decode_item(pos, depth + 1)
                    parts.append(chunk)
            length, pos = _read_uint(ai, pos)
            return _read_bytes(pos, length)

        # Major type 3: UTF-8 text string
        if major == 3:
            if ai == 31:
                parts = []
                while True:
                    if pos >= total_len:
                        raise ValueError("Unterminated indefinite-length CBOR text string")
                    if buf[pos] == 0xFF:
                        return "".join(parts), pos + 1
                    chunk_initial = buf[pos]
                    if (chunk_initial >> 5) != 3 or (chunk_initial & 0x1F) == 31:
                        raise ValueError(f"Invalid chunk inside indefinite-length CBOR text string at offset {pos}")
                    chunk, pos = _decode_item(pos, depth + 1)
                    parts.append(chunk)
            length, pos = _read_uint(ai, pos)
            raw, pos = _read_bytes(pos, length)
            try:
                return raw.decode('utf-8'), pos
            except UnicodeDecodeError as exc:
                raise ValueError(f"Invalid UTF-8 in CBOR text string at offset {pos - length}: {exc}") from exc

        # Major type 4: array
        if major == 4:
            items = []
            if ai == 31:
                while True:
                    if pos >= total_len:
                        raise ValueError("Unterminated indefinite-length CBOR array")
                    if buf[pos] == 0xFF:
                        return items, pos + 1
                    item, pos = _decode_item(pos, depth + 1)
                    items.append(item)
            count, pos = _read_uint(ai, pos)
            if count > total_len - pos:
                raise ValueError(f"CBOR array length {count} exceeds remaining data at offset {pos}")
            for _ in range(count):
                item, pos = _decode_item(pos, depth + 1)
                items.append(item)
            return items, pos

        # Major type 5: map
        if major == 5:
            mapping = {}
            if ai == 31:
                while True:
                    if pos >= total_len:
                        raise ValueError("Unterminated indefinite-length CBOR map")
                    if buf[pos] == 0xFF:
                        return mapping, pos + 1
                    key, pos = _decode_item(pos, depth + 1)
                    val, pos = _decode_item(pos, depth + 1)
                    if isinstance(key, (list, dict)):
                        key = json.dumps(_to_json_compatible_cbor(key), sort_keys=True)
                    mapping[key] = val
            count, pos = _read_uint(ai, pos)
            if count * 2 > total_len - pos:
                raise ValueError(f"CBOR map length {count} exceeds remaining data at offset {pos}")
            for _ in range(count):
                key, pos = _decode_item(pos, depth + 1)
                val, pos = _decode_item(pos, depth + 1)
                if isinstance(key, (list, dict)):
                    key = json.dumps(_to_json_compatible_cbor(key), sort_keys=True)
                mapping[key] = val
            return mapping, pos

        # Major type 6: semantic tag
        if major == 6:
            tag, pos = _read_uint(ai, pos)
            tagged_val, pos = _decode_item(pos, depth + 1)
            if tag == 2 and isinstance(tagged_val, bytes):
                return int.from_bytes(tagged_val, 'big'), pos
            if tag == 3 and isinstance(tagged_val, bytes):
                return -1 - int.from_bytes(tagged_val, 'big'), pos
            return tagged_val, pos

        # Major type 7: simple values and IEEE 754 floats
        if ai < 20:
            return ai, pos
        if ai == 20:
            return False, pos
        if ai == 21:
            return True, pos
        if ai in (22, 23):
            return None, pos
        if ai == 24:
            chunk, pos = _read_bytes(pos, 1)
            if chunk[0] < 32:
                raise ValueError(f"Invalid 1-byte CBOR simple value {chunk[0]} at offset {pos - 1}")
            return chunk[0], pos
        if ai == 25:
            chunk, pos = _read_bytes(pos, 2)
            return struct.unpack('>e', chunk)[0], pos
        if ai == 26:
            chunk, pos = _read_bytes(pos, 4)
            return struct.unpack('>f', chunk)[0], pos
        if ai == 27:
            chunk, pos = _read_bytes(pos, 8)
            return struct.unpack('>d', chunk)[0], pos
        raise ValueError(f"Invalid CBOR simple/float additional info {ai} at offset {pos - 1}")

    decoded, end_pos = _decode_item(0, 0)
    if end_pos != total_len:
        raise ValueError(f"Trailing bytes after CBOR payload: parsed {end_pos} of {total_len} bytes")

    return _to_json_compatible_cbor(decoded) if json_compatible else decoded


# ============================================================================
#                      Function decode_cert_cbor_extension
# ============================================================================
def decode_cert_cbor_extension(
    cert: x509.Certificate | str | bytes | bytearray | memoryview,
    oid: str = RKP_PROVISIONING_INFO_OID,
    json_compatible: bool = True,
) -> Any:
    """Extract and decode a CBOR-encoded X.509 extension from a certificate.

    Defaults to the Android RKP Provisioning Information Extension
    (OID 1.3.6.1.4.1.11129.2.1.30).

    Args:
        cert: A cryptography.x509.Certificate, PEM string/bytes (indented or
            single-line), headerless base64 DER string, or raw DER bytes.
        oid: Dotted OID string of the CBOR extension to decode.
        json_compatible: If True, return JSON-compatible types (string dict keys,
            hex-encoded bytes) matching standard CBOR-to-JSON output.

    Returns:
        The decoded CBOR structure, or None if the certificate does not contain
        the requested extension.
    """
    if isinstance(cert, x509.Certificate):
        parsed_cert = cert
    elif isinstance(cert, str):
        stripped = cert.strip()
        if "-----BEGIN" in stripped:
            pem_text = clean_pem_key(stripped)
            pem_text = "\n".join(line.strip() for line in pem_text.splitlines() if line.strip())
            parsed_cert = x509.load_pem_x509_certificate(pem_text.encode('ascii'), default_backend())
        else:
            der_bytes = binascii.a2b_base64(re.sub(r'\s+', '', stripped))
            parsed_cert = x509.load_der_x509_certificate(der_bytes, default_backend())
    elif isinstance(cert, (bytes, bytearray, memoryview)):
        raw_cert = bytes(cert)
        if b"-----BEGIN" in raw_cert:
            pem_text = clean_pem_key(raw_cert.decode('ascii'))
            pem_text = "\n".join(line.strip() for line in pem_text.splitlines() if line.strip())
            parsed_cert = x509.load_pem_x509_certificate(pem_text.encode('ascii'), default_backend())
        else:
            parsed_cert = x509.load_der_x509_certificate(raw_cert, default_backend())
    else:
        raise TypeError(f"Unsupported certificate input type: {type(cert).__name__}")

    try:
        ext = parsed_cert.extensions.get_extension_for_oid(x509.ObjectIdentifier(oid))
    except x509.ExtensionNotFound:
        return None

    ext_value = ext.value
    if isinstance(ext_value, x509.UnrecognizedExtension):
        cbor_bytes = ext_value.value
    elif hasattr(ext_value, 'public_bytes'):
        cbor_bytes = ext_value.public_bytes()
    else:
        raise ValueError(f"Unable to read raw bytes from X.509 extension {oid}")

    return decode_cbor(cbor_bytes, json_compatible=json_compatible)


# ============================================================================
#                      Function format_rkp_cbor_info
# ============================================================================
def format_rkp_cbor_info(cbor_info: Any, indent: str = "    ") -> str:
    lines = []
    if isinstance(cbor_info, dict):
        if "1" in cbor_info:
            lines.append(f"{indent}Certificates Issued (30d): {cbor_info['1']}")
        if "3" in cbor_info:
            lines.append(f"{indent}Manufacturer:              {cbor_info['3']}")
        if "4" in cbor_info:
            lines.append(f"{indent}Attested Entity:           {cbor_info['4']}")
        nested = cbor_info.get("5")
        if isinstance(nested, dict):
            if "1" in nested:
                lines.append(f"{indent}Approval Status:           {nested['1']}")
            if "2" in nested:
                lines.append(f"{indent}Certification Hash:        {nested['2']}")
            if "3" in nested:
                lines.append(f"{indent}Sub-Status:                {nested['3']}")
            if "6" in nested:
                lines.append(f"{indent}Device Type:               {nested['6']}")
        if "7" in cbor_info:
            lines.append(f"{indent}Date (Field 7):            {cbor_info['7']}")
        if "8" in cbor_info:
            lines.append(f"{indent}Mobile Provider:           {cbor_info['8']}")

    json_str = json.dumps(cbor_info, indent=2)
    lines.append(f"{indent}Raw CBOR (JSON):")
    for json_line in json_str.splitlines():
        lines.append(f"{indent}{json_line}")
    return "\n".join(lines)


# ============================================================================
#                               Function to format the DN string
# ============================================================================
def format_dn(dn):
    sn = ''
    try:
        formatted = []
        # Split the DN string by commas not preceded by a backslash (escape character)
        parts = re.split(r'(?<!\\),', dn)
        for part in parts:
            # Replace escaped commas with actual commas
            part = part.replace("\\,", ",")
            key, _, value = part.partition("=")
            if not _:
                continue

            key = key.strip().lower()
            if key in ("2.5.4.5", "serialnumber"):
                sn = value.strip()
                formatted.insert(0, sn)
            else:
                formatted.append(value.strip())
        if formatted:
            return ", ".join(formatted), sn
        return "UNKNOWN", sn
    except Exception:
        return "UNKNOWN", sn


# ============================================================================
#                               Function analyze_kb_file
# ============================================================================
def analyze_kb_file(filepath=None, ecdsa_sn=None, ecdsa_issuer=None, rsa_sn=None, rsa_issuer=None, verbose=False):
    try:
        kb_index = load_kb_index()
        if not kb_index:
            print("No kb_index.json data found or file is empty.")
            return

        target_ecdsa_sn = None
        target_data = None

        # Direct lookup by ECDSA SN
        if ecdsa_sn and ecdsa_sn in kb_index:
            target_ecdsa_sn = ecdsa_sn
            target_data = kb_index[ecdsa_sn]

        # Search by filepath if ECDSA SN not provided
        elif filepath:
            for ecdsa_serial, data in kb_index.items():
                files = data.get('files', [])
                for file_entry in files:
                    file_path = file_entry.get('path', '') if isinstance(file_entry, dict) else file_entry
                    if file_path == filepath:
                        target_ecdsa_sn = ecdsa_serial
                        target_data = data
                        break
                if target_data:
                    break

        # Fallback search by other criteria
        elif ecdsa_issuer or rsa_sn or rsa_issuer:
            for ecdsa_serial, data in kb_index.items():
                if ((ecdsa_issuer and data.get('ecdsa_issuer') == ecdsa_issuer) or
                    (rsa_sn and data.get('rsa_sn') == rsa_sn) or
                    (rsa_issuer and data.get('rsa_issuer') == rsa_issuer)):
                    target_ecdsa_sn = ecdsa_serial
                    target_data = data
                    break

        if not target_data:
            print("❌ ERROR: No keybox found matching the specified criteria.")
            return

        target_files = target_data.get('files', [])

        if verbose:
            print("=" * 80)
            print("KEYBOX FILE ANALYSIS REPORT")
            print("=" * 80)
            if filepath:
                print(f"Target File: {filepath}")
            print(f"Target ECDSA SN: {target_ecdsa_sn}")
            print("-" * 80)

            # Display keybox information
            print(f"ECDSA SN:     {target_ecdsa_sn}")
            print(f"RSA SN:       {target_data.get('rsa_sn', 'N/A')}")
            print(f"ECDSA Issuer: {target_data.get('ecdsa_issuer', 'N/A')}")
            print(f"RSA Issuer:   {target_data.get('rsa_issuer', 'N/A')}")
            print(f"ECDSA Leaf:   {target_data.get('ecdsa_leaf', 'N/A')}")
            print(f"ECDSA Chain:  {target_data.get('ecdsa_chain', 'N/A')}")
            print(f"RSA Leaf:     {target_data.get('rsa_leaf', 'N/A')}")
            print(f"RSA Chain:    {target_data.get('rsa_chain', 'N/A')}")
            print(f"Files Count:  {len(target_files)}")
            print("Files:")
            for file_entry in target_files:
                file_path = file_entry.get('path', '') if isinstance(file_entry, dict) else file_entry
                file_hash = file_entry.get('hash', 'N/A') if isinstance(file_entry, dict) else 'N/A'
                if file_hash != 'N/A':
                    print(f"  - {file_path} (hash: {file_hash})")
                else:
                    print(f"  - {file_path}")

        # Find matches with other keyboxes
        hash_matches = []
        rsa_sn_matches = []
        ecdsa_issuer_matches = []
        rsa_issuer_matches = []

        # Get target hashes for comparison
        target_hashes = set()
        for file_entry in target_files:
            file_hash = file_entry.get('hash', '') if isinstance(file_entry, dict) else ''
            if file_hash:
                target_hashes.add(file_hash)

        # Compare with other keyboxes
        for ecdsa_serial, data in kb_index.items():
            if ecdsa_serial == target_ecdsa_sn:
                # If we're analyzing the same ECDSA serial number, we need to check for hash matches within the same group
                # but exclude the target file if analyzing a specific file
                files = data.get('files', [])
                for file_entry in files:
                    file_path = file_entry.get('path', '') if isinstance(file_entry, dict) else file_entry
                    file_hash = file_entry.get('hash', '') if isinstance(file_entry, dict) else ''

                    # Only include if it's not the target file we're analyzing AND has matching hash
                    if file_hash in target_hashes and (not filepath or file_path != filepath):
                        hash_matches.append(file_path)

                # Also check for RSA SN matches within the same group
                if target_data.get('rsa_sn', 'N/A') != 'N/A' and data.get('rsa_sn') == target_data.get('rsa_sn'):
                    for file_entry in files:
                        file_path = file_entry.get('path', '') if isinstance(file_entry, dict) else file_entry
                        # Only include if it's not the target file we're analyzing
                        if not filepath or file_path != filepath:
                            rsa_sn_matches.append(file_path)

                continue

            files = data.get('files', [])

            # Check for matching hashes
            for file_entry in files:
                file_path = file_entry.get('path', '') if isinstance(file_entry, dict) else file_entry
                file_hash = file_entry.get('hash', '') if isinstance(file_entry, dict) else ''
                if file_hash in target_hashes:
                    hash_matches.append(file_path)

            # Check for matching RSA SN
            if target_data.get('rsa_sn', 'N/A') != 'N/A' and data.get('rsa_sn') == target_data.get('rsa_sn'):
                rsa_sn_matches.extend([f.get('path', '') if isinstance(f, dict) else f for f in files])

            # Check for matching ECDSA Issuer
            if target_data.get('ecdsa_issuer', 'N/A') != 'N/A' and data.get('ecdsa_issuer') == target_data.get('ecdsa_issuer'):
                ecdsa_issuer_matches.extend([f.get('path', '') if isinstance(f, dict) else f for f in files])

            # Check for matching RSA Issuer
            if target_data.get('rsa_issuer', 'N/A') != 'N/A' and data.get('rsa_issuer') == target_data.get('rsa_issuer'):
                rsa_issuer_matches.extend([f.get('path', '') if isinstance(f, dict) else f for f in files])

        to_print = f"  FILES WITH IDENTICAL HASH (hash: {list(target_hashes)[0] if target_hashes else 'N/A'}):"
        print("  " + "." * (len(to_print) -2))
        print(to_print)
        if hash_matches:
            for file_path in hash_matches:
                print(f"    - {file_path}")
        else:
            print("    No other files with identical hash found.")

        to_print = f"  FILES WITH IDENTICAL ECDSA SERIAL NUMBER ({target_data.get('ecdsa_sn', 'N/A')}):"
        print("  " + "." * (len(to_print) -2))
        print(to_print)

        # Get all files with the same ECDSA serial number (excluding the target file if analyzing a specific file)
        ecdsa_sn_matches = []
        target_files = target_data.get('files', [])

        if filepath:
            # If analyzing a specific file, exclude it from the list
            for file_entry in target_files:
                file_path = file_entry.get('path', '') if isinstance(file_entry, dict) else file_entry
                if file_path != filepath:
                    ecdsa_sn_matches.append(file_path)
        else:
            # If searching by ECDSA SN directly, show all files
            for file_entry in target_files:
                file_path = file_entry.get('path', '') if isinstance(file_entry, dict) else file_entry
                ecdsa_sn_matches.append(file_path)

        if ecdsa_sn_matches:
            for file_path in ecdsa_sn_matches:
                print(f"    - {file_path}")
        else:
            print("    No other files with identical ECDSA serial number found.")

        to_print = f"  FILES WITH IDENTICAL RSA SERIAL NUMBER ({target_data.get('rsa_sn', 'N/A')}):"
        print("  " + "." * (len(to_print) -2))
        print(to_print)
        if rsa_sn_matches:
            for file_path in rsa_sn_matches:
                print(f"    - {file_path}")
        else:
            print("    No other files with identical RSA serial number found.")

        to_print = f"  FILES WITH SAME ECDSA ISSUER ({target_data.get('ecdsa_issuer', 'N/A')}):"
        print("  " + "." * (len(to_print) -2))
        print(to_print)
        if ecdsa_issuer_matches:
            for file_path in ecdsa_issuer_matches:
                print(f"    - {file_path}")
        else:
            print("    No other files with same ECDSA issuer found.")

        to_print = f"  FILES WITH SAME RSA ISSUER ({target_data.get('rsa_issuer', 'N/A')}):"
        print("  " + "." * (len(to_print) -2))
        print(to_print)
        if rsa_issuer_matches:
            for file_path in rsa_issuer_matches:
                print(f"    - {file_path}")
        else:
            print("    No other files with same RSA issuer found.")

        print("  -------")
        print("  SUMMARY")
        print("  -------")
        print(f"  Hash matches:                      {len(hash_matches)}")
        print(f"  ECDSA SN matches:                  {len(ecdsa_sn_matches)}")
        print(f"  RSA SN matches:                    {len(rsa_sn_matches)}")
        print(f"  ECDSA Issuer matches:              {len(ecdsa_issuer_matches)}")
        print(f"  RSA Issuer matches:                {len(rsa_issuer_matches)}")

        all_matches = set(hash_matches + ecdsa_sn_matches + rsa_sn_matches + ecdsa_issuer_matches + rsa_issuer_matches)
        print(f"  Total unique files with any match: {len(all_matches)}")

    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in analyze_kb_file function")
        traceback.print_exc()


# ============================================================================
#                               Function kb_add_missing_files
# ============================================================================
def kb_add_missing_files(target_path, check_validity=True, dry_run=False, verbose=False):
    try:
        if not target_path or not os.path.exists(target_path):
            print(f"❌ ERROR: Target path '{target_path}' does not exist or is not provided")
            return None

        kb_index = load_kb_index()

        # Get all existing file paths from kb_index
        existing_files = set()
        for ecdsa_sn, entry in kb_index.items():
            files = entry.get('files', [])
            for file_entry in files:
                file_path = file_entry.get('path', '') if isinstance(file_entry, dict) else str(file_entry)
                existing_files.add(os.path.normpath(file_path))

        # Scan for keybox files in target path
        keybox_files = []
        total_scanned = 0

        print(f"Scanning directory: {target_path}")
        print("Looking for keybox files (*.xml)...")

        for root, dirs, files in os.walk(target_path):
            for file in files:
                total_scanned += 1
                if file.lower().endswith('.xml'):
                    file_path = os.path.join(root, file)
                    normalized_path = os.path.normpath(file_path)

                    # Check if this file is already in kb_index
                    if normalized_path not in existing_files:
                        keybox_files.append(file_path)
                        if verbose:
                            print(f"  Found potential keybox: {file_path}")

        print(f"Found {len(keybox_files)} potentially missing keybox files")

        # Initialize results
        results = {
            'total_scanned': total_scanned,
            'missing_files_found': len(keybox_files),
            'valid_files': [],
            'invalid_files': [],
            'added_count': 0
        }

        if not keybox_files:
            print("No missing keybox files found")
            return results

        # Check validity if requested
        if check_validity:
            print("Validating keybox files...")
            for file_path in keybox_files:
                wx.Yield()
                try:
                    # Basic XML validation
                    tree = ET.parse(file_path)
                    root = tree.getroot()

                    # Check if it's a valid keybox file
                    if root.tag == 'AndroidAttestation':
                        keyboxes = root.findall('Keybox')
                        if keyboxes:
                            print(f"  ✅ Valid keybox: {os.path.basename(file_path)}")
                            results['valid_files'].append(file_path)
                        else:
                            print(f"  ❌ Invalid keybox (no Keybox elements): {os.path.basename(file_path)}")
                            results['invalid_files'].append(file_path)
                    else:
                        print(f"  ❌ Invalid keybox (not AndroidAttestation): {os.path.basename(file_path)}")
                        results['invalid_files'].append(file_path)

                except Exception as e:
                    print(f"  ❌ Invalid keybox (parse error): {os.path.basename(file_path)} - {str(e)}")
                    results['invalid_files'].append(file_path)
        else:
            # If not checking validity, assume all are valid
            results['valid_files'] = keybox_files[:]

        # Add valid files to kb_index if not in dry_run mode
        if not dry_run and results['valid_files']:
            print(f"Adding {len(results['valid_files'])} valid keybox files to kb_index...")

            for file_path in results['valid_files']:
                wx.Yield()
                try:
                    print(f"  Processing: {os.path.basename(file_path)}")

                    # Check the keybox to get certificate details
                    kb_results = check_kb(file_path, force_fresh=False)

                    if kb_results and 'invalid' not in kb_results:
                        results['added_count'] += 1
                        if verbose:
                            print(f"    ✅ Added to kb_index")
                    else:
                        print(f"    ⚠️ Keybox validation failed, not added to index")
                        results['invalid_files'].append(file_path)
                        if file_path in results['valid_files']:
                            results['valid_files'].remove(file_path)

                except Exception as e:
                    print(f"    ❌ Error processing keybox: {str(e)}")
                    results['invalid_files'].append(file_path)
                    if file_path in results['valid_files']:
                        results['valid_files'].remove(file_path)

        elif dry_run:
            print("DRY RUN: kb_index is not updated")
            results['added_count'] = len(results['valid_files'])

        return results

    except Exception as e:
        print(f"❌ ERROR: Encountered an error in kb_add_missing_files function")
        traceback.print_exc()
        return None


# ============================================================================
#                 Function: kb_stats
# ============================================================================
def kb_stats(verbose=False, list_unique_files=False, list_valid_entries=False, list_non_common_entries=False, target_path=None, check_file_existence=False, list_non_existent=False, remove_non_existent=False, add_missing_files=False):
    try:
        kb_index = load_kb_index()
        if not kb_index:
            print("❌ ERROR: No kb_index.json data found or file is empty.")
            print("Please ensure keybox files have been processed first and KB indexing is enabled.")
            return None

        print(f"\n" + "=" * 80)
        print("KEYBOX STATISTICS ANALYSIS")
        print("=" * 80)

        # Initialize counters
        stats = {
            'total_entries': len(kb_index),
            'total_files': 0,
            'unique_file_entries': 0,
            'unique_valid_ecdsa_only': 0,
            'unique_valid_all_chains': 0,
            'entries_valid_ecdsa': 0,
            'entries_valid_all_chains': 0,
            'entries_valid_ecdsa_revoked_chain': 0,
            'revoked_ecdsa_leaf': 0,
            'expired_ecdsa_leaf': 0,
            'valid_ecdsa_chain': 0,
            'revoked_ecdsa_chain': 0,
            'unique_ecdsa_issuers': set(),
            'unique_rsa_issuers': set(),
            'unique_ecdsa_root_ca_sns': {},
            'unique_rsa_root_ca_sns': {},
            'non_common_keyboxes_path': {
                'valid_ecdsa': [],
                'invalid': [],
                'valid_count': 0,
                'invalid_count': 0
            },
            'non_existent_files': [],
            'non_existent_count': 0,
            'valid_ecdsa_revoked_chain_entries': [],
            'unique_file_list': [],
            'valid_ecdsa_entries': [],
            'valid_all_chains_entries': [],
            'parsing_errors': 0
        }

        # Track entries to remove if requested
        entries_to_update = []

        # Analyze each entry
        for ecdsa_sn, entry in kb_index.items():
            try:
                # Count total files
                files = entry.get('files', [])
                stats['total_files'] += len(files)

                # Check file existence if requested
                if check_file_existence:
                    existing_files = []
                    for file_entry in files:
                        file_path = file_entry.get('path', '') if isinstance(file_entry, dict) else str(file_entry)
                        if os.path.exists(file_path):
                            existing_files.append(file_entry)
                        else:
                            stats['non_existent_files'].append({
                                'ecdsa_sn': ecdsa_sn,
                                'file_path': file_path,
                                'file_entry': file_entry
                            })
                            stats['non_existent_count'] += 1

                    # Update the files list if we're removing non-existent files
                    if remove_non_existent and len(existing_files) != len(files):
                        entries_to_update.append({
                            'ecdsa_sn': ecdsa_sn,
                            'existing_files': existing_files
                        })

                # Get validation statuses
                ecdsa_leaf = entry.get('ecdsa_leaf', '')
                ecdsa_chain = entry.get('ecdsa_chain', '')
                rsa_leaf = entry.get('rsa_leaf', '')
                rsa_chain = entry.get('rsa_chain', '')

                # Get root CA SNs from the first file entry
                ecdsa_root_ca_sn = None
                rsa_root_ca_sn = None
                if files and isinstance(files[0], dict):
                    ecdsa_root_ca_sn = files[0].get('ecdsa_root_ca_sn')
                    rsa_root_ca_sn = files[0].get('rsa_root_ca_sn')

                ecdsa_leaf_valid = ecdsa_leaf == 'valid' and ecdsa_root_ca_sn
                ecdsa_chain_valid = ecdsa_chain == 'valid'
                rsa_leaf_valid = rsa_leaf == 'valid' and rsa_root_ca_sn
                rsa_chain_valid = rsa_chain == 'valid'

                # Check for single file entries
                if len(files) == 1:
                    stats['unique_file_entries'] += 1
                    stats['unique_file_list'].append({
                        'ecdsa_sn': ecdsa_sn,
                        'file': files[0],
                        'ecdsa_leaf': ecdsa_leaf,
                        'ecdsa_chain': ecdsa_chain,
                        'rsa_leaf': rsa_leaf,
                        'rsa_chain': rsa_chain,
                        'ecdsa_not_after': entry.get('ecdsa_not_after', ''),
                        'rsa_not_after': entry.get('rsa_not_after', '')
                    })

                    # Count unique file entries with valid certificates
                    if ecdsa_leaf_valid and ecdsa_chain_valid:
                        stats['unique_valid_ecdsa_only'] += 1
                    if ecdsa_leaf_valid and ecdsa_chain_valid and rsa_leaf_valid and rsa_chain_valid:
                        stats['unique_valid_all_chains'] += 1

                # Count certificate statuses
                if ecdsa_leaf == 'revoked':
                    stats['revoked_ecdsa_leaf'] += 1
                if ecdsa_leaf == 'expired':
                    stats['expired_ecdsa_leaf'] += 1
                if ecdsa_chain_valid:
                    stats['valid_ecdsa_chain'] += 1
                if ecdsa_chain == 'revoked':
                    stats['revoked_ecdsa_chain'] += 1

                # Count entries with valid certificates
                if ecdsa_leaf_valid and ecdsa_chain_valid:
                    stats['entries_valid_ecdsa'] += 1
                    stats['valid_ecdsa_entries'].append({
                        'ecdsa_sn': ecdsa_sn,
                        'files': files,
                        'file_count': len(files),
                        'ecdsa_issuer': entry.get('ecdsa_issuer', ''),
                        'rsa_issuer': entry.get('rsa_issuer', ''),
                        'rsa_leaf': rsa_leaf,
                        'rsa_chain': rsa_chain,
                        'ecdsa_not_after': entry.get('ecdsa_not_after', ''),
                        'rsa_not_after': entry.get('rsa_not_after', '')
                    })

                # Count entries with valid ECDSA leaf but revoked ECDSA chain
                if ecdsa_leaf_valid and ecdsa_chain == 'revoked':
                    ecdsa_length = entry.get('ecdsa_length', 0)
                    if ecdsa_length <= 3:
                        stats['entries_valid_ecdsa_revoked_chain'] += 1
                        stats['valid_ecdsa_revoked_chain_entries'].append({
                            'ecdsa_sn': ecdsa_sn,
                            'files': files,
                            'file_count': len(files),
                            'ecdsa_leaf': ecdsa_leaf,
                            'ecdsa_chain': ecdsa_chain,
                            'rsa_leaf': rsa_leaf,
                            'rsa_chain': rsa_chain,
                            'ecdsa_issuer': entry.get('ecdsa_issuer', ''),
                            'rsa_issuer': entry.get('rsa_issuer', ''),
                            'ecdsa_not_after': entry.get('ecdsa_not_after', ''),
                            'rsa_not_after': entry.get('rsa_not_after', '')
                        })

                if ecdsa_leaf_valid and ecdsa_chain_valid and rsa_leaf_valid and rsa_chain_valid:
                    stats['entries_valid_all_chains'] += 1
                    stats['valid_all_chains_entries'].append({
                        'ecdsa_sn': ecdsa_sn,
                        'files': files,
                        'file_count': len(files),
                        'ecdsa_issuer': entry.get('ecdsa_issuer', ''),
                        'rsa_issuer': entry.get('rsa_issuer', ''),
                        'ecdsa_not_after': entry.get('ecdsa_not_after', ''),
                        'rsa_not_after': entry.get('rsa_not_after', '')
                    })

                # Collect unique issuers
                ecdsa_issuer = entry.get('ecdsa_issuer', '')
                rsa_issuer = entry.get('rsa_issuer', '')
                if ecdsa_issuer:
                    stats['unique_ecdsa_issuers'].add(ecdsa_issuer)
                if rsa_issuer:
                    stats['unique_rsa_issuers'].add(rsa_issuer)

                # Collect unique root CA serial numbers from files
                for file_entry in files:
                    file_path = file_entry.get('path', '') if isinstance(file_entry, dict) else str(file_entry)

                    # Process ECDSA root CA serial numbers
                    ecdsa_root_ca_sn = file_entry.get('ecdsa_root_ca_sn', '') if isinstance(file_entry, dict) else ''
                    if ecdsa_root_ca_sn:
                        if ecdsa_root_ca_sn not in stats['unique_ecdsa_root_ca_sns']:
                            stats['unique_ecdsa_root_ca_sns'][ecdsa_root_ca_sn] = []
                        stats['unique_ecdsa_root_ca_sns'][ecdsa_root_ca_sn].append(file_path)

                    # Process RSA root CA serial numbers
                    rsa_root_ca_sn = file_entry.get('rsa_root_ca_sn', '') if isinstance(file_entry, dict) else ''
                    if rsa_root_ca_sn:
                        if rsa_root_ca_sn not in stats['unique_rsa_root_ca_sns']:
                            stats['unique_rsa_root_ca_sns'][rsa_root_ca_sn] = []
                        stats['unique_rsa_root_ca_sns'][rsa_root_ca_sn].append(file_path)

                # Check for entries not in target path - only if target_path is specified
                if target_path:
                    has_common_path = False
                    for file_entry in files:
                        file_path = file_entry.get('path', '') if isinstance(file_entry, dict) else str(file_entry)
                        # Normalize path separators for cross-platform comparison
                        if os.path.normpath(target_path).lower() in os.path.normpath(file_path).lower():
                            has_common_path = True
                            break

                    if not has_common_path:
                        entry_info = {
                            'ecdsa_sn': ecdsa_sn,
                            'files': files,
                            'file_count': len(files),
                            'ecdsa_leaf': ecdsa_leaf,
                            'ecdsa_chain': ecdsa_chain,
                            'rsa_leaf': rsa_leaf,
                            'rsa_chain': rsa_chain,
                            'ecdsa_issuer': ecdsa_issuer,
                            'rsa_issuer': rsa_issuer
                        }

                        if ecdsa_leaf_valid and ecdsa_chain_valid:
                            stats['non_common_keyboxes_path']['valid_ecdsa'].append(entry_info)
                            stats['non_common_keyboxes_path']['valid_count'] += 1
                        else:
                            stats['non_common_keyboxes_path']['invalid'].append(entry_info)
                            stats['non_common_keyboxes_path']['invalid_count'] += 1

            except Exception as e:
                print(f"⚠️ Warning: Error processing entry {ecdsa_sn}: {e}")
                stats['parsing_errors'] += 1
                continue

        # Update kb_index if removing non-existent files
        if remove_non_existent and entries_to_update:
            for entry_update in entries_to_update:
                ecdsa_sn = entry_update['ecdsa_sn']
                existing_files = entry_update['existing_files']

                if len(existing_files) == 0:
                    # Remove entire entry if no files exist
                    del kb_index[ecdsa_sn]
                    print(f"  Removed entire entry for ECDSA SN: {ecdsa_sn} (no existing files)")
                else:
                    # Update files list with only existing files
                    kb_index[ecdsa_sn]['files'] = existing_files
                    print(f"  Updated files list for ECDSA SN: {ecdsa_sn} ({len(existing_files)} files remain)")

            # Save updated kb_index
            save_kb_index(kb_index)
            print(f"Updated kb_index.json with {len(entries_to_update)} entries modified")

        # Print results
        print(f"Total entries (keys):                                    {stats['total_entries']:>8,}")
        print(f"Total files:                                             {stats['total_files']:>8,}")
        print()
        print(f"Unique file entries (single file per key) total:         {stats['unique_file_entries']:>8,}")
        print(f"  - Entries with valid ECDSA leaf & chain:               {stats['unique_valid_ecdsa_only']:>8,}")
        print(f"  - Entries with all valid chains (ECDSA + RSA):         {stats['unique_valid_all_chains']:>8,}")
        print()
        print(f"Entries with valid ECDSA leaf & chain:                   {stats['entries_valid_ecdsa']:>8,}")
        print(f"Entries with all valid chains (ECDSA + RSA):             {stats['entries_valid_all_chains']:>8,}")
        print(f"Entries with valid ECDSA leaf but revoked ECDSA chain:   {stats['entries_valid_ecdsa_revoked_chain']:>8,}")
        print()
        print(f"Revoked ECDSA leaf certificates:                         {stats['revoked_ecdsa_leaf']:>8,}")
        print(f"Expired ECDSA leaf certificates:                         {stats['expired_ecdsa_leaf']:>8,}")
        print(f"Valid ECDSA certificate chains:                          {stats['valid_ecdsa_chain']:>8,}")
        print(f"Revoked ECDSA certificate chains:                        {stats['revoked_ecdsa_chain']:>8,}")
        print()
        print(f"Unique ECDSA issuers:                                    {len(stats['unique_ecdsa_issuers']):>8,}")
        print(f"Unique RSA issuers:                                      {len(stats['unique_rsa_issuers']):>8,}")
        print(f"Unique ECDSA root CA serial numbers:                     {len(stats['unique_ecdsa_root_ca_sns']):>8,}")
        print(f"Unique RSA root CA serial numbers:                       {len(stats['unique_rsa_root_ca_sns']):>8,}")

        if target_path:
            print()
            print(f"Entries NOT in '{target_path}':")
            print(f"  Valid ECDSA (leaf & chain):                            {stats['non_common_keyboxes_path']['valid_count']:>8,}")
            print(f"  Invalid/Other:                                         {stats['non_common_keyboxes_path']['invalid_count']:>8,}")

        if check_file_existence:
            print()
            print(f"Non-existent files:                                      {stats['non_existent_count']:>8,}")

        if stats['parsing_errors'] > 0:
            print(f"\nParsing errors encountered:                            {stats['parsing_errors']:>8,}")

        # List unique files if requested
        if list_unique_files and stats['unique_file_list']:
            print(f"\n" + "=" * 80)
            print(f"UNIQUE FILE ENTRIES LIST ({len(stats['unique_file_list'])} entries)")
            print("=" * 80)
            for i, entry in enumerate(stats['unique_file_list'], 1):
                file_path = entry['file'].get('path', '') if isinstance(entry['file'], dict) else str(entry['file'])
                print(f"{i:3d}. ECDSA SN: {entry['ecdsa_sn']}")
                print(f"     Status: ECDSA({entry['ecdsa_leaf']}/{entry['ecdsa_chain']}) RSA({entry['rsa_leaf']}/{entry['rsa_chain']})")
                if entry.get('ecdsa_not_after'):
                    print(f"     ECDSA expires: {entry['ecdsa_not_after']}")
                if entry.get('rsa_not_after'):
                    print(f"     RSA expires:   {entry['rsa_not_after']}")
                print(f"     File: {file_path}")
                print()

        # List valid entries if requested
        if list_valid_entries:
            if stats['valid_ecdsa_entries']:
                print(f"\n" + "=" * 80)
                print(f"ENTRIES WITH VALID ECDSA LEAF & CHAIN ({len(stats['valid_ecdsa_entries'])} entries)")
                print("=" * 80)
                for i, entry in enumerate(stats['valid_ecdsa_entries'], 1):
                    print(f"{i:3d}. ECDSA SN: {entry['ecdsa_sn']}")
                    print(f"     RSA Status: {entry['rsa_leaf']}/{entry['rsa_chain']}")
                    print(f"     ECDSA Issuer: {entry['ecdsa_issuer']}")
                    if entry['rsa_issuer']:
                        print(f"     RSA Issuer: {entry['rsa_issuer']}")
                    if entry.get('ecdsa_not_after'):
                        print(f"     ECDSA expires: {entry['ecdsa_not_after']}")
                    if entry.get('rsa_not_after'):
                        print(f"     RSA expires:   {entry['rsa_not_after']}")
                    print(f"     Files: {entry['file_count']}")
                    # List the actual files
                    kb_entry = kb_index.get(entry['ecdsa_sn'], {})
                    files = kb_entry.get('files', [])
                    for j, file_entry in enumerate(files, 1):
                        file_path = file_entry.get('path', '') if isinstance(file_entry, dict) else str(file_entry)
                        # print(f"       {j}. {file_path}")
                        print(f"       - {file_path}")
                    print()

            if stats['valid_all_chains_entries']:
                print(f"\n" + "=" * 80)
                print(f"ENTRIES WITH ALL VALID CHAINS ({len(stats['valid_all_chains_entries'])} entries)")
                print("=" * 80)
                for i, entry in enumerate(stats['valid_all_chains_entries'], 1):
                    print(f"{i:3d}. ECDSA SN: {entry['ecdsa_sn']}")
                    print(f"     ECDSA Issuer: {entry['ecdsa_issuer']}")
                    print(f"     RSA Issuer: {entry['rsa_issuer']}")
                    if entry.get('ecdsa_not_after'):
                        print(f"     ECDSA expires: {entry['ecdsa_not_after']}")
                    if entry.get('rsa_not_after'):
                        print(f"     RSA expires:   {entry['rsa_not_after']}")
                    print(f"     Files: {entry['file_count']}")
                    # List the actual files
                    kb_entry = kb_index.get(entry['ecdsa_sn'], {})
                    files = kb_entry.get('files', [])
                    for j, file_entry in enumerate(files, 1):
                        file_path = file_entry.get('path', '') if isinstance(file_entry, dict) else str(file_entry)
                        # print(f"       {j}. {file_path}")
                        print(f"       - {file_path}")
                    print()

        # List valid entries with revoked chains if verbose
        if verbose and stats['valid_ecdsa_revoked_chain_entries']:
            print(f"\n" + "=" * 80)
            print(f"ENTRIES WITH VALID ECDSA LEAF BUT REVOKED CHAIN ({len(stats['valid_ecdsa_revoked_chain_entries'])} entries)")
            print("=" * 80)
            for i, entry in enumerate(stats['valid_ecdsa_revoked_chain_entries'], 1):
                print(f"{i:3d}. ECDSA SN: {entry['ecdsa_sn']}")
                print(f"     Status: ECDSA({entry['ecdsa_leaf']}/{entry['ecdsa_chain']}) RSA({entry['rsa_leaf']}/{entry['rsa_chain']})")
                print(f"     ECDSA Issuer: {entry['ecdsa_issuer']}")
                if entry['rsa_issuer']:
                    print(f"     RSA Issuer: {entry['rsa_issuer']}")
                if entry.get('ecdsa_not_after'):
                    print(f"     ECDSA expires: {entry['ecdsa_not_after']}")
                if entry.get('rsa_not_after'):
                    print(f"     RSA expires:   {entry['rsa_not_after']}")
                print(f"     Files: {entry['file_count']}")
                # List the actual files
                kb_entry = kb_index.get(entry['ecdsa_sn'], {})
                files = kb_entry.get('files', [])
                for j, file_entry in enumerate(files, 1):
                    file_path = file_entry.get('path', '') if isinstance(file_entry, dict) else str(file_entry)
                    print(f"       {j}. {file_path}")
                print()

        # List non-existent files if requested
        if list_non_existent and stats['non_existent_files']:
            print(f"\n" + "=" * 80)
            print(f"NON-EXISTENT FILES ({len(stats['non_existent_files'])} files)")
            print("=" * 80)

            # Group non-existent files by ECDSA SN to show existing files for context
            grouped_missing = {}
            for file_info in stats['non_existent_files']:
                ecdsa_sn = file_info['ecdsa_sn']
                if ecdsa_sn not in grouped_missing:
                    grouped_missing[ecdsa_sn] = []
                grouped_missing[ecdsa_sn].append(file_info['file_path'])

            counter = 1
            for ecdsa_sn, missing_files in grouped_missing.items():
                print(f"{counter:3d}. ECDSA SN: {ecdsa_sn}")

                # Get all files for this ECDSA SN from kb_index
                entry = kb_index.get(ecdsa_sn, {})
                all_files = entry.get('files', [])

                # Separate existing and missing files
                existing_files = []
                for file_entry in all_files:
                    file_path = file_entry.get('path', '') if isinstance(file_entry, dict) else str(file_entry)
                    if file_path not in missing_files and os.path.exists(file_path):
                        existing_files.append(file_path)

                # Print missing files
                for missing_file in missing_files:
                    print(f"     Missing: {missing_file}")

                # Print existing files
                if existing_files:
                    for existing_file in existing_files:
                        print(f"     Present: {existing_file}")
                else:
                    print(f"     Present: None")

                print()
                counter += 1

        # List non-common path entries if requested
        if list_non_common_entries:
            if stats['non_common_keyboxes_path']['valid_ecdsa']:
                print(f"\n" + "=" * 80)
                print(f"ENTRIES WITH VALID ECDSA NOT IN COMMON PATH ({len(stats['non_common_keyboxes_path']['valid_ecdsa'])} entries)")
                print("=" * 80)
                for i, entry in enumerate(stats['non_common_keyboxes_path']['valid_ecdsa'], 1):
                    print(f"{i:3d}. ECDSA SN: {entry['ecdsa_sn']}")
                    print(f"     Status: ECDSA({entry['ecdsa_leaf']}/{entry['ecdsa_chain']}) RSA({entry['rsa_leaf']}/{entry['rsa_chain']})")
                    print(f"     Files: {entry['file_count']}")
                    n = 5  # Number of files to show
                    for j, file_entry in enumerate(entry['files'][:n], 1):  # Show first n files
                        file_path = file_entry.get('path', '') if isinstance(file_entry, dict) else str(file_entry)
                        print(f"     {j}. {file_path}")
                    if len(entry['files']) > n:
                        print(f"     ... and {len(entry['files']) - n} more files")
                    print()

            if stats['non_common_keyboxes_path']['invalid']:
                print(f"\n" + "=" * 80)
                print(f"ENTRIES WITH INVALID/OTHER STATUS NOT IN COMMON PATH ({len(stats['non_common_keyboxes_path']['invalid'])} entries)")
                print("=" * 80)
                for i, entry in enumerate(stats['non_common_keyboxes_path']['invalid'], 1):
                    print(f"{i:3d}. ECDSA SN: {entry['ecdsa_sn']}")
                    print(f"     Status: ECDSA({entry['ecdsa_leaf']}/{entry['ecdsa_chain']}) RSA({entry['rsa_leaf']}/{entry['rsa_chain']})")
                    print(f"     Files: {entry['file_count']}")
                    n = 5 # Number of files to show
                    for j, file_entry in enumerate(entry['files'][:n], 1):  # Show first n files
                        file_path = file_entry.get('path', '') if isinstance(file_entry, dict) else str(file_entry)
                        print(f"     {j}. {file_path}")
                    if len(entry['files']) > n:
                        print(f"     ... and {len(entry['files']) - n} more files")
                    print()

        # Verbose output
        if verbose:
            print(f"\n" + "=" * 80)
            print("DETAILED BREAKDOWN")
            print("=" * 80)

            if stats['unique_ecdsa_issuers']:
                print(f"\nUnique ECDSA Issuers ({len(stats['unique_ecdsa_issuers'])}):")
                for issuer in sorted(stats['unique_ecdsa_issuers']):
                    print(f"  - {issuer}")

            if stats['unique_rsa_issuers']:
                print(f"\nUnique RSA Issuers ({len(stats['unique_rsa_issuers'])}):")
                for issuer in sorted(stats['unique_rsa_issuers']):
                    print(f"  - {issuer}")

            if stats['unique_ecdsa_root_ca_sns']:
                print(f"\nUnique ECDSA Root CA Serial Numbers ({len(stats['unique_ecdsa_root_ca_sns'])}):")
                for ecdsa_root_ca_sn in sorted(stats['unique_ecdsa_root_ca_sns'].keys()):
                    print(f"  - {ecdsa_root_ca_sn} ({len(stats['unique_ecdsa_root_ca_sns'][ecdsa_root_ca_sn])} files):")
                    for file_path in sorted(stats['unique_ecdsa_root_ca_sns'][ecdsa_root_ca_sn]):
                        print(f"    - {file_path}")

            if stats['unique_rsa_root_ca_sns']:
                print(f"\nUnique RSA Root CA Serial Numbers ({len(stats['unique_rsa_root_ca_sns'])}):")
                for rsa_root_ca_sn in sorted(stats['unique_rsa_root_ca_sns'].keys()):
                    print(f"  - {rsa_root_ca_sn} ({len(stats['unique_rsa_root_ca_sns'][rsa_root_ca_sn])} files):")
                    for file_path in sorted(stats['unique_rsa_root_ca_sns'][rsa_root_ca_sn]):
                        print(f"    - {file_path}")

        # Add missing files
        if add_missing_files and target_path:
            print(f"\n" + "=" * 80)
            print("SCANNING FOR MISSING KEYBOX FILES")
            print("=" * 80)

            missing_files_results = kb_add_missing_files(

                target_path=target_path,
                check_validity=True,
                dry_run=False,
                verbose=verbose
            )

            if missing_files_results:
                stats['missing_files_scan'] = missing_files_results
                print(f"Missing files scan completed:")
                print(f"  Files scanned: {missing_files_results['total_scanned']:>8,}")
                print(f"  Missing files found: {missing_files_results['missing_files_found']:>8,}")
                if 'valid_files' in missing_files_results:
                    print(f"  Valid files found: {len(missing_files_results['valid_files']):>8,}")
                    print(f"  Invalid files found: {len(missing_files_results['invalid_files']):>8,}")
                print(f"  Files added to kb_index: {missing_files_results['added_count']:>8,}")
        elif add_missing_files and not target_path:
            print(f"\n⚠️ Warning: add_missing_files requested but no target_path specified")

        print("=" * 80)
        return stats

    except Exception as e:
        print(f"❌ ERROR: Unexpected error during analysis: {e}")
        traceback.print_exc()
        return None


# ============================================================================
#                               Function update_kb_index_with_crl
# ============================================================================
def update_kb_index_with_crl():
    try:
        url = "https://android.googleapis.com/attestation/status"
        headers = {
            'Cache-Control': 'no-cache, max-age=0',
            'Pragma': 'no-cache'
        }

        print("Fetching Certificate Revocation List...")

        # Add timestamp to URL to ensure fresh data
        timestamp = int(time.time())
        cache_bust_url = f"{url}?_t={timestamp}"

        # Enhanced cache-busting headers
        fresh_headers = headers.copy()
        fresh_headers.update({
            'Cache-Control': 'no-cache, no-store, must-revalidate, max-age=0',
            'Pragma': 'no-cache',
            'Expires': '0',
            'If-Modified-Since': 'Thu, 01 Jan 1970 00:00:00 GMT',
            'Accept-Encoding': 'identity'
        })

        # Fetch CRL from server
        crl = request_with_fallback(method='GET', url=cache_bust_url, headers=fresh_headers, nocache=True)

        if crl is None or crl == 'ERROR':
            print(f"❌ ERROR: Could not fetch CRL from {url}")
            return {'error': 'Failed to fetch CRL'}

        crl_data = crl.json()

        # Load kb_index
        kb_index = load_kb_index()
        if not kb_index:
            print("❌ ERROR: No kb_index.json data found or file is empty.")
            return {'error': 'No kb_index data found'}

        # Extract revoked entries from CRL
        revoked_entries = set()
        if 'entries' in crl_data:
            for entry_key in crl_data['entries'].keys():
                revoked_entries.add(entry_key.strip().lower())

        print(f"Processing {len(kb_index)} keybox entries against {len(revoked_entries)} revoked certificates...")

        # Track changes
        changes_summary = {
            'total_entries_checked': len(kb_index),
            'entries_modified': 0,
            'ecdsa_leaf_revoked': [],
            'ecdsa_chain_revoked': [],
            'rsa_leaf_revoked': [],
            'rsa_chain_revoked': [],
            'total_changes': 0
        }

        # Process each entry in kb_index
        for ecdsa_sn, entry in kb_index.items():
            entry_modified = False
            changes_for_entry = []

            # Check ECDSA serial number (leaf certificate)
            if entry.get('ecdsa_sn'):
                ecdsa_sn_check = entry['ecdsa_sn'].strip().lower()
                if ecdsa_sn_check in revoked_entries and entry.get('ecdsa_leaf') != 'revoked':
                    old_value = entry.get('ecdsa_leaf', 'unknown')
                    entry['ecdsa_leaf'] = 'revoked'
                    changes_for_entry.append(f"ecdsa_leaf: '{old_value}' → 'revoked'")
                    changes_summary['ecdsa_leaf_revoked'].append({
                        'ecdsa_sn': ecdsa_sn,
                        'old_value': old_value
                    })
                    entry_modified = True

            # Check ECDSA issuer (certificate chain)
            if entry.get('ecdsa_issuer'):
                ecdsa_issuer_check = entry['ecdsa_issuer'].strip().lower()
                if ecdsa_issuer_check in revoked_entries and entry.get('ecdsa_chain') != 'revoked':
                    old_value = entry.get('ecdsa_chain', 'unknown')
                    entry['ecdsa_chain'] = 'revoked'
                    changes_for_entry.append(f"ecdsa_chain: '{old_value}' → 'revoked'")
                    changes_summary['ecdsa_chain_revoked'].append({
                        'ecdsa_sn': ecdsa_sn,
                        'ecdsa_issuer': ecdsa_issuer_check,
                        'old_value': old_value
                    })
                    entry_modified = True

            # Check RSA serial number (leaf certificate)
            if entry.get('rsa_sn'):
                rsa_sn_check = entry['rsa_sn'].strip().lower()
                if rsa_sn_check in revoked_entries and entry.get('rsa_leaf') != 'revoked':
                    old_value = entry.get('rsa_leaf', 'unknown')
                    entry['rsa_leaf'] = 'revoked'
                    changes_for_entry.append(f"rsa_leaf: '{old_value}' → 'revoked'")
                    changes_summary['rsa_leaf_revoked'].append({
                        'ecdsa_sn': ecdsa_sn,
                        'rsa_sn': rsa_sn_check,
                        'old_value': old_value
                    })
                    entry_modified = True

            # Check RSA issuer (certificate chain)
            if entry.get('rsa_issuer'):
                rsa_issuer_check = entry['rsa_issuer'].strip().lower()
                if rsa_issuer_check in revoked_entries and entry.get('rsa_chain') != 'revoked':
                    old_value = entry.get('rsa_chain', 'unknown')
                    entry['rsa_chain'] = 'revoked'
                    changes_for_entry.append(f"rsa_chain: '{old_value}' → 'revoked'")
                    changes_summary['rsa_chain_revoked'].append({
                        'ecdsa_sn': ecdsa_sn,
                        'rsa_issuer': rsa_issuer_check,
                        'old_value': old_value
                    })
                    entry_modified = True

            # Update last_updated timestamp if entry was modified
            if entry_modified:
                entry['last_updated'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                changes_summary['entries_modified'] += 1
                changes_summary['total_changes'] += len(changes_for_entry)
                print(f"🏷️ Updated ECDSA SN {ecdsa_sn}:")
                for change in changes_for_entry:
                    print(f"    - {change}")

                # Show files associated with this keybox
                files = entry.get('files', [])
                print(f"    Files ({len(files)}):")
                for file_entry in files:
                    file_path = file_entry.get('path', '') if isinstance(file_entry, dict) else str(file_entry)
                    print(f"      - {file_path}")
                print()

        # Save updated kb_index if there were changes
        if changes_summary['entries_modified'] > 0:
            save_kb_index(kb_index)
            print(f"\n✅ Updated kb_index.json with {changes_summary['entries_modified']} modified entries")
        else:
            print("\n✅ No entries needed to be updated based on current CRL")

        # Print summary report
        print("\n" + "=" * 80)
        print("KEYBOX INDEX CRL UPDATE SUMMARY")
        print("=" * 80)
        print(f"Total entries checked:            {changes_summary['total_entries_checked']:>8,}")
        print(f"Entries modified:                 {changes_summary['entries_modified']:>8,}")
        print(f"Total individual changes:         {changes_summary['total_changes']:>8,}")
        print()
        print(f"ECDSA leaf certificates revoked:  {len(changes_summary['ecdsa_leaf_revoked']):>8,}")
        print(f"ECDSA chain certificates revoked: {len(changes_summary['ecdsa_chain_revoked']):>8,}")
        print(f"RSA leaf certificates revoked:    {len(changes_summary['rsa_leaf_revoked']):>8,}")
        print(f"RSA chain certificates revoked:   {len(changes_summary['rsa_chain_revoked']):>8,}")
        print("=" * 80)

        return changes_summary

    except Exception as e:
        print(f"❌ ERROR: Encountered an error in update_kb_index_with_crl function")
        traceback.print_exc()
        return {'error': str(e)}


# ============================================================================
#                               Function get_boot_image_info
# ============================================================================
def get_boot_image_info(boot_image_path) -> Any:
    try:
        tool = avbtool.AvbTool()
        if not os.path.isfile(boot_image_path):
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Boot image file not found: {boot_image_path}")
            return None
        info = tool.run(['avbtool.py','info_image', '--image', boot_image_path])
        print('')
        return info

    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in get_boot_image_info function")
        print(e)
        traceback.print_exc()


# ============================================================================
#                               Function run_tool
# ============================================================================
def run_tool(tool_details):
    try:
        config = get_config()
        command = tool_details['command']
        arguments = tool_details['arguments']
        directory = tool_details['directory']
        method = tool_details.get('method', 'Method 3')
        shell_method = 'run_shell3'
        if method == 'Method 1':
            shell_method = 'run_shell'
        elif method == 'Method 2':
            shell_method = 'run_shell2'
        elif method == 'Method 3':
            shell_method = 'run_shell3'
        elif method == 'Method 4':
            # this one is not a function
            shell_method = 'run_shell4'
        detached = tool_details.get('detached', True)

        theCmd = f"\"{command}\" {arguments}"
        if sys.platform.startswith("win"):
            debug(theCmd)
            if shell_method == 'run_shell4':
                subprocess.Popen(theCmd, creationflags=subprocess.CREATE_NEW_CONSOLE, start_new_session=detached, env=get_env_variables())
            else:
                # Dynamic function invocation
                res = globals()[shell_method](theCmd, directory=directory, detached=detached, creationflags=subprocess.CREATE_NEW_CONSOLE)
        elif sys.platform.startswith("linux") and config.linux_shell:
            theCmd = f"{get_linux_shell()} -- /bin/bash -c {theCmd}"
            debug(theCmd)
            if shell_method == 'run_shell4':
                subprocess.Popen(theCmd, start_new_session=detached, env=get_env_variables())
            else:
                # Dynamic function invocation
                res = globals()[shell_method](theCmd, detached=detached)
        elif sys.platform.startswith("darwin"):
            res = run_in_macos_terminal(
                theCmd,
                detached=detached,
                shell_method=shell_method,
                env=get_env_variables(),
                directory=directory or None,
            )

        return 0
    except Exception as e:
        print(f"Failed to run tool: {e}")


# ============================================================================
#                           Function get_db_con
# ============================================================================
def get_db_con():
    try:
        con = get_db()
        if con is None:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to get database connection.")
            return None
        con.execute("PRAGMA foreign_keys = ON")
        con.commit()
        return con
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in get_db_con function")
        traceback.print_exc()
        return None


# ============================================================================
#               Function find_package_ids_with_same_package_boot_hash
# ============================================================================
def find_package_ids_with_same_package_boot_hash(boot_hash):
    con = get_db_con()
    if con is None:
        return []

    sql = """
        SELECT p.id
        FROM PACKAGE p
        WHERE p.boot_hash = ?;
    """
    try:
        with con:
            data = con.execute(sql, (boot_hash,))
            package_ids = [row[0] for row in data.fetchall()]
        return package_ids
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while fetching package IDs.")
        puml(":Encountered an error while fetching package IDs;<<#red>>\n", True)
        traceback.print_exc()
        return []


# ============================================================================
#               Function get_package_sig
# ============================================================================
def get_package_sig(package_id):
    con = get_db_con()
    if con is None:
        return None

    sql = """
        SELECT p.package_sig
        FROM PACKAGE p
        WHERE p.id = ?;
    """
    try:
        with con:
            data = con.execute(sql, (package_id,))
            row = data.fetchone()
            if row:
                return row[0]
            else:
                return None
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while fetching package_sig.")
        puml(":Encountered an error while fetching package_sig;<<#red>>\n", True)
        traceback.print_exc()
        return None


# ============================================================================
#               Function get_boot_id_by_file_path
# ============================================================================
def get_boot_id_by_file_path(file_path):
    con = get_db_con()
    if con is None:
        return None

    sql = """
        SELECT b.id
        FROM boot b
        WHERE b.file_path = ?;
    """
    try:
        with con:
            data = con.execute(sql, (file_path,))
            row = data.fetchone()
            if row:
                return row[0]
            else:
                return None
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in function get_boot_id_by_file_path.")
        puml(":Encountered an error in function get_boot_id_by_file_path;<<#red>>\n", True)
        traceback.print_exc()
        return None


# ============================================================================
#               Function delete_package_boot_record
# ============================================================================
def delete_package_boot_record(boot_id, package_id):
    con = get_db_con()
    if con is None or boot_id is None or package_id is None or boot_id == 0 or package_id == 0 or boot_id == '' or package_id == '':
        return False

    sql = """
        DELETE FROM PACKAGE_BOOT
        WHERE boot_id = ? AND package_id = ?;
    """
    try:
        with con:
            con.execute(sql, (boot_id, package_id))
        con.commit()
        return True
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in function delete_package_boot_record.")
        puml(":Encountered an error in function delete_package_boot_record;<<#red>>\n", True)
        traceback.print_exc()
        return False


# ============================================================================
#               Function delete_boot_record
# ============================================================================
def delete_boot_record(boot_id, delete_file=''):
    con = get_db_con()
    if con is None or boot_id is None or boot_id == 0 or boot_id == '':
        return None

    sql = """
        DELETE FROM BOOT
        WHERE id = ?;
    """
    try:
        with con:
            data = con.execute(sql, (boot_id,))
        con.commit()
        print(f"Cleared db entry for BOOT: {boot_id}")
        # delete the boot file
        if delete_file != '':
            print(f"Deleting Boot file: {delete_file} ...")
            if os.path.exists(delete_file):
                os.remove(delete_file)
                boot_dir = os.path.dirname(delete_file)
                # if deleting init_boot.img and boot.img exists, delete that as well
                boot_img_path = os.path.join(boot_dir, 'boot.img')
                if os.path.exists(boot_img_path) and delete_file.endswith('init_boot.img'):
                    print(f"Deleting {boot_img_path} ...")
                    os.remove(boot_img_path)
            else:
                print(f"⚠️ Warning: Boot file: {delete_file} does not exist")
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in function delete_boot_record.")
        puml(":Encountered an error in function delete_boot_record;<<#red>>\n", True)
        traceback.print_exc()
        return None


# ============================================================================
#               Function delete_last_boot_record
# ============================================================================
def delete_last_boot_record(boot_id, boot_path=''):
    con = get_db_con()
    if con is None or boot_id is None or boot_id == 0 or boot_id == '':
        return False

    # Check to see if this is the last entry for the boot_id, if it is delete it,
    try:
        cursor = con.cursor()
        cursor.execute("SELECT * FROM PACKAGE_BOOT WHERE boot_id = ?", (boot_id,))
        data = cursor.fetchall()
        if len(data) == 0:
            # delete the boot from db
            delete_boot_record(boot_id, boot_path)
        return True
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in function delete_last_boot_record.")
        puml(":Encountered an error in function delete_last_boot_record;<<#red>>\n", True)
        traceback.print_exc()
        print("Aborting ...")
        return False

# ============================================================================
#               Function delete_last_package_record
# ============================================================================
# Check to see if this is the last entry for the package_id, if it is,
# delete the package from db and output a message that a firmware should be selected.
# Also delete unpacked files from factory_images cache
def delete_last_package_record(package_ids, boot_dir):
    con = get_db_con()
    if con is None:
        return False

    try:
        cursor = con.cursor()
        package_ids_tuple = tuple(package_ids)
        placeholders = []
        for unused in package_ids_tuple:
            placeholders.append('?')
        placeholders = ','.join(placeholders)
        query = f"SELECT * FROM PACKAGE_BOOT WHERE package_id IN ({placeholders})"
        cursor.execute(query, package_ids_tuple)
        data = cursor.fetchall()
        if len(data) == 0:
            delete_package = True
            # see if there are any other files in the directory
            files = get_filenames_in_dir(boot_dir)
            if files:
                delete_package = False

            if delete_package:
                config_path = get_config_path()
                for package_id in package_ids:
                    package_sig = get_package_sig(package_id)
                    sql = """
                        DELETE FROM PACKAGE
                        WHERE id = ?;
                    """
                    with con:
                        con.execute(sql, (package_id,))
                    con.commit()
                    if package_sig:
                        print(f"Cleared db entry for PACKAGE: {package_sig}")
                        package_path = os.path.join(config_path, 'factory_images', package_sig)
                        with contextlib.suppress(Exception):
                            print(f"Deleting Firmware cache for: {package_path} ...")
                            delete_all(package_path)
                    else:
                        print(f"⚠️ Warning: Package Signature for package_id: {package_id} does not exist")
        return True
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in function delete_last_package_record.")
        puml(":Encountered an error in function delete_last_package_record;<<#red>>\n", True)
        traceback.print_exc()
        print("Aborting ...")
        return False


# ============================================================================
#               Function insert_boot_record
# ============================================================================
def insert_boot_record(boot_hash, file_path, is_patched, magisk_version, hardware, patch_method, is_odin, is_stock_boot, is_init_boot, patch_source_sha1) -> int | None:
    con = get_db_con()
    if con is None:
        return None

    try:
        cursor = con.cursor()
        sql = """
            INSERT INTO BOOT (boot_hash, file_path, is_patched, magisk_version, hardware, epoch, patch_method, is_odin, is_stock_boot, is_init_boot, patch_source_sha1)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (boot_hash) DO NOTHING
        """
        data = (boot_hash, file_path, is_patched, magisk_version, hardware, time.time(), patch_method, is_odin, is_stock_boot, is_init_boot, patch_source_sha1)
        debug(f"Creating BOOT record, boot_hash: {boot_hash}")
        try:
            cursor.execute(sql, data)
            con.commit()
            boot_id = cursor.lastrowid
            debug(f"DB BOOT record ID: {boot_id}")
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while inserting BOOT record.")
            puml(":Encountered an error while inserting BOOT record;<<#red>>\n", True)
            traceback.print_exc()
            boot_id = 0
        return boot_id
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in function insert_boot_record.")
        puml(":Encountered an error in function insert_boot_record;<<#red>>\n", True)
        traceback.print_exc()
        return 0


# ============================================================================
#               Function insert_package_boot_record
# ============================================================================
def insert_package_boot_record(package_id, boot_id) -> int | None:
    con = get_db_con()
    if con is None:
        return None

    try:
        cursor = con.cursor()

        sql = """
            INSERT INTO PACKAGE_BOOT (package_id, boot_id, epoch)
            VALUES (?, ?, ?)
            ON CONFLICT (package_id, boot_id) DO NOTHING
        """
        data = (package_id, boot_id, time.time())
        try:
            cursor.execute(sql, data)
            con.commit()
            package_boot_id = cursor.lastrowid
            debug(f"DB Package_Boot record ID: {package_boot_id}\n")
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while inserting PACKAGE_BOOT record.")
            puml(":Encountered an error while inserting PACKAGE_BOOT record;<<#red>>\n", True)
            traceback.print_exc()
            package_boot_id = 0
        return package_boot_id
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in function insert_package_boot_record.")
        puml(":Encountered an error in function insert_package_boot_record;<<#red>>\n", True)
        traceback.print_exc()
        return 0


# ============================================================================
#                    Function is_special_magisk_version
# ============================================================================
def is_special_magisk_version(app_version: str | None) -> bool:
    if not app_version:
        return False
    ver_str = str(app_version).strip()
    if not ver_str:
        return False
    if "special" in ver_str.lower():
        return True
    if ":" not in ver_str:
        return False
    ver_name, ver_code = [part.strip() for part in ver_str.split(":", 1)]
    ver_name_lower = ver_name.lower()
    if (ver_name_lower, ver_code) in MAGISK_SPECIAL_KNOWN_VERSIONS:
        return True
    if ver_code.upper() == "MAGISKSU":
        return any(ver_name_lower == known_hash for known_hash, _ in MAGISK_SPECIAL_KNOWN_VERSIONS)
    return False


# ============================================================================
#                               Function magisk_apks
# ============================================================================
def get_rooting_app_apks() -> list | None:
    global _rooting_app_apks
    if _rooting_app_apks is None:
        i = ''
        try:
            apks = []
            mlist = [
                'Magisk Stable',
                'Magisk Beta',
                'Magisk Debug',
                'Magisk Release',
                'Magisk Pre-Release',
                # 'KitsuneMagisk Fork',
                "KernelSU",
                'KernelSU-Next',
                'APatch',
                "SukiSU",
                "Wild_KSU",
                "BakaSU",
                "Magisk zygote64_32 canary",
                *MAGISK_SPECIAL_CHANNELS,
            ]
            for i in mlist:
                wx.Yield()
                apk = get_rooting_app_details(i, include_variants=True)
                if isinstance(apk, list):
                    apks.extend(apk)
                elif apk:
                    apks.append(apk)
            _rooting_app_apks = apks
        except Exception as e:
            _rooting_app_apks = None
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during Rooting App downloads link: {i} processing")
            traceback.print_exc()
    return _rooting_app_apks


# ============================================================================
#                       Function _build_gh_rooting_app_apks
# ============================================================================
def _build_gh_rooting_app_apks(
    channel: str,
    release: dict,
    asset_name_pattern: str,
    package_name: str,
    match_arch: bool = False,
) -> list[MagiskApk]:
    release_version = release.get('tag_name')
    release_notes = release.get('body')
    if release_notes is None:
        release_notes = "No release notes available"

    pattern = re.compile(asset_name_pattern, re.IGNORECASE)
    matching_assets = [a for a in release.get('assets', []) if pattern.match(a.get('name', ''))]
    if not matching_assets:
        return []

    regular_assets = [a for a in matching_assets if 'spoofed' not in a.get('name', '').lower()]
    spoofed_assets = [a for a in matching_assets if 'spoofed' in a.get('name', '').lower()]

    device = get_phone() if match_arch else None
    device_arch = getattr(device, 'architecture', None) if device else None

    def _pick_asset(candidates: list[dict]) -> dict | None:
        if not candidates:
            return None
        if match_arch:
            if device_arch:
                arch_lower = device_arch.lower()
                for asset in candidates:
                    if arch_lower in asset.get('name', '').lower():
                        return asset
            for asset in candidates:
                if 'arm64-v8a' in asset.get('name', '').lower():
                    return asset
        return candidates[0]

    variants: list[MagiskApk] = []
    for variant_channel, group_assets, is_spoofed in (
        (channel, regular_assets, False),
        (f"{channel} Spoofed", spoofed_assets, True),
    ):
        asset = _pick_asset(group_assets)
        if not asset:
            continue
        release_url = asset.get('browser_download_url')
        if not release_url:
            continue
        match = re.search(r'_([0-9]+)-', release_url)
        if match:
            release_versionCode = match.group(1)
        elif release_version:
            release_versionCode = release_version
        else:
            release_versionCode = 0
        ma = MagiskApk(variant_channel)
        setattr(ma, 'version', release_version)
        setattr(ma, 'versionCode', release_versionCode)
        setattr(ma, 'link', release_url)
        setattr(ma, 'note_link', "note_link")
        setattr(ma, 'package', 'spoofed' if is_spoofed else package_name)
        setattr(ma, 'release_notes', release_notes)
        variants.append(ma)

    return variants


# ============================================================================
#                               Function get_rooting_app_details
# ============================================================================
@overload
def get_rooting_app_details(channel, include_variants: Literal[False] = False) -> MagiskApk | None: ...
@overload
def get_rooting_app_details(channel, include_variants: Literal[True]) -> MagiskApk | list[MagiskApk] | None: ...
def get_rooting_app_details(channel, include_variants: bool = False) -> MagiskApk | list[MagiskApk] | None:
    ma = MagiskApk(channel)
    if channel == 'Magisk Stable':
        url = "https://raw.githubusercontent.com/topjohnwu/magisk-files/master/stable.json"

    elif channel == 'Magisk Beta':
        url = "https://raw.githubusercontent.com/topjohnwu/magisk-files/master/beta.json"

    elif channel == 'Magisk Canary':
        url = "https://raw.githubusercontent.com/topjohnwu/magisk-files/master/canary.json"

    elif channel == 'Magisk Debug':
        url = "https://raw.githubusercontent.com/topjohnwu/magisk-files/master/debug.json"

    elif channel == 'Magisk Alpha':
        try:
            # Now published at appcenter: https://install.appcenter.ms/users/vvb2060/apps/magisk/distribution_groups/public
            info_endpoint = "https://install.appcenter.ms/api/v0.1/apps/vvb2060/magisk/distribution_groups/public/public_releases?scope=tester"
            release_endpoint = "https://install.appcenter.ms/api/v0.1/apps/vvb2060/magisk/distribution_groups/public/releases/{}"
            res = request_with_fallback(method='GET', url=info_endpoint)
            if isinstance(res, str):
                return
            latest_id = res.json()[0]['id']
            res = request_with_fallback(method='GET', url=release_endpoint.format(latest_id))
            if isinstance(res, str):
                return
            latest_release = res.json()
            setattr(ma, 'version', latest_release['short_version'])
            setattr(ma, 'versionCode', latest_release['version'])
            setattr(ma, 'link', latest_release['download_url'])
            setattr(ma, 'note_link', "note_link")
            setattr(ma, 'package', get_rooting_app_package('magisk'))
            setattr(ma, 'release_notes', latest_release['release_notes'])
            return ma
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during Alpha processing")
            traceback.print_exc()
            return

    # elif channel == 'KitsuneMagisk Fork':
    #     url = "https://1q23lyc45.github.io/canary.json"

    elif channel == 'Magisk Delta Canary':
        url = "https://raw.githubusercontent.com/HuskyDG/magisk-files/main/canary.json"

    elif channel == 'Magisk Delta Debug':
        url = "https://raw.githubusercontent.com/HuskyDG/magisk-files/main/debug.json"

    elif channel == 'Magisk Release':
        try:
            # https://github.com/topjohnwu/Magisk/releases
            release = get_gh_release_object(user='topjohnwu', repo='Magisk', include_prerelease=False, latest_any=False)
            if release:
                release_version = release['tag_name']
                release_notes = release['body']
                release_url = gh_asset_utility(release_object=release, asset_name_pattern=r'^Magisk.*\.apk$', download=False)
                if release_notes is None:
                    release_version = "No release notes available"
                if release_url is None:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not find Magisk Release APK")
                    return
                match = re.search(r'_([0-9]+)-', release_url)
                if match:
                    release_versionCode =  match.group(1)
                else:
                    if release_version:
                        release_versionCode = f"{release_version.replace('v', '').replace('.', '')}00"
                    else:
                        release_versionCode = 0
                setattr(ma, 'version', release_version)
                setattr(ma, 'versionCode', release_versionCode)
                setattr(ma, 'link', release_url)
                setattr(ma, 'note_link', "note_link")
                setattr(ma, 'package', get_rooting_app_package('magisk'))
                setattr(ma, 'release_notes', release_notes)
                return ma
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not find {channel} on GitHub")
                return
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during Magisk Release processing")
            traceback.print_exc()
            return

    elif channel == 'Magisk Pre-Release':
        try:
            # https://github.com/topjohnwu/Magisk/releases
            release = get_gh_release_object(user='topjohnwu', repo='Magisk', include_prerelease=True, latest_any=True)
            if release:
                release_version = release['tag_name']
                release_notes = release['body']
                release_url = gh_asset_utility(release_object=release, asset_name_pattern=r'^Magisk.*\.apk$', download=False)
                if release_notes is None:
                    release_version = "No release notes available"
                if release_url is None:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not find Magisk Release APK")
                    return
                match = re.search(r'_([0-9]+)-', release_url)
                if match:
                    release_versionCode =  match.group(1)
                else:
                    if release_version:
                        release_versionCode = release_versionCode = f"{release_version.replace('v', '').replace('.', '')}00"
                    else:
                        release_versionCode = 0
                setattr(ma, 'version', release_version)
                setattr(ma, 'versionCode', release_versionCode)
                setattr(ma, 'link', release_url)
                setattr(ma, 'note_link', "note_link")
                setattr(ma, 'package', get_rooting_app_package('magisk'))
                setattr(ma, 'release_notes', release_notes)
                return ma
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not find {channel} on GitHub")
                return
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during Magisk Release processing")
            traceback.print_exc()
            return

    elif channel == 'KernelSU':
        try:
            # https://github.com/tiann/KernelSU/releases
            release = get_gh_release_object(user='tiann', repo='KernelSU', include_prerelease=False, latest_any=False)
            if release:
                variants = _build_gh_rooting_app_apks(
                    channel=channel,
                    release=release,
                    asset_name_pattern=r'^KernelSU.*\.apk$',
                    package_name=get_rooting_app_package('kernelsu'),
                )
                if not variants:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not find KernelSU APK")
                    return
                return variants if include_variants else variants[0]
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not find {channel} on GitHub")
                return
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during KernelSU processing")
            traceback.print_exc()
            return

    elif channel == 'KernelSU-Next':
        try:
            # https://github.com/KernelSU-Next/KernelSU-Next/releases
            release = get_gh_release_object(user='KernelSU-Next', repo='KernelSU-Next', include_prerelease=False, latest_any=False)
            if release:
                variants = _build_gh_rooting_app_apks(
                    channel=channel,
                    release=release,
                    asset_name_pattern=r'^KernelSU_Next.*\.apk$',
                    package_name=get_rooting_app_package('ksu_next'),
                )
                if not variants:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not find KernelSU-Next APK")
                    return
                return variants if include_variants else variants[0]
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not find {channel} on GitHub")
                return
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during KernelSU-Next processing")
            traceback.print_exc()
            return

    elif channel == 'SukiSU':
        try:
            # https://github.com/SukiSU-Nova/SukiSU-Nova/releases
            release = get_gh_release_object(user='SukiSU-Nova', repo='SukiSU-Nova', include_prerelease=False, latest_any=False)
            if release:
                sukisu_pkg = get_rooting_app_package('sukisu')
                if not sukisu_pkg or sukisu_pkg == 'com.sukisu.ultra':
                    sukisu_pkg = 'com.sukisu.nova'
                variants = _build_gh_rooting_app_apks(
                    channel=channel,
                    release=release,
                    asset_name_pattern=r'^SukiSU.*\.apk$',
                    package_name=sukisu_pkg,
                    match_arch=True,
                )
                if not variants:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not find SukiSU APK")
                    return
                return variants if include_variants else variants[0]
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not find {channel} on GitHub")
                return
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during SukiSU processing")
            traceback.print_exc()
            return

    elif channel == 'Wild_KSU':
        try:
            # https://github.com/WildKernels/Wild_KSU/releases
            release = get_gh_release_object(user='WildKernels', repo='Wild_KSU', include_prerelease=False, latest_any=False)
            if release:
                variants = _build_gh_rooting_app_apks(
                    channel=channel,
                    release=release,
                    asset_name_pattern=r'^Wild_KSU.*\.apk$',
                    package_name=get_rooting_app_package('wild_ksu'),
                )
                if not variants:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not find Wild_KSU APK")
                    return
                return variants if include_variants else variants[0]
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not find {channel} on GitHub")
                return
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during Wild_KSU processing")
            traceback.print_exc()
            return

    elif channel == 'BakaSU':
        try:
            # https://github.com/Baka-SU/BakaSU/releases
            releases = get_gh_release_object(user='Baka-SU', repo='BakaSU', latest_any=True, get_all_releases=True)
            release = next((r for r in releases if not r.get('prerelease')), releases[0]) if releases else None
            if release:
                bakasu_pkg = get_rooting_app_package('bakasu') or 'com.resukisu.resukisu'
                variants = _build_gh_rooting_app_apks(
                    channel=channel,
                    release=release,
                    asset_name_pattern=r'^(?:BakaSU|ReSukiSU)(?!.*-debug\.apk$).*\.apk$',
                    package_name=bakasu_pkg,
                    match_arch=True,
                )
                if not variants:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not find BakaSU APK")
                    return
                return variants if include_variants else variants[0]
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not find {channel} on GitHub")
                return
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during BakaSU processing")
            traceback.print_exc()
            return

    elif channel == 'APatch':
        try:
            # https://github.com/bmax121/APatch/releases
            release = get_gh_release_object(user='bmax121', repo='APatch', include_prerelease=False, latest_any=False)
            if release:
                release_version = release['tag_name']
                release_notes = release['body']
                release_url = gh_asset_utility(release_object=release, asset_name_pattern=r'^APatch_.*\.apk$', download=False)
                if release_notes is None:
                    release_version = "No release notes available"
                if release_url is None:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not find APatch APK")
                    return
                match = re.search(r'_([0-9]+)-', release_url)
                if match:
                    release_versionCode =  match.group(1)
                else:
                    if release_version:
                        release_versionCode = release_version
                    else:
                        release_versionCode = 0
                setattr(ma, 'version', release_version)
                setattr(ma, 'versionCode', release_versionCode)
                setattr(ma, 'link', release_url)
                setattr(ma, 'note_link', "note_link")
                setattr(ma, 'package', get_rooting_app_package('apatch'))
                setattr(ma, 'release_notes', release_notes)
                return ma
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not find {channel} on GitHub")
                return
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during APatch processing")
            traceback.print_exc()
            return

    elif channel == 'Magisk zygote64_32 stable':
        url = "https://raw.githubusercontent.com/Namelesswonder/magisk-files/main/stable.json"

    elif channel == 'Magisk zygote64_32 beta':
        url = "https://raw.githubusercontent.com/Namelesswonder/magisk-files/main/beta.json"

    elif channel == 'Magisk zygote64_32 canary':
        # url = "https://raw.githubusercontent.com/Namelesswonder/magisk-files/main/canary.json"
        url = "https://raw.githubusercontent.com/ActiveIce/Magisk_zygote64_32/master/canary.json"

    elif channel == 'Magisk zygote64_32 debug':
        url = "https://raw.githubusercontent.com/Namelesswonder/magisk-files/main/debug.json"

    elif channel == 'Magisk special 25203':
        url = ""
        setattr(ma, 'version', "f9e82c9e")
        setattr(ma, 'versionCode', "25203")
        setattr(ma, 'link', "https://github.com/badabing2005/Magisk/releases/download/versionCode_25203/app-release.apk")
        setattr(ma, 'note_link', "note_link")
        setattr(ma, 'package', get_rooting_app_package('magisk'))
        release_notes = """
## 2022.10.03 Special Magisk v25.2 Build\n\n
This is a special Magisk build by XDA Member [gecowa6967](https://xdaforums.com/m/gecowa6967.11238881/)\n\n
- Based on build versionCode: 25203 versionName: f9e82c9e\n
- Modified to disable loading modules.\n
- Made to recover from bootloops due to bad / incompatible Modules.\n\n
### Steps to follow
If your are bootlooping due to bad modules, and if you load stock boot image, it works fine but you're not rooted to removed modules, then follow these steps.\n\n
- Uninstall the currently installed Magisk Manager.\n
- Install this special version.\n
- Create a patched boot / init_boot using this Magisk Manager version.\n
- Flash the patched image.\n
- You should now be able to get root access, and your modules will not load.\n
- Delete / Disable suspect modules.\n
- Uninstall this Magisk Manager.\n
- Install your Magisk Manager of choice.\n
- Create patched boot / init_boot image.\n
- Flash the patched image.\n
- You should be good to go.\n\n
### Full Details: [here](https://xdaforums.com/t/magisk-general-support-discussion.3432382/page-2667#post-87520397)\n
        """
        setattr(ma, 'release_notes', release_notes)
        return ma

    elif channel == 'Magisk special 26401':
        url = ""
        setattr(ma, 'version', "76aef836")
        setattr(ma, 'versionCode', "26401")
        setattr(ma, 'link', "https://github.com/badabing2005/Magisk/releases/download/versionCode_26401/app-release.apk")
        setattr(ma, 'note_link', "note_link")
        setattr(ma, 'package', get_rooting_app_package('magisk'))
        release_notes = """
## 2023.11.12 Special Magisk v26.4 Build\n\n
This is a special Magisk build\n\n
- Based on build versionCode: 26401 versionName: 76aef836\n
- Modified to disable loading modules while keeping root.\n
- Made to recover from bootloops due to bad / incompatible Modules.\n\n
### Steps to follow [here](https://github.com/badabing2005/Magisk)\n
        """
        setattr(ma, 'release_notes', release_notes)
        return ma
    elif channel == 'Magisk special 27001':
        url = ""
        setattr(ma, 'version', "79fd3e40")
        setattr(ma, 'versionCode', "27001")
        setattr(ma, 'link', "https://github.com/badabing2005/Magisk/releases/download/versionCode_27001/app-release.apk")
        setattr(ma, 'note_link', "note_link")
        setattr(ma, 'package', get_rooting_app_package('magisk'))
        release_notes = """
## 2024.02.12 Special Magisk v27.0 Build\n\n
This is a special Magisk build\n\n
- Based on build versionCode: 27001 versionName: 79fd3e40\n
- Modified to disable loading modules while keeping root.\n
- Made to recover from bootloops due to bad / incompatible Modules.\n\n
### Steps to follow [here](https://github.com/badabing2005/Magisk)\n
        """
        setattr(ma, 'release_notes', release_notes)
        return ma
    elif channel == 'Magisk special 30600':
        url = ""
        setattr(ma, 'version', "0d63870f")
        setattr(ma, 'versionCode', "30600")
        setattr(ma, 'link', "https://github.com/badabing2005/Magisk/releases/download/versionCode_30600/app-release.apk")
        setattr(ma, 'note_link', "note_link")
        setattr(ma, 'package', get_rooting_app_package('magisk'))
        release_notes = """
## 2025.12.05 Special Magisk v30.6 Build\n\n
This is a special Magisk build\n\n
- Based on build versionCode: 30600 versionName: 0d63870f\n
- Modified to disable loading modules while keeping root.\n
- Made to recover from bootloops due to bad / incompatible Modules.\n\n
### Steps to follow [here](https://github.com/badabing2005/Magisk)\n
        """
        setattr(ma, 'release_notes', release_notes)
        return ma
    elif channel == 'Magisk special 31100':
        url = ""
        setattr(ma, 'version', "81c9719")
        setattr(ma, 'versionCode', "31100")
        setattr(ma, 'link', "https://github.com/badabing2005/Magisk/releases/download/versionCode_31100/app-release.apk")
        setattr(ma, 'note_link', "note_link")
        setattr(ma, 'package', get_rooting_app_package('magisk'))
        release_notes = """
## 2026.12.26 Special Magisk v31.1 Build\n\n
This is a special Magisk build\n\n
- Based on build versionCode: 31100 versionName: 81c9719\n
- Modified to disable loading modules while keeping root.\n
- Made to recover from bootloops due to bad / incompatible Modules.\n\n
### Steps to follow [here](https://github.com/badabing2005/Magisk)\n
        """
        setattr(ma, 'release_notes', release_notes)
        return ma

    else:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unknown Magisk channel {channel}\n")
        return

    try:
        payload={}
        headers = {
            'Content-Type': "application/json"
        }
        response = request_with_fallback(method='GET', url=url, headers=headers, data=payload)
        if isinstance(response, str):
            return
        if response.status_code != 200:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get Magisk downloads links: {url}")
            return
        data = response.json()
        setattr(ma, 'version', data['magisk']['version'])
        setattr(ma, 'versionCode', data['magisk']['versionCode'])
        setattr(ma, 'link', data['magisk']['link'])
        note_link = data['magisk']['note']
        setattr(ma, 'note_link', note_link)
        setattr(ma, 'package', get_rooting_app_package('magisk'))
        if channel in ['Magisk Delta Canary', 'Magisk Delta Debug', 'KitsuneMagisk Fork']:
            setattr(ma, 'package', get_rooting_app_package('magisk'))
        # Get the note contents
        headers = {}
        with contextlib.suppress(Exception):
            setattr(ma, 'release_notes', '')
            response = request_with_fallback(method='GET', url=ma.note_link, headers=headers, data=payload)
            if isinstance(response, str):
                setattr(ma, 'release_notes', '')
                return ma
            if response.status_code != 200:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get Magisk download release_notes: {url}")
                return
            setattr(ma, 'release_notes', response.text)
        return ma
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during Magisk downloads links: {url} processing")
        traceback.print_exc()
        return


# ============================================================================
#                    Function parse_bootloader_version
# ============================================================================
def parse_bootloader_version(version):
    # Parse version string in format "Major.minor-patch"
    if not version:
        return None
    try:
        major_minor, patch = version.split('-', 1)
        major, minor = major_minor.split('.', 1)
        return (int(major), int(minor), int(patch))
    except (ValueError, AttributeError):
        print(f"⚠️ Warning: Unable to parse bootloader version: {version}")
        return None


# ============================================================================
#                    Function is_bootloader_version_older
# ============================================================================
def is_bootloader_version_older(version, min_version):
    v1 = parse_bootloader_version(version)
    v2 = parse_bootloader_version(min_version)
    if not v1 or not v2:
        # Can't determine, assume it's not older
        return False

    # Compare major.minor-patch components
    return (v1[0] < v2[0] or
            (v1[0] == v2[0] and v1[1] < v2[1]) or
            (v1[0] == v2[0] and v1[1] == v2[1] and v1[2] < v2[2]))


# ============================================================================
#                    Function get_bootloader_versions
# ============================================================================
def get_bootloader_versions():
    temp_dir = None
    try:
        device = get_phone()
        if not device:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: You must first select a valid device.")
            return

        if not device.rooted:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Device is not rooted.")
            puml(":Device is not rooted;<<#red>>\n}\n")
            return

        res = device.get_partitions()
        if res == -1:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to get partitions from the device, aborting ...")
            puml(":Failed to get partitions from the device;<<#red>>\n}\n")
            return


        if 'abl_a' not in res or 'abl_b' not in res:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Device does not have abl_a and/or abl_b partitions, aborting ...")
            puml(":Device does not have abl_a and abl_b partitions;<<#red>>\n}\n")
            return

        # first delete existing abl_a and abl_b dumps if it exists on the phone
        path = "/data/local/tmp/abl_a.img"
        res = device.delete(path, True)
        if res != 0:
            print("Aborting ...\n")
            puml(":Failed to delete old abl_a image from the phone;<<#red>>\n}\n")
            return
        path = "/data/local/tmp/abl_b.img"
        res = device.delete(path, True)
        if res != 0:
            print("Aborting ...\n")
            puml(":Failed to delete old abl_b image from the phone;<<#red>>\n}\n")
            return

        # dump abl_a and abl_b to the phone
        res, file_path = device.dump_partition(partition='abl', slot='a')
        if res != 0:
            print("Aborting ...\n")
            puml(":Failed to dump abl_a partition to the phone;<<#red>>\n}\n")
            return
        res, file_path = device.dump_partition(partition='abl', slot='b')
        if res != 0:
            print("Aborting ...\n")
            puml(":Failed to dump abl_a partition to the phone;<<#red>>\n}\n")
            return

        # pull abl_a and abl_b from the phone
        temp_dir = tempfile.mkdtemp(dir=tempfile.gettempdir())
        path = "/data/local/tmp/abl_a.img"
        res = device.pull_file(path, os.path.join(temp_dir, "abl_a.img"), False)
        if res != 0:
            print("Aborting ...\n")
            puml(":Failed to pull abl_a image from the phone;<<#red>>\n}\n")
            res = device.delete(path, True)
            return
        res = device.delete(path, True)
        path = "/data/local/tmp/abl_b.img"
        res = device.pull_file(path, os.path.join(temp_dir, "abl_b.img"), False)
        if res != 0:
            print("Aborting ...\n")
            puml(":Failed to pull abl_b image from the phone;<<#red>>\n}\n")
            res = device.delete(path, True)
            return
        res = device.delete(path, True)

        # Open the bootloader versions from the dumped images
        with open(os.path.join(temp_dir, "abl_a.img"), 'rb') as f:
            abl_a_data = f.read()
        with open(os.path.join(temp_dir, "abl_b.img"), 'rb') as f:
            abl_b_data = f.read()

        # Get the device codename(s)
        device_codenames = [
            prefix.encode('utf-8')
            for prefix in device._get_bootloader_version_prefixes()
        ]

        # Process abl_a
        abl_a_version = None
        for codename in device_codenames:
            pos = abl_a_data.find(codename)
            if pos != -1:
                prefix_len = len(codename)
                pos += prefix_len
                end_pos = abl_a_data.find(b'\x00', pos)
                if end_pos != -1:
                    abl_a_version = abl_a_data[pos:end_pos].decode('utf-8').strip('\x00')
                    debug(f"Found bootloader version in abl_a.img with prefix {codename.decode()}")
                    break
        if abl_a_version is None:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not find bootloader version in abl_a.img")
            puml(":Could not find bootloader version in abl_a.img;<<#red>>\n}\n")
            return

        # Process abl_b
        abl_b_version = None
        for codename in device_codenames:
            pos = abl_b_data.find(codename)
            if pos != -1:
                prefix_len = len(codename)
                pos += prefix_len
                end_pos = abl_b_data.find(b'\x00', pos)
                if end_pos != -1:
                    abl_b_version = abl_b_data[pos:end_pos].decode('utf-8').strip('\x00')
                    debug(f"Found bootloader version in abl_b.img with prefix {codename.decode()}")
                    break
        if abl_b_version is None:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not find bootloader version in abl_b.img")
            puml(":Could not find bootloader version in abl_b.img;<<#red>>\n}\n")
            return

        # Define the minimum safe versions for different ARB effected devices
        min_versions = MIN_SAFE_BOOTLOADER_VERSIONS

        print("\n=================================================")
        print(f"Slot A Bootloader Version: {abl_a_version}")
        print(f"Slot B Bootloader Version: {abl_b_version}")

        # see if any of the devices are at risk of bricking due to Anti-Rollback Protection `ARB`
        if device.hardware in min_versions:
            min_safe_version = min_versions[device.hardware]

            # Check slot A
            if is_bootloader_version_older(abl_a_version, min_safe_version):
                print(f"\n☠️ WARNING: Slot A bootloader version {abl_a_version} is older than the minimum safe version {min_safe_version}")
                print(f"☠️ Your device may be at risk of bricking due to Anti-Rollback Protection (ARB)")
                puml(f"note right #yellow\nWARNING: Slot A bootloader version {abl_a_version} is older than\nthe minimum safe version {min_safe_version}\nYour device may be at risk of bricking due to ARB\nend note\n")
            else:
                print(f"✅ Slot A bootloader version {abl_a_version} is safe because it is newer than the minimum safe version {min_safe_version}")

            # Check slot B
            if is_bootloader_version_older(abl_b_version, min_safe_version):
                print(f"\n☠️ WARNING: Slot B bootloader version {abl_b_version} is older than the minimum safe version {min_safe_version}")
                print(f"☠️ Your device may be at risk of bricking due to Anti-Rollback Protection (ARB)")
                puml(f"note right #yellow\nWARNING: Slot B bootloader version {abl_b_version} is older than\nthe minimum safe version {min_safe_version}\nYour device may be at risk of bricking due to ARB\nend note\n")
            else:
                print(f"✅ Slot B bootloader version {abl_b_version} is safe because it is newer than the minimum safe version {min_safe_version}")
        else:
            print(f"\nℹ️ Info: Device hardware {device.hardware} is not currently in PixelFlasher's Anti-Rollback Protection (ARB) checks")
            print("Please report this to the author if you think it should be included.")

        print("=================================================\n")
        puml(f"note right\nABL_A Version: {abl_a_version}\nABL_B Version: {abl_b_version}\nend note\n")

    except IOError:
        traceback.print_exc()
    finally:
        if temp_dir:
            try:
                shutil.rmtree(temp_dir)
            except Exception as e:
                debug(f"❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: cleaning up temp directory: {str(e)}")


# ============================================================================
#                               Function extract_strings
# ============================================================================
def extract_strings(filename):
    with open(filename, "rb") as f:
        data = f.read()
    return re.findall(rb'[\x20-\x7E]{4,}', data)


# ============================================================================
#                               Function extract_kernel_info
# ============================================================================
def extract_kernel_info(boot_img_path):
    strings = [s.decode(errors="ignore") for s in extract_strings(boot_img_path)]
    version_regex = re.compile(r'^\d+\.\d+\.\d+[-\w]+')
    date_regex = re.compile(r'(?:#\d+ )?SMP PREEMPT .+\d{4}')

    # Step 1: Get the prefix portion, don't look into multiline strings
    prefix = None
    for i, line in enumerate(strings):
        if version_regex.match(line):
            prefix = line
            break

    # Step 2: Get the longest candidate by searching all lines
    version_regex2 = re.compile(r'\d+\.\d+\.\d+[-\w]+')
    version_candidates = []
    date_candidates = []

    for line in strings:
        vmatch = version_regex2.search(line)
        if vmatch:
            version_candidates.append(vmatch.group(0))
        dmatch = date_regex.search(line)
        if dmatch:
            date_candidates.append(dmatch.group(0))

    build_number = max(version_candidates, key=len) if version_candidates else None
    build_date = max(date_candidates, key=len) if date_candidates else None

    # Step 3: Filter out anything before the prefix in the longest candidate
    if prefix and build_number and prefix in build_number:
        idx = build_number.index(prefix)
        build_number = build_number[idx:]

    return build_number, build_date


# ============================================================================
#                          Function check_pixel_spl_compatibility
# ============================================================================
def check_pixel_spl_compatibility(firmware_model, boot_spl, device_build):
    # Check if device is a Pixel device and compare SPL values.
    # Returns: -1 if user aborts due to SPL mismatch, 0 if check passes or device is not Pixel
    is_pixel_device = False
    if firmware_model:
        try:
            android_devices_file = os.path.join(os.path.dirname(__file__), 'android_devices.json')
            with open(android_devices_file, 'r') as f:
                android_devices = json.load(f)
                # If firmware_model exists in android_devices.json, it's a Pixel device
                if firmware_model in android_devices:
                    is_pixel_device = True
        except Exception as e:
            debug(f"Error checking if device is Pixel in android_devices.json: {e}")

    if not is_pixel_device:
        return 0

    device_spl_value = None

    # Extract date from device.build (e.g., 'BP3A.251005.004.B1' -> '2025-10-05')
    if device_build:
        try:
            # Look for YYMMDD pattern in the build string (positions 3-8 typically)
            match = re.search(r'\.(\d{2})(\d{2})(\d{2})', device_build)
            if match:
                yy, mm, dd = match.groups()
                # Convert YY to full year (assuming 20YY for recent builds)
                yyyy = f"20{yy}"
                device_spl_value = f"{yyyy}-{mm}-{dd}"
                debug(f"Extracted device build SPL: {device_spl_value} from {device_build}")
        except Exception as e:
            debug(f"Error extracting date from device.build: {e}")

    # Compare SPL values and show warning if they don't match
    if boot_spl and device_spl_value and boot_spl != device_spl_value:
        title = _("SPL Mismatch Warning")
        message_en = f"WARNING: The selected image's SPL ({boot_spl})\n"
        message_en += f"does not match the device's build SPL ({device_spl_value}).\n\n"
        message_en += "The image might not be compatible.\n"
        message_en += "Proceed only if you are absolutely certain.\n\n"
        message_en += "Click OK to continue or CANCEL to abort.\n"

        message = _("WARNING: The selected image's SPL (%s)\n") % boot_spl
        message += _("does not match the device's build SPL (%s).\n\n") % device_spl_value
        message += _("The image might not be compatible.\n")
        message += _("Proceed only if you are absolutely certain.\n\n")
        message += _("Click OK to continue or CANCEL to abort.\n")

        print(f"\n*** Dialog ***\n{message_en}\n______________\n")
        puml(":SPL Mismatch WARNING;<<#orange>>\n", True)
        puml(f"note right\n{message_en}\nend note\n")

        dlg = wx.MessageDialog(None, message, title, wx.CANCEL | wx.OK | wx.ICON_EXCLAMATION)
        result = dlg.ShowModal()
        if result == wx.ID_OK:
            print("User pressed OK despite SPL mismatch.")
            puml(":User Pressed OK to continue despite SPL mismatch;\n")
            return 0
        else:
            print("User pressed CANCEL due to SPL mismatch.")
            puml(":User Pressed CANCEL due to SPL mismatch;<<#pink>>\n}\n")
            print("Aborting ...\n")
            return -1

    return 0


# ============================================================================
#                               remove_xml_comments
# ============================================================================
def remove_xml_comments(source: str, input_type: str = 'content', output_path: Optional[str] = None, encoding: str = 'utf-8') -> str | tuple[str, str] | None:
    """Remove XML comments and the blank lines left behind by the cleanup.

    For file input, a new file is created only when cleanup changes the content.
    The saved file is named with a .cleaned_up suffix before the original extension,
    in the same directory as the source file.

    Args:
        source: XML string content or a filesystem path.
        input_type: 'content' or 'file'.
        output_path: Optional file path to write cleaned XML when input_type is 'content'.
        encoding: Text encoding used when reading/writing files.

    Returns:
        The cleaned XML content when input_type is 'content'.
        For file input, a tuple of (original_or_cleaned_path, cleaned_path_or_empty_string).
    """
    if input_type not in ('content', 'file'):
        raise ValueError("input_type must be 'content' or 'file'")

    def _clean(xml_text: str) -> str:
        xml_text = re.sub(r'<!--.*?-->', '', xml_text, flags=re.DOTALL)
        xml_text = re.sub(r'\n\s*\n', '\n', xml_text)
        return xml_text.strip()

    if input_type == 'file':
        file_path = source
        with open(file_path, 'r', encoding=encoding, errors='replace') as fin:
            original = fin.read()
        cleaned = _clean(original)

        if cleaned == original.strip():
            return file_path, ''

        directory, filename = os.path.split(file_path)
        base_name, extension = os.path.splitext(filename)
        target_path = os.path.join(directory, f"{base_name}.cleaned_up{extension}")

        with open(target_path, 'w', encoding=encoding, newline='') as fout:
            fout.write(cleaned)

        print(f"File cleaned up: {target_path}")
        return target_path, target_path

    cleaned = _clean(source)
    if output_path:
        with open(output_path, 'w', encoding=encoding, newline='') as fout:
            fout.write(cleaned)
    return cleaned


# ============================================================================
#                               Function run_cmd
# ============================================================================
# Direct subprocess execution (shell=False) without spawning cmd.exe / /bin/sh
# and without touching wx GUI APIs, making it fast and thread-safe.
@overload
def run_cmd(argv, timeout=None, encoding: str = 'ISO-8859-1', input_data=None, binary: Literal[False] = False, quiet: bool = True) -> subprocess.CompletedProcess[str]: ...

@overload
def run_cmd(argv, timeout=None, encoding: str = 'ISO-8859-1', input_data=None, *, binary: Literal[True], quiet: bool = True) -> subprocess.CompletedProcess[bytes]: ...

@overload
def run_cmd(argv, timeout=None, encoding: str = 'ISO-8859-1', input_data=None, binary: bool = False, quiet: bool = True) -> subprocess.CompletedProcess[Any]: ...

def run_cmd(argv, timeout=None, encoding: str = 'ISO-8859-1', input_data=None, binary: bool = False, quiet: bool = True) -> subprocess.CompletedProcess[Any]:
    creationflags = getattr(subprocess, 'CREATE_NO_WINDOW', 0) if sys.platform == 'win32' else 0
    try:
        kwargs = {
            'args': argv,
            'shell': False,
            'stdout': subprocess.PIPE,
            'stderr': subprocess.PIPE,
            'env': get_env_variables(),
            'timeout': timeout,
            'creationflags': creationflags,
        }
        if input_data is not None:
            kwargs['input'] = input_data
        if not binary:
            kwargs['encoding'] = encoding
            kwargs['errors'] = 'replace'
        return subprocess.run(**kwargs)
    except subprocess.TimeoutExpired as e:
        if not quiet:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Command {argv} timed out after {timeout} seconds")
            puml(f":Command {argv} timed out;<<#red>>\n", True)
            puml(f"note right\n{e}\nend note\n")
        return subprocess.CompletedProcess(
            args=argv,
            returncode=-1,
            stdout=b'' if binary else '',
            stderr=b'' if binary else '',
        )
    except Exception as e:
        if not quiet:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while executing run_cmd {argv}")
            traceback.print_exc()
            puml(":Encountered an error;<<#red>>\n", True)
            puml(f"note right\n{e}\nend note\n")
        return subprocess.CompletedProcess(
            args=argv,
            returncode=-2,
            stdout=b'' if binary else '',
            stderr=str(e).encode('utf-8', errors='replace') if binary else str(e),
        )


# ============================================================================
#                               Function format_hma_oss_json
# ============================================================================
def format_hma_oss_json(raw_json: str, summarize_keys: tuple = (), sort_cache_lists: bool = False) -> str:
    """Parse and pretty-print an HMA-OSS JSON file for legible report output.

    Each element of non-empty arrays is placed on its own line (indent=2).
    Keys listed in summarize_keys that map to non-empty lists are replaced
    with a concise count summary string.
    """
    if not raw_json or not raw_json.strip():
        return ''
    try:
        data = json.loads(raw_json)
    except Exception:
        return raw_json.strip()

    if isinstance(data, dict):
        if sort_cache_lists and isinstance(data.get('cache'), dict):
            sorted_cache = {}
            for k, v in data['cache'].items():
                if isinstance(v, list) and all(isinstance(item, str) for item in v):
                    sorted_cache[k] = sorted(v, key=str.lower)
                else:
                    sorted_cache[k] = v
            data['cache'] = sorted_cache

        for key in summarize_keys:
            val = data.get(key)
            if isinstance(val, list) and len(val) > 0:
                data[key] = f"<{len(val)} packages omitted>"

    return json.dumps(data, indent=2, ensure_ascii=False)


# ============================================================================
#                               Function print_hma_oss_analysis
# ============================================================================
def print_hma_oss_analysis(device):
    """Inspect HMA-OSS module status and output formatted JSON files for PI Analysis Report."""
    res, _unused = device.check_file(HMA_OSS_MODULE_PATH, True, False)
    if res != 1:
        print(f"HMA-OSS module ({HMA_OSS_MODULE_PATH}) is not installed.")
        return

    is_removed, _unused = device.check_file(f"{HMA_OSS_MODULE_PATH}/remove", True, False)
    is_disabled, _unused = device.check_file(f"{HMA_OSS_MODULE_PATH}/disable", True, False)
    if is_removed == 1:
        module_status = "Marked for removal"
    elif is_disabled == 1:
        module_status = "Disabled"
    else:
        module_status = "Enabled"

    print(f"Module Path: {HMA_OSS_MODULE_PATH}")
    print(f"Module Status: {module_status}")

    raw_dirs = device.exec_cmd(f"ls -d {HMA_OSS_DATA_GLOB} 2>/dev/null", True)
    hma_dirs = sorted([
        line.strip().rstrip('/')
        for line in (raw_dirs or '').splitlines()
        if line.strip() and '*' not in line and line.strip().startswith('/data/misc/hide_my_applist_')
    ])

    if not hma_dirs:
        print(f"No HMA-OSS data directory found matching {HMA_OSS_DATA_GLOB}")
        return

    for idx, hma_dir in enumerate(hma_dirs):
        if idx > 0:
            print()
        print(f"Data Directory: {hma_dir}")

        # status.json
        print("\n==============================================================================")
        print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking HMA-OSS status.json ...")
        print("==============================================================================")
        res = device.file_content(f"{hma_dir}/status.json", True, False)
        if res != -1 and isinstance(res, str) and res.strip():
            try:
                status_data = json.loads(res)
                if isinstance(status_data, dict) and 'workMode' in status_data:
                    work_mode = status_data['workMode']
                    mode_label = HMA_OSS_WORK_MODES.get(work_mode, '❓ Unknown')
                    print(f"Work Mode: {work_mode} ({mode_label})")
            except Exception:
                pass
            formatted = format_hma_oss_json(res)
            print(f"--------------------\n{formatted}\n--------------------")
        else:
            print("status.json not found.")

        # preset_cache*.json (version suffix may change, e.g. preset_cache_v2.json)
        raw_presets = device.exec_cmd(f"ls -1 {hma_dir}/preset_cache*.json 2>/dev/null", True)
        preset_files = sorted([
            line.strip() if line.strip().startswith('/') else f"{hma_dir}/{line.strip()}"
            for line in (raw_presets or '').splitlines()
            if line.strip() and '*' not in line and line.strip().endswith('.json')
        ])
        if not preset_files:
            print("\n==============================================================================")
            print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking HMA-OSS preset_cache*.json ...")
            print("==============================================================================")
            print("preset_cache*.json not found.")
        else:
            for preset_path in preset_files:
                preset_name = preset_path.rsplit('/', 1)[-1]
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking HMA-OSS {preset_name} ...")
                print("==============================================================================")
                res = device.file_content(preset_path, True, False)
                if res != -1 and isinstance(res, str) and res.strip():
                    formatted = format_hma_oss_json(
                        res,
                        summarize_keys=('riskyPackageCache', 'allAppsList'),
                        sort_cache_lists=True,
                    )
                    print(f"--------------------\n{formatted}\n--------------------")
                else:
                    print(f"{preset_name} not found or empty.")

        # config.json
        print("\n==============================================================================")
        print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking HMA-OSS config.json ...")
        print("==============================================================================")
        res = device.file_content(f"{hma_dir}/config.json", True, False)
        if res != -1 and isinstance(res, str) and res.strip():
            formatted = format_hma_oss_json(res)
            print(f"--------------------\n{formatted}\n--------------------")
        else:
            print("config.json not found.")

        # log/runtime.log (last 50 lines if more than 50 lines)
        print("\n==============================================================================")
        print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking HMA-OSS log/runtime.log ...")
        print("==============================================================================")
        res = device.file_content(f"{hma_dir}/log/runtime.log", True, False)
        if res != -1 and isinstance(res, str) and res.strip():
            lines = res.splitlines()
            if len(lines) > 50:
                print(f"(Showing last 50 of {len(lines)} lines)")
                log_output = '\n'.join(lines[-50:])
            else:
                log_output = '\n'.join(lines)
            print(f"--------------------\n{log_output}\n--------------------")
        else:
            print("log/runtime.log not found.")


# ============================================================================
#                          Function ensure_device_unlocked
# ============================================================================
def ensure_device_unlocked(device, parent=None, action_name=''):
    """Verify an ADB device has completed its first unlock after reboot (AFU).

    If the device is in Before First Unlock (BFU / Direct Boot) state, encrypted
    user data (/storage/emulated/0, /data/user/0) and user apps are inaccessible.
    Displays a Retry / Cancel dialog asking the user to unlock their screen so
    they can unlock and immediately continue.

    Subsequent screen locks after AFU remain unlocked (RUNNING_UNLOCKED /
    sys.user.0.ce_available=true) and pass through without prompting.

    Returns:
        bool: True if unlocked (or non-ADB / indeterminate), False if user cancelled.
    """
    if device is None or getattr(device, 'true_mode', None) != 'adb' or not hasattr(device, 'check_user_unlocked'):
        return True

    was_bfu_before = bool(getattr(device, '_was_bfu', False) or (getattr(device, '_user_unlocked', None) is False))

    while True:
        unlocked = device.check_user_unlocked(refresh=True)
        if unlocked is not False:
            if unlocked is True and was_bfu_before:
                print(f"\n✅ {datetime.now():%Y-%m-%d %H:%M:%S} Device {device.id} is now unlocked (AFU). Refreshing device state ...")
                puml(":Device unlocked (AFU);<<#lightgreen>>\n", True)
                with contextlib.suppress(Exception):
                    device.collect_selection_bundle(refresh_volatile=True)
            return True

        was_bfu_before = True
        state_str = getattr(device, 'user_state', '') or 'RUNNING_LOCKED'
        if action_name:
            print(f"\n⚠️ {datetime.now():%Y-%m-%d %H:%M:%S} WARNING: Device {device.id} is locked (Before First Unlock / {state_str}).")
            print(f"Cannot proceed with {action_name} until the phone screen is unlocked at least once after reboot.")
        else:
            print(f"\n⚠️ {datetime.now():%Y-%m-%d %H:%M:%S} WARNING: Device {device.id} is locked (Before First Unlock / {state_str}).")
            print("User data and apps are inaccessible until the phone screen is unlocked at least once after reboot.")
        puml(f":Device Locked (Before First Unlock / {state_str});<<#orange>>\n", True)

        title = _("Device Locked (Before First Unlock)")
        button_texts = [_("Retry"), _("Cancel")]
        if action_name:
            message = _(
                "**Device %s has not been unlocked after reboot.**<br/>\n\n"
                "Encrypted user data and apps are inaccessible until you unlock the screen at least once after a reboot (Before First Unlock).<br/>\n\n"
                "**Action paused:** %s<br/>\n\n"
                "Please unlock your phone screen, wait a moment for the home screen to load, and then click **Retry** to continue — or click **Cancel** to abort."
            ) % (device.id, action_name)
        else:
            message = _(
                "**Device %s has not been unlocked after reboot.**<br/>\n\n"
                "Encrypted user data and apps are inaccessible until you unlock the screen at least once after a reboot (Before First Unlock).<br/>\n\n"
                "Please unlock your phone screen, wait a moment for the home screen to load, and then click **Retry** to continue — or click **Cancel** to abort."
            ) % device.id

        # Pause parent busy spinner while waiting for the user to unlock their device
        spin_fn = getattr(parent, '_on_spin', None)
        parent_had_spin = False
        if callable(spin_fn) and is_operation_busy():
            parent_had_spin = True
            with contextlib.suppress(Exception):
                spin_fn('stop')

        result = 0
        try:
            from message_box_ex import MessageBoxEx
            dlg = MessageBoxEx(
                parent=parent,
                title=title,
                message=message,
                button_texts=button_texts,
                default_button=1,
                disable_buttons=None,
                is_md=True,
                size=(640, 340),
                checkbox_labels=None,
                checkbox_initial_values=None,
                disable_checkboxes=None,
                vertical_checkboxes=False,
                checkbox_labels2=None,
                checkbox_initial_values2=None,
                disable_checkboxes2=None,
                radio_labels=None,
                radio_initial_value=None,
                disable_radios=None,
                vertical_radios=False,
                geometry_key="msg_device_bfu_locked",
            )
            result = dlg.ShowModal()
            dlg.Destroy()
        finally:
            if parent_had_spin and result == 1 and callable(spin_fn):
                with contextlib.suppress(Exception):
                    spin_fn('start')

        if result == 1:
            print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Retry. Re-checking device unlock status ...")
            puml(":User Pressed Retry;\n")
            continue

        print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Cancel.")
        puml(":User Pressed Cancel;<<#pink>>\n")
        print("Aborting ...\n")
        return False


# ============================================================================
#                   Function _terminate_process_tree
# ============================================================================
def _terminate_process_tree(proc):
    """Best-effort termination of a subprocess and any child processes."""
    if proc is None:
        return
    try:
        parent = psutil.Process(proc.pid)
        children = parent.children(recursive=True)
        for child in children:
            with contextlib.suppress(Exception):
                child.terminate()
        with contextlib.suppress(Exception):
            parent.terminate()
        _, alive = psutil.wait_procs(children + [parent], timeout=2)
        for p in alive:
            with contextlib.suppress(Exception):
                p.kill()
    except Exception:
        with contextlib.suppress(Exception):
            proc.terminate()
        with contextlib.suppress(Exception):
            proc.kill()


# ============================================================================
#                               Function run_shell
# ============================================================================
# We use this when we want to capture the returncode and also selectively
# output what we want to console. Nothing is sent to console, both stdout and
# stderr are only available when the call is completed.
def run_shell(cmd, timeout=None, encoding='ISO-8859-1'):
    process = None
    try:
        flush_output()
        process = subprocess.Popen(cmd, shell=True, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding=encoding, errors="replace", env=get_env_variables())
        # Wait for the process to complete or timeout
        stdout, stderr = process.communicate(timeout=timeout)
        # Return the response
        return subprocess.CompletedProcess(args=cmd, returncode=process.returncode, stdout=stdout, stderr=stderr)

    except subprocess.TimeoutExpired as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Command {cmd} timed out after {timeout} seconds")
        puml(":Command {cmd} timed out;<<#red>>\n", True)
        puml(f"note right\n{e}\nend note\n")
        _terminate_process_tree(process)
        return subprocess.CompletedProcess(args=cmd, returncode=-1, stdout='', stderr='')

    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while executing run_shell {cmd}")
        traceback.print_exc()
        puml(":Encountered an error;<<#red>>\n", True)
        puml(f"note right\n{e}\nend note\n")
        raise e
        # return subprocess.CompletedProcess(args=cmd, returncode=-2, stdout='', stderr='')


# ============================================================================
#                               Function run_shell2
# ============================================================================
# This one pipes the stdout and stderr to Console text widget in realtime,
def run_shell2(cmd, timeout=None, detached=False, directory=None, encoding='utf-8', chcp=None, extra_env=None, on_line=None):
    proc = None
    try:
        flush_output()

        env = get_env_variables().copy()
        env["PYTHONIOENCODING"] = encoding
        if extra_env:
            env.update(extra_env)
        if chcp is not None:
            code_page = str(int(chcp))
            env["CHCP"] = code_page
            if sys.platform == "win32":
                cmd = f"chcp {code_page} >nul && {cmd}"

        popen_kwargs = {
            "shell": True,
            "stdin": subprocess.DEVNULL,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.STDOUT,
            "encoding": encoding,
            "errors": "replace",
            "start_new_session": detached,
            "env": env,
        }
        if directory is not None:
            popen_kwargs["cwd"] = directory

        proc = subprocess.Popen(f"{cmd}", **popen_kwargs)

        line_queue: queue.Queue[str | None] = queue.Queue()

        def _read_stdout():
            try:
                if proc.stdout is not None:
                    for raw_line in iter(proc.stdout.readline, ''):
                        line_queue.put(raw_line)
            finally:
                line_queue.put(None)

        reader_thread = threading.Thread(target=_read_stdout, daemon=True)
        reader_thread.start()

        start_time = time.monotonic()
        output_lines: list[str] = []
        can_yield = _is_main_thread() and wx.App.Get() is not None

        def _timed_out() -> bool:
            return timeout is not None and (time.monotonic() - start_time) > timeout

        def _handle_timeout():
            _terminate_process_tree(proc)
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Command {cmd} timed out after {timeout} seconds")
            puml(":Command timed out;<<#red>>\n", True)
            puml(f"note right\nCommand {cmd} timed out after {timeout} seconds\nend note\n")
            reader_thread.join(timeout=1.0)
            return subprocess.CompletedProcess(args=cmd, returncode=-1, stdout=''.join(output_lines), stderr='')

        print()
        while True:
            try:
                line = line_queue.get(timeout=0.05)
            except queue.Empty:
                if can_yield:
                    wx.YieldIfNeeded()
                if _timed_out():
                    return _handle_timeout()
                continue

            if line is None:
                break

            output_lines.append(line)
            stripped = line.strip()
            if stripped != "":
                print(stripped)
                if callable(on_line):
                    with contextlib.suppress(Exception):
                        on_line(stripped)
            if can_yield:
                wx.YieldIfNeeded()
            if _timed_out():
                return _handle_timeout()

        while proc.poll() is None:
            if can_yield:
                wx.YieldIfNeeded()
            if _timed_out():
                return _handle_timeout()
            time.sleep(0.05)

        reader_thread.join(timeout=1.0)
        if proc.stdout is not None:
            with contextlib.suppress(Exception):
                proc.stdout.close()
        return subprocess.CompletedProcess(args=cmd, returncode=proc.returncode, stdout=''.join(output_lines), stderr='')
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while executing run_shell2 {cmd}")
        traceback.print_exc()
        puml(":Encountered an error;<<#red>>\n", True)
        puml(f"note right\n{e}\nend note\n")
        raise e
        # return subprocess.CompletedProcess(args=cmd, returncode=-2, stdout='', stderr='')


# ============================================================================
#                               Function run_shell3
# ============================================================================
# This one pipes the stdout and stderr to Console text widget in realtime,
def run_shell3(cmd, timeout=None, detached=False, directory=None, encoding='ISO-8859-1', creationflags=0, env=None):
    try:
        flush_output()
        proc_args = {
            "args": f"{cmd}",
            "shell": True,
            "stdin": subprocess.PIPE,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.STDOUT,
            "encoding": encoding,
            "errors": "replace",
            "start_new_session": detached,
        }
        proc_args["env"] = env if env is not None else get_env_variables()
        if creationflags is not None:
            proc_args["creationflags"] = creationflags
        if directory is not None:
            proc_args["cwd"] = directory

        proc = subprocess.Popen(**proc_args)

        def read_output():
            print()
            start_time = time.time()
            output = []
            while True:
                if proc.stdout is None:
                    break
                line = proc.stdout.readline()
                wx.YieldIfNeeded()
                if line.strip() != "":
                    print(line.strip())
                    output.append(line.strip())
                if not line:
                    break
                if timeout is not None and time.time() - start_time > timeout:
                    proc.terminate()
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Command {cmd} timed out after {timeout} seconds")
                    puml(":Command timed out;<<#red>>\n", True)
                    puml(f"note right\nCommand {cmd} timed out after {timeout} seconds\nend note\n")
                    return subprocess.CompletedProcess(args=cmd, returncode=-1, stdout='\n'.join(output), stderr='')

        threading.Thread(target=read_output, daemon=True).start()
        if not detached:
            proc.wait()
        return proc

    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while executing run_shell3 {cmd}")
        traceback.print_exc()
        puml(":Encountered an error;<<#red>>\n", True)
        puml(f"note right\n{e}\nend note\n")
        raise e
        # return subprocess.CompletedProcess(args=cmd, returncode=-2, stdout='', stderr='')

