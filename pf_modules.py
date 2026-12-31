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
import copy
import fnmatch
import math
import ntpath
import os
import shutil
import socket
import sqlite3 as sl
import sys
import tempfile
import threading
import time
import traceback
import zipfile
from datetime import datetime

import wx
from packaging.version import parse
from platformdirs import user_data_dir, user_config_dir, user_cache_dir, user_log_dir
from i18n import _

from constants import *
from file_editor import FileEditor
from magisk_downloads import MagiskDownloads
from message_box_ex import MessageBoxEx
from phone import Device, get_connected_devices, update_phones, wait_for_device_mode
from runtime import *

console_widget = None
_bootloader_metadata_processed_this_session = set()
_bootloader_metadata_printed_this_session = set()


# ============================================================================
#                               Class FlashFile
# ============================================================================
class FlashFile():
    def __init__(self, linenum: int | str = '', platform = '', type = '', command = '', action = '', arg1 = '', arg2 = ''):
        # Instance variables
        self.linenum = linenum
        self.platform = platform
        self.type = type
        self.command = command
        self.action = action
        self.arg1 = arg1
        self.arg2 = arg2

    @property
    def full_line(self):
        response = f"{self.command} {self.action} {self.arg1} {self.arg2}"
        return response.strip()

    @property
    def sync_line(self):
        if self.type in ['init', 'sleep']:
            response = self.type
        elif self.type in ['path', 'if_block']:
            # don't include
            response = ''
        else:
            response = f"{self.command} {self.action} {self.arg1} {self.arg2}"
        return response.strip()


# ============================================================================
#                       Function check_platform_tools
# ============================================================================
def check_platform_tools(self):
    try:
        if sys.platform == "win32":
            adb_binary = 'adb.exe'
            fastboot_binary = 'fastboot.exe'
        else:
            adb_binary = 'adb'
            fastboot_binary = 'fastboot'
        if self.config.platform_tools_path:
            adb = os.path.join(self.config.platform_tools_path, adb_binary)
            fastboot = os.path.join(self.config.platform_tools_path, fastboot_binary)
            if os.path.exists(fastboot) and os.path.exists(adb):
                print(f"\nℹ️ {datetime.now():%Y-%m-%d %H:%M:%S} Selected Platform Tools Path:\n{self.config.platform_tools_path}")
                adb = os.path.join(self.config.platform_tools_path, adb_binary)
                fastboot = os.path.join(self.config.platform_tools_path, fastboot_binary)
                set_adb(adb)
                set_fastboot(fastboot)
                set_adb_sha256(sha256(adb))
                set_fastboot_sha256(sha256(fastboot))
                res = identify_sdk_version(self)
                print(f"SDK Version:      {get_sdk_version()}")
                print(f"Adb SHA256:       {get_adb_sha256()}")
                print(f"Fastboot SHA256:  {get_fastboot_sha256()}")
                puml(f":Selected Platform Tools;\nnote left: {self.config.platform_tools_path}\nnote right:{get_sdk_version()}\n")
                if res == -1:
                    return -1
                set_android_product_out(self.config.platform_tools_path)
                return
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: The selected path {self.config.platform_tools_path} does not have adb and or fastboot")
                puml(f":Selected Platform Tools;<<#red>>\nnote left: {self.config.platform_tools_path}\nnote right:The selected path does not have adb and or fastboot\n")
                self.config.platform_tools_path = None
                set_adb(None)
                set_fastboot(None)
        else:
            print("Android Platform Tools is not found.")
    except Exception as e:
        traceback.print_exc()
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while checking for platform tools.")

    with contextlib.suppress(Exception):
        if self.config.platform_tools_path:
            self.platform_tools_picker.SetPath(self.config.platform_tools_path)
            set_android_product_out(self.config.platform_tools_path)
        else:
            self.platform_tools_picker.SetPath('')
            return -1


# ============================================================================
#                   Function _confirm_slot_partition_mismatch
# ============================================================================
def _confirm_slot_partition_mismatch(device, partitions):
    metadata = device.get_bootloader_metadata()
    if metadata is None:
        return True
    mismatches = [
        partition for partition in partitions
        if (metadata.slot_comparison.get(partition) or '').startswith('Different')
    ]
    if not mismatches:
        return True

    partition_text = ', '.join(mismatches)
    message = _(
        "The following partitions differ between slots: %(partitions)s.\n\n"
        "Flashing these partitions to both slots may cause boot or compatibility problems.\n"
        "Continue regardless?"
    ) % {'partitions': partition_text}
    print(f"⚠️ WARNING: Slot partition mismatch before flashing both slots: {partition_text}")
    puml(f":Slot partition mismatch before flashing both slots: {partition_text};<<#orange>>\n")
    dlg = wx.MessageDialog(
        None, message, _('Slot mismatch warning'),
        wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING,
    )
    result = dlg.ShowModal()
    dlg.Destroy()
    if result != wx.ID_YES:
        print("User aborted flashing both slots because slot partitions differ.")
        puml(":User aborted flashing both slots due to slot mismatch;<<#pink>>\n}")
        return False
    print("User chose to continue despite slot partition mismatches.")
    puml(":User chose to continue despite slot partition mismatches;<<#orange>>\n")
    return True


# ============================================================================
#                   Function _get_security_patch_mismatches
# ============================================================================
def _get_security_patch_mismatches(metadata, source_security_patches, target_slots):
    mismatches = []
    for partition, source_patch in source_security_patches.items():
        descriptor = f'com.android.build.{partition}.security_patch'
        for slot in target_slots.get(partition, ()):
            slot_props = metadata.avb_props.get(f'{partition}_{slot}', {})
            device_patch = slot_props.get(descriptor)
            if device_patch and source_patch != device_patch:
                mismatches.append((partition, slot, source_patch, device_patch))
    return mismatches


# ============================================================================
#                   Function _confirm_security_patch_mismatch
# ============================================================================
def _confirm_security_patch_mismatch(device, partition_images, target_slots):
    if not partition_images or not target_slots:
        return True
    metadata = device.get_bootloader_metadata()
    if metadata is None:
        return True

    source_security_patches = {}
    for partition, image_path in partition_images.items():
        if not image_path or not os.path.isfile(image_path):
            continue
        image_info = get_boot_image_info(image_path)
        if isinstance(image_info, dict):
            security_patch = image_info.get(
                f'com.android.build.{partition}.security_patch'
            )
            if security_patch:
                source_security_patches[partition] = security_patch

    mismatches = _get_security_patch_mismatches(
        metadata, source_security_patches, target_slots
    )
    if not mismatches:
        return True

    details = '\n'.join(
        f"{partition}_{slot}: image {image_patch}, device {device_patch}"
        for partition, slot, image_patch, device_patch in mismatches
    )
    message = _(
        "The selected image security patch date does not match the target slot partition.\n\n"
        "%(details)s\n\nContinue flashing anyway?"
    ) % {'details': details}
    print(f"⚠️ WARNING: Security patch date mismatch before flashing:\n{details}")
    puml(":Security patch date mismatch before flashing;<<#orange>>\n")
    dlg = wx.MessageDialog(
        None, message, _('Security patch mismatch'),
        wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING,
    )
    result = dlg.ShowModal()
    dlg.Destroy()
    if result != wx.ID_YES:
        print("User aborted flashing because security patch dates differ.")
        puml(":User aborted flashing due to security patch mismatch;<<#pink>>\n}")
        return False
    print("User chose to continue despite security patch date mismatches.")
    puml(":User chose to continue despite security patch date mismatches;<<#orange>>\n")
    return True


# ============================================================================
#                   Function _extract_known_partition_images_from_zip
# ============================================================================
def _extract_known_partition_images_from_zip(zip_path, output_dir):
    partition_images = {}
    try:
        with zipfile.ZipFile(zip_path) as image_zip:
            for partition in ('boot', 'init_boot', 'vendor_boot', 'vendor_kernel_boot'):
                member = next(
                    (
                        item for item in image_zip.infolist()
                        if os.path.basename(item.filename) == f'{partition}.img'
                    ),
                    None,
                )
                if member is None:
                    continue
                image_path = os.path.join(output_dir, f'{partition}.img')
                with image_zip.open(member) as source, open(image_path, 'wb') as target:
                    shutil.copyfileobj(source, target)
                partition_images[partition] = image_path
    except (OSError, zipfile.BadZipFile) as error:
        debug(f"Unable to inspect partition images in {zip_path}: {error}")
    return partition_images


# ============================================================================
#                    Function _report_bootloader_ar_values
# ============================================================================
def _report_bootloader_ar_values(image_values, compare_device=True, print_values=True):
    if not image_values:
        return
    if print_values:
        for image_name, values in image_values.items():
            print(f"Bootloader AR values in {image_name}:")
            for name in ('sec_ar', 'nonsec_ar'):
                if name in values:
                    print(f"    {name}: {values[name]}")

    if not compare_device:
        return

    device = get_phone(True)
    if not device:
        return
    metadata = device.get_bootloader_metadata()
    if metadata is None:
        return

    current_values = {'sec_ar': [], 'nonsec_ar': []}
    for partition_values in metadata.bootloader_image_ar.values():
        for name in current_values:
            value = partition_values.get(name)
            if value is not None:
                current_values[name].append(value)

    implications = []
    for image_name, values in image_values.items():
        for name, image_value in values.items():
            try:
                try:
                    parsed_image_value = int(image_value, 0)
                except ValueError:
                    parsed_image_value = int(image_value)
                parsed_current_values = [
                    int(value, 0) if not value.isdecimal() else int(value)
                    for value in current_values[name]
                ]
            except (TypeError, ValueError):
                continue
            if parsed_current_values and parsed_image_value > max(parsed_current_values):
                implications.append(
                    f"{image_name}: {name} {image_value} > current {max(parsed_current_values)}"
                )

    if implications:
        details = '\n'.join(implications)
        message = _(
            "The selected factory or OTA image has anti-rollback implications.\n\n%(details)s\n\n"
            "Flashing may permanently prevent returning to firmware with lower rollback indexes."
        ) % {'details': details}
        print(f"⚠️ WARNING: Selected image has ARB implications.\n{details}")
        puml(":Selected firmware has ARB implications;<<#orange>>\n")
        dlg = wx.MessageDialog(None, message, _('Anti-rollback warning'), wx.OK | wx.ICON_WARNING)
        dlg.ShowModal()
        dlg.Destroy()


# ============================================================================
#                Function _bootloader_metadata_cache_key
# ============================================================================
def _bootloader_metadata_cache_key(package_dir):
    return os.path.normcase(os.path.abspath(package_dir))


# ============================================================================
#                    Function _print_bootloader_metadata
# ============================================================================
def _print_bootloader_metadata(metadata):
    if metadata.get('bootloader_version'):
        print(f"Bootloader version: {metadata['bootloader_version']}")
    ar_values = metadata.get('ar', {})
    if ar_values:
        _report_bootloader_ar_values(
            {'saved firmware metadata': ar_values},
            compare_device=False,
        )


# ============================================================================
#                 Function print_saved_bootloader_metadata
# ============================================================================
def print_saved_bootloader_metadata(package_dir, force=False):
    metadata = load_bootloader_image_metadata(package_dir)
    if not metadata:
        return False
    cache_key = _bootloader_metadata_cache_key(package_dir)
    if force or cache_key not in _bootloader_metadata_printed_this_session:
        _print_bootloader_metadata(metadata)
        _bootloader_metadata_printed_this_session.add(cache_key)
    return True


# ============================================================================
#                 Function _report_saved_bootloader_metadata
# ============================================================================
def _report_saved_bootloader_metadata(package_dir):
    metadata = load_bootloader_image_metadata(package_dir)
    if not metadata:
        return False
    print_saved_bootloader_metadata(package_dir)
    ar_values = metadata.get('ar', {})
    if ar_values:
        _report_bootloader_ar_values(
            {'saved firmware metadata': ar_values},
            print_values=False,
        )
    return True


# ============================================================================
#                  Function _report_bootloader_image_ar
# ============================================================================
def _report_bootloader_image_ar(image_files):
    image_values = {}
    bootloader_version = ''
    for image_path in image_files:
        if os.path.basename(image_path) == 'abl.img':
            bootloader_version = get_bootloader_version_from_image(image_path)
            if bootloader_version:
                print(f"Bootloader version: {bootloader_version}")
        values = get_bootloader_image_ar(image_path)
        if values:
            image_values[os.path.basename(image_path)] = values
    _report_bootloader_ar_values(image_values)
    ar_values = {}
    for image_name in ('gsa_bl1.img', 'bl1.img'):
        value = image_values.get(image_name, {}).get('sec_ar')
        if value is not None:
            ar_values['sec_ar'] = value
            break
    nonsec_ar = image_values.get('abl.img', {}).get('nonsec_ar')
    if nonsec_ar is not None:
        ar_values['nonsec_ar'] = nonsec_ar
    return {
        'bootloader_version': bootloader_version,
        'ar': ar_values,
    }


# ============================================================================
#                   Function _report_factory_bootloader_ar
# ============================================================================
def _report_factory_bootloader_ar(factory_zip_path):
    try:
        with zipfile.ZipFile(factory_zip_path) as factory_zip:
            bootloader_members = [
                member for member in factory_zip.infolist()
                if os.path.basename(member.filename).startswith('bootloader-')
                and member.filename.endswith('.img')
            ]
            if not bootloader_members:
                return {}
            bootloader_version = ''
            for member in bootloader_members:
                filename = os.path.basename(member.filename)
                version_match = re.match(r'^bootloader-[^-]+-(.+)\.img$', filename)
                if version_match:
                    bootloader_version = version_match.group(1)
                    print(f"Bootloader version: {bootloader_version}")

        partitions = get_factory_bootloader_partitions(factory_zip_path)
        image_values = {}
        secure_partition = next(
            (partition for partition in ('gsa_bl1', 'bl1') if partition in partitions),
            None,
        )
        if secure_partition:
            values = get_factory_bootloader_ar(factory_zip_path, secure_partition)
            if values:
                image_values[f'bootloader {secure_partition}'] = values
        if 'abl' in partitions:
            values = get_factory_bootloader_ar(factory_zip_path, 'abl')
            if values:
                image_values['bootloader abl'] = values
        _report_bootloader_ar_values(image_values)
        return {
            'bootloader_version': bootloader_version,
            'ar': {
                name: value
                for values in image_values.values()
                for name, value in values.items()
            },
        }
    except (OSError, zipfile.BadZipFile) as error:
        debug(f"Unable to read bootloader images from {factory_zip_path}: {error}")
        return {}


# ============================================================================
#                Function _extract_ota_bootloader_metadata
# ============================================================================
def _extract_ota_bootloader_metadata(firmware_path):
    path_to_7z = get_path_to_7z()
    if not path_to_7z or not os.path.exists(firmware_path):
        return {}
    try:
        with tempfile.TemporaryDirectory() as temp_dir:
            result = subprocess.run(
                [path_to_7z, 'x', '-bd', '-y', f'-o{temp_dir}', firmware_path, 'payload.bin'],
                capture_output=True,
                encoding='ISO-8859-1',
                errors='replace',
                env=get_env_variables(),
            )
            payload_path = os.path.join(temp_dir, 'payload.bin')
            if result.returncode != 0 or not os.path.exists(payload_path):
                debug(f"Could not extract payload.bin for bootloader metadata: {result.stderr}")
                return {}

            partition_dir = os.path.join(temp_dir, 'partitions')
            os.makedirs(partition_dir, exist_ok=True)
            if extract_payload(
                payload_path,
                out=partition_dir,
                diff=False,
                old='old',
                images='abl,gsa_bl1,bl1',
            ) != 0:
                return {}
            image_paths = [
                os.path.join(partition_dir, f'{partition}.img')
                for partition in ('abl', 'gsa_bl1', 'bl1')
                if os.path.exists(os.path.join(partition_dir, f'{partition}.img'))
            ]
            return _report_bootloader_image_ar(image_paths) if image_paths else {}
    except Exception as error:
        debug(f"Could not extract OTA bootloader metadata: {error}")
        return {}


# ============================================================================
#                 Function ensure_firmware_bootloader_metadata
# ============================================================================
def ensure_firmware_bootloader_metadata(firmware_path, package_sig, is_ota, force_print=False):
    if not firmware_path or not package_sig:
        return False
    package_dir = os.path.join(get_config_path(), 'factory_images', package_sig)
    metadata = load_bootloader_image_metadata(package_dir)
    if metadata:
        if force_print:
            print_saved_bootloader_metadata(package_dir, force=True)
        return True

    if is_ota:
        metadata = _extract_ota_bootloader_metadata(firmware_path)
    else:
        metadata = _report_factory_bootloader_ar(firmware_path)
    if not metadata or not (metadata.get('ar') or metadata.get('bootloader_version')):
        return False
    if not save_bootloader_image_metadata(package_dir, metadata):
        return False

    cache_key = _bootloader_metadata_cache_key(package_dir)
    _bootloader_metadata_printed_this_session.add(cache_key)
    return True


# ============================================================================
#                               Function set_android_product_out
# ============================================================================
def set_android_product_out(sdk_path):
    # add the SDK path to to ANDROID_PRODUCT_OUT env
    env_vars = get_env_variables()
    env_vars["ANDROID_PRODUCT_OUT"] = f"{sdk_path}"
    set_env_variables(env_vars)


# ============================================================================
#                               Function populate_boot_list
# ============================================================================
def populate_boot_list(self, sortColumn=None, sorting_direction='ASC', select_first_item=False):
    try:
        self.list.DeleteAllItems()
        con = get_db_con()
        if con is None:
            return None
        sql = """
            SELECT
                BOOT.id as boot_id,
                BOOT.boot_hash,
                BOOT.file_path as boot_path,
                BOOT.is_patched,
                BOOT.patch_method,
                BOOT.magisk_version,
                BOOT.hardware,
                BOOT.epoch as boot_date,
                PACKAGE.id as package_id,
                PACKAGE.boot_hash as package_boot_hash,
                PACKAGE.type as package_type,
                PACKAGE.package_sig,
                PACKAGE.file_path as package_path,
                PACKAGE.epoch as package_date,
                BOOT.is_odin,
                PACKAGE.full_ota
            FROM BOOT
            JOIN PACKAGE_BOOT
                ON BOOT.id = PACKAGE_BOOT.boot_id
            JOIN PACKAGE
                ON PACKAGE.id = PACKAGE_BOOT.package_id
        """
        # Apply filter if show all is not selected
        parameters = []
        if not self.config.show_all_boot:
            rom_path = ''
            firmware_path = ''
            if self.config.show_custom_rom_options and self.config.custom_rom and self.config.advanced_options:
                rom_path = self.config.custom_rom_path
            if self.config.firmware_path:
                firmware_path = self.config.firmware_path
            sql += """
                WHERE
                    (BOOT.is_patched = 0 AND PACKAGE.file_path IN (?, ?))
                    OR
                    (BOOT.is_patched = 1 AND PACKAGE.boot_hash IN (
                        SELECT PACKAGE.boot_hash
                        FROM BOOT
                        JOIN PACKAGE_BOOT
                            ON BOOT.id = PACKAGE_BOOT.boot_id
                        JOIN PACKAGE
                            ON PACKAGE.id = PACKAGE_BOOT.package_id
                        WHERE
                            (BOOT.is_patched = 0 AND PACKAGE.file_path IN (?, ?))
                    ))
            """
            parameters.extend([firmware_path, rom_path, firmware_path, rom_path])

        # Clear the previous sort order arrows
        for i in range(self.list.GetColumnCount()):
            col = self.list.GetColumn(i)
            col_text = col.Text.rstrip(" ▲▼")
            col.SetImage(-1)
            col.SetText(f"{col_text}  ")
            self.list.SetColumn(i, col)

        # Order the query results based on the sortColumn and sorting_direction if provided
        if sortColumn is not None:
            # Set the sort order arrow for the current column
            col = self.list.GetColumn(sortColumn - 1)
            col_text = col.Text.strip()
            if sorting_direction == 'ASC':
                col.SetText(f"{col_text} ▲")
                col.SetImage(-1)
            elif sorting_direction == 'DESC':
                col.SetText(f"{col_text} ▼")
                col.SetImage(-1)
            self.list.SetColumn(sortColumn - 1, col)

            # Get the column name based on the sortColumn number
            column_map = {
                1: 'BOOT.boot_hash',
                2: 'PACKAGE.boot_hash',
                3: 'PACKAGE.package_sig',
                4: 'BOOT.magisk_version',
                5: 'BOOT.patch_method',
                6: 'BOOT.hardware',
                7: 'BOOT.epoch',
                8: 'PACKAGE.file_path'
            }
            column_name = column_map.get(sortColumn, '')
            if column_name:
                sql += f" ORDER BY {column_name} {sorting_direction};"
        else:
            # Add default sorting
            sql += " ORDER BY BOOT.is_patched ASC, BOOT.epoch ASC;"

        with con:
            data = con.execute(sql, parameters)
            i = 0
            full_ota = None
            paths_to_update = []  # Store boot_id and new paths for updating after loop
            selected_unpatched_index = None

            for row in data:
                boot_id = row[0]
                boot_hash = row[1][:8] or ''
                boot_path = row[2]  # Original boot path
                package_boot_hash = row[9][:8] or ''
                package_sig = row[11] or ''
                patched_with_version = str(row[5]) or ''
                patch_method = row[4] or ''
                hardware = row[6] or ''
                ts = datetime.fromtimestamp(row[7])
                boot_date = ts.strftime('%Y-%m-%d %H:%M:%S')
                package_path = row[12] or ''
                if self.config.firmware_path == package_path:
                    full_ota = row[15]

                if select_first_item and selected_unpatched_index is None and row[3] == 0:
                    selected_unpatched_index = i

                # Path verification logic to handle modified pf_home
                if not os.path.exists(boot_path) and "boot_images4" in boot_path:
                    try:
                        path_parts = boot_path.split("boot_images4", 1)
                        right_side = "boot_images4" + path_parts[1]
                        new_path = os.path.join(self.config.pf_home, right_side)

                        if os.path.exists(new_path):
                            # Store for batch update after the loop
                            paths_to_update.append((boot_id, new_path))
                    except Exception as e:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Processing boot path during list population: {e}")

                index = self.list.InsertItem(i, boot_hash)                     # boot_hash (SHA1)
                self.list.SetItem(index, 1, package_boot_hash)                 # package_boot_hash (Source SHA1)
                self.list.SetItem(index, 2, package_sig)                       # package_sig (Package Fingerprint)
                self.list.SetItem(index, 3, patched_with_version)              # patched_with_version
                self.list.SetItem(index, 4, patch_method)                      # patched_method
                self.list.SetItem(index, 5, hardware)                          # hardware
                self.list.SetItem(index, 6, boot_date)                         # boot_date
                self.list.SetItem(index, 7, package_path)                      # package_path
                img_index = -1
                if patch_method == 'special' or (
                    patch_method in ['root', 'app', 'other'] and is_special_magisk_version(patched_with_version)
                ):
                    img_index = 7  # magisk_special image index
                elif patch_method in ['root', 'app', 'other']:
                    img_index = 0  # magisk image index
                elif 'apatch' in patch_method:
                    img_index = 1  # apatch image index
                elif 'kernelsu-next' in patch_method:
                    img_index = 2  # kernelsu-next image index
                elif 'kernelsu' in patch_method:
                    img_index = 3  # kernelsu image index
                elif 'sukisu' in patch_method:
                    img_index = 4  # sukisu image index
                elif 'wild_ksu' in patch_method:
                    img_index = 5  # wild_ksu image index
                elif 'bakasu' in patch_method:
                    img_index = 6  # bakasu image index
                if row[3] and img_index != -1:
                    self.list.SetItemColumnImage(i, 0, img_index)
                else:
                    self.list.SetItemColumnImage(i, 0, -1)
                self.list.SetItemData(i, boot_id)  # Store boot_id for later reference
                i += 1

            # Update the database with the new paths
            if paths_to_update:
                try:
                    with con:
                        for boot_id, new_path in paths_to_update:
                            con.execute("UPDATE BOOT SET file_path = ? WHERE id = ?", (new_path, boot_id))
                    print(f"ℹ️ Updated {len(paths_to_update)} boot paths in database")
                except Exception as e:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to update boot paths in database: {e}")

            if i > 0 and full_ota is not None:
                set_ota(self, bool(full_ota))

        auto_resize_boot_list(self)

        if select_first_item and selected_unpatched_index is not None:
            rect = self.list.GetItemRect(selected_unpatched_index)
            class _FakeEvent:
                def __init__(self, pos):
                    self._pos = pos

                def GetPosition(self):
                    return self._pos

            self._on_boot_selected(_FakeEvent((rect.x + 1, rect.y + 1)))
        else:
            self.config.boot_id = None
            self.config.selected_boot_md5 = None
            set_boot(None)
            set_selected_boot_partition(None)
            if hasattr(self, 'selected_partition_label'):
                self.selected_partition_label.SetLabel("")
            if self.config.flash_mode != 'customFlash':
                set_flash_button_state(self)
            if self.list.ItemCount == 0 :
                if self.config.firmware_path:
                    print("\nPlease Process the firmware!")
            else:
                print("\nPlease select a boot image!")
            self.update_widget_states()
        # we need to do this, otherwise the focus goes on the next control, which is a radio button, and undesired.
        self.process_firmware.SetFocus()
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while populating boot list")
        puml(":Encountered an error while populating boot list;<<#red>>\n")
        traceback.print_exc()


# ============================================================================
#                               Function auto_resize_boot_list
# ============================================================================
def auto_resize_boot_list(self):
    try:
        # auto size columns to largest text, including the header (except the last column)
        cw = 0
        column_widths = copy.deepcopy(self.boot_column_widths)
        for i in range(self.list.ColumnCount - 1):
            self.list.SetColumnWidth(i, -1)  # Set initial width to -1 (default)
            width = self.list.GetColumnWidth(i)
            self.list.SetColumnWidth(i, -2)  # Auto-size column width to largest text
            width = max(width, self.list.GetColumnWidth(i), column_widths[i])  # Get the maximum width
            if width > column_widths[i]:
                column_widths[i] = width  # Store / update the width in the array
            self.list.SetColumnWidth(i, width)  # Set the column width
            cw += width

        # Set the last column width to the available room
        pad = self.list.FromDIP(20) if hasattr(self.list, "FromDIP") else 20
        min_last_col = self.list.FromDIP(120) if hasattr(self.list, "FromDIP") else 120
        available_width = max(min_last_col, self.list.GetClientSize().Width - cw - pad)
        self.list.SetColumnWidth(self.list.ColumnCount - 1, available_width)
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while auto resizing boot list")
        puml(":Encountered an error while auto resizing boot list;<<#red>>\n")
        traceback.print_exc()


# ============================================================================
#                               Function extract_sdk_version
# ============================================================================
def extract_sdk_version(sdk_version):
    if not sdk_version:
        return None
    match = re.match(r'^(?:\d+:)?[vr]?(\d+(?:\.\d+)+)', str(sdk_version).strip(), re.IGNORECASE)
    return match.group(1) if match else None


# ============================================================================
#                               Function identify_sdk_version
# ============================================================================
def identify_sdk_version(self):
    try:
        sdk_version = None
        set_sdk_version(None)
        set_sdk_state(False)
        # Let's grab the adb version
        if get_adb():
            theCmd = f"\"{get_adb()}\" --version"
            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess) and res.stdout:
                # Split lines based on mixed EOL formats
                lines = re.split(r'\r?\n', res.stdout)
                for line in lines:
                    stripped = line.lstrip()
                    if stripped.startswith('Version'):
                        parts = stripped.split()
                        if len(parts) < 2:
                            continue
                        sdk_version = parts[1]
                        set_sdk_version(sdk_version)
                        sdkver = extract_sdk_version(sdk_version)
                        if sdkver is None:
                            print(f"\n⚠️ {datetime.now():%Y-%m-%d %H:%M:%S} WARNING: Could not parse Android Platform Tools version {sdk_version}")
                            message = (
                                _("Could not determine if Android Platform Tools version %s is supported.\n") % sdk_version +
                                _("Using an unsupported or old version can cause flashing issues.\n") +
                                _("Are you sure you want to continue?")
                            )
                            dlg = wx.MessageDialog(
                                parent=None,
                                message=message,
                                caption=_("Unrecognized Android Platform Tools Version"),
                                style=wx.YES_NO | wx.NO_DEFAULT | wx.ICON_EXCLAMATION
                            )
                            result = dlg.ShowModal()
                            dlg.Destroy()
                            puml(f":Selected Platform Tools;<<#orange>>\nnote left: {self.config.platform_tools_path}\nnote right:WARNING: Could not parse Android Platform Tools version {sdk_version}\n")
                            if result == wx.ID_YES:
                                print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User accepted the unrecognized version {sdk_version} of Android platform tools.")
                                set_sdk_state(True)
                                puml(":User wanted to proceed regardless;<<#orange>>\n")
                            else:
                                print("Unrecognized Android platform tools version is not accepted. For your protection, disabling device selection.")
                                print("Please select a valid Android SDK.\n")
                            break
                        # If version is old treat it as bad SDK
                        if parse(sdkver) < parse(SDKVERSION) or (sdkver in ('34.0.0', '34.0.1', '34.0.2', '34.0.3', '34.0.4')):
                            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Detected old or problematic Android Platform Tools version {sdk_version}")
                            # confirm if you want to use older version
                            message = (
                                _("You have an old or problematic Android platform Tools version %s \n") % sdk_version +
                                _("You are strongly advised to update before continuing.\n") +
                                _("Are you sure you want to continue?")
                            )
                            dlg = wx.MessageDialog(
                                parent=None,
                                message=message,
                                caption=_("Bad Android Platform Tools"),
                                style=wx.YES_NO | wx.NO_DEFAULT | wx.ICON_EXCLAMATION
                            )
                            result = dlg.ShowModal()
                            dlg.Destroy()
                            puml(f":Selected Platform Tools;<<#red>>\nnote left: {self.config.platform_tools_path}\nnote right:ERROR: Detected old or problematic Android Platform Tools version {sdk_version}\n")
                            if result == wx.ID_YES:
                                print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User accepted the bad version {sdk_version} of Android platform tools.")
                                set_sdk_state(True)
                                puml(":User wanted to proceed regardless;<<#red>>\n")
                            else:
                                print("Bad Android platform tools is not accepted. For your protection, disabling device selection.")
                                print("Please update Android SDK.\n")
                            break
                        else:
                            set_sdk_state(True)
                            break
            elif res and isinstance(res, subprocess.CompletedProcess) and res.stderr:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: {res.stderr}")

        self.update_widget_states()
        if get_sdk_state():
            return

        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Android Platform Tools version is not available or is too old.")
        print("                           For your protection, disabling device selection.")
        print("                           Please select valid Android SDK.\n")
        puml(":For your protection, disabled device selection;<<#pink>>\n")
        self.config.device = None
        self.device_choice.SetItems([''])
        self.device_choice.Select(-1)
        return -1
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while identifying sdk version")
        puml(":Encountered an error while identifying sdk version;<<#red>>\n")
        traceback.print_exc()


# ============================================================================
#                               Function get_flash_settings
# ============================================================================
def get_flash_settings(self):
    try:
        message = ''
        message_en = ''
        isPatched = ''

        p_custom_rom = self.config.show_custom_rom_options and self.config.custom_rom and self.config.advanced_options
        p_custom_rom_path = self.config.custom_rom_path
        boot = get_boot()
        device = get_phone()
        if not device:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: You must first select a valid device.")
            self.clear_device_selection()
            return

        message_en += "Android SDK Version:    %s\n" %get_sdk_version()
        message_en += "Device:                 %s %s %s\n" % (self.config.device, device.hardware, device.build)
        message_en += "Factory Image:          %s\n" % self.config.firmware_path
        if p_custom_rom and p_custom_rom_path:
            message_en += "Custom Rom:             %s\n" % str(p_custom_rom)
            message_en += "Custom Rom File:        %s\n" % p_custom_rom_path
            rom_file = ntpath.basename(p_custom_rom_path)
            set_custom_rom_file(rom_file)
        if not boot: return ''
        message_en += "\nBoot image:             %s / %s \n" % ((boot.boot_hash or '')[:8], (boot.package_boot_hash or '')[:8])
        message_en += "                        From: %s\n" % boot.package_path
        if boot and boot.is_patched:
            if boot.patch_method:
                message_en += "                        Patched with %s on %s method:        %s\n" % (boot.magisk_version, boot.hardware, boot.patch_method)
            else:
                message_en += "                        Patched with %s on %s\n" % (boot.magisk_version, boot.hardware)
        message_en += "\nFlash Mode:             %s\n" % self.config.flash_mode
        message_en += "\n"

        # translate the message
        message += _("Android SDK Version:    %s\n") %get_sdk_version()
        message += _("Device:                 %s %s %s\n") % (self.config.device, device.hardware, device.build)
        message += _("Factory Image:          %s\n") % self.config.firmware_path
        if p_custom_rom and p_custom_rom_path:
            message += _("Custom Rom:             %s\n") % str(p_custom_rom)
            message += _("Custom Rom File:        %s\n") % p_custom_rom_path
            rom_file = ntpath.basename(p_custom_rom_path)
            set_custom_rom_file(rom_file)
        if not boot: return ''
        message += _("\nBoot image:             %s / %s \n") % ((boot.boot_hash or '')[:8], (boot.package_boot_hash or '')[:8])
        message += _("                        From: %s\n") % boot.package_path
        if boot and boot.is_patched:
            if boot.patch_method:
                message += _("                        Patched with %s on %s method:        %s\n") % (boot.magisk_version, boot.hardware, boot.patch_method)
            else:
                message += _("                        Patched with %s on %s\n") % (boot.magisk_version, boot.hardware)
        message += _("\nFlash Mode:             %s\n") % self.config.flash_mode
        message += "\n"

        return message
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while getting flash settings")
        puml(":Encountered an error while while getting flash settings;<<#red>>\n")
        traceback.print_exc()


# ============================================================================
#                               Function adb_kill_server
# ============================================================================
def adb_kill_server(self):
    try:
        if get_adb():
            if getattr(self, 'device_monitor', None) is not None:
                self.device_monitor.pause_for_adb_kill()
            print("Invoking adb kill-server ...")
            puml(":adb kill-server;\n", True)
            theCmd = f"\"{get_adb()}\" kill-server"
            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0:
                print("returncode: 0")
                puml(f":Succeeded;<<#palegreen>>\n")
                connected_devices = get_connected_devices()
                if hasattr(self, '_set_device_choice_items'):
                    self._set_device_choice_items(connected_devices)
                else:
                    self.device_choice.SetItems(connected_devices)
                self._select_configured_device()
                return 0
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not kill adb server.\n")
                print(f"Return Code: {res.returncode}")
                print(f"Stdout: {res.stdout}")
                print(f"Stderr: {res.stderr}")
                puml(f":**Failed**\n{res.stderr}\n{res.stdout};<<#red>>\n")
                return -1
        else:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Missing Android platform tools.\n")
            puml(f":Missing Android platform tools;<<#red>>\n")
            return -1
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while killing adb server.")
        puml(":Encountered an error while killing adb server;<<#red>>\n")
        traceback.print_exc()


# ============================================================================
#                          Function adb_kill_server_on_exit
# ============================================================================
def adb_kill_server_on_exit(timeout: float = 3.0):
    """Stop the ADB server on application exit without respawning it."""
    try:
        adb = get_adb()
        if not adb:
            return
        env = get_env_variables() or os.environ
        host = env.get('ANDROID_ADB_SERVER_ADDRESS') or os.environ.get('ANDROID_ADB_SERVER_ADDRESS') or '127.0.0.1'
        raw_port = env.get('ANDROID_ADB_SERVER_PORT') or os.environ.get('ANDROID_ADB_SERVER_PORT') or '5037'
        try:
            port = int(str(raw_port).strip())
            if not (1 <= port <= 65535):
                port = 5037
        except Exception:
            port = 5037
        # Skip spawning adb if no server is currently listening
        try:
            with socket.create_connection((host, port), timeout=0.5):
                pass
        except OSError:
            return
        print("Killing ADB server on exit ...")
        puml(":adb kill-server (on exit);\n", True)
        kwargs = {
            'stdin': subprocess.DEVNULL,
            'stdout': subprocess.PIPE,
            'stderr': subprocess.PIPE,
            'timeout': timeout,
            'env': env,
        }
        if sys.platform == 'win32':
            kwargs['creationflags'] = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
        subprocess.run([adb, 'kill-server'], **kwargs)
    except subprocess.TimeoutExpired:
        print(f"\n⚠️ {datetime.now():%Y-%m-%d %H:%M:%S} WARNING: adb kill-server timed out on exit.")
    except Exception as e:
        debug(f"Encountered an error while killing adb server on exit: {e}")


# ============================================================================
#                               Function set_flash_button_state
# ============================================================================
def set_flash_button_state(self):
    try:
        boot = get_boot()
        factory_images = os.path.join(get_config_path(), 'factory_images')
        if boot and boot.boot_path and os.path.exists(boot.boot_path) and boot.package_sig and os.path.exists(os.path.join(factory_images, boot.package_sig)):
            self.flash_button.Enable()
        else:
            self.flash_button.Disable()
            if boot:
                if boot.boot_path and not os.path.exists(boot.boot_path):
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Boot image {boot.boot_path} does not exist.")
                if boot.package_sig and not os.path.exists(os.path.join(factory_images, boot.package_sig)):
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Package {os.path.join(factory_images, boot.package_sig)} does not exist.")
            # else:
            #     print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Boot image is not selected.")
    except Exception:
        traceback.print_exc()
        self.flash_button.Disable()


# ============================================================================
#                               Function select_firmware
# ============================================================================
def select_firmware(self):
    try:
        puml(":Selecting Firmware;\n", True)
        firmware = ntpath.basename(self.config.firmware_path)
        filename, extension = os.path.splitext(firmware)
        extension = extension.lower()
        if extension in ['.zip', '.tgz', '.tar']:
            print(f"The following firmware is selected: {firmware}")

            firmware_hash = None
            if self.config.check_for_firmware_hash_validity:
                print("Calculating SHA-256 checksum of the selected firmware, please wait ...")
                wx.Yield()
                firmware_hash = sha256(self.config.firmware_path)
                print(f"SHA-256: {firmware_hash}")
                puml(f"note right\n{firmware}\nSHA-256: {firmware_hash}\nend note\n")

                # Check to see if the first 8 characters of the checksum is in the filename, Google published firmwares do have this.
                if firmware_hash and firmware_hash[:8] in firmware:
                    print(f"✅ Expected to match {firmware_hash[:8]} in the filename and did. This is good!")
                    puml(f":Checksum matches portion of the filename {firmware};<<#CDFFC8>>\n")
                    self.toast(_("✅ Firmware SHA256 Match"), _("SHA256 of %s%s matches the segment in the filename.") % (filename, extension))
                    set_firmware_hash_validity(True)
                else:
                    print(f"⚠️ WARNING: Expected to match {firmware_hash[:8]} in the {filename}{extension} but didn't, please double check to make sure the checksum is good.")
                    puml(":Unable to match the checksum in the filename;<<#orange>>\n")
                    self.toast(_("⚠️ Firmware SHA256 Mismatch"), _("WARNING! SHA256 of %s%s does not match segments in the filename.\nPlease double check to make sure the checksum is good.") % (filename, extension))
                    set_firmware_hash_validity(False)

            firmware = filename.split("-")
            if len(firmware) == 1:
                set_firmware_model(None)
                set_firmware_id(filename)
            else:
                try:
                    set_firmware_model(firmware[0])
                    if firmware[1] == 'ota' or firmware[0] == 'crDroidAndroid':
                        set_firmware_id(f"{firmware[0]}-{firmware[1]}-{firmware[2]}")
                        self.config.firmware_is_ota = True
                    else:
                        set_firmware_id(f"{firmware[0]}-{firmware[1]}")
                        self.config.firmware_is_ota = False
                except Exception as e:
                    traceback.print_exc()
                    set_firmware_model(None)
                    set_firmware_id(filename)
            set_ota(self, self.config.firmware_is_ota)
            package_sig = get_firmware_id()
            if package_sig:
                ensure_firmware_bootloader_metadata(
                    self.config.firmware_path,
                    package_sig,
                    self.config.firmware_is_ota,
                    force_print=True,
                )
            populate_boot_list(self)
            if self.config.flash_mode != 'customFlash':
                if get_firmware_id():
                    set_flash_button_state(self)
                else:
                    self.flash_button.Disable()
            self.update_widget_states()
            if self.config.check_for_firmware_hash_validity:
                return firmware_hash
            else:
                return 'Checksum validity check is disabled!'
        else:
            print(f"{datetime.now():%Y-%m-%d %H:%M:%S} ERROR: The selected file {firmware} is not a valid archive file.")
            puml(":The selected firmware is not valid;<<#red>>\n")
            self.config.firmware_path = None
            self.firmware_picker.SetPath('')
            return 'Select Pixel Firmware'
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while selecting ota/firmware file:")
        puml(":Encountered an error while selecting ota/firmware file;<<#red>>\n")
        traceback.print_exc()


# ============================================================================
#                               Function process_file
# ============================================================================
def process_file(self, file_type):
    try:
        print("")
        print("==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} PixelFlasher {VERSION}         Processing {file_type} file ...")
        print("==============================================================================")
        print(f"Low memory option:     {self.config.low_mem}")
        print(get_printable_memory())
        puml(f":Process {file_type};<<#cyan>>\n", True)
        config_path = get_config_path()
        path_to_7z = get_path_to_7z()
        boot_images = os.path.join(config_path, get_boot_images_dir())
        tmp_dir_full = os.path.join(config_path, 'tmp')
        con = get_db_con()
        if con is None:
            return None
        cursor = con.cursor()
        start_1 = time.time()
        checksum = ''
        is_odin = False
        is_init_boot = False
        is_stock_boot = False
        image_file_path = None

        is_payload_bin = False
        factory_images = os.path.join(config_path, 'factory_images')
        if file_type == 'firmware':
            is_stock_boot = True
            file_to_process = self.config.firmware_path
            file_ext = os.path.splitext(file_to_process)[1].lower()
            print(f"Factory File:          {file_to_process}")
            file_size = os.path.getsize(file_to_process)
            file_size_gb = file_size / (1024 * 1024 * 1024)
            print(f"File Size:             {file_size_gb:.2f} GB")
            if file_size_gb > 3:
                print("\n!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!")
                print("⚠️ WARNING: The selected firmware file is larger than 3GB.")
                print("This could take a while to process, please be patient.")
                print("!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!\n")
                puml(":Large firmware file detected;<<#orange>>\n")
                wx.Yield()

            puml(f"note right:{file_to_process}\n")
            package_sig = get_firmware_id()
            package_dir_full = os.path.join(factory_images, package_sig or '')
            wx.Yield()
            archive_file_requests = [
                {'file_to_check': 'flash-all.bat', 'nested': False, 'is_recursive': False},
                {'file_to_check': 'flash-all.sh', 'nested': False, 'is_recursive': False},
                {'file_to_check': 'boot.img', 'nested': True, 'is_recursive': False},
                {'file_to_check': 'init_boot.img', 'nested': True, 'is_recursive': False},
                {'file_to_check': 'vbmeta.img', 'nested': True, 'is_recursive': False},
                {'file_to_check': 'vendor_boot.img', 'nested': True, 'is_recursive': False},
                {'file_to_check': 'vendor_kernel_boot.img', 'nested': True, 'is_recursive': False},
            ]
            archive_results = check_archive_contains_files(archive_file_path=file_to_process, file_requests=archive_file_requests)
            wx.Yield()
            found_flash_all_bat = archive_results.get('flash-all.bat', '')
            found_flash_all_sh = archive_results.get('flash-all.sh', '')
            found_boot_img = archive_results.get('boot.img', '')
            found_init_boot_img = archive_results.get('init_boot.img', '')
            found_vbmeta_img = archive_results.get('vbmeta.img', '')
            found_vendor_boot_img = archive_results.get('vendor_boot.img', '')
            found_vendor_kernel_boot_img = archive_results.get('vendor_kernel_boot.img', '')
            found_boot_img_lz4 = ''
            set_firmware_has_init_boot(False)
            set_ota(self, False)
            if found_init_boot_img:
                set_firmware_has_init_boot(True)
                is_init_boot = True
            if found_flash_all_bat and found_flash_all_sh and (get_firmware_hash_validity() or not self.config.check_for_firmware_hash_validity):
                # assume Pixel factory file
                if self.config.check_for_firmware_hash_validity:
                    print("Detected Pixel firmware")
                package_sig = str(found_flash_all_bat).split('/')[0]
                package_dir_full = os.path.join(factory_images, package_sig)
                image_file_path = os.path.join(package_dir_full, f"image-{package_sig}.zip")
                # Unzip the factory image
                wx.Yield()
                debug(f"Unzipping Image: {file_to_process} into {package_dir_full} ...")
                theCmd = f"\"{path_to_7z}\" x -bd -y -o\"{factory_images}\" \"{file_to_process}\""
                debug(theCmd)
                res = run_shell2(theCmd)
                if res and isinstance(res, subprocess.CompletedProcess):
                    debug(f"Return Code: {res.returncode}")
                    debug(f"Stdout: {res.stdout}")
                    debug(f"Stderr: {res.stderr}")
                    if res.returncode != 0:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not extract {file_to_process}")
                        puml(":ERROR: Could not extract image;<<#red>>\n")
                        print("Aborting ...\n")
                        self.toast(_("Process action"), _("❌ Could not extract %s") % file_to_process)
                        return
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not extract {file_to_process}")
                    puml(":ERROR: Could not extract image;<<#red>>\n")
                    print("Aborting ...\n")
                    self.toast(_("Process action"), _("❌ Could not extract %s") % file_to_process)
                    return
                if os.path.exists(image_file_path):
                    print("Possibly the selected image is an official Pixel factory image.")
                    bootloader_metadata = _report_factory_bootloader_ar(file_to_process)
                    if bootloader_metadata:
                        if save_bootloader_image_metadata(package_dir_full, bootloader_metadata):
                            _bootloader_metadata_printed_this_session.add(
                                _bootloader_metadata_cache_key(package_dir_full)
                            )
                            _bootloader_metadata_processed_this_session.add(
                                _bootloader_metadata_cache_key(package_dir_full)
                            )
                else:
                    print("\n!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!")
                    print(f"⚠️ WARNING: Possibly the selected image is a Non-official Pixel factory image.")
                    print("Please check the file you selected, it may not be a valid Pixel factory image.")
                    print("If it is not an official Pixel factory image, please check the author's documentation for more information.")
                    print("Do not flash this image if you are not sure how to proceed, it may brick your device!")
                    print("!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!\n")
                    puml(":Possible Non-Pixel factory image found;<<#orange>>\n")
                    image_file_path = None
                wx.Yield()
            elif found_boot_img or found_init_boot_img:
                print(f"Detected Non Pixel firmware, with: {found_boot_img} {found_init_boot_img}")
                # Check if the firmware file starts with image-* and warn the user or abort
                firmware_file_name = os.path.basename(file_to_process)
                # empty mkdir - Nothing will be extracted here, needed for Non-Pixel factory firmware
                os.makedirs(package_dir_full, exist_ok=True)
                if firmware_file_name.startswith('image-'):
                    title = _("Possibly extracted firmware.")
                    message_en =  "WARNING: It looks like you have extracted the firmware file.\nand selected the image zip from it.\n\n"
                    message_en += "You should not extract the file, please select the downloaded firmware file instead\n\n"
                    message_en += "If this is not the case, and you want to continue with this selection\n"
                    message_en += "Click OK to accept and continue.\n"
                    message_en += "or Hit CANCEL to abort."
                    message =  _("WARNING: It looks like you have extracted the firmware file.\nand selected the image zip from it.\n\n")
                    message += _("You should not extract the file, please select the downloaded firmware file instead\n\n")
                    message += _("If this is not the case, and you want to continue with this selection\n")
                    message += _("Click OK to accept and continue.\n")
                    message += _("or Hit CANCEL to abort.")
                    print(f"\n*** Dialog ***\n{message_en}\n______________\n")
                    puml(":WARNING;<<#orange>>\n", True)
                    puml(f"note right\n{message_en}\nend note\n")
                    dlg = wx.MessageDialog(None, message, title, wx.CANCEL | wx.OK | wx.ICON_EXCLAMATION)
                    result = dlg.ShowModal()
                    if result != wx.ID_OK:
                        print("User pressed cancel.")
                        puml(":User Pressed Cancel to abort;<<#pink>>\n")
                        print("Aborting ...\n")
                        return
                    print("User pressed ok.")
                    puml(":User Pressed OK to continue;\n")
                image_file_path = file_to_process
            elif check_zip_contains_file(file_to_process, "payload.bin", self.config.low_mem):
                is_payload_bin = True
                set_ota(self, True)
                if get_ota() and (get_firmware_hash_validity() or not self.config.check_for_firmware_hash_validity):
                    print("Detected OTA file")
                else:
                    print("Detected a firmware, with payload.bin")
                wx.Yield()
            else:
                # -------------------------
                # Samsung firmware handling
                # -------------------------
                # Get file list from zip
                file_list = get_zip_file_list(file_to_process)
                patterns = {
                    'AP': 'AP_*.tar.md5',
                    'BL': 'BL_*.tar.md5',
                    'HOME_CSC': 'HOME_CSC_*.tar.md5',
                    'CSC': 'CSC_*.tar.md5',
                }
                found_ap = ''
                found_bl = ''
                found_csc = ''
                found_home_csc = ''
                # see if we find AP_*.tar.md5, if yes set is_samsung flag
                if not file_list: return
                for file in file_list:
                    wx.Yield()
                    if not found_ap and fnmatch.fnmatch(file, patterns['AP']):
                        # is_odin = 1
                        is_odin = True
                        print(f"Found {file} file.")
                        found_ap = file
                    if not found_bl and fnmatch.fnmatch(file, patterns['BL']):
                        print(f"Found {file} file.")
                        found_bl = file
                    if not found_home_csc and fnmatch.fnmatch(file, patterns['HOME_CSC']):
                        print(f"Found {file} file.")
                        found_home_csc = file
                    if not found_csc and fnmatch.fnmatch(file, patterns['CSC']):
                        print(f"Found {file} file.")
                        found_csc = file

                # TODO check settings, see if offer samsung extraction options is enabled
                # if yes, offer list of found files to extract
                if found_ap:
                    # assume Samsung firmware
                    print("Detected Samsung firmware")
                    image_file_path = os.path.join(package_dir_full, found_ap)
                    # Unzip the factory image
                    debug(f"Unzipping Image: {file_to_process} into {package_dir_full} ...")
                    theCmd = f"\"{path_to_7z}\" x -bd -y -o\"{package_dir_full}\" \"{file_to_process}\""
                    debug(theCmd)
                    wx.Yield()
                    res = run_shell2(theCmd)
                    wx.Yield()
                    # see if there is boot.img.lz4 in AP file
                    boot_image_file = ''
                    found_boot_img_lz4 = check_archive_contains_file(archive_file_path=image_file_path, file_to_check="boot.img.lz4", nested=False)
                    if found_boot_img_lz4:
                        boot_image_file = "boot.img.lz4"
                    else:
                        # if not look for boot.img (some Samsung devices don't have boot.img.lz4)
                        found_boot_img = check_archive_contains_file(archive_file_path=image_file_path, file_to_check="boot.img", nested=False)
                        if found_boot_img:
                            boot_image_file = "boot.img"
                    if boot_image_file:
                        print(f"Extracting {boot_image_file} from {found_ap} ...")
                        puml(f":Extract {boot_image_file};\n")
                        theCmd = f"\"{path_to_7z}\" x -bd -y -o\"{package_dir_full}\" \"{image_file_path}\" {boot_image_file}"
                        wx.Yield()
                        debug(f"{theCmd}")
                        res = run_shell(theCmd)
                        wx.Yield()
                        # expect ret 0
                        if res and isinstance(res, subprocess.CompletedProcess):
                            debug(f"Return Code: {res.returncode}")
                            debug(f"Stdout: {res.stdout}")
                            debug(f"Stderr: {res.stderr}")
                            if res.returncode != 0:
                                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not extract {boot_image_file}")
                                puml(f":ERROR: Could not extract {boot_image_file};<<#red>>\n")
                                print("Aborting ...\n")
                                self.toast(_("Process action"), _("❌ Could not extract %s") % boot_image_file)
                                return
                            else:
                                if boot_image_file == "boot.img.lz4":
                                    # unpack boot.img.lz4
                                    print(f"Unpacking {boot_image_file} ...")
                                    puml(f":Unpack {boot_image_file};\n")
                                    unpack_lz4(os.path.join(package_dir_full, 'boot.img.lz4'), os.path.join(package_dir_full, 'boot.img'))
                                # Check if it exists
                                if os.path.exists(os.path.join(package_dir_full, 'boot.img')):
                                    found_boot_img = 'boot.img'
                                else:
                                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not unpack {boot_image_file}")
                                    puml(":ERROR: Could not unpack {boot_image_file};<<#red>>\n")
                                    print("Aborting ...\n")
                                    self.toast(_("Process action"), _("❌ Could not unpack %s.") % boot_image_file)
                                    return
                        else:
                            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not extract {boot_image_file}")
                            puml(f":ERROR: Could not extract {boot_image_file};<<#red>>\n")
                            print("Aborting ...\n")
                            self.toast(_("Process action"), _("❌ Could not extract %s.") % boot_image_file)
                            return
                    else:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not find {boot_image_file}")
                        puml(f":ERROR: Could not find {boot_image_file};<<#red>>\n")
                        print("Aborting ...\n")
                        self.toast(_("Process action"), _("❌ Could not find %s.") % boot_image_file)
                        return
                else:
                    print("Detected Unsupported firmware file.")
                    print("Aborting ...")
                    self.toast(_("Process action"), _("⚠️ Detected unsupported firmware."))
                    return
        else:
            file_to_process = self.config.custom_rom_path
            file_ext = os.path.splitext(file_to_process)[1].lower()
            print(f"ROM File:              {file_to_process}")
            file_size = os.path.getsize(file_to_process)
            file_size_gb = file_size / (1024 * 1024 * 1024)
            print(f"File Size:             {file_size_gb:.2f} GB")
            if file_size_gb > 3:
                print("\n!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!")
                print("⚠️ WARNING: The selected ROM file is larger than 3GB.")
                print("This could take a while to process, please be patient.")
                print("!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!\n")
                puml(":Large firmware file detected;<<#orange>>\n")
                wx.Yield()
            wx.Yield()
            found_boot_img = check_archive_contains_file(archive_file_path=file_to_process, file_to_check="boot.img", nested=False)
            wx.Yield()
            found_init_boot_img = check_archive_contains_file(archive_file_path=file_to_process, file_to_check="init_boot.img", nested=False)
            wx.Yield()
            found_vbmeta_img = check_archive_contains_file(archive_file_path=file_to_process, file_to_check="vbmeta.img", nested=False)
            wx.Yield()
            found_vendor_boot_img = check_archive_contains_file(archive_file_path=file_to_process, file_to_check="vendor_boot.img", nested=False)
            wx.Yield()
            found_vendor_kernel_boot_img = check_archive_contains_file(archive_file_path=file_to_process, file_to_check="vendor_kernel_boot.img", nested=False)
            wx.Yield()
            set_rom_has_init_boot(False)
            if found_init_boot_img:
                set_rom_has_init_boot(True)
                is_init_boot = True
            elif check_zip_contains_file(file_to_process, "payload.bin", self.config.low_mem):
                print("Detected a ROM, with payload.bin")
                is_payload_bin = True
            package_sig = get_custom_rom_id()
            package_dir_full = os.path.join(factory_images, package_sig or '')
            image_file_path = file_to_process
            puml(f"note right:{image_file_path}\n")

        # delete all files in tmp folder to make sure we're dealing with new files only.
        wx.Yield()
        delete_all(tmp_dir_full)
        boot_file_name = ''

        if is_payload_bin:
            # extract the payload.bin into a temporary directory
            is_stock_boot = True
            temp_dir = tempfile.TemporaryDirectory()
            temp_dir_path = temp_dir.name
            try:
                print(f"Extracting payload.bin from {file_to_process} ...")
                puml(":Extract payload.bin;\n")
                theCmd = f"\"{path_to_7z}\" x -bd -y -o\"{temp_dir_path}\" \"{file_to_process}\" payload.bin"
                debug(f"{theCmd}")
                wx.Yield()
                res = run_shell(theCmd)
                wx.Yield()
                # expect ret 0
                if res and isinstance(res, subprocess.CompletedProcess):
                    debug(f"Return Code: {res.returncode}")
                    debug(f"Stdout: {res.stdout}")
                    debug(f"Stderr: {res.stderr}")
                    if res.returncode != 0:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not extract payload.bin.")
                        puml(":ERROR: Could not extract payload.bin;<<#red>>\n")
                        print("Aborting ...\n")
                        self.toast(_("Process action"), _("❌ Could not extract payload.bin."))
                        return
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not extract payload.bin.")
                    puml(":ERROR: Could not extract payload.bin;<<#red>>\n")
                    print("Aborting ...\n")
                    self.toast(_("Process action"), _("❌ Could not extract payload.bin."))
                    return
                # extract boot.img, init_boot.img, vbmeta.img from payload.bin, ...
                payload_file_path = os.path.join(temp_dir_path, "payload.bin")
                if not os.path.exists(package_dir_full):
                    os.makedirs(package_dir_full, exist_ok=True)
                if self.config.extra_img_extracts:
                    print("Option to copy extra img files is enabled.")
                    wx.Yield()
                    res = extract_payload(payload_file_path, out=package_dir_full, diff=False, old='old', images='boot,vbmeta,init_boot,dtbo,super_empty,vendor_boot,vendor_kernel_boot,abl,gsa_bl1,bl1')
                    if res != 0:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not extract payload.bin.")
                        puml(":ERROR: Could not extract payload.bin;<<#red>>\n")
                        print("Aborting ...\n")
                        self.toast(_("Process action"), _("❌ Could not extract payload.bin."))
                        return
                    wx.Yield()
                    if os.path.exists(os.path.join(package_dir_full, 'dtbo.img')):
                        dtbo_img_file = os.path.join(package_dir_full, 'dtbo.img')
                        debug(f"Copying {dtbo_img_file}")
                        shutil.copy(dtbo_img_file, os.path.join(tmp_dir_full, 'dtbo.img'), follow_symlinks=True)
                    if os.path.exists(os.path.join(package_dir_full, 'super_empty.img')):
                        super_empty_img_file = os.path.join(package_dir_full, 'super_empty.img')
                        debug(f"Copying {super_empty_img_file}")
                        shutil.copy(super_empty_img_file, os.path.join(tmp_dir_full, 'super_empty.img'), follow_symlinks=True)
                    if os.path.exists(os.path.join(package_dir_full, 'vendor_boot.img')):
                        vendor_boot_img_file = os.path.join(package_dir_full, 'vendor_boot.img')
                        debug(f"Copying {vendor_boot_img_file}")
                        shutil.copy(vendor_boot_img_file, os.path.join(tmp_dir_full, 'vendor_boot.img'), follow_symlinks=True)
                    if os.path.exists(os.path.join(package_dir_full, 'vendor_kernel_boot.img')):
                        vendor_kernel_boot_img_file = os.path.join(package_dir_full, 'vendor_kernel_boot.img')
                        debug(f"Copying {vendor_kernel_boot_img_file}")
                        shutil.copy(vendor_kernel_boot_img_file, os.path.join(tmp_dir_full, 'vendor_kernel_boot.img'), follow_symlinks=True)
                else:
                    print("Extracting files from payload.bin ...")
                    wx.Yield()
                    extract_payload(payload_file_path, out=package_dir_full, diff=False, old='old', images='boot,vbmeta,init_boot,vendor_boot,abl,gsa_bl1,bl1')
                    wx.Yield()
                bootloader_ar_images = [
                    os.path.join(package_dir_full, f'{partition}.img')
                    for partition in ('abl', 'gsa_bl1', 'bl1')
                    if os.path.exists(os.path.join(package_dir_full, f'{partition}.img'))
                ]
                if bootloader_ar_images:
                    bootloader_metadata = _report_bootloader_image_ar(bootloader_ar_images)
                    if bootloader_metadata:
                        if save_bootloader_image_metadata(package_dir_full, bootloader_metadata):
                            _bootloader_metadata_printed_this_session.add(
                                _bootloader_metadata_cache_key(package_dir_full)
                            )
                            _bootloader_metadata_processed_this_session.add(
                                _bootloader_metadata_cache_key(package_dir_full)
                            )
                if os.path.exists(os.path.join(package_dir_full, 'boot.img')):
                    boot_img_file = os.path.join(package_dir_full, 'boot.img')
                    debug(f"Copying {boot_img_file}")
                    shutil.copy(boot_img_file, os.path.join(tmp_dir_full, 'boot.img'), follow_symlinks=True)
                    boot_file_name = 'boot.img'
                if os.path.exists(os.path.join(package_dir_full, 'init_boot.img')):
                    boot_img_file = os.path.join(package_dir_full, 'init_boot.img')
                    debug(f"Copying {boot_img_file}")
                    shutil.copy(boot_img_file, os.path.join(tmp_dir_full, 'init_boot.img'), follow_symlinks=True)
                    boot_file_name = 'init_boot.img'
                    found_init_boot_img = 'True' # This is intentionally a string, all we care is for it to not evaluate to False
                    is_init_boot = True
                if os.path.exists(os.path.join(package_dir_full, 'vendor_boot.img')):
                    boot_img_file = os.path.join(package_dir_full, 'vendor_boot.img')
                    debug(f"Copying {boot_img_file}")
                    shutil.copy(boot_img_file, os.path.join(tmp_dir_full, 'vendor_boot.img'), follow_symlinks=True)
                if os.path.exists(os.path.join(package_dir_full, 'vendor_kernel_boot.img')):
                    boot_img_file = os.path.join(package_dir_full, 'vendor_kernel_boot.img')
                    debug(f"Copying {boot_img_file}")
                    shutil.copy(boot_img_file, os.path.join(tmp_dir_full, 'vendor_kernel_boot.img'), follow_symlinks=True)
            except Exception as e:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered while processing payload.bin")
                traceback.print_exc()
            finally:
                temp_dir.cleanup()
        else:
            if is_odin:
                shutil.copy(os.path.join(package_dir_full, 'boot.img'), os.path.join(tmp_dir_full, 'boot.img'), follow_symlinks=True)
            if image_file_path and not os.path.exists(image_file_path):
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: The firmware file did not have the expected structure / contents.")
                if file_type == 'firmware':
                    print(f"Please check {self.config.firmware_path} to make sure it is a valid factory image file.")
                    puml(":The selected firmware is not valid;<<#red>>\n")
                print("Aborting ...\n")
                self.toast(_("Process action"), _("❌ The selected firmware is not valid."))
                return

            files_to_extract = ''
            boot_file_name = ''
            if found_boot_img:
                boot_file_name = 'boot.img'
                files_to_extract += 'boot.img '
            if found_init_boot_img:
                boot_file_name = 'init_boot.img'
                files_to_extract += 'init_boot.img '
                is_init_boot = True
            if found_vbmeta_img:
                files_to_extract += 'vbmeta.img '
            if found_vendor_boot_img:
                files_to_extract += 'vendor_boot.img '
            if found_vendor_kernel_boot_img:
                files_to_extract += 'vendor_kernel_boot.img '
            files_to_extract = files_to_extract.strip()

            if not is_odin:
                if not files_to_extract:
                    print(f"Nothing to extract from {file_type}")
                    print("Aborting ...")
                    puml(":Nothing to extract from {file_type};<<#red>>\n")
                    self.toast(_("Process action"), _("⚠️ Nothing to extract from %s") % file_type)
                    return

                if image_file_path:
                    print(f"Extracting {files_to_extract} from {image_file_path} ...")
                    print("This could take some more time, please wait ...")
                    puml(f":Extract {files_to_extract};\n")
                    wx.Yield()
                    if file_ext in ['.tgz']:
                        res = extract_from_nested_tgz(image_file_path, files_to_extract, tmp_dir_full)
                        if not res:
                            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not extract {boot_file_name}.")
                            puml(f":ERROR: Could not extract {boot_file_name};<<#red>>\n")
                            self.toast(_("Process action"), _("❌ Could not extract %s") % boot_file_name)
                            print("Aborting ...\n")
                            return
                    else:
                        theCmd = f"\"{path_to_7z}\" x -bd -y -o\"{tmp_dir_full}\" \"{image_file_path}\" {files_to_extract}"
                        debug(f"{theCmd}")
                        wx.Yield()
                        res = run_shell(theCmd)
                        # expect ret 0
                        if res and isinstance(res, subprocess.CompletedProcess):
                            debug(f"Return Code: {res.returncode}")
                            debug(f"Stdout: {res.stdout}")
                            debug(f"Stderr: {res.stderr}")
                            if res.returncode != 0:
                                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not extract {boot_file_name}.")
                                puml(f":ERROR: Could not extract {boot_file_name};<<#red>>\n")
                                self.toast(_("Process action"), _("❌ Could not extract %s") % boot_file_name)
                                print("Aborting ...\n")
                                return
                        else:
                            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not extract {boot_file_name}.")
                            puml(f":ERROR: Could not extract {boot_file_name};<<#red>>\n")
                            self.toast(_("Process action"), _("❌ Could not extract %s") % boot_file_name)
                            print("Aborting ...\n")
                            return

        # sometimes the return code is 0 but no file to extract, handle that case.
        # also handle the case of extraction from payload.bin
        if image_file_path:
            boot_img_file = os.path.join(tmp_dir_full, boot_file_name)
        else:
            boot_img_file = os.path.join(package_dir_full, boot_file_name)
        if not os.path.exists(boot_img_file):
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not extract {boot_file_name}, ")
            print(f"Please make sure the file: {image_file_path} has {boot_file_name} in it.")
            puml(f":ERROR: Could not extract {boot_file_name};<<#red>>\n")
            print("Aborting ...\n")
            self.toast(_("Process action"), _("❌ Could not extract %s") % boot_file_name)
            return

        # get the checksum of the boot_file_name
        wx.Yield()
        checksum = sha1(os.path.join(boot_img_file))
        print(f"sha1 of {boot_file_name}: {checksum}")
        puml(f"note right:sha1 of {boot_file_name}: {checksum}\n")

        # if a matching boot_file_name is not found, store it.
        cached_boot_img_dir_full = os.path.join(boot_images, checksum)
        cached_boot_img_path = os.path.join(cached_boot_img_dir_full, boot_file_name)
        print(f"Checking for cached copy of {boot_file_name}")
        if not os.path.exists(cached_boot_img_dir_full):
            os.makedirs(cached_boot_img_dir_full, exist_ok=True)
        if not os.path.exists(cached_boot_img_path):
            print(f"Cached copy of {boot_file_name} with sha1: {checksum} is not found.")
            print(f"Copying {boot_img_file} to {cached_boot_img_dir_full}")
            shutil.copy(boot_img_file, cached_boot_img_dir_full, follow_symlinks=True)
        else:
            print(f"Found a cached copy of {file_type} {boot_file_name} sha1={checksum}")

        # we need to copy boot.img for Pixel 7, 7P, 7a .. so that we can do live boot or KernelSu Patching.
        if image_file_path:
            if found_init_boot_img and os.path.exists(os.path.join(tmp_dir_full, 'boot.img')):
                shutil.copy(os.path.join(tmp_dir_full, 'boot.img'), cached_boot_img_dir_full, follow_symlinks=True)
            # we copy vbmeta.img so that we can do selective vbmeta verity / verification patching.
            if found_vbmeta_img and os.path.exists(package_dir_full):
                shutil.copy(os.path.join(tmp_dir_full, 'vbmeta.img'), package_dir_full, follow_symlinks=True)
            if found_vendor_boot_img and os.path.exists(package_dir_full):
                shutil.copy(os.path.join(tmp_dir_full, 'vendor_boot.img'), package_dir_full, follow_symlinks=True)
                shutil.copy(os.path.join(tmp_dir_full, 'vendor_boot.img'), cached_boot_img_dir_full, follow_symlinks=True)
            if found_vendor_kernel_boot_img and os.path.exists(package_dir_full):
                shutil.copy(os.path.join(tmp_dir_full, 'vendor_kernel_boot.img'), package_dir_full, follow_symlinks=True)
                shutil.copy(os.path.join(tmp_dir_full, 'vendor_kernel_boot.img'), cached_boot_img_dir_full, follow_symlinks=True)
        else:
            if found_init_boot_img and os.path.exists(os.path.join(package_dir_full, 'boot.img')):
                shutil.copy(os.path.join(package_dir_full, 'boot.img'), cached_boot_img_dir_full, follow_symlinks=True)
            if os.path.exists(os.path.join(package_dir_full, 'vendor_boot.img')):
                shutil.copy(os.path.join(package_dir_full, 'vendor_boot.img'), cached_boot_img_dir_full, follow_symlinks=True)
            if os.path.exists(os.path.join(package_dir_full, 'vendor_kernel_boot.img')):
                shutil.copy(os.path.join(package_dir_full, 'vendor_kernel_boot.img'), cached_boot_img_dir_full, follow_symlinks=True)

        # Let's see if we have a record for the firmware/rom being processed
        print(f"Checking DB entry for PACKAGE: {file_to_process}")
        package_id = 0
        cursor.execute(f"SELECT ID, boot_hash FROM PACKAGE WHERE package_sig = '{package_sig}' AND file_path = '{file_to_process}'")
        data = cursor.fetchall()
        if len(data) > 0:
            package_id = data[0][0]
            print(f"Found a previous {file_type} PACKAGE record id={package_id} for package_sig: {package_sig} Firmware: {file_to_process}")
            print(f"Package ID: {package_id}")
        else:
            # create PACKAGE db record
            print(f"Creating DB entry for PACKAGE: {file_to_process}")
            sql = 'INSERT INTO PACKAGE (boot_hash, type, package_sig, file_path, epoch, full_ota ) values(?, ?, ?, ?, ?, ?) ON CONFLICT (file_path) DO NOTHING'
            data = checksum, file_type, package_sig, file_to_process, time.time(), self.config.firmware_is_ota
            try:
                cursor.execute(sql, data)
                con.commit()
                package_id = cursor.lastrowid
                print(f"Package ID: {package_id}")
            except Exception as e:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error.")
                traceback.print_exc()

        # Let's see if we already have an entry for the BOOT
        wx.Yield()
        print(f"Checking DB entry for BOOT: {checksum}")
        boot_id = 0
        cursor.execute(f"SELECT ID FROM BOOT WHERE boot_hash = '{checksum}'")
        data = cursor.fetchall()
        if len(data) > 0:
            boot_id = data[0][0]
            print(f"Found a previous BOOT record id={boot_id} for boot_hash: {checksum}")
            print(f"Boot_ID: {boot_id}")
        else:
            # create BOOT db record
            print(f"Creating DB entry for BOOT: {checksum}")
            sql = 'INSERT INTO BOOT (boot_hash, file_path, is_patched, magisk_version, hardware, epoch, patch_method, is_odin, is_stock_boot, is_init_boot) values(?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (boot_hash) DO NOTHING'
            data = checksum, cached_boot_img_path, 0, '', '', time.time(), '', is_odin, is_stock_boot, is_init_boot
            try:
                cursor.execute(sql, data)
                con.commit()
                boot_id = cursor.lastrowid
                print(f"Boot ID: {boot_id}")
            except Exception as e:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error.")
                traceback.print_exc()

        # Let's see if we already have an entry for the PACKAGE_BOOT
        print(f"Checking DB entry for PACKAGE_BOOT: package_id = '{package_id}' AND boot_id = '{boot_id}")
        cursor.execute(f"SELECT package_id, boot_id FROM PACKAGE_BOOT WHERE package_id = '{package_id}' AND boot_id = '{boot_id}'")
        data = cursor.fetchall()
        if len(data) > 0:
            package_boot_id = data[0][0]
            print(f"Found a previous PACKAGE_BOOT record for package_id: {package_id},  boot_id: {boot_id}")
            print(f"Package_Boot row id: {package_boot_id}")
        else:
        # create PACKAGE_BOOT db record
            print(f"Creating PACKAGE_BOOT record, package_id: {package_id} boot_id: {boot_id}")
            sql = 'INSERT INTO PACKAGE_BOOT (package_id, boot_id, epoch) values(?, ?, ?) ON CONFLICT (package_id, boot_id) DO NOTHING'
            data = package_id, boot_id, time.time()
            try:
                cursor.execute(sql, data)
                con.commit()
                package_boot_id = cursor.lastrowid
                print(f"Package_Boot row id: {package_boot_id}")
            except Exception as e:
                print(f"Record PACKAGE_BOOT record, package_id: {package_id} boot_id: {boot_id} already exists")
                traceback.print_exc()

        set_db(con)
        populate_boot_list(self)
        end_1 = time.time()
        print(f"Process {file_type} time: {math.ceil(end_1 - start_1)} seconds")
        print("------------------------------------------------------------------------------\n")
        self.toast(_("Process action"), _("✅ Process %s time: %s seconds") % (file_type, math.ceil(end_1 - start_1)))
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while processing ota/firmware file:")
        traceback.print_exc()


# ============================================================================
#                               Function process_flash_all_file
# ============================================================================
def process_flash_all_file(filepath):
    if not os.path.exists(filepath):
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR! File: {filepath} not found.")
        return "ERROR"
    try:
        cwd = os.getcwd()
        flash_file_lines = []
        with open(filepath) as fp:
            #1st line, platform
            line = fp.readline()
            filetype = ''
            if line[:9] == "@ECHO OFF":
                filetype = 'bat'
            elif line[:9] == "#!/bin/sh":
                filetype = 'sh'
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unexpected first line: {line} in file: {filepath}")
            flash = FlashFile(1, platform = filetype, type = "init", command = line.strip())
            flash_file_lines.append(flash)

            cnt = 1
            in_if_block = False
            if_block_data = ''
            while line:
                line = fp.readline()

                #---------------------------------
                # Line that should not be captured
                if line.strip() == '':
                    # blank line, ignore it
                    continue
                elif line[:2] == "::":
                    # comment line windows, ignore it
                    continue
                elif line[:1] == "#":
                    # comment line Linux, ignore it
                    continue
                elif line[:10] == "pause >nul":
                    # pause line, ignore it
                    continue
                elif line[:4] == "exit":
                    # exit line, ignore it
                    continue
                elif line[:26] == "echo Press any key to exit":
                    # exit line, ignore it
                    continue

                #-----------------------
                # line that are relevant
                elif line[:4] == "if !":
                    # if line to check fastboot version, grab it differently (all as one block)
                    in_if_block = True
                    if_block_data += line
                    continue
                elif line[:7] == "  echo ":
                    # part of the previous if, grab it differently (all as one block)
                    if in_if_block:
                        if_block_data += line
                    continue
                elif line[:6] == "  exit":
                    # part of the previous if, grab it differently (all as one block)
                    if in_if_block:
                        if_block_data += line
                    continue
                elif line[:2] == "fi":
                    # part of the previous if, grab it differently (all as one block)
                    if in_if_block:
                        if_block_data += line
                    in_if_block = False
                    flash = FlashFile(cnt, platform = filetype, type = "if_block", command = if_block_data.strip())
                    flash_file_lines.append(flash)
                    continue
                elif line[:5] == "PATH=":
                    flash = FlashFile(cnt, platform = filetype, type = "path", command = line.strip())
                    flash_file_lines.append(flash)
                    continue

                elif line[:5] == "ping " or line[:6] == "sleep ":
                    flash = FlashFile(cnt, platform = filetype, type = "sleep", command = line.strip())
                    flash_file_lines.append(flash)
                    continue

                elif line[:8] == "fastboot":
                    parts = line.split()
                    if parts[1] == 'flash':
                        flash = FlashFile(cnt, platform = filetype, type = "fastboot", command = "fastboot", action = "flash", arg1 = parts[2], arg2 = parts[3])
                        flash_file_lines.append(flash)
                        continue
                    elif parts[1] == 'reboot-bootloader':
                        flash = FlashFile(cnt, platform = filetype, type = "fastboot", command = "fastboot", action = "reboot-bootloader")
                        flash_file_lines.append(flash)
                        continue
                    elif parts[1] == '-w' and parts[2] == 'update':
                        flash = FlashFile(cnt, platform = filetype, type = "fastboot", command = "fastboot", action = "-w update", arg1 = parts[3])
                        flash_file_lines.append(flash)
                        continue
                    else:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR! Encountered an unexpected fastboot line while parsing {filepath}")
                        print(line)
                        return "ERROR"

                #-----------------
                # Unexpected lines
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR! Encountered an unexpected line while parsing {filepath}")
                    print(line)
                    return "ERROR"

                cnt += 1
            return flash_file_lines
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while processing flash_all file")
        puml(":Encountered an error while processing flash_all file;<<#red>>\n")
        traceback.print_exc()
        return "ERROR"


# ============================================================================
#                               Function kb_stats_ui
# ============================================================================
def kb_stats_ui(self):
    try:
        title = _("KB Stats")
        buttons_text = [_("Process KB Index"), _("Cancel")]
        checkboxes = [_("Verbose"), _("List Unique Files"), _("List Valid Entries"), _("List Unmarked Entries ..."), _("Add Missing Files ..."), _("Check File Exists"), _("List Missing Files"), _("Remove Missing Entries from kb_index")]
        checkbox_initial_values = [False, False, True, True, True, True, True, True]
        message = _("**KB Stats Options**<br/>\n")
        dlg = MessageBoxEx(
            parent=self,
            title=title,
            message=message,
            button_texts=buttons_text,
            default_button=1,
            disable_buttons=None,
            is_md=True,
            size=[400,40],
            checkbox_labels=checkboxes,
            checkbox_initial_values=checkbox_initial_values,
            disable_checkboxes=None,
            vertical_checkboxes=True,
            checkbox_labels2=None,
            checkbox_initial_values2=None,
            disable_checkboxes2=None,
            radio_labels=None,
            radio_initial_value=None,
            disable_radios=None,
            vertical_radios=False,
            geometry_key="msg_kb_stats",
        )
        result = dlg.ShowModal()
        dlg.Destroy()
        if result == 2:
            print("Aborting ...\n")
            return
        print("Selected options:")
        checkbox_values = get_dlg_checkbox_values()
        if checkbox_values is not None:
            for i in range(len(checkboxes)):
                print(f"{checkboxes[i]}: {bool(checkbox_values[i])}")
            print("\n")
            target_path = ""
            if checkbox_values[3] or checkbox_values[4]:
                if self.config.unmarked_entries_path and os.path.exists(self.config.unmarked_entries_path):
                    target_path = self.config.unmarked_entries_path

                with wx.DirDialog(self, _("Select reference marking folder"), defaultPath=target_path, style=wx.DD_DEFAULT_STYLE) as dirDialog:
                    if dirDialog.ShowModal() == wx.ID_OK:
                        target_path = dirDialog.GetPath()
                        print(f"Selected reference folder: {target_path}")
                        self.config.unmarked_entries_path = target_path
                        self.config.save(get_config_file_path())
                    else:
                        print("Aborting ...\n")
                        return
            kb_stats(verbose=checkbox_values[0], list_unique_files=checkbox_values[1], list_valid_entries=checkbox_values[2], list_non_common_entries=checkbox_values[3], add_missing_files=checkbox_values[4], target_path=target_path, check_file_existence=checkbox_values[5], list_non_existent=checkbox_values[6], remove_non_existent=checkbox_values[7])
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while processing kb_stats_ui")
        puml(":Encountered an error while processing kb_stats_ui;<<#red>>\n")
        traceback.print_exc()


# ============================================================================
#                               Function drive_magisk (TODO)
# ============================================================================
def drive_magisk(self, boot_file_name):
    print("UI Automator is broken, until Google fixes it, this feature is disabled.")
    return -1
    # start = time.time()
    # print("")
    # print("==============================================================================")
    # print(f" {datetime.now():%Y-%m-%d %H:%M:%S} PixelFlasher {VERSION}              Driving Magisk ")
    # print("==============================================================================")

    # device = get_phone(True)
    # config_path = get_config_path()

    # if not device:
    #     print("\nNo device is selected!\n Aborting ...\n")
    #     return -1

    # # Wake up the touch screen
    # print("Waking up the touch screen")
    # theCmd = f"\"{get_adb()}\" -s {device.id} shell input keyevent 26"
    # debug(theCmd)
    # res = run_shell(theCmd)

    # if not device.is_display_unlocked():
    #     title = "Display is Locked!"
    #     message =  "ERROR: Your phone display is Locked.\n\n"
    #     message += "Make sure you unlock your display\n"
    #     message += "And set the display timeout to at least 1 minute.\n\n"
    #     message += "After doing so, Click OK to accept and continue.\n"
    #     message += "or Hit CANCEL to abort."
    #     print(f"\n*** Dialog ***\n{message}\n______________\n")
    #     dlg = wx.MessageDialog(None, message, title, wx.CANCEL | wx.OK | wx.ICON_EXCLAMATION)
    #     result = dlg.ShowModal()
    #     if result == wx.ID_OK:
    #         print("User pressed ok.")
    #         if not device.is_display_unlocked():
    #             print("ERROR: The device display is still Locked!\nAborting ...\n")
    #             return -1
    #     else:
    #         print("User pressed cancel.")
    #         print("Aborting ...\n")
    #         return -1

    # # First stop magisk in case it is running
    # device.stop_magisk()

    # # Launch Magisk
    # device.perform_package_action(get_rooting_app_package('magisk'), 'launch', False)

    # res = device.ui_action(f"{self.config.phone_path}/view1.xml", os.path.join(config_path, 'tmp', 'view1.xml'), "Install")
    # if res == -1:
    #     return -1

    # res = device.ui_action(f"{self.config.phone_path}/view2.xml", os.path.join(config_path, 'tmp', 'view2.xml'), "Select and Patch a File")
    # if res == -1:
    #     return -1

    # res = device.ui_action(f"{self.config.phone_path}/view3.xml", os.path.join(config_path, 'tmp', 'view3.xml'), "Search this phone")
    # if res == -1:
    #     return -1

    # res = device.ui_action(f"{self.config.phone_path}/view4.xml", os.path.join(config_path, 'tmp', 'view4.xml'), "LET'S GO")
    # if res == -1:
    #     return -1

    # res = device.ui_action(f"{self.config.phone_path}/view5.xml", os.path.join(config_path, 'tmp', 'view5.xml'), f"{get_rooting_app_package('magisk')}:id/action_save")
    # if res == -1:
    #     return -1

    # # TODO
    # return -1
    # # # Get uiautomator dump of view1
    # # the_view = "view1.xml"
    # # dump_file = f"{self.config.phone_path}/{the_view}"
    # # res = device.uiautomator_dump(dump_file)
    # # if res == -1:
    # #     print("Aborting ...\n")
    # #     puml(":Failed to uiautomator dump;<<#red>>\n}\n")
    # #     return -1

    # # # Pull view1.xml
    # # view_file = os.path.join(config_path, 'tmp', the_view)
    # # print(f"Pulling {dump_file} from the phone to: {view_file} ...")
    # # res = device.pull_file(dump_file, view_file)
    # # if res != 0:
    # #     print("Aborting ...\n")
    # #     puml(":Failed to pull uiautomator dump from the phone;<<#red>>\n}\n")
    # #     return

    # # # get view1 bounds / click coordinates
    # # coords = get_ui_coordinates(view_file, "Install")

    # # # Check for Display being locked again
    # # if not device.is_display_unlocked():
    # #     print("ERROR: The device display is Locked!\nAborting ...\n")
    # #     return -1

    # # # # Click on coordinates of `Install`
    # # # # For Pixel 6 this would be: adb shell input tap 830 417
    # # # theCmd = f"\"{get_adb()}\" -s {device.id} shell input tap {coords}"
    # # # debug(theCmd)
    # # # res = run_shell(theCmd)

    # # # Click on coordinates of `Install`
    # # # For Pixel 6 this would be: adb shell input tap 830 417
    # # res = device.click(coords)
    # # if res == -1:
    # #     print("Aborting ...\n")
    # #     puml(":Failed to click;<<#red>>\n}\n")
    # #     return -1

    # # # Sleep 2 seconds
    # # print("Sleeping 2 seconds to make sure the view is loaded ...")
    # # time.sleep(2)

    # # # Check for Display being locked again
    # # if not device.is_display_unlocked():
    # #     print("ERROR: The device display is Locked!\nAborting ...\n")
    # #     return -1

    # # Get uiautomator dump of view2
    # dump_file = f"{self.config.phone_path}/view2.xml"
    # res = device.uiautomator_dump(dump_file)
    # if res == -1:
    #     print("Aborting ...\n")
    #     puml(":Failed to uiautomator dump;<<#red>>\n}\n")
    #     return -1

    # # Pull view2.xml
    # view2 = os.path.join(config_path, 'tmp', 'view2.xml')
    # print(f"Pulling {dump_file} from the phone to: {view2} ...")
    # res = device.pull_file(dump_file, view2)
    # if res != 0:
    #     print("Aborting ...\n")
    #     puml(":Failed to pull uiautomator dump from the phone;<<#red>>\n}\n")
    #     return

    # # Pull view2.xml
    # view2 = os.path.join(config_path, 'tmp', 'view2.xml')
    # print(f"Pulling {self.config.phone_path}/view2.xml from the phone ...")
    # theCmd = f"\"{get_adb()}\" -s {device.id} pull {self.config.phone_path}/view2.xml \"{view2}\""
    # debug(theCmd)
    # res = run_shell(theCmd)
    # # expect ret 0
    # if res.returncode == 1:
    #     print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unable to pull {view2} from phone.")
    #     print(res.stderr)
    #     print("Aborting ...\n")
    #     return -1

    # # get view2 bounds / click coordinates
    # coords = get_ui_coordinates(view2, "Select and Patch a File")

    # # Check for Display being locked again
    # if not device.is_display_unlocked():
    #     print("ERROR: The device display is Locked!\nAborting ...\n")
    #     return -1

    # # Click on coordinates of `Select and Patch a File`
    # # For Pixel 6 this would be: adb shell input tap 540 555
    # theCmd = f"\"{get_adb()}\" -s {device.id} shell input tap {coords}"
    # debug(theCmd)
    # res = run_shell(theCmd)

    # # Sleep 2 seconds
    # print("Sleeping 2 seconds to make sure the view is loaded ...")
    # time.sleep(2)

    # # Check for Display being locked again
    # if not device.is_display_unlocked():
    #     print("ERROR: The device display is Locked!\nAborting ...\n")
    #     return -1

    # # Get uiautomator dump of view3
    # theCmd = f"\"{get_adb()}\" -s {device.id} shell uiautomator dump {self.config.phone_path}/view3.xml"
    # debug(theCmd)
    # res = run_shell(theCmd)
    # if res.returncode != 0:
    #     print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: uiautomator dump failed.")
    #     print(res.stderr)
    #     return -1

    # # Pull view3.xml
    # view3 = os.path.join(config_path, 'tmp', 'view3.xml')
    # print(f"Pulling {self.config.phone_path}/view3.xml from the phone ...")
    # theCmd = f"\"{get_adb()}\" -s {device.id} pull {self.config.phone_path}/view3.xml \"{view3}\""
    # debug(theCmd)
    # res = run_shell(theCmd)
    # # expect ret 0
    # if res.returncode == 1:
    #     print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unable to pull {view3} from phone.")
    #     print(res.stderr)
    #     print("Aborting ...\n")
    #     return -1

    # # get view3 bounds / click coordinates
    # coords = get_ui_coordinates(view3, "Search this phone")

    # # Check for Display being locked again
    # if not device.is_display_unlocked():
    #     print("ERROR: The device display is Locked!\nAborting ...\n")
    #     return -1

    # # Click on coordinates of `Search this phone`
    # # For Pixel 6 this would be: adb shell input tap 574 210
    # theCmd = f"\"{get_adb()}\" -s {device.id} shell input tap {coords}"
    # debug(theCmd)
    # res = run_shell(theCmd)

    # # Sleep 2 seconds
    # print("Sleeping 2 seconds to make sure the view is loaded ...")
    # time.sleep(2)

    # # Type the boot_file_name to search for it
    # theCmd = f"\"{get_adb()}\" -s {device.id} shell input text {boot_file_name}"
    # debug(theCmd)
    # res = run_shell(theCmd)

    # # Sleep 1 seconds
    # print("Sleeping 1 seconds to make sure the view is loaded ...")
    # time.sleep(1)

    # # Hit Enter to search
    # print("Hitting Enter to search")
    # theCmd = f"\"{get_adb()}\" -s {device.id} shell input keyevent 66"
    # debug(theCmd)
    # res = run_shell(theCmd)

    # # Sleep 1 seconds
    # print("Sleeping 1 seconds to make sure the view is loaded ...")
    # time.sleep(1)

    # # Hit Enter to Select it
    # print("Hitting Enter to select")
    # theCmd = f"\"{get_adb()}\" -s {device.id} shell input keyevent 66"
    # debug(theCmd)
    # res = run_shell(theCmd)

    # # Sleep 2 seconds
    # print("Sleeping 2 seconds to make sure the view is loaded ...")
    # time.sleep(2)

    # # Check for Display being locked again
    # if not device.is_display_unlocked():
    #     print("ERROR: The device display is Locked!\nAborting ...\n")
    #     return -1

    # # Get uiautomator dump of view4
    # theCmd = f"\"{get_adb()}\" -s {device.id} shell uiautomator dump {self.config.phone_path}/view4.xml"
    # debug(theCmd)
    # res = run_shell(theCmd)
    # if res.returncode != 0:
    #     print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: uiautomator dump failed.")
    #     print(res.stderr)
    #     return -1

    # # Pull view4.xml
    # view4 = os.path.join(config_path, 'tmp', 'view4.xml')
    # print(f"Pulling {self.config.phone_path}/view4.xml from the phone ...")
    # theCmd = f"\"{get_adb()}\" -s {device.id} pull {self.config.phone_path}/view4.xml \"{view4}\""
    # debug(theCmd)
    # res = run_shell(theCmd)
    # # expect ret 0
    # if res.returncode == 1:
    #     print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unable to pull {view4} from phone.")
    #     print(res.stderr)
    #     print("Aborting ...\n")
    #     return -1

    # # get view4 bounds / click coordinates
    # coords = get_ui_coordinate(view4, "LET'S GO")

    # # Check for Display being locked again
    # if not device.is_display_unlocked():
    #     print("ERROR: The device display is Locked!\nAborting ...\n")
    #     return -1

    # # Click on coordinates of `LET'S GO`
    # # For Pixel 6 this would be: adb shell input tap 839 417
    # theCmd = f"\"{get_adb()}\" -s {device.id} shell input tap {coords}"
    # debug(theCmd)
    # res = run_shell(theCmd)

    # # Sleep 2 seconds
    # print("Sleeping 2 seconds to make sure the view is loaded ...")
    # time.sleep(2)

    # # Sleep 10 seconds
    # print("Sleeping 10 seconds to make sure Patching is completed ...")
    # time.sleep(10)

    # # Check for Display being locked again
    # if not device.is_display_unlocked():
    #     print("ERROR: The device display is Locked!\nAborting ...\n")
    #     return -1

    # # Get uiautomator dump of view5
    # theCmd = f"\"{get_adb()}\" -s {device.id} shell uiautomator dump {self.config.phone_path}/view5.xml"
    # debug(theCmd)
    # res = run_shell(theCmd)
    # if res.returncode != 0:
    #     print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: uiautomator dump failed.")
    #     print(res.stderr)
    #     return -1

    # # Pull view5.xml
    # view5 = os.path.join(config_path, 'tmp', 'view5.xml')
    # print(f"Pulling {self.config.phone_path}/view5.xml from the phone ...")
    # theCmd = f"\"{get_adb()}\" -s {device.id} pull {self.config.phone_path}/view5.xml \"{view5}\""
    # debug(theCmd)
    # res = run_shell(theCmd)
    # # expect ret 0
    # if res.returncode == 1:
    #     print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unable to pull {view5} from phone.")
    #     print(res.stderr)
    #     print("Aborting ...\n")
    #     return -1

    # # get view5 bounds / click coordinates (Save button)
    # coords = get_ui_coordinates(view5, f"{get_rooting_app_package('magisk')}:id/action_save")

    # # Check for Display being locked again
    # if not device.is_display_unlocked():
    #     print("ERROR: The device display is Locked!\nAborting ...\n")
    #     return -1

    # # Click on coordinates of the configured Magisk app's save action
    # # For Pixel 6 this would be: adb shell input tap 1010 198
    # theCmd = f"\"{get_adb()}\" -s {device.id} shell input tap {coords}"
    # debug(theCmd)
    # res = run_shell(theCmd)

    # # get view5 bounds / click coordinates (All Done)
    # coords = None
    # coords = get_ui_coordinates(view5, "- All done!")
    # if coords:
    #     print("\nIt looks like Patching was successful.")
    # else:
    #     print("\nIt looks like Patching was not successful.")

    # end = time.time()
    # print(f"Magisk Version: {device.magisk_version}")
    # print(f"Driven Patch time: {math.ceil(end - start)} seconds")
    # print("------------------------------------------------------------------------------\n")


# ============================================================================
#                               Function manual_magisk
# ============================================================================
def manual_magisk(self, boot_file_name):
    try:
        start = time.time()
        print("")
        print("==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} PixelFlasher {VERSION}              Manual Patching ")
        print("==============================================================================")

        device = get_phone(True)
        if not device:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: You must first select a valid device.")
            return -1

        if not device.is_display_unlocked():
            title = _("Display is Locked!")
            message_en =  "ERROR: Your phone display is Locked.\n\n"
            message_en += "Make sure you unlock your display\n"
            message_en += "And set the display timeout to at least 1 minute.\n\n"
            message_en += "After doing so, Click OK to accept and continue.\n"
            message_en += "or Hit CANCEL to abort."
            message =  _("ERROR: Your phone display is Locked.\n\n")
            message += _("Make sure you unlock your display\n")
            message += _("And set the display timeout to at least 1 minute.\n\n")
            message += _("After doing so, Click OK to accept and continue.\n")
            message += _("or Hit CANCEL to abort.")
            print(f"\n*** Dialog ***\n{message_en}\n______________\n")
            dlg = MessageBoxEx(
                parent=None,
                title=title,
                message=message,
                button_texts=[_("OK"), _("Cancel")],
                default_button=1,
                disable_buttons=None,
                is_md=False,
                size=(800, 600),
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
                geometry_key="msg_manual_magisk_display_locked",
            )
            result = dlg.ShowModal()
            dlg.Destroy()
            if result == wx.ID_OK:
                print("User pressed ok.")
                if not device.is_display_unlocked():
                    print("ERROR: The device display is still Locked!\nAborting ...\n")
                    return -1
            else:
                print("User pressed cancel.")
                print("Aborting ...\n")
                return -1

        # First stop magisk in case it is running
        device.stop_magisk()

        # Launch Magisk
        device.perform_package_action(get_rooting_app_package('magisk'), 'launch', False)

        # Message Dialog Here to Patch Manually
        title = _("Manual Patching")
        buttons_text = [_("Done creating the patch, continue"), _("Cancel")]
        message = _("## Magisk should now be running on your phone\n")
        message += "\n"
        message += _("_If it is not, you  can try starting in manually._\n")
        message += "\n"
        message += _("Please follow these steps in Magisk.\n")
        message += "\n"
        message += _("- Click on **Install** or **Upgrade** in the section under **Magisk** block (Not App)\n")
        message += _("- Click on **Select and patch a file**\n")
        message += _("- Select `%s` in `%s` \n") % (boot_file_name, self.config.phone_path)
        message += _("- Then hit **Let's go**\n")
        message += "\n"
        message += _("When done creating the patch in Magisk <br/>\n")
        message += _("Click on **Done creating the patch, continue** button <br/>\n")
        message += _("or hit the **Cancel** button to abort.\n")

        dlg = MessageBoxEx(
            parent=self,
            title=title,
            message=message,
            button_texts=buttons_text,
            default_button=1,
            disable_buttons=[],
            is_md=True,
            size=[800,400],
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
            geometry_key="msg_manual_magisk_patching",
        )
        result = dlg.ShowModal()
        dlg.Destroy()
        print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed {buttons_text[result -1]}")
        if result == 2:
            print("Aborting ...")
            return -1
        # find the newly created file and return
        theCmd = f"\"{get_adb()}\" -s {device.id} shell \"ls -t {self.config.phone_path}/magisk_patched* | head -1\""
        res = run_shell(theCmd)
        if res and isinstance(res, subprocess.CompletedProcess) and res.returncode == 0 and res.stderr == '':
            return os.path.basename(res.stdout.strip())
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: {res.stdout}\n{res.stderr}\n")
        return -1
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while running manual Magisk")
        puml(":Encountered an error while running manual Magisk;<<#red>>\n")
        traceback.print_exc()

# ============================================
#        Function is_device_unlocked
# ============================================
def is_device_unlocked(self, device):
    # return values:
    # -1: Device not detected
    #  0: Bootloader is locked
    #  1: Bootloader is unlocked
    print("Checking if the bootloader is unlocked ...")
    if not device:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Device is not detected.")
        return -1
    device_id = device.id
    if not (device.get_bl_status() == 'unlocked' or check_for_unlocked(device_id)):
        print("Device does not appear to be unlocked. Reloading it just in case ...")
        self.refresh_device(device_id)
        device = get_phone()
        if device is None:
            # sleep 5 seconds and try again for good measure
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unable to detect the device.\n  Retrying in 5 seconds ...")
            time.sleep(5)
            self.refresh_device(device_id)
            device = get_phone()
            if device is None:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Still unable to detect the device.")
                self.clear_device_selection()
                return -1
        print("Checking if the bootloader is unlocked (2nd attempt) ...")
        if not (device.get_bl_status() == 'unlocked' or check_for_unlocked(device_id)):
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Bootloader is locked.")
            return 0
        print("Bootloader is unlocked:")
    return 1

# ============================================================================
#                               Function message_after_flashing
# ============================================================================
def message_after_flashing():
    # Inform the user that we're done flashing.
    print("\n\n\n===================================================================")
    print("  If you just rooted or changed rooting solution,")
    print("  please launch the root app on the device to complete the process.")
    print("  Afterwards you would need to scan for the device")
    print("  to see the updated device information.")
    print("\n")
    print("  Please be patient and wait for the device to fully boot.")
    print("  If you had selected to wipe data, you will have to set up the")
    print("  device again as it is now like a brand new device.")
    print("===================================================================\n")
    return 0

# ============================================================================
#                               Function get_all_dialog_values
# ============================================================================
def get_all_dialog_values(dlg):
    # Get all dialog return values including checkboxes, radio buttons, and button selection
    # dlg has to be a MessageBoxEx instance
    dialog_values = {
        'button': None,
        'checkboxes': None,
        'checkboxes2': None,
        'radio': None
    }

    if hasattr(dlg, 'return_value') and dlg.return_value:
        dialog_values.update(dlg.return_value)

    return dialog_values

# ============================================================================
#                               Function kernel_flavors
# ============================================================================
def kernel_flavors(self, default_button, radio_initial_value, kernel_recommendation, checkbox_initial_values=None) -> dict:
    title = _("Select the kernel flavor")
    button_texts = ["KernelSU", "KernelSU-Next", "WildKernels", "ShirkNeko", "MiRinFork", _("Manual"), _("Cancel")]
    if default_button < 1 or default_button > len(button_texts):
        default_button = 1
    button_texts[default_button -1] += _(" (Recommended)")
    radio_labels=[_("Latest Release"), _("Latest Pre-Release"), _("Latest Release or Pre-Release"), _("All releases (including older ones)")]
    checkbox_labels=[_("Let me choose the kernel version from a matching list"), _("Show all assets including non-matching ones")]
    if not checkbox_initial_values:
        checkbox_initial_values=[False, False]

    message = _('''
# Available kernel flavors<br/>
  - **KernelSU:** Sourced from `tiann/KernelSU` repository and recommended for use with `KernelSU`.
  - **KernelSU-Next:** Sourced from `KernelSU-Next/KernelSU-Next` repository and recommended for use with `KernelSU-Next`.
  - **WildKernels:** Sourced from `WildKernels/GKI_KernelSU_SUSFS` repository and recommended for use with `WildKSU` and `BakaSU`.
  - **ShirkNeko:** Sourced from `ShirkNeko/GKI_KernelSU_SUSFS` repository and recommended for use with SukiSU.
  - **MiRinFork:** Sourced from `MiRinFork/GKI_SukiSU_SUSFS` repository and recommended for use with SukiSU.
  - **Manual:** User provides the kernel (Not recommended for beginers).

## Select Option
  - **Latest Release:** Picks the latest stable release of the selected kernel flavor.
  - **Latest Pre-Release:** Picks the latest pre-release of the selected kernel flavor.
  - **Latest Release or Pre-Release:** Picks the latest available release, whether stable or pre-release.
  - **All releases (including older ones):** Searches through all releases to find the best match.

Depending on the selected rooting app option,
PixelFlasher will offer available choices and recommend a suitable kernel flavor.<br/>
However you're free to choose the kernel of your choice.
''')

    message += f"<pre>Recommended kernel flavor:      {kernel_recommendation}</pre>\n"
    clean_message = message.replace("<br/>", "").replace("</pre>", "").replace("<pre>", "")
    print(f"\n*** Dialog ***\n{clean_message}\n______________\n")
    puml(":Dialog;\n", True)
    puml(f"note right\n{clean_message}\nend note\n")
    dlg = MessageBoxEx(
        parent=self,
        title=title,
        message=message,
        button_texts=button_texts,
        default_button=default_button,
        disable_buttons=None,
        is_md=True,
        size=[930,640],
        checkbox_labels=checkbox_labels,
        checkbox_initial_values=checkbox_initial_values,
        disable_checkboxes=None,
        vertical_checkboxes=False,
        checkbox_labels2=None,
        checkbox_initial_values2=None,
        disable_checkboxes2=None,
        radio_labels=radio_labels,
        radio_initial_value=radio_initial_value,
        disable_radios=None,
        vertical_radios=False,
        geometry_key="msg_select_kernel_flavor",
    )
    result = dlg.ShowModal()

    # Get all dialog return values
    dialog_values = get_all_dialog_values(dlg)

    dlg.Destroy()
    print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed {button_texts[result -1]}")

    # Extract values from dialog_values
    selected_radio_index = dialog_values.get('radio')
    checkbox_values = dialog_values.get('checkboxes')

    if selected_radio_index is not None:
        print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Selected Radio Option: {radio_labels[selected_radio_index]}")
    if checkbox_values:
        print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Selected Checkboxes: {checkbox_values}")
    puml(f":User Pressed {button_texts[result - 1]};\n")

    # Return both the button selection and all dialog values
    return {
        'button': result,
        'button_text': button_texts[result - 1] if result <= len(button_texts) else 'Unknown',
        'radio_selection': selected_radio_index,
        'radio_text': radio_labels[selected_radio_index] if selected_radio_index is not None else None,
        'checkbox_values': checkbox_values,
        'checkbox_values2': dialog_values.get('checkboxes2'),
        'dialog_values': dialog_values
    }

# ============================================================================
#                               Function patch_boot_img
# ============================================================================
def patch_boot_img(self, patch_flavor = 'Magisk'):
    # ==========================================
    # Sub Function  ensure_root_app_installed
    # ==========================================
    def ensure_root_app_installed(app_type='KernelSU') -> tuple:
        assert device is not None
        config_path = get_config_path()

        if app_type == 'KernelSU-Next':
            repo_user = 'KernelSU-Next'
            repo_name = 'KernelSU-Next'
            pattern = r'(?i)^KernelSU_Next.*\.apk$'
            path_getter = lambda: device.ksu_next_path  # type: ignore[union-attr]
            app_name = "KernelSU-Next"
            package_key = 'ksu_next'
        elif app_type == 'APatch':
            repo_user = 'bmax121'
            repo_name = 'APatch'
            pattern = r'(?i)^APatch_.*\.apk$'
            path_getter = lambda: device.apatch_path  # type: ignore[union-attr]
            app_name = "APatch"
            package_key = 'apatch'
        elif app_type == 'SukiSU':
            repo_user = 'SukiSU-Nova'
            repo_name = 'SukiSU-Nova'
            pattern = r'(?i)^SukiSU.*\.apk$'
            path_getter = lambda: device.sukisu_path  # type: ignore[union-attr]
            app_name = "SukiSU"
            package_key = 'sukisu'
        elif app_type == 'Wild_KSU':
            repo_user = 'WildKernels'
            repo_name = 'Wild_KSU'
            pattern = r'(?i)^Wild_KSU.*\.apk$'
            path_getter = lambda: device.wild_ksu_path  # type: ignore[union-attr]
            app_name = "Wild_KSU"
            package_key = 'wild_ksu'
        elif app_type == 'BakaSU':
            repo_user = 'Baka-SU'
            repo_name = 'BakaSU'
            pattern = r'(?i)^(?:BakaSU|ReSukiSU)(?!.*-debug\.apk$).*\.apk$'
            path_getter = lambda: device.bakasu_path  # type: ignore[union-attr]
            app_name = "BakaSU"
            package_key = 'bakasu'
        elif app_type == "KernelSU-Legacy":
            repo_user = 'rsuntk'
            repo_name = 'KernelSU'
            pattern = r'(?i)^KernelSU.*\.apk$'
            path_getter = lambda: device.ksu_path  # type: ignore[union-attr]
            app_name = "KernelSU"
            package_key = 'kernelsu'
        else:  # KernelSU
            repo_user = 'tiann'
            repo_name = 'KernelSU'
            pattern = r'(?i)^KernelSU.*\.apk$'
            path_getter = lambda: device.ksu_path  # type: ignore[union-attr]
            app_name = "KernelSU"
            package_key = 'kernelsu'

        package_name = get_rooting_app_package(package_key)

        # Check if app is already installed
        app_path = path_getter()
        if app_path:
            if app_type == 'SukiSU':
                resolved_package = device.sukisu_package
            elif app_type == 'BakaSU':
                resolved_package = device.bakasu_package
            else:
                resolved_package = package_name
            version, version_code = device.get_app_version(resolved_package)
            return True, app_path, None, version, version_code

        # Fetch the latest release to discover available APK variants (regular + spoofed)
        if app_type == 'BakaSU':
            releases = get_gh_release_object(user=repo_user, repo=repo_name, latest_any=True, get_all_releases=True)
            release = next((r for r in releases if not r.get('prerelease')), releases[0]) if releases else None
        else:
            release = get_gh_release_object(user=repo_user, repo=repo_name, include_prerelease=False)
        if not release:
            return False, None, f"Could not find {app_name} release", None, None

        assets = release.get('assets', [])
        apk_assets = [a for a in assets if re.match(pattern, a['name'], re.IGNORECASE)]
        if not apk_assets:
            return False, None, f"Could not find {app_name} APK", None, None

        # Ask how to provide the app when the configured package is not installed.
        title = _("Select %s Application") % app_name
        checked_packages = get_rooting_app_package_candidates(package_key) if app_type in ('SukiSU', 'BakaSU') else ([package_name] if package_name else [])
        checked_packages_display = ', '.join(checked_packages) if checked_packages else package_name
        message = _("**%s (%s) is not installed.**<br/>\n\n") % (app_name, checked_packages_display)
        message += _(
            "If you have %s already installed but PixelFlasher did not detect it, "
            "this is probably because the package name is either spoofed or not correctly set, "
            "in which case you should cancel out of this dialog and go to Settings and set the App's package name.<br/>\n\n"
        ) % app_name
        message += _("Otherwise select one of the available release variants below or provide an APK manually.<br/>\n")
        for a in apk_assets:
            message += f"  - {a['name']}<br/>\n"

        button_texts = [
            _("Install the selected"),
            _("Manual, let me provide my own apk"),
            _("Cancel")
        ]

        radio_labels = [a['name'] for a in apk_assets]
        single = len(apk_assets) == 1
        radio_initial_value = 0
        if not single and getattr(device, 'architecture', None):
            arch_lower = device.architecture.lower()
            for idx, a in enumerate(apk_assets):
                name_lower = a['name'].lower()
                if arch_lower in name_lower and 'spoofed' not in name_lower:
                    radio_initial_value = idx
                    break
        radio_default_none = False

        clean_message = message.replace("<br/>", "")
        print(f"\n*** Dialog ***\n{clean_message}\n______________\n")
        puml(f"note right\nDialog\n====\n{clean_message}\nend note\n")

        dlg = MessageBoxEx(
            parent=self,
            title=title,
            message=message,
            button_texts=button_texts,
            default_button=1 if single else 3,
            disable_buttons=None,
            is_md=True,
            size=[800, 400],
            checkbox_labels=None,
            checkbox_initial_values=None,
            disable_checkboxes=None,
            vertical_checkboxes=False,
            checkbox_labels2=None,
            checkbox_initial_values2=None,
            disable_checkboxes2=None,
            radio_labels=radio_labels,
            radio_initial_value=radio_initial_value,
            disable_radios=None,
            vertical_radios=True,
            radio_default_none=radio_default_none,
            enable_buttons_on_radio=None,
            geometry_key="msg_select_root_application",
        )
        result = dlg.ShowModal()
        dialog_values = get_all_dialog_values(dlg)
        dlg.Destroy()

        print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed {button_texts[result - 1]}")

        selected_radio_index = dialog_values.get('radio')
        if selected_radio_index is None and single:
            selected_radio_index = 0

        # Install selected official app
        if result == 1:
            print(f"Getting the latest {app_name} to install ...")
            try:
                if selected_radio_index is None or selected_radio_index >= len(apk_assets):
                    return False, None, f"No {app_name} variant selected", None, None

                asset = apk_assets[selected_radio_index]
                apk_file = asset['name']
                app = os.path.join(config_path, 'tmp', apk_file)
                if not os.path.exists(app):
                    downloaded = download_file(asset['browser_download_url'], filename=apk_file)
                    if not downloaded or downloaded == 'ERROR':
                        return False, None, f"Could not download {app_name} APK", None, None
                    app = downloaded

                package_name = get_apk_package_name(app)
                if not package_name:
                    return False, None, "Could not determine package name from APK", None, None
                print(f"Installing {app_name} ({package_name}) from {app} ...")

                res = device.install_apk(app)
                if res != 0:
                    return False, None, f"Failed to install {app_name}", None, None

                # Check if installation was successful
                app_info = device.get_package_info(package_name)
                app_path = app_info.get('sourceDir', '') if app_info else ''
                if not app_path:
                    return False, None, f"Failed to find {app_name} after installation", None, None

                self.config.rooting_app_packages[package_key] = package_name
                set_rooting_app_packages(self.config.rooting_app_packages)
                if package_key == 'sukisu':
                    device._sukisu_package = package_name
                elif package_key == 'bakasu':
                    device._bakasu_package = package_name
                self.config.save(get_config_file_path())
                version, version_code = device.get_app_version(package_name)
                return True, app_path, None, version, version_code

            except Exception as e:
                return False, None, f"Exception during {app_name} installation: {str(e)}", None, None

        # Manual APK selection
        elif result == 2:
            with wx.FileDialog(self, _("Select %s Application") % app_name, '', '', wildcard="APK files (*.apk)|*.apk", style=wx.FD_OPEN) as fileDialog:
                if fileDialog.ShowModal() == wx.ID_CANCEL:
                    print("User cancelled APK selection.")
                    return False, None, "User cancelled APK selection", None, None
                selected_apk = fileDialog.GetPath()
                print(f"User selected APK: {selected_apk}")
                try:
                    package_name = get_apk_package_name(selected_apk)
                    if not package_name:
                        return False, None, "Could not determine package name from APK", None, None
                    print(f"Installing {app_name} ({package_name}) from {selected_apk} ...")

                    res = device.install_apk(selected_apk)
                    if res != 0:
                        return False, None, f"Failed to install {app_name}", None, None

                    app_info = device.get_package_info(package_name)
                    app_path = app_info.get('sourceDir', '') if app_info else ''
                    if not app_path:
                        return False, None, f"Failed to find {app_name} after installation", None, None

                    # Push aapt2 to the device so we can resolve the app's label
                    try:
                        device.push_aapt2()
                    except Exception:
                        pass

                    # Determine the true app name from the installed app
                    true_app_name = app_name
                    try:
                        label_result = device.get_package_label(package_name, app_path)
                        if isinstance(label_result, tuple) and label_result and label_result[0] not in (-1, None, ''):
                            true_app_name = str(label_result[0])
                    except Exception:
                        pass

                    # Sanitize: no spaces in filenames
                    sanitized_name = true_app_name.replace(' ', '_')
                    self._manual_root_app_name = sanitized_name

                    self.config.rooting_app_packages[package_key] = package_name
                    set_rooting_app_packages(self.config.rooting_app_packages)
                    if package_key == 'sukisu':
                        device._sukisu_package = package_name
                    elif package_key == 'bakasu':
                        device._bakasu_package = package_name
                    self.config.save(get_config_file_path())
                    version, version_code = device.get_app_version(package_name)
                    print(f"Installed {sanitized_name} ({package_name}) version {version} ({version_code})")
                    app_name = sanitized_name
                    return True, app_path, None, version, version_code

                except Exception as e:
                    return False, None, f"Exception during {app_name} installation: {str(e)}", None, None

        # Cancel
        else:
            return False, None, "User cancelled", None, None

    # ==========================================
    # Sub Function       patch_script
    # ==========================================
    def patch_magisk_script(patch_method, preselected_channel=None, preselected_apk=None, preselected_apk_path=None):
        assert device is not None
        print("Creating pf_patch.sh script ...")
        if self.config.use_busybox_shell and patch_method == "rooted":
            # busybox_shell_cmd = "export ASH_STANDALONE=1; /data/adb/magisk/busybox ash"
            busybox_shell_cmd = "/data/adb/magisk/busybox ash"
        else:
            busybox_shell_cmd = ""
        path_to_busybox = ''
        if patch_method == "rooted":
            patch_label = "rooted Magisk"
            script_path = "/data/adb/magisk/pf_patch.sh"
            exec_cmd = f"\"{get_adb()}\" -s {device.id} shell \"su -c \'cd /data/adb/magisk; {busybox_shell_cmd} ./pf_patch.sh\'\""
            with_version = device.magisk_version
            with_version_code = device.magisk_version_code
            perform_as_root = True
        elif patch_method == "app":
            patch_label = "Special Magisk App" if patch_flavor == "Magisk_Special" else "Magisk App"
            path_to_busybox = os.path.join(get_bundle_dir(),'bin', f"busybox_{device.architecture}")
            script_path = "/data/local/tmp/pf_patch.sh"
            if is_rooted:
                exec_cmd = f"\"{get_adb()}\" -s {device.id} shell \"su -c \'{busybox_shell_cmd} /data/local/tmp/pf_patch.sh\'\""
            else:
                exec_cmd = f"\"{get_adb()}\" -s {device.id} shell {busybox_shell_cmd} /data/local/tmp/pf_patch.sh"
            with_version = device.get_uncached_magisk_app_version()
            with_version_code = device.magisk_app_version_code
            perform_as_root = False
        elif patch_method == "other":
            patch_label = "Other Magisk App"
            path_to_busybox = os.path.join(get_bundle_dir(),'bin', f"busybox_{device.architecture}")
            script_path = "/data/local/tmp/pf_patch.sh"
            exec_cmd = f"\"{get_adb()}\" -s {device.id} shell {busybox_shell_cmd} /data/local/tmp/pf_patch.sh"
            perform_as_root = False
            # select the Magisk to use for patching
            with wx.FileDialog(self, _("Select Magisk Application"), '', '', wildcard="Images (*.apk)|*.apk", style=wx.FD_OPEN) as fileDialog:
                puml(":Other Magisk Application for patch use ;\n")
                if fileDialog.ShowModal() == wx.ID_CANCEL:
                    print("⚠️ User cancelled.")
                    puml(":User Cancelled;<<#pink>>\n")
                    return -1
                other_magisk = fileDialog.GetPath()
                print(f"\nSelected {other_magisk} for patch use.")
                puml(f"note right\nSelected {other_magisk} for patch use.\nend note\n")
            # Transfer user Magisk app to the phone
            res = device.push_file(f"\"{other_magisk}\"", f"{self.config.phone_path}/Magisk-Uploaded.apk", with_su=perform_as_root)
            if res != 0:
                print("Aborting ...\n")
                puml(":Failed to transfer Magisk Application to the phone;<<#red>>\n")
                return -1
            with_version = "Other"
            with_version_code = "Other"
        elif patch_method == "special":
            patch_label = "Magisk Special"
            path_to_busybox = os.path.join(get_bundle_dir(),'bin', f"busybox_{device.architecture}")
            script_path = "/data/local/tmp/pf_patch.sh"
            exec_cmd = f"\"{get_adb()}\" -s {device.id} shell {busybox_shell_cmd} /data/local/tmp/pf_patch.sh"
            perform_as_root = False
            if preselected_channel:
                selected_channel = preselected_channel
            else:
                # Let the user select which Magisk Special build to download and use for patching
                special_title = _("Select Magisk Special Build")
                special_message = _(
                    "**Select a Magisk Special build to use for patching.**<br/>\n\n"
                    "Magisk Special builds disable loading modules while keeping root, "
                    "helping recover from bootloops caused by bad or incompatible modules.<br/>\n"
                    "PixelFlasher will download the selected APK and create a patch without installing it on the phone."
                )
                special_buttons = [_("Patch"), _("Cancel")]
                clean_special_message = special_message.replace("<br/>", "")
                print(f"\n*** Dialog ***\n{clean_special_message}\n______________\n")
                puml(f"note right\nDialog\n====\n{clean_special_message}\nend note\n")
                dlg = MessageBoxEx(
                    parent=self,
                    title=special_title,
                    message=special_message,
                    button_texts=special_buttons,
                    default_button=1,
                    disable_buttons=None,
                    is_md=True,
                    size=[640, 380],
                    checkbox_labels=None,
                    checkbox_initial_values=None,
                    disable_checkboxes=None,
                    vertical_checkboxes=False,
                    checkbox_labels2=None,
                    checkbox_initial_values2=None,
                    disable_checkboxes2=None,
                    radio_labels=list(MAGISK_SPECIAL_CHANNELS),
                    radio_initial_value=0,
                    disable_radios=None,
                    vertical_radios=True,
                    geometry_key="msg_select_magisk_special",
                )
                special_result = dlg.ShowModal()
                special_values = get_all_dialog_values(dlg)
                dlg.Destroy()
                if special_result != 1:
                    print("⚠️ User cancelled Magisk Special selection.")
                    puml(":User Cancelled;<<#pink>>\n")
                    return -1
                selected_idx = special_values.get('radio')
                if selected_idx is None or selected_idx < 0 or selected_idx >= len(MAGISK_SPECIAL_CHANNELS):
                    selected_idx = 0
                selected_channel = MAGISK_SPECIAL_CHANNELS[selected_idx]
            print(f"\nSelected {selected_channel} for patch use.")
            puml(f":Selected {selected_channel} for patch use;\n")
            special_apk = preselected_apk if preselected_apk is not None else get_rooting_app_details(selected_channel)
            if special_apk is None or not special_apk.link:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not resolve download details for {selected_channel}.")
                puml(f":Failed to resolve {selected_channel};<<#red>>\n")
                return -1
            if preselected_apk_path and os.path.exists(preselected_apk_path) and zipfile.is_zipfile(preselected_apk_path):
                special_apk_path = preselected_apk_path
            else:
                app_slug = selected_channel.replace(' ', '_')
                special_filename = f"{app_slug}_{special_apk.version}_{special_apk.versionCode}.apk"
                special_apk_path = os.path.join(config_path, 'tmp', special_filename)
                if not os.path.exists(special_apk_path) or not zipfile.is_zipfile(special_apk_path):
                    print(f"Downloading {selected_channel} version: {special_apk.version} versionCode: {special_apk.versionCode} ...")
                    downloaded = download_file(special_apk.link, special_filename)
                    if not downloaded or downloaded == 'ERROR' or not os.path.exists(special_apk_path) or not zipfile.is_zipfile(special_apk_path):
                        if os.path.exists(special_apk_path) and not zipfile.is_zipfile(special_apk_path):
                            with contextlib.suppress(OSError):
                                os.remove(special_apk_path)
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not download valid APK for {selected_channel} from {special_apk.link}")
                        puml(f":Failed to download {selected_channel} APK;<<#red>>\n")
                        return -1
            res = device.push_file(f"\"{special_apk_path}\"", f"{self.config.phone_path}/Magisk-Uploaded.apk", with_su=perform_as_root)
            if res != 0:
                print("Aborting ...\n")
                puml(":Failed to transfer Magisk Special Application to the phone;<<#red>>\n")
                return -1
            with_version = f"{special_apk.version}:{special_apk.versionCode}" if special_apk.version else str(special_apk.versionCode or "Special")
            if patch_flavor == 'Magisk_Special':
                with_version_code = str(special_apk.versionCode) if special_apk.versionCode else "Special"
            else:
                with_version_code = f"special_{special_apk.versionCode}" if special_apk.versionCode else "Special"
        else:
            print(f"ERROR: Unsupported patch method: {patch_method}")
            puml(":Unsupported patch method;<<#red>>\n")
            return -1

        set_patched_with(with_version)
        puml(f":Patching with {getattr(self, "_manual_root_app_name", None) or patch_label}: {with_version};\n", True)

        dest = os.path.join(config_path, 'tmp', 'pf_patch.sh')
        with open(dest.strip(), "w", encoding="ISO-8859-1", errors="replace", newline='\n') as f:
            data = " #!/system/bin/sh\n"
            data += " ##############################################################################\n"
            data += f" # PixelFlasher {VERSION} patch script using {getattr(self, "_manual_root_app_name", None) or patch_label} {with_version}\n"
            data += " ##############################################################################\n"
            data += f"MAGISK_VERSION=\"{with_version_code}\"\n"
            data += f"STOCK_SHA1={stock_sha1}\n"
            data += f"RECOVERYMODE={recovery}\n"
            if patch_method in ["other", "special"]:
                magisk_path = f"{self.config.phone_path}/Magisk-Uploaded.apk"
            else:
                magisk_path = device.magisk_path
            data += f"MAGISK_PATH={magisk_path}\n"
            data += f"if [ -f\"/data/local/tmp/pf_patch.log\" ]; then\n"
            data += f"    rm -f \"/data/local/tmp/pf_patch.log\"\n"
            data += "fi\n"

            if patch_method in ["app", "other", "special"]:
                data += f"ARCH={device.architecture}\n"
                data += f"cp {magisk_path} /data/local/tmp/pf.zip\n"
                data += "cd /data/local/tmp\n"
                data += "rm -rf pf || { echo 'ERROR: Failed to remove directory pf'; exit 1; }\n"
                data += "mkdir pf || { echo 'ERROR: Failed to create directory pf'; exit 1; }\n"
                data += "cd pf\n"
                data += "../busybox unzip -o ../pf.zip\n"
                data += "cd assets\n"
                data += "for FILE in ../lib/$ARCH/lib*.so; do\n"
                data += r"    NEWNAME=$(echo $FILE | toybox sed -En 's/.*\/lib(.*)\.so/\1/p')"
                data += "\n"
                data += "    echo \"Copying [$FILE] to [$NEWNAME]\"\n"
                data += "    cp $FILE $NEWNAME\n"
                data += "done\n"
                if device.architecture == "x86_64":
                    data += "[ -f ../lib/x86/libmagisk32.so ] && cp ../lib/x86/libmagisk32.so magisk32\n"
                elif device.architecture == "arm64-v8a" and (device.get_prop('ro.zygote') != "zygote64" or "zygote64_32" in with_version.lower()):
                    data += "[ -f ../lib/armeabi-v7a/libmagisk32.so ] && cp ../lib/armeabi-v7a/libmagisk32.so magisk32\n"
                data += "chmod 755 *\n"
                data += "if [[ -f \"/data/local/tmp/pf/assets/magisk\" ]]; then\n"
                data += "    PATCHING_MAGISK_VERSION=$(/data/local/tmp/pf/assets/magisk -c)\n"
                data += "    echo \"PATCHING_MAGISK_VERSION: $PATCHING_MAGISK_VERSION\"\n"
                data += "elif [[ -f \"/data/local/tmp/pf/assets/magisk32\" ]]; then\n"
                data += "    PATCHING_MAGISK_VERSION=$(/data/local/tmp/pf/assets/magisk32 -c)\n"
                data += "    echo \"PATCHING_MAGISK_VERSION: $PATCHING_MAGISK_VERSION\"\n"
                data += "elif [[ -f \"/data/local/tmp/pf/assets/magisk64\" ]]; then\n"
                data += "    PATCHING_MAGISK_VERSION=$(/data/local/tmp/pf/assets/magisk64 -c)\n"
                data += "    echo \"PATCHING_MAGISK_VERSION: $PATCHING_MAGISK_VERSION\"\n"
                data += "else\n"
                data += "    echo \"❌ ERROR: Magisk binary not found in /data/local/tmp/pf/assets/ \"\n"
                data += "fi\n"

            # We need SDK_INT because check_encryption() in app_functions.sh uses it and it's not defined yet.
            data += f"SDK_INT={device.api_level}\n"
            data += "export SDK_INT\n"
            data += "if [[ -f \"./app_functions.sh\" ]]; then\n"
            data += "    . ./app_functions.sh\n"
            data += "    app_init\n"
            data += "    . ./util_functions.sh\n"
            data += "else\n"
            data += "    SYSTEM_ROOT=false\n"
            data += "    SYSTEM_AS_ROOT=false\n"
            data += "    grep \' / \' /proc/mounts | grep -qv \'rootfs\' && SYSTEM_ROOT=true\n"
            data += "    grep \' / \' /proc/mounts | grep -qv \'rootfs\' && SYSTEM_AS_ROOT=true\n"
            data += "    . ./util_functions.sh\n"
            data += "    mount_partitions >/dev/null\n"
            data += '    get_flags\n'
            data += "fi\n"
            data += "echo -------------------------\n"
            data += "echo \"SLOT:              $SLOT\"\n"
            data += "echo \"SYSTEM_AS_ROOT:    $SYSTEM_AS_ROOT\"\n"
            data += "echo \"RAMDISKEXIST:      $RAMDISKEXIST\"\n"
            data += "echo \"ISAB:              $ISAB\"\n"
            data += "echo \"CRYPTOTYPE:        $CRYPTOTYPE\"\n"
            data += "echo \"PATCHVBMETAFLAG:   $PATCHVBMETAFLAG\"\n"
            data += "echo \"LEGACYSAR:         $LEGACYSAR\"\n"
            data += "echo \"RECOVERYMODE:      $RECOVERYMODE\"\n"
            data += "echo \"KEEPVERITY:        $KEEPVERITY\"\n"
            data += "echo \"KEEPFORCEENCRYPT:  $KEEPFORCEENCRYPT\"\n"
            data += "echo \"VENDORBOOT:        $VENDORBOOT\"\n"
            data += "echo \"ISENCRYPTED:       $ISENCRYPTED\"\n"
            data += "export SLOT SYSTEM_AS_ROOT RAMDISKEXIST ISAB CRYPTOTYPE PATCHVBMETAFLAG LEGACYSAR RECOVERYMODE KEEPVERITY KEEPFORCEENCRYPT VENDORBOOT  ISENCRYPTED\n"
            data += "echo -------------------------\n"
            data += "echo \"Creating a patch ...\"\n"
            data += "./magiskboot cleanup\n"
            data += f"./boot_patch.sh {self.config.phone_path}/{boot_img}\n"
            data += "if [ -f ./magiskboot ]; then\n"
            data += "    PATCH_SHA1=$(./magiskboot sha1 new-boot.img | cut -c-8)\n"
            data += "elif command -v sha1sum >/dev/null 2>&1; then\n"
            data += "    PATCH_SHA1=$(sha1sum new-boot.img | cut -c-8)\n"
            data += "else\n"
            data += "    PATCH_SHA1=$(/data/local/tmp/busybox sha1sum new-boot.img | cut -c-8)\n"
            data += "fi\n"
            data += "echo \"PATCH_SHA1:     $PATCH_SHA1\"\n"
            data += f"PATCH_FILENAME={patch_name}_${{MAGISK_VERSION}}_${{STOCK_SHA1}}_${{PATCH_SHA1}}.img\n"
            data += "echo \"PATCH_FILENAME: $PATCH_FILENAME\"\n"

            if patch_method in ["app", "other", "special"]:
                data += f"cp -f /data/local/tmp/pf/assets/new-boot.img {self.config.phone_path}/${{PATCH_FILENAME}}\n"
                # if we're rooted, copy the stock boot.img to /data/adb/magisk/stock_boot.img so that magisk can backup
                if perform_as_root:
                    data += "cp -f /data/local/tmp/pf/assets/stock_boot.img /data/adb/magisk/stock_boot.img\n"
                    # TODO see if we need to update the config SHA1 (not needed)
            else:
                data += f"mv new-boot.img {self.config.phone_path}/${{PATCH_FILENAME}}\n"

            data += f"if [[ -s {self.config.phone_path}/${{PATCH_FILENAME}} ]]; then\n"
            data += "	echo $PATCH_FILENAME > /data/local/tmp/pf_patch.log\n"
            data += "	if [[ -n \"$PATCHING_MAGISK_VERSION\" ]]; then echo $PATCHING_MAGISK_VERSION >> /data/local/tmp/pf_patch.log; fi\n"
            data += "else\n"
            data += "	echo \"❌ ERROR: Patching failed!\"\n"
            data += "fi\n\n"
            if delete_temp_files:
                data += "echo \"Cleaning up ...\"\n"
                # intentionally not including \n
                data += "rm -f /data/local/tmp/pf_patch.sh"

                if patch_method in ["app", "other", "special"]:
                    data += " /data/local/tmp/pf.zip /data/local/tmp/new-boot.img /data/local/tmp/busybox\n"
                    data += "rm -rf /data/local/tmp/pf\n"
                data += "\n"

            f.write(data)
            puml(f"note right\nPatch Script\n====\n{data}\nend note\n")

        print("PixelFlasher patching script contents:")
        print(f"___________________________________________________\n{data.replace('❌', '').replace('⚠️', '')}")
        print("___________________________________________________\n")

        # Transfer extraction script to the phone
        res = device.push_file(f"{dest}", script_path, with_su=perform_as_root)
        if res != 0:
            print("Aborting ...\n")
            puml(":Failed to transfer Patch Script to the phone;<<#red>>\n")
            return -1

        # set the permissions.
        res = device.set_file_permissions(script_path, "755", perform_as_root)
        if res != 0:
            print("Aborting ...\n")
            puml(":Failed to set the executable bit on patch script;<<#red>>\n")
            return -1

        if patch_method in ["app", "other", "special"]:
            # Transfer busybox to the phone
            res = device.push_file(f"{path_to_busybox}", "/data/local/tmp/busybox")
            if res != 0:
                print("Aborting ...\n")
                puml(":Failed to transfer busybox to the phone;<<#red>>\n")
                return -1

            # set the permissions.
            res = device.set_file_permissions("/data/local/tmp/busybox", "755")
            if res != 0:
                print("Aborting ...\n")
                puml(":Failed to set the executable bit on busybox;<<#red>>\n")
                return -1

        #------------------------------------
        # Execute the pf_patch.sh script
        #------------------------------------
        print("\nExecuting the pf_patch.sh script ...")
        print(f"PixelFlasher Patching phone with {getattr(self, "_manual_root_app_name", None) or patch_label}: {with_version}")
        puml(":Executing the patch script;\n")
        debug(f"exec_cmd: {exec_cmd}")
        res = run_shell2(exec_cmd)

        # get the patched_filename
        print("\nChecking patch log: /data/local/tmp/pf_patch.log ...")
        res = device.file_content("/data/local/tmp/pf_patch.log")
        if res == -1:
            print("Aborting ...\n")
            puml(":Failed to pull pf_patch.log from the phone;<<#red>>\n")
            return -1
        else:
            lines = res.split("\n")
            patched_img = lines[0] if len(lines) > 0 else ""
            if patch_method in ["other", "special"]:
                if len(lines) > 1 and lines[1].strip():
                    set_patched_with(lines[1].strip())

        # delete pf_patch.log from phone
        if delete_temp_files:
            print("\nDeleting /data/local/tmp/pf_patch.log from the phone ...")
            res = device.delete("/data/local/tmp/pf_patch.log", perform_as_root)
            if res != 0:
                print("Aborting ...\n")
                puml(":Failed to delete pf_patch.log from the phone;<<#red>>\n")
                return -1

        return patched_img

    # ==========================================
    # Sub Function       patch_kernelsu_script
    # ==========================================
    def patch_kernelsu_script(kernelsu_version):
        assert device is not None
        if 'KernelSU-Next' in patch_flavor:
            patch_label = "KernelSU-Next App"
            success, flavor_path, error_msg, with_version, with_version_code = ensure_root_app_installed('KernelSU-Next')
            if not success:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: {error_msg}")
                puml(f":{error_msg};<<#red>>\n")
                print("Aborting ...\n")
                return -1
            VERSION_VAR = "KSU_NEXT_VERSION"
            PATH_VAR = "KSU_NEXT_PATH"
        elif 'SukiSU' in patch_flavor:
            patch_label = "SukiSU App"
            success, flavor_path, error_msg, with_version, with_version_code = ensure_root_app_installed('SukiSU')
            if not success:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: {error_msg}")
                puml(f":{error_msg};<<#red>>\n")
                print("Aborting ...\n")
                return -1
            VERSION_VAR = "SUKISU_VERSION"
            PATH_VAR = "SUKISU_PATH"
        elif 'Wild_KSU' in patch_flavor:
            patch_label = "Wild_KSU App"
            success, flavor_path, error_msg, with_version, with_version_code = ensure_root_app_installed('Wild_KSU')
            if not success:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: {error_msg}")
                puml(f":{error_msg};<<#red>>\n")
                print("Aborting ...\n")
                return -1
            VERSION_VAR = "WILD_KSU_VERSION"
            PATH_VAR = "WILD_KSU_PATH"
        elif 'BakaSU' in patch_flavor:
            patch_label = "BakaSU App"
            success, flavor_path, error_msg, with_version, with_version_code = ensure_root_app_installed('BakaSU')
            if not success:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: {error_msg}")
                puml(f":{error_msg};<<#red>>\n")
                print("Aborting ...\n")
                return -1
            VERSION_VAR = "BAKASU_VERSION"
            PATH_VAR = "BAKASU_PATH"
        elif 'KernelSU-Legacy' in patch_flavor:
            patch_label = "KernelSU-Legacy App"
            success, flavor_path, error_msg, with_version, with_version_code = ensure_root_app_installed('KernelSU-Legacy')
            if not success:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: {error_msg}")
                puml(f":{error_msg};<<#red>>\n")
                print("Aborting ...\n")
                return -1
            VERSION_VAR = "KSU_VERSION"
            PATH_VAR = "KSU_PATH"
        else:
            patch_label = "KernelSU App"
            success, flavor_path, error_msg, with_version, with_version_code = ensure_root_app_installed('KernelSU')
            if not success:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: {error_msg}")
                puml(f":{error_msg};<<#red>>\n")
                print("Aborting ...\n")
                return -1
            VERSION_VAR = "KSU_VERSION"
            PATH_VAR = "KSU_PATH"
        set_patched_with(with_version)

        print("Creating pf_patch.sh script ...")
        patch_label = patch_flavor
        script_path = "/data/local/tmp/pf_patch.sh"
        exec_cmd = f"\"{get_adb()}\" -s {device.id} shell \"cd /data/local/tmp; /data/local/tmp/pf_patch.sh\""
        perform_as_root = False

        puml(f":Patching with {getattr(self, "_manual_root_app_name", None) or patch_label}: {with_version};\n", True)

        dest = os.path.join(config_path, 'tmp', 'pf_patch.sh')
        with open(dest.strip(), "w", encoding="ISO-8859-1", errors="replace", newline='\n') as f:
            data = " #!/system/bin/sh\n"
            data += " ##############################################################################\n"
            data += f" # PixelFlasher {VERSION} patch script using {getattr(self, "_manual_root_app_name", None) or patch_label} {with_version}\n"
            data += " ##############################################################################\n"
            data += f"{VERSION_VAR}=\"{with_version_code}\"\n"
            data += f"{PATH_VAR}={flavor_path}\n"
            data += f"STOCK_SHA1={stock_sha1}\n"
            data += f"ARCH={device.architecture}\n\n"
            data += "cd /data/local/tmp\n"
            data += f"if [ -f\"/data/local/tmp/pf_patch.log\" ]; then\n"
            data += f"    rm -f \"/data/local/tmp/pf_patch.log\"\n"
            data += "fi\n"
            data += "rm -rf pf || { echo 'ERROR: Failed to remove directory pf'; exit 1; }\n"
            data += "mkdir pf || { echo 'ERROR: Failed to create directory pf'; exit 1; }\n"
            data += "cd pf\n"
            data += "mv ../magiskboot .\n"
            data += "mv ../Image .\n"
            data += "chmod 755 magiskboot\n"
            data += f"cp {self.config.phone_path}/{boot_img} ./boot.img\n\n"

            data += "echo \"Unpacking boot.img ...\"\n"
            data += "./magiskboot unpack boot.img\n\n"

            data += "echo \"Replacing Kernel ...\"\n"
            data += "mv -f Image kernel\n\n"

            data += "echo \"Repacking boot.img ...\"\n"
            data += "./magiskboot repack boot.img\n\n"

            data += "if [ -f ./magiskboot ]; then\n"
            data += "    PATCH_SHA1=$(./magiskboot sha1 new-boot.img | cut -c-8)\n"
            data += "elif command -v sha1sum >/dev/null 2>&1; then\n"
            data += "    PATCH_SHA1=$(sha1sum new-boot.img | cut -c-8)\n"
            data += "else\n"
            data += "    PATCH_SHA1=$(/data/local/tmp/busybox sha1sum new-boot.img | cut -c-8)\n"
            data += "fi\n"
            data += "echo \"PATCH_SHA1:     $PATCH_SHA1\"\n"
            data += f"PATCH_FILENAME={patch_name}_${{{VERSION_VAR}}}_${{STOCK_SHA1}}_${{PATCH_SHA1}}.img\n"
            data += "echo \"PATCH_FILENAME: $PATCH_FILENAME\"\n"

            data += f"cp -f /data/local/tmp/pf/new-boot.img {self.config.phone_path}/${{PATCH_FILENAME}}\n"

            data += f"if [[ -s {self.config.phone_path}/${{PATCH_FILENAME}} ]]; then\n"
            data += "	echo $PATCH_FILENAME > /data/local/tmp/pf_patch.log\n"
            data += f"	if [[ -n \"${VERSION_VAR}\" ]]; then echo ${VERSION_VAR} >> /data/local/tmp/pf_patch.log; fi\n"
            data += "else\n"
            data += "	echo \"❌ ERROR: Patching failed!\"\n"
            data += "fi\n\n"
            if delete_temp_files:
                data += "echo \"Cleaning up ...\"\n"
                # intentionally not including \n
                data += "rm -rf /data/local/tmp/pf\n"
                data += "rm -f /data/local/tmp/pf_patch.sh\n"
                data += "\n"

            f.write(data)
            puml(f"note right\nPatch Script\n====\n{data}\nend note\n")

        print("PixelFlasher patching script contents:")
        print(f"___________________________________________________\n{data.replace('❌', '').replace('⚠️', '')}")
        print("___________________________________________________\n")

        # Transfer extraction script to the phone
        res = device.push_file(f"{dest}", script_path, with_su=perform_as_root)
        if res != 0:
            print("Aborting ...\n")
            puml(":Failed to transfer Patch Script to the phone;<<#red>>\n")
            return -1

        # set the permissions.
        res = device.set_file_permissions(script_path, "755", perform_as_root)
        if res != 0:
            print("Aborting ...\n")
            puml(":Failed to set the executable bit on patch script;<<#red>>\n")
            return -1

        #------------------------------------
        # Execute the pf_patch.sh script
        #------------------------------------
        print("Executing the pf_patch.sh script ...")
        print(f"PixelFlasher Patching phone with {getattr(self, "_manual_root_app_name", None) or patch_label}: {with_version}")
        puml(":Executing the patch script;\n")
        debug(f"exec_cmd: {exec_cmd}")
        res = run_shell2(exec_cmd)

        # get the patched_filename
        print("Checking patch log: /data/local/tmp/pf_patch.log ...")
        res = device.file_content("/data/local/tmp/pf_patch.log")
        if res == -1:
            print("Aborting ...\n")
            puml(":Failed to pull pf_patch.log from the phone;<<#red>>\n")
            return -1
        else:
            lines = res.split("\n")
            patched_img = lines[0] if len(lines) > 0 else ""

        # delete pf_patch.log from phone
        if delete_temp_files:
            print("\nDeleting /data/local/tmp/pf_patch.log from the phone ...")
            res = device.delete("/data/local/tmp/pf_patch.log", perform_as_root)
            if res != 0:
                print("Aborting ...\n")
                puml(":Failed to delete pf_patch.log from the phone;<<#red>>\n")
                return -1

        return patched_img

    # ==========================================
    # Sub Function     patch_kernelsu_lkm_script
    # ==========================================
    def patch_kernelsu_lkm_script():
        assert device is not None
        if 'KernelSU-Next' in patch_flavor:
            patch_label = "KernelSU-Next App"
            success, flavor_path, error_msg, with_version, with_version_code = ensure_root_app_installed('KernelSU-Next')
            if not success:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: {error_msg}")
                puml(f":{error_msg};<<#red>>\n")
                print("Aborting ...\n")
                return -1, ""
            VERSION_VAR = "KSU_NEXT_VERSION"
            PATH_VAR = "KSU_NEXT_PATH"
        elif 'SukiSU' in patch_flavor:
            patch_label = "SukiSU App"
            success, flavor_path, error_msg, with_version, with_version_code = ensure_root_app_installed('SukiSU')
            if not success:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: {error_msg}")
                puml(f":{error_msg};<<#red>>\n")
                print("Aborting ...\n")
                return -1, ""
            VERSION_VAR = "SUKISU_VERSION"
            PATH_VAR = "SUKISU_PATH"
        elif 'Wild_KSU' in patch_flavor:
            patch_label = "Wild_KSU App"
            success, flavor_path, error_msg, with_version, with_version_code = ensure_root_app_installed('Wild_KSU')
            if not success:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: {error_msg}")
                puml(f":{error_msg};<<#red>>\n")
                print("Aborting ...\n")
                return -1, ""
            VERSION_VAR = "WILD_KSU_VERSION"
            PATH_VAR = "WILD_KSU_PATH"
        elif 'BakaSU' in patch_flavor:
            patch_label = "BakaSU App"
            success, flavor_path, error_msg, with_version, with_version_code = ensure_root_app_installed('BakaSU')
            if not success:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: {error_msg}")
                puml(f":{error_msg};<<#red>>\n")
                print("Aborting ...\n")
                return -1, ""
            VERSION_VAR = "BAKASU_VERSION"
            PATH_VAR = "BAKASU_PATH"
        elif 'KernelSU-Legacy' in patch_flavor:
            patch_label = "KernelSU-Legacy App"
            success, flavor_path, error_msg, with_version, with_version_code = ensure_root_app_installed('KernelSU-Legacy')
            if not success:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: {error_msg}")
                puml(f":{error_msg};<<#red>>\n")
                print("Aborting ...\n")
                return -1, ""
            VERSION_VAR = "KSU_VERSION"
            PATH_VAR = "KSU_PATH"
        else:
            patch_label = "KernelSU App"
            success, flavor_path, error_msg, with_version, with_version_code = ensure_root_app_installed('KernelSU')
            if not success:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: {error_msg}")
                puml(f":{error_msg};<<#red>>\n")
                print("Aborting ...\n")
                return -1, ""
            VERSION_VAR = "KSU_VERSION"
            PATH_VAR = "KSU_PATH"

        try:
            version_code_int = int(with_version_code)
        except (ValueError, TypeError):
            # Handle the case where conversion fails assume very high version code
            version_code_int = 9999999
            print(f"⚠️ Warning: Could not convert version code '{with_version_code}' to integer, using default value")

        path_to_busybox = os.path.join(get_bundle_dir(),'bin', f"busybox_{device.architecture}")
        script_path = "/data/local/tmp/pf_patch.sh"
        exec_cmd = f"\"{get_adb()}\" -s {device.id} shell /data/local/tmp/pf_patch.sh"
        perform_as_root = False

        set_patched_with(with_version)
        puml(f":Patching with {getattr(self, "_manual_root_app_name", None) or patch_label}: {with_version};\n", True)

        dest = os.path.join(config_path, 'tmp', 'pf_patch.sh')
        mountType = ""
        ksud_mount = ''
        skip_magiskboot = False
        # Patch flavor based cmd selector
        if self.config.force_ksud_mount_selection or patch_flavor == 'Wild_KSU_LKM' or (patch_flavor == 'KernelSU-Next_LKM' and version_code_int < 32857) :
            magiskboot = "magiskboot"
            # show a question dialog to ask the user to select mount type MagicMount or OverlayFS
            title = _("Select dynamic module mount system")
            buttons_text = ["MagicMount", "OverlayFS", _("Dynamic"), _("Cancel")]
            message = _('''
## Select dynamic module mount

- **System MagicMount**
  `Magic Mount is more stable and compatible (when supported, mostly older versions).`
- **OverlayFS**
- **Dynamic**
  `Recommended for newer versions.`

''')
            print(f"\n*** Dialog ***\n{message}\n______________\n")
            dlg = MessageBoxEx(
                parent=self,
                title=title,
                message=message,
                button_texts=buttons_text,
                default_button=3,
                disable_buttons=[],
                is_md=True,
                size=[650,240],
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
                geometry_key="msg_ksu_lkm_mount_system",
            )
            result = dlg.ShowModal()
            dlg.Destroy()
            print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed {buttons_text[result -1]}")
            if result == 1:
                ksud_mount = "ksud_magic"
                mountType = "magicmount"
                print("User selected MagicMount for dynamic module mount system.")
            elif result == 2:
                ksud_mount = "ksud_overlayfs"
                mountType = "overlayfs"
                print("User selected OverlayFS for dynamic module mount system.")
            elif result == 3:
                ksud_mount = "ksud"
                mountType = ""
                print("User selected None / Dynamic for dynamic module mount system.")
            if result == 4:
                print("⚠️ User cancelled, Aborting ...")
                return -1, ""
        else:
            ksud_mount = "ksud"
            magiskboot = "magiskboot"
        if patch_flavor == 'SukiSU_LKM' and (device.sukisu_package == 'com.sukisu.nova' or version_code_int >= 40796):
            # SukiSU Nova (com.sukisu.nova) and SukiSU Ultra >= 4.1.3 (version code 40796) do not accept --magiskboot
            skip_magiskboot = True
        if patch_flavor == 'KernelSU_LKM' and version_code_int >= 32525:
            # as of KernelSU 3.2.5 (version code 32525), magiskboot flag is not accepted
            skip_magiskboot = True
        if patch_flavor == 'KernelSU-Next_LKM' and version_code_int >= 33214:
            # as of KernelSU 3.3.0 (version code 33214), magiskboot flag is not accepted
            skip_magiskboot = True
        if patch_flavor == 'BakaSU_LKM':
            # BakaSU ksud uses built-in android_bootimg and does not accept --magiskboot
            skip_magiskboot = True

        # Create the patch script
        with open(dest.strip(), "w", encoding="ISO-8859-1", errors="replace", newline='\n') as f:
            data = " #!/system/bin/sh\n"
            data += " ##############################################################################\n"
            data += f" # PixelFlasher {VERSION} patch script using {getattr(self, "_manual_root_app_name", None) or patch_label} {with_version}\n"
            data += " ##############################################################################\n"
            data += f"{VERSION_VAR}=\"{with_version_code}\"\n"
            data += f"STOCK_SHA1={stock_sha1}\n"
            data += f"{PATH_VAR}={flavor_path}\n"

            data += f"ARCH={device.architecture}\n"
            data += f"cp {flavor_path} /data/local/tmp/pf.zip\n"
            data += "cd /data/local/tmp\n"
            data += "if [ -f \"/data/local/tmp/pf_patch.log\" ]; then\n"
            data += "    rm -f \"/data/local/tmp/pf_patch.log\"\n"
            data += "fi\n"
            data += "rm -rf pf || { echo 'ERROR: Failed to remove directory pf'; exit 1; }\n"
            data += "mkdir pf || { echo 'ERROR: Failed to create directory pf'; exit 1; }\n"
            data += "cd pf\n"
            data += "../busybox unzip -o ../pf.zip\n"
            data += "mkdir -p assets\n"
            data += "cd assets\n"
            data += "for FILE in ../lib/$ARCH/lib*.so; do\n"
            data += r"    NEWNAME=$(echo $FILE | toybox sed -En 's/.*\/lib(.*)\.so/\1/p')"
            data += "\n"
            data += "    echo \"Copying [$FILE] to [$NEWNAME]\"\n"
            data += "    cp $FILE $NEWNAME\n"
            data += "done\n"
            data += f"KSUD_BIN=\"{ksud_mount}\"\n"
            data += f"MAGISKBOOT_BIN=\"{magiskboot}\"\n"
            if patch_flavor == 'SukiSU_LKM' and ksud_mount == 'ksud':
                data += "if [ -f zakozako ]; then\n"
                data += "    # Legacy SukiSU Ultra (< 4.0.0) bundles zakozako/zakoboot\n"
                data += "    KSUD_BIN=\"zakozako\"\n"
                data += "    if [ -f zakoboot ]; then\n"
                data += "        MAGISKBOOT_BIN=\"zakoboot\"\n"
                data += "    fi\n"
                data += "elif [ ! -f \"$KSUD_BIN\" ]; then\n"
                data += "    KSUD_SOURCE=$(ls -S ../lib/$ARCH/lib*.so 2>/dev/null | head -n 1)\n"
                data += "    if [ -z \"$KSUD_SOURCE\" ]; then echo 'ERROR: No native libraries found in the selected app'; exit 1; fi\n"
                data += "    echo \"Copying [$KSUD_SOURCE] to [$KSUD_BIN]\"\n"
                data += "    cp \"$KSUD_SOURCE\" \"$KSUD_BIN\"\n"
                data += "fi\n"
            else:
                data += "if [ ! -f \"$KSUD_BIN\" ]; then\n"
                data += "    KSUD_SOURCE=$(ls -S ../lib/$ARCH/lib*.so 2>/dev/null | head -n 1)\n"
                data += "    if [ -z \"$KSUD_SOURCE\" ]; then echo 'ERROR: No native libraries found in the selected app'; exit 1; fi\n"
                data += "    echo \"Copying [$KSUD_SOURCE] to [$KSUD_BIN]\"\n"
                data += "    cp \"$KSUD_SOURCE\" \"$KSUD_BIN\"\n"
                data += "fi\n"
            data += "chmod 755 *\n"
            data += f"PATCHING_{VERSION_VAR}=$(/data/local/tmp/pf/assets/$KSUD_BIN -V)\n"
            data += f"echo \"PATCHING_{VERSION_VAR}: $PATCHING_{VERSION_VAR}\"\n"

            data += "echo -------------------------\n"
            data += "echo \"Creating a patch ...\"\n"
            data += "rm -f kernelsu_boot_* kernelsu_patched_*\n"
            kmi_override = ''
            if self.config.override_kmi:
                kmi_override = f" --kmi {self.config.override_kmi}"
                data += "echo \"Overriding KMI ...\"\n"
            data += "NEWEST_FILE1=$(ls -t | head -n 1)\n"
            if skip_magiskboot:
                data += f"./\"$KSUD_BIN\" boot-patch -b {self.config.phone_path}/{boot_img} {kmi_override} | tee temp_file\n"
            else:
                data += "USE_MAGISKBOOT=0\n"
                data += "if [ -f \"./$MAGISKBOOT_BIN\" ]; then\n"
                data += "    BOOT_PATCH_HELP=$(./\"$KSUD_BIN\" boot-patch --help 2>&1)\n"
                data += "    case \"$BOOT_PATCH_HELP\" in\n"
                data += "        *--magiskboot*)\n"
                data += "            USE_MAGISKBOOT=1\n"
                data += "            ;;\n"
                data += "    esac\n"
                data += "fi\n"
                data += "if [ \"$USE_MAGISKBOOT\" -eq 1 ]; then\n"
                data += f"    ./\"$KSUD_BIN\" boot-patch -b {self.config.phone_path}/{boot_img} --magiskboot \"$MAGISKBOOT_BIN\" {kmi_override} | tee temp_file\n"
                data += "else\n"
                data += f"    ./\"$KSUD_BIN\" boot-patch -b {self.config.phone_path}/{boot_img} {kmi_override} | tee temp_file\n"
                data += "fi\n"

            data += "OUTPUT_FILE=$(grep -o '/data/local/tmp/pf/assets/[^ ]*' \"temp_file\" | tail -n 1 | xargs basename)\n"
            data += "echo \"OUTPUT_FILE: [${OUTPUT_FILE}]\"\n"
            data += "rm -f temp_file\n"
            data += "NEWEST_FILE2=$(ls -t | head -n 1)\n"
            data += "if [ \"${NEWEST_FILE1}\" = \"${NEWEST_FILE2}\" ] || [ \"${OUTPUT_FILE}\" != \"${NEWEST_FILE2}\" ]; then\n"
            data += "    echo \"ERROR: No new file is created. Patching failed!\"\n"
            data += "    echo \"       NEWEST_FILE:    [${NEWEST_FILE2}]\"\n"
            data += "else\n"
            data += "    echo \"Found ${NEWEST_FILE2} continuing ...\"\n"
            data += "    if [ -f \"./$MAGISKBOOT_BIN\" ]; then\n"
            data += "        PATCH_SHA1=$(./\"$MAGISKBOOT_BIN\" sha1 \"${NEWEST_FILE2}\" | cut -c-8)\n"
            data += "    elif command -v sha1sum >/dev/null 2>&1; then\n"
            data += "        PATCH_SHA1=$(sha1sum \"${NEWEST_FILE2}\" | cut -c-8)\n"
            data += "    else\n"
            data += "        PATCH_SHA1=$(/data/local/tmp/busybox sha1sum \"${NEWEST_FILE2}\" | cut -c-8)\n"
            data += "    fi\n"
            data += "    echo \"PATCH_SHA1:     $PATCH_SHA1\"\n"
            data += f"    PATCH_FILENAME={patch_name}_${{{VERSION_VAR}}}_${{STOCK_SHA1}}_${{PATCH_SHA1}}.img\n"
            data += "    echo \"PATCH_FILENAME: $PATCH_FILENAME\"\n"
            data += "    if [ -f \"${NEWEST_FILE2}\" ]; then\n"
            data += f"        cp \"${{NEWEST_FILE2}}\" \"{self.config.phone_path}/${{PATCH_FILENAME}}\"\n"
            data += "    fi\n"
            data += f"    if [[ -s \"{self.config.phone_path}/${{PATCH_FILENAME}}\" ]]; then\n"
            data += "        echo $PATCH_FILENAME > /data/local/tmp/pf_patch.log\n"
            data += f"        if [[ -n \"$PATCHING_{VERSION_VAR}\" ]]; then\n"
            data += f"            echo \"$PATCHING_{VERSION_VAR}\" >> /data/local/tmp/pf_patch.log\n"
            data += "        fi\n"
            data += "    else\n"
            data += "        echo \"❌ ERROR: Patching failed!\"\n"
            data += "    fi\n"
            data += "fi\n\n"
            if delete_temp_files:
                data += "echo \"Cleaning up ...\"\n"
                data += "rm -f /data/local/tmp/pf_patch.sh /data/local/tmp/pf.zip /data/local/tmp/busybox\n"
                data += "rm -rf /data/local/tmp/pf\n"
                data += "\n"

            f.write(data)
            puml(f"note right\nPatch Script\n====\n{data}\nend note\n")

        print("PixelFlasher patching script contents:")
        print(f"___________________________________________________\n{data.replace('❌', '').replace('⚠️', '')}")
        print("___________________________________________________\n")

        # Transfer extraction script to the phone
        res = device.push_file(f"{dest}", script_path, with_su=perform_as_root)
        if res != 0:
            print("Aborting ...\n")
            puml(":Failed to transfer Patch Script to the phone;<<#red>>\n")
            return -1, mountType

        # set the permissions.
        res = device.set_file_permissions(script_path, "755", perform_as_root)
        if res != 0:
            print("Aborting ...\n")
            puml(":Failed to set the executable bit on patch script;<<#red>>\n")
            return -1, mountType

        # Transfer busybox to the phone
        res = device.push_file(f"{path_to_busybox}", "/data/local/tmp/busybox")
        if res != 0:
            print("Aborting ...\n")
            puml(":Failed to transfer busybox to the phone;<<#red>>\n")
            return -1, mountType

        # set the permissions.
        res = device.set_file_permissions("/data/local/tmp/busybox", "755")
        if res != 0:
            print("Aborting ...\n")
            puml(":Failed to set the executable bit on busybox;<<#red>>\n")
            return -1, mountType

        #------------------------------------
        # Execute the pf_patch.sh script
        #------------------------------------
        print("Executing the pf_patch.sh script ...")
        print(f"PixelFlasher Patching phone with {getattr(self, "_manual_root_app_name", None) or patch_label}: {with_version}")
        puml(":Executing the patch script;\n")
        debug(f"exec_cmd: {exec_cmd}")
        res = run_shell2(exec_cmd)

        # get the patched_filename
        print("Checking patch log: /data/local/tmp/pf_patch.log ...")
        res = device.file_content("/data/local/tmp/pf_patch.log")
        if res == -1:
            print("Aborting ...\n")
            puml(":Failed to pull pf_patch.log from the phone;<<#red>>\n")
            return -1, mountType
        else:
            lines = res.split("\n")
            patched_img = lines[0] if len(lines) > 0 else ""
            if patch_method == "other":
                set_patched_with(lines[1]) if len(lines) > 1 else ""

        # delete pf_patch.log from phone
        if delete_temp_files:
            print("\nDeleting /data/local/tmp/pf_patch.log from the phone ...")
            res = device.delete("/data/local/tmp/pf_patch.log", perform_as_root)
            if res != 0:
                print("Aborting ...\n")
                puml(":Failed to delete pf_patch.log from the phone;<<#red>>\n")
                return -1, mountType

        return patched_img, mountType

    # ==========================================
    # Sub Function     patch_apatch_script
    # ==========================================
    def patch_apatch_script(patch_method="app", kernel_patch_version=""):
        assert device is not None
        path_to_busybox = ''

        print("Creating pf_patch.sh script ...")
        if patch_method == "rooted":
            patch_label = "rooted APatch"
            script_path = "/data/adb/apatch/pf_patch.sh"
            exec_cmd = f"\"{get_adb()}\" -s {device.id} shell \"su -c \'cd /data/adb/apatch; ./pf_patch.sh\'\""
            with_version = device.apatch_version
            with_version_code = device.apatch_version_code
            perform_as_root = True
        elif patch_method == "app":
            patch_label = "APatch App"
            path_to_busybox = os.path.join(get_bundle_dir(),'bin', f"busybox_{device.architecture}")
            script_path = "/data/local/tmp/pf_patch.sh"
            # if is_rooted:
            #     exec_cmd = f"\"{get_adb()}\" -s {device.id} shell \"su -c \'/data/local/tmp/pf_patch.sh\'\""
            # else:
            exec_cmd = f"\"{get_adb()}\" -s {device.id} shell /data/local/tmp/pf_patch.sh"
            with_version = device.get_uncached_apatch_app_version()
            with_version_code = device.apatch_app_version_code
            perform_as_root = False
        elif patch_method == "manual":
            patch_label = "APatch Manual"
            path_to_busybox = os.path.join(get_bundle_dir(),'bin', f"busybox_{device.architecture}")
            script_path = "/data/local/tmp/pf_patch.sh"
            exec_cmd = f"\"{get_adb()}\" -s {device.id} shell /data/local/tmp/pf_patch.sh"
            with_version = kernel_patch_version
            with_version_code = kernel_patch_version
            perform_as_root = False
        else:
            print(f"ERROR: Unsupported patch method: {patch_method}")
            puml(":Unsupported patch method;<<#red>>\n")
            return -1

        skip_magiskboot = False
        try:
            version_code_int = int(with_version_code)
        except (ValueError, TypeError):
            # Handle the case where conversion fails assume very high version code
            version_code_int = 9999999
            print(f"⚠️ Warning: Could not convert version code '{with_version_code}' to integer, using default value")
        if version_code_int >= 11219:
            # as of SukiSU 4.1.3 (version code 40796), magiskboot flag is not accepted
            skip_magiskboot = True

        skip_superkey = False
        superkey = ""
        # As of APatch version 11224 boot_patch.sh doesn't yet handle empty superkey.
        # Until APatch fixes this, let's skip this dialog when not in manual mode.
        # if skip_magiskboot:
        if skip_magiskboot and patch_method == "manual":
            # present a yes / no dialog to ask the user if they want to use a custom superkey for the patching process
            dialog1 = wx.MessageDialog(None,
                _("The current version of APatch can create a patch without a custom superkey. (Default)\n"
                "If you choose to use a custom superkey, you will be prompted to enter one.\n\n"
                "Do you want to use a custom superkey?"),
                _("Custom Superkey"),
                style=wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING)
            if dialog1.ShowModal() == wx.ID_NO:
                skip_superkey = True
            dialog1.Destroy()
        if not skip_superkey:
            dialog = wx.TextEntryDialog(None,
                _("The SUPERKEY has higher privileges than root access.\n"
                "Weak or compromised keys can result in unauthorized control of your device.\n"
                "It is critical to use robust keys and safeguard them from exposure to maintain the security of your device.\n\n"
                "The length of superkey should be at least 8 characters and include both numbers and letters."),
                _("Please enter a Superkey"), style=wx.OK | wx.CANCEL)
            while True:
                if dialog.ShowModal() == wx.ID_OK:
                    superkey = dialog.GetValue()
                    if len(superkey) < 8:
                        print("Superkey is too short. It should be at least 8 characters.")
                        puml(":Superkey is too short. It should be at least 8 characters.;<<#red>>\n")
                        continue
                    if not any(char.isdigit() for char in superkey):
                        print("Superkey should include at least one number.")
                        puml(":Superkey should include at least one number.;<<#red>>\n")
                        continue
                    if not any(char.isalpha() for char in superkey):
                        print("Superkey should include at least one letter.")
                        puml(":Superkey should include at least one letter.;<<#red>>\n")
                        continue
                    break  # Valid input received
                else:
                    print("User cancelled.")
                    print("Aborting ...\n")
                    dialog.Destroy()
                    return -1

            dialog.Destroy()

        set_patched_with(with_version)
        puml(f":Patching with {getattr(self, "_manual_root_app_name", None) or patch_label}: {with_version};\n", True)

        dest = os.path.join(config_path, 'tmp', 'pf_patch.sh')
        with open(dest.strip(), "w", encoding="ISO-8859-1", errors="replace", newline='\n') as f:
            data = " #!/system/bin/sh\n"
            data += " ##############################################################################\n"
            data += f" # PixelFlasher {VERSION} patch script using {getattr(self, "_manual_root_app_name", None) or patch_label} {with_version}\n"
            data += " ##############################################################################\n"
            data += f"APATCH_VERSION=\"{with_version_code}\"\n"
            data += f"STOCK_SHA1={stock_sha1}\n"
            apatch_path = device.apatch_path
            data += f"APATCH_PATH={apatch_path}\n"
            data += f"if [ -f\"/data/local/tmp/pf_patch.log\" ]; then\n"
            data += f"    rm -f \"/data/local/tmp/pf_patch.log\"\n"
            data += "fi\n"

            if patch_method == "app":
                data += f"ARCH={device.architecture}\n"
                data += f"cp {apatch_path} /data/local/tmp/pf.zip\n"
                data += "cd /data/local/tmp\n"
                data += "rm -rf pf || { echo 'ERROR: Failed to remove directory pf'; exit 1; }\n"
                data += "mkdir pf || { echo 'ERROR: Failed to create directory pf'; exit 1; }\n"
                data += "cd pf\n"
                data += "../busybox unzip -o ../pf.zip\n"
                data += "cd assets\n"
                data += "for FILE in ../lib/$ARCH/lib*.so; do\n"
                data += r"    NEWNAME=$(echo $FILE | toybox sed -En 's/.*\/lib(.*)\.so/\1/p')"
                data += "\n"
                data += "    echo \"Copying [$FILE] to [$NEWNAME]\"\n"
                data += "    cp $FILE $NEWNAME\n"
                data += "done\n"
                data += "chmod 755 *\n"
                data += "PATCHING_APATCH_VERSION=$(/data/local/tmp/pf/assets/apd -V)\n"
                data += "echo \"PATCHING_APATCH_VERSION: $PATCHING_APATCH_VERSION\"\n"
                if init_boot_path is not None:
                    # unpack ramdisk.cpio from init_boot.img first and place it in the assets folder
                    data += "echo \"Extracting ramdisk from init_boot ...\"\n"
                    data += f"cp {self.config.phone_path}/{init_boot_img} ./init_boot.img\n"
                    if not skip_magiskboot:
                        data += "./magiskboot unpack init_boot.img\n"
            elif patch_method == "manual":
                data += "ARCH=$(uname -m)\n"
                data += "cd /data/local/tmp\n"
                data += "rm -rf pf || { echo 'ERROR: Failed to remove directory pf'; exit 1; }\n"
                data += "mkdir pf || { echo 'ERROR: Failed to create directory pf'; exit 1; }\n"
                data += "cd pf\n"
                if not skip_magiskboot:
                    data += "mv ../magiskboot .\n"
                data += "mv ../kptools-android .\n"
                data += "cp kptools-android kptools\n"
                data += "mv ../kpimg-android .\n"
                data += "cp kpimg-android kpimg\n"
                data += "chmod 755 *\n"
                if boot_path is not None:
                    # unpack boot.img
                    data += f"cp {self.config.phone_path}/{boot_img} ./boot.img\n"
                    data += f"echo \"Unpacking boot.img [{boot_img}] ...\"\n"
                    if skip_magiskboot:
                        data += "./kptools-android unpack boot.img\n"
                    else:
                        data += "./magiskboot unpack boot.img\n"
                    data += "mv kernel kernel-b\n"
                else:
                    print("ERROR: boot.img not found")
                    puml(":boot.img not found;<<#red>>\n")
                    return -1
                data += "echo \"Creating a patch ...\"\n"
                if skip_superkey:
                    data += f"./kptools-android -p --image kernel-b --kpimg kpimg-android --out kernel\n"
                else:
                    data += f"./kptools-android -p --image kernel-b --skey \'{superkey}\' --kpimg kpimg-android --out kernel\n"
                data += "echo \"Repacking boot.img ...\"\n"
                if skip_magiskboot:
                    data += "./kptools-android repack boot.img\n"
                else:
                    data += "./magiskboot repack boot.img\n"
                data += "PATCHING_APATCH_VERSION=$(/data/local/tmp/pf/./kptools-android -v)\n"
                data += "echo \"PATCHING_APATCH_VERSION: $PATCHING_APATCH_VERSION\"\n"

            if patch_method != "manual":
                data += "echo \"Creating a patch ...\"\n"
                if skip_magiskboot:
                    data += f"./boot_patch.sh {superkey} {self.config.phone_path}/{boot_img}\n"
                else:
                    data += f"./boot_patch.sh {superkey} {self.config.phone_path}/{boot_img} -K kpatch\n"
            if skip_magiskboot:
                data += "if [ -f ./kptools ]; then\n"
                data += "    PATCH_SHA1=$(./kptools sha1 new-boot.img | cut -c-8)\n"
                data += "elif command -v sha1sum >/dev/null 2>&1; then\n"
                data += "    PATCH_SHA1=$(sha1sum new-boot.img | cut -c-8)\n"
                data += "else\n"
                data += "    PATCH_SHA1=$(/data/local/tmp/busybox sha1sum new-boot.img | cut -c-8)\n"
                data += "fi\n"
            else:
                data += "if [ -f ./magiskboot ]; then\n"
                data += "    PATCH_SHA1=$(./magiskboot sha1 new-boot.img | cut -c-8)\n"
                data += "elif command -v sha1sum >/dev/null 2>&1; then\n"
                data += "    PATCH_SHA1=$(sha1sum new-boot.img | cut -c-8)\n"
                data += "else\n"
                data += "    PATCH_SHA1=$(/data/local/tmp/busybox sha1sum new-boot.img | cut -c-8)\n"
                data += "fi\n"
            data += "echo \"PATCH_SHA1:     $PATCH_SHA1\"\n"
            data += f"PATCH_FILENAME={patch_name}_${{APATCH_VERSION}}_${{STOCK_SHA1}}_${{PATCH_SHA1}}.img\n"
            data += "echo \"PATCH_FILENAME: $PATCH_FILENAME\"\n"

            if patch_method in ["app"]:
                data += f"cp -f /data/local/tmp/pf/assets/new-boot.img {self.config.phone_path}/${{PATCH_FILENAME}}\n"
            else:
                data += f"mv new-boot.img {self.config.phone_path}/${{PATCH_FILENAME}}\n"

            data += f"if [[ -s {self.config.phone_path}/${{PATCH_FILENAME}} ]]; then\n"
            data += "	echo $PATCH_FILENAME > /data/local/tmp/pf_patch.log\n"
            data += "	if [[ -n \"$PATCHING_APATCH_VERSION\" ]]; then echo $PATCHING_APATCH_VERSION >> /data/local/tmp/pf_patch.log; fi\n"
            data += "else\n"
            data += "	echo \"❌ ERROR: Patching failed!\"\n"
            data += "fi\n\n"
            if delete_temp_files:
                data += "echo \"Cleaning up ...\"\n"
                # intentionally not including \n
                data += "rm -f /data/local/tmp/pf_patch.sh"

                if patch_method in ["app"]:
                    data += " /data/local/tmp/pf.zip /data/local/tmp/new-boot.img /data/local/tmp/busybox\n"
                    data += "rm -rf /data/local/tmp/pf\n"
                elif patch_method == "manual":
                    data += "rm -rf /data/local/tmp/pf\n"
                data += "\n"

            f.write(data)
            puml(f"note right\nPatch Script\n====\n{data}\nend note\n")

        print("PixelFlasher patching script contents:")
        print(f"___________________________________________________\n{data.replace('❌', '').replace('⚠️', '')}")
        print("___________________________________________________\n")

        # Transfer extraction script to the phone
        res = device.push_file(f"{dest}", script_path, with_su=perform_as_root)
        if res != 0:
            print("Aborting ...\n")
            puml(":Failed to transfer Patch Script to the phone;<<#red>>\n")
            return -1

        # set the permissions.
        res = device.set_file_permissions(script_path, "755", perform_as_root)
        if res != 0:
            print("Aborting ...\n")
            puml(":Failed to set the executable bit on patch script;<<#red>>\n")
            return -1

        if patch_method in ["app", "other"]:
            # Transfer busybox to the phone
            res = device.push_file(f"{path_to_busybox}", "/data/local/tmp/busybox")
            if res != 0:
                print("Aborting ...\n")
                puml(":Failed to transfer busybox to the phone;<<#red>>\n")
                return -1

            # set the permissions.
            res = device.set_file_permissions("/data/local/tmp/busybox", "755")
            if res != 0:
                print("Aborting ...\n")
                puml(":Failed to set the executable bit on busybox;<<#red>>\n")
                return -1

        #------------------------------------
        # Execute the pf_patch.sh script
        #------------------------------------
        print("Executing the pf_patch.sh script ...")
        print(f"PixelFlasher Patching phone with {getattr(self, "_manual_root_app_name", None) or patch_label}: {with_version}")
        puml(":Executing the patch script;\n")
        debug(f"exec_cmd: {exec_cmd}")
        res = run_shell2(exec_cmd)

        # get the patched_filename
        print("Checking patch log: /data/local/tmp/pf_patch.log ...")
        res = device.file_content("/data/local/tmp/pf_patch.log")
        if res == -1:
            print("Aborting ...\n")
            puml(":Failed to pull pf_patch.log from the phone;<<#red>>\n")
            return -1
        else:
            lines = res.split("\n")
            patched_img = lines[0] if len(lines) > 0 else ""
            if patch_method == "other":
                set_patched_with(lines[1]) if len(lines) > 1 else ""

        # delete pf_patch.log from phone
        if delete_temp_files:
            print("\nDeleting /data/local/tmp/pf_patch.log from the phone ...")
            res = device.delete("/data/local/tmp/pf_patch.log", perform_as_root)
            if res != 0:
                print("Aborting ...\n")
                puml(":Failed to delete pf_patch.log from the phone;<<#red>>\n")
                return -1

        return patched_img

    # ==========================================
    # Sub Function     magisk_not_found
    # ==========================================
    def magisk_not_found():
        assert device is not None
        print("Unable to find magisk on the phone, perhaps it is hidden?")
        puml(":Magisk not found;<<#orange>>\n")
        # Message to Launch Manually and Patch
        title = _("Magisk Manager is not detected.")
        message_en =  f"WARNING: Magisk Manager [{get_rooting_app_package('magisk')}] is not found on the phone\n\n"
        message_en += "This could be either because it is hidden, not installed or things changed outside of PixelFlasher\n\n"
        message_en += "If it is installed and hidden, then you should abort and then unhide it.\n"
        message_en += "If things were changed outside of PixelFlasher, then refresh the phone by using the Scan button.\n"
        message_en += "If Magisk is not installed, PixelFlasher can install it for you and use it for patching.\n\n"
        message_en += "WARNING: Do not install Magisk again if it is currently hidden.\n"
        message_en += "Do you want PixelFlasher to download and install Magisk?\n"
        message_en += "You will be given a choice of Magisk Version to install.\n\n"
        message_en += "Click OK to continue with Magisk installation.\n"
        message_en += "or Hit CANCEL to abort."
        message =  _("WARNING: Magisk Manager [%s] is not found on the phone\n\n") % get_rooting_app_package('magisk')
        message += _("This could be either because it is hidden, not installed or things changed outside of PixelFlasher\n\n")
        message += _("If it is installed and hidden, then you should abort and then unhide it.\n")
        message += _("If things were changed outside of PixelFlasher, then refresh the phone by using the Scan button.\n")
        message += _("If Magisk is not installed, PixelFlasher can install it for you and use it for patching.\n\n")
        message += _("WARNING: Do not install Magisk again if it is currently hidden.\n")
        message += _("Do you want PixelFlasher to download and install Magisk?\n")
        message += _("You will be given a choice of Magisk Version to install.\n\n")
        message += _("Click OK to continue with Magisk installation.\n")
        message += _("or Hit CANCEL to abort.")
        print(f"\n*** Dialog ***\n{message_en}\n______________\n")
        puml(f"note right\nDialog\n====\n{message_en}\nend note\n")
        dlg = wx.MessageDialog(None, message, title, wx.CANCEL | wx.OK | wx.ICON_EXCLAMATION)
        result = dlg.ShowModal()
        if result == wx.ID_OK:
            # ok to download and install
            print("User pressed ok.")
            puml(":User Pressed OK;\nnote right:Proceed to Magisk download and install\n")
            dlg = MagiskDownloads(self)
            result = dlg.ShowModal()
            if result != wx.ID_OK:
                # User cancelled out of Magisk Installation
                print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Cancel, out of Magisk download and install.")
                puml(":User Pressed Cancel;\n}\n")
                print("Aborting ...\n")
                dlg.Destroy()
                return -1
            dlg.Destroy()
            try:
                magisk_app_version = device.get_uncached_magisk_app_version()
                if magisk_app_version:
                    # Magisk Manager is installed
                    print(f"Found Magisk Manager version {magisk_app_version} on the phone.")
                    puml(f":Found Magisk Manager;\nnote right:version {magisk_app_version}\n", True)
                    return 0
                else:
                    print("Magisk Manager is still not detected.\nAborting ...\n")
                    puml(":Magisk Manager is still not detected;<<#red>>\nnote right:Abort\n}\n", True)
                    return -1
            except Exception:
                traceback.print_exc()
                print(f"{datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed Magisk is still not detected.")
                puml(":Magisk Manager is still not detected;<<#red>>\nnote right:Abort\n}\n", True)
                print("Aborting ...\n")
                return -1
        return -1

    #------------------
    # Start of function
    #------------------
    delete_temp_files = not self.config.keep_patch_temporary_files
    recovery = 'false'
    custom_text = ""
    tmp_path = os.path.join(get_config_path(), 'tmp')
    print("")
    print("==============================================================================")
    print(f" {datetime.now():%Y-%m-%d %H:%M:%S} PixelFlasher {VERSION}          Patching {patch_flavor} boot")
    print("==============================================================================")
    puml(f":Create {custom_text}Patch;<<#cyan>>\n", True)
    puml("partition \"**Create Patch**\" {\n")

    # get device
    device = get_phone(True)
    if not device:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: You must first select a valid device.")
        print("Aborting ...\n")
        puml(":Valid device is not selected;<<#red>>\n}\n")
        return
    else:
        print(f"Patching on hardware: {device.hardware}")

    if getattr(device, 'true_mode', None) == 'adb':
        if not ensure_device_unlocked(device, parent=self, action_name=_("Patch")):
            puml(":Aborted - Device locked (Before First Unlock);<<#red>>\n}\n")
            return -1
        # Verify /data/local/tmp is accessible before starting the patch
        if hasattr(device, '_tmp_readable'):
            device._tmp_readable = None
        if getattr(device, 'tmp_readable', None) is False:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: /data/local/tmp is not accessible, patching cannot proceed.")
            print("This often is caused by Apatch or KernelSU.\n You can read about it here with possible solutions: https://github.com/badabing2005/PixelFlasher/issues/275#issuecomment-2641278840")
            print("Aborting ...\n")
            puml(":ERROR: /data/local/tmp is not accessible;<<#red>>\n}\n")
            if hasattr(self, '_on_spin'):
                self._on_spin('stop')
            wx.MessageBox(
                _("/data/local/tmp is not accessible on device %s.\n\nPatching requires access to /data/local/tmp.\nThis is often caused by APatch or KernelSU.") % device.id,
                _("Error"),
                wx.OK | wx.ICON_ERROR,
                parent=self,
            )
            return -1

    # If patch_flavor is KernelSU* check if the device is a Pixel device and if the kernel is KMI
    kmi = ''
    anykernel = False
    if patch_flavor in ['KernelSU', 'KernelSU_LKM','KernelSU-Next', 'KernelSU_Next_LKM', 'SukiSU', 'SukiSU_LKM', 'Wild_KSU', 'Wild_KSU_LKM', 'BakaSU', 'BakaSU_LKM', 'KernelSU-Legacy']:
        if self.config.override_kmi:
            title = _("Kernel KMI Override")
            message_en = f"Kernel KMI Override: {self.config.override_kmi}\n\n"
            message_en += "You have set a custom kernel KMI override.\n"
            message_en += "Are you sure you want to proceed with this override?\n"
            message_en += "Click OK to proceed with the override.\n"
            message_en += "or Hit CANCEL to abort."
            message = _("Kernel KMI Override: %s\n\n") % self.config.override_kmi
            message += _("You have set a custom kernel KMI override.\n")
            message += _("Are you sure you want to proceed with this override?\n")
            message += _("Click OK to proceed with the override.\n")
            message += _("or Hit CANCEL to abort.")
            print(f"\n*** Dialog ***\n{message_en}\n______________\n")
            puml(f"note right\nDialog\n====\n{message_en}\nend note\n")
            dlg = wx.MessageDialog(None, message, title, wx.CANCEL | wx.OK | wx.ICON_EXCLAMATION)
            result = dlg.ShowModal()
            if result == wx.ID_OK:
                # ok to proceed with the override
                print("User pressed ok.")
                puml(":User Pressed OK;\nnote right:Proceed with Kernel KMI Override\n")
                dlg.Destroy()
            else:
                # User cancelled out of KMI Override
                print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Cancel, out of Kernel KMI Override.")
                puml(":User Pressed Cancel;\n}\n")
                print("Aborting ...\n")
                dlg.Destroy()
                return -1
            # set the kmi to the override value
            kmi = self.config.override_kmi
        else:
            kmi = device.kmi
        if not kmi:
            # See if have guessed kmi
            kmi_guessed = device.kmi_guessed
            if kmi_guessed:
                title = _("PixelFlasher guessed Kernel KMI")
                message_en = "Your device kernel KMI is unknown probably because you're using\n"
                message_en += "a custom kernel which has stripped out the Android build tag.\n\n"
                message_en += f"PixelFlasher has guessed the Kernel KMI to be: {kmi_guessed}\n\n"
                message_en += "Are you sure you want to proceed with this guessed KMI?\n"
                message_en += "Click OK to proceed with the override.\n"
                message_en += "or Hit CANCEL to abort."
                message = _("Your device kernel KMI is unknown probably because you're using\n")
                message += _("a custom kernel which has stripped out the Android build tag.\n\n")
                message += _("PixelFlasher has guessed the Kernel KMI to be: %s\n\n") % kmi_guessed
                message += _("Are you sure you want to proceed with this guessed KMI?\n")
                message += _("Click OK to proceed with the override.\n")
                message += _("or Hit CANCEL to abort.")
                print(f"\n*** Dialog ***\n{message_en}\n______________\n")
                puml(f"note right\nDialog\n====\n{message_en}\nend note\n")
                dlg = MessageBoxEx(
                    parent=None,
                    title=title,
                    message=message,
                    button_texts=[_("OK"), _("Cancel")],
                    default_button=1,
                    disable_buttons=None,
                    is_md=False,
                    size=(800, 600),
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
                    geometry_key="msg_guessed_kernel_kmi",
                )
                result = dlg.ShowModal()
                dlg.Destroy()
                if result == 1:
                    # ok to proceed with the override
                    print("User pressed ok.")
                    puml(":User Pressed OK;\nnote right:Proceed with Kernel KMI Override\n")
                    kmi = kmi_guessed
                else:
                    # User cancelled out of guessed KMI Override
                    print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Cancel, out of guessed Kernel KMI Override.")
                    puml(":User Pressed Cancel;\n}\n")
                    print("Aborting ...\n")
                    return -1
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unsupported Kernel KMI [{kmi}]")
                print("Aborting ...\n")
                puml(":Unsupported Kernel KMI [{kmi}];<<#red>>\n}\n")
                return
        anykernel = False
        pixel_devices = get_android_devices()
        if not device.is_gki and patch_flavor != 'KernelSU-Legacy':
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Incompatible Kernel KMI")
            print("Aborting ...\n")
            puml(":Incompatible Kernel KMI;<<#red>>\n}\n")
            return
        if device.hardware in pixel_devices:
            anykernel = True
        else:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: KernelSU (Next) / SukiSU / Wild_KSU / BakaSU patching in PixelFlasher is only supported on Pixel devices")

            # add a dialog to ask if the user wants to continue regardless of the device not being a Pixel device.
            # The device could be a new Pixel device that is not yet in the list of supported devices, or it could be a custom ROM that is not yet supported.
            title = _("Non-Pixel Device Detected")
            message_en =  f"Patching is only supported on Pixel devices.\n"
            message_en += f"If your device is a newer Pixel device, it may not be in the list of supported devices yet.\n\n"
            message_en += "Do you want to continue regardless?\n\n"
            message_en += "Click Yes to continue or Hit No to abort."
            message =  _("Patching is only supported on Pixel devices.\n")
            message += _("If your device is a newer Pixel device, it may not be in the list of supported devices yet.\n\n")
            message += _("Do you want to continue regardless?\n")
            message += _("Click Yes to continue or Hit No to abort.")
            print(f"\n*** Dialog ***\n{message_en}\n______________\n")
            puml(":Assume Pixel Device;<<#orange>>\n", True)
            puml(f"note right\n{message_en}\nend note\n")
            dlg = wx.MessageDialog(None, message, title, wx.YES_NO | wx.NO_DEFAULT | wx.ICON_EXCLAMATION)
            result = dlg.ShowModal()
            if result == wx.ID_YES:
                print(f"User chose to force assume Pixel Device and continued")
                puml(":User chose to force assume Pixel Device and continued;\n")
                anykernel = True
            else:
                print(f"User chose to cancel forcing assume Pixel Device and aborted")
                puml(":User chose to cancel forcing assume Pixel Device and aborted;\n")
                print("Aborting ...\n")
                return -1

    file_to_patch: str = ""
    file_sha1: str = ""

    if patch_flavor == 'Custom':
        with wx.FileDialog(self, _("boot / init_boot image to create patch from."), '', '', wildcard="Images (*.*.img)|*.img", style=wx.FD_OPEN) as fileDialog:
            puml(":Select boot image to patch;\n")
            if fileDialog.ShowModal() == wx.ID_CANCEL:
                print("User cancelled boot selection.")
                puml(":User Cancelled;<<#pink>>\n}\n")
                return
            # save the current contents in the file
            file_to_patch = fileDialog.GetPath()
            file_sha1 = sha1(file_to_patch)
            print(f"\nSelected {file_to_patch} for patching with SHA1 of {file_sha1}")
            puml(f"note right\nSelected {file_to_patch} for patching with SHA1 of {file_sha1}\nend note\n")
    else:
        # Make sure boot image is selected
        if not self.config.boot_id:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Select a boot image.")
            print("Aborting ...\n")
            puml(":Valid boot image is not selected;<<#red>>\n}\n")
            return

    # Make sure platform-tools is set
    if not self.config.platform_tools_path:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Select Android Platform Tools (ADB)")
        print("Aborting ...\n")
        puml(":Valid Android Platform Tools is not selected;<<#red>>\n}\n")
        return

    # Make sure the phone is in adb mode.
    if device.mode != 'adb':
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Device: {device.id} is not in adb mode.")
        print("Perhaps a Scan is necessary?")
        print("Aborting ...\n")
        puml(":Device is not in ADB mode;<<#red>>\n}\n")
        return

    start = time.time()
    init_boot_path = None
    config_path = get_config_path()
    factory_images = os.path.join(config_path, 'factory_images')
    boot = None
    init_boot_img = ''
    if patch_flavor == 'Custom':
        boot_path = file_to_patch
        boot_file_name = os.path.basename(boot_path)
        filename, extension = os.path.splitext(boot_file_name)
        stock_sha1 = file_sha1[:8]
        boot_img = f"{filename}_{stock_sha1}.img"
        patch_name = "magisk_patched"
        patched_img = f"{patch_name}_{file_sha1[:8]}.img"
        package_dir_full = os.path.join(factory_images, get_firmware_id() or '')
        is_odin = 0
    else:
        boot = get_boot()
        if not boot:
            print("\nPlease select a boot image!")
            return -1

        assert boot is not None
        boot_path = boot.boot_path
        if not boot_path:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Boot image path is not set.")
            return -1
        boot_directory = os.path.dirname(boot_path)
        boot_exists = False
        init_boot_exists = False
        vendor_boot_exists = False
        vendor_kernel_boot_exists = False
        disabled_buttons = []

        # check if
        if os.path.exists(os.path.join(boot_directory, 'boot.img')):
            boot_exists = True
        else:
            disabled_buttons.append(1) # "boot.img"
        stock_init_sha1 = ''
        if os.path.exists(os.path.join(boot_directory, 'init_boot.img')):
            init_boot_exists = True
            init_boot_path = os.path.join(boot_directory, 'init_boot.img')
            stock_init_sha1 = sha1(init_boot_path)[:8]
        else:
            disabled_buttons.append(2) # "init_boot.img"
        if os.path.exists(os.path.join(boot_directory, 'vendor_boot.img')):
            vendor_boot_exists = True
        else:
            disabled_buttons.append(3) # "vendor_boot.img"
        if os.path.exists(os.path.join(boot_directory, 'vendor_kernel_boot.img')):
            vendor_kernel_boot_exists = True
        else:
            disabled_buttons.append(4) # "vendor_kernel_boot.img"

        # Determine the recommendation based on the patch flavor and available images
        recommendation = None
        app_name = ''
        app_version = ''
        if patch_flavor in ['Magisk', 'Magisk_Special']:
            app_version = device.get_uncached_magisk_app_version()
            app_name = "Special Magisk" if patch_flavor == 'Magisk_Special' else "Magisk"
            if init_boot_exists:
                recommendation = 2 # "init_boot.img"
            elif boot_exists:
                recommendation = 1 # "boot.img"
            else:
                recommendation = 4 # "Custom"
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: boot.img or init_boot.img is not found in the selected boot directory.")
                puml(":boot.img or init_boot.img is not found;<<#red>>\n")
                print("You can select custom option and provide a file to be patched.\n\n")

        elif patch_flavor in ['KernelSU', 'KernelSU-Next', 'SukiSU', 'Wild_KSU', 'BakaSU', 'KernelSU-Legacy']:
            if patch_flavor == 'KernelSU-Next':
                app_name = "KernelSU-Next"
                app_version = device.get_uncached_ksu_next_app_version()
            elif patch_flavor == 'SukiSU':
                app_name = "SukiSU"
                app_version = device.get_uncached_sukisu_app_version()
            elif patch_flavor == 'Wild_KSU':
                app_name = "Wild_KSU"
                app_version = device.get_uncached_wild_ksu_app_version()
            elif patch_flavor == 'BakaSU':
                app_name = "BakaSU"
                app_version = device.get_uncached_bakasu_app_version()
            elif patch_flavor == 'KernelSU-Legacy':
                app_name = "KernelSU-Legacy"
                app_version = device.get_uncached_ksu_app_version()
            else:
                app_name = "KernelSU"
                app_version = device.get_uncached_ksu_app_version()
            if boot_exists:
                recommendation = 1 # "boot.img"
            else:
                recommendation = 4 # "Custom"
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: boot.img is not found in the selected boot directory.")
                puml(":boot.img is not found;<<#red>>\n")
                print("You can select custom option and provide a file to be patched.\n\n")

        elif patch_flavor in ['KernelSU_LKM', 'KernelSU-Next_LKM', 'SukiSU_LKM', 'Wild_KSU_LKM', 'BakaSU_LKM']:
            if patch_flavor == 'KernelSU-Next_LKM':
                app_name = "KernelSU-Next_LKM"
                app_version = device.get_uncached_ksu_next_app_version()
            elif patch_flavor == 'SukiSU_LKM':
                app_name = "SukiSU_LKM"
                app_version = device.get_uncached_sukisu_app_version()
            elif patch_flavor == 'Wild_KSU_LKM':
                app_name = "Wild_KSU_LKM"
                app_version = device.get_uncached_wild_ksu_app_version()
            elif patch_flavor == 'BakaSU_LKM':
                app_name = "BakaSU_LKM"
                app_version = device.get_uncached_bakasu_app_version()
            else:
                app_name = "KernelSU_LKM"
                app_version = device.get_uncached_ksu_app_version()
            recommendation = None
            if boot_exists:
                recommendation = 1 # "boot.img"
            if vendor_boot_exists:
                if ((patch_flavor == 'KernelSU_LKM' and (device.ksu_app_version_code and int(device.ksu_app_version_code) >= 12109)) or patch_flavor == 'KernelSU-Next_LKM' or patch_flavor == 'SukiSU_LKM' or patch_flavor == 'Wild_KSU_LKM' or patch_flavor == 'BakaSU_LKM'):
                    recommendation = 3 # "vendor_boot.img"
            if init_boot_exists:
                recommendation = 2 # "init_boot.img"
            else:
                recommendation = 4 # "Custom"
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: vendor_boot.img, init_boot.img or boot.img is not found in the selected boot directory.")
                puml(":vendor_boot.img, init_boot.img or boot.img is not found;<<#red>>\n")
                print("You can select custom option and provide a file to be patched.\n\n")
            if not recommendation:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unable to determine which image to patch for {patch_flavor}.")
                puml(":Unable to determine which image to patch;<<#red>>\n")
                print("Aborting ...\n}\n")
                return -1

        elif patch_flavor in ['APatch', 'APatch_manual']:
            app_name = "APatch"
            app_version = device.get_uncached_apatch_app_version()
            if boot_exists:
                recommendation = 1 # "boot.img"
            else:
                recommendation = 4 # "Custom"
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: boot.img is not found in the selected boot directory.")
                puml(":boot.img is not found;<<#red>>\n")
                print("You can select custom option and provide a file to be patched.\n\n")

        if recommendation == 1:
            boot_path = os.path.join(boot_directory, 'boot.img')
        elif recommendation == 2:
            boot_path = os.path.join(boot_directory, 'init_boot.img')
        elif recommendation == 3:
            boot_path = os.path.join(boot_directory, 'vendor_boot.img')

        # Determine the patch image based on the recommendation
        assert recommendation is not None
        if self.config.offer_patch_methods:
            title = _("Patching decision")
            buttons_text = [_("Use boot.img"), _("Use init_boot.img"), _("Use vendor_boot"), _("Custom"), _("Cancel")]
            buttons_text[recommendation -1] += _(" (Recommended)")

            message = _('''
**PixelFlasher** can create a patch by using different extracted images.<br/>

This is a summary of what each rooting system typically patches.<br/>

- **Magisk** patches the ramdisk in `init_boot` if it exists, otherwise it patches Ramdisk in `boot`.<br/>

- **Apatch** patches the kernel in `boot`.<br/>

- **KernelSU**, **KernelSU-Next**, **SukiSU**, **Wild_KSU** and **BakaSU** (non LKM options) patches the kernel in `boot`.<br/>

- **KernelSU LKM**, **KernelSU-Next LKM**, **SukiSU LKM**, **Wild_KSU LKM** and **BakaSU LKM** patches the ramdisk in the following priority order:
  `vendor_boot/ramdisk`, `vendor_boot/init_boot`, `init_boot/ramdisk`, `boot/ramdisk`<br/>
  _**Note:** Due to a bug in KSUN which fails to detect root, for the time being PixelFlasher_
  _will prioritize init_boot over vendor_boot until the issue is addressed in KSUN._<br/>

- **Custom** allows you to select any image to patch.<br/>

Depending on the selected rooting option,
PixelFlasher will offer available choices and recommend the best image for patching.<br/>
Unless you know what you're doing, it is recommended that you choose the default suggested selection.
''')
            app_name_padding = max(0, 31 - len(f"{app_name} Version:"))
            message += f"<pre>{app_name} Version:{' ' * app_name_padding}{app_version}\n"
            message += f"Recommended Patch image:       {buttons_text[recommendation -1]}</pre>\n"
            clean_message = message.replace("<br/>", "").replace("</pre>", "").replace("<pre>", "")
            print(f"\n*** Dialog ***\n{clean_message}\n______________\n")
            puml(":Dialog;\n", True)
            puml(f"note right\n{clean_message}\nend note\n")
            dlg = MessageBoxEx(
            parent=self,
            title=title,
            message=message,
            button_texts=buttons_text,
            default_button=recommendation,
            disable_buttons=disabled_buttons,
            is_md=True,
            size=[800,640],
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
            geometry_key="msg_patch_image_decision",
        )
            result = dlg.ShowModal()
            dlg.Destroy()
            print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed {buttons_text[result -1]}")
            puml(f":User Pressed {buttons_text[result - 1]};\n")

            if result == 1:
                # User selected boot.img
                print("Using boot.img for patching.")
                puml(":Using boot.img for patching;\n")
                boot_path = os.path.join(boot_directory, 'boot.img')
            elif result == 2:
                # User selected init_boot.img
                print("Using init_boot.img for patching.")
                puml(":Using init_boot.img for patching;\n")
                boot_path = os.path.join(boot_directory, 'init_boot.img')
            elif result == 3:
                # User selected vendor_boot.img
                print("Using vendor_boot.img for patching.")
                puml(":Using vendor_boot.img for patching;\n")
                boot_path = os.path.join(boot_directory, 'vendor_boot.img')
            elif result == 4:
                # User selected Custom
                print("User selected Custom patching.")
                puml(":User selected Custom patching;\n")
                with wx.FileDialog(self, _("boot / init_boot / vendor_boot image to create patch from."), '', '', wildcard="Images (*.*.img)|*.img", style=wx.FD_OPEN) as fileDialog:
                    puml(":Select image to patch;\n")
                    if fileDialog.ShowModal() == wx.ID_CANCEL:
                        print("User cancelled image selection.")
                        puml(":User Cancelled;<<#pink>>\n}\n")
                        return -1
                    # save the current contents in the file
                    boot_path = fileDialog.GetPath()
                    file_sha1 = sha1(boot_path)
                    print(f"\nSelected {boot_path} for patching with SHA1 of {file_sha1}")
                    puml(f"note right\nSelected {boot_path} for patching with SHA1 of {file_sha1}\nend note\n")

            elif result == 5:
                # User selected Cancel
                print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Cancel, out of patching decision dialog.")
                puml(":User Pressed Cancel;\n}\n")
                print("Aborting ...\n")
                return -1
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Invalid selection in patching decision dialog.")
                puml(":Invalid selection in patching decision dialog;<<#red>>\n}\n")
                print("Aborting ...\n")
                return -1

        stock_sha1 = sha1(boot_path)[:8]
        boot_file_name = os.path.basename(boot_path)
        filename, unused = os.path.splitext(boot_file_name)
        boot_img = f"{filename}_{stock_sha1}.img"
        init_boot_img = ''
        if init_boot_path is not None:
            init_boot_file_name = os.path.basename(init_boot_path)
            init_filename, unused = os.path.splitext(init_boot_file_name)
            init_boot_img = f"{init_filename}_{stock_init_sha1}.img"
        # if getattr(self, '_manual_root_app_name', None):
        #     _manual_name = self._manual_root_app_name.replace(' ', '_')
        #     if 'LKM' in patch_flavor and '_lkm' not in _manual_name.lower():
        #         _manual_name = _manual_name + '_LKM'
        #     patch_name = f"{_manual_name.lower()}_patched"
        # else:
        #     patch_name = f"{patch_flavor.lower()}_patched"
        patch_name = f"{patch_flavor.lower()}_patched"
        patched_img = f"{patch_name}_{(boot.boot_hash or '')[:8]}.img"
        package_dir_full = os.path.join(factory_images, boot.package_sig or '')
        is_odin = boot.is_odin
    boot_images = os.path.join(config_path, get_boot_images_dir())
    tmp_dir_full = os.path.join(config_path, 'tmp')

    # delete all files in tmp folder to make sure we're dealing with new files only.
    delete_all(tmp_dir_full)

    # check if boot_file_name got extracted (if not probably the zip does not have it)
    if not os.path.exists(boot_path):
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: You have selected the Patch option, however boot file is not found.")
        puml(":Cannot patch an already patched file;<<#red>>\n")
        print("Aborting ...\n}\n")
        return

    if patch_flavor != 'Custom':
        assert boot is not None
        # Extract phone model from boot.package_sig and warn the user if it is not from the current phone model
        package_sig = (boot.package_sig or '').split("-")
        try:
            firmware_model = package_sig[0]
        except Exception as e:
            traceback.print_exc()
            firmware_model = None
        if not (len(device.hardware) >= 3 and device.hardware in firmware_model):
            title = _("Boot Model Mismatch")
            message_en =  f"WARNING: Your phone model is: {device.hardware}\n\n"
            message_en += f"The selected {boot_file_name} is from: {boot.package_sig}\n\n"
            message_en += f"Please make sure the {boot_file_name} file you are trying to patch,\n"
            message_en += f"is for the selected device: {device.id}\n\n"
            message_en += "Click OK to accept and continue.\n"
            message_en += "or Hit CANCEL to abort."
            message =  _("WARNING: Your phone model is: %s\n\n") % device.hardware
            message += _("The selected %s is from: %s\n\n") % (boot_file_name, boot.package_sig)
            message += _("Please make sure the %s file you are trying to patch,\n") % boot_file_name
            message += _("is for the selected device: %s\n\n") % device.id
            message += _("Click OK to accept and continue.\n")
            message += _("or Hit CANCEL to abort.")
            print(f"\n*** Dialog ***\n{message_en}\n______________\n")
            puml(":WARNING;<<#orange>>\n", True)
            puml(f"note right\n{message_en}\nend note\n")
            dlg = wx.MessageDialog(None, message, title, wx.CANCEL | wx.OK | wx.ICON_EXCLAMATION)
            result = dlg.ShowModal()
            if result == wx.ID_OK:
                print("User pressed ok.")
                puml(":User Pressed OK to continue;\n")
            else:
                print("User pressed cancel.")
                puml(":User Pressed Cancel to abort;<<#pink>>\n}\n")
                print("Aborting ...\n")
                return

    # delete existing boot_img from phone
    file = f"{self.config.phone_path}/{boot_img}"
    print(f"\nDeleting {file} from the phone ...")
    res = device.delete(f"{self.config.phone_path}/{boot_img}")
    if res != 0:
        print("Aborting ...\n")
        puml(":Failed to delete old boot image from the phone;<<#red>>\n}\n")
        return

    # check if delete worked.
    print(f"\nMaking sure {file} is not on the phone ...")
    res, unused = device.check_file(f"{self.config.phone_path}/{boot_img}")
    if res != 0:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to delete old boot image from the phone\nAborting ...\n")
        puml(":Failed to delete old boot image from the phone;<<#red>>\n}\n")
        return

    # delete existing {patch_name} from phone
    file = f"{self.config.phone_path}/{patch_name}*.img"
    print(f"\nDeleting {patch_name} from the phone ...")
    res = device.delete(f"{self.config.phone_path}/{patch_name}*.img")
    if res != 0:
        puml(f":Failed to delete old {patch_name}.img;<<#red>>\n")
        print("Aborting ...\n}\n")
        return

    # check if delete worked.
    print(f"\nMaking sure {file} is not on the phone ...")
    res, unused = device.check_file(f"{self.config.phone_path}/{patch_name}*.img")
    if res != 0:
        puml(f":Failed to delete old {patch_name}.img;<<#red>>\n")
        print("Aborting ...\n}\n")
        return

    # Transfer boot image to the phone
    print(f"\nTransferring {boot_img} to the phone ...")
    res = device.push_file(f"{boot_path}", f"{self.config.phone_path}/{boot_img}")
    if res != 0:
        puml(":Failed to transfer the boot file to the phone;<<#red>>\n")
        print("Aborting ...\n}\n")
        return
    if patch_flavor == 'APatch' and init_boot_path is not None:
        # transfer init_boot.img to the phone as the RAMDISK is in the init_boot.img and is needed for patching
        res = device.push_file(f"{init_boot_path}", f"{self.config.phone_path}/{init_boot_img}")
        if res != 0:
            puml(":Failed to transfer the init_boot file to the phone;<<#red>>\n")
            print("Aborting ...\n}\n")
            return
        # check if transfer worked.
        res, unused = device.check_file(f"{self.config.phone_path}/{init_boot_img}")
        if res != 1:
            print("Aborting ...\n")
            puml(":Failed to transfer the init_boot file to the phone;<<#red>>\n}\n")
            return

    # check if transfer worked.
    print(f"\nMaking sure {boot_img} is on the phone ...")
    res, unused = device.check_file(f"{self.config.phone_path}/{boot_img}")
    if res != 1:
        print("Aborting ...\n")
        puml(":Failed to transfer the boot file to the phone;<<#red>>\n}\n")
        return

    is_rooted = device.rooted
    kernel_su_gz_file = None
    m_app_version = 0
    chosen_kernel = ''
    kernelsu_version = None
    kernel_patch_version = None
    special_patch_channel = None
    special_patch_apk = None
    special_patch_apk_path = None
    post_patch_special_install = None

    # KernelSU
    if patch_flavor in ['KernelSU', 'KernelSU-Next', 'SukiSU', 'Wild_KSU', 'BakaSU', 'KernelSU-Legacy']:
        assert kmi is not None
        magiskboot_created = False
        if is_rooted:
            res, unused = device.check_file("/data/adb/magisk/magiskboot", True)
            if res == 1:
                res = device.su_cp_on_device('/data/adb/magisk/magiskboot', '/data/local/tmp/magiskboot')
                if res == 0:
                    magiskboot_created = True
                theCmd = f"\"{get_adb()}\" -s {device.id} shell \"su -c \'chown shell:shell /data/local/tmp/magiskboot\'\""
                res = run_shell(theCmd)

        if not magiskboot_created:
            # Find latest Magisk to download
            apk = get_rooting_app_details('Magisk Stable')
            if apk is None:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not find Magisk Stable version.")
                puml(":Could not find Magisk Stable version;<<#red>>\n")
                print("Aborting ...\n}\n")
                return
            filename = f"magisk_{apk.version}_{apk.versionCode}.apk"
            download_file(apk.link, filename)
            magisk_apk = os.path.join(tmp_path, filename)

            # extract magiskboot
            extract_magiskboot(magisk_apk, device.architecture, tmp_path)

            # transfer magiskboot to the phone
            res = device.push_file(os.path.join(tmp_path, 'magiskboot'), '/data/local/tmp/magiskboot', False)
            if res != 0:
                print("Aborting ...\n")
                puml(":Failed to transfer magiskboot to the phone;<<#red>>\n")
                return


        kmi_parts = kmi.split('-')
        look_for_kernelsu = '-'.join(kmi_parts[::-1])
        kernel_su_gz_file = None
        kernelsu_version = None

        # default_button=1 is KernelSU
        # default_button=2 is KernelSU-Next
        # default_button=3 is Wild_KSU
        # default_button=4 is ShirkNeko SukiSU
        # default_button=5 is MiRinFork SukiSU
        # default_button=6 is Manual
        # radio_initial_value=0 is Release builds
        # radio_initial_value=1 is Pre-Release builds
        # radio_initial_value=2 is Release and Pre-Release builds
        #
        # Show the KernelSU flavor selection dialog
        if patch_flavor == 'KernelSU':
            method = 80
            res = kernel_flavors(self, default_button=1, radio_initial_value=0, kernel_recommendation="KernelSU", checkbox_initial_values=[False, False])
        elif patch_flavor == 'KernelSU-Next':
            method = 82
            res = kernel_flavors(self, default_button=2, radio_initial_value=0, kernel_recommendation="KernelSU-Next", checkbox_initial_values=[False, False])
        elif patch_flavor == 'SukiSU':
            method = 84
            res = kernel_flavors(self, default_button=5, radio_initial_value=1, kernel_recommendation="MiRinFork", checkbox_initial_values=[False, False])
        elif patch_flavor == 'Wild_KSU':
            method = 86
            res = kernel_flavors(self, default_button=3, radio_initial_value=2, kernel_recommendation="WildKernels", checkbox_initial_values=[False, True])
        elif patch_flavor == 'BakaSU':
            method = 92
            res = kernel_flavors(self, default_button=3, radio_initial_value=2, kernel_recommendation="WildKernels", checkbox_initial_values=[False, True])
        elif patch_flavor == 'KernelSU-Legacy':
            method = 88
            res = kernel_flavors(self, default_button=1, radio_initial_value=0, kernel_recommendation="KernelSU", checkbox_initial_values=[False, False])
        else:
            print(f"⚠️ Unsupported kernel patch flavor: {patch_flavor}, Aborting ...")
            return -1

        # Check if the user canceled
        if res['button'] == 7:  # Cancel button
            print("ℹ️ User cancelled the operation\n Aborting ...\n")
            return -1

        # Check the radio button selection
        include_prerelease = False
        latest_any = False
        all_releases = False
        if res['radio_selection'] == 0:     # Release builds only
            include_prerelease = False
            latest_any = False
            all_releases = False
        elif res['radio_selection'] == 1:   # Pre-Release builds only
            include_prerelease = True
            latest_any = False
            all_releases = False
        elif res['radio_selection'] == 2:  # Release and Pre-Release builds
            include_prerelease = True
            latest_any = True
            all_releases = False
        elif res['radio_selection'] == 3:  # All releases (including older ones)
            include_prerelease = True
            latest_any = True
            all_releases = True

        # Check if version_choice checkbox is selected
        version_choice = res['checkbox_values'][0]

        # Check if get_all checkbox is selected
        get_all = res['checkbox_values'][1]

        # Get checkbox values from the result
        checkbox_values = res.get('checkbox_values', [])
        print(f"Checkbox values received: {checkbox_values}")

        # Check what the user selected
        user = ''
        repo = ''
        custom_kernel = None
        chosen_kernel = ''
        if res['button'] == 1:
            # KernelSU
            user='tiann'
            repo='KernelSU'
            custom_kernel=None
            chosen_kernel='KernelSU'
        elif res['button'] == 2:
            # KernelSU-Next
            user='KernelSU-Next'
            repo='KernelSU-Next'
            custom_kernel=None
            chosen_kernel='KernelSU-Next'
        elif res['button'] == 3:
            # WildKernels
            user='WildKernels'
            repo='GKI_KernelSU_SUSFS'
            custom_kernel='WildKernels'
            chosen_kernel='WildKernels'
        elif res['button'] == 4:
            # ShirkNeko
            user='ShirkNeko'
            repo='GKI_KernelSU_SUSFS'
            custom_kernel='ShirkNeko'
            chosen_kernel='ShirkNeko'
        elif res['button'] == 5:
            # MiRinFork
            user='MiRinFork'
            repo='GKI_SukiSU_SUSFS'
            custom_kernel='MiRinFork'
            chosen_kernel='MiRinFork'
        elif res['button'] == 6:
            # Manual
            # show a file dialog to select the kernel file
            chosen_kernel='Manual'
            with wx.FileDialog(self, _("Select the kernel image to use."), '', '', wildcard="Kernel image (*.gz;*.zip)|*.gz;*.zip", style=wx.FD_OPEN) as fileDialog:
                puml(":Select kernel image to use;\n")
                if fileDialog.ShowModal() == wx.ID_CANCEL:
                    print("User cancelled kernel image selection.")
                    puml(":User Cancelled;<<#pink>>\n}\n")
                    return
                # save the current contents in the file
                kernel_su_gz_file = fileDialog.GetPath()
                print(f"\nSelected {kernel_su_gz_file} for KernelSU generic kernel image.")
                puml(f"note right\nSelected {kernel_su_gz_file} for KernelSU generic kernel image.\nend note\n")
        else:
            print("⚠️ Invalid selection, Aborting ...")
            return -1

        if res['button'] != 6:
            assert anykernel is not None
            # download the selected KernelSU generic kernel image
            kernel_su_gz_file = download_ksu_latest_release_asset(
                                    user=user,
                                    repo=repo,
                                    asset_name=look_for_kernelsu,
                                    anykernel=anykernel,
                                    custom_kernel=custom_kernel,
                                    include_prerelease = include_prerelease,
                                    latest_any=latest_any,
                                    version_choice=version_choice,
                                    get_all=get_all,
                                    all_releases=all_releases
                                )
            if kernel_su_gz_file:
                kernelsu_version = get_gh_latest_release_version(user, repo)

        if not kernel_su_gz_file:
            print("ERROR: Could not find matching generic kernel image\nAborting ...\n")
            return
        if isinstance(kernel_su_gz_file, list):
            print("ERROR: Could not find matching generic kernel image\nAborting ...\n")
            return

        # extract the kernelsu image
        if anykernel:
            kernelsu_image = os.path.join(tmp_path, kernel_su_gz_file)
            debug(f"Unzipping Image: {kernelsu_image} into {tmp_path} ...")
            extract_from_zip(kernelsu_image, 'Image', tmp_path, True)
            # check if Image exists
            if not os.path.exists(os.path.join(tmp_path, 'Image')):
                print(f"Image file not found in the {kernelsu_image}, checking for Image.lz4 ...")
                extract_from_zip(kernelsu_image, 'Image.lz4', tmp_path)
                # check if Image exists
                if not os.path.exists(os.path.join(tmp_path, 'Image.lz4')):
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not extract Image or Image.lz4 from: {kernelsu_image}.")
                    puml(":Could not extract Image from: {kernelsu_image};<<#red>>\n")
                    print("Aborting ...\n}\n")
                    return
                else:
                    print(f"Extracted Image.lz4 from: {kernelsu_image} version {kernelsu_version} into {tmp_path}")
                    # transfer Image to the phone
                    res = device.push_file(os.path.join(tmp_path, 'Image.lz4'), '/data/local/tmp/Image', False)
                    if res != 0:
                        print("Aborting ...\n")
                        puml(":Failed to transfer Image to the phone;<<#red>>\n")
                        return
            else:
                print(f"Extracted Image from: {kernelsu_image} version {kernelsu_version} into {tmp_path}")
                # transfer Image to the phone
                res = device.push_file(os.path.join(tmp_path, 'Image'), '/data/local/tmp/Image', False)
                if res != 0:
                    print("Aborting ...\n")
                    puml(":Failed to transfer Image to the phone;<<#red>>\n")
                    return

    # KernelSU_LKM
    elif patch_flavor == 'KernelSU_LKM':
        method = 81

    # KernelSU_Next_LKM
    elif patch_flavor == 'KernelSU-Next_LKM':
        method = 83

    # SukiSU_LKM
    elif patch_flavor == 'SukiSU_LKM':
        method = 85

    # Wild_KSU_LKM
    elif patch_flavor == 'Wild_KSU_LKM':
        method = 87

    # BakaSU_LKM
    elif patch_flavor == 'BakaSU_LKM':
        method = 93

    # APatch
    elif patch_flavor == 'APatch':
        method = 90
        # check if APatch app is installed
        print("Checking to see if APatch app is installed ...")
        puml(":Checking APatch App;\n")
        success, apatch_app_path, error_msg, with_version, with_version_code = ensure_root_app_installed('APatch')
        if not success:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: {error_msg}")
            puml(f":{error_msg};<<#red>>\n")
            print("Aborting ...\n}\n")
            return

    # APatch Alternate
    elif patch_flavor == 'APatch_manual':
        method = 91
        # check if APatch app is installed
        print("Checking to see if APatch app is installed ...")
        puml(":Checking APatch App;\n")
        success, apatch_app_path, error_msg, with_version, with_version_code = ensure_root_app_installed('APatch')
        if not success:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: {error_msg}")
            puml(f":{error_msg};<<#red>>\n")
            print("Aborting ...\n}\n")
            return
        compatible = True
        # Check for CONFIG_KALLSYMS=y in the kernel config
        if device.config_kallsyms != 'CONFIG_KALLSYMS=y':
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: APatch requires CONFIG_KALLSYMS=y in the kernel config.")
            puml(":APatch requires CONFIG_KALLSYMS=y in the kernel config;<<#red>>\n")
            compatible = False
        # Make sure kernel version is supported by APatch 3.18 - 6.1
        try:
            kernel_version = float(device.get_prop('ro.kernel.version'))
            if kernel_version < 3.18 or kernel_version > 6.1:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: APatch only supports kernel versions 3.18 - 6.1")
                puml(":APatch only supports kernel versions 3.18 - 6.1;<<#red>>\n")
                compatible = False
        except Exception as e:
            print(f"Error processing kernel version: {e}")
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: APatch only supports kernel versions 3.18 - 6.1")
            puml(":APatch only supports kernel versions 3.18 - 6.1;<<#red>>\n")
            compatible = False

        if not compatible:
            # add a dialog to ask if the user wants to continue regardless of the kernel version or the CONFIG_KALLSYMS=y
            title = _("APatch Manual Patching")
            message_en =  f"APatch Manual Patching requires CONFIG_KALLSYMS=y in the kernel config.\n"
            message_en += f"APatch Manual Patching only supports kernel versions 3.18 - 6.1\n\n"
            message_en += "Do you want to continue regardless of not meeting the pre-requisites?\n\n"
            message_en += "Click Yes to continue with APatch Manual Patching\n"
            message_en += "or Hit No to abort."
            message =  _("APatch Manual Patching requires CONFIG_KALLSYMS=y in the kernel config.\n")
            message += _("APatch Manual Patching only supports kernel versions 3.18 - 6.1\n\n")
            message += _("Do you want to continue regardless of not meeting the pre-requisites?\n\n")
            message += _("Click Yes to continue with APatch Manual Patching\n")
            message += _("or Hit No to abort.")
            print(f"\n*** Dialog ***\n{message_en}\n______________\n")
            puml(":APatch Manual Patching;<<#orange>>\n", True)
            puml(f"note right\n{message_en}\nend note\n")
            dlg = wx.MessageDialog(None, message, title, wx.YES_NO | wx.NO_DEFAULT | wx.ICON_EXCLAMATION)
            result = dlg.ShowModal()
            if result == wx.ID_YES:
                print(f"User chose to ignore missing requirements and continued with APatch Manual Patching")
                puml(":User chose to ignore missing requirements and continued with APatch Manual Patching;\n")
            else:
                print(f"User chose to cancel APatch Manual Patching")
                puml(":User chose to cancel APatch Manual Patching;\n")
                print("Aborting ...\n")
                return -1

        success, apatch_app_path, error_msg, with_version, with_version_code = ensure_root_app_installed('APatch')
        if not success:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: {error_msg}")
            puml(f":{error_msg};<<#red>>\n")
            print("Aborting ...\n}\n")
            return
        magiskboot_created = False
        if is_rooted:
            res, unused = device.check_file("/data/adb/magisk/magiskboot", True)
            if res == 1:
                res = device.su_cp_on_device('/data/adb/magisk/magiskboot', '/data/local/tmp/magiskboot')
                if res == 0:
                    magiskboot_created = True
                theCmd = f"\"{get_adb()}\" -s {device.id} shell \"su -c \'chown shell:shell /data/local/tmp/magiskboot\'\""
                res = run_shell(theCmd)

        if not magiskboot_created:
            # Find latest Magisk to download
            apk = get_rooting_app_details('Magisk Stable')
            if apk is None:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not find Magisk Stable version.")
                puml(":Could not find Magisk Stable version;<<#red>>\n")
                print("Aborting ...\n}\n")
                return
            filename = f"magisk_{apk.version}_{apk.versionCode}.apk"
            download_file(apk.link, filename)
            magisk_apk = os.path.join(tmp_path, filename)

            # extract magiskboot
            extract_magiskboot(magisk_apk, device.architecture, tmp_path)

            # transfer magiskboot to the phone
            res = device.push_file(os.path.join(tmp_path, 'magiskboot'), '/data/local/tmp/magiskboot', False)
            if res != 0:
                print("Aborting ...\n")
                puml(":Failed to transfer magiskboot to the phone;<<#red>>\n")
                return

        kernel_patch_version_prerelease = get_gh_latest_release_version('bmax121', 'KernelPatch', True)
        kernel_patch_version_release = get_gh_latest_release_version('bmax121', 'KernelPatch', False)
        # Pop up a dialog to ask the user if they want to download the latest kptools-android and kpimg-android that includes pre-release versions
        title = _("Download Latest KernelPatch Tools")
        message_en =  f"Latest KernelPatch Tools Pre-release Version: {kernel_patch_version_prerelease}\n"
        message_en +=  f"Latest KernelPatch Tools Release Version: {kernel_patch_version_release}\n\n"
        message_en += "Do you want to download the latest kptools-android and kpimg-android that includes pre-release versions?\n\n"
        message_en += f"Click Yes to download the latest pre-release versions: {kernel_patch_version_prerelease}\n"
        message_en += f"Click No to download the latest Release versions: {kernel_patch_version_release}\n"
        message_en += "or Hit CANCEL to abort."
        message =  _("Latest KernelPatch Tools Pre-release Version: %s\n") % kernel_patch_version_prerelease
        message += _("Latest KernelPatch Tools Release Version: %s\n\n") % kernel_patch_version_release
        message += _("Do you want to download the latest kptools-android and kpimg-android that includes pre-release versions?\n\n")
        message += _("Click Yes to download the latest pre-release versions: %s\n") % kernel_patch_version_prerelease
        message += _("Click No to download the latest Release versions: %s\n") % kernel_patch_version_release
        message += _("or Hit CANCEL to abort.")
        print(f"\n*** Dialog ***\n{message_en}\n______________\n")
        puml(":Download Latest KernelPatch Tools;<<#orange>>\n", True)
        puml(f"note right\n{message_en}\nend note\n")
        dlg = wx.MessageDialog(None, message, title, wx.YES_NO | wx.CANCEL | wx.ICON_EXCLAMATION)
        result = dlg.ShowModal()
        if result == wx.ID_YES:
            # include_prerelease = True
            print(f"User chose to download pre-release version: {kernel_patch_version_prerelease}")
            puml(":User chose to download pre-release version;\n")
            kernel_patch_version = kernel_patch_version_prerelease
            kptools_android_file = download_gh_pre_release_asset_regex(user='bmax121', repo='KernelPatch', asset_name_pattern='kptools-android')
            kpimg_android_file = download_gh_pre_release_asset_regex(user='bmax121', repo='KernelPatch', asset_name_pattern='kpimg-android')
        elif result == wx.ID_NO:
            # include_prerelease = False
            print(f"User chose to download release version: {kernel_patch_version_release}")
            puml(":User chose to download release version;\n")
            kernel_patch_version = kernel_patch_version_release
            kptools_android_file = download_gh_latest_release_asset_regex(user='bmax121', repo='KernelPatch', asset_name_pattern='kptools-android')
            kpimg_android_file = download_gh_latest_release_asset_regex(user='bmax121', repo='KernelPatch', asset_name_pattern='kpimg-android')
        else:
            print(f"User pressed Cancel")
            puml(":User Pressed Cancel;\n")
            print("Aborting ...\n")
            return -1

        if not kptools_android_file:
            print("ERROR: Could not find matching kptools-android file\nAborting ...\n")
            return

        if not kpimg_android_file:
            print("ERROR: Could not find matching kpimg-android file\nAborting ...\n")
            return

        # transfer kptools-android to the phone
        res = device.push_file(os.path.join(tmp_path, 'kptools-android'), '/data/local/tmp/kptools-android', False)
        if res != 0:
            print("Aborting ...\n")
            puml(":Failed to transfer kptools-android to the phone;<<#red>>\n")
            return

        # transfer kpimg-android to the phone
        res = device.push_file(os.path.join(tmp_path, 'kpimg-android'), '/data/local/tmp/kpimg-android', False)
        if res != 0:
            print("Aborting ...\n")
            puml(":Failed to transfer kpimg-android to the phone;<<#red>>\n")
            return

    # Special Magisk
    elif patch_flavor == 'Magisk_Special':
        special_patch_channel = None
        special_patch_apk = None
        special_patch_apk_path = None
        post_patch_special_install = None
        method = 61
        print("\nChecking to see if Special Magisk app is installed ...")
        puml(":Checking Special Magisk Manager;\n")
        magisk_app_version = device.get_uncached_magisk_app_version()
        if is_special_magisk_version(magisk_app_version) and device.magisk_path:
            print(f"Found Special Magisk ({magisk_app_version}) already installed on the phone.")
            puml(f":Found Special Magisk;\nnote right:version {magisk_app_version}\n", True)
        elif magisk_app_version and device.magisk_path:
            # A regular (non-special) Magisk app is already installed
            regular_ver = magisk_app_version
            existing_pkg = get_rooting_app_package('magisk') or 'com.topjohnwu.magisk'

            def _special_ver_label(channel_name: str) -> str:
                parts = channel_name.split()
                return parts[-1] if parts else channel_name

            def _make_conflict_buttons(special_ver: str) -> list[str]:
                return [
                    _("Keep Regular Magisk App (%s) and create patch with Special Magisk (%s)") % (regular_ver, special_ver),
                    _("Create patch with Special Magisk (%s), then uninstall Regular Magisk (%s) and install Special Magisk (%s)") % (special_ver, regular_ver, special_ver),
                    _("Cancel"),
                ]

            def _on_conflict_radio_change(dialog, idx):
                if 0 <= idx < len(MAGISK_SPECIAL_CHANNELS):
                    labels = _make_conflict_buttons(_special_ver_label(MAGISK_SPECIAL_CHANNELS[idx]))
                    for btn_idx in range(min(2, len(dialog.buttons))):
                        dialog.buttons[btn_idx].SetLabel(labels[btn_idx])
                    dialog.Layout()

            initial_special_ver = _special_ver_label(MAGISK_SPECIAL_CHANNELS[0])
            conflict_buttons = _make_conflict_buttons(initial_special_ver)
            conflict_title = _("Regular Magisk App Already Installed")
            conflict_message = _(
                "**A regular Magisk app (`%s`, package `%s`) is already installed on the device.**<br/>\n\n"
                "Special Magisk uses the same package name (`com.topjohnwu.magisk`) signed with a different key, "
                "and `magiskd` enforces a strict APK signature check. If the regular Magisk daemon is currently running, "
                "installing Special Magisk over/after uninstalling regular Magisk may be automatically removed by `magiskd` until you boot into the Special Magisk patched image.<br/>\n\n"
                "Select the Special Magisk version below and choose how you want to proceed:<br/>\n"
                "1. **Keep Regular Magisk App**: Creates the patch by extracting assets directly from the Special Magisk APK without modifying the installed regular Magisk app.<br/>\n"
                "2. **Create Patch, then Replace Magisk App**: First creates the patch by extracting assets directly from the Special Magisk APK, then uninstalls the regular Magisk app and installs the Special Magisk app. "
                "If the running Magisk daemon uninstalls Special Magisk, re-install it after booting into the Special Magisk patched setup."
            ) % (regular_ver, existing_pkg)
            clean_conflict_message = conflict_message.replace("<br/>", "")
            print(f"\n*** Dialog ***\n{clean_conflict_message}\n______________\n")
            puml(f"note right\nDialog\n====\n{clean_conflict_message}\nend note\n")
            dlg = MessageBoxEx(
                parent=self,
                title=conflict_title,
                message=conflict_message,
                button_texts=conflict_buttons,
                default_button=1,
                disable_buttons=None,
                is_md=True,
                size=[820, 480],
                checkbox_labels=None,
                checkbox_initial_values=None,
                disable_checkboxes=None,
                vertical_checkboxes=False,
                checkbox_labels2=None,
                checkbox_initial_values2=None,
                disable_checkboxes2=None,
                radio_labels=list(MAGISK_SPECIAL_CHANNELS),
                radio_initial_value=0,
                disable_radios=None,
                vertical_radios=True,
                on_radio_change=_on_conflict_radio_change,
                geometry_key="msg_magisk_special_conflict",
            )
            conflict_result = dlg.ShowModal()
            conflict_values = get_all_dialog_values(dlg)
            dlg.Destroy()
            if conflict_result not in (1, 2):
                print("⚠️ User cancelled Special Magisk patching.")
                puml(":User Cancelled;<<#pink>>\n}\n")
                print("Aborting ...\n")
                return -1
            selected_idx = conflict_values.get('radio')
            if selected_idx is None or selected_idx < 0 or selected_idx >= len(MAGISK_SPECIAL_CHANNELS):
                selected_idx = 0
            selected_channel = MAGISK_SPECIAL_CHANNELS[selected_idx]
            print(f"\nSelected {selected_channel} (option {conflict_result}).")
            puml(f":Selected {selected_channel};\n")

            special_apk = get_rooting_app_details(selected_channel)
            if special_apk is None or not special_apk.link:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not resolve download details for {selected_channel}.")
                puml(f":Failed to resolve {selected_channel};<<#red>>\n}}\n")
                print("Aborting ...\n")
                return -1
            app_slug = selected_channel.replace(' ', '_')
            special_filename = f"{app_slug}_{special_apk.version}_{special_apk.versionCode}.apk"
            special_apk_path = os.path.join(tmp_path, special_filename)
            if not os.path.exists(special_apk_path) or not zipfile.is_zipfile(special_apk_path):
                print(f"Downloading {selected_channel} version: {special_apk.version} versionCode: {special_apk.versionCode} ...")
                downloaded = download_file(special_apk.link, special_filename)
                if not downloaded or downloaded == 'ERROR' or not os.path.exists(special_apk_path) or not zipfile.is_zipfile(special_apk_path):
                    if os.path.exists(special_apk_path) and not zipfile.is_zipfile(special_apk_path):
                        with contextlib.suppress(OSError):
                            os.remove(special_apk_path)
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not download valid APK for {selected_channel} from {special_apk.link}")
                    puml(f":Failed to download {selected_channel} APK;<<#red>>\n}}\n")
                    print("Aborting ...\n")
                    return -1

            special_patch_channel = selected_channel
            special_patch_apk = special_apk
            special_patch_apk_path = special_apk_path
            method = 62

            if conflict_result == 2:
                package_name = get_apk_package_name(special_apk_path)
                if not package_name:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not determine package name from {special_apk_path}")
                    puml(":Failed to determine Special Magisk package name;<<#red>>\n}\n")
                    print("Aborting ...\n")
                    return -1
                post_patch_special_install = {
                    'channel': selected_channel,
                    'apk_path': special_apk_path,
                    'package_name': package_name,
                    'uninstall_pkg': existing_pkg,
                    'regular_ver': regular_ver,
                    'warn_daemon': True,
                }
        else:
            special_title = _("Select Special Magisk to Install")
            special_message = _(
                "**Special Magisk is not installed on the device.**<br/>\n\n"
                "Special Magisk builds disable loading modules while keeping root, "
                "helping recover from bootloops caused by bad or incompatible modules.<br/>\n"
                "Select the Special Magisk version to create a patch with (extracting assets directly from the APK) and then install on the device."
            )
            special_buttons = [_("Create Patch and Install"), _("Cancel")]
            clean_special_message = special_message.replace("<br/>", "")
            print(f"\n*** Dialog ***\n{clean_special_message}\n______________\n")
            puml(f"note right\nDialog\n====\n{clean_special_message}\nend note\n")
            dlg = MessageBoxEx(
                parent=self,
                title=special_title,
                message=special_message,
                button_texts=special_buttons,
                default_button=1,
                disable_buttons=None,
                is_md=True,
                size=[680, 400],
                checkbox_labels=None,
                checkbox_initial_values=None,
                disable_checkboxes=None,
                vertical_checkboxes=False,
                checkbox_labels2=None,
                checkbox_initial_values2=None,
                disable_checkboxes2=None,
                radio_labels=list(MAGISK_SPECIAL_CHANNELS),
                radio_initial_value=0,
                disable_radios=None,
                vertical_radios=True,
                geometry_key="msg_install_magisk_special",
            )
            special_result = dlg.ShowModal()
            special_values = get_all_dialog_values(dlg)
            dlg.Destroy()
            if special_result != 1:
                print("⚠️ User cancelled Special Magisk installation.")
                puml(":User Cancelled;<<#pink>>\n}\n")
                print("Aborting ...\n")
                return -1
            selected_idx = special_values.get('radio')
            if selected_idx is None or selected_idx < 0 or selected_idx >= len(MAGISK_SPECIAL_CHANNELS):
                selected_idx = 0
            selected_channel = MAGISK_SPECIAL_CHANNELS[selected_idx]
            print(f"\nSelected {selected_channel} to patch and install.")
            puml(f":Selected {selected_channel};\n")
            special_apk = get_rooting_app_details(selected_channel)
            if special_apk is None or not special_apk.link:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not resolve download details for {selected_channel}.")
                puml(f":Failed to resolve {selected_channel};<<#red>>\n}}\n")
                print("Aborting ...\n")
                return -1
            app_slug = selected_channel.replace(' ', '_')
            special_filename = f"{app_slug}_{special_apk.version}_{special_apk.versionCode}.apk"
            special_apk_path = os.path.join(tmp_path, special_filename)
            if not os.path.exists(special_apk_path) or not zipfile.is_zipfile(special_apk_path):
                print(f"Downloading {selected_channel} version: {special_apk.version} versionCode: {special_apk.versionCode} ...")
                downloaded = download_file(special_apk.link, special_filename)
                if not downloaded or downloaded == 'ERROR' or not os.path.exists(special_apk_path) or not zipfile.is_zipfile(special_apk_path):
                    if os.path.exists(special_apk_path) and not zipfile.is_zipfile(special_apk_path):
                        with contextlib.suppress(OSError):
                            os.remove(special_apk_path)
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not download valid APK for {selected_channel} from {special_apk.link}")
                    puml(f":Failed to download {selected_channel} APK;<<#red>>\n}}\n")
                    print("Aborting ...\n")
                    return -1
            package_name = get_apk_package_name(special_apk_path)
            if not package_name:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not determine package name from {special_apk_path}")
                puml(":Failed to determine Special Magisk package name;<<#red>>\n}\n")
                print("Aborting ...\n")
                return -1
            special_patch_channel = selected_channel
            special_patch_apk = special_apk
            special_patch_apk_path = special_apk_path
            method = 62
            post_patch_special_install = {
                'channel': selected_channel,
                'apk_path': special_apk_path,
                'package_name': package_name,
                'uninstall_pkg': None,
                'regular_ver': '',
                'warn_daemon': bool(is_rooted or device.magisk_version),
            }

    # Magisk
    else:
        #------------------------------------
        # Check to see if Magisk is installed
        #------------------------------------
        print("\nLooking for Magisk Manager app ...")
        puml(":Checking Magisk Manager;\n")
        magisk_app_version = device.get_uncached_magisk_app_version()
        magisk_version = device.magisk_version

        # -------------------------------
        # Patching decision
        # -------------------------------
        m_version = 0
        m_app_version = 0
        with contextlib.suppress(Exception):
            m_version = int(magisk_version.split(':')[1])
        with contextlib.suppress(Exception):
            m_app_version = int(magisk_app_version.split(':')[1])
        print(f"  Magisk Manager Version: {m_app_version}")
        print(f"  Magisk Version:         {m_version}")
        puml(f"note right\nMagisk Manager Version: {m_app_version}\nMagisk Version:         {m_version}\nend note\n")

        # if selected firmware is Pixel and December 2025 or newer, and Magisk version is less than 30.6, warn the user
        assert boot is not None
        if boot.spl:
            spl_date = datetime.strptime(boot.spl, '%Y-%m-%d')
            dec_2025 = datetime.strptime('2025-12-01', '%Y-%m-%d')
            mm_version = 0
            try:
                device_type = get_android_devices()[device.hardware]
                mm_version = max(m_app_version, m_version)
            except Exception as e:
                device_type = None
            if device_type and spl_date >= dec_2025 and mm_version < 30600:
                self.toast(_("WARNING! Incompatible Magisk"), _("⚠️ Magisk versions older than 30.6 may not work correctly on this firmware.."))
                print(f"\n⚠️ {datetime.now():%Y-%m-%d %H:%M:%S} WARNING: Your device firmware date is {boot.spl}, which is December 2025 or newer.")
                print("Magisk versions older than 30.6 may not work correctly on this firmware.\n")
                puml(":WARNING: Magisk versions older than 30.6 may not work correctly on December 2025 or newer firmware;<<#orange>>\n")
                dlg = wx.MessageDialog(None, _("⚠️ Magisk versions older than 30.6 may not work correctly on this firmware.\nAre you sure want to continue?"), _("Incompatible Magisk"), wx.YES_NO | wx.ICON_EXCLAMATION)
                result = dlg.ShowModal()
                if result != wx.ID_YES:
                    print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User canceled creating a patch.")
                    puml(":User cancelled creating a patch;<<#pink>>\n}\n")
                    return -1

        disabled_buttons = []
        if is_rooted and magisk_version:
            method = 1  # rooted
            # disable app method if app is not found or is hidden.
            if not magisk_app_version:
                disabled_buttons = [2, 3, 4]
            elif magisk_version and magisk_app_version:
                disabled_buttons = [3]
                if magisk_version != magisk_app_version:
                    print(f"\n⚠️ {datetime.now():%Y-%m-%d %H:%M:%S} WARNING: Magisk Version is different than Magisk Manager version")
                    puml(":WARNING: Magisk Version is different than Magisk Manager version;<<#orange>>\n")
                    if m_version < m_app_version:
                        method = 2  # app
        elif m_app_version > 1:
            method = 2  # app
            disabled_buttons = [1, 3]
        else:
            disabled_buttons = [1, 2, 3]
            method = 5  # other

        # -------------------------------
        # Call the patch option
        # Let the user select with Guidance
        # -------------------------------
        if self.config.offer_patch_methods:
            title = _("Patching decision")
            buttons_text = [_("Use Rooted Magisk"), _("Use Magisk Application"), _("Use UIAutomator"), _("Manual"), _("Other Magisk"), _("Magisk Special"), _("Cancel")]
            buttons_text[method -1] += _(" (Recommended)")
            if self.config.show_recovery_patching_option:
                checkboxes=[_("Delete temporary files"), _("Recovery")]
                checkbox_initial_values=[True, False]
            else:
                checkboxes=[_("Delete temporary files")]
                checkbox_initial_values=[True]

            message = _('''
**PixelFlasher** can create a patch by utilizing different methods.<br/>

This is a summary of available methods.<br/>

1. If already rooted, and root access is granted to adb, PixelFlasher can utilize magisk in /data/adb/magisk (core Magisk) and create a patch without user interaction.<br/>

2. If Magisk application is not hidden, PixelFlasher can unpack it and utilize it to create a patch without user interaction.<br/>

3. PixelFlasher can programmatically control (using UIAutomator) the user interface of the installed Magisk and click on buttons to create a patch.
This method is not supported on all phones, and is prone to problems due to timing issues, screen being locked, or user interacting with the screen while PixelFlasher is creating a patch.
This method is usually not recommended.<br/>

4. PixelFlasher can transfer the stock file to /sdcard/Download/ (can be customized), Launch Magisk, and prompt the user to select the file and create a patch.
PixelFlasher will wait for the user to complete the task and then hit OK to continue.
This method involves user interaction hence it is also not recommended, and it is only kept for power users.<br/>

5. PixelFlasher can create a patch from a Magisk App (apk) that you select and provide without installing the app.
This is handy when you want to create a patch using Magisk that is different than what is currently installed.
One common use case would be when you want to create a patch with an older version of Magisk.<br/>

6. PixelFlasher can download and create a patch using a Magisk Special build (modules disabled while keeping root) without installing the app.
This is handy when recovering from bootloops caused by bad or incompatible Magisk modules.

Depending on the state of your phone (root, Magisk versions, Magisk hidden ...)
PixelFlasher will offer available choices and recommend the best method to utilize for patching.
Unless you know what you're doing, it is recommended that you take the default suggested selection.
''')
            message += f"<pre>Core Magisk Version:          {magisk_version}\n"
            message += f"Magisk Application Version:   {magisk_app_version}\n"
            message += f"Recommended Patch method:     Method {method}</pre>\n"
            clean_message = message.replace("<br/>", "").replace("</pre>", "").replace("<pre>", "")
            print(f"\n*** Dialog ***\n{clean_message}\n______________\n")
            puml(":Dialog;\n", True)
            puml(f"note right\n{clean_message}\nend note\n")
            dlg = MessageBoxEx(
                parent=self,
                title=title,
                message=message,
                button_texts=buttons_text,
                default_button=method,
                disable_buttons=disabled_buttons,
                is_md=True,
                size=[800,660],
                checkbox_labels=checkboxes,
                checkbox_initial_values=checkbox_initial_values,
                disable_checkboxes=None,
                vertical_checkboxes=False,
                checkbox_labels2=None,
                checkbox_initial_values2=None,
                disable_checkboxes2=None,
                radio_labels=None,
                radio_initial_value=None,
                disable_radios=None,
                vertical_radios=False,
                geometry_key="msg_patch_method_decision",
            )
            result = dlg.ShowModal()
            dlg.Destroy()
            print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed {buttons_text[result -1]}")
            puml(f":User Pressed {buttons_text[result - 1]};\n")

            method = result
            if method == 7:
                puml("}\n")
                print("Aborting ...\n")
                return
            checkbox_values = get_dlg_checkbox_values()
            if checkbox_values is not None:
                if checkbox_values[0]:
                    delete_temp_files = True
                else:
                    delete_temp_files = False
                if len(checkbox_values) > 1 and checkbox_values[1]:
                    recovery = 'true'
                else:
                    recovery = 'false'
                print(f"Recovery: {recovery}")

    # Perform the patching
    gki_used = ""
    if kernel_su_gz_file:
        gki_used = f"_{os.path.splitext(os.path.basename(str(kernel_su_gz_file)))[0]}"
    if method == 1:
        patch_method = 'root'
        patched_img = patch_magisk_script("rooted")
    elif method == 2:
        patch_method = 'app'
        if not m_app_version:
            res = magisk_not_found()
            if res == -1:
                return
        patched_img = patch_magisk_script("app")
    elif method == 3:
        patch_method = 'ui-auto'
        if not m_app_version:
            res = magisk_not_found()
            if res == -1:
                return
        set_patched_with(device.magisk_app_version)
        patched_img = drive_magisk(self, boot_file_name=boot_img)
    elif method == 4:
        patch_method = 'manual'
        if not m_app_version:
            res = magisk_not_found()
            if res == -1:
                return
        set_patched_with(device.magisk_app_version)
        patched_img = manual_magisk(self, boot_file_name=boot_img)
    elif method == 5:
        patch_method = 'other'
        set_patched_with("Other")
        patched_img = patch_magisk_script("other")
    elif method == 6:
        patch_method = 'special'
        set_patched_with("Magisk Special")
        patched_img = patch_magisk_script("special")
    elif method == 61:
        patch_method = 'special'
        patched_img = patch_magisk_script("app")
    elif method == 62:
        patch_method = 'special'
        set_patched_with("Magisk Special")
        patched_img = patch_magisk_script(
            "special",
            preselected_channel=special_patch_channel,
            preselected_apk=special_patch_apk,
            preselected_apk_path=special_patch_apk_path,
        )
    elif method == 80:
        # KernelSU
        patch_method = f'kernelsu{gki_used}'
        set_patched_with(kernelsu_version)
        patched_img = patch_kernelsu_script(kernelsu_version)
    elif method == 81:
        # KernelSU_LKM
        patch_method = 'kernelsu_lkm'
        # set_patched_with(ksu_app_version)
        patched_img, mountType = patch_kernelsu_lkm_script()
    elif method == 82:
        # KernelSU Next
        patch_method = f'kernelsu-next_{gki_used}'
        set_patched_with(kernelsu_version)
        patched_img = patch_kernelsu_script(kernelsu_version)
    elif method == 83:
        # KernelSU_Next_LKM
        patch_method = 'kernelsu-next_lkm'
        # set_patched_with(ksu_app_version)
        patched_img, mountType = patch_kernelsu_lkm_script()
        if mountType:
            patch_method = f"{patch_method}_{mountType}"
    elif method == 84:
        # SukiSU
        patch_method = f'sukisu{gki_used}'
        set_patched_with(kernelsu_version)
        patched_img = patch_kernelsu_script(kernelsu_version)
    elif method == 85:
        # SukiSU_LKM
        patch_method = 'sukisu_lkm'
        # set_patched_with(sukisu_app_version)
        patched_img, mountType = patch_kernelsu_lkm_script()
    elif method == 86:
        # Wild_KSU
        patch_method = f'wild_ksu{gki_used}'
        set_patched_with(kernelsu_version)
        patched_img = patch_kernelsu_script(kernelsu_version)
    elif method == 87:
        # Wild_KSU_LKM
        patch_method = 'wild_ksu_lkm'
        # set_patched_with(wild_ksu_app_version)
        patched_img, mountType = patch_kernelsu_lkm_script()
    elif method == 88:
        # KernelSU-Legacy
        patch_method = f'kernelsu{gki_used}'
        set_patched_with(kernelsu_version)
        patched_img = patch_kernelsu_script(kernelsu_version)
    elif method == 92:
        # BakaSU
        patch_method = f'bakasu{gki_used}'
        set_patched_with(kernelsu_version)
        patched_img = patch_kernelsu_script(kernelsu_version)
    elif method == 93:
        # BakaSU_LKM
        patch_method = 'bakasu_lkm'
        # set_patched_with(bakasu_app_version)
        patched_img, mountType = patch_kernelsu_lkm_script()
    elif method == 90:
        # APatch
        patch_method = 'apatch'
        # set_patched_with(apatch_app_version)
        patched_img = patch_apatch_script("app")
    elif method == 91:
        # APatch Alternate
        patch_method = 'apatch_manual'
        patched_img = patch_apatch_script("manual", kernel_patch_version or "")
    else:
        print(f"{datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unexpected patch method.")
        puml(":Unexpected patch method;<<#red>>\nnote right:Abort\n}\n", True)
        print("Aborting ...\n")
        return
    if patched_img == -1:
        print("Aborting ...\n")
        puml(":Failed to patch\n}\n;<<#red>>", True)
        return

    # -------------------------------
    # Validation Checks
    # -------------------------------
    # abort if patching failed
    if patched_img == -1:
        puml("}\n")
        return

    # check if patched_img got created.
    print(f"\nLooking for {patched_img} in {self.config.phone_path} ...")
    res, patched_file = device.check_file(f"{self.config.phone_path}/{patched_img}")
    if res != 1:
        print("Aborting ...\n")
        puml(f":Failed to find {patch_name} on the phone;<<#red>>\n}}\n")
        return

    # Transfer back patched.img
    print(f"\nPulling {patched_file} from the phone to: {patched_img} ...")
    patched_img_file = os.path.join(tmp_dir_full, patched_img)
    res = device.pull_file(patched_file, f"\"{patched_img_file}\"")
    if res != 0:
        print("Aborting ...\n")
        puml(f":Failed to pull {patched_file} from the phone;<<#red>>\n}}\n")
        return

    # get the checksum of the *_patched.img
    print(f"\nGetting SHA1 of {patched_img_file} ...")
    checksum = sha1(os.path.join(patched_img_file))
    print(f"SHA1 of {patched_img} file: {checksum}")

    # get source boot_file_name sha1
    print(f"\nGetting SHA1 of source {boot_file_name} ...")
    boot_sha1_long = sha1(boot_path)
    boot_sha1 = boot_sha1_long[:8]
    print(f"Source {boot_file_name}'s SHA1 is: {boot_sha1_long}")

    # check to make sure the patch sha1 is not the same as the source (stock) sha1
    if checksum == boot_sha1_long:
        print(f"{datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Patching failed, {patched_file} SHA1 is the same as the stock SHA1")
        puml(f":Patching failed;<<#red>>\nnote right:{patched_file} SHA1 is the same as the stock SHA1\n}}\n", True)
        print("Aborting ...\n")
        return

    if patch_flavor in ['Magisk', 'Magisk_Special', 'Custom']:
        # if rooted, get magisk's stored sha1 from it's config.
        if is_rooted:
            print("Getting SHA1 from Magisk config ...")
            magisk_sha1 = device.magisk_sha1
            print(f"Magisk Config's SHA1 is:   {magisk_sha1}")
            # compare it to the original boot_file_name file's sha1
            # print(f"Comparing source {boot_file_name} SHA1 with Magisk's config SHA1 (they should match) ...")
            # if boot_sha1_long != magisk_sha1:
            #     print(f"\n⚠️ {datetime.now():%Y-%m-%d %H:%M:%S} WARNING: Something is wrong Magisk config has the wrong SHA1 ...")
            #     # fix it
            #     # res = device.update_magisk_config(boot_sha1_long)
            # else:
            #     print(f"Good: Both SHA1s: {boot_sha1_long} match.")
            # see if we have a Magisk backup
            print(f"\nChecking to see if Magisk made a backup of the source {boot_file_name}")
            magisk_backups = device.magisk_backups
            if magisk_backups and boot_sha1_long in magisk_backups:
                print("✅ Good: Magisk has made a backup")
                puml(":Magisk Backup: Success;<<#lightgreen>>\n")
            else:
                print(f"Magisk has NOT made a backup of the source {boot_file_name}")
                do_manual_backup = True
                if method == 1:
                    print("Triggering Magisk to create a backup ...")
                    # Trigger Magisk to make a backup
                    res = device.run_magisk_migration(boot_sha1_long)
                    if res != -2:
                        do_manual_backup = False
                    else:
                        print("Magisk did not make a backup, will do a manual backup.")
                if do_manual_backup:
                    # copy stock_boot from Downloads folder it already exists, and do it as su if rooted
                    stock_boot_path = '/data/adb/magisk/stock_boot.img'
                    print(f"Copying {boot_img} to {stock_boot_path} ...")
                    res = device.su_cp_on_device(f"{self.config.phone_path}/{boot_img}", stock_boot_path)
                    if res != 0:
                        print("Aborting Backup ...\n")
                    else:
                        # rerun the migration.
                        print("Triggering Magisk migration to create a backup ...")
                        res = device.run_magisk_migration(boot_sha1_long)
                        print(f"\nChecking to see if Magisk made a backup of the source {boot_file_name}")
                        magisk_backups = device.magisk_backups
                        if magisk_backups and boot_sha1_long in magisk_backups:
                            print("✅ Good: Magisk has made a backup")
                            puml(":Magisk Backup: Success;<<#lightgreen>>\n")
                        else:
                            print("It looks like backup was not made.")

        # Extract sha1 from the patched image
        print(f"\nExtracting SHA1 from {patched_img} ...")
        puml(f":Extract from {patched_img};\n", True)
        patched_sha1 = extract_sha1(patched_img_file, 40)
        if patched_sha1:
            print(f"SHA1 embedded in {patched_img_file} is: {patched_sha1}")
            print(f"Comparing source {boot_file_name} SHA1 with SHA1 embedded in {patched_img} (they should match) ...")
            if patched_sha1 != boot_sha1_long:
                max_name_length = max(len(patched_img), len(boot_file_name))
                # Left justify the filenames with spaces
                padded_patched_img = patched_img.ljust(max_name_length)
                padded_boot_file_name = boot_file_name.ljust(max_name_length)
                print("\nNOTICE: The two SHA1s did not match.")
                print(f"        {padded_patched_img} extracted sha1: {patched_sha1}")
                print(f"        {padded_boot_file_name}           sha1: {boot_sha1_long}")
                print("This could be normal due to compression\nChecking match confidence level.")
                puml(f":SHA1 mismatch;<<#cyan>>\n")
                puml(f"note right\n")
                puml(f"{padded_patched_img} extracted sha1: {patched_sha1}\n")
                puml(f"{padded_boot_file_name}           sha1: {boot_sha1_long}\n")
                puml("end note\n")
                confidence = compare_sha1(patched_sha1, boot_sha1_long)
                if confidence is not None:
                    print(f"The confidence level is: {confidence * 100}%")
                    puml(f":Confidence level: {confidence * 100}%;\n")
                if confidence is None or confidence < 0.5:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Something is wrong with the patched file SHA1, we got a low match confidence.\n")
                    print("Please compare the two sha1 strings and decide for yourself if this is acceptable to use.")
                    puml(f":ERROR: Something is wrong with the patched file\nSHA1: {patched_sha1}\nExpected SHA1: {boot_sha1};<<#red>>\n", True)
                    #return
                else:
                    print("Acceptable!")
            else:
                print(f"✅ Good: Both SHA1s: {patched_sha1} match.\n")
                puml(f"note right:SHA1 {patched_sha1} matches the expected value\n")
        else:
            print(f"\nℹ️ {datetime.now():%Y-%m-%d %H:%M:%S} NOTICE: The patched image file does not contain source boot's SHA1")
            print("                            This is normal for older devices, but newer devices should have it.")
            print("                            If you have a newer device, please double check if everything is ok.\n ")
            puml(":The patched image file does not contain source boot's SHA1;<<#orange>>\n")
            puml(f"note right\nThis is normal for older devices, but newer devices should have it.\nend note\n")

    if patch_flavor == "Custom":
        # Display save as dialog to save the patched file
        with wx.FileDialog(self, _("Save Patched Magisk File"), '', f"{patched_img}", wildcard="Image files (*.img)|*.img", style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as fileDialog:
            if fileDialog.ShowModal() == wx.ID_CANCEL:
                print(f"User Cancelled saving: {patched_img}")
                return     # the user changed their mind
            shutil.copy(patched_img_file, fileDialog.GetPath(), follow_symlinks=True)
    else:
        # if a matching patched.img is not found, store it.
        assert boot is not None
        cached_boot_img_dir_full = os.path.join(boot_images, boot.boot_hash or '')
        if kernel_su_gz_file:
            # if kernel_su_gz_file is full path, just keep the file name (manual case)
            kernel_su_gz_file = os.path.basename(kernel_su_gz_file)
            # Append the chosen kernel details to the patched image name
            patched_img = f"{os.path.splitext(patched_img)[0]}_{os.path.splitext(kernel_su_gz_file)[0]}.img"
        cached_boot_img_path = os.path.join(cached_boot_img_dir_full, patched_img)
        debug(f"Checking for cached copy of {patched_img}")
        if not os.path.exists(cached_boot_img_path):
            debug(f"Cached copy of {patched_img} with sha1: {checksum} is not found.")
            debug(f"Copying {patched_img_file} to {cached_boot_img_path}")
            shutil.copy(patched_img_file, cached_boot_img_path, follow_symlinks=True)
        else:
            debug(f"Found a cached copy of {patch_name}.img sha1={checksum}\n")

        # create BOOT db record
        con = get_db_con()
        if con is None:
            return None
        cursor = con.cursor()
        is_init_boot = 1 if boot.is_init_boot else 0
        if patch_flavor in ['KernelSU', 'KernelSU-Next', 'APatch', 'APatch_manual', 'SukiSU', 'Wild_KSU', 'BakaSU', 'KernelSU-Legacy']:
            is_init_boot = 0
        sql = 'INSERT INTO BOOT (boot_hash, file_path, is_patched, magisk_version, hardware, epoch, patch_method, is_odin, is_stock_boot, is_init_boot, patch_source_sha1) values(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (boot_hash) DO NOTHING'
        data = (checksum, cached_boot_img_path, 1, get_patched_with(), device.hardware, time.time(), patch_method, False, False, is_init_boot, boot_sha1_long)
        debug(f"Creating BOOT record, boot_hash: {checksum}")
        try:
            cursor.execute(sql, data)
            con.commit()
            boot_id = cursor.lastrowid
            debug(f"DB BOOT record ID: {boot_id}")
        except Exception as e:
            boot_id = 0
        # if we didn't insert in BOOT, see if we have a record for the boot being processed in case we need to insert a record into PACKAGE_BOOT
        if boot_id == 0:
            cursor.execute(f"SELECT ID FROM BOOT WHERE boot_hash = '{checksum}'")
            data = cursor.fetchall()
            if len(data) > 0:
                boot_id = data[0][0]
                debug(f"Found a previous BOOT record id={boot_id} for boot_hash: {checksum}\n")
            else:
                boot_id = 0
                debug(f"ERROR: Something went wrong while inserting BOOT record id={boot_id} for boot_hash: {checksum}\n")

        # create PACKAGE_BOOT db record
        if (boot.package_id or 0) > 0 and boot_id > 0:
            debug(f"Creating PACKAGE_BOOT record, package_id: {boot.package_id} boot_id: {boot_id}")
            sql = 'INSERT INTO PACKAGE_BOOT (package_id, boot_id, epoch) values(?, ?, ?) ON CONFLICT (package_id, boot_id) DO NOTHING'
            data = (boot.package_id, boot_id, time.time())
            try:
                cursor.execute(sql, data)
                con.commit()
                package_boot_id = cursor.lastrowid
                debug(f"DB Package_Boot record ID: {package_boot_id}\n")
            except Exception as e:
                package_boot_id = 0

        set_db(con)

    # if Samsung firmware, create boot.tar
    if is_odin == 1 or self.config.create_boot_tar:
        print(f"Creating boot.tar from patched boot.img ...")
        puml(f":Create boot.tar;\n")
        shutil.copy(patched_img_file, os.path.join(tmp_dir_full, 'boot.img'), follow_symlinks=True)
        create_boot_tar(tmp_dir_full)
        if os.path.exists(os.path.join(tmp_dir_full, 'boot.tar')):
            print("boot.tar file created.")
            print(f"copying boot.tar to {package_dir_full} directory ...")
            shutil.copy(os.path.join(tmp_dir_full, 'boot.tar'), os.path.join(package_dir_full, 'boot.tar'), follow_symlinks=True)
        else:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not create boot.tar file")
            puml(":ERROR: Could not create boot.tar;<<#red>>\n")

    end = time.time()
    if patch_flavor == "Magisk":
        print(f"\nMagisk Version:   {get_patched_with()}")
    elif patch_flavor == "Magisk_Special":
        print(f"\nSpecial Magisk Version: {get_patched_with()}")
    elif patch_flavor in ["KernelSU", "KernelSU_LKM", "KernelSU-Legacy"]:
        print(f"\n{getattr(self, "_manual_root_app_name", None) or "KernelSU"} Version: {get_patched_with()}")
    elif patch_flavor in ["SukiSU", "SukiSU_LKM"]:
        print(f"\nSukiSU Version: {get_patched_with()}")
    elif patch_flavor in ["Wild_KSU", "Wild_KSU_LKM"]:
        print(f"\nWild_KSU Version: {get_patched_with()}")
    elif patch_flavor in ["BakaSU", "BakaSU_LKM"]:
        print(f"\nBakaSU Version: {get_patched_with()}")
    elif patch_flavor in ["KernelSU-Next", "KernelSU-Next_LKM"]:
        print(f"\nKernelSU-Next Version: {get_patched_with()}")
    elif patch_flavor == "APatch":
        print(f"\nAPatch Version:   {get_patched_with()}")
    else:
        print(f"\nCustom Patch:     {get_patched_with()}")
    print(f"Patched File:     {patched_img}")
    print(f"Patch time:       {math.ceil(end - start)} seconds")
    print("------------------------------------------------------------------------------\n")
    puml(f":End {custom_text}Patching;<<#cee7ee>>\n", True)
    puml(f"note right:Patch time: {math.ceil(end - start)} seconds\n")
    puml("}\n")

    populate_boot_list(self)

    if post_patch_special_install:
        inst_channel = post_patch_special_install['channel']
        inst_apk_path = post_patch_special_install['apk_path']
        inst_pkg = post_patch_special_install['package_name']
        uninstall_pkg = post_patch_special_install.get('uninstall_pkg')
        regular_ver = post_patch_special_install.get('regular_ver', '')
        warn_daemon = post_patch_special_install.get('warn_daemon', False)

        install_ok = True
        if uninstall_pkg:
            print(f"\nUninstalling regular Magisk app ({uninstall_pkg} {regular_ver}) ...")
            puml(f":Uninstalling {uninstall_pkg};\n")
            if device.perform_package_action(uninstall_pkg, 'uninstall', isSystem=False) != 0:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to uninstall existing Magisk app ({uninstall_pkg}).")
                puml(f":Failed to uninstall {uninstall_pkg};<<#red>>\n")
                install_ok = False

        if install_ok:
            print(f"Installing {inst_channel} ({inst_pkg}) from {inst_apk_path} ...")
            if device.install_apk(inst_apk_path, fastboot_included=True) != 0:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to install {inst_channel}.")
                puml(f":Failed to install {inst_channel};<<#red>>\n")
                install_ok = False
            else:
                self.config.rooting_app_packages['magisk'] = inst_pkg
                set_rooting_app_packages(self.config.rooting_app_packages)
                self.config.save(get_config_file_path())
                installed_ver = device.get_uncached_magisk_app_version()
                print(f"Installed Special Magisk ({inst_pkg}) version {installed_ver}")

        if warn_daemon:
            notice_title = _("Special Magisk Installed")
            if install_ok:
                notice_message = _(
                    "**The Special Magisk patched image has been created and `%s` has been installed.**<br/>\n\n"
                    "⚠️ **Important (`magiskd` signature check):**<br/>\n"
                    "`magiskd` enforces a strict APK signature check. If your device is currently running the regular Magisk daemon, "
                    "it may automatically uninstall the Special Magisk app.<br/>\n\n"
                    "If the Special Magisk app gets uninstalled by the running Magisk daemon, "
                    "flash/boot the Special Magisk patched image first and then re-install `%s` (via **Rooting App**) after booting into the Special Magisk patched setup."
                ) % (inst_channel, inst_channel)
            else:
                notice_message = _(
                    "**The Special Magisk patched image has been created, but replacing the Magisk app did not complete.**<br/>\n\n"
                    "⚠️ **Important (`magiskd` signature check):**<br/>\n"
                    "`magiskd` enforces a strict APK signature check while the regular Magisk daemon is running.<br/>\n"
                    "Flash/boot the Special Magisk patched image first, then uninstall the regular Magisk app and install `%s` (via **Rooting App**) after booting into the Special Magisk patched setup."
                ) % inst_channel
            clean_notice = notice_message.replace("<br/>", "")
            print(f"\n*** Dialog ***\n{clean_notice}\n______________\n")
            puml(f"note right\nDialog\n====\n{clean_notice}\nend note\n")
            dlg = MessageBoxEx(
                parent=self,
                title=notice_title,
                message=notice_message,
                button_texts=[_("OK")],
                default_button=1,
                disable_buttons=None,
                is_md=True,
                size=[680, 340],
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
                geometry_key="msg_magisk_special_daemon_notice",
            )
            dlg.ShowModal()
            dlg.Destroy()

# ============================================================================
#                               Function live_flash_boot_phone
# ============================================================================
def live_flash_boot_phone(self, option):  # sourcery skip: de-morgan
    puml(f":{option} Boot;<<#cyan>>\n", True)
    puml(f"partition \"**{option} Boot**\"")
    puml(" {\n")

    print("")
    print("==============================================================================")
    print(f" {datetime.now():%Y-%m-%d %H:%M:%S} PixelFlasher {VERSION}             {option} Boot")
    print("==============================================================================")
    puml(":Flashing / Live Booting;\n", True)

    if not get_adb():
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Android Platform Tools must be set.")
        puml(":Valid Android Platform Tools is not selected;<<#red>>\n}\n")
        return -1

    device = get_phone(True)
    if not device:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: You must first select a valid device.")
        puml(":Valid device is not selected;<<#red>>\n}\n")
        return -1

    boot = get_boot()
    if boot:
        print(f"Selected File:\n     {boot.boot_path} ...")
        puml(f"note right:File: {boot.boot_path};\n")
        if boot.is_patched:
            firmware_model = boot.hardware
        else:
            # Extract phone model from boot.package_sig
            package_sig_array = (boot.package_sig or '').split("-")
            try:
                firmware_model = package_sig_array[0]
            except Exception as e:
                traceback.print_exc()
                firmware_model = None
        # Warn the user if it is not from the current phone model
        if not (len(device.hardware) >= 3 and device.hardware in firmware_model):
            title = _("%s Boot") % option
            message_en =  f"ERROR: Your phone model is: {device.hardware}\n\n"
            message_en += f"The selected Boot is for: {boot.hardware}\n\n"
            message_en += "Unless you know what you are doing, if you continue flashing\n"
            message_en += "you risk bricking your device, proceed only if you are absolutely\n"
            message_en += "certain that this is what you want, you have been warned.\n\n"
            message_en += "Click OK to accept and continue.\n"
            message_en += "or Hit CANCEL to abort."
            message =  _("ERROR: Your phone model is: %s\n\n") % device.hardware
            message += _("The selected Boot is for: %s\n\n") % boot.hardware
            message += _("Unless you know what you are doing, if you continue flashing\n")
            message += _("you risk bricking your device, proceed only if you are absolutely\n")
            message += _("certain that this is what you want, you have been warned.\n\n")
            message += _("Click OK to accept and continue.\n")
            message += _("or Hit CANCEL to abort.")
            print(f"\n*** Dialog ***\n{message_en}\n______________\n")
            puml(":WARNING;<<#orange>>\n", True)
            puml(f"note right\n{message_en}\nend note\n")
            dlg = wx.MessageDialog(None, message, title, wx.CANCEL | wx.OK | wx.ICON_EXCLAMATION)
            result = dlg.ShowModal()
            if result == wx.ID_OK:
                print("User pressed ok.")
                puml(":User Pressed OK to continue;\n")
            else:
                print("User pressed cancel.")
                puml(":User Pressed Cancel to abort;<<#pink>>\n}\n")
                print("Aborting ...\n")
                return -1
    else:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unable to access boot object, aborting ...\n")
        puml(":Unable to access boot object\n}\n;<<#red>>")
        return -1

    # Make sure boot exists
    if not boot.boot_path:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unable to get boot.img path, aborting ...\n")
        puml(":Unable to get boot image path;<<#red>>\n}\n")
        return -1

    boot_dir = os.path.dirname(boot.boot_path)
    boot_img_path = boot.boot_path
    boot_hash = boot.boot_hash
    if boot.is_init_boot:
        partition = "init_boot"
    else:
        partition = "boot"
    # Get the actual selected boot partition in case of vendor_boot patch
    selected_boot_partition = get_selected_boot_partition()
    if selected_boot_partition:
        partition = selected_boot_partition

    boot_file = os.path.join(boot_dir, "boot.img")
    init_boot_file = os.path.join(boot_dir, "init_boot.img")
    vendor_boot_file = os.path.join(boot_dir, "vendor_boot.img")
    vendor_kernel_boot_file = os.path.join(boot_dir, "vendor_kernel_boot.img")
    selected_image = ntpath.basename(boot_img_path)
    selected_dir = os.path.dirname(boot_img_path)

    # Check SPL compatibility for Pixel devices
    spl_check_result = check_pixel_spl_compatibility(firmware_model, boot.spl, device.build)
    if spl_check_result == -1:
        return -1

    # setup the dialog options
    title = _("Live Boot") if option == 'Live' else _("Flash Boot")
    message = ""
    size = (940, 440)
    button_texts = [_("OK"), _("Cancel")]
    radio_labels = [_('Flash to active slot'), _('Flash to inactive slot'), _('Flash to both slots')]
    checkbox_labels = [_('Flash boot partition'), _('Flash init_boot partition'), _('Flash vendor_boot partition'), _('Flash vendor_kernel_boot partition')]
    checkbox_labels2 = [_('No Reboot after flash'), _('Flash stock to other partitions (if available)')]
    checkbox_initial_values = [False, False, False, False]
    disable_checkboxes = None
    checkbox_initial_values2 = [False]
    disable_checkboxes2 = None
    radio_initial_value = 0
    disable_radios = None
    disable_buttons = None

    if not device.active_slot in ['a', 'b']:
        disable_radios = [2, 3]

    if option == 'Live':
        # Live option
        flash_string = ""
        disable_checkboxes2 = [1, 2]  # no reboot doesn't make sense for live booting, same with flashing stock to other partitions
        checkbox_initial_values2=[False]
        disable_radios = [1, 2, 3]
        disable_checkboxes = [1, 2, 3, 4]

        if boot.is_patched != 1 and os.path.exists(os.path.join(selected_dir, "boot.img")):
            checkbox_initial_values=[True, False, False]
            partition = "boot"
            selected_image = "boot.img"
            message += _("## ✅ Live Boot the stock image:\n")
        elif os.path.exists(boot_file) and partition == "boot" and boot.is_patched == 1:
            checkbox_initial_values=[True, False, False]
            message += _("## ✅ Live Boot the patched image:\n")
        else:
            checkbox_initial_values=[False, False, False]
            disable_buttons = [1]
            radio_initial_value = None
            if partition != "boot":
                message += _("## ❌ Live Booting is only supported for boot partition.\n")
            else:
                message += _("## ❌ Valid image is not found that supports live booting.\n")
    else:
        # Flash option
        flash_string = "flash"
        if boot.is_patched != 1:
            disable_checkboxes2 = [2]  # flashing stock to other partitions doesn't make sense if the image is stock
            # stock
            disable_checkboxes = []  # Initialize as empty list
            if os.path.exists(boot_file):
                checkbox_initial_values[0] = True
            else:
                disable_checkboxes.append(1)
            if os.path.exists(init_boot_file):
                checkbox_initial_values[1] = True
            else:
                disable_checkboxes.append(2)
            if os.path.exists(vendor_boot_file):
                checkbox_initial_values[2] = True
            else:
                disable_checkboxes.append(3)
            if os.path.exists(vendor_kernel_boot_file):
                checkbox_initial_values[3] = True
            else:
                disable_checkboxes.append(4)
            # Convert to None if empty, or keep the list if it has items
            disable_checkboxes = disable_checkboxes if disable_checkboxes else None
            message += _("## ℹ️ Select partitions that you wish to flash stock image\n")
        else:
            # patched
            flash_message = _("## ℹ️ Select the options to flash a patch image:\n")
            disable_checkboxes = [1, 2, 3, 4]
            if partition == "boot" and os.path.exists(boot_file):
                checkbox_initial_values=[True, False, False]
            elif partition == "init_boot" and os.path.exists(init_boot_file):
                checkbox_initial_values=[False, True, False]
            elif partition == "vendor_boot" and os.path.exists(vendor_boot_file):
                checkbox_initial_values=[False, False, True]
            else:
                checkbox_initial_values=[False, False, False]
                disable_buttons = [1]
                radio_initial_value = None
                disable_radios = [1, 2, 3]
                flash_message = _("## ❌ The selected image is not valid.<br/>\n")
            message += flash_message

    # Additional message details
    message += f"<pre>Option:                 {option}\n"
    message += f"Partition:              {partition}\n"
    message += f"Image SHA1:             {boot_hash}\n"
    message += f"Hardware:               {device.hardware}\n"
    # Add additional image details
    if boot.is_patched == 1:
        message += "Patched:                Yes\n"
        if boot.patch_method:
            message += f"Patched Method:         {boot.patch_method}\n"
        if boot.patch_source_sha1:
            message += f"Patch Source SHA1:      {boot.patch_source_sha1}\n"
        if boot.patch_method in ["kernelsu", "kernelsu_lkm"]:
            message += f"Patched With KernelSU:  {boot.magisk_version}\n"
        elif boot.patch_method in ["sukisu", "sukisu_lkm"]:
            message += f"Patched With SukiSU:    {boot.magisk_version}\n"
        elif boot.patch_method in ["wild_ksu", "wild_ksu_lkm"]:
            message += f"Patched With Wild_KSU:  {boot.magisk_version}\n"
        elif boot.patch_method and "bakasu" in boot.patch_method:
            message += f"Patched With BakaSU:    {boot.magisk_version}\n"
        elif boot.patch_method and "kernelsu-next" in boot.patch_method:
            message += f"Patched With KSU-Next:  {boot.magisk_version}\n"
        elif boot.patch_method and "apatch" in boot.patch_method:
            message += f"Patched With Apatch:    {boot.magisk_version}\n"
        else:
            message += f"Patched With Magisk:    {boot.magisk_version}\n"
        message += f"Patched on Device:      {boot.hardware}\n"
        message += f"Source Image from:      {boot.package_sig}\n"
    else:
        message += "Patched:                No\n"
    if device.active_slot in ['a', 'b']:
        message += f"Current Slot:           {device.active_slot}\n"
    message += f"Selected Image:         {selected_image}</pre>\n"

    clean_message = message.replace("<br/>", "").replace("</pre>", "").replace("<pre>", "")
    print(f"\n*** Dialog ***\n{clean_message}\n______________\n")
    puml(f":{option} Boot;\n", True)
    puml(f"note right\nDialog\n====\n{clean_message}\nend note\n")
    set_message_box_title(title)
    set_message_box_message(message)

    dlg = MessageBoxEx(
        parent=None,
        title=title,
        message=message,
        button_texts=button_texts,
        default_button=1,
        disable_buttons=disable_buttons,
        is_md=True,
        size=size,
        checkbox_labels=checkbox_labels,
        checkbox_initial_values=checkbox_initial_values,
        disable_checkboxes=disable_checkboxes,
        vertical_checkboxes=False,
        checkbox_labels2=checkbox_labels2,
        checkbox_initial_values2=checkbox_initial_values2,
        disable_checkboxes2=disable_checkboxes2,
        radio_labels=radio_labels,
        radio_initial_value=radio_initial_value,
        disable_radios=disable_radios,
        vertical_radios=False,
        geometry_key="msg_live_boot_options" if option == 'Live' else "msg_flash_boot_options",
    )
    result = dlg.ShowModal()

    # Get all dialog return values before destroying the dialog
    dialog_values = get_all_dialog_values(dlg)
    dlg.Destroy()

    # Extract values from dialog_values for consistent access
    selected_radio_index = dialog_values.get('radio')
    checkbox_values = dialog_values.get('checkboxes')
    checkbox_values2 = dialog_values.get('checkboxes2')

    print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed {button_texts[result -1]}")
    if result == 2:
        print("Aborting ...\n")
        puml(":User Pressed Cancel to abort;<<#pink>>\n}\n")
        return -1
    print(f"dialog values: {dialog_values}")

    device = get_phone()
    if not device:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unable to detect the device.")
        print("You can try scanning for devices and selecting your device (it should be in bootloader mode).")
        print(f"and then press the same {option} button again.")
        puml(":Valid device is not detected;<<#red>>\n")
        puml(f"note right\nYou can try scanning for devices and selecting your device (it should be in bootloader mode).\nand then press the same {option} button again.\nend note\n")
        puml("}\n")
        self.clear_device_selection()
        return -1
    device_id = device.id

    if option == 'Flash' and selected_radio_index in (0, 1, 2):
        boot_partitions = ('boot', 'init_boot', 'vendor_boot', 'vendor_kernel_boot')
        partition_images = {
            name: os.path.join(selected_dir, f'{name}.img')
            for name in boot_partitions
        }
        if boot.is_patched == 1 and partition in partition_images:
            partition_images[partition] = boot_img_path

        selected_partitions = {
            name for name, selected in zip(boot_partitions, checkbox_values or [])
            if selected
        }
        partitions_to_check = {
            name: partition_images[name] for name in selected_partitions
        }
        if checkbox_values2 and len(checkbox_values2) > 1 and checkbox_values2[1]:
            companion_partitions = {
                'boot': ('init_boot', 'vendor_boot', 'vendor_kernel_boot'),
                'init_boot': ('boot', 'vendor_boot', 'vendor_kernel_boot'),
                'vendor_boot': ('boot', 'init_boot'),
                'vendor_kernel_boot': (),
            }
            for selected_partition in selected_partitions:
                for companion in companion_partitions[selected_partition]:
                    companion_path = os.path.join(selected_dir, f'{companion}.img')
                    if os.path.exists(companion_path):
                        partitions_to_check[companion] = companion_path

        if selected_radio_index == 0:
            selected_slots = (device.active_slot,) if device.active_slot in ('a', 'b') else ()
        elif selected_radio_index == 1:
            inactive_slot = device.inactive_slot
            selected_slots = (inactive_slot,) if inactive_slot in ('a', 'b') else ()
        else:
            selected_slots = ('a', 'b')
        target_slots = {name: selected_slots for name in partitions_to_check}
        if not _confirm_security_patch_mismatch(device, partitions_to_check, target_slots):
            return -1

    if selected_radio_index == 2:
        boot_partitions = ('boot', 'init_boot', 'vendor_boot', 'vendor_kernel_boot')
        partitions_to_flash = {
            partition for partition, selected in zip(boot_partitions, checkbox_values or [])
            if selected
        }
        if checkbox_values2 and len(checkbox_values2) > 1 and checkbox_values2[1]:
            partitions_to_flash.update(
                partition for partition in boot_partitions
                if os.path.exists(os.path.join(selected_dir, f'{partition}.img'))
            )
        if not _confirm_slot_partition_mismatch(device, partitions_to_flash):
            return -1

    # build the script
    config_path = get_config_path()
    tmp_dir = os.path.join(config_path, 'tmp')

    flash_pf_file_win = os.path.join(tmp_dir, "flash-boot.bat")
    flash_pf_file_linux = os.path.join(tmp_dir, "flash-boot.sh")
    cp = get_batch_code_page(self.config)
    if cp:
        first_line_win = f":: PixelFlasher encoding: {get_batch_encoding(cp)}\nchcp {cp} >nul\n@ECHO OFF\n"
    else:
        first_line_win = f":: PixelFlasher encoding: {get_batch_encoding(cp)}\n@ECHO OFF\n"
    first_line_linux = "#!/bin/sh\n"

    version_sig_win = f":: This is a generated file by PixelFlasher v{VERSION}\n:: Android Platform Tools Version: {get_sdk_version()}\n:: Device is rooted: {device.rooted}\n\n"
    version_sig_linux = f"# This is a generated file by PixelFlasher v{VERSION}\n# Android Platform Tools Version: {get_sdk_version()}\n# Device is rooted: {device.rooted}\n\n"

    # delete previous flash-boot.bat file if it exists
    if os.path.exists(flash_pf_file_win):
        os.remove(flash_pf_file_win)

    # delete previous flash-boot.sh file if it exists
    if os.path.exists(flash_pf_file_linux):
        os.remove(flash_pf_file_linux)

    data_win = ''
    data_linux = ''

    # create flash-boot.bat/sh based on the live / flash options.
    f_win = open_batch_file(flash_pf_file_win.strip(), cp)
    f_linux = open(flash_pf_file_linux.strip(), "w", encoding="ISO-8859-1", errors="replace")
    data_win = first_line_win
    data_linux = first_line_linux
    data_win += version_sig_win
    data_linux += version_sig_linux
    data_win += r'PATH=%PATH%;"%SYSTEMROOT%\System32"' + "\n\n"

    boot_to_flash = os.path.join(selected_dir, "boot.img")
    init_boot_to_flash = os.path.join(selected_dir, "init_boot.img")
    vendor_boot_to_flash = os.path.join(selected_dir, "vendor_boot.img")
    vendor_kernel_boot_to_flash = os.path.join(selected_dir, "vendor_kernel_boot.img")
    if boot.is_patched == 1:
        if partition == "boot":
            boot_to_flash = boot_img_path
        elif partition == "init_boot":
            init_boot_to_flash = boot_img_path
        elif partition == "vendor_boot":
            vendor_boot_to_flash = boot_img_path
        elif partition == "vendor_kernel_boot":
            vendor_kernel_boot_to_flash = boot_img_path

    # Live
    if option == 'Live' and checkbox_values and checkbox_values[0]:
        data_win += "echo Live Booting boot partition ... \n"
        data_win += f"\"{get_fastboot()}\" -s {device_id} boot \"{boot_to_flash}\"\n\n"
        data_linux += "echo Live Booting boot partition ... \n"
        data_linux += f"\"{get_fastboot()}\" -s {device_id} boot \"{boot_to_flash}\"\n\n"

    # Flash
    else:
        # if boot is selected
        if checkbox_values and checkbox_values[0]:
            if selected_radio_index == 0:
                # active slot
                data_win += "echo Flashing boot partition to active slot ... \n"
                data_win += f"\"{get_fastboot()}\" -s {device_id} flash boot \"{boot_to_flash}\"\n"

                data_linux += "echo Flashing boot partition to active slot ... \n"
                data_linux += f"\"{get_fastboot()}\" -s {device_id} flash boot \"{boot_to_flash}\"\n"
            elif selected_radio_index == 1:
                # inactive slot
                data_win += "echo Flashing boot partition to inactive slot ... \n"
                data_win += f"\"{get_fastboot()}\" -s {device_id} --slot other flash boot \"{boot_to_flash}\"\n"

                data_linux += "echo Flashing boot partition to inactive slot ... \n"
                data_linux += f"\"{get_fastboot()}\" -s {device_id} --slot other flash boot \"{boot_to_flash}\"\n"
            elif selected_radio_index == 2:
                # both slots
                data_win += "echo Flashing boot partition to active slot ... \n"
                data_win += f"\"{get_fastboot()}\" -s {device_id} flash boot \"{boot_to_flash}\"\n"
                data_win += "echo Flashing boot partition to inactive slot ... \n"
                data_win += f"\"{get_fastboot()}\" -s {device_id} --slot other flash boot \"{boot_to_flash}\"\n"

                data_linux += "echo Flashing boot partition to active slot ... \n"
                data_linux += f"\"{get_fastboot()}\" -s {device_id} flash boot \"{boot_to_flash}\"\n"
                data_linux += "echo Flashing boot partition to inactive slot ... \n"
                data_linux += f"\"{get_fastboot()}\" -s {device_id} --slot other flash boot \"{boot_to_flash}\"\n"
            data_win += "\n"
            data_linux += "\n"
            # If flash stock to other partitions is selected
            if checkbox_values2 and checkbox_values2[1]:
                if selected_radio_index == 0:
                    if os.path.exists(init_boot_to_flash):
                        data_win += "echo Flashing stock init_boot partition to active slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} flash init_boot "{os.path.join(selected_dir, "init_boot.img")}"\n\n'

                        data_linux += "echo Flashing stock init_boot partition to active slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} flash init_boot "{os.path.join(selected_dir, "init_boot.img")}"\n\n'
                    if os.path.exists(vendor_boot_to_flash):
                        data_win += "echo Flashing stock vendor_boot partition to active slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} flash vendor_boot "{os.path.join(selected_dir, "vendor_boot.img")}"\n\n'

                        data_linux += "echo Flashing stock vendor_boot partition to active slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} flash vendor_boot "{os.path.join(selected_dir, "vendor_boot.img")}"\n\n'
                    if os.path.exists(vendor_kernel_boot_to_flash):
                        data_win += "echo Flashing stock vendor_kernel_boot partition to active slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} flash vendor_kernel_boot "{os.path.join(selected_dir, "vendor_kernel_boot.img")}"\n\n'

                        data_linux += "echo Flashing stock vendor_kernel_boot partition to active slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} flash vendor_kernel_boot "{os.path.join(selected_dir, "vendor_kernel_boot.img")}"\n\n'
                elif selected_radio_index == 1:
                    if os.path.exists(init_boot_to_flash):
                        data_win += "echo Flashing stock init_boot partition to inactive slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} --slot other flash init_boot "{os.path.join(selected_dir, "init_boot.img")}"\n\n'

                        data_linux += "echo Flashing stock init_boot partition to inactive slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} --slot other flash init_boot "{os.path.join(selected_dir, "init_boot.img")}"\n\n'
                    if os.path.exists(vendor_boot_to_flash):
                        data_win += "echo Flashing stock vendor_boot partition to inactive slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} --slot other flash vendor_boot "{os.path.join(selected_dir, "vendor_boot.img")}"\n\n'

                        data_linux += "echo Flashing stock vendor_boot partition to inactive slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} --slot other flash vendor_boot "{os.path.join(selected_dir, "vendor_boot.img")}"\n\n'
                    if os.path.exists(vendor_kernel_boot_to_flash):
                        data_win += "echo Flashing stock vendor_kernel_boot partition to inactive slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} --slot other flash vendor_kernel_boot "{os.path.join(selected_dir, "vendor_kernel_boot.img")}"\n\n'

                        data_linux += "echo Flashing stock vendor_kernel_boot partition to inactive slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} --slot other flash vendor_kernel_boot "{os.path.join(selected_dir, "vendor_kernel_boot.img")}"\n\n'
                elif selected_radio_index == 2:
                    if os.path.exists(init_boot_to_flash):
                        data_win += "echo Flashing stock init_boot partition to active slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} flash init_boot "{os.path.join(selected_dir, "init_boot.img")}"\n\n'
                        data_win += "echo Flashing stock init_boot partition to inactive slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} --slot other flash init_boot "{os.path.join(selected_dir, "init_boot.img")}"\n\n'

                        data_linux += "echo Flashing stock init_boot partition to active slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} flash init_boot "{os.path.join(selected_dir, "init_boot.img")}"\n\n'
                        data_linux += "echo Flashing stock init_boot partition to inactive slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} --slot other flash init_boot "{os.path.join(selected_dir, "init_boot.img")}"\n\n'
                    if os.path.exists(vendor_boot_to_flash):
                        data_win += "echo Flashing stock vendor_boot partition to active slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} flash vendor_boot "{os.path.join(selected_dir, "vendor_boot.img")}"\n\n'
                        data_win += "echo Flashing stock vendor_boot partition to inactive slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} --slot other flash vendor_boot "{os.path.join(selected_dir, "vendor_boot.img")}"\n\n'

                        data_linux += "echo Flashing stock vendor_boot partition to active slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} flash vendor_boot "{os.path.join(selected_dir, "vendor_boot.img")}"\n\n'
                        data_linux += "echo Flashing stock vendor_boot partition to inactive slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} --slot other flash vendor_boot "{os.path.join(selected_dir, "vendor_boot.img")}"\n\n'
                    if os.path.exists(vendor_kernel_boot_to_flash):
                        data_win += "echo Flashing stock vendor_kernel_boot partition to active slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} flash vendor_kernel_boot "{os.path.join(selected_dir, "vendor_kernel_boot.img")}"\n\n'
                        data_win += "echo Flashing stock vendor_kernel_boot partition to inactive slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} --slot other flash vendor_kernel_boot "{os.path.join(selected_dir, "vendor_kernel_boot.img")}"\n\n'

                        data_linux += "echo Flashing stock vendor_kernel_boot partition to active slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} flash vendor_kernel_boot "{os.path.join(selected_dir, "vendor_kernel_boot.img")}"\n\n'
                        data_linux += "echo Flashing stock vendor_kernel_boot partition to inactive slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} --slot other flash vendor_kernel_boot "{os.path.join(selected_dir, "vendor_kernel_boot.img")}"\n\n'
                data_win += "\n"
                data_linux += "\n"

        # if init_boot is selected
        if checkbox_values and checkbox_values[1]:
            if selected_radio_index == 0:
                # active slot
                data_win += "echo Flashing init_boot partition to active slot ... \n"
                data_win += f"\"{get_fastboot()}\" -s {device_id} flash init_boot \"{init_boot_to_flash}\"\n"

                data_linux += "echo Flashing init_boot partition to active slot ... \n"
                data_linux += f"\"{get_fastboot()}\" -s {device_id} flash init_boot \"{init_boot_to_flash}\"\n"
            elif selected_radio_index == 1:
                # inactive slot
                data_win += "echo Flashing init_boot partition to inactive slot ... \n"
                data_win += f"\"{get_fastboot()}\" -s {device_id} --slot other flash init_boot \"{init_boot_to_flash}\"\n"

                data_linux += "echo Flashing init_boot partition to inactive slot ... \n"
                data_linux += f"\"{get_fastboot()}\" -s {device_id} --slot other flash init_boot \"{init_boot_to_flash}\"\n"
            elif selected_radio_index == 2:
                # both slots
                data_win += "echo Flashing init_boot partition to active slot ... \n"
                data_win += f"\"{get_fastboot()}\" -s {device_id} flash init_boot \"{init_boot_to_flash}\"\n"
                data_win += "echo Flashing init_boot partition to inactive slot ... \n"
                data_win += f"\"{get_fastboot()}\" -s {device_id} --slot other flash init_boot \"{init_boot_to_flash}\"\n"

                data_linux += "echo Flashing init_boot partition to active slot ... \n"
                data_linux += f"\"{get_fastboot()}\" -s {device_id} flash init_boot \"{init_boot_to_flash}\"\n"
                data_linux += "echo Flashing init_boot partition to inactive slot ... \n"
                data_linux += f"\"{get_fastboot()}\" -s {device_id} --slot other flash init_boot \"{init_boot_to_flash}\"\n"
            data_win += "\n"
            data_linux += "\n"
            # If flash stock to other partitions is selected
            if checkbox_values2 and checkbox_values2[1]:
                if selected_radio_index == 0:
                    if os.path.exists(boot_to_flash):
                        data_win += "echo Flashing stock boot partition to active slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} flash boot "{os.path.join(selected_dir, "boot.img")}"\n\n'

                        data_linux += "echo Flashing stock boot partition to active slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} flash boot "{os.path.join(selected_dir, "boot.img")}"\n\n'
                    if os.path.exists(vendor_boot_to_flash):
                        data_win += "echo Flashing stock vendor_boot partition to active slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} flash vendor_boot "{os.path.join(selected_dir, "vendor_boot.img")}"\n\n'

                        data_linux += "echo Flashing stock vendor_boot partition to active slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} flash vendor_boot "{os.path.join(selected_dir, "vendor_boot.img")}"\n\n'
                    if os.path.exists(vendor_kernel_boot_to_flash):
                        data_win += "echo Flashing stock vendor_kernel_boot partition to active slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} flash vendor_kernel_boot "{os.path.join(selected_dir, "vendor_kernel_boot.img")}"\n\n'

                        data_linux += "echo Flashing stock vendor_kernel_boot partition to active slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} flash vendor_kernel_boot "{os.path.join(selected_dir, "vendor_kernel_boot.img")}"\n\n'
                if selected_radio_index == 1:
                    if os.path.exists(boot_to_flash):
                        data_win += "echo Flashing stock boot partition to inactive slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} --slot other flash boot "{os.path.join(selected_dir, "boot.img")}"\n\n'

                        data_linux += "echo Flashing stock boot partition to inactive slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} --slot other flash boot "{os.path.join(selected_dir, "boot.img")}"\n\n'
                    if os.path.exists(vendor_boot_to_flash):
                        data_win += "echo Flashing stock vendor_boot partition to inactive slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} --slot other flash vendor_boot "{os.path.join(selected_dir, "vendor_boot.img")}"\n\n'

                        data_linux += "echo Flashing stock vendor_boot partition to inactive slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} --slot other flash vendor_boot "{os.path.join(selected_dir, "vendor_boot.img")}"\n\n'
                    if os.path.exists(vendor_kernel_boot_to_flash):
                        data_win += "echo Flashing stock vendor_kernel_boot partition to inactive slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} --slot other flash vendor_kernel_boot "{os.path.join(selected_dir, "vendor_kernel_boot.img")}"\n\n'

                        data_linux += "echo Flashing stock vendor_kernel_boot partition to inactive slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} --slot other flash vendor_kernel_boot "{os.path.join(selected_dir, "vendor_kernel_boot.img")}"\n\n'
                if selected_radio_index == 2:
                    if os.path.exists(boot_to_flash):
                        data_win += "echo Flashing stock boot partition to active slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} flash boot "{os.path.join(selected_dir, "boot.img")}"\n\n'
                        data_win += "echo Flashing stock boot partition to inactive slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} --slot other flash boot "{os.path.join(selected_dir, "boot.img")}"\n\n'

                        data_linux += "echo Flashing stock boot partition to active slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} flash boot "{os.path.join(selected_dir, "boot.img")}"\n\n'
                        data_linux += "echo Flashing stock boot partition to inactive slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} --slot other flash boot "{os.path.join(selected_dir, "boot.img")}"\n\n'
                    if os.path.exists(vendor_boot_to_flash):
                        data_win += "echo Flashing stock vendor_boot partition to active slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} flash vendor_boot "{os.path.join(selected_dir, "vendor_boot.img")}"\n\n'
                        data_win += "echo Flashing stock vendor_boot partition to inactive slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} --slot other flash vendor_boot "{os.path.join(selected_dir, "vendor_boot.img")}"\n\n'

                        data_linux += "echo Flashing stock vendor_boot partition to active slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} flash vendor_boot "{os.path.join(selected_dir, "vendor_boot.img")}"\n\n'
                        data_linux += "echo Flashing stock vendor_boot partition to inactive slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} --slot other flash vendor_boot "{os.path.join(selected_dir, "vendor_boot.img")}"\n\n'
                    if os.path.exists(vendor_kernel_boot_to_flash):
                        data_win += "echo Flashing stock vendor_kernel_boot partition to active slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} flash vendor_kernel_boot "{os.path.join(selected_dir, "vendor_kernel_boot.img")}"\n\n'
                        data_win += "echo Flashing stock vendor_kernel_boot partition to inactive slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} --slot other flash vendor_kernel_boot "{os.path.join(selected_dir, "vendor_kernel_boot.img")}"\n\n'

                        data_linux += "echo Flashing stock vendor_kernel_boot partition to active slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} flash vendor_kernel_boot "{os.path.join(selected_dir, "vendor_kernel_boot.img")}"\n\n'
                        data_linux += "echo Flashing stock vendor_kernel_boot partition to inactive slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} --slot other flash vendor_kernel_boot "{os.path.join(selected_dir, "vendor_kernel_boot.img")}"\n\n'
                data_win += "\n"
                data_linux += "\n"

        # if vendor_boot is selected
        if checkbox_values and checkbox_values[2]:
            if selected_radio_index == 0:
                # active slot
                data_win += "echo Flashing vendor_boot partition to active slot ... \n"
                data_win += f"\"{get_fastboot()}\" -s {device_id} flash vendor_boot \"{vendor_boot_to_flash}\"\n"

                data_linux += "echo Flashing vendor_boot partition to active slot ... \n"
                data_linux += f"\"{get_fastboot()}\" -s {device_id} flash vendor_boot \"{vendor_boot_to_flash}\"\n"
            elif selected_radio_index == 1:
                # inactive slot
                data_win += "echo Flashing vendor_boot partition to inactive slot ... \n"
                data_win += f"\"{get_fastboot()}\" -s {device_id} --slot other flash vendor_boot \"{vendor_boot_to_flash}\"\n"

                data_linux += "echo Flashing vendor_boot partition to inactive slot ... \n"
                data_linux += f"\"{get_fastboot()}\" -s {device_id} --slot other flash vendor_boot \"{vendor_boot_to_flash}\"\n"
            if selected_radio_index == 2:
                # both slots
                data_win += "echo Flashing vendor_boot partition to active slot ... \n"
                data_win += f"\"{get_fastboot()}\" -s {device_id} flash vendor_boot \"{vendor_boot_to_flash}\"\n"
                data_win += "echo Flashing vendor_boot partition to inactive slot ... \n"
                data_win += f"\"{get_fastboot()}\" -s {device_id} --slot other flash vendor_boot \"{vendor_boot_to_flash}\"\n"

                data_linux += "echo Flashing vendor_boot partition to active slot ... \n"
                data_linux += f"\"{get_fastboot()}\" -s {device_id} flash vendor_boot \"{vendor_boot_to_flash}\"\n"
                data_linux += "echo Flashing vendor_boot partition to inactive slot ... \n"
                data_linux += f"\"{get_fastboot()}\" -s {device_id} --slot other flash vendor_boot \"{vendor_boot_to_flash}\"\n"
            if selected_radio_index == 3:
                # both slots
                data_win += "echo Flashing vendor_kernel_boot partition to active slot ... \n"
                data_win += f"\"{get_fastboot()}\" -s {device_id} flash vendor_kernel_boot \"{vendor_kernel_boot_to_flash}\"\n"
                data_win += "echo Flashing vendor_kernel_boot partition to inactive slot ... \n"
                data_win += f"\"{get_fastboot()}\" -s {device_id} --slot other flash vendor_kernel_boot \"{vendor_kernel_boot_to_flash}\"\n"

                data_linux += "echo Flashing vendor_kernel_boot partition to active slot ... \n"
                data_linux += f"\"{get_fastboot()}\" -s {device_id} flash vendor_kernel_boot \"{vendor_kernel_boot_to_flash}\"\n"
                data_linux += "echo Flashing vendor_kernel_boot partition to inactive slot ... \n"
                data_linux += f"\"{get_fastboot()}\" -s {device_id} --slot other flash vendor_kernel_boot \"{vendor_kernel_boot_to_flash}\"\n"
            data_win += "\n"
            data_linux += "\n"
            # If flash stock to other partitions is selected
            if checkbox_values2 and checkbox_values2[1]:
                if selected_radio_index == 0:
                    if os.path.exists(boot_to_flash):
                        data_win += "echo Flashing stock boot partition to active slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} flash boot "{os.path.join(selected_dir, "boot.img")}"\n\n'

                        data_linux += "echo Flashing stock boot partition to active slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} flash boot "{os.path.join(selected_dir, "boot.img")}"\n\n'
                    if os.path.exists(init_boot_to_flash):
                        data_win += "echo Flashing stock init_boot partition to active slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} flash init_boot "{os.path.join(selected_dir, "init_boot.img")}"\n\n'

                        data_linux += "echo Flashing stock init_boot partition to active slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} flash init_boot "{os.path.join(selected_dir, "init_boot.img")}"\n\n'
                if selected_radio_index == 1:
                    if os.path.exists(boot_to_flash):
                        data_win += "echo Flashing stock boot partition to inactive slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} --slot other flash boot "{os.path.join(selected_dir, "boot.img")}"\n\n'

                        data_linux += "echo Flashing stock boot partition to inactive slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} --slot other flash boot "{os.path.join(selected_dir, "boot.img")}"\n\n'
                    if os.path.exists(init_boot_to_flash):
                        data_win += "echo Flashing stock init_boot partition to inactive slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} --slot other flash init_boot "{os.path.join(selected_dir, "init_boot.img")}"\n\n'

                        data_linux += "echo Flashing stock init_boot partition to inactive slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} --slot other flash init_boot "{os.path.join(selected_dir, "init_boot.img")}"\n\n'
                if selected_radio_index == 2:
                    if os.path.exists(boot_to_flash):
                        data_win += "echo Flashing stock boot partition to active slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} flash boot "{os.path.join(selected_dir, "boot.img")}"\n\n'
                        data_win += "echo Flashing stock boot partition to inactive slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} --slot other flash boot "{os.path.join(selected_dir, "boot.img")}"\n\n'

                        data_linux += "echo Flashing stock boot partition to active slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} flash boot "{os.path.join(selected_dir, "boot.img")}"\n\n'
                        data_linux += "echo Flashing stock boot partition to inactive slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} --slot other flash boot "{os.path.join(selected_dir, "boot.img")}"\n\n'
                    if os.path.exists(init_boot_to_flash):
                        data_win += "echo Flashing stock init_boot partition to active slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} flash init_boot "{os.path.join(selected_dir, "init_boot.img")}"\n\n'
                        data_win += "echo Flashing stock init_boot partition to inactive slot ... \n"
                        data_win += f'"{get_fastboot()}" -s {device_id} --slot other flash init_boot "{os.path.join(selected_dir, "init_boot.img")}"\n\n'

                        data_linux += "echo Flashing stock init_boot partition to active slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} flash init_boot "{os.path.join(selected_dir, "init_boot.img")}"\n\n'
                        data_linux += "echo Flashing stock init_boot partition to inactive slot ... \n"
                        data_linux += f'"{get_fastboot()}" -s {device_id} --slot other flash init_boot "{os.path.join(selected_dir, "init_boot.img")}"\n\n'
                data_win += "\n"
                data_linux += "\n"

        # if vendor_kernel_boot is selected
        if checkbox_values and checkbox_values[3]:
            if selected_radio_index == 0:
                # active slot
                data_win += "echo Flashing vendor_kernel_boot partition to active slot ... \n"
                data_win += f"\"{get_fastboot()}\" -s {device_id} flash vendor_kernel_boot \"{vendor_kernel_boot_to_flash}\"\n"

                data_linux += "echo Flashing vendor_kernel_boot partition to active slot ... \n"
                data_linux += f"\"{get_fastboot()}\" -s {device_id} flash vendor_kernel_boot \"{vendor_kernel_boot_to_flash}\"\n"
            elif selected_radio_index == 1:
                # inactive slot
                data_win += "echo Flashing vendor_kernel_boot partition to inactive slot ... \n"
                data_win += f"\"{get_fastboot()}\" -s {device_id} --slot other flash vendor_kernel_boot \"{vendor_kernel_boot_to_flash}\"\n"

                data_linux += "echo Flashing vendor_kernel_boot partition to inactive slot ... \n"
                data_linux += f"\"{get_fastboot()}\" -s {device_id} --slot other flash vendor_kernel_boot \"{vendor_kernel_boot_to_flash}\"\n"
            if selected_radio_index == 2:
                # both slots
                data_win += "echo Flashing vendor_kernel_boot partition to active slot ... \n"
                data_win += f"\"{get_fastboot()}\" -s {device_id} flash vendor_kernel_boot \"{vendor_kernel_boot_to_flash}\"\n"
                data_win += "echo Flashing vendor_kernel_boot partition to inactive slot ... \n"
                data_win += f"\"{get_fastboot()}\" -s {device_id} --slot other flash vendor_kernel_boot \"{vendor_kernel_boot_to_flash}\"\n"

                data_linux += "echo Flashing vendor_kernel_boot partition to active slot ... \n"
                data_linux += f"\"{get_fastboot()}\" -s {device_id} flash vendor_kernel_boot \"{vendor_kernel_boot_to_flash}\"\n"
                data_linux += "echo Flashing vendor_kernel_boot partition to inactive slot ... \n"
                data_linux += f"\"{get_fastboot()}\" -s {device_id} --slot other flash vendor_kernel_boot \"{vendor_kernel_boot_to_flash}\"\n"
            if selected_radio_index == 3:
                # both slots
                data_win += "echo Flashing vendor_kernel_boot partition to active slot ... \n"
                data_win += f"\"{get_fastboot()}\" -s {device_id} flash vendor_kernel_boot \"{vendor_kernel_boot_to_flash}\"\n"
                data_win += "echo Flashing vendor_kernel_boot partition to inactive slot ... \n"
                data_win += f"\"{get_fastboot()}\" -s {device_id} --slot other flash vendor_kernel_boot \"{vendor_kernel_boot_to_flash}\"\n"

                data_linux += "echo Flashing vendor_kernel_boot partition to active slot ... \n"
                data_linux += f"\"{get_fastboot()}\" -s {device_id} flash vendor_kernel_boot \"{vendor_kernel_boot_to_flash}\"\n"
                data_linux += "echo Flashing vendor_kernel_boot partition to inactive slot ... \n"
                data_linux += f"\"{get_fastboot()}\" -s {device_id} --slot other flash vendor_kernel_boot \"{vendor_kernel_boot_to_flash}\"\n"
            data_win += "\n"
            data_linux += "\n"

    # save the scripts
    f_win.write(data_win)
    f_win.close()
    f_linux.write(data_linux)
    f_linux.close()

    # make the sh script executable
    if sys.platform != "win32":
        data = data_linux
        flash_pf_file = flash_pf_file_linux
        theCmd = f"chmod 755 \"{flash_pf_file_linux}\""
        debug(theCmd)
        res = run_shell(theCmd)
        if res and isinstance(res, subprocess.CompletedProcess):
            debug(f"Return Code: {res.returncode}")
            debug(f"Stdout: {res.stdout}")
            debug(f"Stderr: {res.stderr}")
            if res.returncode != 0:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not set the permissions on {flash_pf_file_linux}")
                print("Aborting ...\n")
                puml(":Could not set the permissions on flash script;<<#red>>\n}\n")
                return -1
        else:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not set the permissions on {flash_pf_file_linux}")
            print("Aborting ...\n")
            puml(":Could not set the permissions on flash script;<<#red>>\n}\n")
            return -1
    else:
        data = data_win
        flash_pf_file = flash_pf_file_win

    title = _("Live Boot - Confirm Flash") if option == 'Live' else _("Flash Boot - Confirm Flash")
    message = _("\nNote: Pressing OK button will invoke a script that will utilize\n")
    message += _("fastboot commands, this could possibly take a long time and PixelFlasher\n")
    message += _("will appear frozen. PLEASE BE PATIENT. \n")
    message += _("In case it takes excessively long, it could possibly be due to improper or\n")
    message += _("faulty fastboot drivers.\n")
    message += _("In such cases, killing the fastboot process will resume to normalcy.\n\n")
    message += _("Do you want to continue to flash with the above options?\n")
    message += _("You can also choose to edit the script before continuing,\nin case you want to customize it.(Only choose this if you know what you are doing)\n\n")
    message += _("Press OK to continue or CANCEL to abort.\n")
    print(f"\n*** Dialog ***\n{message}\n______________\n")
    print(f"The script content that will be executed:")
    print(f"___________________________________________________\n{data}")
    print("___________________________________________________\n")
    puml(":Dialog;\n", True)
    puml(f"note right\n{message}\nend note\n")
    puml(":Script;\n")
    puml(f"note right\nFlash Script\n====\n{data}\nend note\n")
    try:
        dlg = MessageBoxEx(
            parent=None,
            title=title,
            message=message,
            button_texts=[_("OK"), _("Edit script before continuing"), _("Cancel")],
            default_button=1,
            disable_buttons=None,
            is_md=False,
            size=(800, 600),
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
            geometry_key="msg_live_boot_confirm" if option == 'Live' else "msg_flash_boot_confirm",
        )
        result = dlg.ShowModal()
        dlg.Destroy()
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error.")
        traceback.print_exc()

    if result == 1: # OK
        print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Ok.")
        puml(":User Pressed OK;\n")
        # continue flashing
    elif result == 2: # Edit
        print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Edit Script.")
        puml(":User Pressed Edit Script;<<#pink>>\n")
        dlg = FileEditor(self, flash_pf_file, "batch", width=1500, height=600, geometry_key="file_editor_boot_script")
        result = dlg.ShowModal()
        dlg.Destroy()
        if result == wx.ID_OK:
            # get the contents of modified flash_pf_file
            with open(flash_pf_file, 'r', encoding='ISO-8859-1', errors="replace") as f:
                contents = f.read()
            print(f"\nflash_boot file has been modified!")
            print(f"The modified script content that will be executed:")
            print(f"___________________________________________________\n{contents}")
            print("___________________________________________________\n")
            puml(f"note right\nModified Script\n====\n{contents}\nend note\n")
            # continue flashing
        else:
            print("User cancelled editing flash_boot file.")
            puml(f"note right\nCancelled and Aborted\nend note\n")
            return -1
    elif result == 3: # Cancel
        print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Cancel.")
        print("Aborting ...\n")
        puml(":User Pressed Cancel;<<#pink>>\n}\n")
        return -1

    # reboot to bootloader if needed
    mode = device.get_device_state()
    if mode in ['adb', 'recovery', 'sideload'] and get_adb():
        self.refresh_device(device_id)
        device = get_phone()
        if device:
            res = device.reboot_bootloader()
            if res == 0:
                mode = "fastboot"
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to bootloader")
                self.clear_device_selection()
                bootloader_issue_message()
        else:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unable to detect the device, aborting ...\n")
            puml(f"note right\nERROR: Unable to detect the device, aborting...\nend note\n")
            puml("}\n")
            self.clear_device_selection()
            return -1

    done_flashing = False
    startFlash: float = 0.0
    endFlash: float = 0.0
    if mode == 'fastboot' and get_fastboot():
        # Check for bootloader unlocked
        if self.config.check_for_bootloader_unlocked:
            res = is_device_unlocked(self, device)
            if res == -1:
                # Device is not detected
                print("Aborting ...\n")
                puml(":Device is not detected;<<#red>>\n}\n")
                self.toast(_("Flash action"), _("❌ Device is not detected."))
                return -1
            elif res == 0:
                self.toast(_("Flash action"), _("❌ Bootloader is locked, cannot flash."))
                dlg = MessageBoxEx(
                    parent=None,
                    title=_("Error"),
                    message=_("Your bootloader is locked or you haven't granted su permissions to shell process.\nDo you want to proceed regardless?"),
                    button_texts=[_("Yes"), _("No")],
                    default_button=2,
                    disable_buttons=None,
                    is_md=False,
                    size=(800, 600),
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
                    geometry_key="msg_boot_bootloader_locked",
                )
                result = dlg.ShowModal()
                dlg.Destroy()
                if result != 1:
                    print(f"\nℹ️ {datetime.now():%Y-%m-%d %H:%M:%S} User chose not to proceed.")
                    print("Aborting ...\n")
                    puml(":Bootloader is locked, can't flash;<<#red>>\n}\n")
                    return -1
                else:
                    print("❌ Bootloader is locked, but user chose to proceed ...")
            else:
                print("✅ Bootloader is unlocked, continuing ...")
        else:
            print("⚠️ Skipping bootloader unlock check ...")

        startFlash = time.time()

        # -------------------------------------------------------------------------
        # Run the script
        # -------------------------------------------------------------------------
        print(f"\nℹ️ {datetime.now():%Y-%m-%d %H:%M:%S} Flashing boot: {device_id} ...")
        puml(f":Flashing boot: {device_id};\n", True)
        theCmd = flash_pf_file
        theCmd = f"\"{theCmd}\""
        debug(theCmd)
        res = run_shell2(theCmd, encoding=get_batch_encoding(cp), chcp=cp)
        if res and isinstance(res, subprocess.CompletedProcess):
            debug(f"Return Code: {res.returncode}")
            debug(f"Stdout: {res.stdout}")
            debug(f"Stderr: {res.stderr}")
            if res.returncode != 0:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while running flash boot script.")
                print("Aborting ...\n")
                puml(":Encountered an error while running flash script.;<<#red>>\n}\n")
                self.toast(_("Flash action"), _("❌ Encountered an error while running the flash boot script."))
                return -1
        else:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while running flash boot script.")
            print("Aborting ...\n")
            puml(":Encountered an error while running flash script.;<<#red>>\n}\n")
            self.toast(_("Flash action"), _("❌ Encountered an error while running the flash boot script."))
            return -1
        print(f"{datetime.now():%Y-%m-%d %H:%M:%S} Done flash boot script execution!")
        puml(f":Done flash bootscript execution;\n", True)

        endFlash = time.time()
        print(f"Flashing elapsed time: {math.ceil(endFlash - startFlash)} seconds")
        print("------------------------------------------------------------------------------\n")
        done_flashing = True
        if option == 'Live':
            res = device.adb_wait_for(timeout=60, wait_for='device')
            update_phones(device.id)
            self.refresh_device(device_id)
            message_after_flashing()
            return
        elif option == 'Flash' and checkbox_values2 and not checkbox_values2[0]:
            puml(":Reboot to System;\n")
            device.reboot_system()
    else:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Device: {device.id} not in bootloader mode.")
        print(f"{datetime.now():%Y-%m-%d %H:%M:%S} Aborting ...\n")
        puml(":Device is not in bootloader mode;<<#red>>\n}\n")

    puml(f":End {option} Boot;<<#cee7ee>>\n", True)
    if done_flashing:
        puml(f"note right:Flashing elapsed time: {math.ceil(endFlash - startFlash)} seconds\n")
    puml("}\n")
    self.refresh_device(device_id)
    message_after_flashing()
    return


# ============================================================================
#                               Function flash_phone
# ============================================================================
def flash_phone(self):
    cwd = os.getcwd()
    try:
        # 1 Do the necessary validations
        # 2 Prepare the necessary script contents
        # 3 Put the device in the correct state (bootloader / sideload / fastbootd)
        # 4 Run the script
        # 5 Finish up Do the additional checks and flashing / rebooting

        puml(":Flash Firmware;<<#cyan>>\n", True)
        puml("partition \"**Flash Firmware**\" {\n")

        # -------------------------------------------------------------------------
        # 1 Do the necessary validations
        # -------------------------------------------------------------------------
        # check for platform tools
        if not get_adb():
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Android Platform Tools must be set.\n")
            puml(":Android Platform Tools is not set;<<#red>>\n}\n")
            self.toast(_("Flash action"), _("❌ Android Platform Tools is not set."))
            return -1

        # check for device
        device = get_phone(True)
        if not device:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: You must first select a valid adb device.")
            puml(":Valid device is not selected;<<#red>>\n}\n")
            self.toast(_("Flash action"), _("❌ Valid device is not selected."))
            return -1
        device_id = device.id

        # check for boot selection except for custom flash
        boot = None
        if self.config.flash_mode != 'customFlash':
            boot = get_boot()
            if not boot:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: You must first select boot file.")
                puml(":boot is not selected;<<#red>>\n}\n")
                self.toast(_("Flash action"), _("❌ boot is not selected."))
                return -1

        # Check if we're flashing older OTA
        if self.config.flash_mode == 'OTA':
            assert boot is not None
            print("Checking OTA version against the currently installed firmware.")
            print(f"Firmware ID:                  {get_firmware_id()}")
            print(f"Currently installed firmware: {device.build}")
            pattern1 = r'(?:.*)-(?:.*)-(?:.*)\.(\d{6})\.(?:.*)'
            pattern2 = r'(?:.*)\.(\d{6})\.(?:.*)'
            match1 = re.search(pattern1, get_firmware_id() or '')
            match2 = re.search(pattern2, device.build)
            if match1 and match2:
                number1 = int(match1.group(1))
                number2 = int(match2.group(1))
                if boot.spl:
                    boot_spl_date = datetime.strptime(boot.spl, "%Y-%m-%d")
                    boot_spl_formatted = int(boot_spl_date.strftime("%y%m%d"))
                else:
                    boot_spl_formatted = 99999999
                print(f"OTA date:                     {number1}")
                print(f"Current firmware date:        {number2}")
                print(f"Target SPL:                   {boot_spl_formatted}")
                print(f"Target Fingerprint:           {boot.fingerprint}\n")
                if number1 < number2 and boot_spl_formatted < number2:
                    message_en = "You can only sideload OTA that is equal or higher than the currently installed version.\n"
                    message_en += "Alternatively, you can flash the full firmware image (with wipe data) to downgrade.\n\n"
                    message_en += "If you still want to proceed, Click YES to accept and continue. or NO to Abort.\n"
                    message = _("You can only sideload OTA that is equal or higher than the currently installed version.\n")
                    message += _("Alternatively, you can flash the full firmware image (with wipe data) to downgrade.\n\n")
                    message += _("If you still want to proceed, Click YES to accept and continue. or NO to Abort.\n")
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: {message_en}")
                    puml(":You can only sideload OTA that is equal or higher than the currently installed version.;<<#red>>\n}\n")
                    dlg = wx.MessageDialog(None, message, _("Confirm"),wx.YES_NO | wx.ICON_EXCLAMATION)
                    result = dlg.ShowModal()
                    if result != wx.ID_YES:
                        print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User canceled patching.")
                        puml(":User cancelled patching;<<#pink>>\n}\n")
                        return -1
                    else:
                        print("User accepted to proceed.")

        # confirm for wipe data
        wipe_flag = False
        if self.config.flash_mode == 'wipeData':
            print("Flash Mode: Wipe Data")
            puml(f":Flash Mode: Wipe Data;\n")
            dlg = wx.MessageDialog(None, _("You have selected to WIPE data\nAre you sure want to continue?"), _("Wipe Data"), wx.YES_NO | wx.ICON_EXCLAMATION)
            puml(f"note right\nDialog\n====\nYou have selected to WIPE data\nAre you sure want to continue?\nend note\n")
            result = dlg.ShowModal()
            if result != wx.ID_YES:
                print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User canceled flashing.")
                puml(":User cancelled flashing;<<#pink>>\n}\n")
                return -1
            self.toast(_("Flash action"), _("✅ Wipe Data is accepted."))
            wipe_flag = True
        # confirm for wipe flag
        if self.config.advanced_options and self.wipe:
            print("Flash Option: Wipe")
            dlg = wx.MessageDialog(None, _("You have selected the flash option: Wipe\nThis will wipe your data\nAre you sure want to continue?"), _("Flash option: Wipe"), wx.YES_NO | wx.ICON_EXCLAMATION)
            puml(f"note right\nDialog\n====\nYou have selected the flash option: Wipe\nThis will wipe your data\nAre you sure want to continue?\nend note\n")
            result = dlg.ShowModal()
            if result != wx.ID_YES:
                print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User canceled flashing.")
                puml(":User cancelled flashing;<<#pink>>\n}\n")
                return -1
            self.toast(_("Flash action"), _("✅ Wipe is accepted."))
            wipe_flag = True
        # confirm for force flag
        elif self.config.advanced_options and self.config.fastboot_force and self.config.flash_mode != 'OTA':
            print("Flash Option: Force")
            dlg = wx.MessageDialog(None, _("You have selected the flash option: Force\nThis will wipe your data\nAre you sure want to continue?"), _("Flash option: Force"), wx.YES_NO | wx.ICON_EXCLAMATION)
            puml(f"note right\nDialog\n====\nYou have selected the flash option: Force\nThis will wipe your data\nAre you sure want to continue?\nend note\n")
            result = dlg.ShowModal()
            if result != wx.ID_YES:
                print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User canceled flashing.")
                puml(":User cancelled flashing;<<#pink>>\n}\n")
                return -1
            self.toast(_("Flash action"), _("✅ Force flag is accepted."))
        # confirm for both slots flash
        if self.config.flash_both_slots and self.config.flash_mode != 'OTA':
            print("Flash Option: Flash to both slots")
            dlg = wx.MessageDialog(None, _("You have selected the flash option: Flash to both slots\nPlease make sure your device is not subject to ARB concerns.\nAre you sure want to continue?"), _("Flash option: Flash to both slots"), wx.YES_NO | wx.ICON_EXCLAMATION)
            puml(f"note right\nDialog\n====\nYou have selected the flash option: Flash to both slots\nPlease make sure your device is not subject to ARB concerns.\nAre you sure want to continue?\nend note\n")
            result = dlg.ShowModal()
            if result != wx.ID_YES:
                print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User canceled flashing.")
                puml(":User cancelled flashing;<<#pink>>\n}\n")
                return -1
            self.toast(_("Flash action"), _("✅ Flash to both slots is accepted."))

        # set some variables
        slot_before_flash = device.active_slot
        config_path = get_config_path()
        factory_images = os.path.join(config_path, 'factory_images')
        package_sig = ''

        if self.config.advanced_options and self.config.flash_mode == 'customFlash':
            package_dir_full = os.path.join(config_path, 'tmp')
        else:
            # check for package selection
            package_sig = get_firmware_id()
            if not package_sig:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: You must first select a OTA or factory firmware file.")
                puml(":Factory OTA or firmware is not selected;<<#red>>\n}\n")
                self.toast(_("Flash action"), _("❌ Full OTA or factory image must be selected."))
                return -1

            if self.config.check_for_disk_space and not self.config.firmware_is_ota:
                image_zip_path = os.path.join(factory_images, package_sig, f"image-{package_sig}.zip")
                try:
                    with zipfile.ZipFile(image_zip_path) as image_zip:
                        image_size = sum(item.file_size for item in image_zip.infolist())

                    required_space = image_size * 1.05
                    space_locations = [
                        (tempfile.gettempdir(), shutil.disk_usage(tempfile.gettempdir()).free),
                        (config_path, shutil.disk_usage(config_path).free),
                    ]
                    low_space_locations = [
                        path for path, free_space in space_locations
                        if free_space * 0.8 < required_space
                    ]
                    if low_space_locations:
                        image_size_gb = image_size / (1024 ** 3)
                        required_space_gb = required_space / (1024 ** 3)
                        locations = "\n".join(
                            f"- {path}: {shutil.disk_usage(path).free / (1024 ** 3):.2f} GB available"
                            for path in low_space_locations
                        )
                        message = _(
                            "The selected factory image contains %(image_size).2f GB of image data and may need "
                            "%(required_space).2f GB of temporary space, including 5%% headroom.\n"
                            "Only 80%% of available disk space is counted to account for user quotas.\n\n"
                            "Insufficient space may cause the flash to fail and leave the device partially updated.\n\n"
                            "Continue anyway?"
                        ) % {
                            'image_size': image_size_gb,
                            'required_space': required_space_gb,
                        }
                        message += f"\n\n{locations}"
                        print(f"\n⚠️ {datetime.now():%Y-%m-%d %H:%M:%S} WARNING: {message}")
                        puml(":Insufficient disk space for factory image;<<#orange>>\n")
                        dlg = wx.MessageDialog(
                            None, message, _("Low disk space"),
                            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING,
                        )
                        result = dlg.ShowModal()
                        if result != wx.ID_YES:
                            print("User aborted due to low disk space.\n")
                            puml(":User aborted due to low disk space;<<#pink>>\n}\n")
                            return -1
                        print("User chose to continue despite low disk space.")
                        puml(":User chose to continue despite low disk space;<<#orange>>\n")
                except (OSError, zipfile.BadZipFile) as e:
                    debug(f"Unable to estimate factory image temporary space from {image_zip_path}: {e}")

            # check for bootloader rollback protection issue on 'raven', 'oriole', 'bluejay'
            if (
                get_firmware_model() in ['raven', 'oriole', 'bluejay']
                and device.api_level
                and int(device.api_level) < 33
                and not (self.config.advanced_options and self.config.flash_both_slots)
            ):
                title = _("Tensor device not on Android 13 or higher")
                message_en =  "WARNING: Your phone OS version is lower than Android 13.\n\n"
                message_en += "If you are upgrading to Android 13 or newer,\n"
                message_en += "make sure you at least flash the bootloader to both slots.\n"
                message_en += "The Android 13 update for Pixel 6, Pixel 6 Pro, and the Pixel 6a contains\n"
                message_en += "a bootloader update that increments the anti-roll back version for the bootloader.\n"
                message_en += "This prevents the device from rolling back to previous vulnerable versions of the bootloader.\n"
                message_en += "After flashing an Android 13 build on these devices\n"
                message_en += "you will not be able to flash and boot older Android 12 builds.\n\n"
                message_en += "Selecting the option 'Flash to both slots'\n"
                message_en += "Will take care of that.\n\n"
                message_en += "Click OK to continue as is.\n"
                message_en += "or Hit CANCEL to abort and change options."
                message =  _("WARNING: Your phone OS version is lower than Android 13.\n\n")
                message += _("If you are upgrading to Android 13 or newer,\n")
                message += _("make sure you at least flash the bootloader to both slots.\n")
                message += _("The Android 13 update for Pixel 6, Pixel 6 Pro, and the Pixel 6a contains\n")
                message += _("a bootloader update that increments the anti-roll back version for the bootloader.\n")
                message += _("This prevents the device from rolling back to previous vulnerable versions of the bootloader.\n")
                message += _("After flashing an Android 13 build on these devices\n")
                message += _("you will not be able to flash and boot older Android 12 builds.\n\n")
                message += _("Selecting the option 'Flash to both slots'\n")
                message += _("Will take care of that.\n\n")
                message += _("Click OK to continue as is.\n")
                message += _("or Hit CANCEL to abort and change options.")
                puml(":API < 33 and device is Tensor;\n")
                puml(f"note right\nDialog\n====\n{message_en}\nend note\n")
                print(f"\n*** Dialog ***\n{message_en}\n______________\n")
                dlg = wx.MessageDialog(None, message, title, wx.CANCEL | wx.OK | wx.ICON_EXCLAMATION)
                result = dlg.ShowModal()
                if result == wx.ID_OK:
                    print("User pressed ok.")
                    puml(":User Pressed OK;\n")
                    self.toast(_("Flash action"), _("✅ Anti rollback warning acknowledged and bypassed."))
                else:
                    print("User pressed cancel.")
                    print("Aborting ...\n")
                    puml(":User Pressed Cancel to abort;<<#pink>>\n}\n")
                    return -1

            package_dir_full = os.path.join(factory_images, package_sig)
            metadata_cache_key = _bootloader_metadata_cache_key(package_dir_full)
            if metadata_cache_key not in _bootloader_metadata_processed_this_session:
                if _report_saved_bootloader_metadata(package_dir_full):
                    _bootloader_metadata_processed_this_session.add(metadata_cache_key)

        message = ''

        # -------------------------------------------------------------------------
        # 2 Prepare the necessary script contents
        # -------------------------------------------------------------------------
        # if advanced options is set, and we have flash options ...
        fastboot_options = ''
        fastboot_options2 = ''
        sideload_options = ''
        image_mode = None
        if self.config.advanced_options:
            if self.config.flash_both_slots:
                fastboot_options += '--slot all '
            if self.config.disable_verity:
                fastboot_options += '--disable-verity '
                fastboot_options2 += '--disable-verity '
                sideload_options += '--disable-verity '
            if self.config.disable_verification:
                fastboot_options += '--disable-verification '
                fastboot_options2 += '--disable-verification '
                sideload_options += '--disable-verification '
            if self.config.fastboot_verbose:
                fastboot_options += '--verbose '
                fastboot_options2 += '--verbose '
                sideload_options += '--verbose '
            if self.config.fastboot_force:
                fastboot_options2 += '--force '
            if self.config.flash_mode == 'OTA':
                fastboot_options = sideload_options
            image_mode = get_image_mode()
            if (
                self.config.flash_mode == 'customFlash'
                and image_mode != 'SIDELOAD'
                and not (image_mode == 'boot' and self.live_boot_radio_button.Value)
            ):
                if self.config.flash_both_slots:
                    selected_slots = ('a', 'b')
                elif self.config.flash_to_inactive_slot:
                    inactive_slot = device.inactive_slot
                    selected_slots = (inactive_slot,) if inactive_slot in ('a', 'b') else ()
                elif device.active_slot in ('a', 'b'):
                    selected_slots = (device.active_slot,)
                else:
                    selected_slots = ()

                if image_mode in ('boot', 'init_boot', 'vendor_boot', 'vendor_kernel_boot'):
                    if not _confirm_security_patch_mismatch(
                        device,
                        {image_mode: get_image_path()},
                        {image_mode: selected_slots},
                    ):
                        return -1
                elif image_mode == 'image' and get_image_path():
                    with tempfile.TemporaryDirectory() as image_temp_dir:
                        partition_images = _extract_known_partition_images_from_zip(
                            get_image_path(), image_temp_dir
                        )
                        target_slots = {
                            partition: selected_slots for partition in partition_images
                        }
                        if not _confirm_security_patch_mismatch(
                            device, partition_images, target_slots
                        ):
                            return -1
            if (
                self.config.flash_mode == 'customFlash'
                and self.config.flash_both_slots
                and image_mode != 'SIDELOAD'
                and not (image_mode == 'boot' and self.live_boot_radio_button.Value)
            ):
                if image_mode == 'image':
                    partitions_to_flash = ('boot', 'init_boot', 'vendor_boot', 'vendor_kernel_boot')
                elif image_mode in ('boot', 'init_boot', 'vendor_boot', 'vendor_kernel_boot'):
                    partitions_to_flash = (image_mode,)
                else:
                    partitions_to_flash = ()
                if not _confirm_slot_partition_mismatch(device, partitions_to_flash):
                    return -1
            if self.config.flash_mode == 'customFlash' and image_mode == 'SIDELOAD':
                message += "   ATTENTION!           Flash Options Don\'t apply to Sideloading. (Except: No Reboot)\n"
                message = f"Custom Flash Options:   {self.config.advanced_options}\n"
            else:
                message = f"Custom Flash Options:   {self.config.advanced_options}\n"
                message += f"Disable Verity:         {self.config.disable_verity}\n"
                message += f"Disable Verification:   {self.config.disable_verification}\n"
                if self.config.flash_mode != 'OTA':
                    message += f"Flash Both Slots:       {self.config.flash_both_slots}\n"
                    message += f"Force:                  {self.config.fastboot_force}\n"
                message += f"Current Slot:           {device.active_slot}\n"
                message += f"Verbose Fastboot:       {self.config.fastboot_verbose}\n"
                message += f"Temporary Root:         {self.config.temporary_root}\n"
                message += f"No Reboot:              {self.config.no_reboot}\n"
                message += f"Wipe:                   {self.wipe}\n"
        if self.config.flash_mode != 'OTA':
            message += f"Flash To Inactive Slot: {self.config.flash_to_inactive_slot}\n"

        flash_pf_file_win = os.path.join(package_dir_full, "flash-pf.bat")
        flash_pf_file_linux = os.path.join(package_dir_full, "flash-pf.sh")
        cp = get_batch_code_page(self.config)
        if cp:
            first_line_win = f":: PixelFlasher encoding: {get_batch_encoding(cp)}\nchcp {cp} >nul\n@ECHO OFF\n"
        else:
            first_line_win = f":: PixelFlasher encoding: {get_batch_encoding(cp)}\n@ECHO OFF\n"
        first_line_linux = "#!/bin/sh\n"
        if self.config.advanced_options and self.config.flash_mode == 'customFlash':
            version_sig_win = f":: This is a generated file by PixelFlasher v{VERSION}\n:: cd {escape_batch_comment(package_dir_full)}\n:: Android Platform Tools Version: {get_sdk_version()}\n:: Device is rooted: {device.rooted}\n\n"
            version_sig_linux = f"# This is a generated file by PixelFlasher v{VERSION}\n# cd {package_dir_full}\n# Android Platform Tools Version: {get_sdk_version()}\n\n"
        else:
            assert boot is not None
            version_sig_win = f":: This is a generated file by PixelFlasher v{VERSION}\n:: cd {escape_batch_comment(package_dir_full)}\n:: pf_boot.img: {escape_batch_comment(boot.boot_path)}\n:: Android Platform Tools Version: {get_sdk_version()}\n:: Device is rooted: {device.rooted}\n\n"
            version_sig_linux = f"# This is a generated file by PixelFlasher v{VERSION}\n# cd {package_dir_full}\n# pf_boot.img: {boot.boot_path}\n# Android Platform Tools Version: {get_sdk_version()}\n\n"

        # delete previous flash-pf.bat file if it exists
        if os.path.exists(flash_pf_file_win):
            os.remove(flash_pf_file_win)

        # delete previous flash-pf.sh file if it exists
        if os.path.exists(flash_pf_file_linux):
            os.remove(flash_pf_file_linux)

        data_win = ''
        data_linux = ''
        batch_environment = {}

        #-------------------------------
        # if we are in custom Flash mode
        #-------------------------------
        if self.config.advanced_options and self.config.flash_mode == 'customFlash':
            if self.config.flash_to_inactive_slot:
                fastboot_options += '--slot other '
            if image_mode and get_image_path():
                title = _("Advanced Flash Options")
                # create flash-pf.bat based on the custom options.
                f_win = open_batch_file(flash_pf_file_win.strip(), cp)
                f_linux = open(flash_pf_file_linux.strip(), "w", encoding="ISO-8859-1", errors="replace")
                data_win = first_line_win
                data_linux = first_line_linux
                data_win += r'PATH=%PATH%;"%SYSTEMROOT%\System32"' + "\n\n"
                # Sideload
                if image_mode == 'SIDELOAD':
                    msg  = "\nADB Sideload:           "
                    batch_environment = {}
                    batch_adb = register_batch_path(get_adb(), batch_environment, "PF_ADB_PATH")
                    batch_image = register_batch_path(get_image_path(), batch_environment, "PF_IMAGE_PATH")
                    data_win += f"\"{batch_adb}\" -s {device_id} sideload \"{batch_image}\"\n"
                    data_win += "if errorlevel 1 (\n"
                    data_win += "    echo Error: The sideload command encountered an error, aborting ...\n"
                    data_win += "    echo You should manually reboot to system if necessary.\n"
                    data_win += "    exit/b 1\n"
                    data_win += ")\n"

                    data_linux += f"\"{get_adb()}\" -s {device_id} sideload \"{get_image_path()}\"\n"
                    data_linux += "if [ $? -ne 0 ]; then\n"
                    data_linux += "    echo Error: The sideload command encountered an error, aborting ...\n"
                    data_linux += "    echo You should manually reboot to system if necessary.\n"
                    data_linux += "    exit 1\n"
                    data_linux += "fi\n"
                else:
                    data_win += version_sig_win
                    data_linux += version_sig_linux
                    if image_mode == 'image':
                        action = "update"
                        msg  = f"\nFlash {image_mode:<18}"
                    elif image_mode == 'boot' and self.live_boot_radio_button.Value:
                        action = "boot"
                        msg  = "\nLive Boot to:           "
                        if has_init_boot(device.hardware):
                            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Live booting Pixel 7 or newer are not supported.")
                            puml(":Live booting Pixel 7 or newer are not supported;<<#orange>>\n}\n")
                            self.toast(_("Flash action"), _("⚠️ Live booting Pixel 7 or newer devices is not supported."))
                            # return -1
                    else:
                        action = f"flash {image_mode}"
                        msg  = f"\nFlash {image_mode:<18}"
                    data_tmp = f"\"{get_fastboot()}\" -s {device_id} {fastboot_options} {action} \"{get_image_path()}\"\n"
                    data_win += data_tmp
                    data_linux += data_tmp

                f_win.write(data_win)
                f_win.close()
                f_linux.write(data_linux)
                f_linux.close()
                message += f"{msg}{get_image_path()}\n\n"
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: No image file is selected.")
                puml(":Image file is not selected;<<#red>>\n}\n")
                self.toast(_("Flash action"), _("❌ Image file is not selected."))
                return -1

        #---------------------------
        # do the standard flash mode
        #---------------------------
        else:
            assert boot is not None
            add_echo =''
            # check for boot file
            if not boot.boot_path or not os.path.exists(boot.boot_path):
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: boot file: {boot.boot_path} is not found.")
                print("Aborting ...\n")
                puml(":boot file is not found;<<#red>>\n}\n")
                self.toast(_("Flash action"), _("❌ Boot file is not found."))
                return -1
            else:
                # copy boot file to package directory, but first delete an old one to be sure
                pf = os.path.join(package_dir_full, "pf_boot.img")
                if os.path.exists(pf):
                    os.remove(pf)
                debug(f"Copying {boot.boot_path} to {pf}")
                shutil.copy(boot.boot_path, pf, follow_symlinks=True)
            if not os.path.exists(pf):
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} boot file: {pf} is not found.")
                print("Aborting ...\n")
                puml(":boot file is not found;<<#red>>\n}\n")
                self.toast(_("Flash action"), _("❌ Boot file is not found."))
                return -1

            # check for rom file (if not OTA)
            if self.config.show_custom_rom_options and self.config.custom_rom and self.config.advanced_options and self.config.flash_mode != 'OTA':
                if not os.path.exists(self.config.custom_rom_path):
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: ROM file: {self.config.custom_rom_path} is not found.")
                    print("Aborting ...\n")
                    puml(":ROM file is not found;<<#red>>\n}\n")
                    self.toast(_("Flash action"), _("❌ ROM file is not found."))
                    return -1
                else:
                    # copy ROM file to package directory, but first delete an old one to be sure
                    rom_file = ntpath.basename(self.config.custom_rom_path)
                    set_custom_rom_file(rom_file)
                    rom = os.path.join(package_dir_full, rom_file)
                    if os.path.exists(rom):
                        os.remove(rom)
                    debug(f"Copying {self.config.custom_rom_path} to {rom}")
                    shutil.copy(self.config.custom_rom_path, rom, follow_symlinks=True)
                if not os.path.exists(rom):
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ROM file: {rom} is not found.")
                    print("Aborting ...\n")
                    puml(":ROM file is not found;<<#red>>\n}\n")
                    self.toast(_("Flash action"), _("❌ ROM file is not found."))
                    return -1

            # Make sure Phone model matches firmware model
            if device.true_mode in ['adb', 'f.b'] and ((get_firmware_model() is None or get_firmware_model() == '') or not (len(device.hardware) >= 3 and device.hardware in get_firmware_model())):
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Android device model {device.hardware} does not match firmware Model {get_firmware_model()}")
                puml(f":Hardware does not match firmware;<<#orange>>\n")
                puml(f"note right\nAndroid device model {device.hardware}\nfirmware Model {get_firmware_model()}\nend note\n")

                title = _("Device / Firmware Mismatch")
                message_en =  f"ERROR: Your phone model is: {device.hardware}\n\n"
                message_en += f"The selected firmware is for: {get_firmware_model()}\n\n"
                message_en += "Unless you know what you are doing, if you continue flashing\n"
                message_en += "you risk bricking your device, proceed only if you are absolutely\n"
                message_en += "certain that this is what you want, you have been warned.\n\n"
                message_en += "Click OK to accept and continue.\n"
                message_en += "or Hit CANCEL to abort."
                message =  _("ERROR: Your phone model is: %s\n\n") % device.hardware
                message += _("The selected firmware is for: %s\n\n") % get_firmware_model()
                message += _("Unless you know what you are doing, if you continue flashing\n")
                message += _("you risk bricking your device, proceed only if you are absolutely\n")
                message += _("certain that this is what you want, you have been warned.\n\n")
                message += _("Click OK to accept and continue.\n")
                message += _("or Hit CANCEL to abort.")
                print(f"\n*** Dialog ***\n{message_en}\n______________\n")
                puml(":Dialog;\n")
                puml(f"note right\n{message_en}\nend note\n")
                dlg = wx.MessageDialog(None, message, title, wx.CANCEL | wx.OK | wx.ICON_EXCLAMATION)
                result = dlg.ShowModal()
                if result == wx.ID_OK:
                    print("User pressed ok.")
                    puml(":User Pressed OK;\n")
                    self.toast(_("Flash action"), _("✅ Device / Firmware mismatch acknowledged."))
                else:
                    print("User pressed cancel.")
                    print("Aborting ...\n")
                    puml(":User Pressed Cancel to abort;<<#pink>>\n}\n")
                    return -1

            # ----------
            # If OTA
            # ----------
            if self.config.flash_mode == 'OTA':
                assert boot is not None
                indent = "    "
                batch_environment = {}
                batch_adb = register_batch_path(get_adb(), batch_environment, "PF_ADB_PATH")
                batch_firmware = register_batch_path(self.config.firmware_path, batch_environment, "PF_FIRMWARE_PATH")
                data_win = f":: PixelFlasher encoding: {get_batch_encoding(cp)}\n@echo off\n"
                data_win += f"chcp {cp} >nul\n"
                data_win += f":: This is a generated file by PixelFlasher v{VERSION}\n"
                data_win += f":: cd {escape_batch_comment(package_dir_full)}\n"
                data_win += f":: pf_boot.img: {escape_batch_comment(boot.boot_path)}\n"
                data_win += f":: Android Platform Tools Version: {get_sdk_version()}\n"
                data_win += f":: Device is rooted: {device.rooted}\n\n"
                data_win += f"set \"ACTIVE_SLOT={device.active_slot}\"\n"
                data_win += f"set \"INACTIVE_SLOT={device.inactive_slot}\"\n"
                data_win += "echo Current active slot is:   [%ACTIVE_SLOT%]\n"
                data_win += "echo Current inactive slot is: [%INACTIVE_SLOT%]\n"
                data_win += f"\"{batch_adb}\" -s {device_id} sideload \"{batch_firmware}\"\n"
                data_win += "if errorlevel 1 (\n"
                data_win += "    echo Error: The sideload command encountered an error, aborting ...\n"
                data_win += "    echo You should manually reboot to system if necessary.\n"
                data_win += "    exit /b 1\n"
                data_win += ")\n"

                data_linux = f"# This is a generated file by PixelFlasher v{VERSION}\n"
                data_linux += f"# cd {package_dir_full}\n"
                data_linux += f"# pf_boot.img: {boot.boot_path}\n"
                data_linux += f"# Android Platform Tools Version: {get_sdk_version()}\n\n"
                data_linux += f"ACTIVE_SLOT=\"{device.active_slot}\"\n"
                data_linux += f"INACTIVE_SLOT=\"{device.inactive_slot}\"\n"
                data_linux += "echo Current active Slot is:   [$ACTIVE_SLOT]\n"
                data_linux += "echo Current inactive Slot is: [$INACTIVE_SLOT]\n"
                data_linux += f"\"{get_adb()}\" -s {device_id} sideload \"{self.config.firmware_path}\"\n"
                data_linux += "if [ $? -ne 0 ]; then\n"
                data_linux += "    echo Error: The sideload command encountered an error, aborting ...\n"
                data_linux += "    echo You should manually reboot to system if necessary.\n"
                data_linux += "    exit 1\n"
                data_linux += "fi\n"

            # ----------
            # If not OTA
            # ----------
            else:
                assert boot is not None
                indent = ""
                # Check if the patch file is made by Magisk Zygote64_32
                if "zygote64_32" in (boot.magisk_version or '').lower():
                    # Check we have Magisk Zygote64_32 rooted system already
                    warn = False
                    if device.rooted:
                        # Warn if current firmware is the same as the one being flashed and wipe is not selected.
                        if device.build.lower() in package_sig and not self.config.flash_mode == 'Wipe':
                            warn = True
                    elif not self.config.flash_mode == 'Wipe':
                        warn = True
                    if warn:
                        print(f"\n⚠️ {datetime.now():%Y-%m-%d %H:%M:%S} WARNING: Wipe is required.")
                        puml(":Error WARNING, wipe is required;<<#red>>\n")
                        # dialog to accept / abort
                        title = _("Wipe is required.")
                        buttons_text = [_("Continue Flashing (I know what I'm doing)"), _("Cancel (Recommended)")]
                        message = _('''
    The selected patch is created by [Magisk Zygote64_32](https://github.com/Namelesswonder/magisk-files).<br/>

    **PixelFlasher** detected a condition where a wipe is necessary to avoid bootloops.<br/>
    You can learn about it [here](https://xdaforums.com/t/magisk-magisk-zygote64_32-enabling-32-bit-support-for-apps.4521029/post-88504869
    ) and [here](https://xdaforums.com/t/magisk-magisk-zygote64_32-enabling-32-bit-support-for-apps.4521029/)<br/>

    You have not selected the **Wipe Data** option.<br/>

    It is strongly recommended that you Cancel and abort flashing, choose the **Wipe Data** option before continuing to flash.<br/>

    If you insist to continue, you can press the **Continue** button, otherwise please press the **Cancel** button.<br/>
    ''')
                        clean_message = message.replace("<br/>", "")
                        print(f"\n*** Dialog ***\n{clean_message}\n______________\n")
                        puml(":Dialog;\n", True)
                        puml(f"note right\n{clean_message}\nend note\n")
                        dlg = MessageBoxEx(
                            parent=self,
                            title=title,
                            message=message,
                            button_texts=buttons_text,
                            default_button=2,
                            disable_buttons=None,
                            is_md=True,
                            size=[700,400],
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
                            geometry_key="msg_flash_wipe_required",
                        )
                        result = dlg.ShowModal()
                        dlg.Destroy()
                        print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed {buttons_text[result -1]}")
                        puml(f":User Pressed {buttons_text[result - 1]};\n")
                        if result == 2:
                            puml("}\n")
                            print("Aborting ...\n")
                            return -1
                        wipe_flag = True

                # Process flash_all files
                flash_all_win32 = process_flash_all_file(os.path.join(package_dir_full, "flash-all.bat"))
                if (flash_all_win32 == 'ERROR'):
                    print("Make sure you have a supported firmware file.\nAborting ...\n")
                    puml(":Error processing flash_all.bat file;<<#red>>\n}\n")
                    return -1
                flash_all_linux = process_flash_all_file(os.path.join(package_dir_full, "flash-all.sh"))
                if (flash_all_linux == 'ERROR'):
                    print("Aborting ...\n")
                    puml(":Error processing flash_all.sh file;<<#red>>\n}\n")
                    return -1
                assert isinstance(flash_all_win32, list) and isinstance(flash_all_linux, list)
                s1 = ''
                s2 = ''
                for f in flash_all_win32:
                    if f.sync_line:
                        s1 += f"{f.sync_line}\n"
                for f in flash_all_linux:
                    if f.sync_line:
                        s2 += f"{f.sync_line}\n"
                # check to see if we have consistent linux / windows files
                if s1 != s2:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Found inconsistency between flash-all.bat and flash-all.sh files.")
                    puml(":Found an inconsistency between bat and sh files;<<#yellow>>\n")
                    debug(f"bat file:\n{s1}")
                    debug(f"\nsh file\n{s2}\n")

                if cp:
                    data_win = f"\nchcp {cp}\n"
                else:
                    data_win = ''
                if self.config.flash_mode == 'dryRun':
                    add_echo = 'echo '

                if sys.platform == "win32":
                    flash_all_file = flash_all_win32
                else:
                    flash_all_file = flash_all_linux
                sleep_line_win = ''
                sleep_line_linux = ''
                for f in flash_all_file:
                    if f.type == 'init':
                        data_win += f"{f.full_line}\n"
                        data_linux += f"{f.full_line}\n"
                        data_win += f":: This is a generated file by PixelFlasher v{VERSION}\n"
                        data_win += f":: cd {package_dir_full}\n"
                        data_win += f":: pf_boot.img: {boot.boot_path}\n"
                        data_win += f":: Android Platform Tools Version: {get_sdk_version()}\n"
                        data_win += f":: Device is rooted: {device.rooted}\n\n"

                        data_linux += f"# This is a generated file by PixelFlasher v{VERSION}\n"
                        data_linux += f"# cd {package_dir_full}\n"
                        data_linux += f"# pf_boot.img: {boot.boot_path}\n"
                        data_linux += f"# Android Platform Tools Version: {get_sdk_version()}\n\n"
                        if self.config.flash_to_inactive_slot:
                            data_tmp = "\necho Setting active slot to the other ...\n"
                            data_tmp += f"{add_echo}\"{get_fastboot()}\" -s {device_id} --set-active=other\n"
                            data_win += data_tmp
                            data_linux += data_tmp
                        continue
                    if f.type in ['sleep']:
                        sleep_line_win = f"{f.full_line}\n"
                        sleep_line_linux = f"{f.full_line}\n"
                        data_win += sleep_line_win
                        data_linux += sleep_line_linux
                        continue
                    if f.type in ['path']:
                        data_win += f"{f.full_line}\n"
                        data_linux += f"{f.full_line}\n"
                        continue
                    if f.action == 'reboot-bootloader':
                        data_tmp = f"\"{get_fastboot()}\" -s {device_id} {f.action} {f.arg1} {f.arg2}\n"
                        data_win += data_tmp
                        data_linux += data_tmp
                        continue
                    if f.action == 'flash':
                        data_tmp = f"{add_echo}\"{get_fastboot()}\" -s {device_id} {fastboot_options} {f.action} {f.arg1} {f.arg2}\n"
                        data_win += data_tmp
                        data_linux += data_tmp
                        continue
                    if f.action == '-w update':
                        action = '--skip-reboot update'
                        arg1 = f.arg1
                        if self.config.flash_mode == 'wipeData':
                            action = '--skip-reboot -w update'
                        if self.config.show_custom_rom_options and self.config.custom_rom and self.config.advanced_options:
                            arg1 = f"\"{get_custom_rom_file()}\""
                        data_tmp = f"{add_echo}\"{get_fastboot()}\" -s {device_id} {fastboot_options2} {action} {arg1}\n"
                        data_win += data_tmp
                        data_linux += data_tmp
                        # flash on each slot separately
                        # https://xdaforums.com/t/psa-do-not-try-to-boot-into-the-old-slot-after-updating-only-one-slot-to-android-13-unlocking-the-pixel-6-pro-bootloader-central-repository.4352027/post-87309913
                        if self.config.advanced_options and self.config.flash_both_slots:
                            data_tmp = "\necho Switching active slot to the other ...\n"
                            data_tmp += f"{add_echo}\"{get_fastboot()}\" -s {device_id} --set-active=other\n"
                            data_tmp += "\necho rebooting to bootloader ...\n"
                            data_tmp += f"{add_echo}\"{get_fastboot()}\" -s {device_id} reboot bootloader\n"
                            data_tmp += "\necho Sleeping 5-10 seconds ...\n"
                            data_win += data_tmp
                            data_linux += data_tmp
                            data_win += sleep_line_win
                            data_win += sleep_line_win
                            data_linux += sleep_line_linux
                            data_linux += sleep_line_linux
                            data_win += f"{add_echo}\"{get_fastboot()}\" -s {device_id} {fastboot_options2} {action} {arg1}\n"
                            data_linux += f"{add_echo}\"{get_fastboot()}\" -s {device_id} {fastboot_options2} {action} {arg1}\n"
                        # echo add testing of fastbootd mode if we are in dry run mode and sdk < 34
                        sdk_ver = extract_sdk_version(get_sdk_version())
                        sdk_major_version = int(sdk_ver.split('.')[0]) if sdk_ver else None
                        if self.config.flash_mode == 'dryRun' and sdk_major_version is not None and sdk_major_version < 34:
                            data_tmp = "\necho This is a test for fastbootd mode ...\n"
                            data_tmp += "echo This process will wait for fastbootd indefinitely until it responds ...\n"
                            data_tmp += "echo WARNING! if your device does not boot to fastbootd PixelFlasher will hang and you would have to kill it.. ...\n"
                            data_tmp += "echo rebooting to fastbootd ...\n"
                            data_tmp += f"\"{get_fastboot()}\" -s {device_id} reboot fastboot\n"
                            data_tmp += "\necho It looks like fastbootd worked.\n"
                            data_win += data_tmp
                            data_linux += data_tmp

            if sys.platform == "win32":
                fin = open_batch_file(flash_pf_file_win, cp, "wt")
                fin.write(data_win)
                fin.close()
            else:
                fin = open(flash_pf_file_linux, "wt", encoding="ISO-8859-1", errors="replace")
                fin.write(data_linux)
                fin.close()

            title = _("Flash Options")
            message = "%s%s \n" % (get_flash_settings(self), message)

        ota_logcat_launched = False
        skip_final_sleep = False

        # ============================================
        # Sub Function         launch_ota_merge_logcat
        # ============================================
        def launch_ota_merge_logcat(target_device=None):
            nonlocal ota_logcat_launched
            if ota_logcat_launched or self.config.flash_mode != 'OTA':
                return
            if target_device is None:
                target_device = Device(device_id, 'adb')
            if target_device.mode != 'adb':
                return
            ota_logcat_launched = True
            self.toast(_("⚠️ Wait for OTA Merging completion."), _("WARNING! Please wait for the OTA merging to complete.\nCheck the logcat window for the completion message.\nYou can close the logcat window when done."))
            print("\n===================================================================")
            print("  Opening logcat to show the merging of the OTA progress.")
            print("  Please wait until the merging is complete.")
            print("  When the merging is complete, you should see a message:")
            print("      ActionProcessor: finished ... ErrorCode::kSuccess")
            print("  You can close the logcat window when done.")
            print("  If logcat windows is closed before the merging is complete,")
            print("  (this can happen when you unlock the screen)")
            print("  you can open it again from PixelFlasher menu:")
            print("      Device | Logcat filter: update_engine")
            print("  If you get a blank logcat, this could happen, just play it safe")
            print("  and wait 10 minutes before you reboot again.")
            print("===================================================================\n")
            target_device.open_update_engine_logcat()

        # ============================================
        # Sub Function                refresh_and_done
        # ============================================
        def refresh_and_done(final_message=False, skip_sleep=False):
            # nonlocal device
            detected_mode = None
            if not skip_sleep:
                print(f"Waiting for device: {device_id} ...")
                puml(f":Waiting for device: {device_id};\n", True)
                detected_mode = wait_for_device_mode(
                    device_id,
                    timeout=10 if final_message else 5,
                    poll_interval=0.5,
                    update=True,
                )
            if (
                final_message
                and self.config.flash_mode == 'OTA'
                and not ota_logcat_launched
                and not self.config.no_reboot
            ):
                cur_phone = get_phone()
                if detected_mode == 'adb' or (cur_phone and cur_phone.mode == 'adb' and cur_phone.true_mode == 'adb'):
                    launch_ota_merge_logcat(Device(device_id, 'adb'))
            self.refresh_device(device_id)
            device = get_phone()
            ### Done
            endFlash = time.time()
            print(f"Flashing elapsed time: {math.ceil(endFlash - startFlash)} seconds")
            print("------------------------------------------------------------------------------\n")
            puml(":End Flashing;<<#cee7ee>>\n", True)
            puml(f"note right:Flash time: {math.ceil(endFlash - startFlash)} seconds;\n")
            self.toast(_("Flash action"), _("✅ Flashing elapsed time: %s seconds") % (math.ceil(endFlash - startFlash)))
            puml("}\n")
            os.chdir(cwd)
            # if we're sideloading OTA, we should open logcat to show the merging of the OTA
            if self.config.flash_mode == 'OTA' and not ota_logcat_launched:
                if device and device.mode == 'adb':
                    launch_ota_merge_logcat(device)
            if final_message:
                message_after_flashing()


        # ============================================
        # Sub Function     reboot_device_to_bootloader
        # ============================================
        def reboot_device_to_bootloader():
            nonlocal device
            if not device:
                device = get_phone(True)
            if device is None:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Can't reboot to bootloader because the device not detected.")
                print("Aborting ...\n")
                puml(":Can't reboot to bootloader because the device not detected;<<#red>>\n}\n")
                return -1
            # reboot to bootloader if flashing is necessary
            if self.config.disable_verity or self.config.disable_verification or self.config.flash_mode == 'customFlash' or (boot and not boot.is_stock_boot):
                # Check for bootloader unlocked
                res = is_device_unlocked(self, device)
                if res == -1:
                    # Device is not detected
                    print("Aborting ...\n")
                    puml(":Device is not detected;<<#red>>\n}\n")
                    self.toast(_("Flash action"), _("❌ Device is not detected."))
                    return -1
                elif res == 0:
                    self.toast(_("Flash action"), _("❌ Bootloader is locked, cannot flash."))
                    dlg = wx.MessageDialog(None, _("Your bootloader is locked or you haven't granted su permissions to shell process.\nDo you want to proceed regardless?"), _("Error"), wx.YES_NO | wx.ICON_ERROR)
                    result = dlg.ShowModal()
                    if result != wx.ID_YES:
                        print(f"\nℹ️ {datetime.now():%Y-%m-%d %H:%M:%S} User chose not to proceed.")
                        print("Aborting ...\n")
                        puml(":Bootloader is locked, can't flash;<<#red>>\n}\n")
                        return -1
                    else:
                        print("❌ Bootloader is locked, but user chose to proceed ...")
                else:
                    print("✅ Bootloader is unlocked, continuing ...")

                res = device.reboot_bootloader(fastboot_included = True)
                if res is None or res == -1:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to bootloader")
                    self.clear_device_selection()
                    print("Aborting ...\n")
                    puml(":Encountered an error while rebooting to bootloader;<<#red>>\n}\n")
                    self.toast(_("Flash action"), _("❌ Encountered an error while rebooting to bootloader."))
                    bootloader_issue_message()
                    refresh_and_done()
                    return -1
                self.refresh_device(device_id)
                device = get_phone()
                return 0
            else:
                return 1

        #----------------------------------------
        # common part for package or custom flash
        #----------------------------------------
        # make the sh script executable
        if sys.platform != "win32":
            flash_pf_file = flash_pf_file_linux
            data = data_linux
            theCmd = f"chmod 755 \"{flash_pf_file_linux}\""
            debug(theCmd)
            res = run_shell(theCmd)
            if res and isinstance(res, subprocess.CompletedProcess):
                debug(f"Return Code: {res.returncode}")
                debug(f"Stdout: {res.stdout}")
                debug(f"Stderr: {res.stderr}")
                if res.returncode != 0:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not set the permissions on {flash_pf_file_linux}")
                    print("Aborting ...\n")
                    puml(":Could not set the permissions on flash script;<<#red>>\n}\n")
                    return -1
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not set the permissions on {flash_pf_file_linux}")
                print("Aborting ...\n")
                puml(":Could not set the permissions on flash script;<<#red>>\n}\n")
                return -1
        else:
            flash_pf_file = flash_pf_file_win
            data = data_win

        message += _("\nNote: Pressing OK button will invoke a script that will utilize\n")
        if self.config.advanced_options and self.config.flash_mode == 'customFlash' and image_mode == 'SIDELOAD':
            message += _("adb command, this could possibly take a long time and PixelFlasher\n")
            message += _("will appear frozen. PLEASE BE PATIENT and don't interrupt the process.\n\n")
        else:
            message += _("fastboot commands, this could possibly take a long time and PixelFlasher\n")
            message += _("will appear frozen. PLEASE BE PATIENT. \n")
            message += _("In case it takes excessively long, it could possibly be due to improper or\n")
            message += _("faulty fastboot drivers.\n")
            message += _("In such cases, killing the fastboot process will resume to normalcy.\n\n")
        message += _("Do you want to continue to flash with the above options?\n")
        message += _("You can also choose to edit the script before continuing,\nin case you want to customize it.(Only choose this if you know what you are doing)\n\n")
        message += _("Press OK to continue or CANCEL to abort.\n")
        print(f"\n*** Dialog ***\n{message}\n______________\n")
        print(f"The script content that will be executed:")
        print(f"___________________________________________________\n{data}")
        print("___________________________________________________\n")
        puml(":Dialog;\n", True)
        puml(f"note right\n{message}\nend note\n")
        puml(":Script;\n")
        puml(f"note right\nFlash Script\n====\n{data}\nend note\n")
        result = 3
        try:
            dlg = MessageBoxEx(
                parent=None,
                title=title,
                message=message,
                button_texts=[_("OK"), _("Edit script before continuing"), _("Cancel")],
                default_button=1,
                disable_buttons=None,
                is_md=False,
                size=(800, 600),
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
                geometry_key="msg_flash_phone_confirm",
            )
            result = dlg.ShowModal()
            dlg.Destroy()
            if result not in (1, 2, 3):
                result = 3
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error.")
            traceback.print_exc()

        if result == 1: # OK
            print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Ok.")
            puml(":User Pressed OK;\n")
            # continue flashing
        elif result == 2: # Edit
            print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Edit Script.")
            puml(":User Pressed Edit Script;<<#pink>>\n")
            dlg = FileEditor(self, flash_pf_file, "batch", width=1500, height=600, geometry_key="file_editor_flash_script")
            result = dlg.ShowModal()
            dlg.Destroy()
            if result == wx.ID_OK:
                # get the contents of modified flash_pf_file
                with open(flash_pf_file, 'r', encoding='ISO-8859-1', errors="replace") as f:
                    contents = f.read()
                print(f"\nflash_pf file has been modified!")
                print(f"The modified script content that will be executed:")
                print(f"___________________________________________________\n{contents}")
                print("___________________________________________________\n")
                puml(f"note right\nModified Script\n====\n{contents}\nend note\n")
                # continue flashing
            else:
                print("User cancelled editing flash_phone file.")
                puml(f"note right\nCancelled and Aborted\nend note\n")
                return -1
        elif result == 3: # Cancel
            print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Cancel.")
            print("Aborting ...\n")
            puml(":User Pressed Cancel;<<#pink>>\n}\n")
            return -1

        # -------------------------------------------------------------------------
        # 3 Put the device in the correct state (bootloader / sideload / fastbootd)
        # -------------------------------------------------------------------------
        print("")
        print("==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} PixelFlasher {VERSION}              Flashing Phone    ")
        print("==============================================================================")
        startFlash = time.time()
        puml(":Start Flashing;\n", True)
        print(f"Android Platform Tools Version: {get_sdk_version()}")
        puml(f"note right\nPixelFlasher {VERSION}\nAndroid Platform Tools Version: {get_sdk_version()}\nend note\n")

        mode = device.get_device_state()
        if mode:
            print(f"Currently the device is in {mode} mode.")

        # If we're doing OTA or Sideload image flashing, be in sideload mode
        if self.config.flash_mode == 'OTA' or (self.config.advanced_options and self.config.flash_mode == 'customFlash' and image_mode == 'SIDELOAD'):
            # Let's cancel previous OTA just to be safe.
            if device.true_mode == 'adb' and device.rooted:
                print("Cancelling a previous OTA update for good measure ...")
                ota_clean_start_time = time.time()
                res = device.reset_ota_update()
                ota_clean_time = time.time() - ota_clean_start_time
                if ota_clean_time > 10:
                    print(f"Cleaning up previous OTA update took {ota_clean_time:.2f} seconds. Cleaning it again one more time for good measure ...")
                    res = device.reset_ota_update()
            else:
                print("Skipping cancelling a previous OTA update. Device needs to be rooted and in adb mode ...")
            res = device.reboot_sideload(90)
            if res == -1:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to sideload")
                print("Aborting ...\n")
                puml(":Encountered an error while rebooting to sideload;<<#red>>\n}\n")
                self.toast(_("Flash action"), _("❌ Encountered an error while rebooting to sideload."))
                refresh_and_done()
                return -1
        # Some images need to be flashed in fastbootd mode
        # note: system and vendor, typically get flashed to both slots. '--skip-secondary' will not flash secondary slots in flashall/update
        # TODO check which Pixels and newer support fastbootd, Probably Pixel 5 and newer.
        elif self.config.advanced_options and self.config.flash_mode == 'customFlash' and get_image_mode() in ['super','product','system','system_dlkm','system_ext','vendor','vendor_dlkm']:
            res = device.reboot_fastboot()
            if res == -1:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to fastbootd")
                print("Aborting ...\n")
                puml(":Encountered an error while rebooting to fastbootd;<<#red>>\n}\n")
                self.toast(_("Flash action"), _("❌ Encountered an error while rebooting to fastbootd."))
                refresh_and_done()
                return -1
        # be in bootloader mode for flashing
        else:
            res = device.reboot_bootloader()
            if res == -1:
                refresh_and_done()
                print("Aborting ...\n")
                return -1

        # -------------------------------------------------------------------------
        # 4 Run the script
        # -------------------------------------------------------------------------
        print(f"\nℹ️ {datetime.now():%Y-%m-%d %H:%M:%S} Flashing device: {device_id} ...")
        puml(f":Flashing device: {device_id};\n", True)
        theCmd = flash_pf_file
        os.chdir(package_dir_full)
        theCmd = f"\"{theCmd}\""
        debug(theCmd)
        output_encoding = 'utf-8' if batch_environment else get_batch_encoding(cp)
        res = run_shell2(theCmd, encoding=output_encoding, chcp=cp, extra_env=batch_environment)
        if res and isinstance(res, subprocess.CompletedProcess):
            debug(f"Return Code: {res.returncode}")
            debug(f"Stdout: {res.stdout}")
            debug(f"Stderr: {res.stderr}")
            if res.returncode != 0:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while running flash script.")
                print("Aborting ...\n")
                puml(":Encountered an error while running flash script.;<<#red>>\n}\n")
                self.toast(_("Flash action"), _("❌ Encountered an error while running the flash script."))
                return -1
        else:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while running flash script.")
            print("Aborting ...\n")
            puml(":Encountered an error while running flash script.;<<#red>>\n}\n")
            self.toast(_("Flash action"), _("❌ Encountered an error while running the flash script."))
            return -1
        print(f"{datetime.now():%Y-%m-%d %H:%M:%S} Done flash script execution!")
        puml(f":Done flash script execution;\n", True)


        # define sub functions to simplify code
        # ==========================================
        # Sub Function         apply_patch_if_needed
        # ==========================================
        def apply_patch_if_needed():
            nonlocal device
            assert boot is not None
            # flash patched boot / init_boot if dry run is not selected.
            if self.config.check_for_bootloader_unlocked and (not boot.is_stock_boot and self.config.flash_mode != 'dryRun'):
                res = is_device_unlocked(self, device)
                if res == -1:
                    # Device is not detected
                    print("Aborting ...\n")
                    puml(":Device is not detected;<<#red>>\n}\n")
                    self.toast(_("Flash action"), _("❌ Device is not detected."))
                    return -1
                elif res == 0:
                    self.toast(_("Flash action"), _("❌ Bootloader is locked, cannot flash."))
                    dlg = MessageBoxEx(
                        parent=None,
                        title=_("Error"),
                        message=_("Your bootloader is locked or you haven't granted su permissions to shell process.\nDo you want to proceed regardless?"),
                        button_texts=[_("Yes"), _("No")],
                        default_button=2,
                        disable_buttons=None,
                        is_md=False,
                        size=(800, 600),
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
                        geometry_key="msg_flash_bootloader_locked",
                    )
                    result = dlg.ShowModal()
                    dlg.Destroy()
                    if result != 1:
                        print(f"\nℹ️ {datetime.now():%Y-%m-%d %H:%M:%S} User chose not to proceed.")
                        print("Aborting ...\n")
                        puml(":Bootloader is locked, can't flash;<<#red>>\n}\n")
                        return -1
                    else:
                        print("❌ Bootloader is locked, but user chose to proceed ...")
                else:
                    # we do not want to flash if we have selected Temporary root
                    if self.config.advanced_options and self.config.temporary_root and boot.is_patched:
                        flash = ''
                    else:
                        # flash the patch
                        flash = "flash"

                    if boot.is_init_boot:
                        partition = "init_boot"
                    else:
                        partition = "boot"
                    selected_boot_partition = get_selected_boot_partition()
                    if selected_boot_partition:
                        partition = selected_boot_partition

                    print("\n======================================")
                    print(f"Flashing patched {partition} ...")
                    print("\n======================================")
                    theCmd = f"\"{get_fastboot()}\" -s {device_id} {fastboot_options} {flash} {partition} \"{boot.boot_path}\"\n"
                    debug(theCmd)
                    res = run_shell(theCmd)
                    if res and isinstance(res, subprocess.CompletedProcess):
                        debug(f"Return Code: {res.returncode}")
                        debug(f"Stdout: {res.stdout}")
                        debug(f"Stderr: {res.stderr}")
                        if res.returncode == 0:
                            return 0
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while flashing the patch.")
                    print(f"theCmd: {theCmd}")
                    print("Aborting ...")
                    puml(":Encountered an error while flashing the patch.;<<#red>>\n}\n")
                    self.toast(_("Flash action"), _("❌ Encountered an error while flashing the patch."))
                    print("Aborting ...\n")
                    return -1
            return 0

        # ==========================================
        # Sub Function        flash_vbmeta_if_needed
        # ==========================================
        def flash_vbmeta_if_needed():
            # flash vbmeta if disabling verity / verification
            vbmeta_file = os.path.join(package_dir_full, "vbmeta.img")
            if self.config.disable_verity or self.config.disable_verification and os.path.exists(vbmeta_file) and self.config.flash_mode != 'dryRun':
                print("\n====================")
                print("  Flashing vbmeta ...")
                print("\n====================")
                theCmd = f"\"{get_fastboot()}\" -s {device_id} {fastboot_options} flash vbmeta \"{vbmeta_file}\""
                debug(theCmd)
                res = run_shell(theCmd)
                if res and isinstance(res, subprocess.CompletedProcess):
                    debug(f"Return Code: {res.returncode}")
                    debug(f"Stdout: {res.stdout}")
                    debug(f"Stderr: {res.stderr}")
                    if res.returncode == 0:
                        return 0
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: vbmeta flashing did not return the expected result.")
                print(f"theCmd: {theCmd}")
                print("Aborting ...")
                puml(":vbmeta flashing did not return the expected result.;<<#red>>\n}\n")
                self.toast(_("Flash action"), _("❌ vbmeta flashing did not return the expected result."))
                print("Aborting ...\n")
                return -1
            return 0

        # ==========================================
        # Sub Function                 compare_slots
        # ==========================================
        def compare_slots():
            nonlocal device
            assert device is not None
            # If we're doing Sideload image flashing
            if self.config.flash_mode == 'OTA':
                # check slot
                slot_after_flash = device.get_current_slot()
                print(f"Current slot: [{slot_after_flash}]")
                print("Comparing the current slot with the previous active slot ...")
                if slot_after_flash == "UNKNOWN" or slot_after_flash == slot_before_flash:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: It appears that OTA flashing did not properly switch slots.")
                    print("Aborting ...")
                    puml(":It appears that OTA flashing did not properly switch slots.;<<#red>>\n}\n")
                    self.toast(_("Flash action"), _("❌ It appears that OTA flashing did not properly switch slots."))
                    print("Aborting ...\n")
                    return -1
                print("✅ Current slot has changed, this is good.")
            return 0

        # ============================================
        # Sub Function      reboot_to_system_if_needed
        # ============================================
        def reboot_to_system_if_needed():
            nonlocal device
            if not self.config.no_reboot:
                device = get_phone()
                if device:
                    if wipe_flag:
                        timeout = None
                    else:
                        if self.config.reboot_to_system_timeout:
                            timeout = self.config.reboot_to_system_timeout
                        else:
                            timeout = 90
                    res = device.reboot_system(timeout=timeout)
                    if res == -1:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to system")
                        print("Aborting ...\n")
                        return -1
            return 0

        # ============================================
        # Sub Function              device_is_detected
        # ============================================
        def device_is_detected():
            # see if we got a device
            nonlocal device
            if not device:
                print("Waiting for device to be detected in bootloader mode ...")
                puml(":Waiting for device in bootloader mode;\n", True)
                detected_mode = wait_for_device_mode(
                    device_id,
                    expected_modes={'fastboot'},
                    timeout=60,
                    poll_interval=0.5,
                    update=True,
                )
                if detected_mode:
                    self.refresh_device(device_id)
                    device = get_phone()
                if not device:
                    # TODO: Improve the message, we don't need to suggest flashing when doing OTA, depending on the options selected, the suggestions vary.
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Your device is not found in bootloader mode.\nIf your device is actually in bootloader mode,\nhit the scan button and see if PixelFlasher finds it.\nIf it does, you can hit the Flash button again,\notherwise there seems to be a connection issue (USB drivers, cable, PC port ...)\n")
                    print("Aborting ...\n")
                    puml(":Device not found after rebooting to bootloader;<<#red>>\n}\n")
                    self.toast(_("Flash action"), _("⚠️ Device is not found after rebooting to bootloader."))
                    print("Aborting ...\n")
                    return -1
            return 0

        # ============================================
        # Sub Function                 get_device_mode
        # ============================================
        def get_device_mode(expect_bootloader=False, timeout=60, exclude_modes=None, detected_mode=None):
            nonlocal device
            nonlocal device_id
            assert device is not None
            if detected_mode:
                mode = detected_mode
                update_phones(device_id, mode)
            else:
                expected = {'fastboot'} if expect_bootloader else None
                print(f"\n{datetime.now():%Y-%m-%d %H:%M:%S} Waiting for device: {device_id} ...")
                puml(f":Waiting for device: {device_id};\n", True)
                mode = wait_for_device_mode(
                    device_id,
                    expected_modes=expected,
                    exclude_modes=exclude_modes,
                    timeout=timeout,
                    poll_interval=0.5,
                    update=True,
                )
            if mode:
                print(f"Currently the device is in {mode} mode.")
                if expect_bootloader and mode != "fastboot":
                    print("ERROR: Expected the device to be in bootloader mode")
                    print("Aborting ...\n")
                    return -1
                image_mode = get_image_mode()
                self.refresh_device(device_id)
                new_device = get_phone(True)
                if new_device:
                    device = new_device
                    return 0
                else:
                    print("ERROR: Device was lost after refresh")
                    print("Aborting ...\n")
                    return -1
            else:
                if expect_bootloader:
                    print("ERROR: Expected the device to be in bootloader mode")
                print("ERROR: Device could not be detected")
                print("Aborting ...\n")
                return -1

        # ============================================
        # Sub Function     show_wait_for_device_dialog
        # ============================================
        def show_wait_for_device_dialog(title, message, message_en, buttons_text, target_modes, size=(800, 400), geometry_key="msg_wait_for_device"):
            print(f"\n*** Dialog ***\n{message_en}\n______________\n")
            dlg = MessageBoxEx(
                parent=self,
                title=title,
                message=message,
                button_texts=buttons_text,
                default_button=1,
                disable_buttons=[],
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
                radio_initial_value=None,
                disable_radios=None,
                vertical_radios=False,
                geometry_key=geometry_key,
            )
            stop_event = threading.Event()

            def _watch_for_target():
                detected = wait_for_device_mode(
                    device_id,
                    expected_modes=target_modes,
                    timeout=None,
                    poll_interval=0.75,
                    stop_event=stop_event,
                    update=False,
                )
                if detected and not stop_event.is_set():
                    dlg.auto_dismiss(button_value=1, data=detected)

            watcher = threading.Thread(target=_watch_for_target, name="pf-dialog-device-wait", daemon=True)
            watcher.start()
            try:
                result = dlg.ShowModal()
            finally:
                stop_event.set()
                if watcher.is_alive():
                    watcher.join(timeout=1.5)
                auto_dismissed = dlg.auto_dismissed
                detected_mode = dlg.auto_dismiss_data
                dlg.Destroy()

            if auto_dismissed and detected_mode:
                print(f"✅ {datetime.now():%Y-%m-%d %H:%M:%S} Auto-detected device: {device_id} in {detected_mode} mode, continuing ...")
            elif isinstance(result, int) and 1 <= result <= len(buttons_text):
                print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed {buttons_text[result - 1]}")
            return result, detected_mode

        # -------------------------------------------------------------------------
        # 5 Finish up Do the additional checks and flashing / rebooting
        # -------------------------------------------------------------------------
        # At this point when pf_script completes the execution,
        # the device should be in bootloader mode for factory and custom flashing,
        # And in recovery for sideload. Give USB a brief 2-second settle before waiting dynamically.
        time.sleep(2)

        # !!!!!!!!!!!!
        # Custom Flash
        # !!!!!!!!!!!!
        if self.config.flash_mode == 'customFlash':
            # get device state
            res = get_device_mode(expect_bootloader=True, timeout=60)
            if res == -1:
                refresh_and_done()
                return -1

            # if wipe is selected perform wipe.
            if self.wipe and mode == "f.b":
                print("Wiping userdata ...")
                theCmd= f"\"{get_fastboot()}\" -s {device_id} -w"
                debug(theCmd)
                res = run_shell(theCmd)
                wipe_flag = True

            # reboot to system if needed
            reboot_to_system_if_needed()

        # !!!!!!!!!!!!
        # OTA
        # !!!!!!!!!!!!
        elif self.config.flash_mode == 'OTA':
            continue_ota_flag = False

            # # can't determine if device is a phone or a watch
            # if device.hardware is None or device.hardware == "":
            #     # TODO: ask if the device is a phone or watch to continue accordingly.
            #     print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unable to detect the device.")
            #     print("Aborting ...\n")
            #     return -1
            # if Device is a Phone
            if device.hardware is None or device.hardware == "" or not is_pixel_watch(device.hardware):
                res = get_device_mode(expect_bootloader=False, timeout=12, exclude_modes={'sideload'})
                if res == -1:
                    # On Android 15, sometimes the device is not detected after sideloading the OTA
                    # It typically waits for user interaction to reboot to system.
                    # Ask the user if the device is waiting for user interaction to continue / reboot
                    title = _("Device is not detected.")
                    buttons_text = [_("Done rebooting to bootloader, continue"), _("Cancel")]
                    action_text = 'bootloader'
                    assert boot is not None
                    if boot.is_stock_boot:
                        buttons_text = [_("Done rebooting to system, continue"), _("Cancel")]
                        action_text = 'system'

                    message_en = "## Is your device waiting for interaction?\n"
                    message_en += "\n"
                    message_en += "_If it is not, please hit the cancel button._\n"
                    message_en += "\n"
                    message_en += "If your device is waiting for user interaction which can not be programmatically invoked.\n"
                    message_en += "\n"
                    message_en += f"- Using volume keys, scroll up and down and select **Reboot {action_text}**\n"
                    message_en += "- Press the power button to apply.\n"
                    message_en += "\n"
                    message_en += f"When done, the device should reboot to {action_text} <br/>\n"
                    message_en += f"Wait for the device to fully boot to {action_text} <br/>\n\n"
                    message_en += f"_PixelFlasher will automatically detect your device and continue once it reaches {action_text} mode, "
                    message_en += f"or you can click on **Done rebooting to {action_text}, continue** button_ <br/>\n"
                    message_en += "or hit the **Cancel** button to abort.\n"

                    message = _("## Is your device waiting for interaction?\n")
                    message += "\n"
                    message += _("_If it is not, please hit the cancel button._\n")
                    message += "\n"
                    message += _("If your device is waiting for user interaction which can not be programmatically invoked.\n")
                    message += "\n"
                    message += _("- Using volume keys, scroll up and down and select **Reboot %s**\n") % action_text
                    message += _("- Press the power button to apply.\n")
                    message += "\n"
                    message += _("When done, the device should reboot to %s <br/>\n") % action_text
                    message += _("Wait for the device to fully boot to %s <br/>\n\n") % action_text
                    message += _("_PixelFlasher will automatically detect your device and continue once it reaches %s mode, ") % action_text
                    message += _("or you can click on **Done rebooting to %s, continue** button_ <br/>\n") % action_text
                    message += _("or hit the **Cancel** button to abort.\n")

                    target_modes = {'adb'} if action_text == 'system' else {'fastboot'}
                    result, detected_mode = show_wait_for_device_dialog(
                        title=title,
                        message=message,
                        message_en=message_en,
                        buttons_text=buttons_text,
                        target_modes=target_modes,
                        size=(800, 420),
                        geometry_key="msg_wait_device_recovery_system" if action_text == 'system' else "msg_wait_device_recovery_bootloader",
                    )
                    if result == 2:
                        print("Aborting ...")
                        refresh_and_done()
                        return -1
                    # Check device mode again
                    if action_text == 'bootloader':
                        res = get_device_mode(expect_bootloader=True, timeout=60, detected_mode=detected_mode)
                        if res == -1:
                            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unable to detect the device or device is not in bootloader mode.")
                            print("Aborting ...\n")
                            refresh_and_done()
                            return -1
                    else:
                        system_timeout = self.config.reboot_to_system_timeout or 90
                        adb_confirmed = (
                            detected_mode
                            if detected_mode == 'adb'
                            else wait_for_device_mode(
                                device_id,
                                expected_modes={'adb'},
                                timeout=system_timeout,
                                poll_interval=0.5,
                                update=False,
                            )
                        )
                        if adb_confirmed == 'adb':
                            print(f"Currently the device is in {adb_confirmed} mode.")
                            launch_ota_merge_logcat(Device(device_id, 'adb'))
                            update_phones(device_id, 'adb')
                            refresh_and_done(True, skip_sleep=True)
                            return 0
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unable to detect the device or device is not in system mode.")
                        print("Aborting ...\n")
                        refresh_and_done()
                        return -1
                # reboot to bootloader if flashing is necessary
                res = reboot_device_to_bootloader()
                if res == -1:
                    refresh_and_done()
                    return -1
                elif res == 1:
                    if reboot_to_system_if_needed() == 0 and not self.config.no_reboot:
                        launch_ota_merge_logcat(Device(device_id, 'adb'))
                        skip_final_sleep = True
                else:
                    continue_ota_flag = True

            # if Device is a Watch
            # Pixel Watches cannot be detected or rebooted to bootloader mode once sideloading is completed
            # We need to have user interaction to continue further.
            else:
                # Determine if we need to root, otherwise just display a message to reboot to system
                assert boot is not None
                if self.config.disable_verity or self.config.disable_verification or not boot.is_stock_boot:
                    # display a popup to ask the user to select "Reboot to bootloader" and hit to continue here when done
                    title = _("Waiting for user interaction")
                    buttons_text = [_("Done rebooting to bootloader, continue"), _("Cancel")]

                    message_en = "## Your watch should now be in Android Recovery\n"
                    message_en += "\n"
                    message_en += "_If it is not, please hit the cancel button._\n"
                    message_en += "\n"
                    message_en += "The watch is waiting for user interaction which can not be programmatically invoked.\n"
                    message_en += "\n"
                    message_en += "- Using touch, scroll and select **Reboot to bootloader**\n"
                    message_en += "- Press the side button to apply.\n"
                    message_en += "\n"
                    message_en += "When done, the watch should reboot to bootloader mode <br/>\n"
                    message_en += "Wait for the watch to indicate that it is in bootloader mode <br/>\n\n"
                    message_en += "_PixelFlasher will automatically detect your watch and continue once it reaches bootloader mode, "
                    message_en += "or you can click on **Done rebooting to bootloader, continue** button_ <br/>\n"
                    message_en += "or hit the **Cancel** button to abort.\n"

                    message = _("## Your watch should now be in Android Recovery\n")
                    message += "\n"
                    message += _("_If it is not, please hit the cancel button._\n")
                    message += "\n"
                    message += _("The watch is waiting for user interaction which can not be programmatically invoked.\n")
                    message += "\n"
                    message += _("- Using touch, scroll and select **Reboot to bootloader**\n")
                    message += _("- Press the side button to apply.\n")
                    message += "\n"
                    message += _("When done, the watch should reboot to bootloader mode <br/>\n")
                    message += _("Wait for the watch to indicate that it is in bootloader mode <br/>\n\n")
                    message += _("_PixelFlasher will automatically detect your watch and continue once it reaches bootloader mode, ")
                    message += _("or you can click on **Done rebooting to bootloader, continue** button_ <br/>\n")
                    message += _("or hit the **Cancel** button to abort.\n")

                    result, detected_mode = show_wait_for_device_dialog(
                        title=title,
                        message=message,
                        message_en=message_en,
                        buttons_text=buttons_text,
                        target_modes={'fastboot'},
                        size=(800, 420),
                        geometry_key="msg_wait_watch_recovery_bootloader",
                    )
                    if result == 2:
                        print("Aborting ...")
                        refresh_and_done()
                        return -1
                    res = get_device_mode(expect_bootloader=True, timeout=60, detected_mode=detected_mode)
                    if res == -1:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unable to detect the watch or watch is not in bootloader mode.")
                        print("Aborting ...\n")
                        refresh_and_done()
                        return -1
                    continue_ota_flag = True
                else:
                    # display a popup to ask the user to select "Reboot to system now"
                    title = _("Waiting for user interaction")
                    buttons_text = [_("Done rebooting to system, continue")]

                    message_en = "## Your watch should now be in Android Recovery\n"
                    message_en += "\n"
                    message_en += "The watch is waiting for user interaction which can not be programmatically invoked.\n"
                    message_en += "\n"
                    message_en += "- Using touch, scroll and select **Reboot to system now**\n"
                    message_en += "- Press the side button to apply.\n"
                    message_en += "\n"
                    message_en += "When applied, the watch should reboot to system. <br/>\n"
                    message_en += "_PixelFlasher will automatically detect your watch once it boots to system, "
                    message_en += "or click on **Done rebooting to system, continue** button when the watch OS fully loads._\n"

                    message = _("## Your watch should now be in Android Recovery\n")
                    message += "\n"
                    message += _("The watch is waiting for user interaction which can not be programmatically invoked.\n")
                    message += "\n"
                    message += _("- Using touch, scroll and select **Reboot to system now**\n")
                    message += _("- Press the side button to apply.\n")
                    message += "\n"
                    message += _("When applied, the watch should reboot to system. <br/>\n")
                    message += _("_PixelFlasher will automatically detect your watch once it boots to system, ")
                    message += _("or click on **Done rebooting to system, continue** button when the watch OS fully loads._\n")

                    result, detected_mode = show_wait_for_device_dialog(
                        title=title,
                        message=message,
                        message_en=message_en,
                        buttons_text=buttons_text,
                        target_modes={'adb'},
                        size=(800, 320),
                        geometry_key="msg_wait_watch_recovery_system",
                    )
                    system_timeout = self.config.reboot_to_system_timeout or 90
                    adb_confirmed = (
                        detected_mode
                        if detected_mode == 'adb'
                        else wait_for_device_mode(
                            device_id,
                            expected_modes={'adb'},
                            timeout=system_timeout,
                            poll_interval=0.5,
                            update=False,
                        )
                    )
                    if adb_confirmed == 'adb':
                        launch_ota_merge_logcat(Device(device_id, 'adb'))
                        update_phones(device_id, 'adb')
                        skip_final_sleep = True

            # continue with flashing
            if continue_ota_flag:
                # make sure device is detected
                res = device_is_detected()
                if res == -1:
                    refresh_and_done()
                    return -1

                # compare slots
                print("\n=======================================================")
                print("Verifying the current active slot after OTA flashing ...")
                print("\n=======================================================")
                res = compare_slots()
                if res == -1:
                    refresh_and_done()
                    return -1

                if wipe_flag:
                    dlg = wx.MessageDialog(None, _("You have selected  WIPE option.\nAdb debugging will be reset and disabled\nHence patch or vbmeta flashing will be skipped."), _("Wipe Data"), wx.OK | wx.ICON_EXCLAMATION)
                    result = dlg.ShowModal()
                else:
                    # flash vbmeta if disabling verity / verification
                    res = flash_vbmeta_if_needed()
                    if res == -1:
                        refresh_and_done()
                        return -1

                    # apply patch if needed
                    res = apply_patch_if_needed()
                    if res == -1:
                        refresh_and_done()
                        return -1

                # reboot to system if needed
                if reboot_to_system_if_needed() == 0 and not self.config.no_reboot:
                    launch_ota_merge_logcat(Device(device_id, 'adb'))
                    skip_final_sleep = True

        # !!!!!!!!!!!!
        # Factory
        # !!!!!!!!!!!!
        else:
            # get device state
            res = get_device_mode(expect_bootloader=True, timeout=60)
            if res == -1:
                refresh_and_done()
                return -1

            # reboot to bootloader
            res = reboot_device_to_bootloader()
            if res == -1:
                refresh_and_done()
                return -1

            # apply patch if needed
            res = apply_patch_if_needed()
            if res == -1:
                refresh_and_done()
                return -1

            # reboot to system if needed
            reboot_to_system_if_needed()

        # !!!!!!!!!!!!
        # Done
        # !!!!!!!!!!!!
        refresh_and_done(True, skip_sleep=skip_final_sleep)
        return 0

    finally:
        os.chdir(cwd)
