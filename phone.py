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

import contextlib
import re
import sys
import os
import shlex
import socket
import subprocess
import tempfile
import threading
import time
import traceback
import sqlite3
import json
from datetime import datetime
from urllib.parse import urlparse
from packaging.version import parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Iterable

from constants import *
from runtime import *
from i18n import _


# ============================================================================
#                               Class Package
# ============================================================================
class Package():
    def __init__(self, value):
        self.value = value
        self.type = ''
        self.installed = False
        self.enabled = False
        self.user0 = False
        self.magisk_denylist = False
        self.details = ''
        self.path = ''
        self.path2 = ''
        self.label = ''
        self.icon = ''
        self.uid = ''


# ============================================================================
#                               Class Backup
# ============================================================================
class Backup():
    def __init__(self, value):
        self.value = value # sha1
        self.date = ''
        self.firmware = ''


# ============================================================================
#                               Class Vbmeta
# ============================================================================
class Vbmeta():
    def __init__(self):
        self.clear()

    def clear(self):
        self.type = '' # one of ["a_only", "ab", "none"]
        self.verity_a: bool | None = None
        self.verity_b: bool | None = None
        self.verification_a: bool | None = None
        self.verification_b: bool | None = None


# ============================================================================
#                               Class BootloaderMetadata
# ============================================================================
class BootloaderMetadata:
    def __init__(self):
        self.avb_props = {}
        self.avb_verifications = {}
        self.partition_sha1 = {}
        self.partition_db_matches = {}
        self.bootloader_image_ar = {}
        self.bootloader_versions = {}
        self.slot_comparison: dict[str, str | None] = {
            'boot': None,
            'init_boot': None,
            'vendor_boot': None,
            'vendor_kernel_boot': None,
            'bootloader_version': None,
            'sec_ar': None,
            'nonsec_ar': None,
        }

    @staticmethod
    def _compare_slots(slot_a, slot_b) -> str | None:
        if not slot_a or not slot_b:
            return None
        return 'Match' if slot_a == slot_b else 'Different'

    def _partition_slot_signature(self, slot_partition: str):
        props = self.avb_props.get(slot_partition)
        sha1 = self.partition_sha1.get(slot_partition)
        verif = self.avb_verifications.get(slot_partition)
        if not props and not sha1 and not verif:
            return None
        if sha1:
            return (props or {}, sha1)
        return (props or {}, verif)

    def get_slot_stock_state(self, slot_partition: str) -> str | None:
        verif = (self.avb_verifications.get(slot_partition) or '').strip().lower()
        db_match = self.partition_db_matches.get(slot_partition) or {}
        if 'digest mismatch' in verif:
            return 'Patched'
        if 'target verified' in verif:
            if db_match.get('is_patched') or db_match.get('patch_method') == 'downgrade':
                return 'Patched'
            return 'Stock'
        if db_match:
            return 'Patched' if db_match.get('is_patched') else 'Stock'
        return None

    def _format_slot_state(self, slot_partition: str, state: str | None) -> str | None:
        if not state:
            return None
        if state == 'Patched':
            sha1 = (self.partition_sha1.get(slot_partition) or '').strip()
            if sha1:
                return f'Patched ({sha1[:8]})'
        return state

    def _compare_avb_partition_slots(self, partition: str) -> str | None:
        slot_a_name = f'{partition}_a'
        slot_b_name = f'{partition}_b'
        sig_a = self._partition_slot_signature(slot_a_name)
        sig_b = self._partition_slot_signature(slot_b_name)
        if not sig_a or not sig_b:
            return None
        state_a = self.get_slot_stock_state(slot_a_name)
        state_b = self.get_slot_stock_state(slot_b_name)
        label_a = self._format_slot_state(slot_a_name, state_a)
        label_b = self._format_slot_state(slot_b_name, state_b)
        if sig_a == sig_b:
            if label_a:
                return f'Match - {label_a}'
            return 'Match'
        if label_a and label_b:
            return f'Different - A {label_a}, B {label_b}'
        return 'Different'

    def update_slot_comparison(self):
        self.slot_comparison.update({
            partition: self._compare_avb_partition_slots(partition)
            for partition in ('boot', 'init_boot', 'vendor_boot', 'vendor_kernel_boot')
        })
        self.slot_comparison['bootloader_version'] = self._compare_slots(
            self.bootloader_versions.get('abl_a'),
            self.bootloader_versions.get('abl_b'),
        )
        self.slot_comparison['nonsec_ar'] = self._compare_slots(
            self.bootloader_image_ar.get('abl_a', {}).get('nonsec_ar'),
            self.bootloader_image_ar.get('abl_b', {}).get('nonsec_ar'),
        )

        for stem in ('gsa_bl1', 'bl1'):
            sec_ar_a = self.bootloader_image_ar.get(f'{stem}_a', {}).get('sec_ar')
            sec_ar_b = self.bootloader_image_ar.get(f'{stem}_b', {}).get('sec_ar')
            if sec_ar_a is not None and sec_ar_b is not None:
                self.slot_comparison['sec_ar'] = self._compare_slots(sec_ar_a, sec_ar_b)
                break

    def _infer_source_sha1(self, partition: str) -> str:
        db_match = self.partition_db_matches.get(partition) or {}
        if db_match.get('patch_source_sha1'):
            return str(db_match['patch_source_sha1'])
        # If the sibling slot has identical AVB properties and is verified stock, its SHA1 is the stock source SHA1
        if partition.endswith('_a'):
            sibling = f'{partition[:-2]}_b'
        elif partition.endswith('_b'):
            sibling = f'{partition[:-2]}_a'
        else:
            sibling = ''
        if (
            sibling
            and self.avb_props.get(partition)
            and self.avb_props.get(partition) == self.avb_props.get(sibling)
            and self.get_slot_stock_state(sibling) == 'Stock'
            and self.partition_sha1.get(sibling)
        ):
            return self.partition_sha1[sibling]
        return ''

    def get_partition_status_summary(self, partition: str) -> str:
        verif = (self.avb_verifications.get(partition) or '').strip()
        sha1 = (self.partition_sha1.get(partition) or '').strip()
        db_match = self.partition_db_matches.get(partition) or {}

        verif_low = verif.lower()
        is_patched = False
        if 'target verified' in verif_low:
            if db_match.get('is_patched') or db_match.get('patch_method') == 'downgrade':
                base_status = 'Patched (AVB re-signed)'
                is_patched = True
            else:
                base_status = 'Stock (AVB verified)'
        elif 'digest mismatch' in verif_low:
            base_status = 'Patched (AVB digest mismatch)'
            is_patched = True
        elif db_match:
            is_patched = bool(db_match.get('is_patched'))
            base_status = 'Patched' if is_patched else 'Stock'
        elif verif:
            base_status = f'Unknown ({verif})'
        else:
            base_status = ''

        source_sha1 = self._infer_source_sha1(partition) if is_patched else ''

        details = []
        if db_match:
            if db_match.get('is_patched'):
                method = db_match.get('patch_method') or 'Root'
                version = db_match.get('magisk_version') or ''
                method_label = f"{method} {version}".strip()
                details.append(f"DB: Patched with {method_label}")
                if db_match.get('file_name'):
                    details.append(f"file={db_match['file_name']}")
            else:
                if db_match.get('match_type') == 'patch_source_sha1':
                    details.append("DB: Stock (patch source)")
                else:
                    details.append("DB: Stock")
                if db_match.get('file_name'):
                    details.append(f"file={db_match['file_name']}")
            pkg_sigs = db_match.get('package_sigs') or []
            if pkg_sigs:
                details.append(f"package={', '.join(pkg_sigs)}")
        if source_sha1:
            details.append(f"source_sha1={source_sha1[:8]}")
        if sha1:
            details.append(f"sha1={sha1[:8]}")

        if base_status and details:
            return f"{base_status} [{', '.join(details)}]"
        if base_status:
            return base_status
        if details:
            return ', '.join(details)
        return ''


# ============================================================================
#                               Class Magisk
# ============================================================================
class Magisk():
    def __init__(self, dirname):
        self.dirname = dirname
        self.id: str = ''
        self.name: str = ''
        self.version: str = ''
        self.versionCode: str = ''
        self.author: str = ''
        self.description: str = ''
        self.updateJson: str = ''
        self.updateDetails: Any = {}
        self.updateAvailable: bool = False
        self.updateIssue: bool = False
        self.state: str = ''
        self.hasAction: bool = False


# ============================================================================
#                               Class DeviceProps
# ============================================================================
class DeviceProps:
    def __init__(self):
        self.property = {}

    def get(self, key):
        return self.property.get(key, "Property not found")

    def upsert(self, key, value):
        self.property[key] = value


# ============================================================================
#                               Class RootingAppInfo
# ============================================================================
class RootingAppInfo(dict):
    def __getattr__(self, name):
        if name in self:
            return self[name]
        raise AttributeError(name)

    def __setattr__(self, name, value):
        self[name] = value


# ============================================================================
#                               Class RootingAppsInfo
# ============================================================================
class RootingAppsInfo(dict):
    def __getattr__(self, name):
        if name in self:
            return self[name]
        raise AttributeError(name)

    def __setattr__(self, name, value):
        self[name] = value


# ============================================================================
#                            Class DeviceMonitor
# ============================================================================
class DeviceMonitor:
    """Background cross-platform monitor for attached ADB & Fastboot devices.

    Uses Approach 1 (Hybrid):
    - Event-driven ADB server `host:track-devices-l` TCP stream (0% CPU idle,
      no subprocess spawns, respects `adb kill-server` without respawning adbd).
    - Lightweight idle-only `fastboot devices -l` polling every `fastboot_interval`s.
    - Completely paused while `is_operation_busy()` is True so flashing, patching,
      and reboot operations are never interrupted or raced.
    """

    def __init__(self, on_change=None, fastboot_interval: float = 3.0):
        self.on_change = on_change
        self.fastboot_interval = max(1.0, float(fastboot_interval))
        self._stop_event = threading.Event()
        self._reconcile_lock = threading.Lock()
        self._sock_lock = threading.Lock()
        self._active_sock = None
        self._adb_thread: threading.Thread | None = None
        self._fb_thread: threading.Thread | None = None
        self._running = False
        self._last_adb_entries: list[dict] = []
        self._last_fb_entries: list[dict] = []
        self._pending_adb_entries: list[dict] | None = None

    @property
    def is_running(self) -> bool:
        return self._running and not self._stop_event.is_set()

    @staticmethod
    def _get_adb_server_port() -> int:
        env = get_env_variables() or os.environ
        raw = env.get('ANDROID_ADB_SERVER_PORT') or os.environ.get('ANDROID_ADB_SERVER_PORT') or '5037'
        try:
            port = int(str(raw).strip())
            return port if 1 <= port <= 65535 else 5037
        except Exception:
            return 5037

    def start(self) -> None:
        if self.is_running:
            return
        self._stop_event.clear()
        self._running = True
        self.sync_baseline_from_phones()
        register_busy_state_listener(self._on_busy_state_changed)

        self._adb_thread = threading.Thread(
            target=self._adb_track_loop,
            name="pf-adb-monitor",
            daemon=True,
        )
        self._fb_thread = threading.Thread(
            target=self._fastboot_poll_loop,
            name="pf-fastboot-monitor",
            daemon=True,
        )
        self._adb_thread.start()
        self._fb_thread.start()
        debug("DeviceMonitor started (ADB track-devices-l + idle fastboot poll)")

    def stop(self) -> None:
        if not self._running and self._stop_event.is_set():
            return
        self._running = False
        self._stop_event.set()
        unregister_busy_state_listener(self._on_busy_state_changed)
        self._close_active_socket()
        for t in (self._adb_thread, self._fb_thread):
            if t is not None and t.is_alive() and t is not threading.current_thread():
                with contextlib.suppress(Exception):
                    t.join(timeout=1.5)
        self._adb_thread = None
        self._fb_thread = None
        debug("DeviceMonitor stopped")

    def _close_active_socket(self) -> None:
        with self._sock_lock:
            sock = self._active_sock
            self._active_sock = None
        if sock is not None:
            with contextlib.suppress(Exception):
                sock.shutdown(socket.SHUT_RDWR)
            with contextlib.suppress(Exception):
                sock.close()

    def pause_for_adb_kill(self) -> None:
        """Close the active ADB tracking socket cleanly before `adb kill-server`."""
        self._close_active_socket()
        with self._reconcile_lock:
            self._last_adb_entries = []
            self._pending_adb_entries = None

    def sync_baseline_from_phones(self) -> None:
        """Align cached snapshots with current `get_phones()` state."""
        with self._reconcile_lock:
            phones = list(get_phones() or [])
            self._last_adb_entries = [
                {
                    'id': p.id,
                    'state': 'device' if p.true_mode == 'adb' else p.true_mode,
                    'true_mode': None if p.true_mode == 'adb' else p.true_mode,
                    'product': getattr(p, '_adb_product', '') or '',
                    'model': getattr(p, '_adb_model', '') or '',
                    'device': getattr(p, '_adb_device', '') or '',
                    'transport_id': getattr(p, 'transport_id', '') or '',
                }
                for p in phones if p and p.mode == 'adb'
            ]
            self._last_fb_entries = [
                {
                    'id': p.id,
                    'transport_id': getattr(p, 'transport_id', '') or '',
                }
                for p in phones if p and p.mode == 'f.b'
            ]

    def _on_busy_state_changed(self, busy: bool) -> None:
        if busy or not self.is_running:
            return
        # An operation just completed: sync baseline first, then reconcile any pending ADB frame
        pending = None
        with self._reconcile_lock:
            pending = self._pending_adb_entries
            self._pending_adb_entries = None
        self.sync_baseline_from_phones()
        if pending is not None and not is_operation_busy():
            threading.Thread(
                target=self._drain_pending_adb,
                args=(pending,),
                name="pf-monitor-drain",
                daemon=True,
            ).start()

    def _drain_pending_adb(self, entries: list[dict]) -> None:
        # Short settle delay so foreground UI refresh finishes before applying deferred events
        if self._stop_event.wait(0.35):
            return
        if not is_operation_busy():
            self.reconcile_source('adb', entries)

    def _recv_exact(self, sock: socket.socket, n: int) -> bytes | None:
        return _recv_exact_with_stop(sock, n, self._stop_event)

    def _open_adb_track_socket(self) -> socket.socket | None:
        port = self._get_adb_server_port()
        for cmd in ('host:track-devices-l', 'host:track-devices'):
            if self._stop_event.is_set():
                return None
            sock = None
            try:
                sock = socket.create_connection(('127.0.0.1', port), timeout=2.0)
                sock.settimeout(1.0)
                wire = f"{len(cmd):04x}{cmd}".encode('ascii')
                sock.sendall(wire)
                status = self._recv_exact(sock, 4)
                if status == b'OKAY':
                    with self._sock_lock:
                        self._active_sock = sock
                    return sock
                sock.close()
            except OSError:
                if sock is not None:
                    with contextlib.suppress(Exception):
                        sock.close()
                return None
        return None

    def _adb_track_loop(self) -> None:
        while not self._stop_event.is_set():
            if not get_adb() or not get_sdk_state():
                self._stop_event.wait(2.0)
                continue
            sock = self._open_adb_track_socket()
            if sock is None:
                # ADB server not running (or was killed) — wait quietly without spawning adb
                self._stop_event.wait(3.0)
                continue
            try:
                while not self._stop_event.is_set():
                    len_hdr = self._recv_exact(sock, 4)
                    if len_hdr is None:
                        break
                    try:
                        payload_len = int(len_hdr.decode('ascii'), 16)
                    except ValueError:
                        break
                    payload_bytes = b''
                    if payload_len > 0:
                        data = self._recv_exact(sock, payload_len)
                        if data is None:
                            break
                        payload_bytes = data
                    payload = payload_bytes.decode('utf-8', errors='replace')
                    entries, _unknown = parse_adb_devices_l_output(payload)
                    if is_operation_busy():
                        with self._reconcile_lock:
                            self._pending_adb_entries = entries
                        continue
                    self.reconcile_source('adb', entries)
            except Exception as e:
                debug(f"DeviceMonitor ADB track loop error: {e}")
            finally:
                self._close_active_socket()
            # Brief backoff before reconnecting if server restarted
            self._stop_event.wait(2.0)

    def _fastboot_poll_loop(self) -> None:
        while not self._stop_event.wait(self.fastboot_interval):
            if self._stop_event.is_set():
                break
            if is_operation_busy() or not get_sdk_state():
                continue
            fastboot_path = get_fastboot()
            if not fastboot_path:
                continue
            try:
                res = run_cmd([fastboot_path, 'devices', '-l'], timeout=8, encoding='utf-8', quiet=True)
                if self._stop_event.is_set() or is_operation_busy():
                    continue
                if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                    fb_entries, _has_perm_err = parse_fastboot_devices_l_output(res.stdout or '')
                    self.reconcile_source('f.b', fb_entries)
            except Exception as e:
                debug(f"DeviceMonitor fastboot poll error: {e}")

    def reconcile_source(self, source_mode: str, entries: list[dict]):
        """Diff incoming `entries` for `source_mode` ('adb' or 'f.b') against current phones.

        Initializes newly detected / mode-changed devices with `light_init()`, updates
        global `phones` / `device_list` / `devices.json`, and fires `self.on_change`.
        Returns `(added, removed, mode_changed)` or `None` if no changes occurred.
        """
        if is_operation_busy():
            return None

        with self._reconcile_lock:
            if is_operation_busy():
                return None

            if source_mode == 'adb':
                self._last_adb_entries = list(entries)
            else:
                self._last_fb_entries = list(entries)

            known_devices = load_devices_json() or {}
            phones = list(get_phones() or [])
            phones_by_id = {p.id: p for p in phones if p and getattr(p, 'id', None)}

            incoming_by_id: dict[str, dict] = {}
            for entry in entries:
                d_id = entry.get('id')
                if d_id:
                    incoming_by_id[d_id] = entry

            to_add: list[tuple[str, str, str | None, dict]] = []
            to_mode_change: list[tuple['Device', str, str | None, dict]] = []
            to_remove: list['Device'] = []

            for d_id, entry in incoming_by_id.items():
                if not is_device_enabled(d_id, devices=known_devices):
                    continue
                if source_mode == 'adb':
                    new_mode = 'adb'
                    new_true_mode = entry.get('true_mode') or 'adb'
                else:
                    new_mode = 'f.b'
                    new_true_mode = 'f.b'

                existing = phones_by_id.get(d_id)
                if existing is None:
                    to_add.append((d_id, new_mode, new_true_mode, entry))
                elif existing.mode != new_mode or existing.true_mode != new_true_mode:
                    to_mode_change.append((existing, new_mode, new_true_mode, entry))

            for dev in phones:
                if dev and dev.mode == source_mode and dev.id not in incoming_by_id:
                    to_remove.append(dev)

            if not to_add and not to_mode_change and not to_remove:
                return None

            # Initialize added / mode-changed devices using lightweight Option 1B probe
            added_devices: list['Device'] = []
            mode_changed_devices: list[tuple[str, 'Device']] = []

            for d_id, new_mode, new_true_mode, entry in to_add:
                if self._stop_event.is_set() or is_operation_busy():
                    return None
                dev = self._build_and_light_init(d_id, new_mode, new_true_mode, entry, get_device_entry(d_id, devices=known_devices))
                added_devices.append(dev)

            for old_dev, new_mode, new_true_mode, entry in to_mode_change:
                if self._stop_event.is_set() or is_operation_busy():
                    return None
                old_true_mode = old_dev.true_mode
                new_dev = self._build_and_light_init(old_dev.id, new_mode, new_true_mode, entry, get_device_entry(old_dev.id, devices=known_devices))
                mode_changed_devices.append((old_true_mode, new_dev))

            # Re-check busy state right before committing global state
            if self._stop_event.is_set() or is_operation_busy():
                return None

            removed_ids = {d.id for d in to_remove}
            replaced_by_id = {new_dev.id: new_dev for _, new_dev in mode_changed_devices}

            new_phones: list['Device'] = []
            for dev in phones:
                if not dev:
                    continue
                if dev.id in removed_ids:
                    continue
                if dev.id in replaced_by_id:
                    new_phones.append(replaced_by_id[dev.id])
                else:
                    new_phones.append(dev)
            existing_new_ids = {d.id for d in new_phones}
            for dev in added_devices:
                if dev.id not in existing_new_ids:
                    new_phones.append(dev)

            new_device_list = [
                d.get_device_details(known_device_data=get_device_entry(d.id, devices=known_devices) or {})
                for d in new_phones
            ]
            set_phones(new_phones)
            set_device_list(new_device_list)

            # Sync devices.json once with all currently connected devices (enabled + disabled)
            detected_map: dict[str, dict] = {}
            for entry in self._last_adb_entries:
                d_id = entry.get('id')
                if not d_id:
                    continue
                adb_model_clean = (entry.get('model') or '').replace('_', ' ')
                adb_hw = entry.get('device') or entry.get('product') or ''
                detected_map[d_id] = {
                    'hardware': adb_hw,
                    'model': adb_model_clean,
                    'device_name': format_device_model_display(adb_model_clean, adb_hw) or adb_hw,
                }
            for entry in self._last_fb_entries:
                d_id = entry.get('id')
                if d_id:
                    detected_map.setdefault(d_id, {'hardware': '', 'model': '', 'device_name': ''})
            for dev in new_phones:
                hw = getattr(dev, 'hardware', '') or ''
                model = getattr(dev, 'model', '') or ''
                disp = getattr(dev, 'display_model', '') or hw
                detected_map[dev.id] = {
                    'hardware': hw,
                    'model': model,
                    'device_name': disp,
                }
            sync_scanned_devices(detected_map)

        if callable(self.on_change):
            try:
                self.on_change(added_devices, to_remove, mode_changed_devices)
            except Exception:
                traceback.print_exc()

        return added_devices, to_remove, mode_changed_devices

    @staticmethod
    def _build_and_light_init(d_id: str, mode: str, true_mode: str | None, entry: dict, known_data: dict | None) -> 'Device':
        if mode == 'adb':
            dev = Device(
                d_id,
                'adb',
                None if true_mode == 'adb' else true_mode,
                product=entry.get('product', ''),
                model=entry.get('model', ''),
                device_codename=entry.get('device', ''),
                transport_id=entry.get('transport_id', ''),
            )
        else:
            dev = Device(
                d_id,
                'f.b',
                transport_id=entry.get('transport_id', ''),
            )
        dev.light_init(known_device_data=known_data)
        return dev


# ============================================================================
#                               Class Device
# ============================================================================
class Device():
    # Class variable
    vendor = "google"

    def __init__(self, id, mode, true_mode=None, product='', model='', device_codename='', transport_id=''):
        # Instance variables
        self.id = id
        self.mode = mode
        if true_mode:
            self.true_mode = true_mode
        else:
            self.true_mode = mode
        # Metadata parsed from `adb devices -l` / `fastboot devices -l`
        self._adb_product = (product or '').strip()
        self._adb_model = (model or '').strip()
        self._adb_device = (device_codename or '').strip()
        self.transport_id = (transport_id or '').strip()
        # Lightweight scan cache & lifecycle state
        self._light_build = ''
        self._light_model = ''
        self._light_device = ''
        self._light_hardware = ''
        self._light_init_done = False
        self._full_props_loaded = False
        self._full_init_attempted = False
        self._selection_bundle_loaded = False
        self._boot_id = ''
        # The below are for caching.
        self._adb_device_info = None
        self._fastboot_device_info = None
        self._rooted = None
        self._su_version = ''
        self._root_version = None
        self._magisk_version = None
        self._magisk_app_version = None
        self._magisk_version_code = None
        self._magisk_app_version_code = None
        self._magisk_sha1 = None
        self._get_magisk_detailed_modules = None
        self._magisk_modules_summary = None
        self._magisk_config_path = None
        self._get_apatch_detailed_modules = None
        self._apatch_modules_summary = None
        self._apatch_version = None
        self._apatch_version_code = None
        self._apatch_app_version = None
        self._apatch_app_version_code = None
        self._apatch_next_app_version = None
        self._apatch_next_app_version_code = None
        self._get_ksu_detailed_modules = None
        self._ksu_modules_summary = None
        self._ksu_version = None
        self._ksu_app_version = None
        self._ksu_version_code = None
        self._ksu_app_version_code = None
        self._ksu_next_version = None
        self._ksu_next_app_version = None
        self._ksu_next_version_code = None
        self._ksu_next_app_version_code = None
        self._get_sukisu_detailed_modules = None
        self._sukisu_modules_summary = None
        self._sukisu_version = None
        self._sukisu_version_code = None
        self._sukisu_app_version = None
        self._sukisu_app_version_code = None
        self._sukisu_package = None
        self._get_wild_ksu_detailed_modules = None
        self._wild_ksu_modules_summary = None
        self._wild_ksu_version = None
        self._wild_ksu_version_code = None
        self._wild_ksu_app_version = None
        self._wild_ksu_app_version_code = None
        self._get_bakasu_detailed_modules = None
        self._bakasu_modules_summary = None
        self._bakasu_version = None
        self._bakasu_version_code = None
        self._bakasu_app_version = None
        self._bakasu_app_version_code = None
        self._bakasu_package = None
        self._get_lsposed_detailed_modules = None
        self._lsposed_modules_summary = None
        self._has_init_boot = None
        self._kernel = None
        self._kmi = None
        self._magisk_denylist_enforced = None
        self._magisk_zygisk_enabled = None
        self.packages = {}
        self.backups = {}
        self.props: DeviceProps = DeviceProps()
        self._config_kallsyms = None
        self._config_kallsyms_all = None
        self._page_size = None
        self._selinux_load_timestamp = None
        self._mount_count = None
        self._battery_details = None
        self._rooting_app_packages_info = None
        self._tmp_readable = None
        self._user_unlocked = None
        self._user_state = None
        self._ce_available = None
        self._was_bfu = False
        self._partitions: list[str] | None = None
        self.bootdevice_string: str | None = None
        self._bootloader_metadata = None
        self._bootloader_metadata_lock = threading.Lock()
        self._bootloader_metadata_thread = None
        self._module_updates_lock = threading.Lock()
        self._module_updates_checked = False
        self._module_updates_thread = None
        self._module_updates_result = None
        self._aapt2_pushed = False
        # vbmeta details are lazy loaded
        self._vbmeta = None

    def invalidate_volatile_caches(self):
        """Clear runtime state that can change between scans without a reboot."""
        self._selection_bundle_loaded = False
        self._full_init_attempted = False
        self._vbmeta = None
        self._tmp_readable = None
        self._user_unlocked = None
        self._user_state = None
        self._ce_available = None
        self._selinux_load_timestamp = None
        self._mount_count = None
        self._battery_details = None
        self._root_version = None
        self._magisk_sha1 = None
        self._magisk_denylist_enforced = None
        self._magisk_zygisk_enabled = None
        self._get_magisk_detailed_modules = None
        self._magisk_modules_summary = None
        self._get_apatch_detailed_modules = None
        self._apatch_modules_summary = None
        self._get_ksu_detailed_modules = None
        self._ksu_modules_summary = None
        self._get_sukisu_detailed_modules = None
        self._sukisu_modules_summary = None
        self._get_wild_ksu_detailed_modules = None
        self._wild_ksu_modules_summary = None
        self._get_bakasu_detailed_modules = None
        self._bakasu_modules_summary = None
        self._get_lsposed_detailed_modules = None
        self._lsposed_modules_summary = None
        self._rooting_app_packages_info = None
        self._sukisu_package = None
        self._bakasu_package = None
        self._magisk_app_version = None
        self._magisk_app_version_code = None
        self._module_updates_checked = False
        self._module_updates_result = None

    def reset_caches_after_reboot(self):
        """Clear all cached properties and metadata when a reboot is detected."""
        self.invalidate_volatile_caches()
        self._was_bfu = False
        self._full_props_loaded = False
        self._adb_device_info = None
        self._fastboot_device_info = None
        self.props = DeviceProps()
        self._partitions: list[str] | None = None
        self.bootdevice_string: str | None = None
        self._has_init_boot = None
        self._kernel = None
        self._kmi = None
        self._config_kallsyms = None
        self._config_kallsyms_all = None
        self._page_size = None
        self._bootloader_metadata = None
        self._magisk_version = None
        self._magisk_version_code = None
        self._apatch_version = None
        self._apatch_version_code = None
        self._ksu_version = None
        self._ksu_version_code = None
        self._sukisu_version = None
        self._sukisu_version_code = None
        self._wild_ksu_version = None
        self._wild_ksu_version_code = None
        self._bakasu_version = None
        self._bakasu_version_code = None
        self._aapt2_pushed = False

    # ----------------------------------------------------------------------------
    #                               property vbmeta
    # ----------------------------------------------------------------------------
    @property
    def vbmeta(self):
        if self._vbmeta is None:
            self._vbmeta = self.get_vbmeta_details()
        return self._vbmeta

    @vbmeta.setter
    def vbmeta(self, value):
        self._vbmeta = value

    # ----------------------------------------------------------------------------
    #                               property adb_device_info
    # ----------------------------------------------------------------------------
    @property
    def adb_device_info(self):
        if self.mode == 'adb':
            if self._adb_device_info is None:
                self._adb_device_info = self.device_info
            return self._adb_device_info

    # ----------------------------------------------------------------------------
    #                               method get_unlock_ability
    # ----------------------------------------------------------------------------
    def get_unlock_ability(self):
        if self.mode != 'f.b':
            return None
        try:
            theCmd = f"\"{get_fastboot()}\" -s {self.id} flashing get_unlock_ability"
            res = run_shell(theCmd)
            if not (res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0):
                return None

            output = f"{res.stderr}{res.stdout}"
            match = re.search(r"get_unlock_ability:\s*(\d+)", output)
            if not match:
                return None
            return int(match.group(1))
        except Exception:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get unlock ability.")
            puml(":ERROR: Could not get unlock ability;<<#red>>\n", True)
            return None

    # ----------------------------------------------------------------------------
    #                               property unlock_ability
    # ----------------------------------------------------------------------------
    @property
    def unlock_ability(self):
        unlock_ability = self.get_unlock_ability()
        if unlock_ability == 1:
            return 'Yes'
        if unlock_ability == 0:
            return 'No'
        return 'UNKNOWN'

    # ----------------------------------------------------------------------------
    #                               method get_package_details
    # ----------------------------------------------------------------------------
    def get_package_details(self, package):
        if self.true_mode != 'adb':
            return '', ''
        try:
            theCmd = f"\"{get_adb()}\" -s {self.id} shell dumpsys package {package}"
            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                path = self.get_path_from_details(res.stdout)
                return res.stdout, path
            else:
                return '', ''
        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get_package_details.")
            puml(":ERROR: Could not get_package_details;<<#red>>\n", True)
            return '', ''

    # ----------------------------------------------------------------------------
    #                               method get_battery_details
    # ----------------------------------------------------------------------------
    def get_battery_details(self, refresh=False):
        if self.true_mode != 'adb':
            return
        if not refresh and self._battery_details is not None:
            return self._battery_details
        try:
            adb_path = get_adb()
            if not adb_path:
                return ''
            res = run_cmd([adb_path, '-s', self.id, 'shell', 'dumpsys', 'battery'], timeout=10)
            if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                self._battery_details = res.stdout
                return self._battery_details
            else:
                return ''
        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get battery details.")
            puml(":ERROR: Could not get battery details;<<#red>>\n", True)
            return ''

    # ----------------------------------------------------------------------------
    #                               method get_bootloader_versions
    # ----------------------------------------------------------------------------
    def get_bootloader_versions(self):
        metadata = self.get_bootloader_metadata()
        if metadata is None:
            return '', ''
        return (
            metadata.bootloader_versions.get('abl_a', ''),
            metadata.bootloader_versions.get('abl_b', ''),
        )

    # ----------------------------------------------------------------------------
    #                       method format_bootloader_metadata
    # ----------------------------------------------------------------------------
    @staticmethod
    def format_bootloader_metadata(metadata) -> str:
        if metadata is None:
            return "    Bootloader metadata is unavailable for this device.\n"
        if (
            not metadata.avb_props
            and not getattr(metadata, 'avb_verifications', None)
            and not metadata.bootloader_image_ar
            and not metadata.bootloader_versions
            and not any(metadata.slot_comparison.values())
        ):
            return "    Bootloader metadata is unavailable for this device (no AVB2 or Pixel bootloader descriptors found).\n"
        message = ''
        for group_name, group in (
            ('AVB properties', metadata.avb_props),
            ('Bootloader image AR', metadata.bootloader_image_ar),
            ('Bootloader versions', metadata.bootloader_versions),
        ):
            message += f"    {group_name}:\n"
            if not group:
                message += "      (none)\n"
                continue
            for partition, values in group.items():
                if group_name == 'AVB properties' and hasattr(metadata, 'get_partition_status_summary'):
                    status_summary = metadata.get_partition_status_summary(partition)
                    if status_summary:
                        message += f"      {partition} ({status_summary}):\n"
                    else:
                        message += f"      {partition}:\n"
                else:
                    message += f"      {partition}:\n"
                if isinstance(values, dict):
                    if not values:
                        message += "        (no values)\n"
                    for key, value in values.items():
                        message += f"        {key}={value}\n"
                else:
                    message += f"        {values}\n"
        has_ab_entries = any(
            p.endswith(('_a', '_b'))
            for p in (*metadata.avb_props.keys(), *metadata.bootloader_image_ar.keys(), *metadata.bootloader_versions.keys())
        ) or any(metadata.slot_comparison.values())
        message += "    Slot comparison:\n"
        if has_ab_entries:
            for name, result in metadata.slot_comparison.items():
                message += f"      {name:<22}: {result or 'Unavailable'}\n"
        else:
            message += "      Not applicable (A-only device)\n"
        return message

    # ----------------------------------------------------------------------------
    #                     method _select_bootloader_metadata_partitions
    # ----------------------------------------------------------------------------
    @staticmethod
    def _select_bootloader_metadata_partitions(partitions):
        part_set = {partition.strip() for partition in partitions if partition.strip()}
        avb_partitions = [
            name for name in (
                'boot_a', 'boot_b', 'boot',
                'init_boot_a', 'init_boot_b', 'init_boot',
                'vendor_boot_a', 'vendor_boot_b', 'vendor_boot',
                'vendor_kernel_boot_a', 'vendor_kernel_boot_b', 'vendor_kernel_boot',
                'vbmeta_a', 'vbmeta_b', 'vbmeta',
            )
            if name in part_set
        ]
        bootloader_partitions = [name for name in ('abl_a', 'abl_b', 'abl') if name in part_set]
        bootloader_partitions.extend(sorted(
            name for name in part_set
            if name.endswith(('bl1_a', 'bl1_b', 'bl1')) and name not in bootloader_partitions
        ))
        return part_set, avb_partitions, bootloader_partitions

    # ----------------------------------------------------------------------------
    #                     method has_bootloader_metadata_partitions
    # ----------------------------------------------------------------------------
    def has_bootloader_metadata_partitions(self) -> bool:
        """Return True if this device exposes any AVB or bootloader partitions for pluck."""
        if self.true_mode != 'adb' or not self.rooted:
            return False
        partitions = self.get_partitions()
        if partitions == -1 or not self.bootdevice_string:
            return False
        _, avb_partitions, bootloader_partitions = self._select_bootloader_metadata_partitions(partitions)
        return bool(avb_partitions or bootloader_partitions)

    # ----------------------------------------------------------------------------
    #                     method start_bootloader_metadata_async
    # ----------------------------------------------------------------------------
    def start_bootloader_metadata_async(self, on_complete=None):
        """Collect bootloader metadata in a background daemon thread if not already cached."""
        if self._bootloader_metadata is not None:
            if callable(on_complete):
                on_complete(self._bootloader_metadata)
            return None
        if self.true_mode != 'adb' or not self.rooted or not self.has_bootloader_metadata_partitions():
            if callable(on_complete):
                on_complete(None)
            return None

        def _worker():
            metadata = self.get_bootloader_metadata(quiet=True)
            if callable(on_complete):
                on_complete(metadata)

        t = threading.Thread(target=_worker, name=f"pf-pluck-{self.id}", daemon=True)
        self._bootloader_metadata_thread = t
        t.start()
        return t

    # ----------------------------------------------------------------------------
    #                 method _get_bootloader_version_prefixes
    # ----------------------------------------------------------------------------
    def _get_bootloader_version_prefixes(self) -> list[str]:
        """Return candidate '<codename>-' prefixes for extracting bootloader versions from abl partitions."""
        prefixes: list[str] = []

        def _add_prefix(codename: str):
            cleaned = str(codename or '').strip().rstrip('-')
            if cleaned:
                prefix = f'{cleaned}-'
                if prefix not in prefixes:
                    prefixes.append(prefix)

        android_devices = get_android_devices() or {}
        try:
            hardware = self.hardware
        except AttributeError:
            hardware = self._get_cached_prop('ro.hardware') or self._get_cached_prop('ro.product.device') or ''
        device_info = android_devices.get(hardware) if hardware else None
        if isinstance(device_info, dict) and device_info.get('bootloader_codename'):
            _add_prefix(device_info['bootloader_codename'])

        ro_bootloader = (
            self._get_cached_prop('ro.bootloader')
            or self._get_cached_prop('version-bootloader')
            or ''
        ).strip()
        if ro_bootloader and ro_bootloader.lower() != 'unknown' and '-' in ro_bootloader:
            match = re.match(r'^([A-Za-z][A-Za-z0-9_.-]*?)-(?=\d)', ro_bootloader)
            if match:
                _add_prefix(match.group(1))
            else:
                first_part = ro_bootloader.split('-', 1)[0].strip()
                if re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*', first_part):
                    _add_prefix(first_part)

        if not prefixes:
            for info in android_devices.values():
                if isinstance(info, dict) and info.get('bootloader_codename'):
                    _add_prefix(info['bootloader_codename'])

        if not prefixes:
            for codename in (
                'spacecraft', 'stallion', 'deepspace', 'tegu', 'ripcurrentpro',
                'akita', 'ripcurrent', 'felix', 'tangorpro', 'lynx',
                'cloudripper', 'bluejay', 'slider',
            ):
                _add_prefix(codename)

        prefixes.sort(key=len, reverse=True)
        return prefixes

    # ----------------------------------------------------------------------------
    #           method _extract_bootloader_version_from_line
    # ----------------------------------------------------------------------------
    @staticmethod
    def _extract_bootloader_version_from_line(line: str, prefixes: list[str]) -> tuple[str, bool]:
        """Extract a bootloader version token from a strings output line.

        Returns (extracted_value, is_version_like), where is_version_like is True
        when a prefix is immediately followed by a digit (e.g. 'deepspace-17.5-16990092').
        """
        stripped = line.strip()
        for prefix in prefixes:
            match = re.search(rf'{re.escape(prefix)}\d\S*', stripped)
            if match:
                return match.group(0), True
        return stripped, False

    # ----------------------------------------------------------------------------
    #                               method get_bootloader_metadata
    # ----------------------------------------------------------------------------
    def get_bootloader_metadata(self, quiet=False):
        cached_metadata = getattr(self, '_bootloader_metadata', None)
        if cached_metadata is not None:
            return cached_metadata
        if self.true_mode != 'adb' or not self.rooted:
            return None
        if self.architecture not in ('arm64-v8a', 'aarch64'):
            return None

        lock = getattr(self, '_bootloader_metadata_lock', None)
        if lock is None:
            lock = threading.Lock()
            self._bootloader_metadata_lock = lock

        with lock:
            cached_metadata = getattr(self, '_bootloader_metadata', None)
            if cached_metadata is not None:
                return cached_metadata

            partitions = self.get_partitions()
            if partitions == -1 or not self.bootdevice_string:
                return None

            partitions, avb_partitions, bootloader_partitions = self._select_bootloader_metadata_partitions(partitions)
            if not avb_partitions and not bootloader_partitions:
                return None

            metadata = BootloaderMetadata()
            pluck_path = '/data/local/tmp/pluck-android-arm64'
            try:
                if self.push_pluck(pluck_path, quiet=quiet) != 0:
                    return None

                script_lines = [
                    f'PLUCK={shlex.quote(pluck_path)}',
                ]
                for partition in avb_partitions:
                    partition_path = f'{self.bootdevice_string}{partition}'
                    script_lines.extend((
                        f"printf '%s\\n' {shlex.quote(f'__PF_AVB__|{partition}')}",
                        f'"$PLUCK" list-avb-props {shlex.quote(partition_path)} 2>&1',
                    ))
                    if not partition.startswith('vbmeta'):
                        base_name = re.sub(r'_[ab]$', '', partition)
                        if partition.endswith('_a') and 'vbmeta_a' in partitions:
                            vbmeta_fallback = f'{self.bootdevice_string}vbmeta_a'
                        elif partition.endswith('_b') and 'vbmeta_b' in partitions:
                            vbmeta_fallback = f'{self.bootdevice_string}vbmeta_b'
                        elif 'vbmeta' in partitions:
                            vbmeta_fallback = f'{self.bootdevice_string}vbmeta'
                        else:
                            vbmeta_fallback = ''
                        verify_cmd = f'OUT=$("$PLUCK" verify-avb-hash {shlex.quote(partition_path)} {shlex.quote(base_name)} {shlex.quote(partition_path)} 2>&1)'
                        if vbmeta_fallback:
                            verify_cmd += (
                                f'; case "$OUT" in *"failed to find target"*|*"unable to parse"*) '
                                f'OUT=$("$PLUCK" verify-avb-hash {shlex.quote(vbmeta_fallback)} {shlex.quote(base_name)} {shlex.quote(partition_path)} 2>&1) ;; esac'
                            )
                        verify_cmd += '; printf "%s\\n" "$OUT"'
                        script_lines.extend((
                            f"printf '%s\\n' {shlex.quote(f'__PF_VERIFY__|{partition}')}",
                            verify_cmd,
                            f"printf '%s\\n' {shlex.quote(f'__PF_SHA1__|{partition}')}",
                            f"sha1sum {shlex.quote(partition_path)} 2>/dev/null",
                        ))
                for partition in bootloader_partitions:
                    partition_path = f'{self.bootdevice_string}{partition}'
                    script_lines.extend((
                        f"printf '%s\\n' {shlex.quote(f'__PF_AR__|{partition}')}",
                        f'"$PLUCK" list-bootloader-image-ar {shlex.quote(partition_path)} 2>&1',
                    ))
                version_prefixes = self._get_bootloader_version_prefixes()
                version_pattern = '|'.join(
                    re.sub(r'([.^$*+?()[\]{}|\\])', r'\\\1', prefix)
                    for prefix in version_prefixes
                )
                for partition in ('abl_a', 'abl_b', 'abl'):
                    if partition in partitions:
                        partition_path = f'{self.bootdevice_string}{partition}'
                        script_lines.extend((
                            f"printf '%s\\n' {shlex.quote(f'__PF_VERSION__|{partition}')}",
                            f"strings {shlex.quote(partition_path)} | grep -E {shlex.quote(version_pattern)}",
                        ))
                script_lines.append('exit 0')
                script_text = '\n'.join(script_lines) + '\n'

                adb_path = get_adb()
                if not adb_path:
                    return metadata
                result = run_cmd(
                    [adb_path, '-s', self.id, 'shell', 'su', '-c', 'sh'],
                    input_data=script_text,
                    encoding='ISO-8859-1',
                    timeout=60,
                    quiet=quiet,
                )

                current_section = None
                current_partition = None
                exact_version_partitions = set()
                for line in (result.stdout or '').splitlines():
                    if line.startswith('__PF_AVB__|'):
                        current_section = 'avb'
                        current_partition = line.split('|', 1)[1]
                        metadata.avb_props[current_partition] = {}
                    elif line.startswith('__PF_VERIFY__|'):
                        current_section = 'verify'
                        current_partition = line.split('|', 1)[1]
                    elif line.startswith('__PF_SHA1__|'):
                        current_section = 'sha1'
                        current_partition = line.split('|', 1)[1]
                    elif line.startswith('__PF_AR__|'):
                        current_section = 'ar'
                        current_partition = line.split('|', 1)[1]
                        metadata.bootloader_image_ar[current_partition] = {}
                    elif line.startswith('__PF_VERSION__|'):
                        current_section = 'version'
                        current_partition = line.split('|', 1)[1]
                    elif current_section and current_partition:
                        stripped = line.strip()
                        if current_section == 'avb' and '=' in line:
                            key, value = line.split('=', 1)
                            metadata.avb_props[current_partition][key] = value
                        elif current_section == 'ar' and '=' in line:
                            key, value = line.split('=', 1)
                            metadata.bootloader_image_ar[current_partition][key] = value
                        elif current_section == 'version' and stripped:
                            candidate, is_version_like = self._extract_bootloader_version_from_line(stripped, version_prefixes)
                            if is_version_like and current_partition not in exact_version_partitions:
                                metadata.bootloader_versions[current_partition] = candidate
                                exact_version_partitions.add(current_partition)
                            elif current_partition not in metadata.bootloader_versions:
                                metadata.bootloader_versions[current_partition] = candidate
                        elif current_section == 'verify' and stripped:
                            if stripped == 'target verified' or 'digest mismatch' in stripped.lower() or current_partition not in metadata.avb_verifications:
                                metadata.avb_verifications[current_partition] = stripped
                        elif current_section == 'sha1' and stripped:
                            token = stripped.split()[0].lower()
                            if re.fullmatch(r'[0-9a-f]{40}', token):
                                metadata.partition_sha1[current_partition] = token

                # Prune partitions where pluck found no key=value descriptors (e.g. non-AVB2 / non-Pixel partitions)
                metadata.avb_props = {k: v for k, v in metadata.avb_props.items() if v}
                metadata.bootloader_image_ar = {k: v for k, v in metadata.bootloader_image_ar.items() if v}
                metadata.avb_verifications = {
                    k: v for k, v in metadata.avb_verifications.items()
                    if k in metadata.avb_props or 'target verified' in v.lower() or 'digest mismatch' in v.lower()
                }
                if metadata.partition_sha1:
                    metadata.partition_db_matches = lookup_boot_image_by_sha1(metadata.partition_sha1)

                metadata.update_slot_comparison()
                if result.returncode != 0 and not quiet:
                    debug(f"Could not collect all bootloader metadata: {result.stderr}")
                self._bootloader_metadata = metadata
                return metadata
            except Exception as e:
                if not quiet:
                    traceback.print_exc()
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get bootloader metadata.")
                    puml(":ERROR: Could not get bootloader metadata;<<#red>>\n", True)
                return metadata
            finally:
                with contextlib.suppress(Exception):
                    adb_path = get_adb()
                    if adb_path:
                        run_cmd([adb_path, '-s', self.id, 'shell', f"su -c {shlex.quote(f'rm -f {shlex.quote(pluck_path)}')}"], timeout=5, quiet=True)

    # ----------------------------------------------------------------------------
    #                               method get_page_size
    # ----------------------------------------------------------------------------
    def get_page_size(self, refresh=False):
        if self.true_mode != 'adb':
            return
        if not refresh and self._page_size is not None:
            return self._page_size
        try:
            adb_path = get_adb()
            if not adb_path:
                return ''
            res = run_cmd([adb_path, '-s', self.id, 'shell', 'getconf', 'PAGE_SIZE'], timeout=5)
            if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                self._page_size = res.stdout.strip()
                return self._page_size
            else:
                return ''
        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get page size")
            puml(":ERROR: Could not get page size;<<#red>>\n", True)
            return ''

    # -----------------------------------------------
    #    Function get_path_from_package_details
    # -----------------------------------------------
    def get_path_from_details(self, details):
        try:
            pattern = re.compile(r'(?s)Dexopt state:.*?path:(.*?)\n(?!.*path:)', re.DOTALL)
            match = re.search(pattern, details)
            if match:
                return match[1].strip()
            else:
                return ''
        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get_path_from_package_details.")
            puml(":ERROR: Could not get_path_from_package_details;<<#red>>\n", True)

    # ----------------------------------------------------------------------------
    #                               property fastboot_device_info
    # ----------------------------------------------------------------------------
    @property
    def fastboot_device_info(self):
        if self.mode == 'f.b':
            if self._fastboot_device_info is None:
                self._fastboot_device_info = self.device_info
            return self._fastboot_device_info

    # ----------------------------------------------------------------------------
    #                               property device_info
    # ----------------------------------------------------------------------------
    @property
    def device_info(self):
        """
            Retrieves device information based on the mode of operation.

            If the mode is 'adb', it uses the `getprop` command to fetch the device information using ADB.
            If the mode is 'f.b', it uses the `getvar all` command to fetch the device information using Fastboot.
        """
        if self.mode == 'adb':
            adb_path = get_adb()
            if adb_path:
                if self.rooted:
                    res = run_cmd([adb_path, '-s', self.id, 'shell', "su -c '/bin/getprop 2>/dev/null || getprop'"], timeout=10)
                else:
                    res = run_cmd([adb_path, '-s', self.id, 'shell', '/bin/getprop 2>/dev/null || getprop'], timeout=10)
                return ''.join(res.stdout or '')
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: adb command is not found!")
                puml(":ERROR: adb command is not found!;<<#red>>\n", True)
        elif self.mode == 'f.b':
            fastboot_path = get_fastboot()
            if fastboot_path:
                res = run_cmd([fastboot_path, '-s', self.id, 'getvar', 'all'], timeout=15)
                if res and isinstance(res, subprocess.CompletedProcess):
                    if res.stdout == '':
                        return ''.join(res.stderr or '')
                    else:
                        return ''.join(res.stdout or '')
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: fastboot command is not found!")
                puml(":ERROR: fastboot command is not found!;<<#red>>\n", True)

    # ----------------------------------------------------------------------------
    #                     Helper Function _parse_props_into_device
    # ----------------------------------------------------------------------------
    def _parse_props_into_device(self, device_info, mode):
        device_props = DeviceProps()
        if device_info:
            for line in device_info.splitlines():
                try:
                    if not line or ':' not in line:
                        continue
                    line = line.strip()
                    if mode == 'f.b':
                        key, value = line.rsplit(':', 1)
                        key = key.replace('(bootloader) ', 'bootloader_').strip()
                        value = value.strip()
                    else:
                        key, value = line.rsplit(': ', 1)
                        key = key.strip('[]')
                        value = value.strip('[]')
                except Exception:
                    continue
                device_props.upsert(key, value)
        self.props = device_props

    # ----------------------------------------------------------------------------
    #                           Method light_init (Option 1B)
    # ----------------------------------------------------------------------------
    def light_init(self, known_device_data=None):
        """Lightweight single-call probe for device listing / scanning.

        Gathers live root status, su version, build ID, model, device codename,
        hardware, and boot_id in 1 fast call per ADB device, or `getvar product`
        per fastboot device, deferring full getprop/getvar all/partitions until selection.
        """
        known_device_data = known_device_data or {}
        try:
            if self.mode == 'f.b':
                self._rooted = None
                self._su_version = ''
                fastboot_path = get_fastboot()
                product_val = ''
                if fastboot_path:
                    res = run_cmd([fastboot_path, '-s', self.id, 'getvar', 'product'], timeout=5)
                    if res and isinstance(res, subprocess.CompletedProcess):
                        debug(f"fastboot -s {self.id} getvar product -> rc={res.returncode}, stdout={res.stdout!r}, stderr={res.stderr!r}")
                    output = f"{res.stderr or ''}\n{res.stdout or ''}"
                    for line in output.splitlines():
                        if 'product:' in line.lower():
                            _, val = line.split(':', 1)
                            candidate = val.strip()
                            if candidate and candidate.lower() != 'finished':
                                product_val = candidate
                                break
                if not product_val:
                    product_val = (known_device_data.get('hardware') or '').strip()
                if product_val:
                    self.props.upsert('bootloader_product', product_val)
                    self._light_device = product_val
                    self._light_hardware = product_val
                cached_model = (known_device_data.get('model') or '').strip()
                if cached_model:
                    self._light_model = cached_model
                self._light_init_done = True
                return

            # ADB modes
            if self.true_mode in ('sideload', 'rescue'):
                self._rooted = False
                self._su_version = ''
                if not self._adb_device and known_device_data.get('hardware'):
                    self._light_device = known_device_data.get('hardware', '')
                if not self._adb_model and known_device_data.get('model'):
                    self._light_model = known_device_data.get('model', '')
                self._light_init_done = True
                return

            adb_path = get_adb()
            if not adb_path:
                self._rooted = False
                self._su_version = ''
                self._light_init_done = True
                return

            # Single lightweight ADB shell probe:
            # reads key props + boot_id + BFU/AFU user unlock state + timeout-guarded root check + su --version
            probe_cmd = (
                "printf 'BUILD=%s\\n' \"$(getprop ro.build.id 2>/dev/null)\"; "
                "printf 'MODEL=%s\\n' \"$(getprop ro.product.model 2>/dev/null)\"; "
                "printf 'DEVICE=%s\\n' \"$(getprop ro.product.device 2>/dev/null)\"; "
                "printf 'HW=%s\\n' \"$(getprop ro.hardware 2>/dev/null)\"; "
                "printf 'BOOTID=%s\\n' \"$(cat /proc/sys/kernel/random/boot_id 2>/dev/null)\"; "
                "printf 'CE_AVAIL=%s\\n' \"$(getprop sys.user.0.ce_available 2>/dev/null)\"; "
                "printf 'CRYPTO_TYPE=%s\\n' \"$(getprop ro.crypto.type 2>/dev/null)\"; "
                "printf 'CRYPTO_STATE=%s\\n' \"$(getprop ro.crypto.state 2>/dev/null)\"; "
                "if command -v timeout >/dev/null 2>&1; then "
                "  printf 'USER_STATE=%s\\n' \"$(timeout 2 am get-started-user-state 0 2>/dev/null | head -n 1 | tr -d '\\r')\"; "
                "  if timeout 2 su -c 'ls /data/adb/' >/dev/null 2>&1; then "
                "    echo 'ROOTED=1'; "
                "    printf 'SUVER=%s\\n' \"$(timeout 2 su --version 2>/dev/null)\"; "
                "  else echo 'ROOTED=0'; fi; "
                "else "
                "  printf 'USER_STATE=%s\\n' \"$(am get-started-user-state 0 2>/dev/null | head -n 1 | tr -d '\\r')\"; "
                "  if su -c 'ls /data/adb/' >/dev/null 2>&1; then "
                "    echo 'ROOTED=1'; "
                "    printf 'SUVER=%s\\n' \"$(su --version 2>/dev/null)\"; "
                "  else echo 'ROOTED=0'; fi; "
                "fi"
            )
            res = run_cmd([adb_path, '-s', self.id, 'shell', probe_cmd], timeout=6, encoding='utf-8')
            if res and isinstance(res, subprocess.CompletedProcess):
                debug(f"light_init [{self.id}] rc={res.returncode}\nStdout: {res.stdout}\nStderr: {res.stderr}")
            parsed = {}
            if res and res.stdout:
                for line in res.stdout.splitlines():
                    if '=' in line:
                        k, v = line.split('=', 1)
                        parsed[k.strip()] = v.strip()

            new_boot_id = parsed.get('BOOTID', '')
            if self._boot_id and new_boot_id and new_boot_id != self._boot_id:
                self.reset_caches_after_reboot()
            if new_boot_id:
                self._boot_id = new_boot_id

            if res and res.stdout:
                self._apply_user_unlock_state(
                    user_state_raw=parsed.get('USER_STATE', ''),
                    ce_available_raw=parsed.get('CE_AVAIL', ''),
                    crypto_type=parsed.get('CRYPTO_TYPE', ''),
                    crypto_state=parsed.get('CRYPTO_STATE', ''),
                    invalidate_on_unlock=True,
                )

            if parsed.get('BUILD'):
                self._light_build = parsed['BUILD']
                self.props.upsert('ro.build.id', self._light_build)
            if parsed.get('MODEL'):
                self._light_model = parsed['MODEL']
                self.props.upsert('ro.product.model', self._light_model)
            if parsed.get('DEVICE'):
                self._light_device = parsed['DEVICE']
                self.props.upsert('ro.product.device', self._light_device)
            if parsed.get('HW'):
                self._light_hardware = parsed['HW']
                self.props.upsert('ro.hardware', self._light_hardware)
            if parsed.get('CRYPTO_TYPE'):
                self.props.upsert('ro.crypto.type', parsed['CRYPTO_TYPE'])
            if parsed.get('CRYPTO_STATE'):
                self.props.upsert('ro.crypto.state', parsed['CRYPTO_STATE'])

            rooted_val = parsed.get('ROOTED')
            if rooted_val == '1':
                self._rooted = True
                self._su_version = parsed.get('SUVER', '')
            elif rooted_val == '0':
                self._rooted = False
                self._su_version = ''
            else:
                # Fallback if probe timed out before printing ROOTED
                self._rooted = False
                self._su_version = ''

            self._light_init_done = True
        except Exception:
            traceback.print_exc()
            if self._rooted is None and self.mode == 'adb':
                self._rooted = False
            self._light_init_done = True

    # ----------------------------------------------------------------------------
    #                           Method ensure_full_init
    # ----------------------------------------------------------------------------
    def ensure_full_init(self, force=False):
        """Ensure full device properties (getprop / getvar all) and partitions are loaded."""
        if not force and (self._full_props_loaded or getattr(self, '_full_init_attempted', False)):
            return
        self._full_init_attempted = True
        if self.mode == 'f.b':
            if force:
                self._fastboot_device_info = None
            self.init('f.b')
        elif self.true_mode in ('sideload', 'rescue'):
            self._full_props_loaded = True
            self._has_init_boot = has_init_boot(self.hardware)
        else:
            self.collect_selection_bundle(refresh_volatile=force)

    # ----------------------------------------------------------------------------
    #                           Method collect_selection_bundle
    # ----------------------------------------------------------------------------
    def collect_selection_bundle(self, refresh_volatile=False):
        """Collect all ADB device selection properties and probes in ONE shell call.

        Bundles non-root and root commands (when rooted) into a single `adb shell sh`
        invocation over stdin, avoiding ~25 sequential ADB process spawns.
        Does NOT run pluck or HTTP module update checks (those run asynchronously).
        """
        if self.true_mode != 'adb':
            if self.mode == 'f.b':
                self.ensure_full_init(force=refresh_volatile)
            return
        if self._selection_bundle_loaded and not refresh_volatile:
            return
        adb_path = get_adb()
        if not adb_path:
            return

        # Ensure root status is known first (light_init sets it in 1 call)
        if not self._light_init_done and self._rooted is None:
            self.light_init()

        need_static = (not self._full_props_loaded) or refresh_volatile or self._was_bfu
        lines = [
            "echo '===PF_TMP==='",
            "ls -l /data/local/tmp/ >/dev/null 2>&1 && echo 1 || echo 0",
            "echo '===PF_CE_AVAIL==='",
            "getprop sys.user.0.ce_available 2>/dev/null",
            "echo '===PF_USER_STATE==='",
            "if command -v timeout >/dev/null 2>&1; then timeout 2 am get-started-user-state 0 2>/dev/null | head -n 1 | tr -d '\\r'; else am get-started-user-state 0 2>/dev/null | head -n 1 | tr -d '\\r'; fi",
            "echo '===PF_SELINUX_TS==='",
            "stat -c %y /sys/fs/selinux/load 2>/dev/null",
            "echo '===PF_MOUNTS==='",
            "wc -l /proc/mounts 2>/dev/null",
            "echo '===PF_BATTERY==='",
            "dumpsys battery 2>/dev/null",
        ]
        if need_static or self._kernel is None:
            lines.extend([
                "echo '===PF_UNAME==='",
                "uname -a 2>/dev/null",
            ])
        if need_static or self._config_kallsyms is None or self._config_kallsyms_all is None:
            lines.extend([
                "echo '===PF_KALLSYMS==='",
                "if [ -r /proc/config.gz ]; then zcat /proc/config.gz 2>/dev/null | grep -E 'CONFIG_KALLSYMS($|=|_ALL)'; fi",
            ])
        if need_static or self._page_size is None:
            lines.extend([
                "echo '===PF_PAGESIZE==='",
                "getconf PAGE_SIZE 2>/dev/null",
            ])

        if self._rooted:
            su_lower = (self._su_version or '').lower()
            root_lines = []
            if need_static:
                root_lines.extend([
                    "echo '===PF_PROPS==='",
                    "/bin/getprop 2>/dev/null || getprop 2>/dev/null",
                ])
            if need_static or self._partitions is None or not self.bootdevice_string:
                root_lines.extend([
                    "BD=''",
                    "if [ -d /dev/block/bootdevice/by-name ]; then BD='/dev/block/bootdevice/by-name/'; "
                    "elif [ -d /dev/block/by-name ]; then BD='/dev/block/by-name/'; "
                    "else for d in /dev/block/platform/*/by-name /dev/block/platform/*/*/by-name; do "
                    "if [ -d \"$d\" ]; then BD=\"$d/\"; break; fi; done; fi",
                    "echo '===PF_BD==='",
                    "echo \"$BD\"",
                    "echo '===PF_PARTS==='",
                    "if [ -n \"$BD\" ]; then ls -1 \"$BD\" 2>/dev/null; fi",
                ])
            else:
                root_lines.append(f"BD={shlex.quote(self.bootdevice_string)}")

            # vbmeta flags (using detected $BD)
            root_lines.extend([
                "echo '===PF_VBMETA_A==='",
                "if [ -n \"$BD\" ] && [ -e \"${BD}vbmeta_a\" ]; then dd if=\"${BD}vbmeta_a\" bs=1 skip=123 count=1 status=none 2>/dev/null | xxd -p; fi",
                "echo '===PF_VBMETA_B==='",
                "if [ -n \"$BD\" ] && [ -e \"${BD}vbmeta_b\" ]; then dd if=\"${BD}vbmeta_b\" bs=1 skip=123 count=1 status=none 2>/dev/null | xxd -p; fi",
                "echo '===PF_VBMETA==='",
                "if [ -n \"$BD\" ] && [ ! -e \"${BD}vbmeta_a\" ] && [ ! -e \"${BD}vbmeta_b\" ] && [ -e \"${BD}vbmeta\" ]; then dd if=\"${BD}vbmeta\" bs=1 skip=123 count=1 status=none 2>/dev/null | xxd -p; fi",
                "echo '===PF_ROOTVER==='",
                "su -v 2>/dev/null",
            ])

            if 'apatch' in su_lower:
                root_lines.extend([
                    "echo '===PF_APATCH_VER==='",
                    "apd -V 2>/dev/null || /data/adb/apd -V 2>/dev/null",
                    "echo '===PF_APATCH_MODS==='",
                    "/data/adb/apd module list 2>/dev/null",
                ])
            elif is_ksu_su_version(su_lower):
                root_lines.extend([
                    "echo '===PF_KSU_VER==='",
                    "ksud -V 2>/dev/null || /data/adb/ksud -V 2>/dev/null",
                    "echo '===PF_KSU_MODS==='",
                    "/data/adb/ksud module list 2>/dev/null",
                ])
            else:
                root_lines.extend([
                    "echo '===PF_MAGISK_VER==='",
                    "magisk -c 2>/dev/null || /data/adb/magisk/magisk32 -c 2>/dev/null",
                    "echo '===PF_MAGISK_SHA1==='",
                    "MP=$(magisk --path 2>/dev/null); if [ -n \"$MP\" ] && [ -f \"$MP/.magisk/config\" ]; then grep SHA1 \"$MP/.magisk/config\" 2>/dev/null | cut -d '=' -f 2; fi",
                    "echo '===PF_MAGISK_DENY==='",
                    "magisk --denylist status 2>&1",
                    "echo '===PF_MAGISK_ZYGISK==='",
                    "magisk --sqlite \"SELECT value FROM settings WHERE key='zygisk';\" 2>/dev/null",
                    "echo '===PF_MAGISK_MODS==='",
                    "for FILE in /data/adb/modules/*; do "
                    "if [ -d \"$FILE\" ]; then "
                    "echo \"$FILE\"; "
                    "if [ -f \"$FILE/remove\" ]; then echo 'state=remove'; "
                    "elif [ -f \"$FILE/disable\" ]; then echo 'state=disabled'; "
                    "else echo 'state=enabled'; fi; "
                    "if [ -f \"$FILE/action.sh\" ]; then echo 'hasAction=True'; "
                    "else echo 'hasAction=False'; fi; "
                    "cat \"$FILE/module.prop\" 2>/dev/null; echo ''; echo '-----pf'; "
                    "fi; done",
                ])

            root_script = '\n'.join(root_lines)
            lines.append("su -c 'sh' <<'__PF_ROOT_EOF__'")
            lines.append(root_script)
            lines.append("__PF_ROOT_EOF__")
        else:
            if need_static:
                lines.extend([
                    "echo '===PF_PROPS==='",
                    "/bin/getprop 2>/dev/null || getprop 2>/dev/null",
                ])
            if need_static or self._partitions is None or not self.bootdevice_string:
                lines.extend([
                    "BD=''",
                    "if [ -d /dev/block/bootdevice/by-name ]; then BD='/dev/block/bootdevice/by-name/'; "
                    "elif [ -d /dev/block/by-name ]; then BD='/dev/block/by-name/'; "
                    "else for d in /dev/block/platform/*/by-name /dev/block/platform/*/*/by-name; do "
                    "if [ -d \"$d\" ]; then BD=\"$d/\"; break; fi; done; fi",
                    "echo '===PF_BD==='",
                    "echo \"$BD\"",
                    "echo '===PF_PARTS==='",
                    "if [ -n \"$BD\" ]; then ls -1 \"$BD\" 2>/dev/null; fi",
                ])

        lines.append("exit 0")
        script = '\n'.join(lines) + '\n'

        res = run_cmd([adb_path, '-s', self.id, 'shell', 'sh'], input_data=script, encoding='utf-8', timeout=25)
        if not res or not res.stdout:
            stderr_lower = (res.stderr or '').lower() if res else ''
            # If the device is offline or disconnected, don't cascade into extra failing ADB calls
            if res and res.returncode != 0 and ('not found' in stderr_lower or 'offline' in stderr_lower):
                return
            # Fallback to traditional init if bundled call failed unexpectedly
            if not self._full_props_loaded:
                self.init('adb')
            return

        sections = parse_selection_bundle(res.stdout)
        self._apply_selection_bundle(sections)
        self._selection_bundle_loaded = True

    # ----------------------------------------------------------------------------
    #                           Method _apply_selection_bundle
    # ----------------------------------------------------------------------------
    def _apply_selection_bundle(self, sections: dict):
        """Apply parsed sections from `collect_selection_bundle` to cached attributes."""
        if 'TMP' in sections:
            self._tmp_readable = sections['TMP'].strip() == '1'

        if 'UNAME' in sections and sections['UNAME'].strip():
            self._kernel = sections['UNAME'].strip()
            match = re.search(r"\b(\d+\.\d+\.\d+-android\d+)\b", self._kernel)
            self._kmi = match[1] if match else None

        if 'KALLSYMS' in sections:
            ks = ''
            ks_all = ''
            for line in sections['KALLSYMS'].splitlines():
                s = line.strip()
                if not s:
                    continue
                if 'CONFIG_KALLSYMS_ALL' in s:
                    ks_all = s
                elif 'CONFIG_KALLSYMS' in s:
                    ks = s
            self._config_kallsyms = ks
            self._config_kallsyms_all = ks_all

        if 'PAGESIZE' in sections:
            self._page_size = sections['PAGESIZE'].strip()

        if 'SELINUX_TS' in sections:
            self._selinux_load_timestamp = sections['SELINUX_TS'].strip()

        if 'MOUNTS' in sections:
            parts = sections['MOUNTS'].strip().split()
            self._mount_count = parts[0] if parts else ''

        if 'BATTERY' in sections and sections['BATTERY'].strip():
            self._battery_details = sections['BATTERY']

        if 'PROPS' in sections and sections['PROPS'].strip():
            self._adb_device_info = sections['PROPS']
            self._parse_props_into_device(sections['PROPS'], 'adb')
            self._full_props_loaded = True

        if 'CE_AVAIL' in sections or 'USER_STATE' in sections:
            self._apply_user_unlock_state(
                user_state_raw=sections.get('USER_STATE', ''),
                ce_available_raw=sections.get('CE_AVAIL', ''),
                crypto_type=self.get_prop('ro.crypto.type'),
                crypto_state=self.get_prop('ro.crypto.state'),
                invalidate_on_unlock=False,
            )

        if 'BD' in sections:
            bd = sections['BD'].strip()
            if bd:
                self.bootdevice_string = bd
            elif not self.bootdevice_string:
                self.bootdevice_string = None

        if 'PARTS' in sections:
            part_lines = [p.strip() for p in sections['PARTS'].splitlines() if p.strip()]
            if part_lines:
                self._partitions = part_lines
        # Always compute _has_init_boot once full props/partitions are known
        if self._full_props_loaded or self._partitions is not None:
            has_ib = has_init_boot(self.hardware)
            if isinstance(self._partitions, list) and any(p in self._partitions for p in ('init_boot', 'init_boot_a', 'init_boot_b')):
                has_ib = True
            self._has_init_boot = has_ib

        # Parse vbmeta if rooted
        if self._rooted and any(k in sections for k in ('VBMETA_A', 'VBMETA_B', 'VBMETA')):
            self._vbmeta = self._parse_vbmeta_hex(
                sections.get('VBMETA_A', '').strip(),
                sections.get('VBMETA_B', '').strip(),
                sections.get('VBMETA', '').strip(),
            )

        if 'ROOTVER' in sections and sections['ROOTVER'].strip():
            self._root_version = sections['ROOTVER'].strip()

        if 'MAGISK_VER' in sections and sections['MAGISK_VER'].strip():
            out = sections['MAGISK_VER'].strip()
            m = re.findall(r"(.*?):.*\((.*?)\)", out)
            if m:
                self._magisk_version = f"{m[0][0]}:{m[0][1]}".strip()
                self._magisk_version_code = f"{m[0][1]}".strip()
            else:
                self._magisk_version = out
                self._magisk_version_code = out.strip(':')

        if 'MAGISK_SHA1' in sections:
            self._magisk_sha1 = sections['MAGISK_SHA1'].strip()

        if 'MAGISK_DENY' in sections:
            deny_out = sections['MAGISK_DENY'].strip()
            if deny_out == 'Denylist is enforced':
                self._magisk_denylist_enforced = True
            elif deny_out == 'Denylist is not enforced':
                self._magisk_denylist_enforced = False

        if 'MAGISK_ZYGISK' in sections:
            zyg_out = sections['MAGISK_ZYGISK'].strip()
            if 'value=1' in zyg_out:
                self._magisk_zygisk_enabled = True
            elif 'value=0' in zyg_out:
                self._magisk_zygisk_enabled = False

        if 'MAGISK_MODS' in sections:
            self._get_magisk_detailed_modules = self._parse_magisk_modules_output(sections['MAGISK_MODS'])
            self._magisk_modules_summary = None

        if 'APATCH_VER' in sections and sections['APATCH_VER'].strip():
            self._apatch_version, self._apatch_version_code = self._parse_root_solution_version('apd', sections['APATCH_VER'].strip())

        if 'APATCH_MODS' in sections and sections['APATCH_MODS'].strip():
            self._get_apatch_detailed_modules = self._parse_json_modules_output(sections['APATCH_MODS'], 'APatch')
            self._apatch_modules_summary = None

        if 'KSU_VER' in sections and sections['KSU_VER'].strip():
            self._ksu_version, self._ksu_version_code = self._parse_root_solution_version('ksud', sections['KSU_VER'].strip())

        if 'KSU_MODS' in sections and sections['KSU_MODS'].strip():
            self._get_ksu_detailed_modules = self._parse_json_modules_output(sections['KSU_MODS'], 'KernelSU')
            self._ksu_modules_summary = None

    # ----------------------------------------------------------------------------
    #                           Method _parse_vbmeta_hex
    # ----------------------------------------------------------------------------
    @staticmethod
    def _parse_vbmeta_hex(val_a: str, val_b: str, val_a_only: str) -> Vbmeta:
        vbmeta = Vbmeta()
        vbmeta.type = 'none'

        def _decode_flag(val_str):
            if not val_str:
                return None, None
            try:
                v = int(val_str.strip(), 16)
            except ValueError:
                try:
                    v = int(val_str.strip())
                except ValueError:
                    return None, None
            if v == 0:
                return True, True
            if v == 1:
                return False, True
            if v == 2:
                return True, False
            if v == 3:
                return False, False
            return None, None

        if val_a:
            vbmeta.type = 'ab'
            vbmeta.verity_a, vbmeta.verification_a = _decode_flag(val_a)
        if val_b:
            vbmeta.type = 'ab'
            vbmeta.verity_b, vbmeta.verification_b = _decode_flag(val_b)
        if not val_a and not val_b and val_a_only:
            vbmeta.type = 'a_only'
            vbmeta.verity_a, vbmeta.verification_a = _decode_flag(val_a_only)
        return vbmeta

    # ----------------------------------------------------------------------------
    #                   Method _parse_root_solution_version
    # ----------------------------------------------------------------------------
    @staticmethod
    def _parse_root_solution_version(cmd_name: str, output: str):
        parts = output.split()
        if len(parts) >= 2 and parts[0] == cmd_name:
            version_code = parts[1]
            return f"{cmd_name}:{version_code}", version_code
        m = re.findall(r"(.*?):.*\((.*?)\)", output)
        if m:
            return f"{m[0][0]}:{m[0][1]}", f"{m[0][1]}"
        return output, output.strip(':')

    # ----------------------------------------------------------------------------
    #                      Method _parse_magisk_modules_output
    # ----------------------------------------------------------------------------
    @staticmethod
    def _parse_magisk_modules_output(raw_stdout: str) -> list:
        modules = []
        if not raw_stdout:
            return modules
        themodules = raw_stdout.replace('\r\n', '\n').split('-----pf\n')
        for item in themodules:
            if not item or not item.strip():
                continue
            module_prop = item.splitlines()
            filepath = module_prop[0].strip()
            if not filepath:
                continue
            module = os.path.basename(urlparse(filepath).path)
            if not module or module in ('lost+found', '*'):
                continue
            m = Magisk(module)
            for line in module_prop[1:]:
                if not line or line[:1] == '#':
                    continue
                if line.strip() and '=' in line:
                    key, value = line.split('=', 1)
                    key = key.strip()
                    value = value.strip()
                    if key == 'hasAction':
                        setattr(m, key, value.lower() == 'true')
                    else:
                        setattr(m, key, value)
            modules.append(m)
        return modules

    # ----------------------------------------------------------------------------
    #                      Method _parse_json_modules_output
    # ----------------------------------------------------------------------------
    @staticmethod
    def _parse_json_modules_output(raw_stdout: str, solution_name: str) -> list:
        modules = []
        if not raw_stdout:
            return modules
        try:
            module_data = json.loads(raw_stdout)
            for item in module_data:
                if not item:
                    continue
                module_id = item.get('id', '')
                m = Magisk(module_id)
                setattr(m, 'id', module_id)
                setattr(m, 'name', item.get('name', ''))
                setattr(m, 'version', item.get('version', ''))
                setattr(m, 'versionCode', item.get('versionCode', ''))
                setattr(m, 'author', item.get('author', ''))
                setattr(m, 'description', item.get('description', ''))
                setattr(m, 'updateJson', item.get('updateJson', ''))
                setattr(m, 'updateDetails', {})
                setattr(m, 'updateAvailable', False)
                setattr(m, 'updateIssue', False)

                enabled = str(item.get('enabled', 'false')).lower()
                remove = str(item.get('remove', 'false')).lower()
                action = str(item.get('action', 'false')).lower()
                if remove == 'true':
                    m.state = 'remove'
                elif enabled == 'false':
                    m.state = 'disabled'
                else:
                    m.state = 'enabled'
                setattr(m, 'hasAction', action == 'true')
                modules.append(m)
        except json.JSONDecodeError as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to parse {solution_name} module JSON response")
            print(f"JSON Error: {e}")
        return modules

    # ----------------------------------------------------------------------------
    #                               Method init
    # ----------------------------------------------------------------------------
    def init(self, mode):
        try:
            if mode == 'f.b':
                device_info = self.fastboot_device_info
            else:
                device_info = self.adb_device_info

            if device_info:
                self._parse_props_into_device(device_info, mode)
                self._full_props_loaded = True

            # set has_init_boot
            self._has_init_boot = has_init_boot(self.hardware)
            if mode != 'f.b':
                partitions = self.get_partitions()
                if partitions != -1 and ('init_boot' in partitions or 'init_boot_a' in partitions or 'init_boot_b' in partitions):
                    self._has_init_boot = True

        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not init device class")
            puml(":ERROR: Could not get_package_details;<<#red>>\n", True)

    # ----------------------------------------------------------------------------
    #                               method _get_cached_prop
    # ----------------------------------------------------------------------------
    def _get_cached_prop(self, prop, prop2=None):
        """Read a property directly from self.props without triggering ensure_full_init()."""
        if self.props is None:
            return ''
        if self.mode == "f.b":
            res = self.props.get(f"bootloader_{prop}")
            if res == 'Property not found' or res is None:
                if not prop2:
                    return ''
                res = self.props.get(f"bootloader_{prop2}")
                if res == 'Property not found' or res is None:
                    return ''
                return res
            return res
        res = self.props.get(prop)
        if res == 'Property not found' or res is None:
            if prop2:
                res = self.props.get(prop2)
                if res == 'Property not found' or res is None:
                    return ''
                return res
            return ''
        return res

    # ----------------------------------------------------------------------------
    #                               method get_prop
    # ----------------------------------------------------------------------------
    def get_prop(self, prop, prop2=None):
        if self.props is None:
            return ''
        res = self._get_cached_prop(prop, prop2)
        if res:
            return res
        # Lazily load full props if only light_init ran so far
        if not getattr(self, '_full_props_loaded', True) and getattr(self, '_light_init_done', False) and self.true_mode not in ('sideload', 'rescue'):
            self.ensure_full_init()
            return self._get_cached_prop(prop, prop2)
        return ''

    # ----------------------------------------------------------------------------
    #                               method dump_prop
    # ----------------------------------------------------------------------------
    def dump_props(self):  # sourcery skip: use-join
        self.ensure_full_init()
        print("\nDumping properties ...")
        data = ''
        for key, value in self.props.property.items():
            data += f"[{key}]: [{value}]\n"
        print(data)

    # ----------------------------------------------------------------------------
    #                               property has_init_boot
    # ----------------------------------------------------------------------------
    @property
    def has_init_boot(self):
        if self._has_init_boot is None:
            if not self._full_props_loaded and self._light_init_done and self.true_mode not in ('sideload', 'rescue'):
                self.ensure_full_init()
            if self._has_init_boot is None:
                return has_init_boot(self.hardware)
        return self._has_init_boot

    # ----------------------------------------------------------------------------
    #                               property active_slot
    # ----------------------------------------------------------------------------
    @property
    def active_slot(self):
        res = self.get_prop('current-slot', 'ro.boot.slot_suffix')
        if not res:
            return ''
        if res != '':
            res = res.replace("_", "")
        return res

    # ----------------------------------------------------------------------------
    #                               property inactive_slot
    # ----------------------------------------------------------------------------
    @property
    def inactive_slot(self):
        if self.active_slot is None:
            return ''
        if self.active_slot == 'a':
            return 'b'
        else:
            return 'a'

    # ----------------------------------------------------------------------------
    #                               property build
    # ----------------------------------------------------------------------------
    @property
    def build(self):
        try:
            build = self._get_cached_prop('ro.build.id') or self._light_build
            if build:
                return build
            if self._full_props_loaded:
                fp = self.ro_build_fingerprint
                if fp:
                    parts = fp.split('/')
                    if len(parts) > 3:
                        return parts[3]
            return ''
        except Exception:
            return ''

    # ----------------------------------------------------------------------------
    #                               property api_level
    # ----------------------------------------------------------------------------
    @property
    def firmware_date(self):
        if self.build:
            build_date_match = re.search(r'\b(\d{6})\b', self.build.lower())
            if build_date_match:
                build_date = build_date_match[1]
                return int(build_date)

    # ----------------------------------------------------------------------------
    #                               property api_level
    # ----------------------------------------------------------------------------
    @property
    def api_level(self):
        return self.get_prop('ro.build.version.sdk')

    # ----------------------------------------------------------------------------
    #                               property hardware
    # ----------------------------------------------------------------------------
    @property
    def hardware(self):
        # Always returns the internal device codename (e.g. 'cheetah', 'gta4xlwifi', 'OnePlus5')
        # so android_devices.json, GoogleImagesMenu, MIN_SAFE_BOOTLOADER_VERSIONS, and firmware
        # compatibility checks continue to work reliably.
        if self.mode == 'f.b':
            prod = self._get_cached_prop('product') or self._light_device or self._light_hardware
            return prod or ''

        hw = self._get_cached_prop('ro.hardware') or self._light_hardware
        dev = self._get_cached_prop('ro.product.device') or self._light_device or self._adb_device
        android_devices = get_android_devices() or {}
        if hw and hw in android_devices:
            return hw
        if dev:
            return dev
        if hw:
            return hw
        return self._adb_product or ''

    # ----------------------------------------------------------------------------
    #                               property model
    # ----------------------------------------------------------------------------
    @property
    def model(self):
        """Human-readable device model name (e.g. 'Pixel 7 Pro', 'SM-P610', 'ONEPLUS A5000')."""
        m = self._get_cached_prop('ro.product.model') or self._light_model
        if m:
            return m
        if self._adb_model:
            return self._adb_model.replace('_', ' ')
        hw = self.hardware
        if hw:
            android_devices = get_android_devices() or {}
            info = android_devices.get(hw)
            if isinstance(info, dict) and info.get('device'):
                return info['device']
        return ''

    # ----------------------------------------------------------------------------
    #                               property display_model
    # ----------------------------------------------------------------------------
    @property
    def display_model(self):
        """Formatted 'Model (codename)' string for dropdowns and menus."""
        return format_device_model_display(self.model, self.hardware)

    # ----------------------------------------------------------------------------
    #                               property architecture
    # ----------------------------------------------------------------------------
    @property
    def architecture(self):
        return self.get_prop('ro.product.cpu.abi')

    # ----------------------------------------------------------------------------
    #                               property ro_build_fingerprint
    # ----------------------------------------------------------------------------
    @property
    def ro_build_fingerprint(self):
        res = self.get_prop('ro.build.fingerprint')
        if res == '':
            return f"{self.get_prop('ro.product.brand')}/{self.get_prop('ro.product.name')}/{self.get_prop('ro.product.device')}:{self.get_prop('ro.build.version.release')}/{self.get_prop('ro.build.id')}/{self.get_prop('ro.build.version.incremental')}:{self.get_prop('ro.build.type')}/{self.get_prop('ro.build.tags')}"

    # ----------------------------------------------------------------------------
    #                               property ro_boot_flash_locked
    # ----------------------------------------------------------------------------
    @property
    def ro_boot_flash_locked(self):
        res = self.get_prop('ro.boot.flash.locked')
        if res == '0':
            add_unlocked_device(self.id)
        return res

    # ----------------------------------------------------------------------------
    #                               property ro_boot_vbmeta_device_state
    # ----------------------------------------------------------------------------
    @property
    def ro_boot_vbmeta_device_state(self):
        res = self.get_prop('ro.boot.vbmeta.device_state')
        if res == 'unlocked':
            add_unlocked_device(self.id)
        return res

    # ----------------------------------------------------------------------------
    #                               property ro_boot_verifiedbootstate
    # ----------------------------------------------------------------------------
    @property
    def ro_boot_verifiedbootstate(self):
        res = self.get_prop('ro.boot.verifiedbootstate')
        if res in ['red', 'orange']:
            add_unlocked_device(self.id)
        return res

    # ----------------------------------------------------------------------------
    #                               property unlocked
    # ----------------------------------------------------------------------------
    @property
    def unlocked(self):
        res = self.get_prop('unlocked')
        if res != 'yes':
            return False
        add_unlocked_device(self.id)
        return True

    # ----------------------------------------------------------------------------
    #                               property root_symbol
    # ----------------------------------------------------------------------------
    @property
    def root_symbol(self):
        if self.mode == 'f.b':
            return '?'
        elif self.rooted:
            add_unlocked_device(self.id)
            return '✓'
        else:
            return '✗'

    # ----------------------------------------------------------------------------
    #                               property kernel
    # ----------------------------------------------------------------------------
    @property
    def kernel(self):
        if self._kernel is None and self.true_mode == 'adb':
            try:
                theCmd = f"\"{get_adb()}\" -s {self.id} shell uname -a"
                res = run_shell(theCmd)
                if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                    self._kernel = res.stdout.strip('\n')
                    # self._kernel = 'Linux localhost 6.1.124-Wild+ #1 SMP PREEMPT Tue Aug 12 05:32:09 UTC 2025 aarch64 Toybox' # for testing
                    match = re.search(r"\b(\d+\.\d+\.\d+-android\d+)\b", self._kernel)
                    if match:
                        self._kmi = match[1]
                    else:
                        self._kmi = None
            except Exception:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get kernel information.")
                traceback.print_exc()
                self._rooted = None
                self._su_version = ''
                self._magisk_denylist_enforced = None
                self._magisk_zygisk_enabled = None
        return self._kernel

    # ----------------------------------------------------------------------------
    #                               property kmi
    # ----------------------------------------------------------------------------
    @property
    def kmi(self):
        try:
            match = re.search(r"\b(\d+\.\d+\.\d+-android\d+)\b", self.kernel) if self.kernel else None
            if match:
                return match[1]
            else:
                return ''
        except Exception:
            return ''

    # ----------------------------------------------------------------------------
    #                               property kmi_guessed
    # ----------------------------------------------------------------------------
    @property
    def kmi_guessed(self):
        """
        Guess KMI version for custom kernels that have stripped android build tag.
        Maps kernel major.minor versions to Android versions:
        5.10/5.15 -> Android 13
        6.1 -> Android 14
        6.6 -> Android 15
        6.10 -> Android 16
        """
        try:
            # First try to get the actual KMI if available
            actual_kmi = self.kmi
            if actual_kmi:
                return actual_kmi

            # If no actual KMI, try to guess from kernel version
            if not self.kernel:
                return ''

            # Extract kernel version (e.g., "6.1.124" from the kernel string)
            version_match = re.search(r"\b(\d+)\.(\d+)\.(\d+)", self.kernel)
            if not version_match:
                return ''

            major = int(version_match[1])
            minor = int(version_match[2])
            patch = version_match[3]

            # Map kernel versions to Android versions
            # https://www.hestabit.com/blog/complete-list-of-android-versions/
            android_version = None
            if major == 4 and minor in [4, 9]:
                android_version = "9"
            elif major == 4 and minor == 14:
                android_version = "10"
            elif major == 4 and minor == 19:
                android_version = "11"
            elif major == 5 and minor == 4:
                android_version = "12"
            elif major == 5 and minor in [10, 15]:
                android_version = "13"
            elif major == 6 and minor == 1:
                android_version = "14"
            elif major == 6 and minor == 6:
                android_version = "15"
            elif major == 6 and minor == 10:
                android_version = "16"
            elif major == 6 and minor == 12:
                android_version = "17"
            elif major == 7 and minor == 1:
                android_version = "17"

            if android_version:
                return f"{major}.{minor}.{patch}-android{android_version}"
            else:
                return ''

        except Exception:
            return ''

    # ----------------------------------------------------------------------------
    #                               property is_gki
    # ----------------------------------------------------------------------------
    @property
    def is_gki(self):
        try:
            ro_kernel_version = self.get_prop('ro.kernel.version')
            if parse(ro_kernel_version) >= parse('5.4'):
                return True
            else:
                return False
        except Exception:
            return False

    # ----------------------------------------------------------------------------
    #                               property magisk_path
    # ----------------------------------------------------------------------------
    @property
    def magisk_path(self):
        try:
            magisk_path = get_rooting_app_package('magisk')
            if self.true_mode == 'adb' and magisk_path is not None and magisk_path != '':
                res = self.get_package_path(magisk_path, True)
                if res != -1:
                    return res
                self._rooted = None
                self._magisk_denylist_enforced = None
                self._magisk_zygisk_enabled = None
                return None
        except Exception:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get magisk path")
            traceback.print_exc()
        return None

    # ----------------------------------------------------------------------------
    #                               property root_version
    # ----------------------------------------------------------------------------
    @property
    def root_version(self):
        if self._root_version is not None:
            return self._root_version
        try:
            if self.true_mode == 'adb' and self.rooted:
                adb_path = get_adb()
                if adb_path:
                    res = run_cmd([adb_path, '-s', self.id, 'shell', "su -c 'su -v'"], timeout=5)
                    if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                        self._root_version = res.stdout.strip('\n')
                        return self._root_version
        except Exception:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get root_version")
            traceback.print_exc()
        return ''

    # ----------------------------------------------------------------------------
    #                               property ksu_path
    # ----------------------------------------------------------------------------
    @property
    def ksu_path(self):
        try:
            if self.true_mode == 'adb':
                res = self.get_package_path(get_rooting_app_package('kernelsu'), True)
                if res != -1:
                    return res
                self._rooted = None
                self._su_version = ''
                self._magisk_denylist_enforced = None
                self._magisk_zygisk_enabled = None
                return None
        except Exception:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get KernelSU path")
            traceback.print_exc()
        return None

    # ----------------------------------------------------------------------------
    #                               property ksu_next_path
    # ----------------------------------------------------------------------------
    @property
    def ksu_next_path(self):
        try:
            if self.true_mode == 'adb':
                res = self.get_package_path(get_rooting_app_package('ksu_next'), True)
                if res != -1:
                    return res
                self._rooted = None
                self._su_version = ''
                self._magisk_denylist_enforced = None
                self._magisk_zygisk_enabled = None
                return None
        except Exception:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get KernelSU Next path")
            traceback.print_exc()
        return None

    # ----------------------------------------------------------------------------
    #                               property sukisu_package
    # ----------------------------------------------------------------------------
    @property
    def sukisu_package(self):
        if self._sukisu_package:
            return self._sukisu_package
        return get_rooting_app_package('sukisu')

    # ----------------------------------------------------------------------------
    #                               property sukisu_path
    # ----------------------------------------------------------------------------
    @property
    def sukisu_path(self):
        try:
            if self.true_mode == 'adb':
                for pkg in get_rooting_app_package_candidates('sukisu'):
                    res = self.get_package_path(pkg, True)
                    if res and res != -1:
                        self._sukisu_package = pkg
                        return res
                self._sukisu_package = None
                self._rooted = None
                self._su_version = ''
                self._magisk_denylist_enforced = None
                self._magisk_zygisk_enabled = None
                return None
        except Exception:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get SukiSU path")
            traceback.print_exc()
        return None

    # ----------------------------------------------------------------------------
    #                               property wild_ksu_path
    # ----------------------------------------------------------------------------
    @property
    def wild_ksu_path(self):
        try:
            if self.true_mode == 'adb':
                res = self.get_package_path(get_rooting_app_package('wild_ksu'), True)
                if res != -1:
                    return res
                self._rooted = None
                self._su_version = ''
                self._magisk_denylist_enforced = None
                self._magisk_zygisk_enabled = None
                return None
        except Exception:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get Wild_KSU path")
            traceback.print_exc()
        return None

    # ----------------------------------------------------------------------------
    #                               property bakasu_package
    # ----------------------------------------------------------------------------
    @property
    def bakasu_package(self):
        if self._bakasu_package:
            return self._bakasu_package
        return get_rooting_app_package('bakasu')

    # ----------------------------------------------------------------------------
    #                               property bakasu_path
    # ----------------------------------------------------------------------------
    @property
    def bakasu_path(self):
        try:
            if self.true_mode == 'adb':
                for pkg in get_rooting_app_package_candidates('bakasu'):
                    res = self.get_package_path(pkg, True)
                    if res and res != -1:
                        self._bakasu_package = pkg
                        return res
                self._bakasu_package = None
                self._rooted = None
                self._su_version = ''
                self._magisk_denylist_enforced = None
                self._magisk_zygisk_enabled = None
                return None
        except Exception:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get BakaSU path")
            traceback.print_exc()
        return None

    # ----------------------------------------------------------------------------
    #                               property apatch_path
    # ----------------------------------------------------------------------------
    @property
    def apatch_path(self):
        try:
            if self.true_mode == 'adb':
                res = self.get_package_path(get_rooting_app_package('apatch'), True)
                if res != -1:
                    return res
                self._rooted = None
                self._su_version = ''
                self._magisk_denylist_enforced = None
                self._magisk_zygisk_enabled = None
                return None
        except Exception:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get APatch path")
            traceback.print_exc()
        return None

    # ----------------------------------------------------------------------------
    #                               property magisk_version
    # ----------------------------------------------------------------------------
    @property
    def magisk_version(self):
        if self._magisk_version is None and self.true_mode == 'adb' and self.rooted:
            try:
                theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'magisk -c\'\""
                res = run_shell(theCmd)
                if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                    regex = re.compile(r"(.*?):.*\((.*?)\)")
                    m = re.findall(regex, res.stdout)
                    if m:
                        self._magisk_version = f"{m[0][0]}:{m[0][1]}"
                        self._magisk_version_code = f"{m[0][1]}"
                    else:
                        self._magisk_version = res.stdout
                        self._magisk_version_code = res.stdout
                        self._magisk_version_code = self._magisk_version.strip(':')
                    self._magisk_version = self._magisk_version.strip('\n')
            except Exception:
                try:
                    theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'/data/adb/magisk/magisk32 -c\'\""
                    res = run_shell(theCmd)
                    if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                        self._magisk_version = res.stdout.strip('\n')
                        self._magisk_version_code = self._magisk_version.strip(':')
                except Exception:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get magisk version, assuming that it is not rooted.")
                    traceback.print_exc()
                    self._rooted = None
                    self._su_version = ''
                    self._magisk_denylist_enforced = None
                    self._magisk_zygisk_enabled = None
        return self._magisk_version

    # ----------------------------------------------------------------------------
    #                               method _get_root_solution_version
    # ----------------------------------------------------------------------------
    def _get_root_solution_version(self, solution_type):
        if solution_type == 'apatch':
            cmd_name = 'apd'
            primary_cmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'apd -V\'\""
            fallback_cmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'/data/adb/apd -V\'\""
        elif solution_type == 'ksu':
            cmd_name = 'ksud'
            primary_cmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'ksud -V\'\""
            fallback_cmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'/data/adb/ksud -V\'\""
        elif solution_type == 'sukisu':
            cmd_name = 'ksud'
            primary_cmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'ksud -V\'\""
            fallback_cmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'/data/adb/ksud -V\'\""
        elif solution_type == 'wild_ksu':
            cmd_name = 'ksud'
            primary_cmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'ksud -V\'\""
            fallback_cmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'/data/adb/ksud -V\'\""
        elif solution_type == 'bakasu':
            cmd_name = 'ksud'
            primary_cmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'ksud -V\'\""
            fallback_cmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'/data/adb/ksud -V\'\""
        else:
            return None, None

        try:
            res = run_shell(primary_cmd)
            if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                # Both APatch and KSU return format like "apd 10930" or "ksud 12345"
                output = res.stdout.strip('\n')
                parts = output.split()
                if len(parts) >= 2 and parts[0] == cmd_name:
                    version_code = parts[1]
                    version = f"{cmd_name}:{version_code}"
                    return version, version_code
                else:
                    # Fallback to original parsing for compatibility in case it changes to Magisk style
                    regex = re.compile(r"(.*?):.*\((.*?)\)")
                    m = re.findall(regex, output)
                    if m:
                        version = f"{m[0][0]}:{m[0][1]}"
                        version_code = f"{m[0][1]}"
                        return version, version_code
                    else:
                        version = output
                        version_code = output.strip(':')
                        return version, version_code
        except Exception:
            try:
                res = run_shell(fallback_cmd)
                if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                    output = res.stdout.strip('\n')
                    parts = output.split()
                    if len(parts) >= 2 and parts[0] == cmd_name:
                        version_code = parts[1]
                        version = f"{cmd_name}:{version_code}"
                        return version, version_code
                    else:
                        version = output
                        version_code = output.strip(':')
                        return version, version_code
            except Exception:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get {cmd_name} version, assuming that it is not rooted.")
                traceback.print_exc()
                self._rooted = None
                self._su_version = ''
                self._magisk_denylist_enforced = None
                self._magisk_zygisk_enabled = None

        return None, None

    # ----------------------------------------------------------------------------
    #                               property apatch_version
    # ----------------------------------------------------------------------------
    @property
    def apatch_version(self):
        if self._apatch_version is None and self.true_mode == 'adb' and self.rooted:
            self._apatch_version, self._apatch_version_code = self._get_root_solution_version('apatch')
        return self._apatch_version

    # ----------------------------------------------------------------------------
    #                               property ksu_version
    # ----------------------------------------------------------------------------
    @property
    def ksu_version(self):
        if self._ksu_version is None and self.true_mode == 'adb' and self.rooted:
            self._ksu_version, self._ksu_version_code = self._get_root_solution_version('ksu')
        return self._ksu_version

    # ----------------------------------------------------------------------------
    #                               property sukisu_version
    # ----------------------------------------------------------------------------
    @property
    def sukisu_version(self):
        if self._sukisu_version is None and self.true_mode == 'adb' and self.rooted:
            self._sukisu_version, self._sukisu_version_code = self._get_root_solution_version('sukisu')
        return self._sukisu_version

    # ----------------------------------------------------------------------------
    #                               property wild_ksu_version
    # ----------------------------------------------------------------------------
    @property
    def wild_ksu_version(self):
        if self._wild_ksu_version is None and self.true_mode == 'adb' and self.rooted:
            self._wild_ksu_version, self._wild_ksu_version_code = self._get_root_solution_version('wild_ksu')
        return self._wild_ksu_version

    # ----------------------------------------------------------------------------
    #                               property bakasu_version
    # ----------------------------------------------------------------------------
    @property
    def bakasu_version(self):
        if self._bakasu_version is None and self.true_mode == 'adb' and self.rooted:
            self._bakasu_version, self._bakasu_version_code = self._get_root_solution_version('bakasu')
        return self._bakasu_version

    # ----------------------------------------------------------------------------
    #                               property magisk_version_code
    # ----------------------------------------------------------------------------
    @property
    def magisk_version_code(self):
        if self._magisk_version_code is None:
            return ''
        else:
            return self._magisk_version_code

    # ----------------------------------------------------------------------------
    #                               property apatch_version_code
    # ----------------------------------------------------------------------------
    @property
    def apatch_version_code(self):
        if self._apatch_version_code is None:
            return ''
        else:
            return self._apatch_version_code

    # ----------------------------------------------------------------------------
    #                               property ksu_version_code
    # ----------------------------------------------------------------------------
    @property
    def ksu_version_code(self):
        if self._ksu_version_code is None:
            return ''
        else:
            return self._ksu_version_code

    # ----------------------------------------------------------------------------
    #                               property sukisu_version_code
    # ----------------------------------------------------------------------------
    @property
    def sukisu_version_code(self):
        if self._sukisu_version_code is None:
            return ''
        else:
            return self._sukisu_version_code

    # ----------------------------------------------------------------------------
    #                               property wild_ksu_version_code
    # ----------------------------------------------------------------------------
    @property
    def wild_ksu_version_code(self):
        if self._wild_ksu_version_code is None:
            return ''
        else:
            return self._wild_ksu_version_code

    # ----------------------------------------------------------------------------
    #                               property bakasu_version_code
    # ----------------------------------------------------------------------------
    @property
    def bakasu_version_code(self):
        if self._bakasu_version_code is None:
            return ''
        else:
            return self._bakasu_version_code

    # ----------------------------------------------------------------------------
    #                               property magisk_config_path
    # ----------------------------------------------------------------------------
    @property
    def magisk_config_path(self):
        if self._magisk_config_path is None and self.true_mode == 'adb' and self.rooted:
            try:
                theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'ls -1 $(magisk --path)/.magisk/config\'\""
                res = run_shell(theCmd)
                if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                    self._magisk_config_path = res.stdout.strip('\n')
                else:
                    self._magisk_config_path = None
            except Exception as e:
                traceback.print_exc()
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get magisk sha1.")
                puml(":ERROR: Could not get magisk sha1;<<#red>>\n", True)
                self._magisk_config_path = None
        return self._magisk_config_path

    # ----------------------------------------------------------------------------
    #                               property current_device_print
    # ----------------------------------------------------------------------------
    @property
    def current_device_print(self):
        return process_dict(the_dict=self.props.property, add_missing_keys=True, pif_flavor='playintegrityfork_9999999')

    # ----------------------------------------------------------------------------
    #                               property current_device_props_in_json
    # ----------------------------------------------------------------------------
    @property
    def current_device_props_as_json(self):  # sourcery skip: use-join
        return json.dumps(self.props.property, indent=4)

    # ----------------------------------------------------------------------------
    #                               method get_partitions
    # ----------------------------------------------------------------------------
    def get_partitions(self):
        if self._partitions is not None:
            return self._partitions
        try:
            if self.true_mode != 'adb':
                return -1

            adb_path = get_adb()
            if not adb_path:
                return -1

            self.bootdevice_string = ''
            shell_script = (
                "BD=''; "
                "if [ -d /dev/block/bootdevice/by-name ]; then BD='/dev/block/bootdevice/by-name/'; "
                "elif [ -d /dev/block/by-name ]; then BD='/dev/block/by-name/'; "
                "else for d in /dev/block/platform/*/by-name /dev/block/platform/*/*/by-name; do "
                "if [ -d \"$d\" ]; then BD=\"$d/\"; break; fi; done; fi; "
                "if [ -n \"$BD\" ]; then echo \"$BD\"; ls -1 \"$BD\" 2>/dev/null; fi"
            )
            if self.rooted:
                res = run_cmd([adb_path, '-s', self.id, 'shell', 'su', '-c', 'sh'], input_data=shell_script + '\n', timeout=8)
            else:
                res = run_cmd([adb_path, '-s', self.id, 'shell', 'sh'], input_data=shell_script + '\n', timeout=8)

            if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0 and res.stdout:
                lines = [line.strip() for line in res.stdout.splitlines() if line.strip()]
                if lines and lines[0].startswith('/dev/block/'):
                    self.bootdevice_string = lines[0]
                    part_list = lines[1:]
                    if part_list:
                        self._partitions = part_list
                        return part_list

            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get partitions list.")
            self.bootdevice_string = None
            return -1
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in get_partitions.")
            puml(":Encountered an error in get_partitions.;<<#red>>\n")
            traceback.print_exc()
            return -1

    # ----------------------------------------------------------------------------
    #                               method get_bl_status
    # ----------------------------------------------------------------------------
    def get_bl_status(self):
        bl_status = 'locked'
        if self.rooted:
            bl_status = 'unlocked'
        elif self.ro_boot_flash_locked == False:
            bl_status = 'unlocked'
        elif self.ro_boot_vbmeta_device_state == 'unlocked':
            bl_status = 'unlocked'
        elif self.ro_boot_verifiedbootstate in ['red', 'orange']:
            bl_status = 'unlocked'
        elif self.unlocked:
            bl_status = 'unlocked'
        return bl_status

    # ----------------------------------------------------------------------------
    #                               method get_verity_verification
    # ----------------------------------------------------------------------------
    def get_verity_verification(self, item):
        if self.true_mode != 'adb':
            return -1
        if not self.rooted:
            return -1

        try:
            res = self.push_avbctl()
            if res != 0:
                return -1

            theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'/data/local/tmp/avbctl get-{item}\'\""
            print(f"Checking {item} status: ...")
            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                return res.stdout
            print(f"Return Code: {res.returncode}")
            print(f"Stdout: {res.stdout}")
            print(f"Stderr: {res.stderr}")
            return -1
        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get {item} status.")
            puml(f":ERROR: Could not get {item} status.;<<#red>>\n", True)
            return -1
        finally:
            res = self.delete("/data/local/tmp/avbctl", self.rooted)

    # ----------------------------------------------------------------------------
    #                               method reset_ota_update
    # ----------------------------------------------------------------------------
    def reset_ota_update(self):
        if self.true_mode != 'adb':
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: reset_ota_update function is only available in adb mode.\nAborting ...")
            return -1
        if not self.rooted:
            return -1

        try:
            res = self.push_update_engine_client(local_filename="update_engine_client_r72")
            if res != 0:
                return -1

            print("Cancelling ongoing OTA update (if one is in progress) ...")
            theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'/data/local/tmp/update_engine_client --cancel\'\""
            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess):
                debug(f"{res.stdout} {res.stderr}")
                if (res.returncode == 1 or "CANNOT LINK EXECUTABLE" in res.stderr):
                    print("Trying again with an older binary to Cancel ongoing OTA update (if one is in progress) ...")
                    res = self.push_update_engine_client(local_filename="update_engine_client_r28")
                    if res != 0:
                        return -1
                theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'/data/local/tmp/update_engine_client --cancel\'\""
                res = run_shell(theCmd)
                if res and isinstance(res, subprocess.CompletedProcess):
                    debug(f"{res.stdout} {res.stderr}")
                    if not (res.returncode == 0 or res.returncode == 248):
                        return -1

            print("Resetting an already applied update (if one exists) ...")
            theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'/data/local/tmp/update_engine_client --reset_status\'\""
            res = run_shell2(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                return res.stdout
            print(f"Return Code: {res.returncode}")
            print(f"Stdout: {res.stdout}")
            print(f"Stderr: {res.stderr}")
            return -1
        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in reset_ota_update function")
            puml(":Encountered an error while resetting OTA update;<<#red>>\n", True)
            traceback.print_exc()
            return -1
        finally:
            res = self.delete("/data/local/tmp/update_engine_client", self.rooted)

    # ----------------------------------------------------------------------------
    #                               method get_vbmeta_details
    # ----------------------------------------------------------------------------
    def get_vbmeta_details(self):
        if self.true_mode != 'adb' or not self.rooted:
            return None
        vbmeta = Vbmeta()
        vbmeta.type = 'none'
        try:
            # Use _vbmeta directly to avoid recursion through the property
            if self._vbmeta:
                self._vbmeta.clear()
            partitions = self.get_partitions()
            if partitions == -1 or not self.bootdevice_string:
                self._vbmeta = vbmeta
                return vbmeta

            adb_path = get_adb()
            if not adb_path:
                self._vbmeta = vbmeta
                return vbmeta

            bd = self.bootdevice_string
            cmds = []
            if "vbmeta_a" in partitions:
                cmds.append(f"printf 'A=%s\\n' \"$(dd if={shlex.quote(bd + 'vbmeta_a')} bs=1 skip=123 count=1 status=none 2>/dev/null | xxd -p)\"")
            if "vbmeta_b" in partitions:
                cmds.append(f"printf 'B=%s\\n' \"$(dd if={shlex.quote(bd + 'vbmeta_b')} bs=1 skip=123 count=1 status=none 2>/dev/null | xxd -p)\"")
            if "vbmeta_a" not in partitions and "vbmeta_b" not in partitions and "vbmeta" in partitions:
                cmds.append(f"printf 'ONLY=%s\\n' \"$(dd if={shlex.quote(bd + 'vbmeta')} bs=1 skip=123 count=1 status=none 2>/dev/null | xxd -p)\"")

            val_a = ''
            val_b = ''
            val_only = ''
            if cmds:
                res = run_cmd([adb_path, '-s', self.id, 'shell', 'su', '-c', 'sh'], input_data='\n'.join(cmds) + '\n', timeout=10)
                if res and isinstance(res, subprocess.CompletedProcess) and res.stdout:
                    for line in res.stdout.splitlines():
                        if '=' in line:
                            k, v = line.split('=', 1)
                            k = k.strip()
                            v = v.strip()
                            if k == 'A':
                                val_a = v
                            elif k == 'B':
                                val_b = v
                            elif k == 'ONLY':
                                val_only = v

            vbmeta = self._parse_vbmeta_hex(val_a, val_b, val_only)
            self._vbmeta = vbmeta
            return vbmeta
        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get vbmeta details.")
            puml(":ERROR: Could not get vbmeta details.;<<#red>>\n", True)
            self._vbmeta = vbmeta
            return vbmeta

    # ----------------------------------------------------------------------------
    #                               method get_magisk_backups
    # ----------------------------------------------------------------------------
    def get_magisk_backups(self):
        if self.true_mode != 'adb' or not self.rooted:
            return -1
        try:
            self.backups.clear()
            theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'ls -l -d -1 /data/magisk_backup_*\'\""
            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                list = res.stdout.split('\n')
            else:
                return -1
            if not list:
                return -1
            for item in list:
                if item:
                    regex = re.compile(r"d.+root\sroot\s\w+\s(.*)\s\/data\/magisk_backup_(.*)")
                    m = re.findall(regex, item)
                    backup_date = ''
                    backup_sha1 = ''
                    if m:
                        backup_date = f"{m[0][0]}"
                        backup_sha1 = f"{m[0][1]}"
                    if backup_sha1:
                        backup = Backup(backup_sha1)
                        backup.date = backup_date
                        with contextlib.suppress(Exception):
                            firmware = self.get_firmware_from_boot(backup_sha1)
                            if firmware:
                                backup.firmware = firmware
                        self.backups[backup_sha1] = backup
        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get backup list.")
            puml(":ERROR: Could not get backup list.;<<#red>>\n", True)
            return -1
        return 0

    # ----------------------------------------------------------------------------
    #                      function get_firmware_from_boot
    # ----------------------------------------------------------------------------
    def get_firmware_from_boot(self, sha1):
        try:
            con = get_db_con()
            if con is None:
                return None
            cursor = con.cursor()
            cursor.execute(f"SELECT package_sig FROM PACKAGE WHERE boot_hash = '{sha1}'")
            data = cursor.fetchall()
            if len(data) > 0:
                return data[0][0]
            else:
                return ''
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while getting firmware from boot.")
            puml(":Encountered an error while while getting firmware from boot.;<<#red>>\n")
            traceback.print_exc()

    # ----------------------------------------------------------------------------
    #                               property magisk_backups
    # ----------------------------------------------------------------------------
    @property
    def magisk_backups(self) -> list | str:
        _magisk_backups = None
        if self.true_mode == 'adb' and self.rooted:
            try:
                theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'ls -d -1 /data/magisk_backup_*\'\""
                res = run_shell(theCmd)
                if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                    _magisk_backups = res.stdout.replace('/data/magisk_backup_', '').split('\n')
                else:
                    _magisk_backups = None
            except Exception as e:
                traceback.print_exc()
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get magisk backups.")
                puml(":ERROR: Could not get magisk backups;<<#red>>\n", True)
                _magisk_backups = None
        if _magisk_backups:
            return _magisk_backups
        else:
            return ''

    # ----------------------------------------------------------------------------
    #                               property magisk_sha1
    # ----------------------------------------------------------------------------
    @property
    def magisk_sha1(self) -> str:
        if self._magisk_sha1 is not None:
            return self._magisk_sha1
        _magisk_sha1 = ''
        if self.true_mode == 'adb' and self.rooted:
            try:
                adb_path = get_adb()
                if adb_path:
                    res = run_cmd(
                        [adb_path, '-s', self.id, 'shell', 'su', '-c', 'sh'],
                        input_data="cat $(magisk --path)/.magisk/config | grep SHA1 | cut -d '=' -f 2\n",
                        timeout=5,
                    )
                    if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                        _magisk_sha1 = res.stdout.strip('\n')
                    else:
                        _magisk_sha1 = ''
            except Exception as e:
                traceback.print_exc()
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get magisk sha1.")
                puml(":ERROR: Could not get magisk sha1;<<#red>>\n", True)
                _magisk_sha1 = ''
        self._magisk_sha1 = _magisk_sha1 or ''
        return self._magisk_sha1

    # ----------------------------------------------------------------------------
    #                               method exec_magisk_settings
    # ----------------------------------------------------------------------------
    def exec_magisk_settings(self, data, runshell_mode=2):
        if self.true_mode != 'adb' or not self.rooted:
            return
        script_path = ''
        try:
            if not data:
                return -1

            config = get_config()
            config_path = get_config_path()
            if config.use_busybox_shell:
                busybox_shell_cmd = "/data/adb/magisk/busybox ash"
            else:
                busybox_shell_cmd = ""
            script_path = "/data/local/tmp/pfmagisk_settings.sh"
            exec_cmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'{busybox_shell_cmd} {script_path}\'\""
            the_script = os.path.join(config_path, 'tmp', 'pfmagisk_settings.sh')

            # create the script
            with open(the_script.strip(), "w", encoding="ISO-8859-1", errors="replace", newline='\n') as f:
                # data += "\n"
                f.write(data)
                puml(f"note right\nMagisk update script\n====\n{data}\nend note\n")
            if runshell_mode == 2:
                print("PixelFlasher Magisk update script contents:")
                print(f"___________________________________________________\n{data}")
                print("___________________________________________________\n")

            # Transfer Magisk update script to the phone
            res = self.push_file(f"{the_script}", script_path, with_su=False)
            if res != 0:
                print("Aborting ...\n")
                puml(":Failed to transfer Magisk update script to the phone;<<#red>>\n")
                return -1

            # set the permissions.
            res = self.set_file_permissions(script_path, "755", False)
            if res != 0:
                print("Aborting ...\n")
                puml(":Failed to set the executable bit on Magisk update script;<<#red>>\n")
                return -1

            #------------------------------------
            # Execute the pfmagisk_settings.sh script
            #------------------------------------
            debug("Executing the pfmagisk_settings.sh script ...")
            puml(":Executing the pfmagisk_settings script;\n")
            debug(f"exec_cmd: {exec_cmd}")
            if runshell_mode == 1:
                res = run_shell(exec_cmd)
                return res
            elif runshell_mode == 2:
                res = run_shell2(exec_cmd)
                if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                    # delete existing pfmagisk_settings.sh from phone
                    res2 = self.delete("/data/local/tmp/pfmagisk_settings.sh")
                    if res2 != 0:
                        print("Failed to delete temporary pfmagisk_settings.sh file\n")
                        puml(":Failed to delete temporary pfmagisk_settings.sh file;<<#red>>\n")
                        return -1
                    else:
                        return 0
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: during pfmagisk_settings script execution")
                    if res and isinstance(res, subprocess.CompletedProcess):
                        print(f"Return Code: {res.returncode}")
                        print(f"Stdout: {res.stdout}")
                        print(f"Stderr: {res.stderr}")
                    puml("note right:ERROR: during pfmagisk_settings script execution;\n")
                    return -1
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during exec_magisk_settings operation.")
            traceback.print_exc()
            puml(":Exception during exec_magisk_settings operation.;<<#red>>\n", True)
            return -1
        finally:
            if script_path:
                res = self.delete(script_path, self.rooted)


    # ----------------------------------------------------------------------------
    #                               method magisk_add_systemless_hosts
    # ----------------------------------------------------------------------------
    def magisk_add_systemless_hosts(self):
        if self.true_mode == 'adb' and self.rooted:
            try:
                print("Magisk adding built-in systemless hosts module ...")
                puml(":Magisk adding built-in systemless hosts module;\n", True)

                data = """
add_hosts_module() {
  # Do not touch existing hosts module
  [ -d $NVBASE/modules/hosts ] && return
  cd $NVBASE/modules
  mkdir -p hosts/system/etc
  cat << EOF > hosts/module.prop
id=hosts
name=Systemless Hosts
version=1.0
versionCode=1
author=Magisk
description=Magisk app built-in systemless hosts module
EOF
  magisk --clone /system/etc/hosts hosts/system/etc/hosts
  touch hosts/update
  cd /
}

NVBASE=/data/adb
add_hosts_module
                """
                res = self.exec_magisk_settings(data)
                if res == 0:
                    print("Magisk adding built-in systemless hosts module succeeded")
                    puml("note right:Magisk adding built-in systemless hosts module;\n")
                    return 0
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to add built-in systemless hosts module.")
                    puml("note right:ERROR: Failed to add built-in systemless hosts module;\n")
                    return -1
            except Exception as e:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during magisk_add_systemless_hosts operation.")
                traceback.print_exc()
                puml(":Exception during magisk_add_systemless_hosts operation.;<<#red>>\n", True)


    # ----------------------------------------------------------------------------
    #                               method magisk_enable_zygisk
    # ----------------------------------------------------------------------------
    def magisk_enable_zygisk(self, enable):
        if self.true_mode == 'adb' and self.rooted:
            try:
                value = "1" if enable else "0"
                print(f"Updating Zygisk flag value to: {value}")
                puml(f":Updating Zygisk flag value to: {value};\n", True)

                data = f"magisk --sqlite \"UPDATE settings SET value = {value} WHERE key = 'zygisk';\""
                res = self.exec_magisk_settings(data)
                if res == 0:
                    print("Updating Zygisk flag succeeded")
                    puml("note right:Updating Zygisk flag succeeded;\n")
                    return 0
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to update Zygisk flag")
                    puml("note right:ERROR: Updating Zygisk flag;\n")
                    return -1
            except Exception as e:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during magisk_enable_zygisk operation.")
                traceback.print_exc()
                puml(":Exception during magisk_enable_zygisk operation.;<<#red>>\n", True)


    # ----------------------------------------------------------------------------
    #                               method magisk_modify_root_access
    # ----------------------------------------------------------------------------
    def magisk_modify_root_access(self, value):
        # https://github.com/topjohnwu/Magisk/blob/a4b8c5e46b02b12b222638edb5c841903678a203/app/core/src/main/java/com/topjohnwu/magisk/core/Config.kt#L60-L61
        # const val ROOT_ACCESS_DISABLED = 0
        # const val ROOT_ACCESS_APPS_ONLY = 1
        # const val ROOT_ACCESS_ADB_ONLY = 2
        # const val ROOT_ACCESS_APPS_AND_ADB = 3
        if self.true_mode == 'adb' and self.rooted:
            try:
                value = str(value)
                print(f"Updating Root Access flag value to: {value}")
                puml(f":Updating Root Access flag value to: {value};\n", True)

                data = f"magisk --sqlite \"INSERT OR REPLACE INTO settings (key, value) VALUES ('root_access', {value});\""
                res = self.exec_magisk_settings(data)
                if res == 0:
                    print("Updating Root Access flag succeeded")
                    puml("note right:Updating Root Access flag succeeded;\n")
                    return 0
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to update Root Access flag")
                    puml("note right:ERROR: Updating Root Access flag;\n")
                    return -1
            except Exception as e:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during magisk_modify_root_access operation.")
                traceback.print_exc()
                puml(":Exception during magisk_modify_root_access operation.;<<#red>>\n", True)


    # ----------------------------------------------------------------------------
    #                               method magisk_enable_denylist
    # ----------------------------------------------------------------------------
    def magisk_enable_denylist(self, enable):
        if self.true_mode != 'adb' or not self.rooted:
            return
        try:
            value = "1" if enable else "0"
            print(f"Updating Enforce denylist flag value to: {value}")
            puml(f":Updating Enforce denylist flag value to: {value};\n", True)

            data = f"magisk --sqlite \"UPDATE settings SET value = {value} WHERE key = 'denylist';\""
            res = self.exec_magisk_settings(data)
            if res == 0:
                print("Updating Enforce denylist flag succeeded")
                puml("note right:Updating Enforce denylist flag succeeded;\n")
                return 0
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to update Enforce denylist flag")
                puml("note right:ERROR: Updating Enforce denylist flag;\n")
                return -1
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during magisk_enable_denylist operation.")
            traceback.print_exc()
            puml(":Exception during magisk_enable_denylist operation.;<<#red>>\n", True)


    # ----------------------------------------------------------------------------
    #                               method magisk_update_su
    # ----------------------------------------------------------------------------
    def magisk_update_su(self, uid, policy, logging, notification, until=0, label=''):
        if self.true_mode == 'adb' and self.rooted:
            try:
                if policy == "allow":
                    value = 2
                elif policy == "deny":
                    value = 1
                else:
                    return
                print(f"\nSetting SU permissions for: {label}")
                print(f"    uid:          {uid}")
                print(f"    rights:       {policy}")
                print(f"    Notification: {notification}")
                print(f"    Logging:      {logging}")
                puml(f":Setting SU permissions for: {label} {uid};\n", True)

                data = f"magisk --sqlite \"INSERT OR REPLACE INTO policies (uid, policy, logging, notification, until) VALUES ('{uid}', {value}, {logging}, {notification}, {until});\""
                res = self.exec_magisk_settings(data)
                if res == 0:
                    print("Setting SU permissions succeeded")
                    puml("note right:Setting SU permissions succeeded;\n")
                    return 0
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to Setting SU permissions")
                    puml("note right:ERROR: Setting SU permissions flag;\n")
                    return -1
            except Exception as e:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during magisk_update_su operation.")
                traceback.print_exc()
                puml(":Exception during magisk_update_su operation.;<<#red>>\n", True)


    # ----------------------------------------------------------------------------
    #                               Method run_magisk_migration
    # ----------------------------------------------------------------------------
    def run_magisk_migration(self, sha1 = None):
        if self.true_mode == 'adb' and self.rooted:
            try:
                print("Making sure stock_boot.img is found on the device ...")
                theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'ls -l /data/adb/magisk/stock_boot.img\'\""
                res = run_shell(theCmd)
                # expect 0
                if res and isinstance(res, subprocess.CompletedProcess):
                    debug(f"Return Code: {res.returncode}")
                    debug(f"Stdout: {res.stdout}")
                    debug(f"Stderr: {res.stderr}")
                    if res.returncode != 0:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: /data/adb/magisk/stock_boot.img is not found!")
                        print("Aborting run_migration ...\n")
                        return -2
                else:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: /data/adb/magisk/stock_boot.img is not found!")
                        print("Aborting run_migration ...\n")
                        return -2

                print("Triggering Magisk run_migration to create a Backup of source boot.img")
                theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'cd /data/adb/magisk; ./magiskboot cleanup; . ./util_functions.sh; run_migrations\'\""
                res = run_shell(theCmd)
                if res and isinstance(res, subprocess.CompletedProcess):
                    debug(f"Return Code: {res.returncode}")
                    debug(f"Stdout: {res.stdout}")
                    debug(f"Stderr: {res.stderr}")
                    if sha1:
                        magisk_backups = self.magisk_backups
                        if self.magisk_backups and sha1 in magisk_backups:
                            print(f"Magisk backup for {sha1} was successful")
                            return 0
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Magisk backup failed.")
                return -1
            except Exception as e:
                traceback.print_exc()
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Magisk backup failed.")
                return -1
        else:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: run_migration function is only available in adb mode on rooted devices.")
            return -1

    # ----------------------------------------------------------------------------
    #                               Method data_adb_backup
    # ----------------------------------------------------------------------------
    def data_adb_backup(self, filename):
        try:
            if self.true_mode == 'adb' and self.rooted:
                try:
                    print("Creating a backup of /data/adb, please be patient ...")
                    theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'rm -f /data/local/tmp/data_adb.tgz; tar cvfz /data/local/tmp/data_adb.tgz --sparse /data/adb/\'\""
                    res = run_shell(theCmd)
                    # expect 0
                    if res and isinstance(res, subprocess.CompletedProcess):
                        debug(f"Return Code: {res.returncode}")
                        debug(f"Stdout: {res.stdout}")
                        debug(f"Stderr: {res.stderr}")
                        if res.returncode != 0:
                            print(f"\n⚠️ {datetime.now():%Y-%m-%d %H:%M:%S} WARNING: backup of /data/adb may have failed or produced warnings.")
                    else:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to create a backup of /data/adb")
                        print("Aborting ...\n")
                        return -2

                    wx.Yield()
                    # check if backup got created.
                    print("\nChecking to see if backup file [/data/local/tmp/data_adb.tgz] got created ...")
                    res, unused = self.check_file("/data/local/tmp/data_adb.tgz")
                    if res != 1:
                        print("Aborting ...\n")
                        puml(":Failed to find /data/local/tmp/data_adb.tgz on the phone;<<#red>>\n}\n")
                        return -2

                    print(f"Pulling /data/local/tmp/data_adb.tgz from the phone to: {filename} ...")
                    res = self.pull_file("/data/local/tmp/data_adb.tgz", f"\"{filename}\"")
                    if res != 0:
                        print("Aborting ...\n")
                        puml(":Failed to pull /data/local/tmp/data_adb.tgz from the phone;<<#red>>\n}\n")
                        return -2
                except Exception as e:
                    traceback.print_exc()
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: In function data_adb_backup.")
                    return -1
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: data_adb_backup function is only available in adb mode on rooted devices.")
                return -1
            print("Backup completed.")
            return 0
        finally:
            res = self.delete("/data/local/tmp/data_adb.tgz", self.rooted or False)

    # ----------------------------------------------------------------------------
    #                               Method data_adb_restore
    # ----------------------------------------------------------------------------
    def data_adb_restore(self, filename):
        if self.true_mode == 'adb' and self.rooted:
            try:
                print(f"Pushing {filename} to /data/local/tmp/data_adb.tgz on the phone ...")
                res = self.push_file(filename, "/data/local/tmp/data_adb.tgz", True)
                if res != 0:
                    print("Aborting ...\n")
                    return -1

                # check if backup got created.
                print("\nChecking to see if backup file [/data/local/tmp/data_adb.tgz] got pushed ...")
                res, unused = self.check_file("/data/local/tmp/data_adb.tgz", True)
                if res != 1:
                    print("Aborting ...\n")
                    puml(":Failed to find /data/local/tmp/data_adb.tgz on the phone;<<#red>>\n}\n")
                    return -1

                print("Restoring a backup of /data/adb ...")
                theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'cd /; tar xvfz /data/local/tmp/data_adb.tgz --sparse\'\""
                res = run_shell(theCmd)
                # expect 0
                if res and isinstance(res, subprocess.CompletedProcess):
                    debug(f"Return Code: {res.returncode}")
                    debug(f"Stdout: {res.stdout}")
                    debug(f"Stderr: {res.stderr}")
                    if res.returncode == 0:
                        print("Restore completed.")
                        return 0
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to restore a backup of /data/adb.")
                print("Aborting ...\n")
                return -2
            except Exception as e:
                traceback.print_exc()
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: In function data_adb_restore.")
                print("Aborting ...\n")
                return -1
            finally:
                res = self.delete("/data/local/tmp/data_adb.tgz", self.rooted or False)
        else:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: data_adb_restore function is only available in adb mode on rooted devices.")
            return -1

    # ----------------------------------------------------------------------------
    #                               Method data_adb_clear
    # ----------------------------------------------------------------------------
    def data_adb_clear(self):
        if self.true_mode == 'adb' and self.rooted:
            try:
                print("Clearing the contents of /data/adb/ ...")
                theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'rm -rf /data/adb/*\'\""
                res = run_shell(theCmd)
                # expect 0
                if res and isinstance(res, subprocess.CompletedProcess):
                    debug(f"Return Code: {res.returncode}")
                    debug(f"Stdout: {res.stdout}")
                    debug(f"Stderr: {res.stderr}")
                    if res.returncode == 0:
                        print("Clearing completed.")
                        return 0
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to clear the contents of /data/adb/")
                print("Aborting ...\n")
                return -2
            except Exception as e:
                traceback.print_exc()
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: In function data_adb_clear.")
                return -1
        else:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: data_adb_clear function is only available in adb mode on rooted devices.")
            return -1

    # ----------------------------------------------------------------------------
    #                   Method create_magisk_backup (not used)
    # ----------------------------------------------------------------------------
    def create_magisk_backup(self, sha1 = None):
        if self.true_mode == 'adb' and self.rooted and sha1:
            try:
                print("Getting the current SHA1 from Magisk config ...")
                magisk_sha1 = self.magisk_sha1
                print(f"The Current SHA1 in Magisk config is: {magisk_sha1}")

                boot_img = os.path.join(get_boot_images_dir(), sha1, 'boot.img')
                if not os.path.exists(boot_img):
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: boot.img with SHA1 of {sha1} is not found.")
                    print("Aborting backup ...\n")
                    return -1
                # Transfer boot image to the device
                print(f"Transferring {boot_img} to the device in /data/local/tmp/stock_boot.img ...")

                res = self.push_file(f"{boot_img}", "/data/local/tmp/stock_boot.img")
                if res != 0:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not push {boot_img}")
                    return -1

                # copy stock_boot from /data/local/tmp folder
                print("Copying /data/local/tmp/stock_boot.img to /data/adb/magisk/stock_boot.img ...")
                theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'cp /data/adb/magisk/stock_boot.img /data/adb/magisk/stock_boot.img\'\""
                debug(theCmd)
                res = run_shell(theCmd)
                # expect ret 0
                if res and isinstance(res, subprocess.CompletedProcess):
                    debug(f"Return Code: {res.returncode}")
                    debug(f"Stdout: {res.stdout}")
                    debug(f"Stderr: {res.stderr}")
                    if res.returncode != 0:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error.")
                        print("Aborting Backup...\n")
                        return -1
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error.")
                    print("Aborting Backup...\n")
                    return -1

                # trigger run migration
                print("Triggering Magisk run_migration to create a Backup ...")
                res = self.run_magisk_migration(sha1)
                if res < 0:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Magisk backup failed.")
                    return -1

                # read config
                print("Getting the SHA1 from Magisk config again ...")
                magisk_sha1 = self.magisk_sha1
                print(f"SHA1 from Magisk config is: {magisk_sha1}")
                if sha1 != magisk_sha1:
                    print(f"Updating Magisk Config SHA1 to {sha1} to match the SHA1 of the source boot.img ...")
                    res = self.update_magisk_config(sha1)
                    if res == -1:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not update Magisk config")
                        return -1
                    else:
                        print(f"Magisk config successfully updated with SHA1: {sha1}")

                return 0
            except Exception as e:
                traceback.print_exc()
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Magisk backup failed.")
                return -1
            finally:
                res = self.delete("/data/local/tmp/stock_boot.img")
        return -1

    # ----------------------------------------------------------------------------
    #                               Method update_magisk_config
    # ----------------------------------------------------------------------------
    def update_magisk_config(self, sha1 = None):
        if self.true_mode != 'adb' or not self.rooted or not sha1:
            return -1
        try:
            magisk_config_path = self.magisk_config_path
            if magisk_config_path:
                print("Getting the current SHA1 from Magisk config ...")
                magisk_sha1 = self.magisk_sha1
                print(f"The Current SHA1 in Magisk config is: {magisk_sha1}")
                print(f"Changing Magisk config SHA1 to: {sha1} ...")
                theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'cd {magisk_config_path}; toybox sed -i \"s/{magisk_sha1}/{sha1}/g\" config\'\""
                res = run_shell(theCmd)
                if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                    # Read back to make sure it us updated
                    print("Getting back the SHA1 from Magisk config ...")
                    magisk_sha1 = self.magisk_sha1
                    print(f"SHA1 from Magisk config is: {magisk_sha1}")
                    if magisk_sha1 != sha1:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not update Magisk config")
                        return -1
                    else:
                        print(f"Magisk config successfully updated with SHA1: {sha1}")
                        return 0
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not update Magisk config")
                    return -1
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get Magisk config")
                return -1
        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get magisk sha1.")
            return -1

    # ----------------------------------------------------------------------------
    #                               Method delete
    # ----------------------------------------------------------------------------
    def delete(self, file_path: str, with_su = False, dir = False) -> int:
        """Method deletes a file on the device.

        Args:
            file_path:  Full file path
            with_su:    Perform the action as root (Default: False)
            dir:        Delete a directory instead of file (Default: False [file])

        Returns:
            0           if file is deleted or not found.
            -1          if an exception is raised.
        """
        flag = ''
        if dir:
            flag = 'r'
        if self.true_mode != 'adb':
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not delete {file_path}. Device is not in ADB mode.")
            return -1
        try:
            file_path = remove_quotes(file_path)
            theCmd = ''
            if with_su:
                if self.rooted:
                    debug(f"Deleting {file_path} from the device as root ...")
                    theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'rm -{flag}f \"{file_path}\"\'\""
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not delete {file_path}. Device is not rooted.")
            else:
                debug(f"Deleting {file_path} from the device ...")
                theCmd = f"\"{get_adb()}\" -s {self.id} shell rm -{flag}f \"{file_path}\""
            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess):
                debug(f"Returncode: {res.returncode}")
                debug(f"Stdout: {res.stdout}")
                debug(f"Stderr: {res.stderr}")
                if res.returncode == 0:
                    return 0
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not delete {file_path}")
            return -1
        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not delete {file_path}")
            return -1

    # ----------------------------------------------------------------------------
    #                               Method dump_partition
    # ----------------------------------------------------------------------------
    def dump_partition(self, file_path: str = '', slot: str = '', partition = '') -> int | tuple[int, str]:
        """Method dumps active boot / init_boot partition on device.

        Args:
            file_path:      Full file path (Default in: /data/local/tmp/ <boot | init_boot>)
            partition:      If specified, then the specified partition will be dumped, otherwise it will be boot on init_boot
            slot:           If slot is specified, then it will dump the specified slot instead of the active one. (Default: '')
                            The active slot selection only applies if partition is not specified.
                            If partition is specified, then the dump will be without the _slot, unless slot is also specified.

        Returns:
            0, dumped_path  if boot partition is dumped.
            -1, ''          if an exception is raised.
        """
        if self.true_mode != 'adb' and self.rooted:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not dump partition. Device must be in ADB mode and be rooted.")
            return -1, ''
        try:
            if partition == '':
                if slot not in ['a', 'b']:
                    slot = self.active_slot
                # decide on boot.img or init_boot.img
                if has_init_boot(self.hardware):
                    partition = 'init_boot'
                else:
                    partition = 'boot'
            if slot:
                partition = f"{partition}_{slot}"
            if not file_path:
                file_path = f"/data/local/tmp/{partition}.img"

            debug(f"Dumping partition to file: {file_path} ...")
            puml(f":Dump Partition;\nnote right:Partition: {partition};\n", True)
            theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'dd if={self.bootdevice_string}/{partition} of={file_path}\'\""
            debug(theCmd)
            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess):
                debug(f"Returncode: {res.returncode}")
                debug(f"Stdout: {res.stdout}")
                debug(f"Stderr: {res.stderr}")
                if res.returncode == 0:
                    return 0, file_path
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not dump the partition")
            return -1, ''
        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not dump the partition")
            return -1, ''

    # ----------------------------------------------------------------------------
    #                               Method su_cp_on_device
    # ----------------------------------------------------------------------------
    def su_cp_on_device(self, source: str, dest, quiet = False) -> int:
        """Method copies file as su from device to device.

        Args:
            source:     Source file path
            dest:       Destination file path

        Returns:
            0           if copy is successful.
            -1          if an exception is raised.
        """
        if self.true_mode != 'adb' or not self.rooted:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not copy. Device is not in ADB mode or is not rooted.")
            return -1
        try:
            source = remove_quotes(source)
            dest = remove_quotes(dest)
            debug(f"Copying {source} to {dest} ...")
            theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'cp \"{source}\" \"{dest}\";chmod 666 \"{dest}\"\'\""
            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess):
                debug(f"Returncode: {res.returncode}")
                debug(f"Stdout: {res.stdout}")
                debug(f"Stderr: {res.stderr}")
                if res.returncode == 0 and res.stderr == '':
                    return 0
            if not quiet:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not su cp.")
            return -1
        except Exception as e:
            traceback.print_exc()
            if not quiet:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not su cp.")
            return -1

    # ----------------------------------------------------------------------------
    #                               Method check_file
    # ----------------------------------------------------------------------------
    def check_file(self, file_path: str, with_su = False, verbose = True):
        """Method checks if a file exists on the device.

        Args:
            file_path:  Full file path
            with_su:    Perform the action as root (Default: False)
            verbose:    Print debug messages (Default: True)

        Returns:
            1,  matches       if file is found.
            0,  None          if file is not found.
            -1, None          if an exception is raised.
        """
        if self.true_mode != 'adb':
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not check {file_path}. Device is not in ADB mode.")
            return -1, None
        if not file_path or file_path.isspace():
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not check empty file path.")
            return -1, None
        try:
            file_path = remove_quotes(file_path)
            theCmd = ''
            if with_su:
                if self.rooted:
                    debug(f"Checking for {file_path} on the device as root ...")
                    theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'ls \"{file_path}\"\'\""
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not check {file_path}. Device is not rooted.")
            else:
                debug(f"Checking for {file_path} on the device ...")
                theCmd = f"\"{get_adb()}\" -s {self.id} shell ls \"{file_path}\""
            res = run_shell(theCmd, timeout=3)
            if res and isinstance(res, subprocess.CompletedProcess):
                # don't output debug when checking partitions as it's too verbose
                if not '/dev/block/' in file_path:
                    debug(f"Returncode: {res.returncode}")
                    debug(f"Stdout: {res.stdout}")
                    debug(f"Stderr: {res.stderr}")
                if  res.returncode == 0:
                    if "No such file or directory" not in f"{res.stdout} {res.stderr}":
                        if verbose:
                            print(f"File: {file_path} is found on the device.")
                        else:
                            debug(f"File: {file_path} is found on the device.")
                        return 1, res.stdout.strip()
                    else:
                        if verbose:
                            print(f"\n⚠️ {datetime.now():%Y-%m-%d %H:%M:%S} WARNING: Got returncode 0 but also file not found message.")
                        else:
                            debug(f"\n⚠️ {datetime.now():%Y-%m-%d %H:%M:%S} WARNING: Got returncode 0 but also file not found message.")
                        return 0, None
            if verbose:
                print(f"File: {file_path} is not found on the device.")
            else:
                debug(f"File: {file_path} is not found on the device.")
            return 0, None
        except Exception as e:
            traceback.print_exc()
            if verbose:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not check {file_path}")
            else:
                debug(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not check {file_path}")
            return -1, None

    # ----------------------------------------------------------------------------
    #                               Method create_dir
    # ----------------------------------------------------------------------------
    def create_dir(self, dir_path: str, with_su = False) -> int:
        """Method creates a directory on the device.

        Args:
            dir_path:   Full directory path
            with_su:    Perform the action as root (Default: False)

        Returns:
            0           if directory is created.
            -1          if an exception is raised.
        """
        if self.true_mode != 'adb':
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not check {dir_path}. Device is not in ADB mode.")
            return -1
        try:
            dir_path = remove_quotes(dir_path)
            theCmd = ''
            if with_su:
                if self.rooted:
                    debug(f"Creating directory {dir_path} on the device as root ...")
                    theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'mkdir -p \"{dir_path}\"\'\""
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not create directory {dir_path}. Device is not rooted.")
            else:
                debug(f"Creating directory {dir_path} on the device ...")
                theCmd = f"\"{get_adb()}\" -s {self.id} shell mkdir -p \"{dir_path}\""
            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess):
                debug(f"Returncode: {res.returncode}")
                debug(f"Stdout: {res.stdout}")
                debug(f"Stderr: {res.stderr}")
                if res.returncode == 0:
                    return 0
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not create directory: {dir_path}")
            return -1
        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not create directory: {dir_path}")
            return -1

    # ----------------------------------------------------------------------------
    #                               Method get_logcat
    # ----------------------------------------------------------------------------
    def get_logcat(self, filter: str, with_su = False) -> str | int:
        if self.true_mode != 'adb':
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get_logcat. Device is not in ADB mode.")
            return -1
        try:
            extra_options = ""
            if filter:
                extra_options = f" | grep -i {filter}"

            debug(f"Getting device logcat with filter [{filter}] ...")
            if with_su:
                if self.rooted:
                    theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'logcat -d {extra_options} \'\""
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get logcat as root. Device is not rooted.")
                    return -1
            else:
                theCmd = f"\"{get_adb()}\" -s {self.id} shell \"logcat -d {extra_options} \""
            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess):
                return f"{res.stdout}\n{res.stderr}"
            return -1
        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get logcat")
            return -1

    # ----------------------------------------------------------------------------
    #                               Method file_content
    # ----------------------------------------------------------------------------
    def file_content(self, file_path: str, with_su = False, verbose = True) -> str | int:
        """Method cats the file content.

        Args:
            file_path:  Full file path
            with_su:    Perform the action as root (Default: False)

        Returns:
            filecontent if it exists
            -1          if an exception is raised.
        """
        if self.true_mode != 'adb':
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get file content of {file_path}. Device is not in ADB mode.")
            return -1
        try:
            file_path = remove_quotes(file_path)
            theCmd = ''
            if with_su:
                if self.rooted:
                    debug(f"Getting file content of {file_path} on the device as root ...")
                    theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'cat \"{file_path}\"\'\""
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get file content of {file_path}. Device is not rooted.")
            else:
                debug(f"Getting file content of {file_path} on the device ...")
                theCmd = f"\"{get_adb()}\" -s {self.id} shell cat \"{file_path}\""
            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess):
                debug(f"Returncode: {res.returncode}")
                debug(f"Stdout: {res.stdout}")
                debug(f"Stderr: {res.stderr}")
                if res.returncode == 0:
                    return res.stdout
            if verbose:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get file content: {file_path} or file does not exist.")
            else:
                debug(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get file content: {file_path} or file does not exist.")
            return -1
        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get file content: {file_path}")
            return -1

    # ----------------------------------------------------------------------------
    #                               Method push_file
    # ----------------------------------------------------------------------------
    def push_file(self, local_file: str, file_path: str, with_su = False) -> int:
        """
            Pushes a file to the device.

            Args:
                local_file (str): Local file path.
                file_path (str): Full file path on the device.
                with_su (bool, optional): Perform the action as root. Defaults to False.

            Returns:
                int: 0 if the file is pushed, -1 if an exception is raised.

            Raises:
                None

            Example:
                ```python
                phone = Phone()
                result = phone.push_file("local_file.txt", "/data/files/file.txt", with_su=True)
                print(result)
                ```
        """
        if self.true_mode != 'adb':
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not push {file_path}. Device is not in ADB mode.")
            return -1
        remote_file = ''
        try:
            local_file = remove_quotes(local_file)
            file_path = remove_quotes(file_path)
            if with_su:
                if self.rooted:
                    debug(f"Pushing local file as root: {local_file} to the device: {file_path} ...")
                    filename = os.path.basename(urlparse(local_file).path)
                    remote_file = f"\"/data/local/tmp/{filename}\""
                    res = self.push_file(local_file, remote_file, with_su=False)
                    if res != 0:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not push {local_file}")
                        return -1
                    res = self.su_cp_on_device(remote_file, file_path)
                    if res != 0:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not copy {remote_file}")
                        return -1
                    return 0
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not copy to {file_path}. Device is not rooted.")
                    return -1
            else:
                debug(f"Pushing local file: {local_file} to the device: {file_path} ...")
                theCmd = f"\"{get_adb()}\" -s {self.id} push \"{local_file}\" \"{file_path}\""
                res = run_shell(theCmd)
                if res and isinstance(res, subprocess.CompletedProcess):
                    debug(f"Returncode: {res.returncode}")
                    debug(f"Stdout: {res.stdout}")
                    debug(f"Stderr: {res.stderr}")
                    if res.returncode == 0:
                        return 0
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not push {file_path}")
            return -1
        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not push {file_path}")
            return -1
        finally:
            if with_su and remote_file:
                res = self.delete(remote_file, with_su=True)

    # ----------------------------------------------------------------------------
    #                               Method pull_file
    # ----------------------------------------------------------------------------
    def pull_file(self, remote_file: str, local_file: str, with_su = False, quiet = False) -> int:
        """Method pulls a file from the device.

        Args:
            remote_file:    Full file path on the device
            local_file:     Local file path.
            with_su:        Perform the action as root (Default: False)

        Returns:
            0               if file is pulled.
            -1              if an exception is raised.
        """
        if self.true_mode != 'adb':
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not pull {remote_file}. Device is not in ADB mode.")
            return -1
        temp_remote_file = ''
        try:
            remote_file = remove_quotes(remote_file)
            local_file = remove_quotes(local_file)
            if with_su:
                if self.rooted:
                    filename = os.path.basename(urlparse(remote_file).path)
                    temp_remote_file = f"/data/local/tmp/{filename}"
                    # delete the remote target file first
                    res = self.delete(temp_remote_file, with_su=True)
                    if res != 0:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not delete {temp_remote_file}.")
                        return -1
                    res = self.su_cp_on_device(source=remote_file, dest=temp_remote_file, quiet=quiet)
                    if res != 0:
                        if not quiet:
                            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not copy {remote_file} to {temp_remote_file}. Perhaps the file does not exist.")
                        return -1
                    else:
                        remote_file = temp_remote_file
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not pull {remote_file}. Device is not rooted.")
                    return -1

            # delete local file if it exists
            if os.path.exists(local_file):
                debug(f"Deleting local file: {local_file} ...")
                os.remove(local_file)
            debug(f"Pulling remote file: {remote_file} from the device to: {local_file} ...")
            theCmd = f"\"{get_adb()}\" -s {self.id} pull \"{remote_file}\" \"{local_file}\""
            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess):
                debug(f"Returncode: {res.returncode}")
                debug(f"Stdout: {res.stdout}")
                debug(f"Stderr: {res.stderr}")
                if res.returncode == 0:
                    return 0
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not pull {remote_file}")
            return -1
        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not pull {remote_file}")
            return -1
        finally:
            if with_su and temp_remote_file:
                res = self.delete(temp_remote_file, with_su=True)

    # ----------------------------------------------------------------------------
    #                               Method set_file_permissions
    # ----------------------------------------------------------------------------
    def set_file_permissions(self, file_path: str, permissions: str = "755", with_su = False) -> int:
        """Method sets file permissions on the device.

        Args:
            permissions:    Permissions. (Default 755)
            file_path:      Full file path on the device
            with_su:        Perform the action as root (Default: False)

        Returns:
            0               On Success.
            -1              if an exception is raised.
        """
        if self.true_mode != 'adb':
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not set permissions on {file_path}. Device is not in ADB mode.")
            return -1
        try:
            file_path = remove_quotes(file_path)
            theCmd = ''
            if with_su:
                if self.rooted:
                    debug(f"Setting permissions {permissions} on {file_path} as root ...")
                    theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'chmod {permissions} \"{file_path}\"\'\""
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not set permissions on {file_path}. Device is not rooted.")
            else:
                debug(f"Setting permissions {permissions} on {file_path} on the device ...")
                theCmd = f"\"{get_adb()}\" -s {self.id} shell chmod {permissions} \"{file_path}\""
            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess):
                debug(f"Returncode: {res.returncode}")
                debug(f"Stdout: {res.stdout}")
                debug(f"Stderr: {res.stderr}")
                if res.returncode == 0:
                    return 0
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not set permission on {file_path}")
            return -1
        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not set permission on {file_path}")
            return -1

    # ----------------------------------------------------------------------------
    #                               Method push_aapt2
    # ----------------------------------------------------------------------------
    def push_aapt2(self, file_path="/data/local/tmp/aapt2", force=False) -> int:
        """Method pushes aapt2 binary to the device (skips push if already present with matching size)."""
        try:
            path_to_aapt2 = os.path.join(get_bundle_dir(), 'bin', f"aapt2_{self.architecture}")
            if not os.path.exists(path_to_aapt2):
                return -1
            if not force:
                if self._aapt2_pushed and file_path == "/data/local/tmp/aapt2":
                    return 0
                adb_path = get_adb()
                if adb_path:
                    local_size = os.path.getsize(path_to_aapt2)
                    check_cmd = f"[ -x {shlex.quote(file_path)} ] && stat -c %s {shlex.quote(file_path)} 2>/dev/null"
                    chk = run_cmd([adb_path, '-s', self.id, 'shell', check_cmd], timeout=5)
                    if chk and chk.returncode == 0 and (chk.stdout or '').strip() == str(local_size):
                        if file_path == "/data/local/tmp/aapt2":
                            self._aapt2_pushed = True
                        return 0

            adb_path = get_adb()
            if adb_path:
                res = run_cmd([adb_path, '-s', self.id, 'push', path_to_aapt2, file_path], timeout=20)
                if not res or res.returncode != 0:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not push {file_path}")
                    return -1
                res2 = run_cmd([adb_path, '-s', self.id, 'shell', 'chmod', '755', file_path], timeout=5)
                if not res2 or res2.returncode != 0:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not set permission on {file_path}")
                    return -1
                if file_path == "/data/local/tmp/aapt2":
                    self._aapt2_pushed = True
                return 0
            return -1
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while pushing aapt.")
            puml(":Encountered an error while pushing appt.;<<#red>>\n")
            traceback.print_exc()
            return -1

    # ----------------------------------------------------------------------------
    #                               Method push_pluck
    # ----------------------------------------------------------------------------
    def push_pluck(self, file_path="/data/local/tmp/pluck-android-arm64", quiet=False) -> int:
        """Method pushes pluck binary to the device."""
        try:
            path_to_pluck = os.path.join(get_bundle_dir(), 'bin', "pluck-android-arm64")
            adb_path = get_adb()
            if not adb_path or not os.path.exists(path_to_pluck):
                return -1
            res = run_cmd([adb_path, '-s', self.id, 'push', path_to_pluck, file_path], timeout=20, quiet=quiet)
            if not res or res.returncode != 0:
                if not quiet:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not push {file_path}")
                return -1
            res2 = run_cmd([adb_path, '-s', self.id, 'shell', 'chmod', '755', file_path], timeout=5, quiet=quiet)
            if not res2 or res2.returncode != 0:
                if not quiet:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not set permission on {file_path}")
                return -1
            return 0
        except Exception as e:
            if not quiet:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while pushing pluck.")
                puml(":Encountered an error while pushing pluck;<<#red>>\n")
                traceback.print_exc()
            return -1

    # ----------------------------------------------------------------------------
    #                               Method push_avbctl
    # ----------------------------------------------------------------------------
    def push_avbctl(self, file_path = "/data/local/tmp/avbctl") -> int:
        """Method pushes avbctl binary to the device.

        Args:
            file_path:      Full file path on the device (Default: /data/local/tmp/avbctl)

        Returns:
            0               On Success.
            -1              if an exception is raised.
        """
        try:
            # Transfer extraction script to the phone
            if self.architecture in ['armeabi-v7a', 'arm64-v8a']:
                path_to_avbctl = os.path.join(get_bundle_dir(),'bin', 'avbctl')
                res = self.push_file(f"{path_to_avbctl}", f"{file_path}")
                if res != 0:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not push {file_path}")
                    return -1
                # set the permissions.
                res = self.set_file_permissions(f"{file_path}", "755")
                if res != 0:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not set permission on {file_path}")
                    return -1
                return 0
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: avbctl is not available for device architecture: {self.architecture}")
                return -1
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while pushing avbctl")
            puml(":Encountered an error while pushing avbctl;<<#red>>\n")
            traceback.print_exc()
            return -1

    # ----------------------------------------------------------------------------
    #                               Method push_update_engine_client
    # ----------------------------------------------------------------------------
    def push_update_engine_client(self, local_filename = 'update_engine_client_r72', file_path = "/data/local/tmp/update_engine_client") -> int:
        try:
            # Transfer extraction script to the phone
            if self.architecture in ['armeabi-v7a', 'arm64-v8a']:
                path_to_update_engine_client = os.path.join(get_bundle_dir(),'bin', local_filename)
                res = self.push_file(f"{path_to_update_engine_client}", f"{file_path}")
                if res != 0:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not push {file_path}")
                    return -1
                # set the permissions.
                res = self.set_file_permissions(f"{file_path}", "755")
                if res != 0:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not set permission on {file_path}")
                    return -1
                return 0
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: update_engine_client is not available for device architecture: {self.architecture}")
                return -1
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while pushing update_engine_client")
            puml(":Encountered an error while pushing update_engine_client;<<#red>>\n")
            traceback.print_exc()
            return -1

    # ----------------------------------------------------------------------------
    #                               Method get_package_path
    # ----------------------------------------------------------------------------
    def get_package_path(self, pkg: str, check_details = True) -> str | int:
        """Method gets a package's apk path on device.

        Args:
            pkg:        Package

        Returns:
            pkg_path    on success returns package apk path.
            -1          if an exception is raised.
        """
        if self.true_mode != 'adb':
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get package {pkg} path. Device is not in ADB mode.")
            return -1
        try:
            print(f"Getting package {pkg} path on the device ...")
            theCmd = f"\"{get_adb()}\" -s {self.id} shell pm path {pkg}"
            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                pkg_path = ''
                with contextlib.suppress(Exception):
                    pkg_path = res.stdout.split('\n')[0]
                    pkg_path = pkg_path.split(':')[1]
                    print(f"Package Path is: {pkg_path}")
                return pkg_path
            else:
                details = ''
                if check_details:
                    details, pkg_path = self.get_package_details(pkg)
                    if pkg_path:
                        print(f"Package Path is: {pkg_path}")
                        return pkg_path
                print(f"\n⚠️ {datetime.now():%Y-%m-%d %H:%M:%S} WARNING: Could not get package {pkg} path.")
                print(f"{details}")
                return -1
        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get package {pkg} path.")
            return -1

    # ----------------------------------------------------------------------------
    #                               Method get_package_label
    # ----------------------------------------------------------------------------
    def get_package_label(self, pkg: str, pkg_path = '') -> str | tuple[str, str] | tuple[int, int]:
        """Method package label (App name) given a package name.

        Args:
            pkg:        Package
            pkg_path:   Package APK path, if provided, the Method skips figuring it out (faster). Default ''

        Returns:
            label, icon on success returns label (App name) and Icon path.
            -1          if an exception is raised.
        """
        if self.true_mode != 'adb':
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get package {pkg} label. Device is not in ADB mode.")
            return -1, -1
        print()
        try:
            if pkg_path == '':
                pkg_path = self.get_package_path(f"{pkg}", True)
                if pkg_path == -1:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get package {pkg} label.")
                    return -1, -1
                print(f"    Package Path: {pkg_path}")
            pkg_label = ''
            pkg_icon = ''
            print(f"Getting package {pkg} label from the device ...")
            theCmd = f"\"{get_adb()}\" -s {self.id} shell \"/data/local/tmp/aapt2 d badging {pkg_path} | grep 'application: label='\""
            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                # print(res.stdout)
                regex = re.compile("application: label='(.*)' icon='(.*)'")
                m = re.findall(regex, res.stdout)
                if m:
                    pkg_label = f"{m[0][0]}"
                    pkg_icon = f"{m[0][1]}"
                print(f"{pkg} label is: {pkg_label}")
                return pkg_label, pkg_icon
            elif res.stderr.startswith("ERROR getting 'android:icon'"):
                # try another way
                theCmd = f"\"{get_adb()}\" -s {self.id} shell \"/data/local/tmp/aapt2 d badging {pkg_path} | grep 'application-label:'\""
                res = run_shell(theCmd)
                # print(res.stdout)
                regex = re.compile("application-label:'(.*)'")
                m = re.findall(regex, res.stdout)
                if m:
                    pkg_label = f"{m[0]}"
                print(f"{pkg} label is: {pkg_label}")
                return pkg_label, ''
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get package {pkg} label.")
                print(f"Return Code: {res.returncode}")
                print(f"Stdout: {res.stdout}")
                print(f"Stderr: {res.stderr}")
                return -1, -1
        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get package {pkg} label.")
            return -1, -1

    # ----------------------------------------------------------------------------
    #                               Method get_package_permissions
    # ----------------------------------------------------------------------------
    def get_package_permissions(self, pkg: str, pkg_path = '') -> str | int | tuple[int, int]:
        """Method package permissions (App name) given a package name.

        Args:
            pkg:        Package
            pkg_path:   Package APK path, if provided, the Method skips figuring it out (faster). Default ''

        Returns:
            permissions on success.
            -1          if an exception is raised.
        """
        if self.true_mode != 'adb':
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get package {pkg} permissions. Device is not in ADB mode.")
            return -1, -1
        print()
        try:
            if pkg_path == '':
                pkg_path = self.get_package_path(f"{pkg}", True)
                if pkg_path == -1:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get package {pkg} permissions.")
                    return -1, -1
                debug(f"    Package Path: {pkg_path}")
            print(f"Getting package {pkg} permissions from the device ...")
            theCmd = f"\"{get_adb()}\" -s {self.id} shell \"/data/local/tmp/aapt2 d permissions {pkg_path}\""
            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                return res.stdout
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get package {pkg} permissions.")
                print(f"Return Code: {res.returncode}")
                print(f"Stdout: {res.stdout}")
                print(f"Stderr: {res.stderr}")
                return -1
        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get package {pkg} permissions.")
            return -1

    # ----------------------------------------------------------------------------
    #                               Method uiautomator_dump
    # ----------------------------------------------------------------------------
    def uiautomator_dump(self, path: str):
        if self.true_mode != 'adb':
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not uiautomator dump. Device is not in ADB mode.")
            return -1
        try:
            print(f"uiautomator dump {path} path on the device ...")
            theCmd = f"\"{get_adb()}\" -s {self.id} shell uiautomator dump {path}"
            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0 and res.stderr == '':
                return path
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: uiautomator dump failed.")
            print(res.stderr)
            return -1
        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: not uiautomator dump.")
            return -1

    # ----------------------------------------------------------------------------
    #                               Method click
    # ----------------------------------------------------------------------------
    def click(self, coords):
        if self.true_mode != 'adb':
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not tap. Device is not in ADB mode.")
            return -1
        if coords is None or coords == '' or coords == -1:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not tap. Coordinates are [{coords}]")
            return -1
        try:
            print(f"tap {coords} on the device ...")
            theCmd = f"\"{get_adb()}\" -s {self.id} shell input tap {coords}"
            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                return 0
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: tap failed.")
            print(res.stderr)
            return -1
        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: tap failed.")
            return -1

    # ----------------------------------------------------------------------------
    #                               Method swipe
    # ----------------------------------------------------------------------------
    def swipe(self, coords):
        if self.true_mode != 'adb':
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not swipe. Device is not in ADB mode.")
            return -1
        if coords is None or coords == '' or coords == -1:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not swipe. Coordinates are [{coords}]")
            return -1
        try:
            # Convert coordinates to integers
            int_coords = ' '.join(map(lambda x: str(int(float(x))), coords.split()))
            print(f"swipe {int_coords} on the device ...")
            theCmd = f"\"{get_adb()}\" -s {self.id} shell input swipe {int_coords}"
            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                return 0
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: swipe failed.")
            print(res.stderr)
            return -1
        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: swipe failed.")
            return -1

    # ----------------------------------------------------------------------------
    #                               property magisk_app_version
    # ----------------------------------------------------------------------------
    @property
    def magisk_app_version(self):
        if self._magisk_app_version is None and self.true_mode == 'adb' and get_rooting_app_package('magisk'):
            self._magisk_app_version, self._magisk_app_version_code = self.get_app_version(get_rooting_app_package('magisk'))
        return self._magisk_app_version

    # ----------------------------------------------------------------------------
    #                               property ksu_app_version
    # ----------------------------------------------------------------------------
    @property
    def ksu_app_version(self):
        if self._ksu_app_version is None and self.true_mode == 'adb':
            self._ksu_app_version, self._ksu_app_version_code = self.get_app_version(get_rooting_app_package('kernelsu'))
        return self._ksu_app_version

    # ----------------------------------------------------------------------------
    #                               property ksu_next_app_version
    # ----------------------------------------------------------------------------
    @property
    def ksu_next_app_version(self):
        if self._ksu_next_app_version is None and self.true_mode == 'adb':
            self._ksu_next_app_version, self._ksu_next_app_version_code = self.get_app_version(get_rooting_app_package('ksu_next'))
        return self._ksu_next_app_version

    # ----------------------------------------------------------------------------
    #                               property sukisu_app_version
    # ----------------------------------------------------------------------------
    @property
    def sukisu_app_version(self):
        if self._sukisu_app_version is None and self.true_mode == 'adb':
            self._sukisu_app_version = ''
            self._sukisu_app_version_code = ''
            for pkg in get_rooting_app_package_candidates('sukisu'):
                ver, ver_code = self.get_app_version(pkg)
                if ver or ver_code:
                    self._sukisu_package = pkg
                    self._sukisu_app_version = ver
                    self._sukisu_app_version_code = ver_code
                    break
        return self._sukisu_app_version

    # ----------------------------------------------------------------------------
    #                               property wild_ksu_app_version
    # ----------------------------------------------------------------------------
    @property
    def wild_ksu_app_version(self):
        if self._wild_ksu_app_version is None and self.true_mode == 'adb':
            self._wild_ksu_app_version, self._wild_ksu_app_version_code = self.get_app_version(get_rooting_app_package('wild_ksu'))
        return self._wild_ksu_app_version

    # ----------------------------------------------------------------------------
    #                               property bakasu_app_version
    # ----------------------------------------------------------------------------
    @property
    def bakasu_app_version(self):
        if self._bakasu_app_version is None and self.true_mode == 'adb':
            self._bakasu_app_version = ''
            self._bakasu_app_version_code = ''
            for pkg in get_rooting_app_package_candidates('bakasu'):
                ver, ver_code = self.get_app_version(pkg)
                if ver or ver_code:
                    self._bakasu_package = pkg
                    self._bakasu_app_version = ver
                    self._bakasu_app_version_code = ver_code
                    break
        return self._bakasu_app_version

    # ----------------------------------------------------------------------------
    #                               property apatch_app_version
    # ----------------------------------------------------------------------------
    @property
    def apatch_app_version(self):
        if self._apatch_app_version is None and self.true_mode == 'adb':
            self._apatch_app_version, self._apatch_app_version_code = self.get_app_version(get_rooting_app_package('apatch'))
        return self._apatch_app_version

    # ----------------------------------------------------------------------------
    #                               property apatch_next_app_version
    # ----------------------------------------------------------------------------
    @property
    def apatch_next_app_version(self):
        if self._apatch_next_app_version is None and self.true_mode == 'adb':
            self._apatch_next_app_version, self._apatch_next_app_version_code = self.get_app_version(get_rooting_app_package('apatch_next'))
        return self._apatch_next_app_version

    # ----------------------------------------------------------------------------
    #                               property config_kallsyms
    # ----------------------------------------------------------------------------
    @property
    def config_kallsyms(self):
        if self._config_kallsyms is None and self.true_mode == 'adb':
            self._config_kallsyms = self.get_config_kallsyms()
        return self._config_kallsyms

    # ----------------------------------------------------------------------------
    #                               method get_config_kallsyms
    # ----------------------------------------------------------------------------
    def get_config_kallsyms(self):
        if self.true_mode != 'adb':
            return
        try:
            theCmd = f"\"{get_adb()}\" -s {self.id} shell \"zcat /proc/config.gz | grep -w CONFIG_KALLSYMS\""
            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                return res.stdout.strip('\n')
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: when getting config_kallsyms")
                print(f"Return Code: {res.returncode}")
                print(f"Stdout: {res.stdout}")
                print(f"Stderr: {res.stderr}")
                return ''
        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get config_kallsyms")
            puml(":ERROR: Could not get config_kallsyms;<<#red>>\n", True)
            return ''

    # ----------------------------------------------------------------------------
    #                               property config_kallsyms_all
    # ----------------------------------------------------------------------------
    @property
    def config_kallsyms_all(self):
        if self._config_kallsyms_all is None and self.true_mode == 'adb':
            self._config_kallsyms_all = self.get_config_kallsyms_all()
        return self._config_kallsyms_all

    # ----------------------------------------------------------------------------
    #                               method get_config_kallsyms_all
    # ----------------------------------------------------------------------------
    def get_config_kallsyms_all(self):
        if self.true_mode != 'adb':
            return
        try:
            theCmd = f"\"{get_adb()}\" -s {self.id} shell \"zcat /proc/config.gz | grep -w CONFIG_KALLSYMS_ALL\""
            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                return res.stdout.strip('\n')
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: when getting config_kallsyms")
                print(f"Return Code: {res.returncode}")
                print(f"Stdout: {res.stdout}")
                print(f"Stderr: {res.stderr}")
                return ''
        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get config_kallsyms_all")
            puml(":ERROR: Could not get config_kallsyms_all;<<#red>>\n", True)
            return ''

    # ----------------------------------------------------------------------------
    #                               method app_version
    # ----------------------------------------------------------------------------
    def get_app_version(self, pkg):
        version = ''
        versionCode = ''
        if pkg and self.true_mode == 'adb':
            try:
                theCmd = f"\"{get_adb()}\" -s {self.id} shell dumpsys package {pkg}"
                res = run_shell(theCmd)
                data = res.stdout.split('\n')
                for line in data:
                    if re.search('versionCode', line):
                        versionCode = line.split('=')
                        versionCode = versionCode[1]
                        versionCode = versionCode.split(' ')
                        versionCode = versionCode[0]
                    if re.search('versionName', line):
                        version = line.split('=')
                        version = version[1]
            except Exception:
                return '', ''
        # return version, versionCode
        if version == '' and versionCode == '':
            return '', ''
        return f"{str(version)}:{str(versionCode)}", versionCode

    # ----------------------------------------------------------------------------
    #                method get_rooting_app_packages_info
    # ----------------------------------------------------------------------------
    def get_rooting_app_packages_info(self, refresh=False):
        if self.true_mode != 'adb':
            return None
        if not refresh and self._rooting_app_packages_info is not None:
            return self._rooting_app_packages_info

        # Look up the current package name of each app in rooting_app_packages.
        packages = {}
        rt = sys.modules.get('runtime')
        if rt is not None and getattr(rt, '_rooting_app_packages', None):
            try:
                packages = dict(rt._rooting_app_packages or {})
            except Exception:
                packages = {}
        if not packages and '_rooting_app_packages' in globals():
            try:
                packages = dict(globals().get('_rooting_app_packages') or {})
            except Exception:
                packages = {}
        if not packages:
            known_keys = ['magisk', 'kernelsu', 'ksu_next', 'sukisu', 'wild_ksu', 'bakasu', 'apatch', 'apatch_next']
            for key in known_keys:
                try:
                    pkg = get_rooting_app_package(key)
                except Exception:
                    pkg = ''
                if pkg:
                    packages[key] = pkg

        if not packages:
            return RootingAppsInfo()

        result = RootingAppsInfo()
        for key, pkg in packages.items():
            result[key] = RootingAppInfo({
                'key': key,
                'package': pkg,
                'installed': False,
                'name': pkg,
                'version': '',
                'version_code': '',
                'app_name': pkg,
            })

        try:
            # Best-effort push of aapt2 (smartly skipped if already present with matching size).
            with contextlib.suppress(Exception):
                if getattr(self, 'architecture', None) and callable(globals().get('get_bundle_dir')):
                    self.push_aapt2()

            adb_path = get_adb()
            if not adb_path:
                return result

            # Run a single inline shell script over stdin (no temp file push/rm):
            # 1) Query all packages once via `pm list packages -f`
            # 2) For each matching rooting app, run `aapt2 d badging` ONCE (fallback to dumpsys only if needed)
            script_lines = [
                '__pf_all=$(pm list packages -f 2>/dev/null)',
            ]
            for key, pkg in packages.items():
                candidates = get_rooting_app_package_candidates(key)
                if pkg and pkg not in candidates:
                    candidates.insert(0, pkg)
                if not candidates:
                    continue
                q_key = shlex.quote(key)
                q_default_pkg = shlex.quote(pkg or candidates[0])
                script_lines.append('__pf_path=""')
                script_lines.append(f'__pf_pkg={q_default_pkg}')
                for cand_pkg in candidates:
                    q_cand = shlex.quote(cand_pkg)
                    script_lines.extend([
                        f'if [ -z "$__pf_path" ]; then',
                        f'  __pf_line=$(printf "%s\\n" "$__pf_all" | grep -F "={cand_pkg}" | grep -E "={re.escape(cand_pkg)}$" | head -n 1)',
                        f'  if [ -n "$__pf_line" ]; then __pf_path=${{__pf_line#package:}}; __pf_path=${{__pf_path%={cand_pkg}}}; fi',
                        f'  if [ -z "$__pf_path" ]; then __pf_path=$(pm path {q_cand} 2>/dev/null | sed -n "s/^package://p" | head -n 1); fi',
                        f'  if [ -n "$__pf_path" ]; then __pf_pkg={q_cand}; fi',
                        f'fi',
                    ])
                script_lines.extend([
                    f'if [ -n "$__pf_path" ]; then',
                    f'  printf "__PF_APP_START__|%s|%s|1\\n" {q_key} "$__pf_pkg"',
                    f'  if [ -x /data/local/tmp/aapt2 ]; then',
                    f'    /data/local/tmp/aapt2 d badging "$__pf_path" 2>/dev/null | grep -E "^(package:|application:|application-label:)"',
                    f'  else',
                    f'    dumpsys package "$__pf_pkg" 2>/dev/null | grep -E "versionName=|versionCode=" | head -n 4',
                    f'  fi',
                    f'else',
                    f'  printf "__PF_APP_START__|%s|%s|0\\n" {q_key} {q_default_pkg}',
                    f'fi',
                ])
            script_lines.append('exit 0')
            script_text = '\n'.join(script_lines) + '\n'

            proc = run_cmd(
                [adb_path, '-s', self.id, 'shell', 'sh'],
                input_data=script_text,
                encoding='utf-8',
                timeout=20,
            )
            stdout = getattr(proc, 'stdout', '') or ''

            current_key = None
            for raw_line in stdout.splitlines():
                line = raw_line.strip()
                if not line:
                    continue
                if line.startswith('__PF_APP_START__|'):
                    parts = line.split('|')
                    if len(parts) >= 4 and parts[1] in result:
                        current_key = parts[1]
                        matched_pkg = parts[2].strip()
                        is_installed = (parts[3].strip() == '1')
                        result[current_key]['installed'] = is_installed
                        if matched_pkg:
                            result[current_key]['package'] = matched_pkg
                            if is_installed:
                                result[current_key]['name'] = matched_pkg
                                result[current_key]['app_name'] = matched_pkg
                        if current_key == 'sukisu':
                            self._sukisu_package = matched_pkg if is_installed else None
                        elif current_key == 'bakasu':
                            self._bakasu_package = matched_pkg if is_installed else None
                    else:
                        current_key = None
                    continue
                if not current_key or not result[current_key]['installed']:
                    continue

                entry = result[current_key]
                if line.startswith('package:'):
                    m_vc = re.search(r"versionCode='([^']*)'", line)
                    m_vn = re.search(r"versionName='([^']*)'", line)
                    if m_vn and m_vn.group(1):
                        entry['version'] = m_vn.group(1)
                    if m_vc and m_vc.group(1):
                        entry['version_code'] = m_vc.group(1)
                elif line.startswith('application-label:'):
                    m_lbl = re.search(r"application-label:'([^']*)'", line)
                    if m_lbl and m_lbl.group(1):
                        entry['name'] = m_lbl.group(1)
                        entry['app_name'] = m_lbl.group(1)
                elif line.startswith('application:'):
                    if entry['name'] == entry['package']:
                        m_lbl = re.search(r"label='([^']*)'", line)
                        if m_lbl and m_lbl.group(1):
                            entry['name'] = m_lbl.group(1)
                            entry['app_name'] = m_lbl.group(1)
                elif 'versionName=' in line and not entry['version']:
                    entry['version'] = line.split('versionName=', 1)[1].strip()
                elif 'versionCode=' in line and not entry['version_code']:
                    entry['version_code'] = line.split('versionCode=', 1)[1].strip().split()[0]

            # Populate cached app version properties so Main.py avoids duplicate dumpsys calls
            app_cache_map = {
                'magisk': ('_magisk_app_version', '_magisk_app_version_code'),
                'kernelsu': ('_ksu_app_version', '_ksu_app_version_code'),
                'ksu_next': ('_ksu_next_app_version', '_ksu_next_app_version_code'),
                'sukisu': ('_sukisu_app_version', '_sukisu_app_version_code'),
                'wild_ksu': ('_wild_ksu_app_version', '_wild_ksu_app_version_code'),
                'bakasu': ('_bakasu_app_version', '_bakasu_app_version_code'),
                'apatch': ('_apatch_app_version', '_apatch_app_version_code'),
                'apatch_next': ('_apatch_next_app_version', '_apatch_next_app_version_code'),
            }
            for k, (ver_attr, code_attr) in app_cache_map.items():
                if k in result:
                    info = result[k]
                    if info.get('installed') and (info.get('version') or info.get('version_code')):
                        setattr(self, ver_attr, f"{info.get('version', '')}:{info.get('version_code', '')}")
                        setattr(self, code_attr, info.get('version_code', ''))
                    else:
                        setattr(self, ver_attr, '')
                        setattr(self, code_attr, '')

            self._rooting_app_packages_info = result
        except Exception:
            traceback.print_exc()

        return result

    # ----------------------------------------------------------------------------
    #                               property magisk_app_version_code
    # ----------------------------------------------------------------------------
    @property
    def magisk_app_version_code(self):
        if self._magisk_app_version_code is None:
            return ''
        else:
            return self._magisk_app_version_code

    # ----------------------------------------------------------------------------
    #                               property apatch_app_version_code
    # ----------------------------------------------------------------------------
    @property
    def apatch_app_version_code(self):
        if self._apatch_app_version_code is None:
            return ''
        else:
            return self._apatch_app_version_code

    # ----------------------------------------------------------------------------
    #                               property apatch_next_app_version_code
    # ----------------------------------------------------------------------------
    @property
    def apatch_next_app_version_code(self):
        if self._apatch_next_app_version_code is None:
            return ''
        else:
            return self._apatch_next_app_version_code

    # ----------------------------------------------------------------------------
    #                               property ksu_app_version_code
    # ----------------------------------------------------------------------------
    @property
    def ksu_app_version_code(self):
        if self._ksu_app_version_code is None:
            return ''
        else:
            return self._ksu_app_version_code

    # ----------------------------------------------------------------------------
    #                               property ksu_next_app_version_code
    # ----------------------------------------------------------------------------
    @property
    def ksu_next_app_version_code(self):
        if self._ksu_next_app_version_code is None:
            return ''
        else:
            return self._ksu_next_app_version_code

    # ----------------------------------------------------------------------------
    #                               property sukisu_app_version_code
    # ----------------------------------------------------------------------------
    @property
    def sukisu_app_version_code(self):
        if self._sukisu_app_version_code is None:
            return ''
        else:
            return self._sukisu_app_version_code

    # ----------------------------------------------------------------------------
    #                               property wild_ksu_app_version_code
    # ----------------------------------------------------------------------------
    @property
    def wild_ksu_app_version_code(self):
        if self._wild_ksu_app_version_code is None:
            return ''
        else:
            return self._wild_ksu_app_version_code

    # ----------------------------------------------------------------------------
    #                               property bakasu_app_version_code
    # ----------------------------------------------------------------------------
    @property
    def bakasu_app_version_code(self):
        if self._bakasu_app_version_code is None:
            return ''
        else:
            return self._bakasu_app_version_code

    # ----------------------------------------------------------------------------
    #                               Method get_uncached_magisk_app_version
    # ----------------------------------------------------------------------------
    def get_uncached_magisk_app_version(self):
        self._magisk_app_version = None
        return self.magisk_app_version

    # ----------------------------------------------------------------------------
    #                               Method get_uncached_ksu_app_version
    # ----------------------------------------------------------------------------
    def get_uncached_ksu_app_version(self):
        self._ksu_app_version = None
        return self.ksu_app_version

    # ----------------------------------------------------------------------------
    #                               Method get_uncached_ksu_next_app_version
    # ----------------------------------------------------------------------------
    def get_uncached_ksu_next_app_version(self):
        self._ksu_next_app_version = None
        return self.ksu_next_app_version

    # ----------------------------------------------------------------------------
    #                               Method get_uncached_sukisu_app_version
    # ----------------------------------------------------------------------------
    def get_uncached_sukisu_app_version(self):
        self._sukisu_app_version = None
        self._sukisu_app_version_code = None
        self._sukisu_package = None
        return self.sukisu_app_version

    # ----------------------------------------------------------------------------
    #                               Method get_uncached_wild_ksu_app_version
    # ----------------------------------------------------------------------------
    def get_uncached_wild_ksu_app_version(self):
        self._wild_ksu_app_version = None
        return self.wild_ksu_app_version

    # ----------------------------------------------------------------------------
    #                               Method get_uncached_bakasu_app_version
    # ----------------------------------------------------------------------------
    def get_uncached_bakasu_app_version(self):
        self._bakasu_app_version = None
        self._bakasu_app_version_code = None
        self._bakasu_package = None
        return self.bakasu_app_version

    # ----------------------------------------------------------------------------
    #                               Method get_uncached_apatch_app_version
    # ----------------------------------------------------------------------------
    def get_uncached_apatch_app_version(self):
        self._apatch_app_version = None
        return self.apatch_app_version

    # ----------------------------------------------------------------------------
    #                               Method get_uncached_apatch_next_app_version
    # ----------------------------------------------------------------------------
    def get_uncached_apatch_next_app_version(self):
        self._apatch_next_app_version = None
        return self.apatch_next_app_version

    # ----------------------------------------------------------------------------
    #                               Method is_display_unlocked
    # ----------------------------------------------------------------------------
    def is_display_unlocked(self):
        print("Checking to see if display is unlocked ...")
        try:
            if self.true_mode == 'adb':
                theCmd = f"\"{get_adb()}\" -s {self.id} shell \"dumpsys power | grep \'mHolding\'\""
                res = run_shell(theCmd)
                mHoldingWakeLockSuspendBlocker = False
                mHoldingDisplaySuspendBlocker = False
                if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                    results = res.stdout.strip().split('\n')
                    for m in results:
                        s = False
                        k, v = m.strip().split('=')
                        if v == 'true':
                            s = True
                        if k == 'mHoldingDisplaySuspendBlocker':
                            mHoldingDisplaySuspendBlocker = s
                        elif k == 'mHoldingWakeLockSuspendBlocker':
                            mHoldingWakeLockSuspendBlocker = s
                # https://stackoverflow.com/questions/35275828/is-there-a-way-to-check-if-android-device-screen-is-locked-via-adb
                # I'm not going to check for both flags as it is not reliable
                # But this won't work if display is on but locked :(
                # if mHoldingWakeLockSuspendBlocker and mHoldingDisplaySuspendBlocker:
                if mHoldingDisplaySuspendBlocker:
                    print("Display is unlocked")
                    return True
                else:
                    print("Display is locked")
                    return False
        except Exception:
            print("Display is locked")
            return False

    # ----------------------------------------------------------------------------
    #                               Method stop_magisk
    # ----------------------------------------------------------------------------
    def stop_magisk(self):
        try:
            print("Stopping Magisk ...")
            with contextlib.suppress(Exception):
                self.perform_package_action(get_rooting_app_package('magisk'), 'kill')
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during stop_magisk")
            traceback.print_exc()

    # ----------------------------------------------------------------------------
    #                               method _get_json_modules_common
    # ----------------------------------------------------------------------------
    def _get_json_modules_common(self, solution_name, check_updates=False):
        try:
            config = get_config()
            if self.true_mode != 'adb' or not self.rooted:
                return []

            if solution_name == 'APatch':
                cmd = 'apd'
            elif solution_name in ('KernelSU', 'SukiSU', 'Wild_KSU', 'BakaSU'):
                cmd = 'ksud'
            else:
                return []

            adb_path = get_adb()
            if not adb_path:
                return []
            res = run_cmd([adb_path, '-s', self.id, 'shell', f"su -c {shlex.quote(f'/data/adb/{cmd} module list')}"], encoding='utf-8', timeout=15)

            if not (res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0):
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error when processing {solution_name} Modules.")
                if res:
                    print(f"Return Code: {res.returncode}")
                    print(f"Stdout: {res.stdout}")
                    print(f"Stderr: {res.stderr}")
                return []

            modules = self._parse_json_modules_output(res.stdout, solution_name)
            if check_updates and modules and getattr(config, 'check_module_updates', False):
                check_modules_updates_parallel(modules, max_workers=6, interactive=False, quiet=True)
                self._module_updates_checked = True
            return modules

        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during {solution_name} modules processing")
            traceback.print_exc()
            return []

    # ----------------------------------------------------------------------------
    #                               method get_apatch_detailed_modules
    # ----------------------------------------------------------------------------
    def get_apatch_detailed_modules(self, refresh=False, check_updates=None):
        if check_updates is None:
            check_updates = bool(refresh)
        if self._get_apatch_detailed_modules is None or refresh == True:
            self._get_apatch_detailed_modules = self._get_json_modules_common('APatch', check_updates=check_updates)
            self._apatch_modules_summary = None
        return self._get_apatch_detailed_modules

    # ----------------------------------------------------------------------------
    #                               method get_ksu_detailed_modules
    # ----------------------------------------------------------------------------
    def get_ksu_detailed_modules(self, refresh=False, check_updates=None):
        if check_updates is None:
            check_updates = bool(refresh)
        if self._get_ksu_detailed_modules is None or refresh == True:
            self._get_ksu_detailed_modules = self._get_json_modules_common('KernelSU', check_updates=check_updates)
            self._ksu_modules_summary = None
        return self._get_ksu_detailed_modules

    # ----------------------------------------------------------------------------
    #                               method get_sukisu_detailed_modules
    # ----------------------------------------------------------------------------
    def get_sukisu_detailed_modules(self, refresh=False, check_updates=None):
        if check_updates is None:
            check_updates = bool(refresh)
        if self._get_sukisu_detailed_modules is None or refresh == True:
            self._get_sukisu_detailed_modules = self._get_json_modules_common('SukiSU', check_updates=check_updates)
            self._sukisu_modules_summary = None
        return self._get_sukisu_detailed_modules

    # ----------------------------------------------------------------------------
    #                               method get_wild_ksu_detailed_modules
    # ----------------------------------------------------------------------------
    def get_wild_ksu_detailed_modules(self, refresh=False, check_updates=None):
        if check_updates is None:
            check_updates = bool(refresh)
        if self._get_wild_ksu_detailed_modules is None or refresh == True:
            self._get_wild_ksu_detailed_modules = self._get_json_modules_common('Wild_KSU', check_updates=check_updates)
            self._wild_ksu_modules_summary = None
        return self._get_wild_ksu_detailed_modules

    # ----------------------------------------------------------------------------
    #                               method get_bakasu_detailed_modules
    # ----------------------------------------------------------------------------
    def get_bakasu_detailed_modules(self, refresh=False, check_updates=None):
        if check_updates is None:
            check_updates = bool(refresh)
        if self._get_bakasu_detailed_modules is None or refresh == True:
            self._get_bakasu_detailed_modules = self._get_json_modules_common('BakaSU', check_updates=check_updates)
            self._bakasu_modules_summary = None
        return self._get_bakasu_detailed_modules

    # ----------------------------------------------------------------------------
    #                               method get_magisk_detailed_modules
    # ----------------------------------------------------------------------------
    def get_magisk_detailed_modules(self, refresh=False, check_updates=None):
        if check_updates is None:
            check_updates = bool(refresh)
        if self._get_magisk_detailed_modules is None or refresh == True:
            res = None
            try:
                config = get_config()
                if self.true_mode == 'adb' and self.rooted:
                    adb_path = get_adb()
                    if not adb_path:
                        return self._get_magisk_detailed_modules
                    # Single-call shell loop works identically on Windows, macOS, and Linux
                    shell_loop = (
                        'for FILE in /data/adb/modules/*; do '
                        'if [ -d "$FILE" ]; then '
                        'echo "$FILE"; '
                        'if [ -f "$FILE/remove" ]; then echo "state=remove"; '
                        'elif [ -f "$FILE/disable" ]; then echo "state=disabled"; '
                        'else echo "state=enabled"; fi; '
                        'if [ -f "$FILE/action.sh" ]; then echo "hasAction=True"; '
                        'else echo "hasAction=False"; fi; '
                        'cat "$FILE/module.prop" 2>/dev/null; echo ""; echo "-----pf"; '
                        'fi; done'
                    )
                    res = run_cmd(
                        [adb_path, '-s', self.id, 'shell', 'su', '-c', 'sh'],
                        input_data=shell_loop + '\n',
                        encoding='utf-8',
                        timeout=15,
                    )
                    if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                        modules = self._parse_magisk_modules_output(res.stdout)
                        if check_updates and modules and getattr(config, 'check_module_updates', False):
                            check_modules_updates_parallel(modules, max_workers=6, interactive=False, quiet=True)
                            self._module_updates_checked = True
                        self._get_magisk_detailed_modules = modules
                        self._magisk_modules_summary = None
                    else:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error when processing Magisk Modules.")
                        if res:
                            print(f"Return Code: {res.returncode}")
                            print(f"Stdout: {res.stdout}")
                            print(f"Stderr: {res.stderr}")
            except Exception as e:
                self._get_magisk_detailed_modules = None
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during Magisk modules processing")
                traceback.print_exc()
                print(f"    module.prop:\n-----\n{res.stdout if res else ''}-----\n")
        return self._get_magisk_detailed_modules

    # ----------------------------------------------------------------------------
    #                     method get_active_rooting_app_info
    # ----------------------------------------------------------------------------
    def get_active_rooting_app_info(self):
        """Return (app_name, manager_version, root_version) for the active rooting solution."""
        su_ver = (self.su_version or '').strip()
        root_ver_raw = (self.root_version or '').strip() if self.rooted else ''
        combined_lower = f"{su_ver} {root_ver_raw}".lower()

        if 'apatch' in combined_lower:
            app_name = "APatch"
            manager_version = self.apatch_app_version or self.apatch_next_app_version
            root_version = self.apatch_version or su_ver
            return app_name, manager_version, root_version

        if is_ksu_su_version(combined_lower):
            root_version = self.ksu_version or su_ver
            if 'ksu-next' in combined_lower:
                return "KernelSU-Next", self.ksu_next_app_version, root_version
            if 'sukisu' in combined_lower:
                return "SukiSU", self.sukisu_app_version, root_version
            if 'wild_ksu' in combined_lower or 'wildksu' in combined_lower:
                return "Wild_KSU", self.wild_ksu_app_version, root_version
            if 'bakasu' in combined_lower:
                return "BakaSU", self.bakasu_app_version, root_version

            # Generic KernelSU su_version (used by KernelSU, BakaSU, SukiSU Nova, etc.):
            # identify the installed KSU-family manager app if available.
            ksu_candidates = [
                ('kernelsu', "KernelSU", 'ksu_app_version'),
                ('bakasu', "BakaSU", 'bakasu_app_version'),
                ('sukisu', "SukiSU", 'sukisu_app_version'),
                ('ksu_next', "KernelSU-Next", 'ksu_next_app_version'),
                ('wild_ksu', "Wild_KSU", 'wild_ksu_app_version'),
            ]
            pkgs_info = getattr(self, '_rooting_app_packages_info', None)
            if isinstance(pkgs_info, dict):
                for key, label, attr in ksu_candidates:
                    entry = pkgs_info.get(key)
                    if entry and entry.get('installed'):
                        ver = entry.get('version', '')
                        vc = entry.get('version_code', '')
                        mgr_ver = f"{ver}:{vc}" if (ver or vc) else getattr(self, attr, '')
                        return label, mgr_ver, root_version
            for _key, label, attr in ksu_candidates:
                mgr_ver = getattr(self, attr, '')
                if mgr_ver:
                    return label, mgr_ver, root_version
            return "KernelSU", self.ksu_app_version, root_version

        # Default / Magisk
        manager_version = self.magisk_app_version
        root_version = self.magisk_version or su_ver
        if (self.rooted and is_special_magisk_version(root_version)) or (not self.rooted and is_special_magisk_version(manager_version)):
            app_name = "Magisk Special"
        else:
            app_name = "Magisk"
        return app_name, manager_version, root_version

    # ----------------------------------------------------------------------------
    #                     method get_active_root_modules
    # ----------------------------------------------------------------------------
    def get_active_root_modules(self, refresh=False):
        """Return the active root solution's detailed modules list (without HTTP calls)."""
        if self.true_mode != 'adb' or not self.rooted:
            return []
        su_lower = (self.su_version or '').lower()
        if 'apatch' in su_lower:
            modules = self.get_apatch_detailed_modules(refresh=refresh, check_updates=False)
            if not modules:
                modules = self.get_magisk_detailed_modules(refresh=refresh, check_updates=False)
            return modules or []
        if is_ksu_su_version(su_lower):
            modules = self.get_ksu_detailed_modules(refresh=refresh, check_updates=False)
            if not modules:
                modules = self.get_magisk_detailed_modules(refresh=refresh, check_updates=False)
            return modules or []
        return self.get_magisk_detailed_modules(refresh=refresh, check_updates=False) or []

    # ----------------------------------------------------------------------------
    #                 method parse_teesim_config_keyboxes
    # ----------------------------------------------------------------------------
    @staticmethod
    def parse_teesim_config_keyboxes(config_content: str) -> list:
        """Extract unique keybox references from TEESimulator config.json content.

        Returns a list of dicts in order of appearance:
            [{'raw': str, 'profiles': [str, ...]}, ...]
        """
        if not config_content or not isinstance(config_content, str):
            return []
        try:
            data = json.loads(config_content)
        except Exception:
            return []
        if not isinstance(data, dict):
            return []

        exact_keys = {'keybox', 'keyboxstrongbox', 'keyboxtee', 'keybox_path', 'keybox_strongbox'}
        skip_values = {'', 'none', 'null', 'aosp', 'software', 'true', 'false'}
        entries_by_raw = {}
        ordered_raws = []

        def _collect_from_mapping(mapping, scope_name):
            if not isinstance(mapping, dict):
                return
            for key, val in mapping.items():
                if not isinstance(key, str) or not isinstance(val, str):
                    continue
                raw = val.strip()
                if not raw or raw.lower() in skip_values:
                    continue
                key_lower = key.lower()
                if key_lower not in exact_keys and not (key_lower.startswith('keybox') and raw.lower().endswith('.xml')):
                    continue
                label = f"{scope_name} (StrongBox)" if 'strongbox' in key_lower else scope_name
                if raw not in entries_by_raw:
                    entries_by_raw[raw] = []
                    ordered_raws.append(raw)
                if label not in entries_by_raw[raw]:
                    entries_by_raw[raw].append(label)

        _collect_from_mapping(data, 'global')

        profiles = data.get('profiles')
        if isinstance(profiles, dict):
            for profile_name, profile in profiles.items():
                _collect_from_mapping(profile, str(profile_name))
        elif isinstance(profiles, list):
            for idx, profile in enumerate(profiles):
                if isinstance(profile, dict):
                    profile_name = profile.get('name') or f"profile_{idx}"
                    _collect_from_mapping(profile, str(profile_name))

        return [{'raw': raw, 'profiles': entries_by_raw[raw]} for raw in ordered_raws]

    # ----------------------------------------------------------------------------
    #                 method get_teesim_keybox_entries
    # ----------------------------------------------------------------------------
    def get_teesim_keybox_entries(self, config_content=None, include_default_if_empty=True) -> list:
        """Resolve all TEESimulator keybox paths configured in config.json.

        Each entry is a dict:
            {'path': str, 'profiles': [str, ...], 'exists': bool, 'from_config': bool}

        Relative filenames (e.g. 'takr69.xml') are resolved under /data/adb/teesim/
        (with fallback check under /data/adb/teesim/keyboxes/).
        If config.json does not exist or specifies no keyboxes and include_default_if_empty
        is True, falls back to /data/adb/teesim/keybox.xml.
        """
        if self.true_mode != 'adb' or not self.rooted:
            return []

        if config_content is None:
            config_content = self.file_content(TEESIM_CONFIG_PATH, True, False)

        entries = []
        entries_by_path = {}
        if isinstance(config_content, str) and config_content.strip():
            parsed = self.parse_teesim_config_keyboxes(config_content)
            for item in parsed:
                raw = item['raw']
                profiles = list(item['profiles'])
                if raw.startswith('/'):
                    resolved_path = raw
                    exists = self.check_file(resolved_path, True, False)[0] == 1
                else:
                    rel = raw[2:] if raw.startswith('./') else raw
                    primary = f"{TEESIM_DIR}/{rel}"
                    if self.check_file(primary, True, False)[0] == 1:
                        resolved_path = primary
                        exists = True
                    elif not rel.startswith('keyboxes/'):
                        alt = f"{TEESIM_DIR}/keyboxes/{rel}"
                        if self.check_file(alt, True, False)[0] == 1:
                            resolved_path = alt
                            exists = True
                        else:
                            resolved_path = primary
                            exists = False
                    else:
                        resolved_path = primary
                        exists = False

                if resolved_path in entries_by_path:
                    existing_profiles = entries_by_path[resolved_path]['profiles']
                    for p in profiles:
                        if p not in existing_profiles:
                            existing_profiles.append(p)
                else:
                    entry = {
                        'path': resolved_path,
                        'profiles': profiles,
                        'exists': exists,
                        'from_config': True,
                    }
                    entries_by_path[resolved_path] = entry
                    entries.append(entry)

        if not entries and include_default_if_empty:
            exists = self.check_file(TEESIM_KEYBOX_PATH, True, False)[0] == 1
            entries.append({
                'path': TEESIM_KEYBOX_PATH,
                'profiles': [],
                'exists': exists,
                'from_config': False,
            })

        return entries

    # ----------------------------------------------------------------------------
    #                     method get_active_keybox_targets
    # ----------------------------------------------------------------------------
    def get_active_keybox_targets(self, refresh=False, modules=None, fallback_to_existing=False, expand_teesim_config=True):
        """Return active keybox module targets on the device.

        Each entry is a dict:
            {'id': str, 'name': str, 'path': str, 'module': Magisk | None, 'active': bool,
             'profiles': [str, ...], 'from_config': bool, 'exists': bool | None}

        Inspects enabled root modules to determine whether Tricky Store / TEESimulator-RS
        (/data/adb/tricky_store/keybox.xml) and/or TEESimulator (keybox(es) configured in
        /data/adb/teesim/config.json, defaulting to /data/adb/teesim/keybox.xml) is active.
        If fallback_to_existing is True and no keybox module is active, falls back to
        checking whether any configured or default keybox file exists on the device.
        """
        if self.true_mode != 'adb' or not self.rooted:
            return []

        if modules is None:
            modules = self.get_active_root_modules(refresh=refresh)

        targets = []
        seen_paths = set()
        for module in (modules or []):
            if getattr(module, 'state', '') != 'enabled':
                continue
            mod_id = (getattr(module, 'id', '') or '').strip().lower()
            mod_dirname = (getattr(module, 'dirname', '') or '').strip().lower()
            mod_name = (getattr(module, 'name', '') or '').strip()

            effective_id = mod_id or mod_dirname
            if mod_id in TEESIM_MODULE_IDS or mod_dirname in TEESIM_MODULE_IDS:
                display_name = mod_name or 'TEESimulator'
                if expand_teesim_config:
                    teesim_entries = self.get_teesim_keybox_entries(include_default_if_empty=True)
                else:
                    teesim_entries = [{
                        'path': TEESIM_KEYBOX_PATH,
                        'profiles': [],
                        'exists': None,
                        'from_config': False,
                    }]
                for entry in teesim_entries:
                    keybox_path = entry['path']
                    if keybox_path not in seen_paths:
                        seen_paths.add(keybox_path)
                        targets.append({
                            'id': effective_id,
                            'name': display_name,
                            'path': keybox_path,
                            'module': module,
                            'active': True,
                            'profiles': entry.get('profiles', []),
                            'from_config': entry.get('from_config', False),
                            'exists': entry.get('exists'),
                        })
            elif mod_id in TRICKY_STORE_MODULE_IDS or mod_dirname in TRICKY_STORE_MODULE_IDS:
                keybox_path = TRICKY_STORE_KEYBOX_PATH
                if keybox_path not in seen_paths:
                    seen_paths.add(keybox_path)
                    targets.append({
                        'id': effective_id,
                        'name': mod_name or 'Tricky Store',
                        'path': keybox_path,
                        'module': module,
                        'active': True,
                        'profiles': [],
                        'from_config': False,
                        'exists': None,
                    })

        if not targets and fallback_to_existing:
            for entry in self.get_teesim_keybox_entries(include_default_if_empty=True):
                if entry.get('exists') and entry['path'] not in seen_paths:
                    seen_paths.add(entry['path'])
                    targets.append({
                        'id': 'teesim',
                        'name': 'TEESimulator',
                        'path': entry['path'],
                        'module': None,
                        'active': False,
                        'profiles': entry.get('profiles', []),
                        'from_config': entry.get('from_config', False),
                        'exists': True,
                    })
            res, _ = self.check_file(TRICKY_STORE_KEYBOX_PATH, True, False)
            if res == 1 and TRICKY_STORE_KEYBOX_PATH not in seen_paths:
                seen_paths.add(TRICKY_STORE_KEYBOX_PATH)
                targets.append({
                    'id': 'tricky_store',
                    'name': 'Tricky Store',
                    'path': TRICKY_STORE_KEYBOX_PATH,
                    'module': None,
                    'active': False,
                    'profiles': [],
                    'from_config': False,
                    'exists': True,
                })

        return targets

    # ----------------------------------------------------------------------------
    #                     method start_module_updates_async
    # ----------------------------------------------------------------------------
    def start_module_updates_async(self, on_complete=None):
        """Check module updateJson endpoints in parallel on a background daemon thread."""
        config = get_config()
        if not getattr(config, 'check_module_updates', False):
            return None
        if self.true_mode != 'adb' or not self.rooted:
            return None
        modules = self.get_active_root_modules()
        if not modules:
            return None
        if self._module_updates_checked:
            if callable(on_complete) and self._module_updates_result is not None:
                on_complete(self._module_updates_result)
            return None

        def _worker():
            lock = getattr(self, '_module_updates_lock', None)
            if lock is None:
                lock = threading.Lock()
                self._module_updates_lock = lock
            with lock:
                if self._module_updates_checked:
                    summary = self._module_updates_result
                else:
                    summary = check_modules_updates_parallel(modules, max_workers=6, interactive=False, quiet=True)
                    self._module_updates_result = summary
                    self._module_updates_checked = True
                    # Invalidate cached text summaries so any subsequent reads show [Update Available]
                    if summary and summary.get('updates'):
                        self._magisk_modules_summary = None
                        self._ksu_modules_summary = None
                        self._apatch_modules_summary = None
                        self._sukisu_modules_summary = None
                        self._wild_ksu_modules_summary = None
                        self._bakasu_modules_summary = None
            if callable(on_complete):
                on_complete(summary)

        t = threading.Thread(target=_worker, name=f"pf-modupd-{self.id}", daemon=True)
        self._module_updates_thread = t
        t.start()
        return t

    # ----------------------------------------------------------------------------
    #                     method wait_for_module_updates
    # ----------------------------------------------------------------------------
    def wait_for_module_updates(self, timeout=15):
        """Wait for an in-flight background module update check (or run one synchronously if needed)."""
        t = getattr(self, '_module_updates_thread', None)
        if t is not None and t.is_alive():
            t.join(timeout=timeout)
        elif not self._module_updates_checked and getattr(get_config(), 'check_module_updates', False):
            modules = self.get_active_root_modules()
            if modules:
                lock = getattr(self, '_module_updates_lock', None)
                if lock is None:
                    lock = threading.Lock()
                    self._module_updates_lock = lock
                with lock:
                    if not self._module_updates_checked:
                        self._module_updates_result = check_modules_updates_parallel(modules, max_workers=6, interactive=False, quiet=True)
                        self._module_updates_checked = True

    # ----------------------------------------------------------------------------
    #                               property magisk_modules_summary
    # ----------------------------------------------------------------------------
    @property
    def magisk_modules_summary(self):
        if self._magisk_modules_summary is None:
            if self.get_magisk_detailed_modules():
                summary = ''
                for module in self.get_magisk_detailed_modules():
                    with contextlib.suppress(Exception):
                        updateText = ''
                        if module.updateAvailable:
                            updateText = "\t [Update Available]"
                        summary += f"        {module.name:<36}{module.state:<10}{module.version}{updateText}\n"
                self._magisk_modules_summary = summary
            else:
                self._magisk_modules_summary = ''
        return self._magisk_modules_summary

    # ----------------------------------------------------------------------------
    #                               property apatch_modules_summary
    # ----------------------------------------------------------------------------
    @property
    def apatch_modules_summary(self):
        if self._apatch_modules_summary is None:
            if self.get_apatch_detailed_modules():
                summary = ''
                for module in self.get_apatch_detailed_modules():
                    with contextlib.suppress(Exception):
                        updateText = ''
                        if module.updateAvailable:
                            updateText = "\t [Update Available]"
                        summary += f"        {module.name:<36}{module.state:<10}{module.version}{updateText}\n"
                self._apatch_modules_summary = summary
            else:
                self._apatch_modules_summary = ''
        return self._apatch_modules_summary

    # ----------------------------------------------------------------------------
    #                               property ksu_modules_summary
    # ----------------------------------------------------------------------------
    @property
    def ksu_modules_summary(self):
        if self._ksu_modules_summary is None:
            if self.get_ksu_detailed_modules():
                summary = ''
                for module in self.get_ksu_detailed_modules():
                    with contextlib.suppress(Exception):
                        updateText = ''
                        if module.updateAvailable:
                            updateText = "\t [Update Available]"
                        summary += f"        {module.name:<36}{module.state:<10}{module.version}{updateText}\n"
                self._ksu_modules_summary = summary
            else:
                self._ksu_modules_summary = ''
        return self._ksu_modules_summary

    # ----------------------------------------------------------------------------
    #                               property sukisu_modules_summary
    # ----------------------------------------------------------------------------
    @property
    def sukisu_modules_summary(self):
        if self._sukisu_modules_summary is None:
            if self.get_sukisu_detailed_modules():
                summary = ''
                for module in self.get_sukisu_detailed_modules():
                    with contextlib.suppress(Exception):
                        updateText = ''
                        if module.updateAvailable:
                            updateText = "\t [Update Available]"
                        summary += f"        {module.name:<36}{module.state:<10}{module.version}{updateText}\n"
                self._sukisu_modules_summary = summary
            else:
                self._sukisu_modules_summary = ''
        return self._sukisu_modules_summary

    # ----------------------------------------------------------------------------
    #                               property wild_ksu_modules_summary
    # ----------------------------------------------------------------------------
    @property
    def wild_ksu_modules_summary(self):
        if self._wild_ksu_modules_summary is None:
            if self.get_wild_ksu_detailed_modules():
                summary = ''
                for module in self.get_wild_ksu_detailed_modules():
                    with contextlib.suppress(Exception):
                        updateText = ''
                        if module.updateAvailable:
                            updateText = "\t [Update Available]"
                        summary += f"        {module.name:<36}{module.state:<10}{module.version}{updateText}\n"
                self._wild_ksu_modules_summary = summary
            else:
                self._wild_ksu_modules_summary = ''
        return self._wild_ksu_modules_summary

    # ----------------------------------------------------------------------------
    #                               property bakasu_modules_summary
    # ----------------------------------------------------------------------------
    @property
    def bakasu_modules_summary(self):
        if self._bakasu_modules_summary is None:
            if self.get_bakasu_detailed_modules():
                summary = ''
                for module in self.get_bakasu_detailed_modules():
                    with contextlib.suppress(Exception):
                        updateText = ''
                        if module.updateAvailable:
                            updateText = "\t [Update Available]"
                        summary += f"        {module.name:<36}{module.state:<10}{module.version}{updateText}\n"
                self._bakasu_modules_summary = summary
            else:
                self._bakasu_modules_summary = ''
        return self._bakasu_modules_summary

    # ----------------------------------------------------------------------------
    #                               method get_lsposed_modules
    # ----------------------------------------------------------------------------
    def get_lsposed_modules(self, refresh=False):
        if self._get_lsposed_detailed_modules is None or refresh:
            self._get_lsposed_detailed_modules = self._fetch_lsposed_modules()
        return self._get_lsposed_detailed_modules

    # ----------------------------------------------------------------------------
    #                               method _fetch_lsposed_modules
    # ----------------------------------------------------------------------------
    def _fetch_lsposed_modules(self):
        try:
            if self.true_mode != 'adb' or not self.rooted:
                return []

            config_path = get_config_path()
            tmp_dir = os.path.join(config_path, 'tmp')
            os.makedirs(tmp_dir, exist_ok=True)

            local_db_path = os.path.join(tmp_dir, 'lsposed_modules.db')
            device_db_path = '/data/adb/lspd/config/modules_config.db'

            # Fast path: stream SQLite DB directly via `adb exec-out` (1 ADB call instead of 5)
            fetched_fast = False
            adb_path = get_adb()
            if adb_path:
                res = run_cmd(
                    [adb_path, '-s', self.id, 'exec-out', f"su -c 'cat {device_db_path}'"],
                    binary=True,
                    timeout=10,
                )
                if res and res.returncode == 0 and isinstance(res.stdout, bytes) and res.stdout.startswith(b'SQLite format 3\x00'):
                    with open(local_db_path, 'wb') as f:
                        f.write(res.stdout)
                    fetched_fast = True
                elif res and isinstance(res.stdout, bytes) and b'No such file' in res.stdout:
                    print("LSPosed modules database not found on device")
                    return []

            if not fetched_fast:
                # Fallback to check_file + pull_file
                res, _ = self.check_file(device_db_path, with_su=True)
                if res != 1:
                    print("LSPosed modules database not found on device")
                    return []

                print("Fetching LSPosed modules database...")
                pull_res = self.pull_file(device_db_path, local_db_path, with_su=True, quiet=True)
                if pull_res != 0:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to fetch LSPosed database")
                    return []

            # Parse SQLite database
            modules = []
            conn = None
            try:
                conn = sqlite3.connect(local_db_path)
                cursor = conn.cursor()

                # Different versions of lsposed have different schemas
                # check table columns and build SELECT dynamically
                cursor.execute("PRAGMA table_info(modules)")
                columns = [column[1] for column in cursor.fetchall()]

                # determine id column (mid, id, module_id, etc.)
                id_real = None
                for candidate in ('mid', 'id', 'module_id', 'moduleId'):
                    if candidate in columns:
                        id_real = candidate
                        break

                if id_real:
                    id_select = "m.%s AS mid" % id_real
                else:
                    # fall back to package name as identifier
                    id_select = "m.module_pkg_name AS mid"

                # check if modules table already has enabled
                has_enabled = 'enabled' in columns

                # prepare modules_state join only if needed and available
                use_modules_state = False
                state_pkg_col = None
                state_enabled_col = None
                if not has_enabled:
                    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='modules_state'")
                    if cursor.fetchone():
                        cursor.execute("PRAGMA table_info(modules_state)")
                        ms_cols = [c[1] for c in cursor.fetchall()]
                        # find package-key column in modules_state
                        for candidate in ('module_pkg_name', 'pkg_name', 'package_name', 'name'):
                            if candidate in ms_cols:
                                state_pkg_col = candidate
                                break
                        if state_pkg_col:
                            # find enabled column in modules_state
                            for candidate in ('enabled', 'is_enabled', 'enable'):
                                if candidate in ms_cols:
                                    state_enabled_col = candidate
                                    break
                            if state_enabled_col:
                                use_modules_state = True

                # build SELECT list
                select_exprs = [id_select, 'm.module_pkg_name', 'm.apk_path']
                select_keys = ['mid', 'module_pkg_name', 'apk_path']
                if has_enabled:
                    select_exprs.append('m.enabled AS enabled')
                    select_keys.append('enabled')
                elif use_modules_state:
                    # pull enabled from modules_state via join
                    select_exprs.append(f's.{state_enabled_col} AS enabled')
                    select_keys.append('enabled')

                # build base query and join only when necessary
                query = f"SELECT {', '.join(select_exprs)} FROM modules m"
                if not has_enabled and use_modules_state:
                    query += f" JOIN modules_state s ON m.module_pkg_name = s.{state_pkg_col}"

                # debug(f"LSPosed SQL: {query}")
                cursor.execute(query)
                rows = cursor.fetchall()

                def parse_enabled(value):
                    if isinstance(value, bool):
                        return value
                    if value is None:
                        return True
                    if isinstance(value, int):
                        return value != 0
                    if isinstance(value, str):
                        normalized = value.strip().lower()
                        if normalized in ('0', 'false', 'no', 'off', 'n'):
                            return False
                        return normalized != ''
                    return bool(value)

                for row in rows:
                    row_map = dict(zip(select_keys, row))
                    mid = row_map.get('mid')
                    module_pkg_name = row_map.get('module_pkg_name', '') or ''
                    apk_path = row_map.get('apk_path', '') or ''
                    enabled = parse_enabled(row_map.get('enabled'))

                    module = {
                        'id': str(mid),
                        'name': module_pkg_name,
                        'package_name': module_pkg_name,
                        'apk_path': apk_path,
                        'enabled': enabled
                    }
                    modules.append(module)

                conn.close()
                print(f"Found {len(modules)} LSPosed modules")

            except sqlite3.Error as e:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: SQLite error: {e}")
                print("Unable to read LSPosed database, returning empty module list")
                modules = []

                with contextlib.suppress(Exception):
                    if conn:
                        conn.close()

            return modules

        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during LSPosed modules fetch")
            traceback.print_exc()
            return []

    # ----------------------------------------------------------------------------
    #                               property lsposed_modules_summary
    # ----------------------------------------------------------------------------
    @property
    def lsposed_modules_summary(self):
        if self._lsposed_modules_summary is None:
            modules = self.get_lsposed_modules()
            if modules:
                summary = ''
                for module in modules:
                    with contextlib.suppress(Exception):
                        enabled_text = 'enabled' if module.get('enabled', False) else 'disabled'
                        summary += f"        {module.get('name', ''):<36}{enabled_text:<10}\n"
                self._lsposed_modules_summary = summary
            else:
                self._lsposed_modules_summary = ''
        return self._lsposed_modules_summary

    # ----------------------------------------------------------------------------
    #                               property su_version
    # ----------------------------------------------------------------------------
    @property
    def su_version(self):
        return self._su_version.strip('\n')

    # ----------------------------------------------------------------------------
    #                               property rooted
    # ----------------------------------------------------------------------------
    @property
    def rooted(self):
        if self._rooted is None and self.true_mode == 'adb':
            if get_adb():
                theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c 'ls -l /data/adb/'\""
                res = run_shell(theCmd, timeout=2)
                if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0 and '/system/bin/sh: su: not found' not in res.stdout:
                    self._rooted = True
                    theCmd = f"\"{get_adb()}\" -s {self.id} shell su --version"
                    res = run_shell(theCmd, timeout=2)
                    if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                        self._su_version = res.stdout
                else:
                    # theCmd = f"\"{get_adb()}\" -s {self.id} shell busybox ls"
                    # res = run_shell(theCmd, 8)
                    # if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                    #     print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Device: appears to be rooted, however adb root access is not granted.\Please grant root access to adb and scan again.")
                    self._rooted = False
                    self._su_version = ''
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: adb command is not found!")
                puml(":ERROR: adb command is not found;<<#red>>\n", True)
                return False
        return self._rooted

    # ----------------------------------------------------------------------------
    #                     Static Method _resolve_user_unlock_state
    # ----------------------------------------------------------------------------
    # BFU / AFU User Data Unlock Detection
    @staticmethod
    def _resolve_user_unlock_state(user_state_raw='', ce_available_raw='', crypto_type='', crypto_state=''):
        """Resolve whether User 0 Credential-Encrypted (CE) storage is unlocked (AFU).

        Distinguishes Before First Unlock (BFU / Direct Boot) from After First Unlock (AFU).
        Subsequent screen locks after AFU remain RUNNING_UNLOCKED / ce_available=true and
        are intentionally reported as unlocked (True).

        Returns:
            tuple[bool | None, str]: (is_unlocked, canonical_state)
        """
        user_state = (user_state_raw or '').strip()
        u_upper = user_state.upper()
        ce_val = (ce_available_raw or '').strip().lower()
        c_type = (crypto_type or '').strip().lower()
        c_state = (crypto_state or '').strip().lower()

        if 'RUNNING_UNLOCKED' in u_upper:
            return True, 'RUNNING_UNLOCKED'
        if 'RUNNING_LOCKED' in u_upper:
            return False, 'RUNNING_LOCKED'
        if 'RUNNING_UNLOCKING' in u_upper:
            return False, 'RUNNING_UNLOCKING'
        if 'BOOTING' in u_upper or 'NOT STARTED' in u_upper:
            return False, 'BOOTING'
        if 'STOPPING' in u_upper or 'SHUTDOWN' in u_upper:
            return False, 'SHUTDOWN'

        if ce_val == 'true':
            return True, 'CE_AVAILABLE'
        if ce_val == 'false':
            return False, 'CE_LOCKED'

        if c_type == 'file':
            return False, 'CE_LOCKED'
        if (c_state and c_state != 'encrypted') or c_type == 'block':
            return True, 'UNENCRYPTED_OR_FDE'

        return None, ''

    # ----------------------------------------------------------------------------
    #                     Method _apply_user_unlock_state
    # ----------------------------------------------------------------------------
    def _apply_user_unlock_state(self, user_state_raw='', ce_available_raw='', crypto_type='', crypto_state='', invalidate_on_unlock=True):
        """Update cached BFU/AFU unlock attributes and handle BFU -> AFU transitions."""
        ce_val = (ce_available_raw or '').strip().lower()
        ce_bool = True if ce_val == 'true' else (False if ce_val == 'false' else None)
        is_unlocked, canonical_state = self._resolve_user_unlock_state(
            user_state_raw=user_state_raw,
            ce_available_raw=ce_available_raw,
            crypto_type=crypto_type,
            crypto_state=crypto_state,
        )

        transitioned_to_afu = self._was_bfu and (is_unlocked is True)
        if transitioned_to_afu:
            self._was_bfu = False
            if invalidate_on_unlock:
                # Refresh stale BFU-era caches (props, tmp_readable, apps, root state)
                self.invalidate_volatile_caches()
                self._full_props_loaded = False
                self._adb_device_info = None
                if self._rooted is False:
                    self._rooted = None
                    self._light_init_done = False
        elif is_unlocked is False:
            self._was_bfu = True

        self._ce_available = ce_bool
        self._user_state = canonical_state
        self._user_unlocked = is_unlocked
        return is_unlocked

    # ----------------------------------------------------------------------------
    #                     Method check_user_unlocked
    # ----------------------------------------------------------------------------
    def check_user_unlocked(self, refresh=True):
        """Check whether primary user (User 0) has completed first unlock after boot (AFU).

        Returns:
            True  if CE storage is unlocked (AFU, even if screen was later re-locked),
            False if device is still in BFU / booting / unlocking,
            None  if not in ADB mode or state could not be determined.
        """
        if self.true_mode != 'adb':
            return None
        if not refresh and self._user_unlocked is not None:
            return self._user_unlocked

        adb_path = get_adb()
        if not adb_path:
            return None

        probe_cmd = (
            "printf 'CE_AVAIL=%s\\n' \"$(getprop sys.user.0.ce_available 2>/dev/null)\"; "
            "printf 'CRYPTO_TYPE=%s\\n' \"$(getprop ro.crypto.type 2>/dev/null)\"; "
            "printf 'CRYPTO_STATE=%s\\n' \"$(getprop ro.crypto.state 2>/dev/null)\"; "
            "if command -v timeout >/dev/null 2>&1; then "
            "  printf 'USER_STATE=%s\\n' \"$(timeout 2 am get-started-user-state 0 2>/dev/null | head -n 1 | tr -d '\\r')\"; "
            "else "
            "  printf 'USER_STATE=%s\\n' \"$(am get-started-user-state 0 2>/dev/null | head -n 1 | tr -d '\\r')\"; "
            "fi"
        )
        res = run_cmd([adb_path, '-s', self.id, 'shell', probe_cmd], timeout=5, encoding='utf-8')
        if not (res and isinstance(res, subprocess.CompletedProcess) and res.stdout):
            return self._user_unlocked

        parsed = {}
        for line in res.stdout.splitlines():
            if '=' in line:
                k, v = line.split('=', 1)
                parsed[k.strip()] = v.strip()

        return self._apply_user_unlock_state(
            user_state_raw=parsed.get('USER_STATE', ''),
            ce_available_raw=parsed.get('CE_AVAIL', ''),
            crypto_type=parsed.get('CRYPTO_TYPE', '') or self.get_prop('ro.crypto.type'),
            crypto_state=parsed.get('CRYPTO_STATE', '') or self.get_prop('ro.crypto.state'),
            invalidate_on_unlock=True,
        )

    # ----------------------------------------------------------------------------
    #                               property user_unlocked
    # ----------------------------------------------------------------------------
    @property
    def user_unlocked(self):
        if self.true_mode != 'adb':
            return None
        if self._user_unlocked is None:
            return self.check_user_unlocked(refresh=False)
        return self._user_unlocked

    # ----------------------------------------------------------------------------
    #                               property user_state
    # ----------------------------------------------------------------------------
    @property
    def user_state(self):
        if self.true_mode != 'adb':
            return ''
        if self._user_state is None:
            self.check_user_unlocked(refresh=False)
        return self._user_state or ''

    # ----------------------------------------------------------------------------
    #                               property is_bfu
    # ----------------------------------------------------------------------------
    @property
    def is_bfu(self):
        """Return True if the ADB device is in Before First Unlock (BFU) state."""
        return self.true_mode == 'adb' and self.user_unlocked is False

    # ----------------------------------------------------------------------------
    #                               property tmp_readable
    # ----------------------------------------------------------------------------
    @property
    def tmp_readable(self):
        if self._tmp_readable is None and self.true_mode == 'adb':
            if get_adb():
                theCmd = f"\"{get_adb()}\" -s {self.id} shell ls -l /data/local/tmp/"
                res = run_shell(theCmd, timeout=2)
                if res and isinstance(res, subprocess.CompletedProcess):
                    if 'Permission denied' in f"{res.stdout} {res.stderr}" or res.returncode == 1:
                        self._tmp_readable = False
                    else:
                        self._tmp_readable = True
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: adb command is not found!")
                puml(":ERROR: adb command is not found;<<#red>>\n", True)
                return False
        return self._tmp_readable

    # ----------------------------------------------------------------------------
    #                               method selinux_load_timestamp
    # ----------------------------------------------------------------------------
    def selinux_load_timestamp(self, refresh=False):
        if self.true_mode == 'adb':
            if not refresh and self._selinux_load_timestamp is not None:
                return self._selinux_load_timestamp
            adb_path = get_adb()
            if adb_path:
                res = run_cmd([adb_path, '-s', self.id, 'shell', 'stat', '-c', '%y', '/sys/fs/selinux/load'], timeout=8)
                if res and isinstance(res, subprocess.CompletedProcess):
                    self._selinux_load_timestamp = res.stdout.strip('\n')
                    return self._selinux_load_timestamp
        return ''

    # ----------------------------------------------------------------------------
    #                               method mount_count
    # ----------------------------------------------------------------------------
    def mount_count(self, refresh=False):
        try:
            if self.true_mode == 'adb':
                if not refresh and self._mount_count is not None:
                    return self._mount_count
                adb_path = get_adb()
                if adb_path:
                    res = run_cmd([adb_path, '-s', self.id, 'shell', 'wc', '-l', '/proc/mounts'], timeout=8)
                    if res and isinstance(res, subprocess.CompletedProcess):
                        output_parts = res.stdout.strip('\n').split()
                        if output_parts:
                            self._mount_count = output_parts[0]
                            return self._mount_count
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while getting mount count.")
            puml(":Encountered an error while getting mount count.;<<#red>>\n")
            traceback.print_exc()
        return ''

    # ----------------------------------------------------------------------------
    #                               property magisk_denylist_enforced
    # ----------------------------------------------------------------------------
    @property
    def magisk_denylist_enforced(self):
        try:
            if self._magisk_denylist_enforced is None and self.true_mode == 'adb' and self.rooted:
                adb_path = get_adb()
                if adb_path:
                    res = run_cmd([adb_path, '-s', self.id, 'shell', "su -c 'magisk --denylist status'"], timeout=8)
                    if res and isinstance(res, subprocess.CompletedProcess):
                        combined = f"{res.stderr or ''}\n{res.stdout or ''}"
                        if "Denylist is enforced" in combined:
                            self._magisk_denylist_enforced = True
                        elif "Denylist is not enforced" in combined:
                            self._magisk_denylist_enforced = False
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: adb command is not found!")
                    puml(":ERROR: adb command is not found;<<#red>>\n", True)
                    return False
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while getting magisk denylist status.")
            puml(":Encountered an error while getting magisk denylist status.;<<#red>>\n")
            traceback.print_exc()
        return self._magisk_denylist_enforced

    # ----------------------------------------------------------------------------
    #                               property magisk_zygisk_enabled
    # ----------------------------------------------------------------------------
    @property
    def magisk_zygisk_enabled(self):
        try:
            if self._magisk_zygisk_enabled is None and self.true_mode == 'adb' and self.rooted:
                adb_path = get_adb()
                if adb_path:
                    res = run_cmd(
                        [adb_path, '-s', self.id, 'shell', 'su', '-c', 'sh'],
                        input_data="magisk --sqlite \"SELECT value FROM settings WHERE key='zygisk';\"\n",
                        timeout=8,
                    )
                    if res and isinstance(res, subprocess.CompletedProcess):
                        if "value=1" in (res.stdout or ''):
                            self._magisk_zygisk_enabled = True
                        elif "value=0" in (res.stdout or ''):
                            self._magisk_zygisk_enabled = False
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: adb command is not found!")
                    puml(":ERROR: adb command is not found;<<#red>>\n", True)
                    return False
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while getting magisk zygisk status.")
            puml(":Encountered an error while getting magisk zygisk status.;<<#red>>\n")
            traceback.print_exc()
        return self._magisk_zygisk_enabled

    # ----------------------------------------------------------------------------
    #                               Method get_details
    # ----------------------------------------------------------------------------
    def get_device_details(self, known_device_data=None):
        try:
            if self.true_mode != self.mode:
                mode = self.true_mode[:3]
            else:
                mode = self.mode
            if mode is not None:
                if self._full_props_loaded:
                    self.get_bl_status()
                model_text = self.display_model or self.hardware or ''
                build_text = self.build or ''
                if known_device_data is not None:
                    custom_label = (known_device_data.get('custom_label') or '').strip()
                else:
                    custom_label = get_device_custom_label(self.id)
                label_suffix = f"   [{custom_label}]" if custom_label else ""
                return f"{self.root_symbol:<3}({mode:<3})   {self.id:<25} {model_text:<32} {build_text:<25}{label_suffix}"
            else:
                return "ERROR"
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while getting device details.")
            puml(":Encountered an error while getting device details.;<<#red>>\n")
            traceback.print_exc()

    # ----------------------------------------------------------------------------
    #                               Method reboot_system
    # ----------------------------------------------------------------------------
    def reboot_system(self, timeout=60, hint='None'):
        mode = None
        try:
            mode = self.get_device_state(update=False)
            print(f"\nRebooting device: {self.id} to system ...")
            puml(f":Rebooting device: {self.id} to system;\n", True)

            if mode in ['adb', 'recovery', 'sideload', 'rescue'] and get_adb():
                theCmd = f"\"{get_adb()}\" -s {self.id} reboot"
                debug(theCmd)
                res = run_shell(theCmd, timeout=timeout)
                if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                    if timeout:
                        res2 = self.adb_wait_for(timeout=timeout, wait_for='device')
                        if res2 == 1:
                            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: during adb_wait_for in reboot_system")
                            # puml(f"note right:ERROR: during adb_wait_for in reboot_system;\n")
                            mode = None
                            return -1
                    puml("note right:State ADB;\n")
                    mode = 'adb'
                    return 0
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: during reboot_system")
                print(f"Return Code: {res.returncode}")
                print(f"Stdout: {res.stdout}")
                print(f"Stderr: {res.stderr}")
                puml(f"note right:ERROR: during reboot_system;\n")
                if 'Write to device failed' in res.stderr:
                    print_user_interaction_message('system')
                return -1

            elif mode == 'fastboot' and get_fastboot():
                theCmd = f"\"{get_fastboot()}\" -s {self.id} reboot"
                debug(theCmd)
                res = run_shell(theCmd, timeout=timeout)
                if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                    if timeout:
                        res2 = self.adb_wait_for(timeout=timeout, wait_for='device')
                        if res2 == 1:
                            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: during adb_wait_for in reboot_system")
                            mode = None
                            return -1
                        # puml(f"note right:Res [{res}];\n")
                    mode = 'adb'
                    return 0

                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: during reboot_system")
                print(f"Return Code: {res.returncode}")
                print(f"Stdout: {res.stdout}")
                print(f"Stderr: {res.stderr}")
                puml(f"note right:ERROR: during adb_wait_for in reboot_system;\n")
                if 'Write to device failed' in res.stderr:
                    print_user_interaction_message('system')
                return -1

        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during reboot_system")
            traceback.print_exc()
            puml(f"note right:Exception: during reboot_system;\n")
            return -1
        finally:
            update_phones(self.id, mode)

    # ----------------------------------------------------------------------------
    #                               Method reboot_recovery
    # ----------------------------------------------------------------------------
    def reboot_recovery(self, timeout=60, hint='None'):
        mode = None
        try:
            mode = self.get_device_state(update=False)
            print(f"\nRebooting device: {self.id} to recovery ...")
            puml(f":Rebooting device: {self.id} to recovery;\n", True)

            if mode in ['adb', 'recovery', 'sideload', 'rescue'] and get_adb():
                theCmd = f"\"{get_adb()}\" -s {self.id} reboot recovery"
                debug(theCmd)
                res = run_shell(theCmd, timeout=timeout)
                if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                    if timeout:
                        res2 = self.adb_wait_for(timeout=timeout, wait_for='recovery')
                        if res2 == 1:
                            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: during reboot_recovery")
                            mode = None
                            return -1
                    puml("note right:State recovery;\n")
                    mode = 'recovery'
                    return 0

                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: during reboot_recovery")
                print(f"Return Code: {res.returncode}")
                print(f"Stdout: {res.stdout}")
                print(f"Stderr: {res.stderr}")
                puml(f"note right:ERROR: during adb_wait_for in reboot_recovery;\n")
                if 'Write to device failed' in res.stderr:
                    print_user_interaction_message('recovery')
                return -1

            elif mode == 'fastboot' and get_fastboot():
                res = 0
                if hint != 'fastbootd':
                    # first reboot to fastbootd
                    res = self.reboot_fastboot(timeout=timeout)
                if res == 0:
                    # next reboot to recovery
                    theCmd = f"\"{get_fastboot()}\" -s {self.id} reboot recovery"
                    debug(theCmd)
                    res2 = run_shell(theCmd, timeout=timeout)
                    if res2 and isinstance(res2, subprocess.CompletedProcess) and res2.returncode == 0:
                        res2 = self.adb_wait_for(timeout=timeout, wait_for='recovery')
                        if res2 == 1:
                            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: during reboot_recovery")
                            mode = None
                            return -1
                        mode = 'recovery'
                        return 0

                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: during reboot_recovery")
                    print(f"Return Code: {res2.returncode}")
                    print(f"Stdout: {res2.stdout}")
                    print(f"Stderr: {res2.stderr}")
                    puml(f"note right:ERROR: during adb_wait_for in reboot_recovery;\n")
                    if 'Write to device failed' in res2.stderr:
                        print_user_interaction_message('recovery')
                    return -1
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: during reboot_recovery")
                puml(f"note right:ERROR: during adb_wait_for in reboot_recovery;\n")
                return -1

        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during reboot_recovery")
            traceback.print_exc()
            puml(f"note right:Exception: during reboot_recovery;\n")
            return -1
        finally:
            update_phones(self.id, mode)

    # ----------------------------------------------------------------------------
    #                               Method reboot_recovery_interactive
    # ----------------------------------------------------------------------------
    def reboot_recovery_interactive(self, timeout=60, hint='None'):
        try:
            # mode = self.get_device_state()
            print(f"\nRebooting device: {self.id} to interactive recovery ...")
            puml(f":Rebooting device: {self.id} to interactive recovery;\n", True)

            res = 0
            if hint != 'fastbootd':
                # first reboot to fastbootd
                res = self.reboot_fastboot(timeout=timeout)
            if res == 0:
                # next reboot to recovery
                res = self.reboot_recovery(timeout=timeout, hint='fastbootd')
                if res == 0:
                    res = self.adb_wait_for(timeout=timeout, wait_for='recovery')
                    mode = 'recovery_interactive'
                    return 0

            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: during reboot_recovery_interactive")
            puml(f"note right:ERROR: during adb_wait_for in reboot_recovery_interactive;\n")
            return -1

        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during reboot_recovery")
            traceback.print_exc()
            puml(f"note right:Exception: during reboot_recovery;\n")
            return -1

    # ----------------------------------------------------------------------------
    #                               Method reboot_download
    # ----------------------------------------------------------------------------
    def reboot_download(self, timeout=60, hint='None'):
        mode = None
        try:
            mode = self.get_device_state(update=False)
            print(f"\nRebooting device: {self.id} to download ...")
            puml(f":Rebooting device: {self.id} to download;\n", True)

            if mode in ['adb', 'recovery', 'sideload', 'rescue'] and get_adb():
                theCmd = f"\"{get_adb()}\" -s {self.id} reboot download"
                debug(theCmd)
                res = run_shell(theCmd, timeout=timeout)
                if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                    time.sleep(5)
                    mode = self.get_device_state()
                    if mode and mode != 'ERROR':
                        print(f"Device is now in {mode} mode.")
                        # puml(f"note right:ERROR: during get_device_state in reboot_download;\n")
                        id = self.id
                    else:
                        print(f"\n⚠️ {datetime.now():%Y-%m-%d %H:%M:%S} Download state cannot be confirmed, please check your device.")
                        puml(f"note right:Download state cannot be confirmed, please check your device.;\n")
                        id = None
                    mode = 'download'
                    return 0
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: during reboot_download")
                print(f"Return Code: {res.returncode}")
                print(f"Stdout: {res.stdout}")
                print(f"Stderr: {res.stderr}")
                puml(f"note right:ERROR: during adb_wait_for in reboot_download;\n")
                if 'Write to device failed' in res.stderr:
                    print_user_interaction_message('download')
                return -1

        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during reboot_download")
            traceback.print_exc()
            puml(f"note right:Exception: during reboot_download;\n")
            return -1
        finally:
            update_phones(self.id, mode)

    # ----------------------------------------------------------------------------
    #                               Method reboot_safemode
    # ----------------------------------------------------------------------------
    def reboot_safemode(self, timeout=60, hint='None'):
        mode = None
        try:
            mode = self.get_device_state(update=False)
            print(f"\nRebooting device: {self.id} to safe mode ...")
            puml(f":Rebooting device: {self.id} to safe mode;\n", True)

            if mode in ['adb', 'recovery', 'sideload', 'rescue'] and get_adb():
                theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'setprop persist.sys.safemode 1\'\""
                debug(theCmd)
                res = run_shell(theCmd, timeout=timeout)
                if res and isinstance(res, subprocess.CompletedProcess):
                    if res.returncode == 0:
                        res2 = self.reboot_system(timeout=timeout)
                        mode = 'safemode'
                        return 0

                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while setting safemode prop")
                print(f"Return Code: {res.returncode}")
                print(f"Stdout: {res.stdout}")
                print(f"Stderr: {res.stderr}")
                puml(f"note right:ERROR: during reboot_safemode;\n")
                return -1

        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during reboot_safemode")
            traceback.print_exc()
            return -1
        finally:
            update_phones(self.id, mode)

    # ----------------------------------------------------------------------------
    #                               Method clear_device_selection
    # ----------------------------------------------------------------------------
    def clear_device_selection(self):
        # Stub — actual UI clearing is handled by the main frame.
        pass

    # ----------------------------------------------------------------------------
    #                               Method reboot_bootloader
    # ----------------------------------------------------------------------------
    def reboot_bootloader(self, fastboot_included = False, timeout=60, hint='None'):
        mode = None
        try:
            mode = self.get_device_state(update=False)
            print(f"\nRebooting device: {self.id} to bootloader ...")
            puml(f":Rebooting device: {self.id} to bootloader;\n", True)

            if mode in ['adb', 'recovery', 'sideload', 'rescue'] and get_adb():
                theCmd = f"\"{get_adb()}\" -s {self.id} reboot bootloader "
                debug(theCmd)
                res = run_shell(theCmd, timeout=timeout)
                if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                    if timeout:
                        res2 = self.fastboot_wait_for_bootloader(timeout=timeout)
                        if res2 == -1:
                            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: during reboot_bootloader")
                            # puml(f"note right:ERROR: during fastboot_wait_for_bootloader in reboot_bootloader;\n")
                            return -1
                        puml("note right:State Bootloader;\n")
                    mode = 'bootloader'
                    return 0

                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: during reboot_bootloader")
                print(f"Return Code: {res.returncode}")
                print(f"Stdout: {res.stdout}")
                print(f"Stderr: {res.stderr}")
                puml(f"note right:ERROR: during reboot_bootloader;\n")
                if 'Write to device failed' in res.stderr:
                    print_user_interaction_message('bootloader')
                return -1

            elif mode == 'fastboot' and fastboot_included and get_fastboot():
                theCmd = f"\"{get_fastboot()}\" -s {self.id} reboot bootloader"
                debug(theCmd)
                res = run_shell(theCmd, timeout=timeout)
                if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                    res2 = self.fastboot_wait_for_bootloader(timeout=timeout)
                    mode = 'bootloader'
                    return 0

                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: during reboot_bootloader")
                print(f"Return Code: {res.returncode}")
                print(f"Stdout: {res.stdout}")
                print(f"Stderr: {res.stderr}")
                puml(f"note right:ERROR: during reboot_bootloader;\n")
                if 'Write to device failed' in res.stderr:
                    print_user_interaction_message('bootloader')
                return -1

        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during reboot_bootloader")
            traceback.print_exc()
            puml(f"note right:Exception: during reboot_bootloader;\n")
            return -1
        finally:
            update_phones(self.id, mode)

    # ----------------------------------------------------------------------------
    #                               Method reboot_fastbootd
    # ----------------------------------------------------------------------------
    def reboot_fastboot(self, timeout=60, hint='None'):
        mode = None
        try:
            mode = self.get_device_state(update=False)
            print(f"\nRebooting device: {self.id} to fastbootd ...")
            print("This process will wait for fastbootd indefinitely.")
            print("ℹ️ Info: If your device does not boot to fastbootd PixelFlasher will hang and you'd have to kill it.")
            puml(f":Rebooting device: {self.id} to fastbootd;\n", True)

            if mode in ['adb', 'recovery', 'sideload', 'rescue'] and get_adb():
                theCmd = f"\"{get_adb()}\" -s {self.id} reboot fastboot "
                debug(theCmd)
                res = run_shell(theCmd, timeout=timeout)
                if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                    if timeout:
                        res2 = self.fastboot_wait_for_bootloader(timeout=timeout)
                        if res2 == 1:
                            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: during reboot_fastboot")
                            # puml(f"note right:ERROR: during fastboot_wait_for_bootloader in reboot_fastboot;\n")
                            return -1
                        puml("note right:State Bootloader;\n")
                    mode = 'fastbootd'
                    return 0

                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: during reboot_fastboot")
                print(f"Return Code: {res.returncode}")
                print(f"Stdout: {res.stdout}")
                print(f"Stderr: {res.stderr}")
                puml(f"note right:ERROR: during reboot_fastboot;\n")
                if 'Write to device failed' in res.stderr:
                    print_user_interaction_message('fastbootd')
                return -1

            elif mode == 'fastboot' and get_fastboot():
                theCmd = f"\"{get_fastboot()}\" -s {self.id} reboot fastboot"
                debug(theCmd)
                res = run_shell(theCmd, timeout=timeout)
                if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                    res2 = self.fastboot_wait_for_bootloader(timeout=timeout)
                    mode = 'fastbootd'
                    return 0

                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: during reboot_fastboot")
                print(f"Return Code: {res.returncode}")
                print(f"Stdout: {res.stdout}")
                print(f"Stderr: {res.stderr}")
                puml(f"note right:ERROR: during adb_wait_for in reboot_fastboot;\n")
                if 'Write to device failed' in res.stderr:
                    print_user_interaction_message('fastbootd')
                return -1

        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during reboot_fastbootd")
            traceback.print_exc()
            puml(f"note right:Exception: during reboot_fastboot;\n")
            return -1
        finally:
            update_phones(self.id, mode)

    # ----------------------------------------------------------------------------
    #                               Method reboot_sideload
    # ----------------------------------------------------------------------------
    def reboot_sideload(self, timeout=60, hint='None'):
        mode = None
        try:
            mode = self.get_device_state(update=False)
            if mode == 'sideload':
                print(f"\nDevice is already in sideload mode, not rebooting ...")
                return 0
            print(f"\nRebooting device: {self.id} to sideload ...")
            puml(f":Rebooting device: {self.id} to sideload;\n", True)

            if mode in ['adb', 'recovery', 'rescue'] and get_adb():
                theCmd = f"\"{get_adb()}\" -s {self.id} reboot sideload"
                debug(theCmd)
                res = run_shell(theCmd, timeout=timeout)
                if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                    if timeout:
                        res2 = self.adb_wait_for(timeout=timeout, wait_for='sideload')
                        if res2 == 1:
                            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: during reboot_sideload")
                            return -1
                        puml("note right:State sideload;\n")
                    mode = 'sideload'
                    return 0

                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: during reboot_sideload")
                print(f"Return Code: {res.returncode}")
                print(f"Stdout: {res.stdout}")
                print(f"Stderr: {res.stderr}")
                puml(f"note right:ERROR: during reboot_sideload;\n")
                if 'Write to device failed' in res.stderr:
                    print_user_interaction_message('sideload')
                return -1

            elif mode == 'sideload' and get_adb():
                print("Device is already in sideload mode, rebooting to recovery ...")
                # TODO Ask the user if they want to reboot to recovery and then sideload anyways
                # next reboot to recovery
                res = self.reboot_recovery(timeout=timeout)
                if res == 0:
                    res = self.adb_wait_for(timeout=timeout, wait_for='recovery')
                    # next reboot to sideload
                    debug("Calling reboot_sideload ...")
                    res = self.reboot_sideload(timeout=timeout)
                    mode = 'sideload'
                    return 0

                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: during reboot_sideload")
                puml(f"note right:ERROR: during reboot_sideload;\n")
                return -1

            elif mode == 'fastboot' and get_fastboot():
                print("Device could be in bootloader or fastbootd mode, with a hint of {hint} ...")
                res = 0
                if hint != 'fastbootd':
                    # first reboot to fastbootd
                    res = self.reboot_fastboot(timeout=timeout)
                if res == 0:
                    # next reboot to recovery
                    res = self.reboot_recovery(timeout=timeout, hint='fastbootd')
                    if res == 0:
                        res = self.adb_wait_for(timeout=timeout, wait_for='recovery')
                        # next reboot to sideload
                        debug("Calling reboot_sideload ...")
                        res = self.reboot_sideload(timeout=timeout, hint='recovery')
                        mode = 'sideload'
                        return 0

                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: during reboot_sideload")
                puml(f"note right:ERROR: during adb_wait_for in reboot_sideload;\n")
                return -1

        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during reboot_sideload")
            traceback.print_exc()
            puml(f"note right:Exception: during reboot_sideload;\n")
            return -1
        finally:
            update_phones(self.id, mode)

    # ----------------------------------------------------------------------------
    #                               Method get_device_state
    # ----------------------------------------------------------------------------
    def get_device_state(self, device_id='', timeout=60, retry=0, update=True):
        """
        Gets the state of a device.

        The method retrieves the state of a device identified by the given device ID. It supports retrying the operation multiple times with a specified timeout between each attempt.

        Args:
            device_id (str): The ID of the device. If not provided, the ID of the instance is used.
            timeout (int): The timeout value for each shell command attempt in seconds. Defaults to 60.
            retry (int): The number of retry attempts. Defaults to 0.

        Returns:
            str: The state of the device. Possible values are 'fastboot', 'ERROR', or the device state retrieved from ADB.

        Raises:
            Exception: If an error occurs during the operation.

        """
        mode = None
        try:
            if not device_id:
                device_id = self.id
            retry_text = f"retry [{retry + 1}] times" if retry > 0 else ''
            print(f"\n{datetime.now():%Y-%m-%d %H:%M:%S} Getting device: {device_id} state {retry_text} ...")
            puml(f":Getting device: {device_id} state {retry_text};\n", True)
            for i in range(retry + 1):
                if get_adb():
                    puml(f":[{i + 1}/{retry + 1}] using get-state;\n", True)
                    debug(f"[{i + 1}/{retry + 1}] using get-state")
                    theCmd = f"\"{get_adb()}\" -s {device_id} get-state"
                    debug(theCmd)
                    res = run_shell(theCmd, timeout=timeout)
                    if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                        device_mode = res.stdout.strip('\n')
                        if device_mode == "device":
                            mode = 'adb'
                        else:
                            mode = res.stdout.strip('\n')
                        puml(f"note right:State {mode};\n")
                        debug(f"Device: {device_id} is in {mode} mode.")
                        return mode
                if get_fastboot():
                    puml(f":[{i + 1}/{retry + 1}] using fastboot devices;\n", True)
                    debug(f"[{i + 1}/{retry + 1}] using fastboot devices")
                    theCmd = f"\"{get_fastboot()}\" devices"
                    res = run_shell(theCmd, timeout=timeout)
                    if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0 and device_id in res.stdout:
                        mode = 'fastboot'
                        mode_text = 'bootloader or fastbootd'
                        puml(f"note right:State {mode_text};\n")
                        debug(f"Device: {device_id} is in {mode_text} mode.")
                        return mode
                time.sleep(1)
            return 'ERROR'
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during get_device_state for device: {device_id}")
            traceback.print_exc()
            puml(f"note right:ERROR: Exception during get_device_state for device;\n")
            mode = None
            debug(f"Device is in ERROR mode.")
            return 'ERROR'
        finally:
            if update:
                if mode:
                    update_phones(device_id, mode)
                else:
                    update_phones(device_id)

    # ----------------------------------------------------------------------------
    #                               Method is_device_connected
    # ----------------------------------------------------------------------------
    def is_connected(self, device_id):
        try:
            if not device_id:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Device ID is not provided!")
                puml(":ERROR: Device ID is not provided;<<#red>>\n", True)
                return False

            res = self.get_device_state(device_id, update=False)
            if res == 'ERROR':
                print(f"Device: {device_id} is not connected.")
                puml(f":Device: {device_id} is not connected;\n", True)
                return False
            elif res == 'fastboot':
                print(f"Device: {device_id} is in fastboot mode.")
                puml(f":Device: {device_id} is in fastboot mode;\n", True)
                self.mode = 'f.b'
                return True
            elif res == 'adb':
                print(f"Device: {device_id} is in adb mode.")
                puml(f":Device: {device_id} is in adb mode;\n", True)
                self.mode = 'adb'
                return True
            else:
                print(f"Device: {device_id} is in {res} mode.")
                puml(f":Device: {device_id} is in {res} mode;\n", True)
                self.mode = 'adb'
                self.true_mode = res
                return True
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during is_device_connected for device: {device_id}")
            traceback.print_exc()
            puml(f"note right:ERROR: Exception during is_device_connected for device: {device_id};\n")
            return False

    # ----------------------------------------------------------------------------
    #                               Method adb_wait_for
    # ----------------------------------------------------------------------------
    def adb_wait_for(self, device_id='', timeout=60, wait_for=''):
        try:
            if not device_id:
                device_id = self.id
            print(f"ADB waiting for device: {device_id} for {wait_for} ...")
            puml(f":ADB waiting for device: {device_id} for {wait_for};\n", True)
            if wait_for not in ['device', 'bootloader', 'sideload', 'recovery', 'rescue', 'disconnect']:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Wrong wait-for [{wait_for}] request!")
                puml(f":ERROR: Wrong wait-for [{wait_for}] request;<<#red>>\n", True)
                return -1

            if get_adb():
                theCmd = f"\"{get_adb()}\" -s {device_id} wait-for-{wait_for}"
                debug(theCmd)
                res = run_shell(theCmd, timeout=timeout)
                if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                    print(f"device: {device_id} is now in {wait_for} mode.")
                    puml(f":device: {device_id} is now in {wait_for} mode;\n", True)
                    return 0
                else:
                    mode = self.get_device_state()
                    if mode:
                        print(f"Device is now in {mode} mode.")
                        puml(f":device is now in {mode} mode;\n", True)
                with contextlib.suppress(Exception):
                    return res.returncode
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during adb_wait_for: {wait_for}")
            traceback.print_exc()
            puml(f"note right:ERROR: Exception during adb_wait_for: {wait_for};\n")
            return -1

    # ----------------------------------------------------------------------------
    #                               Method fastboot_wait_for_bootloader
    # ----------------------------------------------------------------------------
    def fastboot_wait_for_bootloader(self, device_id='', timeout=60):
        try:
            if not get_fastboot():
                return -1

            if not device_id:
                device_id = self.id
            print(f"Fastboot waiting for device: {device_id} ...")
            puml(f":Fastboot waiting for device: {device_id};\n", True)
            start_time = time.time()
            while time.time() - start_time < timeout:
                with contextlib.suppress(Exception):
                    theCmd = f"\"{get_fastboot()}\" devices"
                    res = run_shell(theCmd, timeout=timeout)
                    if res and isinstance(res, subprocess.CompletedProcess) and f"{device_id}\t" in res.stdout:
                        # sometimes fastboot devices returns the device in the list but it's not in bootloader mode
                        # so we need to check the state of the device again
                        time.sleep(1)
                        mode = self.get_device_state(device_id, update=False)
                        if mode == 'fastboot':
                            print(f"device: {device_id} is now in bootloader or fastbootd mode.")
                            puml(f":device: {device_id} is now in bootloader or fastbootd mode;\n", True)
                            return 0
                        else:
                            print(f"device: {device_id} is in {mode} mode.")
                            puml(f":device: {device_id} is in {mode} mode;\n", True)
                            return -1
                time.sleep(1)
            print(f"Timeout: [{timeout}] Fastboot could not detect device: {device_id} in bootloader or fastbootd mode ")
            puml(f":Timeout: [{timeout}] Fastboot could not detect device: {device_id} in bootloader or fastbootd mode;\n", True)
            return -1
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in fastboot_wait_for_bootloader function")
            puml(":Encountered an error in fastboot_wait_for_bootloader function;<<#red>>\n")
            traceback.print_exc()
            return -1

    # ----------------------------------------------------------------------------
    #                               Method get_magisk_denylist
    # ----------------------------------------------------------------------------
    def get_magisk_denylist(self):
        try:
            if self.true_mode != 'adb' or not get_adb() or not self.rooted or 'magisksu' not in self.su_version.lower():
                return []
            print("Getting Magisk denylist ...")
            puml(f":Magisk denylist;\n", True)
            theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'magisk --denylist ls\'\""
            debug(theCmd)
            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess):
                debug(f"Return Code: {res.returncode}")
                debug(f"Stdout: {res.stdout}")
                debug(f"Stderr: {res.stderr}")
                if res.returncode != 0:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while getting Magisk denylist")
                    return []
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while getting Magisk denylist")
                return []

            lines = res.stdout.split('\n')
            unique_packages = set()
            for line in lines:
                if line.strip():  # Skip empty lines if any
                    package = line.split('|')[0]
                    unique_packages.add(package)
            return list(unique_packages)
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in get_magisk_denylist")
            puml(":Encountered an error in get_magisk_denylist;<<#red>>\n")
            traceback.print_exc()
            return []

    # ----------------------------------------------------------------------------
    #                               Method install_apk
    # ----------------------------------------------------------------------------
    def install_apk(self, app, fastboot_included = False, owner_playstore = False, bypass_low_target = False):
        try:
            if owner_playstore:
                playstore_flag = " -i \"com.android.vending\""
            else:
                playstore_flag = ""

            if bypass_low_target:
                sdk_flag = " --bypass-low-target-sdk-block"
            else:
                sdk_flag = ""

            if self.true_mode == 'adb' and get_adb():
                print(f"Installing {app} on device ...")
                puml(f":Installing {app};\n", True)
                theCmd = f"\"{get_adb()}\" -s {self.id} install {playstore_flag} {sdk_flag} -r \"{app}\""
                debug(theCmd)
                res = run_shell(theCmd)
                if res and isinstance(res, subprocess.CompletedProcess):
                    debug(f"Return Code: {res.returncode}")
                    debug(f"Stdout: {res.stdout}")
                    debug(f"Stderr: {res.stderr}")
                    if res.returncode == 0:
                        print(f"{res.stdout}")
                        return 0
                    err_parts = [p.strip() for p in (res.stderr, res.stdout) if p and p.strip()]
                    err_detail = "\n".join(err_parts)
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while installing \"{app}\"")
                    if err_detail:
                        print(f"{err_detail}")
                    return -1
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while installing \"{app}\"")
                return -1
            if self.mode == 'f.b' and fastboot_included and get_fastboot():
                print("Device is in fastboot mode, will reboot to system and wait 60 seconds for system to load before installing ...")
                self.reboot_system()
                time.sleep(60)
                res = self.refresh_phone_mode()
                if self.true_mode == 'adb' and get_adb():
                    res = self.install_apk(app)
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Device could not reboot to adb mode.\n Aborting install ...")
                    print("Please perform the install again when the device is in adb mode.")
                    return -1
                return res
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in install_apk")
            puml(":Encountered an error in install_apk;<<#red>>\n")
            traceback.print_exc()
            return -1

    # ----------------------------------------------------------------------------
    #                               Method get_current_slot
    # ----------------------------------------------------------------------------
    def get_current_slot(self):
        try:
            if self.mode == 'adb' and get_adb():
                return -1
            if self.mode == 'f.b' and get_fastboot():
                print(f"Getting current slot for device: {self.id} ...")
                puml(f":Getting current slot;\n", True)
                theCmd = f"\"{get_fastboot()}\" -s {self.id} getvar current-slot"
                debug(theCmd)
                res = run_shell(theCmd)
                if res and isinstance(res, subprocess.CompletedProcess):
                    debug(f"Return Code: {res.returncode}")
                    debug(f"Stdout: {res.stdout}")
                    debug(f"Stderr: {res.stderr}")
                    if res.returncode != 0:
                        return 'UNKNOWN'
                else:
                    return 'UNKNOWN'
                lines = (f"{res.stderr}{res.stdout}").splitlines()
                for line in lines:
                    if "current-slot:" in line:
                        value = line.split("current-slot:")[1].strip()
                        if value in ['a', 'b']:
                            return value
                return 'UNKNOWN'
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in get_current_slot")
            puml(":Encountered an error in get_current_slot;<<#red>>\n")
            traceback.print_exc()
            return 'UNKNOWN'

    # ----------------------------------------------------------------------------
    #                               Method get_wm_size
    # ----------------------------------------------------------------------------
    def get_wm_size(self):
        try:
            if self.true_mode != 'adb' and get_adb():
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Device is not in adb mode.")
                return -1
            print("Getting device resolution ...")
            theCmd = f"\"{get_adb()}\" -s {self.id} shell wm size"
            debug(theCmd)
            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess):
                debug(f"Return Code: {res.returncode}")
                debug(f"Stdout: {res.stdout}")
                debug(f"Stderr: {res.stderr}")
                if res.returncode != 0:
                    return -1
            else:
                return -1
            lines = (f"{res.stdout}").splitlines()
            for line in lines:
                if "Physical size:" in line:
                    return line.split("Physical size:")[1].strip()
            return -1
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in get_wm_size")
            puml(":Encountered an error in get_wm_size;<<#red>>\n")
            traceback.print_exc()
            return -1

    # ----------------------------------------------------------------------------
    #                               Method swipe_up
    # ----------------------------------------------------------------------------
    def swipe_up(self, percentage=10):
        try:
            if self.true_mode != 'adb' and get_adb():
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Device is not in adb mode.")
                return -1
            print("Swipe up ...")
            wm_size = self.get_wm_size()
            if wm_size == -1:
                return -1
            x,y = str(wm_size).split('x')
            coords = f"{int(x) / 2} {int(int(y) * (1 - (percentage / 100)))} {int(x) / 2} {int(int(y) * percentage / 100)}"
            debug(f"coord: {coords}")
            res = self.swipe(coords)
            if res != 0:
                return -1
            return coords
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in get_wm_size")
            puml(":Encountered an error in get_wm_size;<<#red>>\n")
            traceback.print_exc()
            return -1

    # ----------------------------------------------------------------------------
    #                               Method set_active
    # ----------------------------------------------------------------------------
    def set_active_slot(self, slot):
        try:
            if self.mode == 'adb' and get_adb():
                res = self.reboot_bootloader()
                if res == -1:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to bootloader")
                    self.clear_device_selection()
                    bootloader_issue_message()
                self.refresh_phone_mode()
            if self.mode == 'f.b' and get_fastboot():
                print(f"Setting active slot to slot [{slot}] for device: {self.id} ...")
                puml(f":Setting Active slot to [{slot}];\n", True)
                theCmd = f"\"{get_fastboot()}\" -s {self.id} --set-active={slot}"
                debug(theCmd)
                return run_shell(theCmd)
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in set_active_slot")
            puml(":Encountered an error in set_active_slot;<<#red>>\n")
            traceback.print_exc()
            return -1

    # ----------------------------------------------------------------------------
    #                               Method switch_slot
    # ----------------------------------------------------------------------------
    def switch_slot(self, timeout=60):
        try:
            mode = self.get_device_state(update=False)
            if mode in ['adb', 'recovery', 'sideload', 'rescue'] and get_adb():
                res = self.reboot_bootloader()
                if res == -1:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to bootloader")
                    self.clear_device_selection()
                    bootloader_issue_message()
            if mode == 'fastboot' and get_fastboot():
                print(f"Switching to other slot. Current slot [{self.active_slot}] for device: {self.id} ...")
                puml(f":Switching slot. Current Slot [{self.active_slot}];\n", True)
                if self.active_slot == 'a':
                    switch_to_slot = 'b'
                elif self.active_slot == 'b':
                    switch_to_slot = 'a'
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unknown Slot.")
                    puml(":ERROR: Unknown Slot;<<#red>>\n", True)
                    return 1
                theCmd = f"\"{get_fastboot()}\" -s {self.id} --set-active={switch_to_slot}"
                debug(theCmd)
                res = run_shell(theCmd, timeout=timeout)
                if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 1:
                    debug(f"Returncode: {res.returncode}")
                    debug(f"Stdout: {res.stdout}")
                    debug(f"Stderr: {res.stderr}")
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: during slot switch")
                    return -1
                return res
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during switch_slot")
            traceback.print_exc()
            return -1
        finally:
            update_phones(self.id)

    # ----------------------------------------------------------------------------
    #                               Method erase_partition
    # ----------------------------------------------------------------------------
    def erase_partition(self, partition):
        try:
            if self.mode == 'adb' and get_adb():
                res = self.reboot_bootloader()
                if res == -1:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to bootloader")
                    self.clear_device_selection()
                    bootloader_issue_message()
                self.refresh_phone_mode()
            if self.mode == 'f.b' and get_fastboot():
                print(f"Erasing Partition [{partition}] for device: {self.id} ...")
                puml(f":Erasing Partition [{partition}];\n", True)
                theCmd = f"\"{get_fastboot()}\" -s {self.id} erase {partition}"
                debug(theCmd)
                # return run_shell(theCmd)
                return
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in erase_partition.")
            puml(":Encountered an error in erase_partition.;<<#red>>\n")
            traceback.print_exc()
            return -1

    # ----------------------------------------------------------------------------
    #                               Method lock_bootloader
    # ----------------------------------------------------------------------------
    def lock_bootloader(self):
        try:
            if self.mode == 'adb' and get_adb():
                res = self.reboot_bootloader()
                if res == -1:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to bootloader")
                    self.clear_device_selection()
                    bootloader_issue_message()
                self.refresh_phone_mode()
            if self.mode == 'f.b' and get_fastboot():
                # add a popup warning before continuing.
                print(f"Locking bootloader for device: {self.id} ...")
                theCmd = f"\"{get_fastboot()}\" -s {self.id} flashing lock"
                debug(theCmd)
                res = run_shell(theCmd)
                if res and isinstance(res, subprocess.CompletedProcess):
                    debug(f"Returncode: {res.returncode}")
                    debug(f"Stdout: {res.stdout}")
                    debug(f"Stderr: {res.stderr}")
                    if res.returncode == 0:
                        return 0
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: during lock_bootloader")
                    return -1
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in lock_bootloader.")
            puml(":Encountered an error in lock_bootloader.;<<#red>>\n")
            traceback.print_exc()
            return -1

    # ----------------------------------------------------------------------------
    #                               Method unlock_bootloader
    # ----------------------------------------------------------------------------
    def unlock_bootloader(self):
        try:
            if self.mode == 'adb' and get_adb():
                res = self.reboot_bootloader()
                if res == -1:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to bootloader")
                    self.clear_device_selection()
                    bootloader_issue_message()
                self.refresh_phone_mode()
            if self.mode == 'f.b' and get_fastboot():
                print(f"Unlocking bootloader for device: {self.id} ...")
                theCmd = f"\"{get_fastboot()}\" -s {self.id} flashing unlock"
                debug(theCmd)
                res = run_shell(theCmd)
                if res and isinstance(res, subprocess.CompletedProcess):
                    debug(f"Returncode: {res.returncode}")
                    debug(f"Stdout: {res.stdout}")
                    debug(f"Stderr: {res.stderr}")
                    if res.returncode == 0:
                        return 0
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: during unlock_bootloader")
                    return -1
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in unlock_bootloader.")
            puml(":Encountered an error in unlock_bootloader.;<<#red>>\n")
            traceback.print_exc()
            return -1

    # ----------------------------------------------------------------------------
    #                               Method magisk_install_module
    # ----------------------------------------------------------------------------
    def magisk_install_module(self, module, on_line=None):
        try:
            if self.true_mode == 'adb' and self.rooted and get_adb():
                print(f"Installing magisk module {module} ...")
                puml(":Install magisk module;\n", True)
                puml(f"note right:{module};\n")
                sanitized_module = sanitize_filename(module)
                if not sanitized_module:
                    return -1
                module_name = os.path.basename(sanitized_module)
                res = self.push_file(f"\"{sanitized_module}\"", f"/sdcard/Download/{module_name}", with_su=False)
                if res != 0:
                    puml(":Failed to transfer the module file to the phone;<<#red>>\n")
                    print("Aborting ...\n}\n")
                    return -1
                if is_ksu_su_version(self.su_version):
                    theCmd = f"\"{get_adb()}\" -s {self.id} shell -n \"su -c \'ksud module install /sdcard/Download/{module_name} < /dev/null\'\""
                elif "apatch" in self.su_version.lower():
                    theCmd = f"\"{get_adb()}\" -s {self.id} shell -n \"su -c \'apd module install /sdcard/Download/{module_name} < /dev/null\'\""
                else:
                    theCmd = f"\"{get_adb()}\" -s {self.id} shell -n \"su -c \'magisk --install-module /sdcard/Download/{module_name} < /dev/null\'\""
                debug(theCmd)
                res = run_shell2(theCmd, on_line=on_line)
                if res and isinstance(res, subprocess.CompletedProcess):
                    debug(f"Return Code: {res.returncode}")
                    if res.returncode == 0:
                        return 0
                puml(":Failed to transfer the install module;<<#red>>\n")
                print("Aborting ...\n}\n")
                return -1
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: The Device: {self.id} is not in adb mode.")
                puml(f":ERROR: Device: {self.id} is not in adb mode;<<#red>>\n", True)
                return -1
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in magisk_install_module.")
            puml(":Encountered an error in magisk_install_module.;<<#red>>\n")
            traceback.print_exc()
            return -1

    # ----------------------------------------------------------------------------
    #                               Method magisk_run_module_action
    # ----------------------------------------------------------------------------
    def magisk_run_module_action(self, dirname, on_line=None):
        try:
            if self.true_mode == 'adb' and get_adb():
                print(f"Running magisk module action for {dirname} ...")
                puml(":Run magisk module action;\n", True)
                puml(f"note right:{dirname};\n")
                res, unused = self.check_file(f"/data/adb/modules/{dirname}/action.sh", True)
                if res != 1:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Module {dirname} does not have action script\nAborting ...\n")
                    puml(":Module does not have action script;<<#red>>\n}\n")
                    return -1
                action_script = f"/data/adb/modules/{dirname}/action.sh"
                shell_cmd = (
                    f"(if [ -x /data/adb/magisk/busybox ]; then "
                    f"ASH_STANDALONE=1 /data/adb/magisk/busybox sh {action_script}; "
                    f"elif [ -x /data/adb/ksu/bin/busybox ]; then "
                    f"ASH_STANDALONE=1 /data/adb/ksu/bin/busybox sh {action_script}; "
                    f"elif [ -x /data/adb/ap/bin/busybox ]; then "
                    f"ASH_STANDALONE=1 /data/adb/ap/bin/busybox sh {action_script}; "
                    f"elif command -v busybox >/dev/null 2>&1; then "
                    f"ASH_STANDALONE=1 busybox sh {action_script}; "
                    f"elif [ -x /system/bin/sh ]; then "
                    f"/system/bin/sh {action_script}; "
                    f"else sh {action_script}; fi) < /dev/null"
                )
                theCmd = f"\"{get_adb()}\" -s {self.id} shell -n \"su -c '{shell_cmd}'\""
                debug(theCmd)
                res = run_shell2(theCmd, on_line=on_line)
                if res and isinstance(res, subprocess.CompletedProcess):
                    debug(f"Return Code: {res.returncode}")
                    if res.returncode != 0:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: when running action.sh for module {dirname}.")
                        print("Aborting ...\n")
                        return -1
                print(f"Action.sh for module {dirname} executed successfully.")
                return 0
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in magisk_run_module_action.")
            puml(":Encountered an error in magisk_run_module_action.;<<#red>>\n")
            traceback.print_exc()
            return -1



    # ----------------------------------------------------------------------------
    #                               Method enable_magisk_module
    # ----------------------------------------------------------------------------
    def enable_magisk_module(self, dirname):
        try:
            if self.true_mode == 'adb' and get_adb():
                print(f"Enabling magisk module {dirname} ...")
                puml(":Enable magisk module;\n", True)
                puml(f"note right:{dirname};\n")
                theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'rm -f /data/adb/modules/{dirname}/disable\'\""
                debug(theCmd)
                res = run_shell(theCmd)
                return 0
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: The Device: {self.id} is not in adb mode.")
                puml(f":ERROR: Device: {self.id} is not in adb mode;<<#red>>\n", True)
                return 1
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in enable_magisk_module.")
            puml(":Encountered an error in enable_magisk_module.;<<#red>>\n")
            traceback.print_exc()
            return -1

    # ----------------------------------------------------------------------------
    #                               Method restore_magisk_module
    # ----------------------------------------------------------------------------
    def restore_magisk_module(self, dirname):
        try:
            if self.true_mode == 'adb' and get_adb():
                print(f"Restoring magisk module {dirname} ...")
                puml(":Restore magisk module;\n", True)
                puml(f"note right:{dirname};\n")
                theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'rm -f /data/adb/modules/{dirname}/remove\'\""
                debug(theCmd)
                res = run_shell(theCmd)
                return 0
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: The Device: {self.id} is not in adb mode.")
                puml(f":ERROR: Device: {self.id} is not in adb mode;<<#red>>\n", True)
                return 1
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in restore_magisk_module.")
            puml(":Encountered an error in restore_magisk_module.;<<#red>>\n")
            traceback.print_exc()
            return -1

    # ----------------------------------------------------------------------------
    #                               Method open_shell
    # ----------------------------------------------------------------------------
    def open_shell(self):
        try:
            config = get_config()
            if self.mode == 'adb' and get_adb():
                print(f"Opening an adb shell command for device: {self.id} ...")
                puml(":Opening an adb shell command;\n", True)
                theCmd = f"\"{get_adb()}\" -s {self.id} shell"
                if sys.platform.startswith("win"):
                    debug(theCmd)
                    subprocess.Popen(theCmd, creationflags=subprocess.CREATE_NEW_CONSOLE, start_new_session=True, env=get_env_variables())
                elif sys.platform.startswith("linux") and config.linux_shell:
                    theCmd = f"{get_linux_shell()} -- /bin/bash -c {theCmd}"
                    debug(theCmd)
                    subprocess.Popen(theCmd, start_new_session=True, env=get_env_variables())
                elif sys.platform.startswith("darwin"):
                    run_in_macos_terminal(theCmd, detached=True, env=get_env_variables())
                return 0
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: The Device: {self.id} is not in adb mode.")
                puml(":ERROR: The Device: {self.id} is not in adb mode;<<#red>>\n", True)
                return 1
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in open_shell.")
            puml(":Encountered an error in open_shell.;<<#red>>\n")
            traceback.print_exc()
            return -1

    # ----------------------------------------------------------------------------
    #                               Method open_update_engine_logcat
    # ----------------------------------------------------------------------------
    def open_update_engine_logcat(self):
        try:
            self.logcat(['-v', 'color', '-s', 'update_engine'])
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in open_update_engine_logcat.")
            puml(":Encountered an error in open_update_engine_logcat.;<<#red>>\n")
            traceback.print_exc()
            return -1

    # ----------------------------------------------------------------------------
    #                               Method logcat
    # ----------------------------------------------------------------------------
    def logcat(self, args):
        try:
            config = get_config()
            if self.mode == 'adb' and get_adb():
                print(f"Opening logcat for device: {self.id} ...")
                puml(":Opening logcat;\n", True)
                args_str = " ".join(args) if isinstance(args, list) else args
                theCmd = f"\"{get_adb()}\" -s {self.id} logcat {args_str}"
                if sys.platform.startswith("win"):
                    print(theCmd)
                    subprocess.Popen(theCmd, creationflags=subprocess.CREATE_NEW_CONSOLE, start_new_session=True, env=get_env_variables())
                elif sys.platform.startswith("linux") and config.linux_shell:
                    theCmd = f"{get_linux_shell()} -- /bin/bash -c '{theCmd}'"
                    print(theCmd)
                    subprocess.Popen(theCmd, shell=True, start_new_session=True, env=get_env_variables())
                elif sys.platform.startswith("darwin"):
                    run_in_macos_terminal(theCmd, detached=True, env=get_env_variables())
                return 0
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: The Device: {self.id} is not in adb mode.")
                puml(":ERROR: The Device: {self.id} is not in adb mode;<<#red>>\n", True)
                return 1
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error logcat.")
            puml(":Encountered an error in logcat.;<<#red>>\n")
            traceback.print_exc()
            return -1

    # ----------------------------------------------------------------------------
    #                               Method scrcpy
    # ----------------------------------------------------------------------------
    def scrcpy(self):
        try:
            config = get_config()
            scrcpy_path = config.scrcpy['path']
            flags = config.scrcpy['flags']
            if not os.path.exists(scrcpy_path):
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: invalid scrcpy path {scrcpy_path} ")
                return 1
            scrcpy_folder = os.path.dirname(scrcpy_path)
            if self.true_mode == 'adb' and get_adb():
                print(f"Launching scrcpy for device: {self.id} ...")
                puml(":Launching scrcpy;\n", True)
                theCmd = f"\"{scrcpy_path}\" -s {self.id} {flags}"
                if sys.platform.startswith("win"):
                    # subprocess.Popen(theCmd, cwd=scrcpy_folder, start_new_session=True, creationflags=subprocess.CREATE_NEW_CONSOLE)
                    debug(theCmd)
                    res = run_shell3(theCmd, directory=scrcpy_folder, detached=True, creationflags=subprocess.CREATE_NEW_CONSOLE)
                elif sys.platform.startswith("linux") and config.linux_shell:
                    # subprocess.Popen([get_linux_shell(), "--", "/bin/bash", "-c", theCmd], start_new_session=True)
                    theCmd = f"{get_linux_shell()} -- /bin/bash -c {theCmd}"
                    debug(theCmd)
                    res = run_shell3(theCmd, detached=True)
                elif sys.platform.startswith("darwin"):
                    run_in_macos_terminal(theCmd, detached=True, env=get_env_variables())
                return 0
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: The Device: {self.id} is not in adb mode.")
                puml(":ERROR: The Device: {self.id} is not in adb mode;<<#red>>\n", True)
                return 1
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in scrcpy.")
            puml(":Encountered an error in scrcpy.;<<#red>>\n")
            traceback.print_exc()
            return -1

    # ----------------------------------------------------------------------------
    #                               Method magisk_uninstall_module
    # ----------------------------------------------------------------------------
    def magisk_uninstall_module(self, dirname):
        try:
            if self.true_mode == 'adb' and get_adb():
                print(f"Uninstalling magisk module {dirname} ...")
                puml(":Uninstall magisk module;\n", True)
                puml(f"note right:{dirname};\n")
                if is_ksu_su_version(self.su_version):
                    theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'ksud module uninstall {dirname}\'\""
                elif "apatch" in self.su_version.lower():
                    theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'apd module uninstall {dirname}\'\""
                else:
                    theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'touch /data/adb/modules/{dirname}/remove\'\""
                debug(theCmd)
                res = run_shell(theCmd)
                return 0
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: The Device: {self.id} is not in adb mode.")
                puml(":ERROR: The Device: {self.id} is not in adb mode;<<#red>>\n", True)
                return -1
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in magisk_uninstall_module.")
            puml(":Encountered an error in magisk_uninstall_module.;<<#red>>\n")
            traceback.print_exc()
            return -1

    # ----------------------------------------------------------------------------
    #                               Method disable_magisk_module
    # ----------------------------------------------------------------------------
    def disable_magisk_module(self, dirname):
        try:
            if self.true_mode == 'adb' and get_adb():
                print(f"Disabling magisk module {dirname} ...")
                puml(":Disable magisk module;\n", True)
                puml(f"note right:{dirname};\n")
                theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'touch /data/adb/modules/{dirname}/disable\'\""
                debug(theCmd)
                res = run_shell(theCmd)
                return 0
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: The Device: {self.id} is not in adb mode.")
                puml(":ERROR: The Device: {self.id} is not in adb mode;<<#red>>\n", True)
                return 1
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in disable_magisk_module.")
            puml(":Encountered an error in disable_magisk_module.;<<#red>>\n")
            traceback.print_exc()
            return -1

    # ----------------------------------------------------------------------------
    #                               Method disable_magisk_modules
    # ----------------------------------------------------------------------------
    def disable_magisk_modules(self):
        try:
            print("Disabling magisk modules ...")
            puml(":SOS Disable magisk modules;\n", True)
            if self.true_mode == 'adb' and get_adb():
                theCmd = f"\"{get_adb()}\" -s {self.id} wait-for-device shell magisk --remove-modules"
                debug(theCmd)
                return run_shell(theCmd)
            elif self.mode == 'f.b' and get_fastboot():
                theCmd = f"\"{get_fastboot()}\" -s {self.id} reboot"
                debug(theCmd)
                res = run_shell(theCmd)
                print("Waiting 15 seconds ...")
                time.sleep(15)
                return self.disable_magisk_modules()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in disable_magisk_modules.")
            puml(":Encountered an error in disable_magisk_modules.;<<#red>>\n")
            traceback.print_exc()
            return -1

    # ----------------------------------------------------------------------------
    #                               Method refresh_phone_mode
    # ----------------------------------------------------------------------------
    def refresh_phone_mode(self):
        try:
            if self.mode == 'adb' and get_fastboot():
                theCmd = f"\"{get_fastboot()}\" devices"
                res = run_shell(theCmd)
                if res and isinstance(res, subprocess.CompletedProcess) and self.id in res.stdout:
                    self.mode = 'f.b'
            elif self.mode == 'f.b' and get_adb():
                theCmd = f"\"{get_adb()}\" devices"
                res = run_shell(theCmd)
                if res and isinstance(res, subprocess.CompletedProcess) and self.id in res.stdout:
                    self.mode = 'adb'
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in refresh_phone_mode.")
            puml(":Encountered an error in refresh_phone_mode.;<<#red>>\n")
            traceback.print_exc()
            return -1

    # ============================================================================
    #                               Function ui_action
    # ============================================================================
    def ui_action(self, dump_file, local_file, look_for=None, click=True):
        try:
            # Get uiautomator dump, save as dump_file
            # the_view = "view1.xml"
            res = self.uiautomator_dump(dump_file)
            if res == -1:
                puml(":Failed to uiautomator dump;<<#red>>\n}\n")
                return -1

            # Pull dump_file
            print(f"Pulling {dump_file} from the phone to: {local_file} ...")
            res = self.pull_file(dump_file, local_file)
            if res != 0:
                puml(":Failed to pull uiautomator dump from the phone;<<#red>>\n}\n")
                return -1

            coords = -1
            if look_for is not None:
                if look_for == "PixelFlasher_Playstore":
                    coords = get_playstore_user_coords(local_file)
                else:
                    # get bounds
                    coords = get_ui_cooridnates(local_file, look_for)

                if click:
                    if coords is None or coords == '' or coords == -1:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not tap. Coordinates are [{coords}]")
                        return -1

                    # Check for Display being locked again
                    if not self.is_display_unlocked():
                        print("ERROR: The device display is Locked!\n")
                        return -1

                    # Click on coordinates
                    res = self.click(coords)
                    if res == -1:
                        puml(":Failed to click;<<#red>>\n}\n")
                        return -1

                    # Sleep 2 seconds
                    print("Sleeping 2 seconds to make sure the view is loaded ...")
                    time.sleep(2)

                    # Check for Display being locked again
                    if not self.is_display_unlocked():
                        print("ERROR: The device display is Locked!\n")
                        return -1
                return coords
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while performing ui action")
            puml(":Encountered an error while performing ui action;<<#red>>\n")
            traceback.print_exc()

    # ----------------------------------------------------------------------------
    #                               method exec_cmd
    # ----------------------------------------------------------------------------
    def exec_cmd(self, cmd, with_su = False):
        if self.true_mode != 'adb':
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not execute command: {cmd}. Device is not in ADB mode.")
            return None
        if cmd and self.mode == 'adb':
            try:
                theCmd = ''
                if with_su:
                    if self.rooted:
                        debug(f"Executing command: {cmd} on the device as root ...")
                        theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'{cmd}\'\""
                    else:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not execute {cmd}. Device is not rooted.")
                else:
                    debug(f"Executing command: {cmd} on the device ...")
                    theCmd = f"\"{get_adb()}\" -s {self.id} shell \"{cmd}\""
                res = run_shell(theCmd)
                data = res.stdout
                debug(f"Return Code: {res.returncode}")
                return data

            except Exception:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while performing exec_cmd")
                puml(":Encountered an error while performing exec_cmd;<<#red>>\n")
                traceback.print_exc()
                return None

    # ----------------------------------------------------------------------------
    #                               method perform_package_action
    # ----------------------------------------------------------------------------
    def perform_package_action(self, pkg, action, isSystem=False, url=None):
        # possible actions 'uninstall', 'disable', 'enable', 'launch', 'launch-am', 'launch-am-main', 'kill', killall', 'clear-data', 'clear-cache', 'add-to-denylist', 'rm-from-denylist', 'optimize', 'reset-optimize', 'open-url', 'compile-for-speed'
        if self.true_mode != 'adb':
            return
        try:
            theCmd = ''
            if action == 'uninstall':
                if isSystem:
                    theCmd = f"\"{get_adb()}\" -s {self.id} shell pm uninstall -k --user 0 {pkg}"
                else:
                    theCmd = f"\"{get_adb()}\" -s {self.id} shell pm uninstall {pkg}"
            elif action == 'disable':
                if isSystem:
                    theCmd = f"\"{get_adb()}\" -s {self.id} shell pm uninstall -k --user 0 {pkg}"
                else:
                    theCmd = f"\"{get_adb()}\" -s {self.id} shell pm disable-user {pkg}"
            elif action == 'enable':
                if isSystem:
                    theCmd = f"\"{get_adb()}\" -s {self.id} shell pm install-existing {pkg}"
                else:
                    theCmd = f"\"{get_adb()}\" -s {self.id} shell pm enable {pkg}"
            elif action == 'launch':
                theCmd = f"\"{get_adb()}\" -s {self.id} shell monkey -p {pkg} -c android.intent.category.LAUNCHER 1"
            elif action == 'launch-am':
                theCmd = f"\"{get_adb()}\" -s {self.id} shell am start -n {pkg}/{pkg}.MainActivity"
            elif action == 'launch-am-main':
                theCmd = f"\"{get_adb()}\" -s {self.id} shell am start -n {pkg}/{pkg}.main.MainActivity"
            elif action == 'kill':
                theCmd = f"\"{get_adb()}\" -s {self.id} shell am force-stop {pkg}"
            elif action == 'killall':
                theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'killall -v {pkg}\'\""
            elif action == 'clear-data':
                theCmd = f"\"{get_adb()}\" -s {self.id} shell pm clear {pkg}"
            elif action == 'clear-cache':
                theCmd = f"\"{get_adb()}\" -s {self.id} shell pm clear --cache-only {pkg}"
            elif action == 'add-to-denylist':
                theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'magisk --denylist add {pkg}\'\""
            elif action == 'rm-from-denylist':
                theCmd = f"\"{get_adb()}\" -s {self.id} shell \"su -c \'magisk --denylist rm {pkg}\'\""
            elif action == 'optimize':
                theCmd = f"\"{get_adb()}\" -s {self.id} shell cmd {pkg} compile -m speed-profile -a"
            elif action == 'reset-optimize':
                theCmd = f"\"{get_adb()}\" -s {self.id} shell cmd {pkg} compile --reset -a"
            elif action == 'open-url' and url:
                theCmd = f"\"{get_adb()}\" -s {self.id} shell am start -a android.intent.action.VIEW -d '{url}'"
            elif action == 'compile-for-speed':
                theCmd = f"\"{get_adb()}\" -s {self.id} shell pm compile -m speed -f {pkg}"

            return run_shell2(theCmd)
        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not {action} {pkg}.")


    # ----------------------------------------------------------------------------
    #                               Method get_package_info
    # ----------------------------------------------------------------------------
    def get_package_info(self, pkg: str) -> dict | None:
        if self.true_mode != 'adb':
            return None
        try:
            theCmd = f"\"{get_adb()}\" -s {self.id} shell pm list packages -f {pkg}"
            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                # Check if package is in the output
                if pkg in res.stdout:
                    # Parse the path from output like: package:/data/app/.../base.apk=com.example.package
                    for line in res.stdout.strip().split('\n'):
                        if f'={pkg}' in line and line.startswith('package:'):
                            # Remove everything from last '=' to end, then remove 'package:' prefix example:
                            # From: package:/data/app/~~EbETURkpF3BXLejYNHlp-w==/cypzdi.vdbwdd.oujrgk-HRAnkdg4qf8oozTjdb0UlQ==/base.apk=cypzdi.vdbwdd.oujrgk
                            # To: /data/app/~~EbETURkpF3BXLejYNHlp-w==/cypzdi.vdbwdd.oujrgk-HRAnkdg4qf8oozTjdb0UlQ==/base.apk
                            last_equals_pos = line.rfind('=')
                            path_with_prefix = line[:last_equals_pos]
                            path = path_with_prefix.replace('package:', '', 1)
                            return {'sourceDir': path}
                    # Package exists but couldn't parse path
                    return {'sourceDir': ''}
                else:
                    # Package not found
                    return {}
            else:
                # Command failed
                return {}
        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not check package {pkg} info.")
            return None


    # ----------------------------------------------------------------------------
    #                               method get_package_list
    # ----------------------------------------------------------------------------
    def get_package_list(self, state = ''):
        # possible options 'all', 'all+uninstalled', 'disabled', 'enabled', 'system', '3rdparty', 'user0', 'uid'
        if self.true_mode != 'adb':
            return
        try:
            if state == 'all':
                theCmd = f"\"{get_adb()}\" -s {self.id} shell pm list packages"
            elif state == 'all+uninstalled':
                theCmd = f"\"{get_adb()}\" -s {self.id} shell pm list packages -u"
            elif state == 'disabled':
                theCmd = f"\"{get_adb()}\" -s {self.id} shell pm list packages -d"
            elif state == 'enabled':
                theCmd = f"\"{get_adb()}\" -s {self.id} shell pm list packages -e"
            elif state == 'system':
                theCmd = f"\"{get_adb()}\" -s {self.id} shell pm list packages -s"
            elif state == '3rdparty':
                theCmd = f"\"{get_adb()}\" -s {self.id} shell pm list packages -3"
            elif state == 'user0':
                theCmd = f"\"{get_adb()}\" -s {self.id} shell pm list packages -s --user 0"
            elif state == 'uid':
                theCmd = f"\"{get_adb()}\" -s {self.id} shell pm list packages -U"
            elif state == 'apex-only':
                theCmd = f"\"{get_adb()}\" -s {self.id} shell pm list packages --apex-only --show-versioncode"
            else:
                # Default to all packages if no state specified
                theCmd = f"\"{get_adb()}\" -s {self.id} shell pm list packages"

            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                return res.stdout.replace('package:','')
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get package list of {state}.")
            print(f"Return Code: {res.returncode}")
            print(f"Stdout: {res.stdout}")
            print(f"Stderr: {res.stderr}")
            return None
        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get package list of {state}.")
            return None


    # ----------------------------------------------------------------------------
    #                               method get_detailed_packages
    # ----------------------------------------------------------------------------
    def get_detailed_packages(self, simplified=False):
        if self.true_mode != 'adb':
            return -1
        try:
            self.packages.clear()
            # get labels
            labels = get_labels()
            # Get all packages including uninstalled ones
            list = self.get_package_list('all+uninstalled')
            if not list:
                return -1
            for item in list.split("\n"):
                if item:
                    package = Package(item)
                    package.type = "System"
                    package.installed = False
                    with contextlib.suppress(Exception):
                        package.label = labels[item]
                    self.packages[item] = package

            # Get all packages
            list = self.get_package_list('all')
            if list:
                for item in list.split("\n"):
                    if item and item in self.packages:
                        self.packages[item].installed = True

            # Get 3rd party packages
            list = self.get_package_list('3rdparty')
            if list:
                for item in list.split("\n"):
                    if item and item in self.packages:
                        self.packages[item].type = '3rd Party'

            # Get disabled packages
            list = self.get_package_list('disabled')
            if list:
                for item in list.split("\n"):
                    if item and item in self.packages:
                        self.packages[item].enabled = False

            # Get enabled packages
            list = self.get_package_list('enabled')
            if list:
                for item in list.split("\n"):
                    if item and item in self.packages:
                        self.packages[item].enabled = True

            # Get user 0 packages
            list = self.get_package_list('user0')
            if list:
                for item in list.split("\n"):
                    if item and item in self.packages:
                        self.packages[item].user0 = True

            if not simplified:
                # Get magisk denylist packages
                list = self.get_magisk_denylist()
                if list:
                    for item in list:
                        if item and item in self.packages:
                            self.packages[item].magisk_denylist = True

                # Get package UIDs
                list = self.get_package_list('uid')
                if list:
                    for item in list.split("\n"):
                        if item:
                            package, uid = item.split(" ", 1)
                            uid = uid.replace("uid:", "")
                            if package in self.packages:
                                self.packages[package].uid = uid

        except Exception as e:
            traceback.print_exc()
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not get detailed packages.")
            puml(":ERROR: Could not get detailed packages;<<#red>>\n", True)
            return -1
        return 0


# ============================================================================
#                      Function parse_selection_bundle
# ============================================================================
def parse_selection_bundle(stdout: str) -> dict[str, str]:
    """Parse ===PF_<SECTION>=== delimited output from `collect_selection_bundle`."""
    sections: dict[str, list[str]] = {}
    current_key = None
    marker_re = re.compile(r'^===PF_([A-Z0-9_]+)===$')
    for line in (stdout or '').splitlines():
        m = marker_re.match(line.strip())
        if m:
            current_key = m.group(1)
            sections.setdefault(current_key, [])
        elif current_key is not None:
            sections[current_key].append(line)
    return {k: '\n'.join(v) for k, v in sections.items()}


# ============================================================================
#                    Function parse_adb_devices_l_output
# ============================================================================
def parse_adb_devices_l_output(stdout: str) -> tuple[list[dict], list[str]]:
    """Parse `adb devices -l` output.

    Returns:
        (entries, unknown_lines) where each entry is a dict with keys:
        'id', 'state', 'true_mode', 'product', 'model', 'device', 'transport_id'.
    """
    entries = []
    unknown_lines = []
    valid_states = {'device', 'recovery', 'sideload', 'rescue'}
    for raw_line in (stdout or '').splitlines():
        line = raw_line.strip()
        if not line or line.startswith('List of devices attached'):
            continue
        if line.startswith('* daemon '):
            continue
        parts = line.split()
        if len(parts) < 2:
            unknown_lines.append(line)
            continue
        d_id = parts[0].strip()
        state = parts[1].strip()
        if state not in valid_states:
            unknown_lines.append(line)
            continue
        kv = {}
        for token in parts[2:]:
            if ':' in token:
                k, v = token.split(':', 1)
                kv[k.strip()] = v.strip()
        true_mode = state if state in ('recovery', 'sideload', 'rescue') else None
        entries.append({
            'id': d_id,
            'state': state,
            'true_mode': true_mode,
            'product': kv.get('product', ''),
            'model': kv.get('model', ''),
            'device': kv.get('device', ''),
            'transport_id': kv.get('transport_id', ''),
        })
    return entries, unknown_lines


# ============================================================================
#                 Function parse_fastboot_devices_l_output
# ============================================================================
def parse_fastboot_devices_l_output(stdout: str) -> tuple[list[dict], bool]:
    """Parse `fastboot devices -l` output.

    Returns:
        (entries, has_permission_error) where each entry is a dict with keys:
        'id', 'transport_id'.
    """
    entries = []
    has_permission_error = False
    for raw_line in (stdout or '').splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if 'no permissions' in line.lower():
            has_permission_error = True
            continue
        parts = line.split()
        if len(parts) >= 2 and 'fastboot' in parts[1].lower():
            d_id = parts[0].strip()
            transport = ' '.join(parts[2:]).strip() if len(parts) > 2 else ''
            entries.append({
                'id': d_id,
                'transport_id': transport,
            })
    return entries, has_permission_error


# ============================================================================
#                               Function update_phones
# ============================================================================
def update_phones(device_id, mode=None):
    devices = []
    try:
        phones = get_phones()
        devices = get_device_list()
        # Find the index of the entry you want to replace
        index_to_replace = None
        device_is_found = False

        for i, device in enumerate(phones):
            if device.id == device_id:
                index_to_replace = i
                device = None
                device_is_found = True
                break

        state = None
        if mode:
            if mode in ['device', 'adb', 'recovery', 'sideload', 'rescue', 'safemode', 'recovery_interactive']:
                state = 'adb'
            elif mode in ['fastboot', 'f.b', 'bootloader', 'fastbootd']:
                state = 'f.b'
            else:
                mode = None
            debug(f"mode: {mode}, state: {state}")

        # don't use else here, because mode can be None
        if not mode or not device_is_found:
            state = None
            mode = None
            detected_adb = False
            adb_path = get_adb()
            if adb_path:
                debug(f"{adb_path} -s {device_id} get-state")
                res = run_cmd([adb_path, '-s', device_id, 'get-state'], timeout=15)
                if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                    device_mode = (res.stdout or '').strip()
                    debug(f"device_mode: {device_mode}")
                    state = 'adb'
                    if device_mode in ('recovery', 'sideload', 'rescue'):
                        mode = device_mode
                    device_is_found = True
                    detected_adb = True
            if not detected_adb:
                fastboot_path = get_fastboot()
                if fastboot_path:
                    debug(f"{fastboot_path} devices")
                    res = run_cmd([fastboot_path, 'devices'], timeout=15)
                    if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0 and res.stdout:
                        fb_entries, _ = parse_fastboot_devices_l_output(res.stdout)
                        if any(entry['id'] == device_id for entry in fb_entries):
                            debug("device_mode: f.b")
                            state = 'f.b'
                            device_is_found = True
            debug(f"mode: None, state: {state}")

        if mode in ['recovery', 'sideload', 'rescue']:
            device = Device(device_id, 'adb', mode)
        else:
            device = Device(device_id, state)
        known_devices = load_devices_json() or {}
        known_data = get_device_entry(device_id, devices=known_devices)
        if state:
            device.light_init(known_device_data=known_data)
        device_details = device.get_device_details(known_device_data=known_data or {})
        print(f"Device: {device_details}")

        # If the device is not in the list, but is found, append it
        if index_to_replace is None and device_details != "ERROR" and device:
            phones.append(device)
            devices.append(device_details)

        # Replace the entry at the found index with the new device_details or remove if it does not exist
        if index_to_replace is not None:
            if device_details != "ERROR" and device:
                phones[index_to_replace] = device
                devices[index_to_replace] = device_details
                debug(f"Device found, updating device entry: {device_id}")
                set_phone_id(device.id)
            else:
                with contextlib.suppress(Exception):
                    debug(f"Device not found, removing device details for entry: {device_id}")
                    del phones[index_to_replace]
                    del devices[index_to_replace]
                    set_phone_id(None)

        set_phones(phones)
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while updating phones.")
        traceback.print_exc()
        puml(":Encountered an error;<<#red>>\n", True)
        puml(f"note right\n{e}\nend note\n")

    set_device_list(devices)
    return devices


# ============================================================================
#                               Function _init_device_parallel
# Initialize a single device in parallel using Option 1B lightweight probe.
# Returns (idx, device_details, device, device_id, device_name, hardware, model, duration) or None on error.
# ============================================================================
def _init_device_parallel(device_info):
    idx, d_id, mode, true_mode, device_type, meta, existing_device, known_data = device_info
    try:
        dev_init_start = time.time()
        reused = False
        if (
            existing_device is not None
            and existing_device.mode == ('adb' if device_type == 'adb' else 'f.b')
            and existing_device.true_mode == (true_mode or ('adb' if device_type == 'adb' else 'f.b'))
            and (not meta.get('transport_id') or not existing_device.transport_id or existing_device.transport_id == meta.get('transport_id'))
        ):
            device = existing_device
            # Refresh -l metadata and invalidate volatile caches while preserving per-boot static caches
            if meta.get('product'):
                device._adb_product = meta['product']
            if meta.get('model'):
                device._adb_model = meta['model']
            if meta.get('device'):
                device._adb_device = meta['device']
            if meta.get('transport_id'):
                device.transport_id = meta['transport_id']
            device.invalidate_volatile_caches()
            reused = True
        else:
            if device_type == 'adb':
                device = Device(
                    d_id,
                    'adb',
                    true_mode,
                    product=meta.get('product', ''),
                    model=meta.get('model', ''),
                    device_codename=meta.get('device', ''),
                    transport_id=meta.get('transport_id', ''),
                )
            else:
                device = Device(
                    d_id,
                    'f.b',
                    transport_id=meta.get('transport_id', ''),
                )

        device.light_init(known_device_data=known_data)
        device_details = device.get_device_details(known_device_data=known_data or {})
        dev_init_duration = time.time() - dev_init_start

        hardware = getattr(device, 'hardware', '') or ''
        model = getattr(device, 'model', '') or ''
        device_name = getattr(device, 'display_model', '') or hardware

        return (idx, device_details, device, d_id, device_name, hardware, model, dev_init_duration, reused)
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Error initializing device {d_id}: {e}")
        traceback.print_exc()
        return None


# ============================================================================
#                               Function get_connected_devices
# ============================================================================
def get_connected_devices(respect_device_filter=True, scan_all=False):
    devices = []
    phones = []
    detected_devices_map = {}  # device_id -> {'hardware': ..., 'model': ..., 'device_name': ...}
    devices_to_init = []
    scan_start = time.time()
    device_init_times = []

    try:
        adb_path = get_adb()
        fastboot_path = get_fastboot()

        # Load known devices.json ONCE and map existing Device objects for cache reuse
        known_devices = load_devices_json() or {}
        existing_by_id = {p.id: p for p in (get_phones() or []) if getattr(p, 'id', None)}

        # Run `adb devices -l` and `fastboot devices -l` in parallel
        def _query_adb():
            if not adb_path:
                return None, 0.0
            t0 = time.time()
            res = run_cmd([adb_path, 'devices', '-l'], timeout=60, encoding='utf-8')
            return res, time.time() - t0

        def _query_fastboot():
            if not fastboot_path:
                return None, 0.0
            t0 = time.time()
            res = run_cmd([fastboot_path, 'devices', '-l'], timeout=30, encoding='utf-8')
            return res, time.time() - t0

        adb_res, adb_duration = None, 0.0
        fb_res, fb_duration = None, 0.0
        with ThreadPoolExecutor(max_workers=2) as list_exec:
            f_adb = list_exec.submit(_query_adb) if adb_path else None
            f_fb = list_exec.submit(_query_fastboot) if fastboot_path else None
            if f_adb is not None:
                adb_res, adb_duration = f_adb.result()
            if f_fb is not None:
                fb_res, fb_duration = f_fb.result()

        # Process ADB devices
        if adb_path:
            debug(f"ADB command: {adb_path} devices -l (took {adb_duration:.2f}s)")
            if adb_res and isinstance(adb_res, subprocess.CompletedProcess):
                debug(f"Return Code: {adb_res.returncode}")
                debug(f"Stdout: {adb_res.stdout}")
                debug(f"Stderr: {adb_res.stderr}")
                if adb_res.stdout:
                    adb_entries, unknown_lines = parse_adb_devices_l_output(adb_res.stdout)
                    for entry in adb_entries:
                        d_id = entry['id']
                        mode = entry['state']
                        true_mode = entry['true_mode']
                        adb_model_clean = entry['model'].replace('_', ' ') if entry['model'] else ''
                        adb_hw = entry['device'] or entry['product'] or ''

                        detected_devices_map[d_id] = {
                            'hardware': adb_hw,
                            'model': adb_model_clean,
                            'device_name': format_device_model_display(adb_model_clean, adb_hw) or adb_hw,
                        }

                        if not scan_all and respect_device_filter and not is_device_enabled(d_id, devices=known_devices):
                            print(f"Device {d_id} is filtered, skipping...")
                            continue

                        devices_to_init.append((
                            len(devices_to_init),
                            d_id,
                            mode,
                            true_mode,
                            'adb',
                            entry,
                            existing_by_id.get(d_id),
                            get_device_entry(d_id, devices=known_devices),
                        ))
                    for unknown_line in unknown_lines:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unknown device state: {unknown_line}\n")
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while getting connected adb devices.")
        else:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: adb command is not found!")

        # Process Fastboot devices
        if fastboot_path:
            debug(f"Fastboot command: {fastboot_path} devices -l (took {fb_duration:.2f}s)")
            if fb_res and isinstance(fb_res, subprocess.CompletedProcess):
                debug(f"Return Code: {fb_res.returncode}")
                debug(f"Stdout: {fb_res.stdout}")
                debug(f"Stderr: {fb_res.stderr}")
                if fb_res.stdout:
                    fb_entries, has_perm_error = parse_fastboot_devices_l_output(fb_res.stdout)
                    if has_perm_error:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: No permissions to access fastboot device\nsee [http://developer.android.com/tools/device.html]")
                        puml(":No permissions to access fastboot device;<<#red>>\n", True)
                    for entry in fb_entries:
                        d_id = entry['id']
                        detected_devices_map.setdefault(d_id, {'hardware': '', 'model': '', 'device_name': ''})

                        if not scan_all and respect_device_filter and not is_device_enabled(d_id, devices=known_devices):
                            print(f"Device {d_id} is filtered, skipping...")
                            continue

                        devices_to_init.append((
                            len(devices_to_init),
                            d_id,
                            'fastboot',
                            None,
                            'fastboot',
                            entry,
                            existing_by_id.get(d_id),
                            get_device_entry(d_id, devices=known_devices),
                        ))
        else:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while getting fastboot devices.")

        # Initialize enabled devices in parallel using ThreadPoolExecutor
        if devices_to_init:
            parallel_start = time.time()
            print(f"Initializing {len(devices_to_init)} device(s) in parallel...")
            ordered_results: list[Any] = [None] * len(devices_to_init)
            with ThreadPoolExecutor(max_workers=min(len(devices_to_init), 8)) as executor:
                future_to_device = {
                    executor.submit(_init_device_parallel, device_info): device_info for device_info in devices_to_init
                }

                for future in as_completed(future_to_device):
                    result = future.result()
                    if result:
                        idx = result[0]
                        ordered_results[idx] = result

            for result in ordered_results:
                if not result:
                    continue
                _idx, device_details, device, d_id, device_name, hardware, model, duration, reused = result
                devices.append(device_details)
                phones.append(device)
                device_init_times.append((d_id, duration))
                debug(f"Device {d_id} initialization ({'cached' if reused else 'fresh'}) took {duration:.2f}s")
                detected_devices_map[d_id] = {
                    'hardware': hardware,
                    'model': model,
                    'device_name': device_name,
                }

            parallel_duration = time.time() - parallel_start
            print(f"Parallel device initialization completed in {parallel_duration:.2f}s")

        # Single batched load+save to devices.json for all detected & disconnected devices
        sync_scanned_devices(detected_devices_map)

        set_phones(phones)

        # Print timing summary
        scan_duration = time.time() - scan_start
        print(f"Device scan completed in {scan_duration:.2f}s")
        if device_init_times:
            phones_by_id = {p.id: p for p in phones}
            total_init_time = sum(t[1] for t in device_init_times)
            avg_init_time = total_init_time / len(device_init_times)
            print(f"  Total device initialization: {total_init_time:.2f}s (avg: {avg_init_time:.2f}s per device)")
            for d_id, duration in device_init_times:
                dev_obj = phones_by_id.get(d_id)
                known_entry = get_device_entry(d_id, devices=known_devices) or {}
                custom_label = (known_entry.get('custom_label') or '').strip()
                if custom_label:
                    display_label = custom_label
                else:
                    det_entry = detected_devices_map.get(d_id) or {}
                    display_label = (
                        (det_entry.get('device_name') or '').strip()
                        or format_device_model_display(known_entry.get('model', ''), known_entry.get('hardware', ''))
                        or (known_entry.get('device_name') or '').strip()
                        or (getattr(dev_obj, 'display_model', '') or '').strip()
                        or (getattr(dev_obj, 'hardware', '') or '').strip()
                    )
                label_suffix = f" ({display_label})" if display_label and display_label != d_id else ""
                unlock_suffix = ""
                if dev_obj is not None and dev_obj.true_mode == 'adb':
                    if dev_obj._user_unlocked is True:
                        unlock_suffix = f"  [First Unlock (AFU): Unlocked ({dev_obj._user_state or 'AFU'})]"
                    elif dev_obj._user_unlocked is False:
                        unlock_suffix = f"  [⚠️ First Unlock (AFU): LOCKED - Before First Unlock ({dev_obj._user_state or 'RUNNING_LOCKED'})]"
                    else:
                        unlock_suffix = "  [First Unlock (AFU): Unknown]"
                print(f"    {d_id}{label_suffix}: {duration:.2f}s{unlock_suffix}")
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while getting connected devices.")
        traceback.print_exc()
        puml(":Encountered an error;<<#red>>\n", True)
        puml(f"note right\n{e}\nend note\n")

    set_device_list(devices)
    return devices


# ============================================================================
#                               Function _recv_exact_with_stop
# ============================================================================
def _recv_exact_with_stop(
    sock: socket.socket,
    n: int,
    stop_event: threading.Event,
    deadline: float | None = None,
    external_stop_event: threading.Event | None = None,
) -> bytes | None:
    """Receive exactly `n` bytes from `sock`, returning `None` on EOF, stop, or deadline."""
    chunks = bytearray()
    while len(chunks) < n:
        if stop_event.is_set() or (external_stop_event is not None and external_stop_event.is_set()):
            return None
        if deadline is not None and time.monotonic() >= deadline:
            return None
        try:
            chunk = sock.recv(n - len(chunks))
        except socket.timeout:
            continue
        except OSError:
            return None
        if not chunk:
            return None
        chunks.extend(chunk)
    return bytes(chunks)


# ============================================================================
#                               Function _normalize_wait_mode
# ============================================================================
def _normalize_wait_mode(mode: str | None) -> str | None:
    """Normalize ADB/fastboot mode names consistently with `Device.get_device_state()`."""
    raw = (mode or '').strip()
    if not raw:
        return None
    if raw == 'device':
        return 'adb'
    if raw == 'f.b':
        return 'fastboot'
    return raw


# ============================================================================
#                               Function wait_for_device_mode
# ============================================================================
def wait_for_device_mode(
    device_id: str,
    expected_modes: Iterable[str] | None = None,
    exclude_modes: Iterable[str] | None = None,
    timeout: float | None = 15.0,
    poll_interval: float = 0.75,
    stop_event: threading.Event | None = None,
    update: bool = False,
) -> str | None:
    """Wait event-driven for `device_id` to appear in a matching ADB or Fastboot mode.

    Uses ADB `host:track-devices-l` TCP push notifications (with `adb get-state` fallback)
    and lightweight `fastboot devices -l` polling in parallel without touching the UI
    `DeviceMonitor`. Returns normalized mode (`'adb'`, `'recovery'`, `'sideload'`, `'rescue'`,
    or `'fastboot'`), or `None` on timeout/cancellation.
    """
    if not device_id:
        return None

    expected: set[str] | None = None
    if expected_modes is not None:
        expected = {m for m in (_normalize_wait_mode(x) for x in expected_modes) if m}
        if not expected:
            return None

    excluded: set[str] = set()
    if exclude_modes is not None:
        excluded = {m for m in (_normalize_wait_mode(x) for x in exclude_modes) if m}

    # --------------------------------------------
    # Sub Function                        _matches
    # --------------------------------------------
    def _matches(mode: str | None) -> bool:
        norm = _normalize_wait_mode(mode)
        if not norm or norm in excluded:
            return False
        return expected is None or norm in expected

    adb_path = get_adb()
    fastboot_path = get_fastboot()
    watch_fastboot = (expected is None or 'fastboot' in expected) and ('fastboot' not in excluded) and bool(fastboot_path)
    watch_adb = (expected is None or bool(expected - excluded - {'fastboot'})) and bool(adb_path)

    if not watch_adb and not watch_fastboot:
        return None

    deadline = (time.monotonic() + float(timeout)) if timeout is not None else None
    poll_step = max(0.2, float(poll_interval))
    internal_stop = threading.Event()
    found_event = threading.Event()
    state_lock = threading.Lock()
    detected: dict[str, str | None] = {'mode': None}
    active_sock_holder: list[socket.socket | None] = [None]

    # --------------------------------------------
    # Sub Function                    _should_stop
    # --------------------------------------------
    def _should_stop() -> bool:
        return (
            internal_stop.is_set()
            or found_event.is_set()
            or (stop_event is not None and stop_event.is_set())
        )

    # --------------------------------------------
    # Sub Function                      _remaining
    # --------------------------------------------
    def _remaining() -> float | None:
        if deadline is None:
            return None
        return max(0.0, deadline - time.monotonic())

    # --------------------------------------------
    # Sub Function                     _close_sock
    # --------------------------------------------
    def _close_sock(sock: socket.socket | None = None) -> None:
        with state_lock:
            target = sock if sock is not None else active_sock_holder[0]
            if active_sock_holder[0] is target:
                active_sock_holder[0] = None
        if target is not None:
            with contextlib.suppress(Exception):
                target.shutdown(socket.SHUT_RDWR)
            with contextlib.suppress(Exception):
                target.close()

    # --------------------------------------------
    # Sub Function                         _record
    # --------------------------------------------
    def _record(mode: str | None) -> bool:
        norm = _normalize_wait_mode(mode)
        if not _matches(norm):
            return False
        with state_lock:
            if detected['mode'] is None:
                detected['mode'] = norm
                found_event.set()
                internal_stop.set()
                return True
        return False

    # --------------------------------------------
    # Sub Function                _open_track_sock
    # --------------------------------------------
    def _open_track_sock() -> socket.socket | None:
        port = DeviceMonitor._get_adb_server_port()
        for cmd in ('host:track-devices-l', 'host:track-devices'):
            if _should_stop():
                return None
            rem = _remaining()
            if rem is not None and rem <= 0:
                return None
            sock: socket.socket | None = None
            try:
                conn_timeout = min(1.5, rem) if rem is not None else 1.5
                sock = socket.create_connection(('127.0.0.1', port), timeout=max(0.2, conn_timeout))
                sock.settimeout(0.4)
                sock.sendall(f"{len(cmd):04x}{cmd}".encode('ascii'))
                status = _recv_exact_with_stop(sock, 4, internal_stop, deadline=deadline, external_stop_event=stop_event)
                if status == b'OKAY':
                    with state_lock:
                        if _should_stop():
                            sock.close()
                            return None
                        active_sock_holder[0] = sock
                    return sock
                with contextlib.suppress(Exception):
                    sock.close()
            except OSError:
                if sock is not None:
                    with contextlib.suppress(Exception):
                        sock.close()
                return None
        return None

    # --------------------------------------------
    # Sub Function                 _watch_adb_loop
    # --------------------------------------------
    def _watch_adb_loop() -> None:
        while not _should_stop():
            rem = _remaining()
            if rem is not None and rem <= 0:
                break
            sock = _open_track_sock()
            if sock is not None:
                try:
                    while not _should_stop():
                        len_hdr = _recv_exact_with_stop(
                            sock, 4, internal_stop, deadline=deadline, external_stop_event=stop_event
                        )
                        if len_hdr is None:
                            break
                        try:
                            payload_len = int(len_hdr.decode('ascii'), 16)
                        except ValueError:
                            break
                        payload_bytes = b''
                        if payload_len > 0:
                            data = _recv_exact_with_stop(
                                sock, payload_len, internal_stop, deadline=deadline, external_stop_event=stop_event
                            )
                            if data is None:
                                break
                            payload_bytes = data
                        payload = payload_bytes.decode('utf-8', errors='replace')
                        entries, _unknown = parse_adb_devices_l_output(payload)
                        for entry in entries:
                            if entry.get('id') == device_id and _record(entry.get('state')):
                                return
                except Exception as e:
                    debug(f"wait_for_device_mode ADB track error: {e}")
                finally:
                    _close_sock(sock)
                if _should_stop():
                    break
                rem = _remaining()
                wait_s = min(0.5, rem) if rem is not None else 0.5
                if wait_s > 0:
                    internal_stop.wait(wait_s)
                continue

            # Fallback if ADB server TCP port is unreachable/not yet running
            assert adb_path
            try:
                cmd_timeout = min(5.0, max(0.5, rem)) if rem is not None else 5.0
                res = run_cmd([adb_path, '-s', device_id, 'get-state'], timeout=cmd_timeout, encoding='utf-8', quiet=True)
                if _should_stop():
                    break
                if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                    if _record(res.stdout):
                        return
            except Exception as e:
                debug(f"wait_for_device_mode adb get-state fallback error: {e}")

            rem = _remaining()
            wait_s = min(poll_step, rem) if rem is not None else poll_step
            if wait_s <= 0:
                break
            internal_stop.wait(wait_s)

    # --------------------------------------------
    # Sub Function            _watch_fastboot_loop
    # --------------------------------------------
    def _watch_fastboot_loop() -> None:
        assert fastboot_path
        while not _should_stop():
            rem = _remaining()
            if rem is not None and rem <= 0:
                break
            try:
                cmd_timeout = min(5.0, max(0.5, rem)) if rem is not None else 5.0
                res = run_cmd([fastboot_path, 'devices', '-l'], timeout=cmd_timeout, encoding='utf-8', quiet=True)
                if _should_stop():
                    break
                if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                    fb_entries, _perm = parse_fastboot_devices_l_output(res.stdout or '')
                    if any(entry.get('id') == device_id for entry in fb_entries):
                        if _record('fastboot'):
                            return
            except Exception as e:
                debug(f"wait_for_device_mode fastboot poll error: {e}")

            rem = _remaining()
            wait_s = min(poll_step, rem) if rem is not None else poll_step
            if wait_s <= 0:
                break
            internal_stop.wait(wait_s)

    threads: list[threading.Thread] = []
    if watch_adb:
        threads.append(threading.Thread(target=_watch_adb_loop, name="pf-wait-adb", daemon=True))
    if watch_fastboot:
        threads.append(threading.Thread(target=_watch_fastboot_loop, name="pf-wait-fb", daemon=True))

    try:
        for t in threads:
            t.start()

        while not _should_stop():
            rem = _remaining()
            if rem is not None and rem <= 0:
                break
            wait_tick = min(0.15, rem) if rem is not None else 0.15
            if found_event.wait(wait_tick):
                break
    finally:
        internal_stop.set()
        _close_sock()
        for t in threads:
            if t.is_alive() and t is not threading.current_thread():
                with contextlib.suppress(Exception):
                    t.join(timeout=1.0)

    found_mode = detected['mode']
    if update and found_mode:
        update_phones(device_id, found_mode)
    return found_mode


