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

import argparse
import contextlib
import ctypes
import json
import locale
import math
import ntpath
import os
import sys
import time
import traceback
import webbrowser
import threading
from datetime import datetime, timedelta
from urllib.parse import urlparse
import darkdetect
import wx
import wx.adv
from wx import adv
import wx.lib.agw.aui as aui
import wx.lib.inspection
import wx.lib.mixins.inspection
from wx.lib.inspection import InspectionTool
from wx.lib.mixins.inspection import InspectionMixin
import wx.lib.buttons as buttons
from packaging.version import parse

import images as images
import theme
import cProfile, pstats

from ui_scaling import (
    enable_dpi_awareness,
    dip,
    dip_size,
    make_bitmap_bundle,
    scaled_bitmap,
    themed_bitmap,
    create_scaled_image_list,
    restore_window_geometry,
    save_window_size_dip,
    ensure_window_on_screen,
    get_display_client_area,
    get_base_font,
    get_bold_font,
    get_mono_font,
    get_list_header_font,
    VerticalScrolledPanel,
    ResponsiveToolBar,
    ModernButton,
    ModernSurfaceFrame,
    use_modern_buttons,
    make_button,
    make_icon_button,
    make_divider,
    show_confirm_dialog,
)

enable_dpi_awareness()

from config import Config
from custom_controls import *

# see https://discuss.wxpython.org/t/wxpython4-1-1-python3-8-locale-wxassertionerror/35168
locale.setlocale(locale.LC_ALL, 'C')
# Initialize translations before any UI code executes
from i18n import _, get_available_languages, get_language, set_language, initialize_translations

from advanced_settings import AdvancedSettings
from backup_manager import BackupManager
from wifi import Wireless
from constants import *
from magisk_downloads import MagiskDownloads
from magisk_modules import MagiskModules
from pif_manager import PifManager
from message_box_ex import MessageBoxEx
import self_update
from pf_modules import (adb_kill_server, adb_kill_server_on_exit, auto_resize_boot_list,
    check_platform_tools, flash_phone, live_flash_boot_phone,
    patch_boot_img, populate_boot_list, process_file, kb_stats_ui,
    select_firmware, set_flash_button_state,
    get_all_dialog_values, ensure_firmware_bootloader_metadata)
from package_manager import PackageManager
from partition_manager import PartitionManager
from phone import DeviceMonitor, get_connected_devices, update_phones
from runtime import *
from my_tools import MyToolsDialog
from logcat import LogcatDialog
from manage_devices import ManageDevicesDialog


# For troubleshooting, set inspector = True
inspector = False
dont_initialize = False
do_profiling = False

# Declare global_args at the global scope
global_args = None

# Initialize language and translations
lang = get_language()
initialize_translations()

# Links menu data structure
LINKS_MENU_DATA = [
    # Format: (label, image_name, url)
    # Guides
    (_("Homeboy76's Guide"), "guide_24", "https://xdaforums.com/t/guide-november-6-2023-root-pixel-8-pro-unlock-bootloader-pass-safetynet-both-slots-bootable-more.4638510/#post-89128833/"),
    (_("V0latyle's Guide"), "guide_24", "https://xdaforums.com/t/guide-root-pixel-6-oriole-with-magisk.4356233/"),
    (_("roirraW's Guide"), "guide_24", "https://xdaforums.com/t/december-5-2022-tq1a-221205-011-global-012-o2-uk-unlock-bootloader-root-pixel-7-pro-cheetah-safetynet.4502805/"),
    None,  # Separator
    # FAQ and info
    (_("osm0sis's Play Integrity Fork (PIFork)"), "forum_24", "https://xdaforums.com/t/module-play-integrity-fork-pifork.4761120/"),
    (_("osm0sis's PIF FAQ"), "forum_24", "https://xdaforums.com/t/pif-faq.4653307/"),
    (_("V0latyle's PI API Info"), "forum_24", "https://xdaforums.com/t/info-play-integrity-api-replacement-for-safetynet.4479337"),
    (_("chiteroman's PlayIntegrityFix"), "forum_24", "https://xdaforums.com/t/module-play-integrity-fix-safetynet-fix.4607985"),
    (_("Tricky Store (Support Thread)"), "forum_24", "https://xdaforums.com/t/tricky-store-bootloader-keybox-spoofing.4683446"),
    None,  # Separator
    # GitHub repos
    (_("osm0sis's PlayIntegrityFork"), "github_24", "https://github.com/osm0sis/PlayIntegrityFork"),
    # (_("chiteroman's PlayIntegrityFix"), "github_24", "https://github.com/chiteroman/PlayIntegrityFix"),
    (_("5ec1cff's TrickyStore"), "github_24", "https://github.com/5ec1cff/TrickyStore"),
    None,  # Separator
    # References
    (_("Get the Google USB Driver"), "android_24", "https://developer.android.com/studio/run/win-usb?authuser=1%2F"),
    (_("Android Security Update Bulletins"), "android_24", "https://source.android.com/docs/security/bulletin/"),
    (_("Android Codenames, tags, and build numbers"), "android_24", "https://source.android.com/docs/setup/reference/build-numbers"),
    None,  # Separator
    # Device images
    (_("Full OTA Images for Pixel Phones / Tablets"), "google_24", 'https://developers.google.com/android/ota'),
    (_("Factory Images for Pixel Phones / Tablets"), "google_24", 'https://developers.google.com/android/ota'),
    (_("Full OTA Images for Pixel Watches"), "google_24", 'https://developers.google.com/android/ota-watch'),
    (_("Factory Images for Pixel Watches"), "google_24", 'https://developers.google.com/android/images-watch'),
    None,  # Separator
    # Beta images
    (_("Full OTA Images for Pixel Beta 16"), "android_24", 'https://developer.android.com/about/versions/16/download-ota'),
    (_("Factory Images for Pixel Beta 16"), "android_24", 'https://developer.android.com/about/versions/16/download'),
]

# Help menu URLs and descriptions
HELP_MENU_ITEMS = {
    "issue": {
        "url": "https://github.com/badabing2005/PixelFlasher/issues/new",
        "description": _("Report an Issue")
    },
    "feature": {
        "url": "https://github.com/badabing2005/PixelFlasher/issues/new",
        "description": _("Feature Request")
    },
    "project": {
        "url": "https://github.com/badabing2005/PixelFlasher",
        "description": _("PixelFlasher Project Page")
    },
    "forum": {
        "url": "https://xdaforums.com/t/pixelflasher-gui-tool-that-facilitates-flashing-updating-pixel-phones.4415453/",
        "description": _("PixelFlasher Community (Forum)")
    }
}


# ============================================================================
#                               Class RedirectText
# ============================================================================
class RedirectText():
    def __init__(self, aWxTextCtrl):
        self.out = aWxTextCtrl
        self.logfile_stack = []
        self.original_logfile_path = os.path.join(get_config_path(), 'logs', f"PixelFlasher_{datetime.now():%Y-%m-%d_%Hh%Mm%Ss}.log")
        self.logfile = open(self.original_logfile_path, "w", buffering=1, encoding="utf-8", errors="replace")
        self.logfile_stack.append(self.original_logfile_path)
        set_logfile(self.original_logfile_path)

    def write(self, string):
        global global_args
        if global_args is not None and hasattr(global_args, 'console_only') and global_args.console_only and sys.platform != "win32":
            # If --console-only is set, redirect output only to the console
            sys.__stdout__.write(string)
        else:
            # Otherwise, redirect output to the text control, the console (if --console is set), and the logfile
            wx.CallAfter(self.out.AppendText, string)
            if global_args is not None and hasattr(global_args, 'console') and global_args.console and sys.platform != "win32":
                sys.__stdout__.write(string)
            if not self.logfile.closed:
                self.logfile.write(string)
                self.logfile.flush()

    # # noinspection PyMethodMayBeStatic
    # def flush(self):
    #     # noinspection PyStatementEffect
    #     None

    def flush(self):
        if not self.logfile.closed:
            self.logfile.flush()

    def close(self):
        if not self.logfile.closed:
            self.logfile.close()

    def set_logfile(self, new_logfile_path):
        """Set a new logfile and close the current one if open."""
        self.flush()
        self.close()
        self.logfile = open(new_logfile_path, "w", buffering=1, encoding="utf-8", errors="replace")
        self.logfile_stack.append(new_logfile_path)
        set_logfile(new_logfile_path)

    def reset_logfile(self):
        """Reset to the previous logfile."""
        if len(self.logfile_stack) > 1:
            self.flush()
            self.close()
            self.logfile_stack.pop()  # Remove the current logfile
            previous_logfile_path = self.logfile_stack[-1]
            self.logfile = open(previous_logfile_path, "a", buffering=1, encoding="utf-8", errors="replace")
            set_logfile(previous_logfile_path)

# ============================================================================
#                               Class GoogleImagesBaseMenu
# ============================================================================
class GoogleImagesBaseMenu(wx.Menu):
    BASE_MENU_ID_START = 5000

    def __init__(self, parent):
        super(GoogleImagesBaseMenu, self).__init__()

        self.parent = parent
        self.load_data()
        self.current_menu_id = self.BASE_MENU_ID_START
        self.progress_window = None

    def generate_unique_id(self):
        unique_id = self.current_menu_id
        while unique_id in[wx.ID_EXIT, wx.ID_ABOUT, wx.ID_PREFERENCES]:
            self.current_menu_id += 1
            unique_id = self.current_menu_id
        self.current_menu_id += 1
        return unique_id

    def reset_menu_id(self):
        self.current_menu_id = self.BASE_MENU_ID_START

    def bind_download_event(self, menu, url):
        if menu is None:
            print(f"Error: menu is None when adding menu item for {url}")
            return
        unique_id = self.generate_unique_id()
        # next line is for debugging
        # menu.SetItemLabel(f"{menu.GetItemLabel()} ({unique_id})")
        def on_download_handler(event):
            self.on_download(url, event, unique_id)

        menu_id = menu.GetId()
        self.parent.Bind(wx.EVT_MENU, on_download_handler, id=menu_id)

    def load_data(self):
        json_file_path = os.path.join(get_config_path(), "google_images.json").strip()
        if not os.path.exists(json_file_path) or self.is_data_update_required():
            get_google_images()
            self.parent.config.google_images_last_checked = int(datetime.now().timestamp())
        try:
            with open(json_file_path, 'r', encoding='utf-8') as json_file:
                self.data = json.load(json_file)
        except FileNotFoundError:
            print("google_images.json file not found.")
            self.data = {}

    def is_data_update_required(self):
        last_checked = self.parent.config.google_images_last_checked
        update_frequency = self.parent.config.google_images_update_frequency
        # don't check for updates if it is set to -1
        if update_frequency == -1:
            return False
        if last_checked is None:
            return True
        current_time = int(datetime.now().timestamp())
        update_threshold = current_time - (update_frequency * 24 * 60 * 60)
        return last_checked < update_threshold

    def get_progress_window(self):
        return self.parent.get_progress_window()

    def download_with_progress(self, url, destination_path, callback):
        progress_window = self.get_progress_window()
        filename = os.path.basename(destination_path)
        gauge, cancel_button = progress_window.add_download(url, filename)

        cancel_flag = {'cancelled': False}
        # Store file handle to ensure proper cleanup
        file_handle = {'f': None}

        def on_cancel(event):
            cancel_flag['cancelled'] = True
            print(f"Download cancelled for: {url}")
            try:
                # Close file handle if it exists
                if file_handle['f']:
                    file_handle['f'].close()
                    file_handle['f'] = None

                # Small delay to ensure file operations complete
                time.sleep(0.1)

                if os.path.exists(destination_path):
                    try:
                        # Close any remaining handles
                        os.close(os.open(destination_path, os.O_RDONLY))
                    except:
                        pass
                    try:
                        print(f"Deleting partial download: {destination_path}")
                        os.remove(destination_path)
                    except Exception as e:
                        print(f"Error deleting partial download: {e}")
            except Exception as e:
                print(f"Error in cleanup: {e}")
            try:
                wx.CallAfter(progress_window.remove_download, url)
            except Exception as e:
                print(f"Error removing download from UI: {e}")

        cancel_button.Bind(wx.EVT_BUTTON, on_cancel)

        def update_gauge(value):
            try:
                if not cancel_flag['cancelled'] and gauge:
                    gauge.SetValue(value)
            except Exception:
                pass

        def download_thread():
            try:
                response = requests.get(url, stream=True)
                total_length = int(response.headers.get('content-length', 0))
                downloaded = 0

                with open(destination_path, 'wb') as f:
                    # Store file handle for cleanup
                    file_handle['f'] = f  # type: ignore
                    for chunk in response.iter_content(chunk_size=4096):
                        if cancel_flag['cancelled']:
                            f.close()
                            return
                        if chunk:
                            downloaded += len(chunk)
                            f.write(chunk)
                            if total_length:
                                try:
                                    wx.CallAfter(update_gauge, int(100 * downloaded / total_length))
                                except Exception:
                                    pass
                    # Clear file handle reference
                    file_handle['f'] = None

                if not cancel_flag['cancelled']:
                    try:
                        wx.CallAfter(progress_window.remove_download, url)
                        wx.CallAfter(callback)
                    except Exception as e:
                        print(f"Error in download completion: {e}")
            except Exception as e:
                print(f"Download error: {e}")
                try:
                    wx.CallAfter(progress_window.remove_download, url)
                except Exception:
                    pass
                # Ensure file handle is closed
                if file_handle['f']:
                    file_handle['f'].close()
                    file_handle['f'] = None
                # Small delay before deletion
                time.sleep(0.1)
                if os.path.exists(destination_path):
                    try:
                        os.close(os.open(destination_path, os.O_RDONLY))
                        os.remove(destination_path)
                    except Exception as e:
                        print(f"Error cleaning up failed download: {e}")

        threading.Thread(target=download_thread).start()

    def on_download(self, url, event=None, unique_id=any):
        # debug(f"Download triggered for URL: {url}, Menu ID: {unique_id}")
        def download_completed(destination_path):
            self.parent.toast(_("Download Successful"), _("✅ File downloaded successfully: %s and saved to %s") % (url, destination_path))
            print(f"{datetime.now():%Y-%m-%d %H:%M:%S} Download Successful", f"File downloaded successfully: {url} and saved to {destination_path}")
            # self.parent.firmware_picker.SetPath(destination_path)
            # self.parent.update_firmware_selection(destination_path)

        filename = os.path.basename(url)
        print(f"User selected {url} for download")
        dialog = wx.FileDialog(None, _("Save File"), defaultFile=filename, wildcard="All files (*.*)|*.*", style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT)
        if dialog.ShowModal() == wx.ID_OK:
            destination_path = dialog.GetPath()
            print(f"{datetime.now():%Y-%m-%d %H:%M:%S} Starting background download for: {url} to be saved to {destination_path}\nplease be patient ...")
            self.download_with_progress(url, destination_path, lambda: download_completed(destination_path))

    def on_refresh_google_images(self, event):
        print("Refreshing Google Images Menu ...")
        self.parent._on_spin('start')
        self.parent.config.google_images_last_checked = False
        # Refresh the Google Images menu
        self.parent.update_google_images_menu()
        print("Completed refreshing Google Images Menu.")
        self.parent._on_spin('stop')

    def on_show_progress_window(self, event):
        if self.progress_window:
            self.progress_window.Show()
        else:
            self.parent.toast(_("No Downloads"), _("ℹ️ No downloads are in progress."))

# ============================================================================
#                               Class GoogleImagesMenu
# ============================================================================
class GoogleImagesMenu(GoogleImagesBaseMenu):
    def __init__(self, parent):
        super(GoogleImagesMenu, self).__init__(parent)

        try:
            self.phones_menu = wx.Menu()
            self.watches_menu = wx.Menu()
            self.phone_menu_item = None
            self.watches_menu_item = None
            self.device_entries = {}
            self._highlighted_device_id = None

            for device_id, device_data in self.data.items():
                device_label = device_data['label']
                device_type = device_data['type']
                device_menu = wx.Menu()
                download_types_info = []

                # Handle OTA and Factory downloads
                for download_type in ['ota', 'factory']:
                    download_menu = wx.Menu()
                    entry_items = []

                    for download_entry in reversed(device_data[download_type]):
                        version = download_entry['version']
                        sha256 = download_entry['sha256']
                        menu_label = f"{version} ({device_label})"
                        menu_id = self.generate_unique_id()
                        download_menu_item = download_menu.Append(menu_id, menu_label, sha256)
                        if download_menu_item is None:
                            print(f"Failed to create menu item with id {menu_id}, label {menu_label}, and sha256 {sha256}")
                        else:
                            entry_items.append((download_menu_item, download_entry.get('date')))
                            url = download_entry['url']
                            self.bind_download_event(download_menu_item, url)

                    download_type_menu_item = device_menu.AppendSubMenu(download_menu, download_type.capitalize())
                    if download_type == "ota":
                        download_type_menu_item.SetBitmap(images.cloud_24.GetBitmap())
                    elif download_type == "factory":
                        download_type_menu_item.SetBitmap(images.factory_24.GetBitmap())

                    download_types_info.append({
                        'type': download_type,
                        'menu_item': download_type_menu_item,
                        'entries': entry_items,
                    })

                # Handle Beta downloads if they exist
                if 'beta' in device_data:
                    beta_menu = wx.Menu()
                    for beta_entry in device_data['beta']:
                        version = beta_entry['version']
                        sha256 = beta_entry['sha256']
                        menu_label = f"{version} ({device_label})"
                        menu_id = self.generate_unique_id()
                        beta_menu_item = beta_menu.Append(menu_id, menu_label, sha256)
                        if beta_menu_item is not None:
                            url = beta_entry['url']
                            self.bind_download_event(beta_menu_item, url)
                            beta_menu_item.SetBitmap(images.beta_24.GetBitmap())

                    beta_menu_item = device_menu.AppendSubMenu(beta_menu, _("Beta"))
                    beta_menu_item.SetBitmap(images.beta_24.GetBitmap())

                # Handle Canary downloads if they exist
                if 'canaries' in device_data:
                    canary_menu = wx.Menu()
                    for canary_entry in device_data['canaries']:
                        version = canary_entry.get('version')
                        sha256 = canary_entry.get('sha256')
                        menu_label = f"{version} ({device_label})"
                        menu_id = self.generate_unique_id()
                        canary_menu_item = canary_menu.Append(menu_id, menu_label, sha256)
                        if canary_menu_item is not None:
                            url = canary_entry.get('url')
                            self.bind_download_event(canary_menu_item, url)
                            canary_menu_item.SetBitmap(images.canary_24.GetBitmap())
                    canary_menu_item = device_menu.AppendSubMenu(canary_menu, _("Canary - Factory"))
                    canary_menu_item.SetBitmap(images.canary_24.GetBitmap())

                # Handle All Betas submenu
                if 'betas' in device_data:
                    all_betas_menu = wx.Menu()
                    for beta_entry in device_data['betas']:
                        version = beta_entry.get('version')
                        sha256 = beta_entry.get('sha256')
                        menu_label = f"{version} ({device_label})"
                        menu_id = self.generate_unique_id()
                        all_betas_menu_item = all_betas_menu.Append(menu_id, menu_label, sha256)
                        if all_betas_menu_item is not None:
                            url = beta_entry.get('url')
                            self.bind_download_event(all_betas_menu_item, url)
                            all_betas_menu_item.SetBitmap(images.all_betas_24.GetBitmap())
                    all_betas_menu_item = device_menu.AppendSubMenu(all_betas_menu, _("All Betas - Factory"))
                    all_betas_menu_item.SetBitmap(images.all_betas_24.GetBitmap())

                device_menu_item = None
                if device_type == 'phone':
                    device_menu_item = self.phones_menu.AppendSubMenu(device_menu, f"{device_id} ({device_label})")
                elif device_type == 'watch':
                    device_menu_item = self.watches_menu.AppendSubMenu(device_menu, f"{device_id} ({device_label})")

                if device_menu_item is not None:
                    self.device_entries[device_id] = {
                        'type': device_type,
                        'menu_item': device_menu_item,
                        'download_types': download_types_info,
                    }

            self.phone_menu_item = self.AppendSubMenu(self.phones_menu, _("Phones"))
            self.watches_menu_item = self.AppendSubMenu(self.watches_menu, _("Watches"))
            self.AppendSeparator()
            refresh_images_menu_item = self.Append(wx.ID_ANY, _("Refresh images list"))
            self.Bind(wx.EVT_MENU, self.on_refresh_google_images, refresh_images_menu_item)
            self.AppendSeparator()
            show_progress_menu_item = self.Append(wx.ID_ANY, _("Show Progress Window"))
            self.Bind(wx.EVT_MENU, self.on_show_progress_window, show_progress_menu_item)

            self.update_for_device(notify=True)

        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while building Google Images Menu.")
            traceback.print_exc()

    def update_for_device(self, notify=True):
        """Update menu icons, Device Image link button, and toast alert for the currently selected device."""
        try:
            empty_bitmap = wx.NullBitmap
            phone_icon = images.phone_green_24.GetBitmap()
            watch_icon = images.watch_green_24.GetBitmap()
            download_available = False
            dark_mode = theme.is_dark_mode()

            # Reset Device Image link button to default
            if hasattr(self.parent, 'firmware_button') and self.parent.firmware_button:
                self.parent.firmware_button.SetBitmap(make_bitmap_bundle(images.open_link_24, 20))
                self.parent.firmware_button.Refresh()

            # Reset previously highlighted device's menu items
            if self._highlighted_device_id and self._highlighted_device_id in self.device_entries:
                prev_entry = self.device_entries[self._highlighted_device_id]
                prev_item = prev_entry['menu_item']
                prev_item.SetBitmap(empty_bitmap)
                if not dark_mode and hasattr(prev_item, 'SetBackgroundColour'):
                    prev_item.SetBackgroundColour(wx.NullColour)
                for dt_info in prev_entry['download_types']:
                    if dt_info['type'] == 'ota':
                        dt_info['menu_item'].SetBitmap(images.cloud_24.GetBitmap())
                    elif dt_info['type'] == 'factory':
                        dt_info['menu_item'].SetBitmap(images.factory_24.GetBitmap())
                    for dl_item, _dl_date in dt_info['entries']:
                        dl_item.SetBitmap(empty_bitmap)
                        if not dark_mode and hasattr(dl_item, 'SetBackgroundColour'):
                            dl_item.SetBackgroundColour(wx.NullColour)
            self._highlighted_device_id = None

            device = get_phone()
            device_hardware = device.hardware if device else None
            device_firmware_date = device.firmware_date if device else None

            if device_hardware and device_hardware in self.device_entries:
                entry = self.device_entries[device_hardware]
                self._highlighted_device_id = device_hardware
                device_type = entry['type']
                device_icon = images.star_green_24.GetBitmap()

                for dt_info in entry['download_types']:
                    type_download_flag = False
                    for dl_item, download_date in dt_info['entries']:
                        is_newer = False
                        if device_firmware_date and download_date:
                            try:
                                is_newer = int(download_date) > int(device_firmware_date)
                            except (TypeError, ValueError):
                                is_newer = False
                        if is_newer:
                            if not dark_mode and hasattr(dl_item, 'SetBackgroundColour'):
                                dl_item.SetBackgroundColour((100, 155, 139, 255))
                            dl_item.SetBitmap(images.download_24.GetBitmap())
                            type_download_flag = True
                            download_available = True
                            device_icon = images.download_24.GetBitmap()
                            if device_type == "phone":
                                phone_icon = images.download_24.GetBitmap()
                            elif device_type == "watch":
                                watch_icon = images.download_24.GetBitmap()

                    if type_download_flag:
                        dt_info['menu_item'].SetBitmap(images.download_24.GetBitmap())

                device_menu_item = entry['menu_item']
                device_menu_item.SetBitmap(device_icon)
                if not dark_mode and hasattr(device_menu_item, 'SetBackgroundColour'):
                    device_menu_item.SetBackgroundColour((100, 155, 139, 255))

            if self.phone_menu_item is not None:
                self.phone_menu_item.SetBitmap(phone_icon)
            if self.watches_menu_item is not None:
                self.watches_menu_item.SetBitmap(watch_icon)

            if download_available:
                if notify:
                    self.parent.toast(_("Updates are available"), _("ℹ️ There are updates available for your device.\nCheck Google Images menu."))
                if hasattr(self.parent, 'firmware_button') and self.parent.firmware_button:
                    self.parent.firmware_button.SetBitmap(make_bitmap_bundle(images.open_link_red_24, 20))
                    self.parent.firmware_button.Refresh()

            return download_available
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while updating Google Images Menu for current device.")
            traceback.print_exc()
            return False

# ============================================================================
#                               Class GoogleImagesPopupMenu
# ============================================================================
class GoogleImagesPopupMenu(GoogleImagesBaseMenu):
    def __init__(self, parent, device=None, date_filter=None):
        super(GoogleImagesPopupMenu, self).__init__(parent)

        try:
            submenu_ota = None
            submenu_factory = None
            submenu_beta = None
            submenu_canary = None
            submenu_all_betas = None
            download_flag = False
            if device in self.data:
                device_data = self.data[device]

                submenu_ota = wx.Menu()
                submenu_factory = wx.Menu()
                submenu_beta = wx.Menu() if 'beta' in device_data else None
                download_flag = False

                for download_entry in reversed(device_data['ota']):
                    if download_entry['date'] is not None and (not date_filter or (date_filter is not None and int(download_entry['date']) >= int(date_filter))):
                        version = download_entry['version']
                        menu_label = f"{version} (OTA)"
                        menu_id = wx.NewId()
                        menu_item = submenu_ota.Append(menu_id, menu_label)
                        self.parent.Bind(wx.EVT_MENU, lambda event, u=download_entry['url']: self.on_download(u), menu_item)
                        if date_filter and int(download_entry['date']) != int(date_filter):
                            menu_item.SetBitmap(images.download_24.GetBitmap())
                            download_flag = True

                for download_entry in reversed(device_data['factory']):
                    if download_entry['date'] is not None and (not date_filter or (date_filter is not None and int(download_entry['date']) >= int(date_filter))):
                        version = download_entry['version']
                        menu_label = f"{version} (Factory)"
                        menu_id = wx.NewId()
                        menu_item = submenu_factory.Append(menu_id, menu_label)
                        self.parent.Bind(wx.EVT_MENU, lambda event, u=download_entry['url']: self.on_download(u), menu_item)
                        if date_filter and int(download_entry['date']) != int(date_filter):
                            menu_item.SetBitmap(images.download_24.GetBitmap())
                            download_flag = True

                # Add Beta submenu if beta data exists
                if submenu_beta and 'beta' in device_data:
                    for beta_entry in device_data['beta']:
                        version = beta_entry['version']
                        menu_label = f"{version}"
                        menu_id = wx.NewId()
                        menu_item = submenu_beta.Append(menu_id, menu_label)
                        self.parent.Bind(wx.EVT_MENU, lambda event, u=beta_entry['url']: self.on_download(u), menu_item)
                        menu_item.SetBitmap(images.beta_24.GetBitmap())

                # Add Canary submenu if canary data exists (apply date filter)
                submenu_canary = wx.Menu() if 'canaries' in device_data else None
                if submenu_canary and 'canaries' in device_data:
                    for canary_entry in device_data['canaries']:
                        entry_date = canary_entry.get('date')
                        # only include canary entries that have a parsable date and are not older than the current device firmware
                        if entry_date is not None and (not date_filter or (date_filter is not None and int(entry_date) >= int(date_filter))):
                            version = canary_entry.get('version')
                            menu_label = f"{version}"
                            menu_id = wx.NewId()
                            menu_item = submenu_canary.Append(menu_id, menu_label)
                            self.parent.Bind(wx.EVT_MENU, lambda event, u=canary_entry.get('url'): self.on_download(u), menu_item)
                            # mark as downloadable if it's newer than the installed build
                            if date_filter and int(entry_date) != int(date_filter):
                                menu_item.SetBitmap(images.download_24.GetBitmap())
                                # prefer canary icon but show download badge semantics by setting download icon
                            else:
                                menu_item.SetBitmap(images.canary_24.GetBitmap())

                # Add All Betas submenu if aggregated betas exist (apply date filter)
                submenu_all_betas = wx.Menu() if 'betas' in device_data else None
                if submenu_all_betas and 'betas' in device_data:
                    for beta_entry in device_data['betas']:
                        entry_date = beta_entry.get('date')
                        if entry_date is not None and (not date_filter or (date_filter is not None and int(entry_date) >= int(date_filter))):
                            version = beta_entry.get('version')
                            menu_label = f"{version}"
                            menu_id = wx.NewId()
                            menu_item = submenu_all_betas.Append(menu_id, menu_label)
                            self.parent.Bind(wx.EVT_MENU, lambda event, u=beta_entry.get('url'): self.on_download(u), menu_item)
                            if date_filter and int(entry_date) != int(date_filter):
                                menu_item.SetBitmap(images.download_24.GetBitmap())
                            else:
                                menu_item.SetBitmap(images.all_betas_24.GetBitmap())

            with contextlib.suppress(Exception):
                if submenu_ota:
                    ota_menu_item = self.AppendSubMenu(submenu_ota, _("OTA"))
                    ota_menu_item.SetBitmap(images.download_24.GetBitmap() if download_flag else images.cloud_24.GetBitmap())
                if submenu_factory:
                    factory_menu_item = self.AppendSubMenu(submenu_factory, _("Factory"))
                    factory_menu_item.SetBitmap(images.download_24.GetBitmap() if download_flag else images.factory_24.GetBitmap())
                if submenu_beta:
                    beta_menu_item = self.AppendSubMenu(submenu_beta, _("Beta"))
                    beta_menu_item.SetBitmap(images.beta_24.GetBitmap())
                if submenu_canary:
                    canary_menu_item = self.AppendSubMenu(submenu_canary, _("Canary - Factory"))
                    canary_menu_item.SetBitmap(images.canary_24.GetBitmap())
                if submenu_all_betas:
                    all_betas_menu_item = self.AppendSubMenu(submenu_all_betas, _("All Betas - Factory"))
                    all_betas_menu_item.SetBitmap(images.all_betas_24.GetBitmap())

        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while building Google Images Popup Menu.")
            traceback.print_exc()


# ============================================================================
#                               Class PixelFlasher
# ============================================================================
class PixelFlasher(wx.Frame):
    def __init__(self, parent, title):
        config_file = get_config_file_path()
        self.config = Config.load(config_file)
        self.init_complete = False
        self.device_monitor: DeviceMonitor | None = None
        self._last_disconnected_selected_id: str | None = None
        self.wipe = False
        self.tools = []
        set_config(self.config)
        init_db()
        # Remove leftover swap files from a previous in-app update attempt
        self_update.cleanup_stale_updates()
        wx.Frame.__init__(self, parent, -1, title, size=wx.DefaultSize,
            style=wx.DEFAULT_FRAME_STYLE | wx.NO_FULL_REPAINT_ON_RESIZE | wx.SYSTEM_MENU | wx.CLOSE_BOX)

        # Migrate legacy configs that persisted raw physical pixels into logical DIPs
        if not getattr(self.config, 'geometry_in_dip', True):
            dpi_scale = max(1.0, float(self.GetDPIScaleFactor()))
            if dpi_scale > 1.0:
                if self.config.width:
                    self.config.width = int(round(self.config.width / dpi_scale))
                if self.config.height:
                    self.config.height = int(round(self.config.height / dpi_scale))
                if self.config.magisk_width:
                    self.config.magisk_width = int(round(self.config.magisk_width / dpi_scale))
                if self.config.magisk_height:
                    self.config.magisk_height = int(round(self.config.magisk_height / dpi_scale))
                if self.config.pif_width:
                    self.config.pif_width = int(round(self.config.pif_width / dpi_scale))
                if self.config.pif_height:
                    self.config.pif_height = int(round(self.config.pif_height / dpi_scale))
            self.config.geometry_in_dip = True

        # set the language
        if hasattr(self.config, 'language') and self.config.language:
            set_language(self.config.language)
        else:
            set_language('en')

        self.toolbar_flags = self.get_toolbar_config()

        self._build_status_bar()
        self._set_icons()
        self._build_menu_bar()
        self._init_ui()

        saved_pos = None
        if (
            not self.config.first_run
            and self.config.pos_x is not None
            and self.config.pos_y is not None
            and self.config.pos_x > -10000
            and self.config.pos_y > -10000
        ):
            saved_pos = (self.config.pos_x, self.config.pos_y)

        restore_window_geometry(
            self,
            None if self.config.first_run else self.config.width,
            None if self.config.first_run else self.config.height,
            default_dip=(MAIN_WIDTH, MAIN_HEIGHT),
            is_dip=True,
            min_dip=(560, 400),
            saved_pos=saved_pos,
            max_ratio=0.94,
        )
        pos = self.GetPosition()
        self.config.pos_x = pos.x
        self.config.pos_y = pos.y

        self.redirect_text = RedirectText(self.console_ctrl)
        sys.stdout = self.redirect_text
        sys.stderr = self.redirect_text

        self.resizing = False
        if not dont_initialize:
            self.initialize()
        set_window_shown(True)
        self.Show(True)

    def get_progress_window(self):
        if not hasattr(self, 'download_progress_window') or self.download_progress_window is None:
            from download_progress import DownloadProgressWindow
            self.download_progress_window = DownloadProgressWindow(self)
        return self.download_progress_window


    # -----------------------------------------------
    #                  initialize
    # -----------------------------------------------
    def initialize(self):
        set_operation_busy(True)
        try:
            profiler = None
            if do_profiling:
                profiler = cProfile.Profile()
                profiler.enable()
            t = f":{datetime.now():%Y-%m-%d %H:%M:%S}"
            print(f"PixelFlasher {VERSION} started on {t}")
            puml(f"{t};\n")
            puml(f":PixelFlasher {VERSION} started;<<#palegreen>>\n")
            start = time.time()

            print(f"Platform: {sys.platform}")
            puml(f"note left:Platform: {sys.platform}\n")
            # check timezone
            timezone_offset = time.timezone if (time.localtime().tm_isdst == 0) else time.altzone
            print(f"System Timezone: {time.tzname} Offset: {timezone_offset / 60 / 60 * -1}")
            print(f"Configuration Folder Path: {get_config_path()}")
            print(f"Configuration File Path: {get_config_file_path()}")

            puml(":Loading Configuration;\n")
            puml(f"note left: {get_config_path()}\n")
            # load verbose settings
            if self.config.verbose:
                self.verbose_checkBox.SetValue(self.config.verbose)
                set_verbose(self.config.verbose)
            if self.config.first_run:
                print("First Run: No previous configuration file is found.")
                self.config.save(get_config_file_path())
            else:
                print(f"{json.dumps(self.config.data, indent=4, sort_keys=True)}")
                puml("note right\n")
                puml(f"{json.dumps(self.config.data, indent=4, sort_keys=True)}\n")
                puml("end note\n")

            # enable / disable advanced_options
            if self.config.advanced_options:
                self._advanced_options_hide(False)
            else:
                self._advanced_options_hide(True)

            # check codepage
            print(f"System Default Encoding: {sys.getdefaultencoding()}")
            print(f"File System Encoding:    {sys.getfilesystemencoding()}")
            get_code_page()

            # delete specified libraries from the bundle
            print(f"Bundle Directory: {get_bundle_dir()}")
            delete_bundled_library(self.config.delete_bundled_libs)

            # Get Available Memory
            free_memory, total_memory = get_free_memory()
            formatted_free_memory = format_memory_size(free_memory)
            formatted_total_memory = format_memory_size(total_memory)
            print(f"Available Free Memory: {formatted_free_memory} / {formatted_total_memory}")

            # Get available free disk on system drive
            print(f"Available Free Disk on system drive: {str(get_free_space())} GB")
            print(f"Available Free Disk on PixelFlasher data drive: {str(get_free_space(get_config_path()))} GB\n")

            # load android_versions into a dict.
            file_path = None
            try:
                file_path = os.path.join(get_bundle_dir(), 'android_versions.json')
                encoding = detect_encoding(file_path)
                with open(file_path, 'r', encoding=encoding, errors="replace") as file:
                    android_versions = json.load(file)
                set_android_versions(android_versions)
            except Exception as e:
                print(f"Error: Unable to load {file_path} {e}")

            # load android_devices into a dict.
            try:
                file_path = os.path.join(get_bundle_dir(), 'android_devices.json')
                encoding = detect_encoding(file_path)
                with open(file_path, 'r', encoding=encoding, errors="replace") as file:
                    android_devices = json.load(file)
                set_android_devices(android_devices)
            except Exception as e:
                print(f"Error: Unable to load {file_path} {e}")

            # clear file_path
            file_path = None

            set_rooting_app_packages(self.config.rooting_app_packages)

            # load the low_mem settings
            set_low_memory(self.config.low_mem)

            # load Linux Shell
            set_linux_shell(self.config.linux_shell)

            # load macOS Terminal
            set_macos_terminal(self.config.macos_terminal)

            # load firmware_has_init_boot
            set_firmware_has_init_boot(self.config.firmware_has_init_boot)

            # load rom_has_init_boot
            set_rom_has_init_boot(self.config.rom_has_init_boot)

            # extract firmware info
            try:
                if self.config.firmware_path and os.path.exists(self.config.firmware_path):
                    self.firmware_picker.SetPath(self.config.firmware_path)
                    firmware = ntpath.basename(self.config.firmware_path)
                    filename, extension = os.path.splitext(firmware)
                    extension = extension.lower()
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
                        except Exception as e:
                            set_firmware_model(None)
                            set_firmware_id(filename)
                    set_ota(self, self.config.firmware_is_ota)
                    if self.config.check_for_firmware_hash_validity:
                        if self.config.firmware_sha256:
                            print("Using previously stored firmware SHA-256 ...")
                            firmware_hash = self.config.firmware_sha256
                        else:
                            print("Computing firmware SHA-256 ...")
                            firmware_hash = sha256(self.config.firmware_path)
                            self.config.firmware_sha256 = firmware_hash
                        print(f"Firmware SHA-256: {firmware_hash}")
                        self.firmware_picker.SetToolTip(_("SHA-256: %s") % firmware_hash)
                        # Check to see if the first 8 characters of the checksum is in the filename, Google published firmwares do have this.
                        if firmware_hash[:8] in self.config.firmware_path:
                            print(f"✅ Expected to match {firmware_hash[:8]} in the firmware filename and did. This is good!")
                            puml(f":Checksum matches portion of the firmware filename {self.config.firmware_path};<<#CDFFC8>>\n")
                            # self.toast(_("Firmware SHA256"), _("✅ SHA256 of the selected file matches the segment in the filename."))
                            set_firmware_hash_validity(True)
                        else:
                            print(f"⚠️ WARNING: Expected to match {firmware_hash[:8]} in the firmware filename but didn't, please double check to make sure the checksum is good.")
                            puml(":Unable to match the checksum in the filename;<<#orange>>\n")
                            self.toast(_("Firmware SHA256"), _("⚠️ WARNING! SHA256 of the selected file does not match segments in the filename.\nPlease double check to make sure the checksum is good."))
                            set_firmware_hash_validity(False)
                    package_sig = get_firmware_id()
                    if package_sig:
                        ensure_firmware_bootloader_metadata(
                            self.config.firmware_path,
                            package_sig,
                            get_ota(),
                            force_print=True,
                        )
            except Exception as e:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while extracting firmware info during initialization.")
                traceback.print_exc()

            # check platform tools
            res_sdk = -1
            try:
                # If platform tools are not found, see if we're running NixOS
                if  not self.config.platform_tools_path and not sys.platform == "win32" and os.path.exists('/etc/NIXOS'):
                    self.config.platform_tools_path = '/run/current-system/sw/bin/'
                res_sdk = check_platform_tools(self)
                if res_sdk != -1:
                    # load platform tools value
                    if self.config.platform_tools_path and get_adb() and get_fastboot():
                        self.platform_tools_picker.SetPath(self.config.platform_tools_path)

                    # if adb is found, display the version
                    if get_sdk_version():
                        self.platform_tools_label.SetLabel(_("Android Platform Tools\nVersion %s") % get_sdk_version())
            except Exception as e:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while checking for platform tools during initialization.")
                traceback.print_exc()

            # load custom_rom settings
            try:
                self.custom_rom_checkbox.SetValue(self.config.custom_rom)
                if self.config.custom_rom_path and os.path.exists(self.config.custom_rom_path):
                    self.custom_rom.SetPath(self.config.custom_rom_path)
                    set_custom_rom_id(os.path.splitext(ntpath.basename(self.config.custom_rom_path))[0])
                    if self.config.rom_sha256:
                        rom_hash = self.config.rom_sha256
                    else:
                        rom_hash = sha256(self.config.custom_rom_path)
                        self.config.rom_sha256 = rom_hash
                    self.custom_rom.SetToolTip(_("SHA-256: %s") % rom_hash)
            except Exception as e:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while checking for custom rom during initialization.")
                traceback.print_exc()

            # refresh boot.img list
            try:
                populate_boot_list(self)
            except Exception as e:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while populating boot list during initialization.")
                traceback.print_exc()

            # set the flash mode
            mode = self.config.flash_mode

            # set flash option
            self.flash_both_slots_checkBox.SetValue(self.config.flash_both_slots)
            self.flash_to_inactive_slot_checkBox.SetValue(self.config.flash_to_inactive_slot)
            self.disable_verity_checkBox.SetValue(self.config.disable_verity)
            self.disable_verification_checkBox.SetValue(self.config.disable_verification)
            self.fastboot_force_checkBox.SetValue(self.config.fastboot_force)
            self.fastboot_verbose_checkBox.SetValue(self.config.fastboot_verbose)
            self.temporary_root_checkBox.SetValue(self.config.temporary_root)
            self.no_reboot_checkBox.SetValue(self.config.no_reboot)
            self.wipe_checkBox.SetValue(self.wipe)

            # get the image choice and update UI
            set_image_mode(self.image_choice.Items[self.image_choice.GetSelection()])

            # set the state of flash button.
            try:
                set_flash_button_state(self)
            except Exception as e:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while setting flash button state during initialization.")
                traceback.print_exc()

            # update the custom flash options
            try:
                self._update_custom_flash_options()
            except Exception as e:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while updating custom flash options during initialization.")
                traceback.print_exc()

            # check for connected devices
            try:
                if res_sdk != -1:
                    print("\nLoading Device list ...")
                    puml(":Loading device list;\n", True)
                    print("This could take a while, please be patient.\n")

                    debug("Populate device list")
                    connected_devices = get_connected_devices()
                    print(f"Discovered {len(connected_devices)} device(s) connected.")
                    self._set_device_choice_items(connected_devices)
                    d_list_string = '\n'.join(connected_devices)
                    puml(f"note right\n{d_list_string}\nend note\n")

                    # select configured device
                    debug("select configured device")
                    self._select_configured_device(is_init=True)
                    self._refresh_ui()

                    # Refresh the Devices menu to show detected devices
                    wx.CallAfter(self._build_devices_menu)
                if not getattr(self, '_google_images_menu_built', False):
                    self.update_google_images_menu(update_icons_only=False)
            except Exception as e:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while checking for connected devices during initialization.")
                traceback.print_exc()

            # check version if we are running the latest
            skipped_version = getattr(self.config, 'update_skip_version', '') or ''
            if self.config.update_check:
                l_version = check_latest_version()
                if l_version:
                    try:
                        if parse(VERSION) < parse(l_version) and skipped_version != l_version:
                            print(f"\nA newer PixelFlasher v{l_version} can be downloaded from:")
                            print("https://github.com/badabing2005/PixelFlasher/releases/latest")
                            from About import AboutDlg
                            about = AboutDlg(self)
                            about.ShowModal()
                            about.Destroy()
                            if getattr(self, '_pf_restart_pending', False):
                                try:
                                    wx.GetApp().ExitMainLoop()
                                except Exception:
                                    pass
                                return
                    except Exception as e:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while checking for updates")
                        traceback.print_exc()
            end = time.time()
            print(f"Total Load time: {math.ceil(end - start)} seconds")

            # set the ui fonts
            try:
                self.set_ui_fonts()
            except Exception as e:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while setting ui fonts.")
                traceback.print_exc()

            # update widgets
            try:
                self.update_widget_states()
            except Exception as e:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while checking update_widget_states.")
                traceback.print_exc()

            self.spinner.Hide()
            self.spinner_label.Hide()
            self.init_complete = True
            self._sync_device_monitor_state()

            if do_profiling and profiler:
                profiler.disable()
                stats = pstats.Stats(profiler).sort_stats('tottime')  # 'tottime' for total time
                stats.print_stats()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error during initialization.")
            traceback.print_exc()
        finally:
            self.init_complete = True
            set_operation_busy(False)

    # -----------------------------------------------
    #           change_logfile
    # -----------------------------------------------
    def change_logfile(self, new_logfile_path):
        """Change the logfile to a new one."""
        self.redirect_text.set_logfile(new_logfile_path)

    # -----------------------------------------------
    #           reset_logfile
    # -----------------------------------------------
    def reset_logfile(self):
        """Reset the logfile to the original one."""
        self.redirect_text.reset_logfile()

    # -----------------------------------------------
    #           get_language_name
    # -----------------------------------------------
    def get_language_name(self, lang_code: str) -> str:
        """Return human-readable language name for language code"""
        return LANGUAGE_NAMES.get(lang_code, lang_code)

    # -----------------------------------------------
    #           on_language_change
    # -----------------------------------------------
    def on_language_change(self, lang_code):
        """Handle language change from menu"""
        if set_language(lang_code):
            # Save the language to configuration
            self.config.language = lang_code
            set_config(self.config)
            self.config.save(get_config_file_path())

            # Update menu items
            for code, menu_item in self.language_menu_items.items():
                menu_item.Check(code == lang_code)

            # Update the Language menu text itself
            lang_menu = self.menuBar.FindMenu(_("&Language"))
            if lang_menu != wx.NOT_FOUND:
                self.menuBar.SetMenuLabel(lang_menu, _("&Language"))

            print(f"Language changed to {lang_code}, a PixelFlasher restart is required.")
            self.prompt_restart_for_language(lang_code)
            return True
        return False

    # -----------------------------------------------
    #           prompt_restart_for_language
    # -----------------------------------------------
    def prompt_restart_for_language(self, lang_code, parent=None):
        """Notify user of language change and offer a Restart Now button."""
        dlg_parent = parent if parent is not None else self
        choice = show_confirm_dialog(
            dlg_parent,
            _("Language Changed"),
            _("Language changed to %s. A restart is required for translations to apply.") % self.get_language_name(lang_code),
            yes_label=_("Restart Now"),
            no_label=_("Later"),
            geometry_key="confirm_restart_language",
        )

        if choice == wx.ID_YES:
            wx.CallAfter(self.restart_app)

    # -----------------------------------------------
    #           on_theme_change
    # -----------------------------------------------
    def on_theme_change(self, theme_mode):
        """Handle theme mode change from menu or settings."""
        theme_mode = theme.normalize_theme(theme_mode)
        self.config.theme = theme_mode
        set_config(self.config)
        self.config.save(get_config_file_path())

        if hasattr(self, 'theme_menu_items'):
            target_item = self.theme_menu_items.get(theme_mode)
            if target_item is not None:
                target_item.Check(True)

        print(f"Theme changed to {theme_mode}, a PixelFlasher restart is required.")
        self.prompt_restart_for_theme(theme_mode)
        return True

    # -----------------------------------------------
    #           prompt_restart_for_theme
    # -----------------------------------------------
    def prompt_restart_for_theme(self, theme_mode, parent=None):
        """Notify user of theme change and offer a Restart Now button."""
        theme_mode = theme.normalize_theme(theme_mode)
        theme_labels = {
            theme.THEME_SYSTEM: _("System (Auto)"),
            theme.THEME_LIGHT: _("Light"),
            theme.THEME_DARK: _("Dark"),
        }
        label = theme_labels.get(theme_mode, theme_mode)
        dlg_parent = parent if parent is not None else self
        if sys.platform == "win32" and not theme.supports_app_appearance() and theme_mode != theme.THEME_LIGHT:
            wx.MessageBox(
                _("Theme saved as %s, but Windows dark mode requires wxPython 4.3 or newer (currently %s).") % (label, wx.__version__),
                _("Theme Changed"),
                wx.OK | wx.ICON_INFORMATION,
                parent=dlg_parent,
            )
            return

        choice = show_confirm_dialog(
            dlg_parent,
            _("Theme Changed"),
            _("Theme changed to %s. A restart is required for the theme to apply.") % label,
            yes_label=_("Restart Now"),
            no_label=_("Later"),
            geometry_key="confirm_restart_theme",
        )

        if choice == wx.ID_YES:
            wx.CallAfter(self.restart_app)

    # -----------------------------------------------
    #           restart_app
    # -----------------------------------------------
    def restart_app(self):
        """Save state, spawn a fresh PixelFlasher instance, and exit cleanly."""
        try:
            if not self.IsIconized() and not self.IsMaximized():
                self.config.pos_x, self.config.pos_y = self.GetPosition()
                dip_wh = save_window_size_dip(self)
                if dip_wh is not None:
                    self.config.width, self.config.height = dip_wh
            self.config.save(get_config_file_path())
        except Exception:
            traceback.print_exc()

        with contextlib.suppress(Exception):
            monitor = getattr(self, 'device_monitor', None)
            if monitor is not None:
                monitor.stop()

        clean_env = self_update._build_clean_env()
        extra_args = list(sys.argv[1:])
        if getattr(sys, 'frozen', False):
            exe_path = os.path.abspath(sys.executable)
            # On macOS .app bundles, relaunch via `open -n <App.app> --args ...`
            if sys.platform == "darwin" and ".app/Contents/MacOS/" in exe_path:
                app_bundle = exe_path.split("/Contents/MacOS/")[0]
                cmd = ["open", "-n", app_bundle]
                if extra_args:
                    cmd.extend(["--args", *extra_args])
            else:
                cmd = [exe_path, *extra_args]
            cwd = os.path.dirname(exe_path)
        else:
            script_path = os.path.abspath(sys.argv[0])
            cmd = [sys.executable, script_path, *extra_args]
            cwd = os.getcwd()

        try:
            import subprocess
            want_console = any(a in ("-l", "--console", "-lc", "--console-only") for a in extra_args)
            popen_kwargs = {
                "cwd": cwd,
                "env": clean_env,
                "stdin": subprocess.DEVNULL,
                "close_fds": True,
            }
            if sys.platform == "win32":
                if want_console:
                    popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                else:
                    popen_kwargs["stdout"] = subprocess.DEVNULL
                    popen_kwargs["stderr"] = subprocess.DEVNULL
                    popen_kwargs["creationflags"] = (
                        getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                        | getattr(subprocess, "CREATE_NO_WINDOW", 0)
                    )
            else:
                popen_kwargs["start_new_session"] = True
            subprocess.Popen(cmd, **popen_kwargs)
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to restart PixelFlasher: {e}")
            traceback.print_exc()
            wx.MessageBox(
                _("Failed to restart PixelFlasher automatically. Please restart manually.\n\n%s") % e,
                _("Restart Failed"),
                wx.OK | wx.ICON_ERROR,
                parent=self,
            )
            return

        self._pf_restart_pending = True
        self.Close(True)

    # -----------------------------------------------
    #           enable_disable_radio_buttons
    # -----------------------------------------------
    def enable_disable_radio_button(self, name, state, selected=False, just_select=False):
        radio_buttons = self.mode_sizer.GetChildren()
        if isinstance(name, str):
            for child in radio_buttons:
                radio_button = child.GetWindow()
                if isinstance(radio_button, wx.RadioButton) and radio_button.GetName() == f"mode-{name}":
                    if not just_select:
                        radio_button.Enable(state)
                    if state and selected:
                        radio_button.SetValue(True)

    # -----------------------------------------------
    #                  set_ui_fonts
    # -----------------------------------------------
    def set_ui_fonts(self):
        if self.config.customize_font:
            font = wx.Font(self.config.pf_font_size, family=wx.FONTFAMILY_DEFAULT, style=wx.FONTSTYLE_NORMAL, weight=wx.FONTWEIGHT_NORMAL, underline=False, faceName=self.config.pf_font_face)

            # device list
            self.device_choice.SetFont(font)

            # boot img list
            self.list.SetFont(font)
            theme.apply_list_header_style(self.list, wx.Font(font), accent_text=True)

            # console
            self.console_ctrl.SetFont(font)
            theme.apply_console_style(self.console_ctrl)
        else:
            ui_font = get_base_font(self)
            mono_font = get_mono_font(self)
            header_font = get_list_header_font(self, bold=False)

            # device list
            self.device_choice.SetFont(mono_font)

            # boot img list
            theme.apply_list_header_style(self.list, header_font, accent_text=True)
            if sys.platform == "win32":
                self.list.SetFont(ui_font)
            else:
                self.list.SetFont(mono_font)

            # console
            self.console_ctrl.SetFont(mono_font)
            theme.apply_console_style(self.console_ctrl)

        # Keep boot list height proportional to the active font while allowing horizontal shrinking
        if hasattr(self, 'list'):
            list_h = max(dip(self, 96), self.list.GetCharHeight() * 6)
            self.list.SetMinSize(wx.Size(dip(self, 120), list_h))

        if hasattr(self, '_update_uniform_button_widths'):
            self._update_uniform_button_widths()

        self._refresh_ui()

    # -----------------------------------------------
    #                  _set_icons
    # -----------------------------------------------
    def _set_icons(self):
        self.SetIcon(images.Icon_dark_256.GetIcon())

    # -----------------------------------------------
    #                  _build_status_bar
    # -----------------------------------------------
    def _build_status_bar(self):
        self.statusBar = self.CreateStatusBar(2, wx.STB_SIZEGRIP)
        self.statusBar.SetStatusWidths([-2, -1])
        status_text = _("Welcome to PixelFlasher %s by Badabing2005") % VERSION
        self.statusBar.SetStatusText(status_text, 0)

    # -----------------------------------------------
    #                  _build_toolbar
    # -----------------------------------------------
    def _build_toolbar(self, flags, destroy=False):
        try:
            old_tb = getattr(self, 'tb', None)
            if destroy and old_tb is not None:
                old_tb.Destroy()
                self.tb = None
            old_sep = getattr(self, 'tb_separator', None)
            if old_sep is not None:
                old_sep.Destroy()
                self.tb_separator = None

            tb = ResponsiveToolBar(self, flags)
            self.tb = tb

            # Use 24x24 logical DIP icons backed by high-res 64px BitmapBundles:
            # compact on 800x600/laptops, crisp 36px at 150%, 48px at 200%/Retina 4K.
            tb_dip = 24
            tsize = dip_size(tb, tb_dip, tb_dip)
            null_bmp = wx.BitmapBundle(wx.NullBitmap)
            tb.SetToolBitmapSize(tsize)

            def _tb_icon(embedded_img):
                return make_bitmap_bundle(embedded_img, tb_dip)

            # Install APK
            if self.config.toolbar['visible']['install_apk']:
                tb.AddTool(toolId=5, label=_("Install APK"), bitmap=_tb_icon(images.install_apk_64), bmpDisabled=null_bmp, kind=wx.ITEM_NORMAL, shortHelp=_("Install APK on the device"), longHelp=_("Install APK on the device"), clientData=None)
                self.Bind(wx.EVT_TOOL, self.OnToolClick, id=5)
                self.Bind(wx.EVT_TOOL_RCLICKED, self.OnToolRClick, id=5)

            # Package Manager
            if self.config.toolbar['visible']['package_manager']:
                tb.AddTool(toolId=8, label=_("App Manager"), bitmap=_tb_icon(images.packages_64), bmpDisabled=null_bmp, kind=wx.ITEM_NORMAL, shortHelp=_("Package Manager"), longHelp=_("Manage Apps / Packages"), clientData=None)
                self.Bind(wx.EVT_TOOL, self.OnToolClick, id=8)
                self.Bind(wx.EVT_TOOL_RCLICKED, self.OnToolRClick, id=8)

            # separator
            if self.config.toolbar['visible']['install_apk'] or self.config.toolbar['visible']['package_manager']:
                tb.AddSeparator()

            # Shell
            if self.config.toolbar['visible']['adb_shell']:
                tb.AddTool(toolId=10, label=_("ADB Shell"), bitmap=_tb_icon(images.shell_64), bmpDisabled=null_bmp, kind=wx.ITEM_NORMAL, shortHelp=_("Open ADB shell to the device."), longHelp=_("Open adb shell to the device"), clientData=None)
                self.Bind(wx.EVT_TOOL, self.OnToolClick, id=10)
                self.Bind(wx.EVT_TOOL_RCLICKED, self.OnToolRClick, id=10)

            # Scrcpy
            if self.config.toolbar['visible']['scrcpy']:
                tb.AddTool(toolId=15, label=_("Scrcpy"), bitmap=_tb_icon(images.scrcpy_64), bmpDisabled=null_bmp, kind=wx.ITEM_NORMAL, shortHelp=_("Launch Screen Copy"), longHelp=_("Launch Screen Copy"), clientData=None)
                self.Bind(wx.EVT_TOOL, self.OnToolClick, id=15)
                self.Bind(wx.EVT_TOOL_RCLICKED, self.OnToolRClick, id=15)

            # Device Info
            if self.config.toolbar['visible']['device_info']:
                tb.AddTool(toolId=20, label=_("Device Info"), bitmap=_tb_icon(images.about_64), bmpDisabled=null_bmp, kind=wx.ITEM_NORMAL, shortHelp=_("Dump Full Device Info"), longHelp=_("Dump Full Device Info"), clientData=None)
                self.Bind(wx.EVT_TOOL, self.OnToolClick, id=20)
                self.Bind(wx.EVT_TOOL_RCLICKED, self.OnToolRClick, id=20)

            # Check Verity / Verification
            # if self.config.toolbar['visible']['check_verity']:
            #     tb.AddTool(toolId=30, label=_("Verify"), bitmap=_tb_icon(images.shield_64), bmpDisabled=null_bmp, kind=wx.ITEM_NORMAL, shortHelp=_("Check Verity / Verification status"), longHelp=_("Check Verity / Verification status"), clientData=None)
            #     self.Bind(wx.EVT_TOOL, self.OnToolClick, id=30)
            #     self.Bind(wx.EVT_TOOL_RCLICKED, self.OnToolRClick, id=30)

            # Partition Manager
            if self.config.toolbar['visible']['partition_manager'] and self.config.advanced_options:
                tb.AddTool(toolId=40, label=_("Partitions"), bitmap=_tb_icon(images.partition_64), bmpDisabled=null_bmp, kind=wx.ITEM_NORMAL, shortHelp=_("Partition Manager"), longHelp=_("Partition Manager"), clientData=None)
                self.Bind(wx.EVT_TOOL, self.OnToolClick, id=40)
                self.Bind(wx.EVT_TOOL_RCLICKED, self.OnToolRClick, id=40)

            # Check keybox.xml
            if self.config.toolbar['visible']['check_keybox']:
                tb.AddTool(toolId=45, label=_("Check KB"), bitmap=_tb_icon(images.cert_64), bmpDisabled=null_bmp, kind=wx.ITEM_NORMAL, shortHelp=_("Check keybox.xml"), longHelp=_("Check keybox.xml"), clientData=None)
                self.Bind(wx.EVT_TOOL, self.OnToolClick, id=45)
                self.Bind(wx.EVT_TOOL_RCLICKED, self.OnToolRClick, id=45)

            # PI Analysis Report
            if self.config.toolbar['visible']['pi_analysis_report']:
                tb.AddTool(toolId=50, label=_("PI Analysis Report"), bitmap=_tb_icon(images.analyze_64), bmpDisabled=null_bmp, kind=wx.ITEM_NORMAL, shortHelp=_("PI Analysis Report"), longHelp=_("PI Analysis Report"), clientData=None)
                self.Bind(wx.EVT_TOOL, self.OnToolClick, id=50)
                self.Bind(wx.EVT_TOOL_RCLICKED, self.OnToolRClick, id=50)

            # separator
            with contextlib.suppress(Exception):
                if self.config.toolbar['visible']['adb_shell'] or self.config.toolbar['visible']['scrcpy'] or self.config.toolbar['visible']['device_info'] or self.config.toolbar['visible'].get('check_verity') or self.config.toolbar['visible']['check_keybox'] or self.config.toolbar['visible']['pi_analysis_report'] or (self.config.toolbar['visible']['partition_manager'] and self.config.advanced_options):
                    tb.AddSeparator()

            # Switch Slot
            if self.config.toolbar['visible']['switch_slot'] and self.config.advanced_options:
                tb.AddTool(toolId=100, label=_("Switch Slot"), bitmap=_tb_icon(images.switch_slot_64), bmpDisabled=null_bmp, kind=wx.ITEM_NORMAL, shortHelp=_("Switch to the other Slot"), longHelp=_("Switch to the other Slot"), clientData=None)
                self.Bind(wx.EVT_TOOL, self.OnToolClick, id=100)
                self.Bind(wx.EVT_TOOL_RCLICKED, self.OnToolRClick, id=100)
                # separator
                tb.AddSeparator()

            # Reboot to System
            if self.config.toolbar['visible']['reboot_system']:
                tb.AddTool(toolId=110, label=_("System"), bitmap=_tb_icon(images.reboot_system_64), bmpDisabled=null_bmp, kind=wx.ITEM_NORMAL, shortHelp=_("Reboot to System"), longHelp=_("Reboot to System"), clientData=None)
                self.Bind(wx.EVT_TOOL, self.OnToolClick, id=110)
                self.Bind(wx.EVT_TOOL_RCLICKED, self.OnToolRClick, id=110)

            # Reboot to Bootloader
            if self.config.toolbar['visible']['reboot_bootloader']:
                tb.AddTool(toolId=120, label=_("Bootloader"), bitmap=_tb_icon(images.reboot_bootloader_64), bmpDisabled=null_bmp, kind=wx.ITEM_NORMAL, shortHelp=_("Reboot to Bootloader"), longHelp=_("Reboot to Bootloader"), clientData=None)
                self.Bind(wx.EVT_TOOL, self.OnToolClick, id=120)
                self.Bind(wx.EVT_TOOL_RCLICKED, self.OnToolRClick, id=120)

            # Reboot to fastbootd
            if self.config.toolbar['visible']['reboot_fastbootd']:
                tb.AddTool(toolId=125, label=_("Fastbootd"), bitmap=_tb_icon(images.reboot_fastbootd_64), bmpDisabled=null_bmp, kind=wx.ITEM_NORMAL, shortHelp=_("Reboot to userspace fastboot (fastbootd)"), longHelp=_("Reboot to userspace fastboot (fastbootd)"), clientData=None)
                self.Bind(wx.EVT_TOOL, self.OnToolClick, id=125)
                self.Bind(wx.EVT_TOOL_RCLICKED, self.OnToolRClick, id=125)

            # Reboot to Recovery
            if self.config.toolbar['visible']['reboot_recovery'] and self.config.advanced_options:
                tb.AddTool(toolId=130, label=_("Recovery"), bitmap=_tb_icon(images.reboot_recovery_64), bmpDisabled=null_bmp, kind=wx.ITEM_NORMAL, shortHelp=_("Reboot to Recovery"), longHelp=_("Reboot to Recovery"), clientData=None)
                self.Bind(wx.EVT_TOOL, self.OnToolClick, id=130)
                self.Bind(wx.EVT_TOOL_RCLICKED, self.OnToolRClick, id=130)

            # Reboot to Interactive Recovery
            if self.config.toolbar['visible']['reboot_recovery_interactive'] and self.config.advanced_options:
                tb.AddTool(toolId=135, label=_("iRecovery"), bitmap=_tb_icon(images.reboot_irecovery_64), bmpDisabled=null_bmp, kind=wx.ITEM_NORMAL, shortHelp=_("Reboot to Interactive Recovery"), longHelp=_("Reboot to Interactive Recovery"), clientData=None)
                self.Bind(wx.EVT_TOOL, self.OnToolClick, id=135)
                self.Bind(wx.EVT_TOOL_RCLICKED, self.OnToolRClick, id=135)

            # Reboot to Safe Mode
            if self.config.toolbar['visible']['reboot_safe_mode'] and self.config.advanced_options:
                tb.AddTool(toolId=140, label=_("Safe Mode"), bitmap=_tb_icon(images.reboot_safe_mode_64), bmpDisabled=null_bmp, kind=wx.ITEM_NORMAL, shortHelp=_("Reboot to Safe Mode"), longHelp=_("Reboot to Safe Mode"), clientData=None)
                self.Bind(wx.EVT_TOOL, self.OnToolClick, id=140)
                self.Bind(wx.EVT_TOOL_RCLICKED, self.OnToolRClick, id=140)

            # Reboot to Download
            if self.config.toolbar['visible']['reboot_download'] and self.config.advanced_options:
                tb.AddTool(toolId=150, label=_("Download"), bitmap=_tb_icon(images.reboot_download_64), bmpDisabled=null_bmp, kind=wx.ITEM_NORMAL, shortHelp=_("Reboot to Download Mode"), longHelp=_("Reboot to Download Mode"), clientData=None)
                self.Bind(wx.EVT_TOOL, self.OnToolClick, id=150)
                self.Bind(wx.EVT_TOOL_RCLICKED, self.OnToolRClick, id=150)

            # Reboot to Sideload
            if self.config.toolbar['visible']['reboot_sideload'] and self.config.advanced_options:
                tb.AddTool(toolId=160, label=_("Sideload"), bitmap=_tb_icon(images.reboot_sideload_64), bmpDisabled=null_bmp, kind=wx.ITEM_NORMAL, shortHelp=_("Reboot to Sideload Mode"), longHelp=_("Reboot to Sideload Mode"), clientData=None)
                self.Bind(wx.EVT_TOOL, self.OnToolClick, id=160)
                self.Bind(wx.EVT_TOOL_RCLICKED, self.OnToolRClick, id=160)

            # separator
            if self.config.toolbar['visible']['reboot_system'] or self.config.toolbar['visible']['reboot_bootloader'] or (self.config.toolbar['visible']['reboot_recovery'] and self.config.advanced_options) or (self.config.toolbar['visible']['reboot_recovery_interactive'] and self.config.advanced_options) or (self.config.toolbar['visible']['reboot_safe_mode'] and self.config.advanced_options) or (self.config.toolbar['visible']['reboot_download'] and self.config.advanced_options) or (self.config.toolbar['visible']['reboot_sideload'] and self.config.advanced_options) or (self.config.toolbar['visible']['reboot_fastbootd'] and self.config.advanced_options):
                tb.AddSeparator()

            # Manage Modules / Magisk Settings (json file knows this as magisk_modules)
            if self.config.toolbar['visible']['magisk_modules']:
                tb.AddTool(toolId=200, label=_("Modules"), bitmap=_tb_icon(images.modules_64), bmpDisabled=null_bmp, kind=wx.ITEM_NORMAL, shortHelp=_("Manage Modules / Magisk Settings"), longHelp=_("Manage Modules / Magisk Settings"), clientData=None)
                self.Bind(wx.EVT_TOOL, self.OnToolClick, id=200)
                self.Bind(wx.EVT_TOOL_RCLICKED, self.OnToolRClick, id=200)

            # Download and Install Magisk Manager
            if self.config.toolbar['visible']['install_magisk']:
                tb.AddTool(toolId=210, label=_("Rooting App"), bitmap=_tb_icon(images.install_magisk_64), bmpDisabled=null_bmp, kind=wx.ITEM_NORMAL, shortHelp=_("Download / Install rooting app like Magisk or KernelSU* or APatch or SukiSU or Wild_KSU or BakaSU"), longHelp=_("Download / Install rooting app like Magisk or KernelSU* or APatch or SukiSU or Wild_KSU or BakaSU"), clientData=None)
                self.Bind(wx.EVT_TOOL, self.OnToolClick, id=210)
                self.Bind(wx.EVT_TOOL_RCLICKED, self.OnToolRClick, id=210)

            # Magisk Backup Manager
            if self.config.toolbar['visible']['magisk_backup_manager']:
                tb.AddTool(toolId=220, label=_("Magisk Backup"), bitmap=_tb_icon(images.backup_64), bmpDisabled=null_bmp, kind=wx.ITEM_NORMAL, shortHelp=_("Magisk Backup Manager"), longHelp=_("Magisk Backup Manager"), clientData=None)
                self.Bind(wx.EVT_TOOL, self.OnToolClick, id=220)
                self.Bind(wx.EVT_TOOL_RCLICKED, self.OnToolRClick, id=220)

            # Pif Manager
            if self.config.toolbar['visible']['pif_manager']:
                tb.AddTool(toolId=225, label=_("Pif Manager"), bitmap=_tb_icon(images.pif_64), bmpDisabled=null_bmp, kind=wx.ITEM_NORMAL, shortHelp=_("Pif Manager"), longHelp=_("Pif Manager"), clientData=None)
                self.Bind(wx.EVT_TOOL, self.OnToolClick, id=225)
                self.Bind(wx.EVT_TOOL_RCLICKED, self.OnToolRClick, id=225)

            # SOS, Disable Magisk Modules
            if self.config.toolbar['visible']['sos'] and self.config.advanced_options:
                tb.AddTool(toolId=230, label=_("SOS"), bitmap=_tb_icon(images.sos_64), bmpDisabled=null_bmp, kind=wx.ITEM_NORMAL, shortHelp=_("Remove Magisk Modules\nThis button issues the following command:\n    adb wait-for-device shell magisk --remove-modules\nThis helps for cases where device bootloops due to incompatible magisk modules(YMMV)."), longHelp=_("SOS"), clientData=None)
                self.Bind(wx.EVT_TOOL, self.OnToolClick, id=230)
                self.Bind(wx.EVT_TOOL_RCLICKED, self.OnToolRClick, id=230)

            # separator
            if self.config.toolbar['visible']['magisk_modules'] or self.config.toolbar['visible']['install_magisk'] or self.config.toolbar['visible']['magisk_backup_manager'] or self.config.toolbar['visible']['pif_manager'] or (self.config.toolbar['visible']['sos'] and self.config.advanced_options):
                tb.AddSeparator()

            # Lock Bootloader
            if self.config.toolbar['visible']['lock_bootloader'] and self.config.advanced_options:
                tb.AddTool(toolId=300, label=_("Lock"), bitmap=_tb_icon(images.lock_64), bmpDisabled=null_bmp, kind=wx.ITEM_NORMAL, shortHelp=_("Lock Bootloader"), longHelp=_("Lock Bootloader"), clientData=None)
                self.Bind(wx.EVT_TOOL, self.OnToolClick, id=300)
                self.Bind(wx.EVT_TOOL_RCLICKED, self.OnToolRClick, id=300)

            # UnLock Bootloader
            if self.config.toolbar['visible']['unlock_bootloader'] and self.config.advanced_options:
                tb.AddTool(toolId=310, label=_("UnLock"), bitmap=_tb_icon(images.unlock_64), bmpDisabled=null_bmp, kind=wx.ITEM_NORMAL, shortHelp=_("UnLock Bootloader\nCaution will wipe data"), longHelp=_("UnLock Bootloader"), clientData=None)
                self.Bind(wx.EVT_TOOL, self.OnToolClick, id=310)
                self.Bind(wx.EVT_TOOL_RCLICKED, self.OnToolRClick, id=310)

            # separator
            if (self.config.toolbar['visible']['lock_bootloader'] or self.config.toolbar['visible']['unlock_bootloader']) and self.config.advanced_options:
                tb.AddSeparator()

            tb.AddStretchableSpace()

            if self.config.toolbar['visible']['configuration']:
            # Configuration
                tb.AddTool(toolId=900, label=_("Settings"), bitmap=_tb_icon(images.settings_64), bmpDisabled=null_bmp, kind=wx.ITEM_NORMAL, shortHelp=_("Settings"), longHelp=_("Configuration Settings"), clientData=None)
                self.Bind(wx.EVT_TOOL, self.OnToolClick, id=900)
                self.Bind(wx.EVT_TOOL_RCLICKED, self.OnToolRClick, id=900)

            # Create Support
            support_bmp = wx.ArtProvider.GetBitmapBundle(wx.ART_HELP, wx.ART_TOOLBAR, wx.Size(tb_dip, tb_dip))
            tb.AddTool(toolId=910, label=_("Support"), bitmap=support_bmp, bmpDisabled=null_bmp, kind=wx.ITEM_NORMAL, shortHelp=_("Create Support file"), longHelp=_("Create Support file"), clientData=None)
            self.Bind(wx.EVT_TOOL, self.OnToolClick, id=910)
            self.Bind(wx.EVT_TOOL_RCLICKED, self.OnToolRClick, id=910)

            tb.SetToolSeparation(dip(tb, 4))
            tb.Realize()
            if hasattr(self, 'main_panel') and self.main_panel:
                self._arrange_frame_layout()
                if destroy:
                    if getattr(self, 'init_complete', False):
                        with contextlib.suppress(Exception):
                            self.update_widget_states()
                    self.SendSizeEvent()

        except Exception as e:
            print("Exception occurred while building the toolbar:", e)
            traceback.print_exc()

    # -----------------------------------------------
    #             _arrange_frame_layout
    # -----------------------------------------------
    def _arrange_frame_layout(self):
        position = self.config.toolbar.get('tb_position', 'top') if self.config and self.config.toolbar else 'top'
        old_sizer = self.GetSizer()
        if old_sizer is not None:
            old_sizer.Clear(delete_windows=False)

        old_sep = getattr(self, 'tb_separator', None)
        if old_sep is not None:
            old_sep.Destroy()
            self.tb_separator = None

        is_vertical = position in ('left', 'right')
        sep_style = wx.LI_VERTICAL if is_vertical else wx.LI_HORIZONTAL
        self.tb_separator = make_divider(self, sep_style)

        tb = getattr(self, 'tb', None)
        frame_sizer = wx.BoxSizer(wx.HORIZONTAL if is_vertical else wx.VERTICAL)
        if position in ('top', 'left'):
            if tb is not None:
                frame_sizer.Add(tb, 0, wx.EXPAND)
            frame_sizer.Add(self.tb_separator, 0, wx.EXPAND)
            frame_sizer.Add(self.main_panel, 1, wx.EXPAND)
        else:
            frame_sizer.Add(self.main_panel, 1, wx.EXPAND)
            frame_sizer.Add(self.tb_separator, 0, wx.EXPAND)
            if tb is not None:
                frame_sizer.Add(tb, 0, wx.EXPAND)

        self.SetSizer(frame_sizer, deleteOld=True)
        if tb is not None:
            tb.reflow_for_parent()
        self.Layout()
        if getattr(self, 'main_panel', None):
            self.main_panel.update_virtual_size()


    # -----------------------------------------------
    #          disable_all_toolbar_tools
    # -----------------------------------------------
    def disable_all_toolbar_tools(self, tb):
        tools_count = tb.GetToolsCount()
        for i in range(tools_count):
            tool = tb.GetToolByPos(i)
            tb.EnableTool(tool.GetId(), False)

    # -----------------------------------------------
    #                  OnToolClick
    # -----------------------------------------------
    def OnToolClick(self, event):
        # print("tool %s clicked\n" % event.GetId())
        id = event.GetId()
        if id == 5:
            self._on_install_apk(event)
        elif id == 8:
            self._on_package_manager(event)
        elif id == 10:
            self._on_adb_shell(event)
        elif id == 15:
            self._on_scrcpy(event)
        elif id == 20:
            self._on_device_info(event)
        # elif id == 30:
        #     self._on_verity_check(event)
        elif id == 40:
            self._on_partition_manager(event)
        elif id == 45:
            self._on_check_keybox(event)
        elif id == 50:
            self._on_pi_analysis_report(event)
        elif id == 100:
            self._on_switch_slot(event)
        elif id == 110:
            self._on_reboot_system(event)
        elif id == 120:
            self._on_reboot_bootloader(event)
        elif id == 125:
            self._on_reboot_fastbootd(event)
        elif id == 130:
            self._on_reboot_recovery(event)
        elif id == 135:
            self._on_reboot_recovery_interactive(event)
        elif id == 140:
            self._on_reboot_safemode(event)
        elif id == 150:
            self._on_reboot_download(event)
        elif id == 160:
            self._on_reboot_sideload(event)
        elif id == 200:
            self._on_magisk(event)
        elif id == 210:
            self._on_rooting_app(event)
        elif id == 220:
            self._on_backup_manager(event)
        elif id == 225:
            self._on_pif_manager(event)
        elif id == 230:
            self._on_sos(event)
        elif id == 300:
            self._on_lock_bootloader(event)
        elif id == 310:
            self._on_unlock_bootloader(event)
        elif id == 900:
            self._on_advanced_config(event)
        elif id == 910:
            self._on_support_zip(event)
        else:
            print(f"UNKNOWN tool id: {id}")

    # -----------------------------------------------
    #                  OnToolRClick
    # -----------------------------------------------
    def OnToolRClick(self, event):
        # print("tool %s right-clicked\n" % event.GetId())
        return

    # -----------------------------------------------
    #                  _on_device_info
    # -----------------------------------------------
    def _on_device_info(self, event):
        try:
            if self.config.device:
                self._on_spin('start')
                device = get_phone(True)
                if device:
                    print(f"Device Info:\n------------\n{device.device_info}")
                else:
                    self.clear_device_selection()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while getting device info")
            traceback.print_exc()
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_pif_info
    # -----------------------------------------------
    def _on_pif_info(self, event):
        try:
            if self.config.device:
                self._on_spin('start')
                device = get_phone()
                if device:
                    print(f"Current device's Print:\n------------\n{device.current_device_print}\n------------\n")
                else:
                    self.clear_device_selection()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while getting current device print")
            traceback.print_exc()
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_props_as_json
    # -----------------------------------------------
    def _on_props_as_json(self, event):
        try:
            if self.config.device:
                self._on_spin('start')
                device = get_phone()
                if device:
                    print(f"Current device's properties as json :\n------------\n{device.current_device_props_as_json}\n------------\n")
                else:
                    self.clear_device_selection()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while getting current device properties as json")
            traceback.print_exc()
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_verity_check
    # -----------------------------------------------
    # def _on_verity_check(self, event):
    #     try:
    #         if self.config.device:
    #             self._on_spin('start')
    #             with contextlib.suppress(Exception):
    #                 device = get_phone()
    #                 if device:
    #                     verity = device.get_verity_verification('verity')
    #                     if verity != -1:
    #                         print(f"\n{verity}")
    #                     verification = device.get_verity_verification('verification')
    #                     if verification != -1:
    #                         print(f"\n{verification}")
    #                 else:
    #                     self.clear_device_selection()
    #     except Exception as e:
    #         print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while checking verity")
    #         traceback.print_exc()
    #     finally:
    #         self._on_spin('stop')

    # -----------------------------------------------
    #                  _build_links_menu
    # -----------------------------------------------
    def _build_links_menu(self):
        links = wx.Menu()

        # Create a dictionary to store menu_id -> (url, label) mappings
        if not hasattr(self, 'link_urls'):
            self.link_urls = {}

        # Create menu items from the data structure
        for item in LINKS_MENU_DATA:
            if item is None:
                # Add a separator
                links.AppendSeparator()
            else:
                label, image_name, url = item
                menu_item = links.Append(wx.ID_ANY, label)
                # Get the bitmap from the image name
                bitmap = themed_bitmap(getattr(images, image_name))
                menu_item.SetBitmap(bitmap)

                # Store the URL and label in our dictionary using the menu item's ID
                self.link_urls[menu_item.GetId()] = (url, label)

                self.Bind(wx.EVT_MENU, self._on_link_clicked, menu_item)
        return links

    # -----------------------------------------------
    #                  _build_menu_bar
    # -----------------------------------------------
    def _build_menu_bar(self):
        # create the main menu object
        self.menuBar = wx.MenuBar()

        # Create the File menu
        file_menu = wx.Menu()

        # Create the Device menu
        device_menu = wx.Menu()

        # Create the Devices management menu (for enable/disable scanning)
        self.devices_menu = wx.Menu()
        self._build_devices_menu()

        # Create the Toolbar menu
        tb_menu = wx.Menu()

        # Create the Dev Tools menu
        tools_menu = wx.Menu()

        # Create the My Tools menu
        self.my_tools_menu = wx.Menu()

        # Create the language menu
        lang_menu = wx.Menu()

        # Create the Help menu
        help_menu = wx.Menu()

        # File Menu Items
        # ---------------
        # Settings Menu
        config_item = file_menu.Append(wx.ID_PREFERENCES , f"{_('Settings')}...", _("Settings"))
        config_item.SetBitmap(themed_bitmap(images.settings_24))
        self.Bind(wx.EVT_MENU, self._on_advanced_config, config_item)
        # Theme Submenu
        theme_menu = wx.Menu()
        self.theme_menu_items = {}
        current_theme = theme.normalize_theme(getattr(self.config, 'theme', theme.THEME_SYSTEM))
        for mode, label in (
            (theme.THEME_SYSTEM, _("System (Auto)")),
            (theme.THEME_LIGHT, _("Light")),
            (theme.THEME_DARK, _("Dark")),
        ):
            t_item = theme_menu.AppendRadioItem(wx.ID_ANY, label)
            self.theme_menu_items[mode] = t_item
            self.Bind(wx.EVT_MENU, lambda evt, m=mode: self.on_theme_change(m), t_item)
        if current_theme in self.theme_menu_items:
            self.theme_menu_items[current_theme].Check(True)
        file_menu.AppendSubMenu(theme_menu, _("Theme"))
        # separator
        file_menu.AppendSeparator()
        # Exit Menu
        exit_item = file_menu.Append(wx.ID_EXIT, _("E&xit\tCtrl-Q"), _("Exit PixelFlasher"))
        exit_item.SetBitmap(themed_bitmap(images.exit_24))
        self.Bind(wx.EVT_MENU, self._on_exit_app, exit_item)
        # Set the ID of the "Exit" menu item on macOS
        # Don't do this, it conflicts with another menu id
        # wx.App.SetMacExitMenuItemId(exit_item.GetId())

        # Device Menu Items
        # ----------------
        # Install APK
        self.install_apk = device_menu.Append(wx.ID_ANY, f"{_('Install APK')}...", _("Install APK"))
        self.install_apk.SetBitmap(images.install_apk_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_install_apk, self.install_apk)
        # Package Manager
        self.package_manager = device_menu.Append(wx.ID_ANY, _("Package Manager"), _("Package Manager"))
        self.package_manager.SetBitmap(images.packages_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_package_manager, self.package_manager)
        # separator
        device_menu.AppendSeparator()
        # ADB Shell Menu
        self.shell_menu_item = device_menu.Append(wx.ID_ANY, _("ADB Shell"), _("Open adb shell to the device"))
        self.shell_menu_item.SetBitmap(themed_bitmap(images.shell_24))
        self.Bind(wx.EVT_MENU, self._on_adb_shell, self.shell_menu_item)
        # Scrcpy Menu
        self.scrcpy_menu_item = device_menu.Append(wx.ID_ANY, _("Scrcpy"), _("Launch Screen Copy"))
        self.scrcpy_menu_item.SetBitmap(themed_bitmap(images.scrcpy_24))
        self.Bind(wx.EVT_MENU, self._on_scrcpy, self.scrcpy_menu_item)
        # Device Info Menu
        self.device_info_menu_item = device_menu.Append(wx.ID_ANY, _("Device Info"), _("Dump Full Device Info"))
        self.device_info_menu_item.SetBitmap(themed_bitmap(images.about_24))
        self.Bind(wx.EVT_MENU, self._on_device_info, self.device_info_menu_item)
        # Get PIF Print Menu
        self.pif_info_menu_item = device_menu.Append(wx.ID_ANY, _("Pif Print"), _("Get current device's Pif print (osm0sis fork v5 format)"))
        self.pif_info_menu_item.SetBitmap(themed_bitmap(images.json_24))
        self.Bind(wx.EVT_MENU, self._on_pif_info, self.pif_info_menu_item)
        # Get Props as json Menu
        self.props_as_json_menu_item = device_menu.Append(wx.ID_ANY, _("Props as Json"), _("Get current device's properties in json format"))
        self.props_as_json_menu_item.SetBitmap(themed_bitmap(images.json_24))
        self.Bind(wx.EVT_MENU, self._on_props_as_json, self.props_as_json_menu_item)
        # Dump Screen XML Menu
        self.xml_view_menu_item = device_menu.Append(wx.ID_ANY, _("Dump Screen XML"), _("Use uiautomator to dump the screen view in xml"))
        self.xml_view_menu_item.SetBitmap(themed_bitmap(images.xml_24))
        self.Bind(wx.EVT_MENU, self._on_xml_view, self.xml_view_menu_item)
        # Cancel OTA Update Menu
        self.cancel_ota_menu_item = device_menu.Append(wx.ID_ANY, _("Cancel OTA Update"), _("Cancels and Resets OTA updates by Google (Not PixelFlasher)"))
        self.cancel_ota_menu_item.SetBitmap(images.cancel_ota_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_cancel_ota, self.cancel_ota_menu_item)
        # Check otacerts  Menu
        self.check_otacerts_menu_item = device_menu.Append(wx.ID_ANY, _("Check otacerts"), _("Used to see if ROM is signed or not."))
        self.check_otacerts_menu_item.SetBitmap(images.check_otacerts_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_check_otacerts, self.check_otacerts_menu_item)
        # # Verity / Verification Menu
        # self.verity_menu_item = device_menu.Append(wx.ID_ANY, _("Verity / Verification Status"), _("Check Verity / Verification Status"))
        # self.verity_menu_item.SetBitmap(images.shield_24.GetBitmap())
        # self.Bind(wx.EVT_MENU, self._on_verity_check, self.verity_menu_item)
        # Partitions Manager
        self.partitions_menu = device_menu.Append(wx.ID_ANY, _("Partitions Manager"), _("Backup / Erase Partitions"))
        self.partitions_menu.SetBitmap(images.partition_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_partition_manager, self.partitions_menu)
        # Logcat
        self.logcat_menu = device_menu.Append(wx.ID_ANY, f"{_('Logcat')}...", _("Logcat Viewer"))
        self.logcat_menu.SetBitmap(images.logcat_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_logcat, self.logcat_menu)
        # update_engine Logcat
        self.update_engine_logcat_menu = device_menu.Append(wx.ID_ANY, _("Logcat filter: update_engine"), _("Logcat filtered for update_engine to monitor OTA merging"))
        self.update_engine_logcat_menu.SetBitmap(images.logcat_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_update_engine_logcat, self.update_engine_logcat_menu)
        # Get bootloader versions
        self.get_bootloader_versions_menu = device_menu.Append(wx.ID_ANY, _("Bootloader Versions"), _("Get Bootloader Versions"))
        self.get_bootloader_versions_menu.SetBitmap(images.bootloader_versions_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_get_bootloader_versions, self.get_bootloader_versions_menu)
        # Pi Analysis Report
        self.pi_analysis_report_menu = device_menu.Append(wx.ID_ANY, _("PI Analysis Report"), _("Generate a report of PI Analysis"))
        self.pi_analysis_report_menu.SetBitmap(images.analyze_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_pi_analysis_report, self.pi_analysis_report_menu)
        # Open URL
        self.open_url_menu = device_menu.Append(wx.ID_ANY, f"{_('Open URL')}...", _("Open a URL in the default browser"))
        self.open_url_menu.SetBitmap(themed_bitmap(images.open_url_24))
        self.Bind(wx.EVT_MENU, self._on_open_url_on_device, self.open_url_menu)
        # separator
        device_menu.AppendSeparator()
        # Switch Slot
        self.switch_slot_menu = device_menu.Append(wx.ID_ANY, _("Switch Slot"), _("Switch to the other slot"))
        self.switch_slot_menu.SetBitmap(images.switch_slot_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_switch_slot, self.switch_slot_menu)
        # separator
        device_menu.AppendSeparator()
        # Reboot Submenu
        reboot = wx.Menu()
        self.reboot_system_menu = reboot.Append(wx.ID_ANY, _("System"))
        self.reboot_bootloader_menu = reboot.Append(wx.ID_ANY, _("Bootloader"))
        self.reboot_fastbootd_menu = reboot.Append(wx.ID_ANY, _("Fastbootd"))
        self.reboot_recovery_menu = reboot.Append(wx.ID_ANY, _("Recovery"))
        self.reboot_recovery_interactive_menu = reboot.Append(wx.ID_ANY, _("Interactive Recovery"))
        self.reboot_safe_mode_menu = reboot.Append(wx.ID_ANY, _("Safe Mode"))
        self.reboot_download_menu = reboot.Append(wx.ID_ANY, _("Download"))
        self.reboot_sideload_menu = reboot.Append(wx.ID_ANY, _("Sideload"))
        self.reboot_system_menu.SetBitmap(themed_bitmap(images.reboot_System_24))
        self.reboot_bootloader_menu.SetBitmap(themed_bitmap(images.reboot_bootloader_24))
        self.reboot_fastbootd_menu.SetBitmap(themed_bitmap(images.reboot_fastbootd_24))
        self.reboot_recovery_menu.SetBitmap(themed_bitmap(images.reboot_recovery_24))
        self.reboot_recovery_interactive_menu.SetBitmap(themed_bitmap(images.reboot_irecovery_24))
        self.reboot_safe_mode_menu.SetBitmap(themed_bitmap(images.reboot_safe_mode_24))
        self.reboot_download_menu.SetBitmap(themed_bitmap(images.reboot_download_24))
        self.reboot_sideload_menu.SetBitmap(themed_bitmap(images.reboot_sideload_24))
        self.Bind(wx.EVT_MENU, self._on_reboot_system, self.reboot_system_menu)
        self.Bind(wx.EVT_MENU, self._on_reboot_bootloader, self.reboot_bootloader_menu)
        self.Bind(wx.EVT_MENU, self._on_reboot_fastbootd, self.reboot_fastbootd_menu)
        self.Bind(wx.EVT_MENU, self._on_reboot_recovery, self.reboot_recovery_menu)
        self.Bind(wx.EVT_MENU, self._on_reboot_recovery_interactive, self.reboot_recovery_interactive_menu)
        self.Bind(wx.EVT_MENU, self._on_reboot_safemode, self.reboot_safe_mode_menu)
        self.Bind(wx.EVT_MENU, self._on_reboot_download, self.reboot_download_menu)
        self.Bind(wx.EVT_MENU, self._on_reboot_sideload, self.reboot_sideload_menu)
        self.reboot_menu = device_menu.Append(wx.ID_ANY, _("Reboot"), reboot)
        self.reboot_menu.SetBitmap(themed_bitmap(images.reboot_24))
        # Push File Submenu
        push_file = wx.Menu()
        self.push_file_to_tmp_menu = push_file.Append(wx.ID_ANY, "/data/local/tmp/...")
        self.push_file_to_download_menu = push_file.Append(wx.ID_ANY, "/sdcard/Download/...")
        self.push_file_to_tmp_menu.SetBitmap(themed_bitmap(images.push_24))
        self.push_file_to_download_menu.SetBitmap(themed_bitmap(images.push_24))
        self.Bind(wx.EVT_MENU, self._on_push_to_tmp, self.push_file_to_tmp_menu)
        self.Bind(wx.EVT_MENU, self._on_push_to_download, self.push_file_to_download_menu)
        self.push_menu = device_menu.Append(wx.ID_ANY, _('Push file(s) to'), push_file)
        self.push_menu.SetBitmap(images.push_cart_24.GetBitmap())
        # separator
        device_menu.AppendSeparator()
        # Manage Modules / Magisk Settings
        self.magisk_menu = device_menu.Append(wx.ID_ANY, _("Modules"), _("Manage Modules / Magisk Settings"))
        self.magisk_menu.SetBitmap(images.modules_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_magisk, self.magisk_menu)
        # Install Magisk
        self.install_magisk_menu = device_menu.Append(wx.ID_ANY, _("Rooting App"), _("Download / Install rooting app like Magisk or KernelSU* or APatch or SukiSU or Wild_KSU or BakaSU"))
        self.install_magisk_menu.SetBitmap(images.install_magisk_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_rooting_app, self.install_magisk_menu)
        # Magisk Backup Manager
        self.magisk_backup_manager_menu = device_menu.Append(wx.ID_ANY, _("Magisk Backup Manager"), _("Manage Magisk Backups"))
        self.magisk_backup_manager_menu.SetBitmap(images.backup_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_backup_manager, self.magisk_backup_manager_menu)
        # Data ADB Backup
        self.data_adb_backup_menu = device_menu.Append(wx.ID_ANY, f"{_('Backup /data/adb')}...", _("Backs up /data/adb.\nThis is useful for backing up Magisk modules.\nNOTE: If a module writes to anywhere other than /data/adb, those paths will not be backed up."))
        self.data_adb_backup_menu.SetBitmap(images.folder_zip_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_data_adb_backup, self.data_adb_backup_menu)
        # Data ADB Restore
        self.data_adb_restore_menu = device_menu.Append(wx.ID_ANY, f"{_('Restore /data/adb')}...", _("Restore /data/adb from a backup file.\nThis is useful for restoring Magisk modules.\nNOTE: If a module writes to anywhere other than /data/adb, those items will not be restored."))
        self.data_adb_restore_menu.SetBitmap(images.restore_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_data_adb_restore, self.data_adb_restore_menu)
        # Clear Data ADB
        self.data_adb_clear_menu = device_menu.Append(wx.ID_ANY, f"{_('Clear /data/adb/*')}...", _("Clear up /data/adb/ content (not the directory).\nThis is useful when switching to different root flavor."))
        self.data_adb_clear_menu.SetBitmap(images.delete_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_data_adb_clear, self.data_adb_clear_menu)
        # Start Shizuku
        self.start_shizuku_menu = device_menu.Append(wx.ID_ANY, _("Start Shizuku"), _("Starts Shizuku service on the device."))
        self.start_shizuku_menu.SetBitmap(images.shizuku_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_start_shizuku, self.start_shizuku_menu)
        # Pif Manager
        self.pif_manager_menu = device_menu.Append(wx.ID_ANY, _("Pif Manager"), _("Pif Manager"))
        self.pif_manager_menu.SetBitmap(images.pif_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_pif_manager, self.pif_manager_menu)
        # Check Device Keybox
        self.check_device_keybox_menu = device_menu.Append(wx.ID_ANY, _("Check Device Keybox"), _("Check Device Keybox"))
        self.check_device_keybox_menu.SetBitmap(images.cert_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_check_device_keybox, self.check_device_keybox_menu)
        # SOS
        self.sos_menu = device_menu.Append(wx.ID_ANY, f"{_('SOS')}...", _("Disable Magisk Modules"))
        self.sos_menu.SetBitmap(images.sos_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_sos, self.sos_menu)
        # separator
        device_menu.AppendSeparator()
        # Lock Bootloader
        self.bootloader_lock_menu = device_menu.Append(wx.ID_ANY, f"{_('Lock Bootloader')}...", _("Lock Bootloader"))
        self.bootloader_lock_menu.SetBitmap(images.lock_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_lock_bootloader, self.bootloader_lock_menu)
        # Unlock Bootloader
        self.bootloader_unlock_menu = device_menu.Append(wx.ID_ANY, f"{_('Unlock Bootloader')}...", _("Unlock Bootloader (Will wipe data)"))
        self.bootloader_unlock_menu.SetBitmap(images.unlock_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_unlock_bootloader, self.bootloader_unlock_menu)

        # Dev Tools Menu Items
        # ----------------
        # check keybox.xml
        self.check_keybox_menu = tools_menu.Append(wx.ID_ANY, f"{_('Check keybox.xml')}...", _("Check keybox.xml"))
        self.check_keybox_menu.SetBitmap(images.cert_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_check_keybox, self.check_keybox_menu)
        # Decode binary xml
        self.decode_binary_xml_menu = tools_menu.Append(wx.ID_ANY, f"{_('Decode Binary XML')}...", _("Decode Binary XML"))
        self.decode_binary_xml_menu.SetBitmap(images.axml_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_decode_binary_xml, self.decode_binary_xml_menu)
        # Get Image Info
        self.get_image_info = tools_menu.Append(wx.ID_ANY, f"{_('AVB - Get Image Info')}...", _("Get Android Verified Boot Image Info"))
        self.get_image_info.SetBitmap(images.about_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_get_image_info, self.get_image_info)

        # My Tools Menu Items
        # ----------------
        # Customize My Tools
        self.build_my_tools_menu()

        # Toolbar Menu Items
        # ------------------
        # Top
        tb_top_item = tb_menu.Append(21010, _('Top'), _('Top'), wx.ITEM_RADIO)
        tb_top_item.SetBitmap(themed_bitmap(images.top_24))
        if self.config.toolbar and self.config.toolbar['tb_position'] == 'top':
            tb_top_item.Check()
        self.Bind(wx.EVT_MENU, self._on_tb_update, tb_top_item)
        # Left
        tb_left_item = tb_menu.Append(21020, _('Left'), _('Left'), wx.ITEM_RADIO)
        tb_left_item.SetBitmap(themed_bitmap(images.left_24))
        if self.config.toolbar and self.config.toolbar['tb_position'] == 'left':
            tb_left_item.Check()
        self.Bind(wx.EVT_MENU, self._on_tb_update, tb_left_item)
        # Right
        tb_right_item = tb_menu.Append(21030, _('Right'), _('Right'), wx.ITEM_RADIO)
        tb_right_item.SetBitmap(themed_bitmap(images.right_24))
        if self.config.toolbar and self.config.toolbar['tb_position'] == 'right':
            tb_right_item.Check()
        self.Bind(wx.EVT_MENU, self._on_tb_update, tb_right_item)
        # Bottom
        tb_bottom_item = tb_menu.Append(21040, _('Bottom'), _('Bottom'), wx.ITEM_RADIO)
        tb_bottom_item.SetBitmap(themed_bitmap(images.bottom_24))
        if self.config.toolbar and self.config.toolbar['tb_position'] == 'bottom':
            tb_bottom_item.Check()
        self.Bind(wx.EVT_MENU, self._on_tb_update, tb_bottom_item)
        # separator
        tb_menu.AppendSeparator()
        # Checkboxes
        self.tb_show_text_item = tb_menu.Append(21100, _("Show Button Text"), _("Show Button Text"), wx.ITEM_CHECK)
        if self.config.toolbar and self.config.toolbar['tb_show_text']:
            self.tb_show_text_item.Check()
        self.Bind(wx.EVT_MENU, self._on_tb_update, self.tb_show_text_item)
        self.tb_show_button_item = tb_menu.Append(21200, _("Show Button Icon"), _("Show Button Icon"), wx.ITEM_CHECK)
        if self.config.toolbar and self.config.toolbar['tb_show_icons']:
            self.tb_show_button_item.Check()
        self.Bind(wx.EVT_MENU, self._on_tb_update, self.tb_show_button_item)
        # separator
        # Show / Hide Buttons Menu
        tb_buttons_menu = wx.Menu()
        tb_buttons_menu.Append(5, _("Install APK"), "", wx.ITEM_CHECK).SetBitmap(images.install_apk_24.GetBitmap())
        tb_buttons_menu.Append(8, _("Package Manager"), "", wx.ITEM_CHECK).SetBitmap(images.packages_24.GetBitmap())
        tb_buttons_menu.Append(10, _("ADB Shell"), "", wx.ITEM_CHECK).SetBitmap(themed_bitmap(images.shell_24))
        tb_buttons_menu.Append(15, _("Scrcpy"), "", wx.ITEM_CHECK).SetBitmap(themed_bitmap(images.scrcpy_24))
        tb_buttons_menu.Append(20, _("Device Info"), "", wx.ITEM_CHECK).SetBitmap(themed_bitmap(images.about_24))
        # tb_buttons_menu.Append(30, _("Verity Verification Status"), "", wx.ITEM_CHECK).SetBitmap(images.shield_24.GetBitmap())
        tb_buttons_menu.Append(40, _("Partitions Manager"), "", wx.ITEM_CHECK).SetBitmap(themed_bitmap(images.partition_24))
        tb_buttons_menu.Append(45, _("Check KB"), "", wx.ITEM_CHECK).SetBitmap(themed_bitmap(images.cert_24))
        tb_buttons_menu.Append(50, _("PI Analysis Report"), "", wx.ITEM_CHECK).SetBitmap(themed_bitmap(images.analyze_24))
        tb_buttons_menu.Append(100, _("Switch Slot"), "", wx.ITEM_CHECK).SetBitmap(themed_bitmap(images.switch_slot_24))
        tb_buttons_menu.Append(110, _("Reboot to System"), "", wx.ITEM_CHECK).SetBitmap(themed_bitmap(images.reboot_System_24))
        tb_buttons_menu.Append(120, _("Reboot to Bootloader"), "", wx.ITEM_CHECK).SetBitmap(themed_bitmap(images.reboot_bootloader_24))
        tb_buttons_menu.Append(125, _("Reboot to Fastbootd"), "", wx.ITEM_CHECK).SetBitmap(themed_bitmap(images.reboot_fastbootd_24))
        tb_buttons_menu.Append(130, _("Reboot to Recovery"), "", wx.ITEM_CHECK).SetBitmap(themed_bitmap(images.reboot_recovery_24))
        tb_buttons_menu.Append(135, _("Reboot to Interactive Recovery"), "", wx.ITEM_CHECK).SetBitmap(themed_bitmap(images.reboot_irecovery_24))
        tb_buttons_menu.Append(140, _("Reboot to Safe Mode"), "", wx.ITEM_CHECK).SetBitmap(themed_bitmap(images.reboot_safe_mode_24))
        tb_buttons_menu.Append(150, _("Reboot to Download"), "", wx.ITEM_CHECK).SetBitmap(themed_bitmap(images.reboot_download_24))
        tb_buttons_menu.Append(160, _("Reboot to Sideload"), "", wx.ITEM_CHECK).SetBitmap(themed_bitmap(images.reboot_sideload_24))
        tb_buttons_menu.Append(200, _("Modules"), "", wx.ITEM_CHECK).SetBitmap(themed_bitmap(images.modules_24))
        tb_buttons_menu.Append(210, _("Rooting App"), "", wx.ITEM_CHECK).SetBitmap(themed_bitmap(images.install_magisk_24))
        tb_buttons_menu.Append(220, _("Magisk Backup Manager"), "", wx.ITEM_CHECK).SetBitmap(themed_bitmap(images.backup_24))
        tb_buttons_menu.Append(225, _("Pif Manager"), "", wx.ITEM_CHECK).SetBitmap(themed_bitmap(images.pif_24))
        tb_buttons_menu.Append(230, _("SOS"), "", wx.ITEM_CHECK).SetBitmap(themed_bitmap(images.sos_24))
        tb_buttons_menu.Append(300, _("Lock Bootloader"), "", wx.ITEM_CHECK).SetBitmap(themed_bitmap(images.lock_24))
        tb_buttons_menu.Append(310, _("Unlock Bootloader"), "", wx.ITEM_CHECK).SetBitmap(themed_bitmap(images.unlock_24))
        tb_buttons_menu.Append(900, _("Configuration"), "", wx.ITEM_CHECK).SetBitmap(themed_bitmap(images.settings_24))
        tb_buttons_menu.Bind(wx.EVT_MENU, self._on_button_menu)
        tb_menu.AppendSubMenu(tb_buttons_menu, _("Show / Hide Buttons"))

        # update tb_buttons_menu items based on config.
        tb_buttons_menu.Check(5, self.config.toolbar['visible']['install_apk'])
        tb_buttons_menu.Check(8, self.config.toolbar['visible']['package_manager'])
        tb_buttons_menu.Check(10, self.config.toolbar['visible']['adb_shell'])
        tb_buttons_menu.Check(15, self.config.toolbar['visible']['scrcpy'])
        tb_buttons_menu.Check(20, self.config.toolbar['visible']['device_info'])
        # tb_buttons_menu.Check(30, self.config.toolbar['visible']['check_verity'])
        tb_buttons_menu.Check(40, self.config.toolbar['visible']['partition_manager'])
        tb_buttons_menu.Check(45, self.config.toolbar['visible']['check_keybox'])
        tb_buttons_menu.Check(50, self.config.toolbar['visible']['pi_analysis_report'])
        tb_buttons_menu.Check(100, self.config.toolbar['visible']['switch_slot'])
        tb_buttons_menu.Check(110, self.config.toolbar['visible']['reboot_system'])
        tb_buttons_menu.Check(120, self.config.toolbar['visible']['reboot_bootloader'])
        tb_buttons_menu.Check(125, self.config.toolbar['visible']['reboot_fastbootd'])
        tb_buttons_menu.Check(130, self.config.toolbar['visible']['reboot_recovery'])
        tb_buttons_menu.Check(135, self.config.toolbar['visible']['reboot_recovery_interactive'])
        tb_buttons_menu.Check(140, self.config.toolbar['visible']['reboot_safe_mode'])
        tb_buttons_menu.Check(150, self.config.toolbar['visible']['reboot_download'])
        tb_buttons_menu.Check(160, self.config.toolbar['visible']['reboot_sideload'])
        tb_buttons_menu.Check(200, self.config.toolbar['visible']['magisk_modules'])
        tb_buttons_menu.Check(210, self.config.toolbar['visible']['install_magisk'])
        tb_buttons_menu.Check(220, self.config.toolbar['visible']['magisk_backup_manager'])
        tb_buttons_menu.Check(225, self.config.toolbar['visible']['pif_manager'])
        tb_buttons_menu.Check(230, self.config.toolbar['visible']['sos'])
        tb_buttons_menu.Check(300, self.config.toolbar['visible']['lock_bootloader'])
        tb_buttons_menu.Check(310, self.config.toolbar['visible']['unlock_bootloader'])
        tb_buttons_menu.Check(900, self.config.toolbar['visible']['configuration'])

        # Language Menu Items
        # Get available languages
        languages = get_available_languages()
        self.language_menu_items = {}
        # Create menu items for each language
        for lang in languages:
            language_name = self.get_language_name(lang)
            menu_item = lang_menu.AppendRadioItem(-1, language_name)
            self.language_menu_items[lang] = menu_item
            # Check the current language
            menu_item.Check(lang == get_language())
            self.Bind(wx.EVT_MENU, lambda evt, l=lang: self.on_language_change(l), menu_item)

        # Help Menu Items
        # ---------------
        # Report an issue
        self.issue_item = help_menu.Append(wx.ID_ANY, HELP_MENU_ITEMS["issue"]["description"], HELP_MENU_ITEMS["issue"]["description"])
        self.issue_item.SetBitmap(images.bug_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_link_clicked, self.issue_item)
        # Feature Request
        self.feature_item = help_menu.Append(wx.ID_ANY, HELP_MENU_ITEMS["feature"]["description"], HELP_MENU_ITEMS["feature"]["description"])
        self.feature_item.SetBitmap(images.feature_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_link_clicked, self.feature_item)
        # Project Home
        self.project_page_item = help_menu.Append(wx.ID_ANY, HELP_MENU_ITEMS["project"]["description"], HELP_MENU_ITEMS["project"]["description"])
        self.project_page_item.SetBitmap(images.github_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_link_clicked, self.project_page_item)
        # Community Forum
        self.forum_item = help_menu.Append(wx.ID_ANY, HELP_MENU_ITEMS["forum"]["description"], HELP_MENU_ITEMS["forum"]["description"])
        self.forum_item.SetBitmap(images.forum_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_link_clicked, self.forum_item)
        # separator
        help_menu.AppendSeparator()
        # Links Submenu
        links = self._build_links_menu()
        links_item = help_menu.Append(wx.ID_ANY, _('Links'), links)
        links_item.SetBitmap(images.open_link_24.GetBitmap())
        # separator
        help_menu.AppendSeparator()
        # Open configuration Folder
        config_folder_item = help_menu.Append(wx.ID_ANY, _('Open Configuration Folder'), _('Open Configuration Folder'))
        config_folder_item.SetBitmap(images.folder_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_open_config_folder, config_folder_item)
        if get_config_path() != get_sys_config_path():
            # Open pf_home
            pf_home_item = help_menu.Append(wx.ID_ANY, _('Open PixelFlasher Working Directory'), _('Open PixelFlasher Working Directory'))
            pf_home_item.SetBitmap(images.folder_24.GetBitmap())
            self.Bind(wx.EVT_MENU, self._on_open_pf_home, pf_home_item)
        # Create sanitized support.zip
        support_zip_item = help_menu.Append(wx.ID_ANY, f"{_('Create a Sanitized support.zip')}...", _('Create a Sanitized support.zip'))
        support_zip_item.SetBitmap(images.support_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_support_zip, support_zip_item)
        # separator
        help_menu.AppendSeparator()
        # update check
        update_item = help_menu.Append(wx.ID_ANY, _('Check for New Version'), _('Check for New Version'))
        update_item.SetBitmap(images.update_check_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_help_about, update_item)
        # separator
        help_menu.AppendSeparator()
        # About
        about_item = help_menu.Append(wx.ID_ABOUT, _('&About PixelFlasher'), _('About'))
        about_item.SetBitmap(images.about_24.GetBitmap())
        self.Bind(wx.EVT_MENU, self._on_help_about, about_item)

        # Add the File menu to the menu bar
        self.menuBar.Append(file_menu, _("&File"))
        # Add the Device menu to the menu bar
        self.menuBar.Append(device_menu, _("&Device"))
        # Add the Dev Tools menu to the menu bar
        self.menuBar.Append(tools_menu, _("Dev Tools"))
        # Add the My Tools menu to the menu bar
        self.menuBar.Append(self.my_tools_menu, _("&My Tools"))
        # Add the Devices management menu to the menu bar
        self.menuBar.Append(self.devices_menu, _("&Devices"))
        # Placeholder for GoogleImagesMenu — built once after initial device scan
        self._google_images_menu_built = False
        self.google_images_menu: wx.Menu | GoogleImagesMenu = wx.Menu()
        # Append GoogleImagesMenu to the menu bar
        self.menuBar.Append(self.google_images_menu, _("&Google Images"))
        # Add the Toolbar menu to the menu bar
        self.menuBar.Append(tb_menu, _("&Toolbar"))
        # Add Language menu to menuBar
        self.menuBar.Append(lang_menu, _("&Language"))
        # Add the Help menu to the menu bar
        self.menuBar.Append(help_menu, _('&Help'))
        # Add the Test menu to the menu bar
        if self.config.dev_mode:
            test_menu = wx.Menu()
            test1_item = test_menu.Append(wx.ID_ANY, "Test1", "Test1")
            self.Bind(wx.EVT_MENU, self.Test, test1_item)
            self.menuBar.Append(test_menu, 'Test')

        self.SetMenuBar(self.menuBar)

    # -----------------------------------------------
    #                  get_toolbar_flags
    # -----------------------------------------------
    def get_toolbar_config(self):
        # Read the configuration settings from self.config or use default values
        if not self.config:
            # Configuration is not available, use default values
            position = 'right'
            show_text = True
            show_icons = True
        else:
            # Configuration is available, use values from the config
            position = self.config.toolbar['tb_position']
            show_text = self.config.toolbar['tb_show_text']
            show_icons = self.config.toolbar['tb_show_icons']

        flag_pos = 0  # Initialize the position flags to 0
        if position == "top":
            flag_pos = wx.TB_HORIZONTAL | wx.TB_TOP
        elif position == "bottom":
            flag_pos = wx.TB_HORIZONTAL | wx.TB_BOTTOM
        elif position == "left":
            flag_pos = wx.TB_VERTICAL | wx.TB_LEFT
        elif position == "right":
            flag_pos = wx.TB_VERTICAL | wx.TB_RIGHT

        # Combine the flags using bitwise OR
        flags = flag_pos | wx.TB_FLAT | wx.TB_DOCKABLE

        # Check the configuration settings for text and icons
        if show_text:
            flags |= wx.TB_TEXT
        if not show_icons:
            flags |= wx.TB_NOICONS

        return flags

    # -----------------------------------------------
    #                  _on_button_menu
    # -----------------------------------------------
    def _on_button_menu(self, event):
        button_id = event.GetId()
        button_visible = event.IsChecked()
        # print(f"button_id: {button_id} checked: {button_visible}")
        # Handle the logic to show/hide the button in the toolbar based on the button_id and button_visible
        if button_id == 5:
            self.config.toolbar['visible']['install_apk'] = button_visible
        if button_id == 8:
            self.config.toolbar['visible']['package_manager'] = button_visible
        if button_id == 10:
            self.config.toolbar['visible']['adb_shell'] = button_visible
        if button_id == 15:
            self.config.toolbar['visible']['scrcpy'] = button_visible
        if button_id == 20:
            self.config.toolbar['visible']['device_info'] = button_visible
        # if button_id == 30:
        #     self.config.toolbar['visible']['check_verity'] = button_visible
        if button_id == 40:
            self.config.toolbar['visible']['partition_manager'] = button_visible
        if button_id == 45:
            self.config.toolbar['visible']['check_keybox'] = button_visible
        if button_id == 50:
            self.config.toolbar['visible']['pi_analysis_report'] = button_visible
        if button_id == 100:
            self.config.toolbar['visible']['switch_slot'] = button_visible
        if button_id == 110:
            self.config.toolbar['visible']['reboot_system'] = button_visible
        if button_id == 120:
            self.config.toolbar['visible']['reboot_bootloader'] = button_visible
        if button_id == 125:
            self.config.toolbar['visible']['reboot_fastbootd'] = button_visible
        if button_id == 130:
            self.config.toolbar['visible']['reboot_recovery'] = button_visible
        if button_id == 135:
            self.config.toolbar['visible']['reboot_recovery_interactive'] = button_visible
        if button_id == 140:
            self.config.toolbar['visible']['reboot_safe_mode'] = button_visible
        if button_id == 150:
            self.config.toolbar['visible']['reboot_download'] = button_visible
        if button_id == 160:
            self.config.toolbar['visible']['reboot_sideload'] = button_visible
        if button_id == 200:
            self.config.toolbar['visible']['magisk_modules'] = button_visible
        if button_id == 210:
            self.config.toolbar['visible']['install_magisk'] = button_visible
        if button_id == 220:
            self.config.toolbar['visible']['magisk_backup_manager'] = button_visible
        if button_id == 225:
            self.config.toolbar['visible']['pif_manager'] = button_visible
        if button_id == 230:
            self.config.toolbar['visible']['sos'] = button_visible
        if button_id == 300:
            self.config.toolbar['visible']['lock_bootloader'] = button_visible
        if button_id == 310:
            self.config.toolbar['visible']['unlock_bootloader'] = button_visible
        if button_id == 900:
            self.config.toolbar['visible']['configuration'] = button_visible

        self.toolbar_flags = self.get_toolbar_config()
        # Rebuild the toolbar with the updated flags
        self._build_toolbar(self.toolbar_flags, True)

    # -----------------------------------------------
    #                  _on_tb_update
    # -----------------------------------------------
    def _on_tb_update(self, event):
        clicked_item_id = event.GetId()
        # print(f"Clicked item ID: {clicked_item_id}")

        if clicked_item_id == 21010:
            self.config.toolbar['tb_position'] = 'top'
        elif clicked_item_id == 21020:
            self.config.toolbar['tb_position'] = 'left'
        elif clicked_item_id == 21030:
            self.config.toolbar['tb_position'] = 'right'
        elif clicked_item_id == 21040:
            self.config.toolbar['tb_position'] = 'bottom'
        elif clicked_item_id == 21100:
            # Button Text
            self.config.toolbar['tb_show_text'] = event.IsChecked()
            if not event.IsChecked():
                self.config.toolbar['tb_show_icons'] = True
                self.tb_show_button_item.Check(True)
        elif clicked_item_id == 21200:
            # Button icon
            self.config.toolbar['tb_show_icons'] = event.IsChecked()
            if not event.IsChecked():
                self.config.toolbar['tb_show_text'] = True
                self.tb_show_text_item.Check(True)

        self.toolbar_flags = self.get_toolbar_config()
        # Rebuild the toolbar with the updated flags
        self._build_toolbar(self.toolbar_flags, True)

    # -----------------------------------------------
    #                  _build_devices_menu
    # -----------------------------------------------
    def _build_devices_menu(self):
        # Clear existing items and mapping
        while self.devices_menu.GetMenuItemCount() > 0:
            self.devices_menu.DestroyItem(self.devices_menu.FindItemByPosition(0))

        # Initialize device menu item mapping
        self._device_menu_map = {}

        # Scan Enabled Devices
        scan_enabled_item = self.devices_menu.Append(wx.ID_ANY, _("Scan Enabled Devices"), _("Scan only enabled devices (faster)"))
        scan_enabled_item.SetBitmap(images.scan_24.GetBitmap() if hasattr(images, 'scan_24') else wx.NullBitmap)
        self.Bind(wx.EVT_MENU, self._on_scan_enabled_devices, scan_enabled_item)

        # Scan All Devices
        scan_all_item = self.devices_menu.Append(wx.ID_ANY, _("Scan All Devices"), _("Scan all connected devices regardless of enable/disable settings"))
        scan_all_item.SetBitmap(images.scan_all_24.GetBitmap() if hasattr(images, 'scan_all_24') else wx.NullBitmap)
        self.Bind(wx.EVT_MENU, self._on_scan_all_devices, scan_all_item)

        self.devices_menu.AppendSeparator()

        # Load devices from devices.json
        devices = load_devices_json()

        if not devices:
            # No devices found in config
            no_devices_item = self.devices_menu.Append(wx.ID_ANY, _("No devices configured"), _("Connect and scan devices to populate this list"))
            no_devices_item.Enable(False)
        else:
            # Add each device as a checkable menu item
            for device_id, device_data in sorted(devices.items()):
                enabled = device_data.get('enabled', True)
                connected = device_data.get('connected', False)

                # Build display name using get_device_display_name
                display_name = get_device_display_name(device_id, devices=devices)

                # Add visual indicator for connected devices
                if connected:
                    display_name = "● " + display_name
                else:
                    display_name = "○ " + display_name

                menu_id = wx.NewIdRef()
                menu_item = self.devices_menu.Append(menu_id, display_name, _("Click to enable/disable device scanning"), wx.ITEM_CHECK)
                menu_item.Check(enabled)

                # Store device_id mapping
                self._device_menu_map[menu_id] = device_id

                self.Bind(wx.EVT_MENU, self._on_device_toggle, menu_item)

        # Manage Devices
        if devices:
            self.devices_menu.AppendSeparator()
        manage_devices_item = self.devices_menu.Append(wx.ID_ANY, f"{_('Manage Devices')}...", _("Manage device entries - delete, rename, enable/disable"))
        manage_devices_item.SetBitmap(themed_bitmap(images.settings_24) if hasattr(images, 'settings_24') else wx.NullBitmap)
        self.Bind(wx.EVT_MENU, self._on_manage_devices, manage_devices_item)

        # Force menu bar to refresh
        if self.menuBar.IsAttached():
            self.menuBar.Refresh()

    # -----------------------------------------------
    #                  _on_scan_all_devices
    # -----------------------------------------------
    def _on_scan_all_devices(self, event):
        self._perform_scan(scan_all=True)

    # -----------------------------------------------
    #                  _on_scan_enabled_devices
    # -----------------------------------------------
    def _on_scan_enabled_devices(self, event):
        self._perform_scan(scan_all=False)

    # -----------------------------------------------
    #                  _on_device_toggle
    # -----------------------------------------------
    def _on_device_toggle(self, event):
        menu_id = event.GetId()
        device_id = self._device_menu_map.get(menu_id)
        if device_id:
            new_state = toggle_device_enabled(device_id)
            if new_state is not None:
                status = "enabled" if new_state else "disabled"
                print(f"Device {device_id} is now {status} for scanning.")
                toast_msg = (
                    _("Device %s is now enabled for scanning.") % device_id
                    if new_state
                    else _("Device %s is now disabled for scanning.") % device_id
                )
                self.toast(_("Device Scan"), toast_msg)

    # -----------------------------------------------
    #                  _on_manage_devices
    # -----------------------------------------------
    def _on_manage_devices(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Manage Devices")
            print("==============================================================================")
            puml(":Manage Devices;\n", True)
            dlg = ManageDevicesDialog(self)
            dlg.ShowModal()
            dlg.Destroy()

            # Refresh the Devices menu and connected devices dropdown to reflect any changes
            self._build_devices_menu()
            self._refresh_device_choice_labels()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Error opening Manage Devices dialog")
            traceback.print_exc()

    # -----------------------------------------------
    #                  _on_help_about
    # -----------------------------------------------
    def _on_help_about(self, event):
        from About import AboutDlg
        about = AboutDlg(self)
        about.ShowModal()
        about.Destroy()
        if getattr(self, '_pf_restart_pending', False):
            try:
                wx.GetApp().ExitMainLoop()
            except Exception:
                pass

    # -----------------------------------------------
    #                  _on_advanced_config
    # -----------------------------------------------
    def _on_advanced_config(self, event):
        print("\n==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Settings")
        print("==============================================================================")
        advanced_setting_dialog = AdvancedSettings(parent=self)
        print("Entering Advanced Configuration ...")
        res = advanced_setting_dialog.ShowModal()
        advanced_setting_dialog.Destroy()
        if res == wx.ID_OK:
            # self.Freeze()
            # show / hide advanced settings
            self._advanced_options_hide(not self.config.advanced_options)
            populate_boot_list(self)
            if self.config.flash_mode != 'customFlash':
                set_flash_button_state(self)
            self._update_custom_flash_options()
            self.toolbar_flags = self.get_toolbar_config()
            # Rebuild the toolbar with the updated flags
            self._build_toolbar(self.toolbar_flags, True)
            self._sync_device_monitor_state()
            self.update_widget_states()
            # save config
            self.config.save(get_config_file_path())
            # self.Thaw()

    # -----------------------------------------------
    #                  _on_package_manager
    # -----------------------------------------------
    def _on_package_manager(self, event):
        print("\n==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated App Manager")
        print("==============================================================================")
        device = get_phone()
        if device and not ensure_device_unlocked(device, parent=self, action_name=_("App Manager")):
            return
        self._on_spin('start')
        dlg = None
        try:
            # load labels if not already loaded
            if not get_labels() and os.path.exists(get_labels_file_path()):
                with open(get_labels_file_path(), "r", encoding='ISO-8859-1', errors="replace") as f:
                    set_labels(json.load(f))
            try:
                dlg = PackageManager(self)
            except Exception:
                traceback.print_exc()
                return
            if dlg is None or dlg.device is None:
                self.clear_device_selection()
                return
            self._on_spin('stop')
            try:
                result = dlg.ShowModal()
                if result != wx.ID_OK:
                    print(f"{datetime.now():%Y-%m-%d %H:%M:%S} Closing App Manager ...\n")
            except Exception:
                traceback.print_exc()
        finally:
            if dlg is not None:
                dlg.Destroy()
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_install_apk
    # -----------------------------------------------
    def _on_install_apk(self, event):
        print("\n==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Install APK")
        print("==============================================================================")
        device = get_phone(True)
        if not device:
            print("ERROR: Please select a device before attempting APK Installation")
            self.toast(_("APK Install"), _("❌ ERROR: Please select a device before attempting APK Installation."))
            self.clear_device_selection()
            return
        if not ensure_device_unlocked(device, parent=self, action_name=_("Install APK")):
            return

        wildcard = "Android Applications (*.apk)|*.apk"
        dialog = wx.FileDialog(self, _("Select one or multiple APK file(s) to install"), wildcard=wildcard, style=wx.FD_OPEN | wx.FD_MULTIPLE)

        if dialog.ShowModal() == wx.ID_CANCEL:
            print("⚠️ User cancelled the file(s) selection operation")
            return     # the user changed their mind
        paths = dialog.GetPaths()
        dialog.Destroy()

        try:
            title = _("APK installation options")
            buttons_text = [_("Install"), _("Cancel")]
            checkboxes=[_("Set ownership to Play Store Market"), _("Bypass low target sdk block")]
            message = _("**APK installation options**<br/>\n")
            message += "\n"
            message += _("This is a summary of available options.<br/>\n")
            message += "\n"
            message += _("1. **Set ownership to Play Store Market** This option sets the ownership to Play Store (as if it was installed from Play Store).<br/>\n")
            message += _("   Android auto apps require that they be installed from the Play Market.<br/>\n")
            message += "\n"
            message += _("2. Starting with Android 14, apps with a targetSdkVersion lower than 23 can't be installed.<br/>\n")
            message += _("   Requiring apps to meet these minimum target API level requirements improves security and privacy for users.<br/><br/>\n")
            message += _("   Malware often targets older API levels in order to bypass security and privacy protections that have been introduced in newer Android versions.<br/>\n")
            message += _("   For example, some malware apps use a `targetSdkVersion` of 22 to avoid being subjected to the runtime permission model\n")
            message += _("   introduced in 2015 by Android 6.0 Marshmallow (API level 23).<br/>\n")
            message += _("   This Android 14 change makes it harder for malware to avoid security and privacy improvements.<br/>\n")
            message += _("   Attempting to install an app targeting a lower API level will result in an installation failure.<br/><br/>\n")
            message += _("   **Bypass low target sdk block** option bypasses that enforcement.\n")
            message += "\n"
            message += _("_If you have selected multiple APKs to install, the options will apply to all APKs._\n")

            print(f"\n*** Dialog ***\n{message}\n______________\n")
            puml(":Dialog;\n", True)
            puml(f"note right\n{message}\nend note\n")
            dlg = MessageBoxEx(
                parent=self,
                title=title,
                message=message,
                button_texts=buttons_text,
                default_button=1,
                disable_buttons=None,
                is_md=True,
                size=[960,520],
                checkbox_labels=checkboxes,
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
                geometry_key="msg_apk_install_options",
            )
            result = dlg.ShowModal()
            dlg.Destroy()
            if result > 0 and result <= len(buttons_text):
                print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed {buttons_text[result - 1]}")
                puml(f":User Pressed {buttons_text[result - 1]};\n")
            else:
                print(f"{datetime.now():%Y-%m-%d %H:%M:%S} Dialog closed or invalid result: {result}")
                puml(f":Dialog closed or invalid result;\n")

            method = result
            if method == 2:
                puml("}\n")
                print("Aborting ...\n")
                return
            print("Selected options:")
            checkbox_values = get_dlg_checkbox_values()
            if not checkbox_values:
                return
            for i in range(len(checkboxes)):
                print(f"{checkboxes[i]}: {bool(checkbox_values[i])}")
            print("\n")

            self._on_spin('start')
            count = len(paths)
            i = 0
            for pathname in paths:
                i += 1
                debug(f"Installing {i}/{count} {ntpath.basename(pathname)} ...")
                try:
                    device.install_apk(pathname, fastboot_included=True, owner_playstore=checkbox_values[0], bypass_low_target=checkbox_values[1])
                except IOError:
                    traceback.print_exc()
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Cannot install file '{pathname}'")
        except Exception:
            traceback.print_exc()
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_move_end
    # -----------------------------------------------
    def _on_move_end(self, event):
        if not self.IsIconized() and not self.IsMaximized():
            pos = self.GetPosition()
            if pos.x > -10000 and pos.y > -10000:
                self.config.pos_x, self.config.pos_y = pos.x, pos.y
        if self.resizing:
            # Perform the action only if resizing is complete
            self.resizing = False
            auto_resize_boot_list(self)
        event.Skip()

    # -----------------------------------------------
    #                  _on_close
    # -----------------------------------------------
    def _on_close(self, event):
        with contextlib.suppress(Exception):
            monitor = getattr(self, 'device_monitor', None)
            if monitor is not None:
                monitor.stop()
        try:
            set_console_widget(None)
        except Exception:
            pass
        if not getattr(self, '_pf_restart_pending', False):
            if not self.IsIconized() and not self.IsMaximized():
                self.config.pos_x, self.config.pos_y = self.GetPosition()
                dip_wh = save_window_size_dip(self)
                if dip_wh is not None:
                    self.config.width, self.config.height = dip_wh
            self.config.save(get_config_file_path())
            if getattr(self.config, 'kill_adb_on_exit', False):
                with contextlib.suppress(Exception):
                    adb_kill_server_on_exit()
        puml(":Exit PixelFlasher;<<#palegreen>>\nend\n@enduml\n")
        wx.Exit()

    # -----------------------------------------------
    #                  _on_resize
    # -----------------------------------------------
    def _on_resize(self, event):
        self.resizing = True
        dip_wh = save_window_size_dip(self)
        if dip_wh is not None:
            self.config.width, self.config.height = dip_wh

        tb = getattr(self, 'tb', None)
        if tb is not None and hasattr(tb, 'reflow_for_parent'):
            tb.reflow_for_parent()
        self.Layout()
        if hasattr(self, 'main_panel') and self.main_panel:
            self.main_panel.update_virtual_size()
        event.Skip(True)

    # -----------------------------------------------
    #                  _on_dpi_changed
    # -----------------------------------------------
    def _on_dpi_changed(self, event):
        event.Skip()
        wx.CallAfter(self._apply_dpi_update)

    def _apply_dpi_update(self):
        with contextlib.suppress(Exception):
            if not self:
                return
            self.Freeze()
            try:
                self._build_toolbar(self.toolbar_flags, destroy=True)
                self._rebuild_boot_image_list()
                self.flash_button.SetMinSize(dip_size(self, -1, 40))
                self.support_button.SetMinSize(dip_size(self, -1, 30))
                self.spinner.SetMinSize(dip_size(self, 48, 48))
                self.console_ctrl.SetMinSize(dip_size(self, 120, 120))
                list_h = max(dip(self, 96), self.list.GetCharHeight() * 6)
                self.list.SetMinSize(wx.Size(dip(self, 120), list_h))
                self._update_uniform_button_widths()
            finally:
                self.Thaw()
            self._refresh_ui()
            auto_resize_boot_list(self)

    # -----------------------------------------------
    #                  _on_link_clicked
    # -----------------------------------------------
    def _on_link_clicked(self, event):
        try:
            self._on_spin('start')
            menu_item_id = event.GetId()

            # Handle special cases like issue, feature, project items
            special_items = {
                self.issue_item.GetId(): (HELP_MENU_ITEMS["issue"]["url"], HELP_MENU_ITEMS["issue"]["description"]),
                self.feature_item.GetId(): (HELP_MENU_ITEMS["feature"]["url"], HELP_MENU_ITEMS["feature"]["description"]),
                self.project_page_item.GetId(): (HELP_MENU_ITEMS["project"]["url"], HELP_MENU_ITEMS["project"]["description"]),
                self.forum_item.GetId(): (HELP_MENU_ITEMS["forum"]["url"], HELP_MENU_ITEMS["forum"]["description"]),
            }

            # Check if this is one of our links menu items
            if menu_item_id in special_items:
                url, description = special_items[menu_item_id]
            elif hasattr(self, 'link_urls') and menu_item_id in self.link_urls:
                url, description = self.link_urls[menu_item_id]
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unknown menu item clicked, id: {menu_item_id}")
                self._on_spin('stop')
                return

            print(f"Open Link {description} {url}")
            puml(f":Open Link;\nnote right\n=== {description}\n[[{url}]]\nend note\n", True)
            res = webbrowser.open_new(url)
            debug(f"Open Link {description} {url} {res}")

        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while opening a link")
            traceback.print_exc()
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_open_config_folder
    # -----------------------------------------------
    def _on_open_config_folder(self, event):
        try:
            self._on_spin('start')
            open_folder(self, get_sys_config_path())
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while opening configuration folder")
            traceback.print_exc()
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_open_pf_home
    # -----------------------------------------------
    def _on_open_pf_home(self, event):
        try:
            self._on_spin('start')
            open_folder(self, get_config_path())
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while opening PixelFlasher working directory")
            traceback.print_exc()
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_support_zip
    # -----------------------------------------------
    def _on_support_zip(self, event):
        timestr = time.strftime('%Y-%m-%d_%H-%M-%S')
        with wx.FileDialog(self, _("Save support file"), '', f"support_{timestr}.zip", wildcard="Support files (*.zip)|*.zip",
                        style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as fileDialog:

            if fileDialog.ShowModal() == wx.ID_CANCEL:
                return     # the user changed their mind

            # save the current contents in the file
            pathname = fileDialog.GetPath()
            try:
                config_path = get_config_path()
                support_zip = os.path.join(config_path, 'support.zip')
                self._on_spin('start')
                create_support_zip()
                debug(f"Saving support file to: {pathname}")
                with open(support_zip, "rb") as binaryfile :
                    with open(pathname, 'wb') as file:
                        byte_array = binaryfile.read()
                        file.write(byte_array)
                print(f"Saved support file to: {pathname}")
            except IOError:
                wx.LogError(_("Cannot save current data in file '%s'.") % pathname)
                traceback.print_exc()
            finally:
                self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_exit_app
    # -----------------------------------------------
    def _on_exit_app(self, event):
        self.config.save(get_config_file_path())
        self.Close(True)

    # -----------------------------------------------
    #                  OnColClick
    # -----------------------------------------------
    def OnColClick(self, event):
        column = event.GetColumn() + 1
        current_sort_column = self.config.boot_sort_column

        # Determine the sort column and direction based on the clicked column
        if current_sort_column == column:
            # Same column clicked, toggle the sorting direction
            sorting_direction = 'DESC' if self.config.boot_sorting_direction == 'ASC' else 'ASC'
        else:
            # Different column clicked, default sorting direction is ASC
            sorting_direction = 'ASC'

        self.config.boot_sort_column = column
        self.config.boot_sorting_direction = sorting_direction

        populate_boot_list(self, sortColumn=column, sorting_direction=sorting_direction)

    # -----------------------------------------------
    #                  toast
    # -----------------------------------------------
    def toast(self, title, message):
        if self.config.show_notifications:
            notification = adv.NotificationMessage(title, message, parent=None, flags=wx.ICON_INFORMATION)
            notification.SetIcon(images.Icon_dark_256.GetIcon())
            notification.Show()

    # -----------------------------------------------
    #                  _on_xml_view
    # -----------------------------------------------
    def _on_xml_view(self, event):
        print("\n==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Dump Screen Xml")
        print("==============================================================================")
        try:
            self._on_spin('start')
            device = get_phone(True)
            if not device:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: You must first select a valid device.")
                self.toast(_("Dump Screen Xml"), _("❌ ERROR: No device selected"))
                self.clear_device_selection()
                return
            if not ensure_device_unlocked(device, parent=self, action_name=_("Dump Screen Xml")):
                return
            timestr = time.strftime('%Y-%m-%d_%H-%M-%S')
            with wx.FileDialog(self, _("Dump Screen Xml"), '', f"screen_dump_{timestr}.xml", wildcard="Screen Dump (*.xml)|*.xml",
                            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as fileDialog:
                if fileDialog.ShowModal() == wx.ID_CANCEL:
                    return     # the user changed their mind
                pathname = fileDialog.GetPath()
                device.ui_action(f"/data/local/tmp/screen_dump_{timestr}.xml", pathname)
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered in function _on_xml_view")
            traceback.print_exc()
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_cancel_ota
    # -----------------------------------------------
    def _on_cancel_ota(self, event):
        print("\n==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Cancel OTA Update")
        print("==============================================================================")
        try:
            self._on_spin('start')
            print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Cancel OTA Update")
            device = get_phone(True)
            if device:
                ota_clean_start_time = time.time()
                res = device.reset_ota_update()
                ota_clean_time = time.time() - ota_clean_start_time
                if ota_clean_time > 10:
                    print(f"ℹ️ Cleaning up previous OTA update took {ota_clean_time:.2f} seconds. Cleaning it again one more time for good measure ...")
                    res = device.reset_ota_update()
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: You must first select a valid device.")
                self.toast(_("Cancel OTA Update"), _("❌ ERROR: No device selected"))
                self.clear_device_selection()
                return
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while cancelling OTA Update")
            traceback.print_exc()
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_check_otacerts
    # -----------------------------------------------
    def _on_check_otacerts(self, event):
        print("\n==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Check OTA Certs")
        print("==============================================================================")
        try:
            self._on_spin('start')
            debug(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Check OTA Certs")
            device = get_phone(True)
            if device:
                res = device.exec_cmd("unzip -l /system/etc/security/otacerts.zip")
                print(res)
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: You must first select a valid device.")
                self.toast(_("Check OTA Certs"), _("❌ ERROR: No device selected"))
                self.clear_device_selection()
                return
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while checking OTA Certs")
            traceback.print_exc()
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  Test
    # -----------------------------------------------
    def Test(self, event):
        print("\n==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Test Function")
        print("==============================================================================")
        print("Entering Test function (used during development only) ...")
        # print("Error: ❌ (U+274C, Cross Mark)")
        # print("Warning: ⚠️ (U+26A0, Warning)")
        # print("Info: ℹ️ (U+2139, Information Source)")
        # print("Fatal: ☠️ (U+2620, Skull and Crossbones)")
        # print("Checkmark: ✅")

        # device = get_phone(True)
        # if device:
        #     update_phones(device.id)
        self.clear_device_selection()

    # -----------------------------------------------
    #                  _on_open_url_on_device
    # -----------------------------------------------
    def _on_open_url_on_device(self, event):
        print("\n==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Open URL on Device")
        print("==============================================================================")
        try:
            device = get_phone(True)
            if device:
                if not ensure_device_unlocked(device, parent=self, action_name=_("Open URL on Device")):
                    return
                # show a dialog to enter the URL
                title = _("Open URL on Device")
                message = _("Enter the URL to open on the device:")
                dlg = wx.TextEntryDialog(self, message, title, "https://")
                dlg.CentreOnParent(wx.BOTH)
                if dlg.ShowModal() == wx.ID_OK:
                    url = dlg.GetValue().strip()
                    if not url:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: URL cannot be empty")
                        self.toast(_("Open URL on Device"), _("❌ ERROR: URL cannot be empty."))
                        return
                    print(f"Opening URL on device: {url}")
                    puml(f":Open URL on Device;\nnote right\n=== Open URL on Device\n[[{url}]]\nend note\n", True)
                    res = device.perform_package_action(pkg=None, action='open-url', isSystem=False, url=url)
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while opening URL on device")
            traceback.print_exc()
            self.toast(_("Open URL on Device"), _("❌ ERROR: Failed to open URL on device."))

    # -----------------------------------------------
    #                  _on_pi_analysis_report
    # -----------------------------------------------
    def _on_pi_analysis_report(self, event):
        print("\n==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Device analysis for PIF")
        print("==============================================================================")
        timestr = time.strftime('%Y-%m-%d_%H-%M-%S')
        device = get_phone(True)
        current_debug = get_verbose()

        if not device:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: No device selected")
            print("Please select a device and try again.")
            print("Aborting ...")
            self.clear_device_selection()
            return -1
        if not ensure_device_unlocked(device, parent=self, action_name=_("Device Analysis Report")):
            return -1

        title = _("Device Analysis Report")
        message = _("**This feature will generate a device analysis report that you could optionally post online to get assistance on Play Integrity related issues.**<br/>\n")
        message += "\n"
        message += _("There will be two versions created.<br/>\n")
        message += "\n"
        message += _("1. Unfiltered version, that would have some sensitive information such as Device ID.\n")
        message += _("2. Sanitized version which will filter out sensitive information<br/>\n")
        message += "\n"
        message += _("**Note:** If you're using publicly shared keybox, keep the checkbox `Redact Keybox details` unticked so that the keybox information is included in the report.<br/>\n")
        message += _("If you're using a private keybox, please tick the checkbox `Redact Keybox details` to redact keybox details.<br/>\n")
        message += "\n"
        message += _("**This report will include the following details:**<br/>\n")
        message += "\n"
        message += _("- Device state and other device related details.\n")
        message += _("- Magisk (if available):\n")
        message += _("	- modules list.\n")
        message += _("	- denylist.\n")
        message += _("- TrickyStore (if available):\n")
        message += "	- `/data/adb/tricky_store/spoof_build_vars`\n"
        message += _("	- `/data/adb/tricky_store/keybox.xml` (Not the contents, just if the certificates are revoked or not)\n")
        message += "	- `/data/adb/tricky_store/target.txt`\n"
        message += "	- `/data/adb/tricky_store/security_patch.txt`\n"
        message += "	- `/data/adb/tricky_store/tee_status`\n"
        message += _("- TEESim (if available):\n")
        message += _("	- `/data/adb/teesim/keybox.xml` and keybox(es) configured in `/data/adb/teesim/config.json` (Not the contents, just if the certificates are revoked or not)\n")
        message += "	- `/data/adb/teesim/config.json`\n"
        message += "	- `/data/adb/teesim/overrides.json`\n"
        message += "	- `/data/adb/teesim/harvested.json`\n"
        message += _("- PlayIntegrity Fork (if available):\n")
        message += "	- `/data/adb/modules/playintegrityfix/custom.pif.json`\n"
        message += "	- `/data/adb/modules/playintegrityfix/custom.pif.prop`\n"
        message += "	- `/data/adb/modules/playintegrityfix/custom.app_replace.list`\n"
        message += "	- `/data/adb/modules/playintegrityfix/scripts-only-mode`\n"
        message += _("- TargetedFix (if available):\n")
        message += f"	- `{TARGETEDFIX_CONFIG_PATH}/target.txt`\n"
        message += _("	- Contents of every app json configuration referenced in target.txt\n")
        message += _("- PlayIntegrityFix (if available):\n")
        message += "	- `/data/adb/modules/playintegrityfix/pif.json`\n"
        message += "	- `/data/adb/pif.json`\n"
        message += _("- HMA-OSS (if available):\n")
        message += "	- `/data/misc/hide_my_applist_*/status.json`\n"
        message += "	- `/data/misc/hide_my_applist_*/preset_cache*.json`\n"
        message += "	- `/data/misc/hide_my_applist_*/config.json`\n"
        message += _("	- `/data/misc/hide_my_applist_*/log/runtime.log` (last 50 lines)\n")
        message += _("- Whether a testkey ROM is used or not.\n")
        message += _("- logcat for PlayIntegrity and TrickyStore related logs.\n")
        message += _("- Playstore and GMS versions.\n")
        message += _("- Droidguard VM list.\n")
        message += _("- If any custom ROM injection apps are installed from:\n")
        message += "    - Xiaomi.eu\n"
        message += "    - EliteRoms\n"
        message += "    - helluvaOS\n"
        message += "    - hentaiOS\n"
        message += "    - Evolution X\n"
        message += "    - PixelOS\n"
        message += _("- Check overlays (if contents of /debug_ramdisk is visible without root)\n")
        message += "\n"
        message += _("**NOTE:**\n")
        message += _("This report will be saved at a location of your choosing, and will **not** be part of PixelFlasher captured logs (even though you see it in the console), so rest assured, if you submit support.zip for PixelFlasher related issues, even if you had generated such report, it will never be included in the support.zip file.<br/>\n")
        message += _("Your privacy is yours to keep.<br/>\n")
        message += "\n"
        message += _("If you continue you'd only be generating the report, and not posting it online.<br/>\n")
        message += _("If you want to post it online, please make sure to remove any sensitive information from the report before posting it online.<br/>\n")
        message += "\n"
        message += _("**Are you sure you want to continue?**<br/>\n")

        checkboxes = [_("Redact Keybox details")]
        checkbox_initial_values = [False]
        dlg = MessageBoxEx(
            parent=self,
            title=title,
            message=message,
            button_texts=[_('Yes'), _('No')],
            default_button=1,
            disable_buttons=None,
            is_md=True,
            size=[915,700],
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
            geometry_key="msg_pi_analysis_report",
        )
        result = dlg.ShowModal()
        dlg.Destroy()

        redact_keybox = False
        option = result
        # option 2 - No
        if option == 2:
            print("User canceled Device Analysis.")
            print("Aborting ...\n")
            return -1
        # option 1 - Yes
        elif option == 1:
            checkbox_values = get_dlg_checkbox_values()
            if checkbox_values is not None:
                for i in range(len(checkboxes)):
                    print(f"{checkboxes[i]}: {bool(checkbox_values[i])}")
                print("\n")
                # enable / disable redaction based on checkbox
                redact_keybox = checkbox_values[0]

            set_puml_state(False)
            if device and device.hardware:
                hardware = device.hardware
            else:
                hardware = "unknown"
            with wx.FileDialog(self, _("Save device analysis"), '', f"{hardware}_analysis_{timestr}.log", wildcard="log files (*.log)|*.log",
                            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as fileDialog:
                if fileDialog.ShowModal() == wx.ID_CANCEL:
                    return     # the user changed their mind

                logfile = fileDialog.GetPath()
            try:
                self._on_spin('start')
                config_path = get_config_path()
                tmp_dir_full = os.path.join(config_path, 'tmp')

                print(f"Logging to {logfile}")
                self.change_logfile(logfile)
                t = f":{datetime.now():%Y-%m-%d %H:%M:%S}"
                print("\n==============================================================================")
                print(f" 🚀 {datetime.now():%Y-%m-%d %H:%M:%S} Starting Device analysis for PIF")
                print("==============================================================================")
                print(f"PixelFlasher version: {VERSION}")

                # Device details
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Getting Device details ...")
                print("==============================================================================")
                set_verbose(not redact_keybox)
                self._print_device_details(device)
                set_verbose(current_debug)
                if not device.rooted:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: device is not rooted")
                    print("Perhaps su permissions are not granted to shell process?")
                    print("Please grant su permissions to shell process and try again.\nPixelFlasher should show that the device is rooted.")
                    print("Aborting ...")
                    return -1

                # Testkey check
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking for testkey ...")
                print("==============================================================================")
                self._on_spin('start')
                self._on_check_otacerts(None)

                # SELinux Load timestamp
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking SElinux load timestamp ...")
                print("==============================================================================")
                self._on_spin('start')
                res = device.selinux_load_timestamp()
                print(res)

                # Overlay FS Mount count
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking Overlay FS Mount count ...")
                print("==============================================================================")
                self._on_spin('start')
                res = device.mount_count()
                print(res)

                # Magisk Denylist / Enforced
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking Magisk denylist ...")
                print("==============================================================================")
                self._on_spin('start')
                cmd = "magisk --denylist ls"
                res = device.exec_cmd(cmd, True)
                print(res)

                # Magisk Denylist / Enforced
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking Magisk denylist enforced ...")
                print("==============================================================================")
                self._on_spin('start')
                res = device.magisk_denylist_enforced
                if res:
                    print("Magisk denylist is enforced")
                else:
                    print("Magisk denylist is not enforced")

                # Zygisk enabled
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking Zygisk status ...")
                print("==============================================================================")
                self._on_spin('start')
                res = device.magisk_zygisk_enabled
                if res:
                    print("Magisk Zygisk is enabled")
                else:
                    print("Magisk Zygisk is disabled")

                # TrickyStore - spoof_build_vars
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking Tricky Store spoof_build_vars ...")
                print("==============================================================================")
                res = device.file_content("/data/adb/tricky_store/spoof_build_vars", True, False)
                if res != -1:
                    print(f"--------------------\n{res}\n--------------------")

                # TrickyStore - target.txt
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking Tricky Store target.txt ...")
                print("==============================================================================")
                res = device.file_content("/data/adb/tricky_store/target.txt", True, False)
                if res != -1:
                    print(f"--------------------\n{res}\n--------------------")

                # TrickyStore - security_patch.txt
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking Tricky Store security_patch.txt ...")
                print("==============================================================================")
                res = device.file_content("/data/adb/tricky_store/security_patch.txt", True, False)
                if res != -1:
                    print(f"--------------------\n{res}\n--------------------")

                # TrickyStore - tee_status
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking Tricky Store tee_status ...")
                print("==============================================================================")
                res = device.file_content("/data/adb/tricky_store/tee_status", True, False)
                if res != -1:
                    print(f"--------------------\n{res}\n--------------------")

                # TrickyStore - keybox.xml
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking Tricky Store keybox status ...")
                print("==============================================================================")
                keybox_xml = '/data/adb/tricky_store/keybox.xml'
                res, unused = device.check_file(keybox_xml, True, False)
                if res == 1:
                    keybox_file = os.path.join(tmp_dir_full, "keybox.xml")
                    debug(f"Pulling {keybox_xml} from the phone to: {keybox_file} ...")
                    res = device.pull_file(keybox_xml, f"\"{keybox_file}\"", with_su=True)
                    if res != 0:
                        print(f"Error: Failed to pull {keybox_xml} from the phone.")
                    else:
                        set_verbose(not redact_keybox)
                        res = check_kb(keybox_file)
                        print(f"Result: {res}")
                        set_verbose(current_debug)

                res, unused = device.check_file('/data/adb/modules/playintegrityfork', True, False)
                pif_module_path = '/data/adb/modules/playintegrityfork' if res == 1 else '/data/adb/modules/playintegrityfix'

                # PlayIntegrity Fork - custom.pif.json
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking PlayIntegrity Fork custom.pif.json ...")
                print("==============================================================================")
                res = device.file_content(f"{pif_module_path}/custom.pif.json", True, False)
                if res != -1:
                    print(f"--------------------\n{res}\n--------------------")

                # TEESIM - read config.json once so we can inspect all configured keyboxes
                teesim_config_content = device.file_content(TEESIM_CONFIG_PATH, True, False)

                # TEESIM - keybox(es)
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking TEESimulator keybox status ...")
                print("==============================================================================")
                teesim_keyboxes = device.get_teesim_keybox_entries(
                    config_content=teesim_config_content,
                    include_default_if_empty=True,
                )
                used_teesim_names = set()
                for idx, entry in enumerate(teesim_keyboxes):
                    keybox_xml = entry['path']
                    profiles = entry.get('profiles') or []
                    profile_note = f" (profiles: {', '.join(profiles)})" if profiles else ""
                    if entry.get('exists'):
                        print(f"Checking TEESimulator keybox: {keybox_xml}{profile_note}")
                        base_name = os.path.basename(keybox_xml) or "keybox.xml"
                        local_name = base_name if base_name not in used_teesim_names else f"teesim_{idx}_{base_name}"
                        used_teesim_names.add(local_name)
                        keybox_file = os.path.join(tmp_dir_full, local_name)
                        debug(f"Pulling {keybox_xml} from the phone to: {keybox_file} ...")
                        res = device.pull_file(keybox_xml, f"\"{keybox_file}\"", with_su=True)
                        if res != 0:
                            print(f"Error: Failed to pull {keybox_xml} from the phone.")
                        else:
                            set_verbose(not redact_keybox)
                            res = check_kb(keybox_file)
                            print(f"Result: {res}")
                            set_verbose(current_debug)
                    elif entry.get('from_config'):
                        print(f"⚠️ Configured TEESimulator keybox not found on device: {keybox_xml}{profile_note}")

                # TEESIM - config.json
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking TEESIM  config.json ...")
                print("==============================================================================")
                if teesim_config_content != -1:
                    print(f"--------------------\n{teesim_config_content}\n--------------------")

                # TEESIM - harvested.json
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking TEESIM  harvested.json ...")
                print("==============================================================================")
                res = device.file_content("/data/adb/teesim/harvested.json", True, False)
                if res != -1:
                    print(f"--------------------\n{res}\n--------------------")

                # TEESIM - overrides.json
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking TEESIM  overrides.json ...")
                print("==============================================================================")
                res = device.file_content("/data/adb/teesim/overrides.json", True, False)
                if res != -1:
                    print(f"--------------------\n{res}\n--------------------")

                # PlayIntegrity Fork - custom.pif.prop
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking PlayIntegrity Fork custom.pif.prop ...")
                print("==============================================================================")
                res = device.file_content(f"{pif_module_path}/custom.pif.prop", True, False)
                if res != -1:
                    print(f"--------------------\n{res}\n--------------------")

                # PlayIntegrity Fork - custom.app_replace.list
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking PlayIntegrity Fork custom.app_replace.list ...")
                print("==============================================================================")
                res = device.file_content(f"{pif_module_path}/custom.app_replace.list", True, False)
                if res != -1:
                    print(f"--------------------\n{res}\n--------------------")

                # PlayIntegrity Fork - custom.app_replace_list.txt
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking PlayIntegrity Fork custom.app_replace_list.txt ...")
                print("==============================================================================")
                res = device.file_content(f"{pif_module_path}/custom.app_replace_list.txt", True, False)
                if res != -1:
                    print(f"--------------------\n{res}\n--------------------")

                # PlayIntegrity Fork - scripts-only-mode
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking PlayIntegrity Fork custom.app_replace.list ...")
                print("==============================================================================")
                res, unused = device.check_file(f'{pif_module_path}/scripts-only-mode', True, False)
                if res == 1:
                    print("scripts-only-mode is enabled")
                else:
                    print("scripts-only-mode is disabled")

                # TargetedFix target.txt
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking TargetedFix target.txt ...")
                print("==============================================================================")
                res = device.file_content(f"{TARGETEDFIX_CONFIG_PATH}/target.txt", True, False)
                if res != -1:
                    print(f"--------------------\n{res}\n--------------------")
                    for line in res.splitlines():
                        if line:
                            target = device.file_content(f"{TARGETEDFIX_CONFIG_PATH}/{line.strip()}.json", True, False)
                            if target != -1:
                                print(f"--------------------\n{line.strip()}\n--------------------")
                            else:
                                print(f"--------------------\n{line.strip()} - Not found\n--------------------")

                # PlayIntegrityFix - pif.json
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking PlayIntegrityFix pif.json ...")
                print("==============================================================================")
                res = device.file_content("/data/adb/modules/playintegrityfix/pif.json", True, False)
                if res != -1:
                    print(f"--------------------\n{res}\n--------------------")

                # PlayIntegrityFix - older pif.json
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking PlayIntegrityFix older pif.json ...")
                print("==============================================================================")
                res = device.file_content("/data/adb/pif.json", True, False)
                if res != -1:
                    print(f"--------------------\n{res}\n--------------------")

                # HMA-OSS
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking HMA-OSS ...")
                print("==============================================================================")
                print_hma_oss_analysis(device)

                # Playstore versions
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking Playstore versions ...")
                print("==============================================================================")
                res = device.exec_cmd("dumpsys package com.android.vending | grep -e versionName -e codePath", True)
                print(res)

                # GMS versions
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking GMS versions ...")
                print("==============================================================================")
                res = device.exec_cmd("dumpsys package com.google.android.gms | grep -e versionName -e codePath", True)
                print(res)

                # Check for conflicting custom ROM injection apps
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Check for custom ROM injection apps ...")
                print("==============================================================================")
                # # Xiaomi.eu
                print("Checking for Xiaomi.eu ROM injection ...")
                res = device.exec_cmd("ls -lR /product/app/XiaomiEUInject", True)
                print(res)
                res = device.exec_cmd("ls -lR /product/app/XiaomiEUInject-Stub", True)
                print(res)
                # # EliteRoms
                print("Checking for EliteRoms ROM injection ...")
                res = device.exec_cmd("ls -lR /system/app/EliteDevelopmentModule", True)
                print(res)
                res = device.exec_cmd("ls -lR /system/app/XInjectModule", True)
                print(res)
                # # helluvaOS
                print("Checking for helluvaOS ROM injection ...")
                res = device.exec_cmd("ls -lR /system_ext/app/helluvaProductDevice*", True)
                print(res)
                res = device.exec_cmd("ls -lR /system_ext/app/helluvaProductSecretStub", True)
                print(res)
                # # hentaiOS
                print("Checking for hentaiOS ROM injection ...")
                res = device.exec_cmd("ls -lR /system_ext/app/hentaiLewdbSVTDummy", True)
                print(res)
                # # Evolution X
                print("Checking for Evolution X ROM injection ...")
                res = device.exec_cmd("ls -lR /system_ext/app/PifPrebuilt", True)
                print(res)
                # # PixelOS
                print("Checking for PixelOS ROM injection ...")
                res = device.exec_cmd("ls -lR /system_ext/overlay/CertifiedPropsOverlay.apk", True)
                print(res)

                # Check for overlay detection
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Check for overlay detection ...")
                print("==============================================================================")
                print("Checking for /debug_ramdisk contents without root...")
                res = device.exec_cmd("ls -lR /debug_ramdisk", False)
                print(res)
                print("Checking for /debug_ramdisk contents with root...")
                res = device.exec_cmd("ls -lR /debug_ramdisk", True)
                print(res)

                # Check for Droidguard VM list
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Checking for droidguard VM list ...")
                print("==============================================================================")
                res = device.exec_cmd("ls -lR /data/data/com.google.android.gms/app_dg_cache", True)
                print(res)

                # logcat for PlayIntegrity related logs
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} Getting pif logcat ...")
                print("==============================================================================")
                res = device.get_logcat("pif", True)
                if res:
                    print(f"--------------------\n{res}\n--------------------")

                # logcat for PlayIntegrity related logs
                print("\n==============================================================================")
                print(f" 🔍 {datetime.now():%Y-%m-%d %H:%M:%S} getting Tricky Store logcat ...")
                print("==============================================================================")
                res = device.get_logcat("tricky", True)
                if res:
                    print(f"--------------------\n{res}\n--------------------")

            except Exception as e:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while analyzing the device")
                traceback.print_exc()
            finally:
                print(f"Device Analysis Complete, saved to {logfile}")
                sanitized_logfile = logfile.replace('.log', '_sanitized.log')
                if os.path.exists(logfile):
                    try:
                        import shutil
                        shutil.copy2(logfile, sanitized_logfile)
                        sanitize_file(sanitized_logfile)
                        print(f"Sanitized copy saved to: {sanitized_logfile}")
                    except Exception as e:
                        print(f"❌ Error creating sanitized copy: {e}")
                set_puml_state(True)
                self.reset_logfile()
                set_verbose(current_debug)
                print(f"End Device Analysis.\n")
                self._on_spin('stop')

    # -----------------------------------------------
    #                  _advanced_options_hide
    # -----------------------------------------------
    def _advanced_options_hide(self, value):
        try:
            self.Freeze()
            if value:
                # flash options
                self.flash_both_slots_checkBox.Hide()
                self.disable_verity_checkBox.Hide()
                self.disable_verification_checkBox.Hide()
                self.fastboot_force_checkBox.Hide()
                self.fastboot_verbose_checkBox.Hide()
                self.temporary_root_checkBox.Hide()
                self.wipe_checkBox.Hide()
                # ROM options
                self.custom_rom_checkbox.Hide()
                self.custom_rom.Hide()
                self.process_rom.Hide()
                # Custom Flash Radio Button
                # if we're turning off advanced options, and the current mode is customFlash, hide, it
                self.mode_radio_button.LastInGroup.Hide()
                # Custom Flash Image options
                self.live_boot_radio_button.Hide()
                self.flash_radio_button.Hide()
                self.image_choice.Hide()
                self.image_file_picker.Hide()
                self.paste_selection.Hide()
                # Menu items
                self.partitions_menu.Enable(False)
                self.logcat_menu.Enable(False)
                self.update_engine_logcat_menu.Enable(False)
                self.get_bootloader_versions_menu.Enable(False)
                self.open_url_menu.Enable(False)
                self.switch_slot_menu.Enable(False)
                self.reboot_fastbootd_menu.Enable(False)
                self.reboot_recovery_menu.Enable(False)
                self.reboot_recovery_interactive_menu.Enable(False)
                self.reboot_safe_mode_menu.Enable(False)
                self.reboot_download_menu.Enable(False)
                self.reboot_sideload_menu.Enable(False)
                self.bootloader_lock_menu.Enable(False)
                self.bootloader_unlock_menu.Enable(False)
                #
                a = self.mode_radio_button.Name
                # if we're turning off advanced options, and the current mode is customFlash, change it to dryRun
                if self.mode_radio_button.Name == 'mode-customFlash' and self.mode_radio_button.GetValue():
                    if get_ota():
                        self.enable_disable_radio_button('OTA', True, selected=True, just_select=True)
                        self.config.flash_mode = 'OTA'
                    else:
                        #self.mode_radio_button.PreviousInGroup.SetValue(True)
                        self.enable_disable_radio_button('dryRun', True, selected=True, just_select=True)
                        self.config.flash_mode = 'dryRun'
                    set_flash_button_state(self)
                    self._update_custom_flash_options()
            else:
                # flash options
                self.flash_both_slots_checkBox.Show()
                self.disable_verity_checkBox.Show()
                self.disable_verification_checkBox.Show()
                self.fastboot_force_checkBox.Show()
                self.fastboot_verbose_checkBox.Show()
                self.temporary_root_checkBox.Show()
                self.wipe_checkBox.Show()
                # ROM options
                self.custom_rom_checkbox.Show()
                self.custom_rom.Show()
                self.process_rom.Show()
                # Custom Flash Radio Button
                self.mode_radio_button.LastInGroup.Show()
                # Custom Flash Image options
                self.live_boot_radio_button.Show()
                self.flash_radio_button.Show()
                self.image_choice.Show()
                self.image_file_picker.Show()
                self.paste_selection.Show()
                # Menu items
                self.partitions_menu.Enable(True)
                self.logcat_menu.Enable(True)
                self.update_engine_logcat_menu.Enable(True)
                self.get_bootloader_versions_menu.Enable(True)
                self.open_url_menu.Enable(True)
                self.switch_slot_menu.Enable(True)
                self.reboot_fastbootd_menu.Enable(True)
                self.reboot_recovery_menu.Enable(True)
                self.reboot_recovery_interactive_menu.Enable(True)
                self.reboot_safe_mode_menu.Enable(True)
                self.reboot_download_menu.Enable(True)
                self.reboot_sideload_menu.Enable(True)
                self.bootloader_lock_menu.Enable(True)
                self.bootloader_unlock_menu.Enable(True)

            if self.config.show_custom_rom_options:
                self.custom_rom_checkbox.Show()
                self.custom_rom.Show()
                self.process_rom.Show()
            else:
                self.custom_rom_checkbox.Hide()
                self.custom_rom.Hide()
                self.process_rom.Hide()

            self.Thaw()
            self._refresh_ui()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while setting advanced options")
            traceback.print_exc()

    # -----------------------------------------------
    #                  _on_spin
    # -----------------------------------------------
    def _on_spin(self, state):
        wx.YieldIfNeeded()
        if state == 'start':
            set_operation_busy(True)
            self.spinner.Show()
            self.spinner_label.Show()
            self.support_button.Hide()
            self.spinner.Start()
            self.spinner.Refresh()
            self.SetCursor(wx.Cursor(wx.CURSOR_WAIT))
        else:
            self.spinner.Stop()
            self.spinner.Hide()
            self.spinner_label.Hide()
            self.support_button.Show()
            self.spinner.Refresh()
            self.SetCursor(wx.Cursor(wx.CURSOR_ARROW))
            if getattr(self, 'init_complete', False):
                set_operation_busy(False)

    # -----------------------------------------------
    #                  _refresh_ui
    # -----------------------------------------------
    def _refresh_ui(self):
        self.Freeze()
        try:
            tb = getattr(self, 'tb', None)
            if tb is not None and hasattr(tb, 'reflow_for_parent'):
                tb.reflow_for_parent()
            self.Layout()
            if hasattr(self, 'main_panel') and self.main_panel:
                self.main_panel.update_virtual_size()
            self.SendSizeEvent()
        finally:
            self.Thaw()
        self.Refresh()

    # -----------------------------------------------
    #                  _set_device_choice_items
    # -----------------------------------------------
    def _set_device_choice_items(self, device_strings=None):
        """Populate device_choice storing device.id in clientData for each entry."""
        self.device_choice.Clear()
        phones = get_phones() or []
        if phones:
            known_devices = load_devices_json() or {}
            for dev in phones:
                if dev:
                    known_data = get_device_entry(dev.id, devices=known_devices) or {}
                    self.device_choice.Append(dev.get_device_details(known_device_data=known_data), dev.id)
        elif device_strings:
            for item in device_strings:
                d_id = None
                parts = item.split()
                if len(parts) >= 3:
                    d_id = parts[2]
                self.device_choice.Append(item, d_id)

    # -----------------------------------------------
    #            _refresh_device_choice_labels
    # -----------------------------------------------
    def _refresh_device_choice_labels(self):
        """Refresh displayed labels in device_choice (e.g. after custom label edits) while preserving selection."""
        with contextlib.suppress(Exception):
            phones = get_phones() or []
            if not phones or self.device_choice.GetCount() == 0:
                return
            known_devices = load_devices_json() or {}
            phones_by_id = {dev.id: dev for dev in phones if dev and getattr(dev, 'id', None)}
            sel_idx = self.device_choice.GetSelection()
            new_device_list = []
            for idx in range(self.device_choice.GetCount()):
                dev_id = self.device_choice.GetClientData(idx)
                dev = phones_by_id.get(dev_id)
                if dev:
                    known_data = get_device_entry(dev.id, devices=known_devices) or {}
                    updated_label = dev.get_device_details(known_device_data=known_data)
                    new_device_list.append(updated_label)
                    if updated_label and updated_label != self.device_choice.GetString(idx):
                        self.device_choice.SetString(idx, updated_label)
                else:
                    new_device_list.append(self.device_choice.GetString(idx))
            if sel_idx != wx.NOT_FOUND:
                self.device_choice.Select(sel_idx)
            set_device_list(new_device_list)

    # -----------------------------------------------
    #                  _get_selected_device_id
    # -----------------------------------------------
    def _get_selected_device_id(self):
        sel = self.device_choice.GetSelection()
        if sel != wx.NOT_FOUND:
            with contextlib.suppress(Exception):
                data = self.device_choice.GetClientData(sel)
                if data:
                    return data
        text = self.device_choice.StringSelection
        if text:
            parts = text.split()
            if len(parts) >= 3:
                return parts[2]
        return None

    # -----------------------------------------------
    #                  _print_device_details
    # -----------------------------------------------
    def _print_device_details(self, device, generation=None):
        m_version = 0
        m_app_version = 0
        start = time.time()
        if generation is None:
            generation = get_selection_generation()

        # Gather full device properties and lightweight selection probes in 1 bundled call
        if device.true_mode == 'adb':
            device.collect_selection_bundle()
        else:
            device.ensure_full_init()

        # Refresh dropdown label for the selected device if full init refined its details
        with contextlib.suppress(Exception):
            sel_idx = self.device_choice.GetSelection()
            if sel_idx != wx.NOT_FOUND and self._get_selected_device_id() == device.id:
                updated_label = device.get_device_details()
                if updated_label and updated_label != self.device_choice.GetString(sel_idx):
                    self.device_choice.SetString(sel_idx, updated_label)
                    self.device_choice.Select(sel_idx)

        rooting_apps_info = None
        if device.true_mode == 'adb' and device.rooted:
            # Query rooting app packages once upfront so device.magisk_app_version reuses cached data
            rooting_apps_info = device.get_rooting_app_packages_info()

        print('')
        message = '=======================================\n'
        message += f"Selected Device on {datetime.now():%Y-%m-%d %H:%M:%S}:\n"
        message += '=======================================\n'
        wx.Yield()
        message += f"    Device ID:                       {device.id}\n"
        message += f"    Device Mode:                     {device.true_mode}\n"
        if device.mode == 'f.b' or device.true_mode == 'adb':
            message += f"    Device Model:                    {device.display_model or device.hardware}\n"
            message += f"    Device Active Slot:              {device.active_slot}\n"
            with contextlib.suppress(Exception):
                android_devices = get_android_devices()
                android_device = android_devices[device.hardware]
                if android_device:
                    message += f"    Device Name:                     {android_device['device']}\n"
                    message += f"    Device First API Level:          {android_device['first_api_level']}\n"
                    message += f"    Device Version End Date:         {android_device['android_version_end_date']}\n"
                    message += f"    Device Security Update End Date: {android_device['security_update_end_date']}\n"
            message += f"    Has init_boot partition:         {device.has_init_boot}\n"
            d_bootloader_version = device.get_prop('version-bootloader', 'ro.bootloader')
            message += f"    Device Bootloader Version:       {d_bootloader_version}\n"
            if d_bootloader_version and d_bootloader_version != 'unknown':
                min_safe_version = MIN_SAFE_BOOTLOADER_VERSIONS.get(device.hardware)
                if min_safe_version:
                    actual_bootloader_version = d_bootloader_version
                    if not actual_bootloader_version[0].isdigit() and '-' in actual_bootloader_version:
                        candidate_version = actual_bootloader_version.split('-', 1)[1]
                        if candidate_version and candidate_version[0].isdigit():
                            actual_bootloader_version = candidate_version
                    if is_bootloader_version_older(actual_bootloader_version, min_safe_version):
                        message += _("      ⚠️ WARNING: Bootloader version %s is older than the minimum ARB safe version %s\n") % (d_bootloader_version, min_safe_version)
                        self.toast(_("WARNING! ARB Affected"), _("⚠️ Bootloader version: %s is older than the minimum ARB safe version: %s") % (d_bootloader_version, min_safe_version))

        wx.Yield()
        if device.true_mode == 'adb':
            message += f"    Device is Rooted:                {device.rooted}\n"
            if device.user_unlocked is True:
                unlock_display = f"True ({device.user_state or 'AFU'})"
            elif device.user_unlocked is False:
                unlock_display = f"False (Before First Unlock / {device.user_state or 'RUNNING_LOCKED'})"
            else:
                unlock_display = "Unknown"
            message += f"    First Unlock Completed (AFU):    {unlock_display}\n"
            message += f"    /data/local/tmp accessible:      {device.tmp_readable}\n"
            if device.is_bfu:
                print(f"\n⚠️ {datetime.now():%Y-%m-%d %H:%M:%S} WARNING: Device {device.id} has not completed its first unlock after reboot (Before First Unlock).")
                print("Encrypted user data and apps are inaccessible until the screen is unlocked at least once after reboot.")
                self.toast(_("Device Analysis"), _("⚠️ Device is locked (Before First Unlock). Please unlock the screen."))
            elif not device.tmp_readable:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: /data/local/tmp is not accessible, this will affect some features.")
                print("This often is caused by Apatch or KernelSU.\n You can read about it here with possible solutions: https://github.com/badabing2005/PixelFlasher/issues/275#issuecomment-2641278840")
                self.toast(_("Device Analysis"), _("❌ ERROR: /data/local/tmp is not accessible, this will affect some features."))
            message += f"    Device Build:                    {device.build}\n"
            ro_product_first_api_level = device.get_prop('ro.product.first_api_level')
            message += f"    Device API Level:                {device.api_level}\n"
            with contextlib.suppress(Exception):
                android_versions = get_android_versions()
                if ro_product_first_api_level in android_versions:
                    launch_version = android_versions[ro_product_first_api_level]
                    message += f"    Launch Version:                  {launch_version['Name']}\n"
                    message += f"    Attestation Version:             {launch_version['Attestation Version']}\n"
                if device.api_level and device.api_level in android_versions:
                    android_version = android_versions[device.api_level]
                    message += f"    Android Version:                 {android_version['Version']}\n"
                    message += f"    Android Name:                    {android_version['Name']}\n"
                    message += f"    Android Codename:                {android_version['Codename']}\n"
                    message += f"    Android Release Date:            {android_version['Release date']}\n"
                    message += f"    Android Latest Update:           {android_version['Latest update']}\n"
            wx.Yield()
            if device.rooted:
                message += self.get_vbmeta(device)
            wx.Yield()
            if device.true_mode != 'sideload':
                message += f"    Device Architecture:             {device.architecture}\n"
                message += f"    Device Kernel:                   {device.kernel}\n"
                message += f"    Device Kernel Version:           {device.get_prop('ro.kernel.version')}\n"
                message += f"    Device KMI:                      {device.kmi}\n"
                if not device.kmi:
                    message += f"    Guessed KMI:                     {device.kmi_guessed}\n"
                message += f"    CONFIG_KALLSYMS:                 {device.config_kallsyms}\n"
                message += f"    CONFIG_KALLSYMS_ALL:             {device.config_kallsyms_all}\n"
                message += f"    Page Size:                       {device.get_page_size()}\n"
                message += f"    SElinux load timestamp:          {device.selinux_load_timestamp()}\n"
                message += f"    Overlay FS Mount Count:          {device.mount_count()}\n"
                message += f"    oem_unlock_supported:            {device.get_prop('sys.oem_unlock_supported')}\n"
                message += f"    sys_oem_unlock_allowed:          {device.get_prop('sys.oem_unlock_allowed')}\n"
                message += f"    ro.boot.flash.locked:            {device.ro_boot_flash_locked}\n"
                message += f"    ro.boot.vbmeta.device_state:     {device.ro_boot_vbmeta_device_state}\n"
                message += f"    ro.product.first_api_level:      {ro_product_first_api_level}\n"
                message += f"    ro.boot.veritymode:              {device.get_prop('ro.boot.veritymode')}\n"
                message += f"    ro.boot.verifiedbootstate:       {device.ro_boot_verifiedbootstate}\n"
                message += f"    PF Bootloader Status:            {device.get_bl_status().upper()}\n"
                message += f"    ro.build.version.security_patch: {device.get_prop('ro.build.version.security_patch')}\n"
                message += f"    ro.vendor.build.security_patch:  {device.get_prop('ro.vendor.build.security_patch')}\n"
                message += f"    ro.secure:                       {device.get_prop('ro.secure')}\n"
                message += f"    ro.zygote:                       {device.get_prop('ro.zygote')}\n"
                message += f"    ro.vendor.product.cpu.abilist:   {device.get_prop('ro.vendor.product.cpu.abilist')}\n"
                message += f"    ro.vendor.product.cpu.abilist32: {device.get_prop('ro.vendor.product.cpu.abilist32')}\n"
                message += f"    ro.boot.hw.soc.sec-ar:           {device.get_prop('ro.boot.hw.soc.sec-ar')}\n"
                message += f"    ro.boot.hw.soc.nonsec-ar:        {device.get_prop('ro.boot.hw.soc.nonsec-ar')}\n"
                message += f"    ro.soc.model:                    {device.get_prop('ro.soc.model')}\n"
                message += f"    ro.board.platform:               {device.get_prop('ro.board.platform')}\n"
                wx.Yield()
                m_app_version = device.magisk_app_version
                if m_app_version:
                    message += f"    Magisk Manager Version:          {m_app_version}\n"
                    message += f"      Checked for Package:           {get_rooting_app_package('magisk')}\n"
        elif device.mode == 'f.b':
            wx.Yield()
            message += f"    Device Unlocked:                 {device.unlocked}\n"
            if not device.unlocked:
                message += f"    Device Unlockable:               {device.unlock_ability}\n"
            message += f"    slot-retry-count:a:              {device.get_prop('slot-retry-count:a')}\n"
            message += f"    slot-unbootable:a:               {device.get_prop('slot-unbootable:a')}\n"
            message += f"    slot-successful:a:               {device.get_prop('slot-successful:a')}\n"
            message += f"    slot-retry-count:b:              {device.get_prop('slot-retry-count:b')}\n"
            message += f"    slot-unbootable:b:               {device.get_prop('slot-unbootable:b')}\n"
            message += f"    slot-successful:b:               {device.get_prop('slot-successful:b')}\n"
            message += f"    ap-ar-s:                         {device.get_prop('ap-ar-s')}\n"
            message += f"    ap-ar-ns:                        {device.get_prop('ap-ar-ns')}\n"
            message += f"    PF Bootloader Status:            {device.get_bl_status().upper()}\n"
        wx.Yield()
        launch_async_pluck = False
        launch_async_mod_updates = False
        if device.rooted:
            _is_special_magisk = (
                is_special_magisk_version(device.su_version)
                or is_special_magisk_version(device.root_version)
                or (
                    "apatch" not in (device.su_version or "").lower()
                    and not is_ksu_su_version(device.su_version)
                    and is_special_magisk_version(device.magisk_version)
                )
            )
            _special_tag = "  [Special Magisk]" if _is_special_magisk else ""
            message += f"    Device Rooted with:              {device.su_version}{_special_tag}\n"
            message += f"    SU Version:                      {device.root_version}\n"
            wx.Yield()
            if "apatch" in device.su_version.lower():
                a_version = device.apatch_version
                message += f"      APatch Version:                {a_version}\n"
                message += "      Apatch Modules:\n"
                modules = device.apatch_modules_summary
                message += f"{modules}"
                wx.Yield()
            elif is_ksu_su_version(device.su_version):
                k_version = device.ksu_version
                message += f"      KSUd Version:                  {k_version}\n"
                message += "      KSUd Modules:\n"
                modules = device.ksu_modules_summary
                message += f"{modules}"
                wx.Yield()
            else:
                m_version = device.magisk_version
                message += f"      Magisk Version:                {m_version}\n"
                message += f"      Magisk Config SHA1:            {device.magisk_sha1}\n"
                message += f"      Magisk Denylist enforced:      {device.magisk_denylist_enforced}\n"
                message += f"      Magisk Zygisk enabled:         {device.magisk_zygisk_enabled}\n"
                message += "      Magisk Modules:\n"
                modules = device.magisk_modules_summary
                message += f"{modules}"
            wx.Yield()
            if "lsposed" in modules.lower():
                message += "      LSPosed Modules:\n"
                message += f"{device.lsposed_modules_summary}"
            # Bootloader metadata: print inline if already cached, else gather asynchronously
            cached_bl_meta = getattr(device, '_bootloader_metadata', None)
            if cached_bl_meta is not None:
                message += device.format_bootloader_metadata(cached_bl_meta)
            elif device.architecture in ('arm64-v8a', 'aarch64') and device.has_bootloader_metadata_partitions():
                message += "    Bootloader metadata:             Loading in background ...\n"
                launch_async_pluck = True
            else:
                message += "    Bootloader metadata is unavailable for this device.\n"

            # Check if module updates should be fetched asynchronously
            if getattr(self.config, 'check_module_updates', False) and not getattr(device, '_module_updates_checked', False):
                active_mods = device.get_active_root_modules()
                if any(getattr(m, 'updateJson', '') for m in active_mods):
                    launch_async_mod_updates = True

            # Check for rooting apps (reuses upfront result)
            result = rooting_apps_info if rooting_apps_info is not None else device.get_rooting_app_packages_info()
            message += "    Rooting app packages info:\n"
            for _key, _info in (result or {}).items():
                _name = _info.get('name') or _info.get('app_name') or _info.get('package', '')
                if _info.get('installed'):
                    _vc = _info.get('version_code', '') or _info.get('versionCode', '')
                    _version_versionCode = f"{_info.get('version', '')}:{_vc}"
                    message += f"      {_key:<15} {_name:<20} {_version_versionCode:<16} [{_info.get('package', '')}]\n"
                else:
                    message += f"      {_key:<15} Not Installed                         [{_info.get('package', '')}]\n"
            # Check for battery details
            _battery_details = device.get_battery_details()
            if _battery_details:
                for _line in str(_battery_details).splitlines():
                    message += f"    {_line}\n"
                message += "\n"
        else:
            print('')
        print(message)
        puml(f"note right\n{message}\nend note\n")
        self._check_for_bad_magisk(m_version, m_app_version)
        self._check_for_bad_kernel(device.kernel)
        end = time.time()
        print(f"Device Load time: {math.ceil(end - start)} seconds")
        wx.Yield()

        # Launch async background tasks (non-interlacing via emit_or_defer_console)
        if launch_async_pluck:
            dev_label = device.display_model or device.hardware or device.id
            def _on_bl_meta_done(metadata, _dev_id=device.id, _dev_label=dev_label, _gen=generation):
                title = f"Bootloader Metadata ({_dev_id} - {_dev_label}):"
                border = "=" * len(title)
                header = f"\n{border}\n{title}\n{border}\n"
                body = device.format_bootloader_metadata(metadata)
                full_msg = header + body
                emit_or_defer_console(
                    full_msg,
                    puml_note=f"note right\n{full_msg}\nend note\n",
                    device_id=_dev_id,
                    generation=_gen,
                )
            device.start_bootloader_metadata_async(on_complete=_on_bl_meta_done)

        if launch_async_mod_updates:
            dev_label = device.display_model or device.hardware or device.id
            def _on_mod_updates_done(summary, _dev_id=device.id, _dev_label=dev_label, _gen=generation):
                if not summary:
                    return
                updates = summary.get('updates') or []
                errors = summary.get('errors') or []
                checked = summary.get('checked', 0)
                if not updates and not errors and checked == 0:
                    return
                title = f"Module Update Check ({_dev_id} - {_dev_label}):"
                border = "=" * len(title)
                lines = [
                    "",
                    border,
                    title,
                    border,
                ]
                if updates:
                    for mod in updates:
                        new_ver = getattr(mod.updateDetails, 'version', '') if mod.updateDetails else ''
                        new_vc = getattr(mod.updateDetails, 'versionCode', '') if mod.updateDetails else ''
                        lines.append(f"    ⬆️ {mod.name:<36} {mod.version} ({mod.versionCode}) → {new_ver} ({new_vc}) [Update Available]")
                else:
                    lines.append(f"    ✅ All {checked} checked module(s) are up to date.")
                if errors:
                    for mod, err_url in errors:
                        mod_name = getattr(mod, 'name', '') or getattr(mod, 'id', '') or 'Unknown'
                        lines.append(f"    ⚠️ Could not check updates for {mod_name}: {err_url}")
                full_msg = '\n'.join(lines) + '\n'
                emit_or_defer_console(
                    full_msg,
                    puml_note=f"note right\n{full_msg}\nend note\n",
                    device_id=_dev_id,
                    generation=_gen,
                )
            device.start_module_updates_async(on_complete=_on_mod_updates_done)

    # -----------------------------------------------
    #                  get_vbmeta
    # -----------------------------------------------
    def get_vbmeta(self, device, message=''):
        try:
            if device.vbmeta is None:
                message += f"    vbmeta:                          UNKNOWN\n"
            elif device.vbmeta.type == 'none':
                message += f"    vbmeta:                          Not Present\n"
            else:
                alert = ''
                message += f"    vbmeta type:                     {device.vbmeta.type}\n"
                if device.vbmeta.type == 'ab':
                    message += f"    Slot A Verity:                   {enabled_disabled(device.vbmeta.verity_a)}\n"
                    message += f"    Slot A Verification:             {enabled_disabled(device.vbmeta.verification_a)}\n"
                    message += f"    Slot B Verity:                   {enabled_disabled(device.vbmeta.verity_b)}\n"
                    message += f"    Slot B Verification:             {enabled_disabled(device.vbmeta.verification_b)}\n"
                    if ( device.vbmeta.verity_a != device.vbmeta.verity_b ) or ( device.vbmeta.verification_a != device.vbmeta.verification_b ):
                        alert += _("\n    ⚠️ WARNING! WARNING! WARNING!    Slot a verity / verification does not match slot b verity / verification")
                else:
                    message += f"    Verity:                          {enabled_disabled(device.vbmeta.verity_a)}\n"
                    message += f"    Verification:                    {enabled_disabled(device.vbmeta.verification_a)}\n"
                # self.config.disable_verification is a disable flag, which is the inverse of device.vbmeta.verification
                if ( device.vbmeta.verity_a == self.config.disable_verity ) or ( device.vbmeta.verity_b == self.config.disable_verity ):
                    alert += _("\n    ⚠️ WARNING! WARNING! WARNING!    There is a mismatch of currently selected vbmeta verity state and device's verity state\n")
                if ( device.vbmeta.verification_a == self.config.disable_verification ) or ( device.vbmeta.verification_b == self.config.disable_verification ):
                    alert += _("\n    ⚠️ WARNING! WARNING! WARNING!    There is a mismatch of currently selected vbmeta verification state and device's verification state\n")
                    alert += _("                                     This has a device wipe implications, please double check.\n")
                # If SDK version is 36.0.2-14143358, and any of the vbmeta verification or verity states are disabled, show a warning that the SDK is buggy
                if get_sdk_version() == '36.0.2-14143358' and (self.disable_verity_checkBox.GetValue() or self.disable_verification_checkBox.GetValue()):
                    alert += _("\n    ⚠️ WARNING! WARNING! WARNING!    Android SDK version 36.0.2-14143358 is known to be buggy with disabled vbmeta verification or verity states.\n")
                    alert += _("                                     If you need to disable verity or verification, please use a different SDK version.\n\n")
                message += alert
                if alert != '':
                    self.toast(_("vbmeta Warning!"), alert)
            return message
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered while getting vbmeta data.")
            traceback.print_exc()

    # -----------------------------------------------
    #                  _check_for_bad_magisk
    # -----------------------------------------------
    def _check_for_bad_kernel(self, kernel):
        if kernel is None:
            return
        for bad_kernel in BANNED_KERNELS:
            if bad_kernel in kernel:
                print(f"⚠️ WARNING! Problematic Kernel: {kernel} is installed. Play Integrity would possibly fail.")
                print(f"Kernel string: {bad_kernel} is known to be banned.\n")
                self.toast(_("WARNING! Banned Kernel"), _("⚠️ Kernel string: %s is known to be banned.\nPlay Integrity would possibly fail.") % bad_kernel)
                puml(f":Kernel: {kernel} is detected;<<#red>>\n")
                puml("note right:This kernel is known to be banned")

    # -----------------------------------------------
    #                  _check_for_bad_magisk
    # -----------------------------------------------
    def _check_for_bad_magisk(self, m_version, m_app_version):
            bad_m_version = False
            bad_m_app_version = False
            if m_version in KNOWN_BAD_MAGISKS:
                bad_m_version = True
                print(f"⚠️ WARNING! Problematic Magisk Version:         {m_version} is installed. Advised not to use this version.")
            if m_app_version in KNOWN_BAD_MAGISKS:
                bad_m_app_version = True
                print(f"⚠️ WARNING! Problematic Magisk Manager Version: {m_app_version} is installed. Advised not to use this version.")

            if bad_m_version and bad_m_app_version:
                dlg = wx.MessageDialog(
                    None,
                    _("Magisk Version: %s is detected.\nMagisk Manager Version: %s is detected.\n\nThese versions of Magisk are known to have issues.\nRecommendation: Install stable version or one that is known to be good.") % (m_version, m_app_version),
                    _("Problematic Magisk Versions."),
                    wx.OK | wx.ICON_EXCLAMATION,
                )
                puml(f":Magisk Version: {m_version} is detected\nMagisk Manager Version: {m_app_version} is detected;<<#red>>\n")
                puml("note right:These versions of Magisk are known to have problems.")
                result = dlg.ShowModal()
            elif bad_m_version:
                dlg = wx.MessageDialog(
                    None,
                    _("Magisk Version: %s is detected.\nThis version of Magisk is known to have issues.\nRecommendation: Install stable version or one that is known to be good.") % m_version,
                    _("Problematic Magisk Version."),
                    wx.OK | wx.ICON_EXCLAMATION,
                )
                puml(f":Magisk Version: {m_version} is detected;<<#red>>\n")
                puml("note right:This version of Magisk is known to have problems.")
                result = dlg.ShowModal()
            elif bad_m_app_version:
                dlg = wx.MessageDialog(
                    None,
                    _("Magisk Manager Version: %s is detected.\nThis version of Magisk Manager is known to have issues.\nRecommendation: Install stable version or one that is known to be good.") % m_app_version,
                    _("Problematic Magisk Manager Version."),
                    wx.OK | wx.ICON_EXCLAMATION,
                )
                puml(f":Magisk Manager Version: {m_app_version} is detected;<<#red>>\n")
                puml("note right:This version of Magisk Manager is known to have problems;\n")
                result = dlg.ShowModal()

    # -----------------------------------------------
    #             _update_flash_button_appearance
    # -----------------------------------------------
    def _update_flash_button_appearance(self):
        mode = self.config.flash_mode
        is_danger = False
        if mode == 'customFlash':
            if getattr(self, 'wipe', False):
                label = _("Custom Flash Device (WIPE)")
                is_danger = True
            else:
                label = _("Custom Flash Device")
        elif mode == 'OTA':
            label = _("Sideload OTA")
        elif mode == 'keepData':
            label = _("Flash Device (Keep Data)")
        elif mode == 'wipeData':
            label = _("Flash Device (WIPE All Data)")
            is_danger = True
        elif mode == 'dryRun':
            label = _("Flash Device (Dry Run)")
        else:
            label = _("Flash Device")

        self.flash_button.SetLabel(label)
        variant = "danger" if is_danger else "primary"
        if isinstance(self.flash_button, ModernButton):
            self.flash_button.SetVariant(variant)
        else:
            if is_danger:
                self.flash_button.SetBackgroundColour(wx.Colour(196, 43, 28))
                self.flash_button.SetForegroundColour(wx.WHITE)
            else:
                self.flash_button.SetBackgroundColour(wx.NullColour)
                self.flash_button.SetForegroundColour(wx.NullColour)
            self.flash_button.Refresh()

    # -----------------------------------------------
    #                  _update_custom_flash_options
    # -----------------------------------------------
    def _update_custom_flash_options(self):
        image_mode = get_image_mode()
        image_path = get_image_path()
        self._update_flash_button_appearance()
        if self.config.flash_mode != 'customFlash':
            self.flash_radio_button.Enable(False)
            self.live_boot_radio_button.Enable(False)
            return
        self.live_boot_radio_button.Enable(False)
        self.flash_radio_button.Enable(False)
        self.flash_button.Enable(False)
        with contextlib.suppress(Exception):
            if image_path:
                filename, extension = os.path.splitext(image_path)
                extension = extension.lower()
                if image_mode == 'boot':
                    if extension == '.img':
                        self.live_boot_radio_button.Enable(True)
                        self.flash_radio_button.Enable(True)
                        self.flash_button.Enable(True)
                    else:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Selected file is not of type .img")
                elif image_mode in ['image', 'SIDELOAD']:
                    if extension == '.zip':
                        self.live_boot_radio_button.Enable(False)
                        self.flash_radio_button.Enable(True)
                        self.flash_button.Enable(True)
                        self.flash_radio_button.SetValue(True)
                    else:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Selected file is not of type .zip")
                elif extension == '.img':
                    self.live_boot_radio_button.Enable(False)
                    self.flash_radio_button.Enable(True)
                    self.flash_button.Enable(True)
                    self.flash_radio_button.SetValue(True)
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Selected file is not of type .img")

    # -----------------------------------------------
    #                  _select_configured_device
    # -----------------------------------------------
    def _select_configured_device(self, is_init=False):
        try:
            gen = next_selection_generation()
            if self.config.device:
                count = 0
                for device in get_phones():
                    wx.Yield()
                    if device.id == self.config.device:
                        self.device_choice.Select(count)
                        set_phone_id(device.id)
                        puml(f":Select Device;\n", True)
                        self._print_device_details(device, generation=gen)
                        self.update_google_images_menu(update_icons_only=not is_init)
                    count += 1
            elif self.device_choice.StringSelection:
                d_id = self._get_selected_device_id()
                if d_id:
                    self.config.device = d_id
                    for device in get_phones():
                        wx.Yield()
                        if device.id == d_id:
                            set_phone_id(device.id)
                            puml(f":Select Device;\n", True)
                            self._print_device_details(device, generation=gen)
                            self.update_google_images_menu(update_icons_only=not is_init)
            else:
                set_phone_id(None)
                self.device_label.Label = _("ADB Connected Devices")
            if self.device_choice.StringSelection == '':
                set_phone_id(None)
                self.device_label.Label = _("ADB Connected Devices")
                self.config.device = None
                if getattr(self, '_google_images_menu_built', False):
                    self.update_google_images_menu(update_icons_only=True)
                print(f"{datetime.now():%Y-%m-%d %H:%M:%S} No Device is selected!")
                puml(f":Select Device;\nnote right:No Device is selected!\n")
            self._reflect_slots()
            self.update_widget_states()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in function _select_configured_device")
            traceback.print_exc()

    # -----------------------------------------------
    #             _sync_device_monitor_state
    # -----------------------------------------------
    def _sync_device_monitor_state(self):
        """Start or stop background DeviceMonitor based on settings and SDK availability."""
        enabled = bool(getattr(self.config, 'auto_detect_devices', True))
        if enabled and get_sdk_state():
            if self.device_monitor is None:
                self.device_monitor = DeviceMonitor(
                    on_change=lambda added, removed, mode_changed: wx.CallAfter(
                        self._on_monitor_devices_changed, added, removed, mode_changed
                    )
                )
            if not self.device_monitor.is_running:
                self.device_monitor.start()
        elif self.device_monitor is not None and self.device_monitor.is_running:
            self.device_monitor.stop()

    # -----------------------------------------------
    #          _on_monitor_devices_changed
    # -----------------------------------------------
    def _on_monitor_devices_changed(self, added, removed, mode_changed):
        """Handle dynamic device attach/detach/mode-change events on the UI thread."""
        try:
            if not getattr(self, 'init_complete', False) or is_operation_busy():
                return

            now_ts = f"{datetime.now():%Y-%m-%d %H:%M:%S}"
            current_selected_id = self.config.device
            selected_was_removed = False
            selected_changed_mode = False

            def _mode_with_unlock(dev_obj):
                mode_text = dev_obj.true_mode
                if mode_text == 'adb':
                    cached_unlock = getattr(dev_obj, '_user_unlocked', None)
                    if cached_unlock is True:
                        return f"{mode_text}, AFU"
                    if cached_unlock is False:
                        return f"{mode_text}, ⚠️ BFU"
                return mode_text

            log_lines = []
            for dev in removed:
                label = dev.display_model or dev.hardware or dev.id
                log_lines.append(f"➖ {now_ts} Device disconnected: {dev.id} - {label} ({_mode_with_unlock(dev)})")
                if current_selected_id and dev.id == current_selected_id:
                    selected_was_removed = True
                    self._last_disconnected_selected_id = dev.id
                    self.config.device = None
                    set_phone_id(None)
                    next_selection_generation()

            for dev in added:
                label = dev.display_model or dev.hardware or dev.id
                log_lines.append(f"➕ {now_ts} Device connected: {dev.id} - {label} ({_mode_with_unlock(dev)})")

            mode_changed_ids = set()
            for old_mode, dev in mode_changed:
                label = dev.display_model or dev.hardware or dev.id
                log_lines.append(f"🔄 {now_ts} Device mode changed: {dev.id} - {label} ({old_mode} → {_mode_with_unlock(dev)})")
                mode_changed_ids.add(dev.id)
                if current_selected_id and dev.id == current_selected_id:
                    selected_changed_mode = True

            if log_lines:
                emit_or_defer_console("\n" + "\n".join(log_lines))

            # Rebuild dropdown and Devices menu from updated global phones list
            self._set_device_choice_items()
            self._build_devices_menu()

            # Check if a previously selected device that disconnected (e.g. reboot) just came back
            auto_reselect_id = None
            if not self.config.device and self._last_disconnected_selected_id:
                incoming_ids = {d.id for d in added} | mode_changed_ids
                if self._last_disconnected_selected_id in incoming_ids:
                    auto_reselect_id = self._last_disconnected_selected_id
                    self._last_disconnected_selected_id = None

            if selected_changed_mode and current_selected_id:
                # Re-select and run full mode-appropriate data grab (ADB bundle or Fastboot getvar all)
                self._on_spin('start')
                try:
                    self.config.device = current_selected_id
                    self._select_configured_device()
                finally:
                    self._on_spin('stop')
            elif auto_reselect_id:
                # Automatically restore selection and run full data grab for whatever mode it booted into
                self._on_spin('start')
                try:
                    self.config.device = auto_reselect_id
                    self._select_configured_device()
                finally:
                    self._on_spin('stop')
            elif self.config.device:
                # Preserve existing selection silently without interrupting the user
                restored = False
                for idx in range(self.device_choice.GetCount()):
                    if self.device_choice.GetClientData(idx) == self.config.device:
                        self.device_choice.Select(idx)
                        restored = True
                        break
                if not restored:
                    self.device_choice.Select(-1)
                    self.config.device = None
                    set_phone_id(None)
                    self.device_label.Label = _("ADB Connected Devices")
                    if getattr(self, '_google_images_menu_built', False):
                        self.update_google_images_menu(update_icons_only=True)
                    self._reflect_slots()
                    self.update_widget_states()
            elif selected_was_removed:
                self.device_choice.Select(-1)
                self.device_label.Label = _("ADB Connected Devices")
                if getattr(self, '_google_images_menu_built', False):
                    self.update_google_images_menu(update_icons_only=True)
                self._reflect_slots()
                self.update_widget_states()
        except Exception:
            traceback.print_exc()

    # -----------------------------------------------
    #                  refresh_device
    # -----------------------------------------------
    def refresh_device(self, look_for_device=None):
        print("Updating connected devices ...")
        if look_for_device:
            selected_device_id = look_for_device
            debug(f"Looking for requested device: {look_for_device}")
        else:
            selected_device = self.device_choice.StringSelection
            debug(f"Checking a previous device choice: [{selected_device}]")
            selected_device_id = None
            if selected_device:
                selected_device_id = self._get_selected_device_id() or self.config.device
                debug(f"Looking for previously selected device: {selected_device_id}")
        self._set_device_choice_items()
        found_device = False
        for idx in range(self.device_choice.GetCount()):
            dev_id = self.device_choice.GetClientData(idx)
            if selected_device_id and dev_id == selected_device_id:
                debug(f"Found device: {selected_device_id}, selecting it ...")
                found_device = True
                self._last_disconnected_selected_id = None
                self.config.device = selected_device_id
                self.device_choice.Select(idx)
                self._select_configured_device()
                break
        if not found_device:
            if selected_device_id:
                self._last_disconnected_selected_id = selected_device_id
            self.clear_device_selection()

    # -----------------------------------------------
    #                  clear_device_selection
    # -----------------------------------------------
    def clear_device_selection(self):
        device_id = self.config.device
        self.config.device = None
        next_selection_generation()
        selected_index = self.device_choice.GetSelection()
        debug(f"ℹ️ {datetime.now():%Y-%m-%d %H:%M:%S} Clearing device selection {self.device_choice.GetStringSelection()} ...")
        if selected_index != wx.NOT_FOUND:
            self.device_choice.Delete(selected_index)
            self.device_choice.Select(-1)
            set_phone_id(None)
            debug(f"ℹ️ {datetime.now():%Y-%m-%d %H:%M:%S} Cleared device selection {self.device_choice.GetStringSelection()}")
        phones = get_phones()
        if phones:
            for device in phones:
                if device.id == device_id:
                    phones.remove(device)
                    set_phones(phones)
                    debug(f"ℹ️ {datetime.now():%Y-%m-%d %H:%M:%S} Cleared device id: {device_id} from phones list.")
                    break
        if getattr(self, '_google_images_menu_built', False):
            self.update_google_images_menu(update_icons_only=True)
        self._reflect_slots()
        self.update_widget_states()

    # -----------------------------------------------
    #                  _reflect_slots
    # -----------------------------------------------
    def _reflect_slots(self):
        device = get_phone()
        if device:
            if device.active_slot == 'a':
                self.device_label.Label = _("ADB Connected Devices\nCurrent Active Slot: [A]")
                self.update_slot_image('a')
                set_a_only(False)
            elif device.active_slot == 'b':
                self.device_label.Label = _("ADB Connected Devices\nCurrent Active Slot: [B]")
                set_a_only(False)
                self.update_slot_image('b')
            else:
                self.device_label.Label = _("ADB Connected Devices")
                set_a_only(True)
                self.update_slot_image('none')
            self.update_rooted_image(device.rooted)
            if device.rooted:
                root_app_name, _mgr_ver, _root_ver = device.get_active_rooting_app_info()
                self.update_rooted_with_image(device.root_version, root_app_name=root_app_name)
            else:
                self.update_rooted_with_image('Not Rooted')
        else:
            self.device_label.Label = _("ADB Connected Devices")
            self.update_slot_image('none')
            self.update_rooted_image(False)
            if device and device.rooted:
                root_app_name, _mgr_ver, _root_ver = device.get_active_rooting_app_info()
                self.update_rooted_with_image(device.root_version, root_app_name=root_app_name)

    #-----------------------------------------------------------------------------
    #                          evaluate_condition
    #-----------------------------------------------------------------------------
    # Define the rules engine
    def evaluate_condition(self, condition):
        try:
            if condition == 'device_attached':
                device_id = get_phone_id()
                if device_id:
                    return True
                return False

            elif condition == 'device_mode_adb':
                device = get_phone()
                if device and device.mode == 'adb':
                    return True
                return False

            elif condition == 'device_mode_true_adb':
                device = get_phone()
                if device and device.mode == 'adb':
                    return True
                return False

            elif condition == 'device_is_rooted':
                device = get_phone()
                if device and device.rooted:
                    return True
                return False

            elif condition == 'mode_is_not_ota':
                if self.config.flash_mode != 'OTA':
                    return True
                return False

            elif condition == 'custom_flash':
                if self.config.flash_mode == 'customFlash':
                    return True
                return False

            elif condition == 'custom_rom':
                if self.config.show_custom_rom_options and self.config.custom_rom:
                    return True
                return False

            elif condition == 'custom_rom_selected':
                if self.config.custom_rom_path and os.path.exists(self.config.custom_rom_path):
                    return True
                return False

            elif condition == 'firmware_selected':
                if self.config.firmware_path and os.path.exists(self.config.firmware_path):
                    return True
                return False

            elif condition == 'not_custom_flash':
                if self.config.flash_mode != 'customFlash':
                    return True
                return False

            elif condition == 'dual_slot':
                device = get_phone()
                if device and device.active_slot in ['a', 'b']:
                    return True
                return False

            elif condition == 'slot_a':
                device = get_phone()
                if device and device.active_slot == 'a':
                    return True
                return False

            elif condition == 'slot_b':
                device = get_phone()
                if device and device.active_slot =='b':
                    return True
                return False

            elif condition == 'has_magisk_modules':
                device = get_phone()
                if device and device.magisk_modules_summary == '':
                    return False
                return True

            elif condition == 'boot_is_selected':
                boot = get_boot()
                if boot:
                    return True
                return False

            elif condition == 'valid_paste':
                image_mode = self.image_choice.Items[self.image_choice.GetSelection()]
                if image_mode in ['boot', 'init_boot']:
                    boot = get_boot()
                    if boot:
                        return True
                elif image_mode in ["vbmeta", "bootloader", "radio", "image", 'dtbo', 'vendor_boot', 'vendor_kernel_boot', 'super_empty']:
                    return True
                return False

            elif condition == 'boot_is_patched':
                boot = get_boot()
                if boot and boot.is_patched == 1:
                    return True
                return False

            elif condition == 'boot_is_not_patched':
                boot = get_boot()
                if boot and boot.is_patched == 1:
                    return False
                return True

            elif condition == 'boot_is_init_boot':
                boot = get_boot()
                if boot and boot.is_init_boot == 1:
                    return True
                return False

            elif condition == 'boot_is_not_init_boot':
                boot = get_boot()
                if boot and boot.is_init_boot == 0:
                    return True
                return False

            elif condition == 'partition_is_boot':
                partition = get_selected_boot_partition()
                if partition and partition == 'boot':
                    return True
                return False

            elif condition == 'custom_image_selected':
                image_path = get_image_path()
                if image_path:
                    return True
                return False

            elif condition == 'custom_image_mode_is_boot':
                image_mode = get_image_mode()
                if image_mode == 'boot':
                    return True
                return False

            elif condition == 'firmware_is_ota':
                return get_ota()

            elif condition == 'firmware_is_not_ota':
                return not get_ota()

            elif condition == 'sdk_ok':
                return get_sdk_state()

            elif condition == 'no_rule':
                return True

            elif condition == 'advanced_options':
                return self.config.advanced_options

            elif condition == 'scrcpy_path_is_set':
                if self.config.scrcpy['path'] != '' and os.path.exists(self.config.scrcpy['path']):
                    return True
                return False

            elif condition == 'is_gki':
                device = get_phone()
                if device and device.is_gki:
                    return True
                return False

            elif condition == 'is_not_gki':
                device = get_phone()
                if device and device.is_gki:
                    return False
                return True

            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unknown condition: {condition}")
                return False

        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while evaluating a rule")
            traceback.print_exc()
            return False

    #-----------------------------------------------------------------------------
    #                                   update_widget_states
    #-----------------------------------------------------------------------------
    def update_widget_states(self):
        try:
            widget_conditions = {
                self.sos_menu:                          ['no_rule'],
                self.reboot_menu:                       ['device_attached'],
                self.reboot_recovery_menu:              ['device_attached', 'advanced_options'],
                self.reboot_recovery_interactive_menu:  ['device_attached', 'advanced_options'],
                self.reboot_bootloader_menu:            ['device_attached'],
                self.reboot_fastbootd_menu:             ['device_attached', 'advanced_options'],
                self.reboot_system_menu:                ['device_attached'],
                self.shell_menu_item:                   ['device_attached'],
                self.scrcpy_menu_item:                  ['device_attached', 'scrcpy_path_is_set', 'device_mode_true_adb'],
                self.device_info_menu_item:             ['device_attached'],
                self.pif_info_menu_item:                ['device_attached', 'device_mode_true_adb'],
                self.props_as_json_menu_item:           ['device_attached'],
                self.xml_view_menu_item:                ['device_attached', 'device_mode_true_adb'],
                self.cancel_ota_menu_item:              ['device_attached', 'device_mode_true_adb', 'device_is_rooted'],
                self.check_otacerts_menu_item:          ['device_attached', 'device_mode_true_adb'],
                self.push_menu:                         ['device_attached', 'device_mode_adb'],
                self.push_file_to_tmp_menu:             ['device_attached', 'device_mode_adb'],
                self.push_file_to_download_menu:        ['device_attached', 'device_mode_adb'],
                self.bootloader_unlock_menu:            ['device_attached', 'advanced_options'],
                self.bootloader_lock_menu:              ['device_attached', 'advanced_options'],
                self.install_magisk_menu:               ['device_attached', 'device_mode_true_adb'],
                self.partitions_menu:                   ['device_attached', 'advanced_options'],
                self.logcat_menu:                       ['device_attached', 'device_mode_true_adb'],
                self.update_engine_logcat_menu:         ['device_attached', 'device_mode_true_adb'],
                self.get_bootloader_versions_menu:      ['device_attached', 'device_mode_true_adb', 'device_is_rooted'],
                self.pi_analysis_report_menu:           ['device_attached', 'device_is_rooted', 'device_mode_true_adb'],
                self.open_url_menu:                     ['device_attached', 'device_mode_true_adb'],
                self.install_apk:                       ['device_attached', 'device_mode_true_adb'],
                self.package_manager:                   ['device_attached', 'device_mode_true_adb'],
                self.no_reboot_checkBox:                ['device_attached'],
                self.image_file_picker:                 ['custom_flash'],
                self.image_choice:                      ['custom_flash'],
                self.custom_rom:                        ['custom_rom'],
                self.scan_button:                       ['sdk_ok'],
                self.scan_all_button:                   ['sdk_ok'],
                self.wifi_adb:                          ['sdk_ok'],
                self.device_choice:                     ['sdk_ok'],
                self.process_firmware:                  ['firmware_selected'],
                self.delete_boot_button:                ['boot_is_selected'],
                self.get_boot_info_button:              ['boot_is_selected'],
                self.boot_folder_button:                ['boot_is_selected'],
                self.folders_button:                    ['boot_is_selected'],
                self.firmware_folder_button:            ['boot_is_selected'],
                self.live_boot_button:                  ['device_attached', 'boot_is_selected'],
                self.flash_boot_button:                 ['device_attached', 'boot_is_selected'],
                self.paste_selection:                   ['device_attached','custom_flash', 'valid_paste'],
                # self.patch_custom_boot_button:          ['device_attached', 'device_mode_true_adb'],
                self.reboot_download_menu:              ['device_attached', 'device_mode_adb', 'advanced_options'],
                self.reboot_sideload_menu:              ['device_attached', 'advanced_options'],
                self.switch_slot_menu:                  ['device_attached', 'dual_slot', 'advanced_options'],
                self.process_rom:                       ['custom_rom', 'custom_rom_selected'],
                self.magisk_menu:                       ['device_attached', 'device_mode_true_adb'],
                self.magisk_backup_manager_menu:        ['device_attached', 'device_mode_true_adb', 'device_is_rooted'],
                self.data_adb_backup_menu:              ['device_attached', 'device_mode_true_adb', 'device_is_rooted'],
                self.data_adb_restore_menu:             ['device_attached', 'device_mode_true_adb', 'device_is_rooted'],
                self.data_adb_clear_menu:               ['device_attached', 'device_mode_true_adb', 'device_is_rooted'],
                self.start_shizuku_menu:                ['device_attached', 'device_mode_true_adb'],
                self.check_device_keybox_menu:          ['device_attached', 'device_mode_true_adb', 'device_is_rooted'],
                # self.pif_manager_menu:                  ['device_attached', 'device_mode_true_adb'],
                self.reboot_safe_mode_menu:             ['device_attached', 'device_mode_adb', 'device_is_rooted', 'advanced_options'],
                # self.verity_menu_item:                  ['device_attached', 'device_mode_true_adb', 'device_is_rooted'],
                self.disable_verity_checkBox:           ['device_attached'],
                self.disable_verification_checkBox:     ['device_attached'],
                self.flash_both_slots_checkBox:         ['device_attached', 'mode_is_not_ota', 'dual_slot'],
                self.flash_to_inactive_slot_checkBox:   ['device_attached', 'mode_is_not_ota', 'dual_slot'],
                self.fastboot_force_checkBox:           ['device_attached', 'mode_is_not_ota', 'dual_slot'],
                self.wipe_checkBox:                     ['device_attached', 'custom_flash'],
                self.temporary_root_checkBox:           ['not_custom_flash', 'boot_is_patched', 'boot_is_selected', 'partition_is_boot'],
                self.patch_button:                      ['device_attached', 'device_mode_true_adb'],
                self.patch_magisk_button:               ['device_attached', 'device_mode_true_adb', 'boot_is_selected', 'boot_is_not_patched'],
                self.patch_magisk_special_button:       ['device_attached', 'device_mode_true_adb', 'boot_is_selected', 'boot_is_not_patched'],
                self.patch_kernelsu_button:             ['device_attached', 'device_mode_true_adb', 'boot_is_selected', 'boot_is_not_patched', 'is_gki'],
                self.patch_kernelsu_lkm_button:         ['device_attached', 'device_mode_true_adb', 'boot_is_selected', 'boot_is_not_patched', 'is_gki'],
                self.patch_kernelsu_legacy_button:      ['device_attached', 'device_mode_true_adb', 'boot_is_selected', 'boot_is_not_patched', 'is_not_gki'],
                self.patch_kernelsu_next_button:        ['device_attached', 'device_mode_true_adb', 'boot_is_selected', 'boot_is_not_patched', 'is_gki'],
                self.patch_kernelsu_next_lkm_button:    ['device_attached', 'device_mode_true_adb', 'boot_is_selected', 'boot_is_not_patched', 'is_gki'],
                self.patch_apatch_button:               ['device_attached', 'device_mode_true_adb', 'boot_is_selected', 'boot_is_not_patched'],
                self.patch_apatch_manual_button:        ['device_attached', 'device_mode_true_adb', 'boot_is_selected', 'boot_is_not_patched'],
                self.patch_sukisu_button:               ['device_attached', 'device_mode_true_adb', 'boot_is_selected', 'boot_is_not_patched', 'is_gki'],
                self.patch_sukisu_lkm_button:           ['device_attached', 'device_mode_true_adb', 'boot_is_selected', 'boot_is_not_patched', 'is_gki'],
                self.patch_wild_ksu_button:             ['device_attached', 'device_mode_true_adb', 'boot_is_selected', 'boot_is_not_patched', 'is_gki'],
                self.patch_wild_ksu_lkm_button:         ['device_attached', 'device_mode_true_adb', 'boot_is_selected', 'boot_is_not_patched', 'is_gki'],
                self.patch_bakasu_button:               ['device_attached', 'device_mode_true_adb', 'boot_is_selected', 'boot_is_not_patched', 'is_gki'],
                self.patch_bakasu_lkm_button:           ['device_attached', 'device_mode_true_adb', 'boot_is_selected', 'boot_is_not_patched', 'is_gki'],
                # Special handling of non-singular widgets
                'mode_radio_button.OTA':                ['firmware_selected', 'firmware_is_ota'],
                'mode_radio_button.keepData':           ['firmware_selected', 'firmware_is_not_ota'],
                'mode_radio_button.wipeData':           ['firmware_selected', 'firmware_is_not_ota'],
                'mode_radio_button.dryRun':             ['firmware_selected', 'firmware_is_not_ota'],
                # Toolbar tools handling by ID
                5:                                      ['device_attached'],                                                # Install APK
                8:                                      ['device_attached'],                                                # Package Manager
                10:                                     ['device_attached'],                                                # Shell
                15:                                     ['device_attached', 'scrcpy_path_is_set'],                          # Scrcpy
                20:                                     ['device_attached'],                                                # Device Info
                # 30:                                     ['device_attached', 'device_mode_true_adb', 'device_is_rooted'],  # Check Verity Verification
                40:                                     ['device_attached'],                                                # Partition Manager
                45:                                     ['no_rule'],                                                        # Check KB
                50:                                     ['device_attached', 'device_is_rooted'],                            # PI Analysis Report
                100:                                    ['device_attached', 'dual_slot'],                                   # Switch Slot
                110:                                    ['device_attached'],                                                # Reboot System
                120:                                    ['device_attached'],                                                # Reboot Bootloader
                125:                                    ['device_attached'],                                                # Reboot Fastbootd
                130:                                    ['device_attached'],                                                # Reboot Recovery
                135:                                    ['device_attached'],                                                # Reboot Interactive Recovery
                140:                                    ['device_attached', 'device_mode_adb', 'device_is_rooted'],         # Reboot Safe Mode
                150:                                    ['device_attached', 'device_mode_adb'],                             # Reboot Download
                160:                                    ['device_attached'],                                                # Reboot Sideload
                200:                                    ['device_attached', 'device_mode_true_adb'],                        # Magisk Modules
                # 210:                                    ['device_attached'],                                                # Magisk Install
                220:                                    ['device_attached', 'device_mode_true_adb', 'device_is_rooted'],    # Magisk Backup Manager
                # 225:                                    ['device_attached', 'device_mode_adb'],                           # Pif Manager
                230:                                    ['no_rule'],                                                        # SOS
                300:                                    ['device_attached'],                                                # Lock
                310:                                    ['device_attached'],                                                # Unlock
            }

            for widget, conditions in widget_conditions.items():
                # Evaluate conditions for the widget using the rules engine
                enable_widget = all(self.evaluate_condition(condition) for condition in conditions)

                # Set the state of the widget
                if isinstance(widget, int):
                    # Check if the widget is a toolbar tool ID
                    tb = getattr(self, 'tb', None)
                    if tb is not None:
                        tb.EnableTool(widget, enable_widget)
                elif isinstance(widget, str):
                    # Handle special case for Flash Mode Radio Button Widget
                    if widget.startswith('mode_radio_button'):
                        name = widget.split('.')[1]
                        self.enable_disable_radio_button(name, enable_widget)
                else:
                    # Handle normal widget objects
                    widget.Enable(enable_widget)

        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while updating widgets.")
            traceback.print_exc()

    # -----------------------------------------------
    #                  _on_select_device
    # -----------------------------------------------
    def _on_select_device(self, event):
        try:
            self._on_spin('start')
            d_id = self._get_selected_device_id()
            if d_id:
                self._last_disconnected_selected_id = None
                gen = next_selection_generation()
                self.config.device = d_id
                for device in get_phones():
                    wx.YieldIfNeeded()
                    if device.id == d_id:
                        set_phone_id(device.id)
                        self.config.device = device.id
                        self._print_device_details(device, generation=gen)
                        self.update_google_images_menu(update_icons_only=True)
                self._reflect_slots()
            self.update_widget_states()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while selecting a device")
            traceback.print_exc()
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _perform_scan
    # -----------------------------------------------
    def _perform_scan(self, scan_all=False):
        # scan_all: If True, scan all devices regardless of enable/disable settings.
        #           If False, only scan enabled devices (respects device filter).
        startScan = time.time()
        try:

            # Determine scan mode text
            if scan_all:
                header = "User initiated Scan (All Devices)"
                scanning_msg = "Scanning for All Devices ..."
                puml_text = ":Scan for All Devices;"
            else:
                header = "User initiated Scan"
                scanning_msg = "Scanning for Devices ..."
                puml_text = ":Scan for Devices;"

            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} {header}")
            print("==============================================================================")

            if get_adb():
                print(f"\n{datetime.now():%Y-%m-%d %H:%M:%S} {scanning_msg}")
                puml(f"{puml_text}\n")
                self._on_spin('start')

                # Perform the scan based on mode
                if scan_all:
                    connected_devices = get_connected_devices(scan_all=True)
                else:
                    connected_devices = get_connected_devices(respect_device_filter=True)

                self._set_device_choice_items(connected_devices)
                d_list_string = '\n'.join(connected_devices)
                puml(f"note right\n{d_list_string}\nend note\n")

                if self.device_choice.Count == 0:
                    self.device_choice.SetSelection(-1)
                    print("⚠️ No Devices found.")
                    puml(f"note right:No Devices are found\n")
                    self.toast(_("Scan"), _("⚠️ No devices are found.."))
                    self._on_spin('stop')
                    # Refresh the devices menu to show updated connection status
                    wx.CallAfter(self._build_devices_menu)
                    return

                print(f"{self.device_choice.Count} Device(s) are found.")
                self._select_configured_device()
                self._on_spin('stop')

                if self.device_choice.StringSelection == '':
                    # Popup the devices dropdown
                    self.device_choice.Popup()
                    self.toast(_("Scan"), _("✅ Select your device from the list of %s found devices.") % self.device_choice.Count)

                # Refresh the devices menu to show updated connection status
                wx.CallAfter(self._build_devices_menu)
            else:
                print("Please set Android Platform Tools Path first.")

        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while scanning")
            traceback.print_exc()
        finally:
            self._on_spin('stop')
            endScan = time.time()
            print(f"Device scan elapsed time: {math.ceil(endScan - startScan)} seconds")

    # -----------------------------------------------
    #                  _on_scan
    # -----------------------------------------------
    def _on_scan(self, event):
        self._perform_scan(scan_all=False)

    # -----------------------------------------------
    #                  _on_select_platform_tools
    # -----------------------------------------------
    def _on_select_platform_tools(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated select platform tools")
            print("==============================================================================")
            self._on_spin('start')
            the_path = event.GetPath()
            if "'" in the_path:
                print(f"\n⚠️ {datetime.now():%Y-%m-%d %H:%M:%S} Warning: Path contains single quotes, which are not supported.")
                dlg = wx.MessageDialog(self, _("The selected path contains single quotes (').\n\nPlease rename the folder to remove the single quotes and try again."), _("Warning"), wx.OK | wx.ICON_WARNING)
                dlg.ShowModal()
                dlg.Destroy()
                return
            self.config.platform_tools_path = the_path.replace("'", "")
            check_platform_tools(self)
            if get_sdk_version():
                self.platform_tools_label.SetLabel(_("Android Platform Tools\nVersion %s") % get_sdk_version())
            else:
                self.platform_tools_label.SetLabel(_("Android Platform Tools"))
            self._sync_device_monitor_state()
            self.update_widget_states()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while selecting platform tools")
            traceback.print_exc()
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #            update_firmware_selection
    # -----------------------------------------------
    def update_firmware_selection(self, path):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated update firmware selection")
            print("==============================================================================")
            if not os.path.exists(path):
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: file {path} does not exist")
                return -1
            self.config.firmware_path = path.replace("'", "")
            checksum = select_firmware(self)
            if isinstance(checksum, str) and len(checksum) == 64:
                self.config.firmware_sha256 = checksum
            else:
                self.config.firmware_sha256 = None
            self.firmware_picker.SetToolTip(_("SHA-256: %s") % checksum)
            self.update_widget_states()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while selecting firmware")
            traceback.print_exc()

    # -----------------------------------------------
    #                  _on_select_firmware
    # -----------------------------------------------
    def _on_select_firmware(self, event):
        print("\n==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated firmware selection")
        print("==============================================================================")
        # path = event.GetPath()
        path = self.firmware_picker.GetPath()
        if not path:
            # User cancelled the selection
            return
        self._on_spin('start')
        self.update_firmware_selection(path)
        self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_process_firmware
    # -----------------------------------------------
    def _on_process_firmware(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Process firmware")
            print("==============================================================================")
            self._on_spin('start')
            if self.config.firmware_path:
                print("This could take some time, please wait ...")
                process_file(self, 'firmware')
            self.update_widget_states()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while processing firmware")
            traceback.print_exc()
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_process_rom
    # -----------------------------------------------
    def _on_process_rom(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Process ROM")
            print("==============================================================================")
            self._on_spin('start')
            if self.config.custom_rom_path:
                process_file(self, 'rom')
            self.update_widget_states()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while processing rom")
            traceback.print_exc()
        self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_image_choice
    # -----------------------------------------------
    def _on_image_choice(self, event):
        try:
            self._on_spin('start')
            choice = event.GetEventObject()
            set_image_mode(choice.GetString(choice.GetSelection()))
            self._update_custom_flash_options()
            self.update_widget_states()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while choosing an image")
            traceback.print_exc()
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_image_select
    # -----------------------------------------------
    def _on_image_select(self, event):
        try:
            self._on_spin('start')
            image_path = event.GetPath().replace("'", "")
            filename, extension = os.path.splitext(image_path)
            extension = extension.lower()
            if extension in ['.zip', '.img']:
                set_image_path(image_path)
                self._update_custom_flash_options()
                print(f"\nℹ️ {datetime.now():%Y-%m-%d %H:%M:%S} Custom image file {image_path} is selected.")
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: The selected file {image_path} is not img or zip file.")
                self.image_file_picker.SetPath('')
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while selecting an image")
            traceback.print_exc()
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_select_custom_rom
    # -----------------------------------------------
    def _on_select_custom_rom(self, event):
        try:
            self._on_spin('start')
            custom_rom_path = event.GetPath().replace("'", "")
            filename, extension = os.path.splitext(custom_rom_path)
            extension = extension.lower()
            puml(":Select ROM File;\n", True)
            if extension in ['.zip', '.tgz', '.tar']:
                self.config.custom_rom_path = custom_rom_path
                rom_file = ntpath.basename(custom_rom_path)
                set_custom_rom_id(os.path.splitext(rom_file)[0])
                rom_hash = sha256(self.config.custom_rom_path)

                if len(rom_hash) == 64:
                    self.config.rom_sha256 = rom_hash
                else:
                    self.config.rom_sha256 = None
                self.custom_rom.SetToolTip(_("SHA-256: %s") % rom_hash)
                print(f"Selected ROM {rom_file} SHA-256: {rom_hash}")
                puml(f"note right\n{rom_file}\nSHA-256: {rom_hash}\nend note\n")
                populate_boot_list(self)
                self.update_widget_states()
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: The selected file {custom_rom_path} is not a valid archive.")
                puml(":The selected ROM file is not valid;<<#red>>\n")
                self.custom_rom.SetPath('')
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while selecting rom")
            traceback.print_exc()
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_mode_changed
    # -----------------------------------------------
    def _on_mode_changed(self, event):
        self.mode_radio_button = event.GetEventObject()
        self.wipe = False
        self.wipe_checkBox.SetValue(False)
        if self.mode_radio_button.GetValue():
            self.config.flash_mode = self.mode_radio_button.mode
            print(f"Flash mode changed to: {self.config.flash_mode}")
            puml(f":Flash mode change;\n", True)
            puml(f"note right:{self.config.flash_mode}\n")
            self.update_widget_states()
        if self.config.flash_mode != 'customFlash':
            set_flash_button_state(self)
        self._update_custom_flash_options()

    # -----------------------------------------------
    #                  _on_flash_both_slots
    # -----------------------------------------------
    def _on_flash_both_slots(self, event):
        self.flash_both_slots_checkBox = event.GetEventObject()
        status = self.flash_both_slots_checkBox.GetValue()
        print(f"Flash Option: Flash Both Slots {status}")
        puml(":Flash Option change;\n", True)
        puml(f"note right:Flash Both Slots {status}\n")
        self.config.flash_both_slots = status
        if status:
            self.config.flash_to_inactive_slot = not status
            self.flash_to_inactive_slot_checkBox.SetValue(not status)

    # -----------------------------------------------
    #                  _on_flash_to_inactive_slot
    # -----------------------------------------------
    def _on_flash_to_inactive_slot(self, event):
        self.flash_to_inactive_slot_checkBox = event.GetEventObject()
        status = self.flash_to_inactive_slot_checkBox.GetValue()
        print(f"Flash Option: Flash to Inactive Slot {status}")
        puml(":Flash Option change;\n", True)
        puml(f"note right:Flash to Inactive Slot {status}\n")
        self.config.flash_to_inactive_slot = status
        if status:
            self.config.flash_both_slots = not status
            self.flash_both_slots_checkBox.SetValue(not status)

    # -----------------------------------------------
    #                  _on_disable_verity
    # -----------------------------------------------
    def _on_disable_verity(self, event):
        self._on_spin('start')
        self.disable_verity_checkBox = event.GetEventObject()
        status = self.disable_verity_checkBox.GetValue()
        print(f"Flash Option: Disable Verity {status}")
        puml(":Flash Option change;\n", True)
        puml(f"note right:Disable Verity {status}\n")
        self.config.disable_verity = status
        self.vbmeta_alert(show_alert=True)
        self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_disable_verification
    # -----------------------------------------------
    def _on_disable_verification(self, event):
        self._on_spin('start')
        self.disable_verification_checkBox = event.GetEventObject()
        status = self.disable_verification_checkBox.GetValue()
        print(f"Flash Option: Disable Verification {status}")
        puml(":Flash Option change;\n", True)
        puml(f"note right:Disable Verification {status}\n")
        self.config.disable_verification = status
        self.vbmeta_alert(show_alert=True)
        self._on_spin('stop')

    # -----------------------------------------------
    #                  vbmeta_alert
    # -----------------------------------------------
    def vbmeta_alert(self, show_alert=False):
        device = get_phone()
        if device:
            if self.init_complete:
                device.get_vbmeta_details()
            alert = self.get_vbmeta(device)
            if show_alert and "WARNING!" in alert:
                try:
                    dlg = MessageBoxEx(
                        parent=None,
                        title=_("vbmeta issue."),
                        message=_("Warning!\n%s") % alert,
                        button_texts=[_("OK")],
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
                        geometry_key="msg_vbmeta_issue",
                    )
                    puml(f"note right\nDialog\n====\nWarning!\n{alert}\nend note\n")
                    result = dlg.ShowModal()
                    dlg.Destroy()
                except Exception as e:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error.")
                    traceback.print_exc()
            print(alert)
        else:
            self.clear_device_selection()

    # -----------------------------------------------
    #                  switch_slot_alert
    # -----------------------------------------------
    def switch_slot_alert(self, metadata=None):
        try:
            ar_mismatches = []
            if metadata:
                ar_mismatches = [
                    name for name in ('sec_ar', 'nonsec_ar')
                    if (metadata.slot_comparison.get(name) or '').startswith('Different')
                ]
            if ar_mismatches:
                mismatch_text = ', '.join(ar_mismatches)
                message = _(
                    "MAJOR WARNING: %(indexes)s differ between the current slots.\n\n"
                    "Switching slots may cause serious boot or anti-rollback problems and could permanently brick the device.\n\n"
                    "Continue regardless?"
                ) % {'indexes': mismatch_text}
                title = _('MAJOR WARNING: Slot anti-rollback mismatch')
                style = wx.YES_NO | wx.NO_DEFAULT | wx.ICON_ERROR
                print(f"\n🚨 MAJOR WARNING: Slot {mismatch_text} values differ. Switching slots may cause serious problems or permanently brick the device.")
                puml(f":MAJOR WARNING: Slot {mismatch_text} mismatch may brick device;<<#red>>\n")
            else:
                message = _("Before switching slots, please make sure your device is not subject to ARB concerns.\nAre you sure want to continue?")
                title = _('Switch Slot potential concern')
                style = wx.YES_NO | wx.NO_DEFAULT | wx.ICON_EXCLAMATION
            dlg = wx.MessageDialog(None, message, title, style)
            result = dlg.ShowModal()
            dlg.Destroy()
            if result != wx.ID_YES:
                print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User canceled Switch Slot operation")
                return False
            print("User pressed ok to continue with Switch Slot operation")
            return True
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error.")
            traceback.print_exc()

    # -----------------------------------------------
    #                  _on_fastboot_force
    # -----------------------------------------------
    def _on_fastboot_force(self, event):
        self.fastboot_force_checkBox = event.GetEventObject()
        status = self.fastboot_force_checkBox.GetValue()
        print(f"Flash Option: Force {status}")
        puml(":Flash Option change;\n", True)
        puml(f"note right:Force {status}\n")
        self.config.fastboot_force = status

    # -----------------------------------------------
    #                  _on_fastboot_verbose
    # -----------------------------------------------
    def _on_fastboot_verbose(self, event):
        self.fastboot_verbose_checkBox = event.GetEventObject()
        status = self.fastboot_verbose_checkBox.GetValue()
        print(f"Flash Option: Verbose {status}")
        puml(":Flash Option change;\n", True)
        puml(f"note right:Verbose {status}\n")
        self.config.fastboot_verbose = status

    # -----------------------------------------------
    #                  _on_temporary_root
    # -----------------------------------------------
    def _on_temporary_root(self, event):
        self._on_temporary_root_checkBox = event.GetEventObject()
        status = self._on_temporary_root_checkBox.GetValue()
        print(f"Flash Option: Temporary Root {status}")
        puml(":Flash Option change;\n", True)
        puml(f"note right:Temporary Root {status}\n")
        self.config.temporary_root = status

    # -----------------------------------------------
    #                  _on_no_reboot
    # -----------------------------------------------
    def _on_no_reboot(self, event):
        self._on_no_reboot_checkBox = event.GetEventObject()
        status = self._on_no_reboot_checkBox.GetValue()
        print(f"Flash Option: No Reboot {status}")
        puml(":Flash Option change;\n", True)
        puml(f"note right:No Reboot {status}\n")
        self.config.no_reboot = status

    # -----------------------------------------------
    #                  _on_wipe
    # -----------------------------------------------
    def _on_wipe(self, event):
        self._on_wipe_checkBox = event.GetEventObject()
        status = self._on_wipe_checkBox.GetValue()
        print(f"Flash Option: Wipe {status}")
        puml(":Flash Option change;\n", True)
        puml(f"note right:Wipe {status}\n")
        self.wipe = status
        self._update_flash_button_appearance()

    # -----------------------------------------------
    #                  _on_verbose
    # -----------------------------------------------
    def _on_verbose(self, event):
        self.verbose_checkBox = event.GetEventObject()
        status = self.verbose_checkBox.GetValue()
        print(f"Console Verbose: {status}")
        puml(":Console Verbose;\n", True)
        puml(f"note right:{status}\n")
        self.config.verbose = status
        set_verbose(status)

    # -----------------------------------------------
    #                  _on_reboot_recovery
    # -----------------------------------------------
    def _on_reboot_recovery(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Reboot Recovery")
            print("==============================================================================")
            if self.config.device:
                self._on_spin('start')
                device = get_phone(True)
                if device:
                    res = device.reboot_recovery()
                    if res != 0:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to recovery")
                    # Note, if the device ends up in interactive recovery, the user can still reboot to recovery to get the upside down android screen
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to recovery")
            traceback.print_exc()
        finally:
            self.refresh_device()
            self._on_spin('stop')

    # -----------------------------------------------
    #         _on_reboot_recovery_interactive
    # -----------------------------------------------
    def _on_reboot_recovery_interactive(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Reboot Interactive Recovery")
            print("==============================================================================")
            if self.config.device:
                self._on_spin('start')
                device = get_phone(True)
                if device:
                    res = device.reboot_recovery_interactive()
                    if res != 0:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to interactive recovery")
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to interactive recovery")
            traceback.print_exc()
        finally:
            self.refresh_device()
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_reboot_download
    # -----------------------------------------------
    def _on_reboot_download(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Reboot Download")
            print("==============================================================================")
            if self.config.device:
                self._on_spin('start')
                device = get_phone(True)
                if device:
                    res = device.reboot_download()
                    if res == -1:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to download")
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to download")
            traceback.print_exc()
        finally:
            self.refresh_device()
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_reboot_sideload
    # -----------------------------------------------
    def _on_reboot_sideload(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Reboot Sideload")
            print("==============================================================================")
            if self.config.device:
                self._on_spin('start')
                device = get_phone(True)
                if device:
                    res = device.reboot_sideload()
                    if res == -1:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to sideload")
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to sideload")
            traceback.print_exc()
        finally:
            self.refresh_device()
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_reboot_safemode
    # -----------------------------------------------
    def _on_reboot_safemode(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Reboot Safe Mode")
            print("==============================================================================")
            if self.config.device:
                self._on_spin('start')
                device = get_phone(True)
                if device:
                    res = device.reboot_safemode()
                    if res == -1:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to safe mode")
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to safe mode")
            traceback.print_exc()
        finally:
            self.refresh_device()
            self._on_spin('stop')

    # -----------------------------------------------
    #                  select_file_and_push
    # -----------------------------------------------
    def select_file_and_push(self, destination):
        try:
            with wx.FileDialog(self, _("Select files to push"), '', '', wildcard="All files (*.*)|*.*", style=wx.FD_OPEN | wx.FD_MULTIPLE) as fileDialog:
                if fileDialog.ShowModal() == wx.ID_CANCEL:
                    print("User cancelled file push.")
                    return
                selected_files = fileDialog.GetPaths()

            self._on_spin('start')
            device = get_phone(True)
            got_errors = False
            errored_files = []
            if device:
                for selected_file in selected_files:
                    filename = ntpath.basename(selected_file)
                    # push the file
                    res = device.push_file(selected_file, f"{destination}/{filename}", False)
                    if res != 0:
                        print(f"Return Code: {res.returncode}")
                        print(f"Stdout: {res.stdout}")
                        print(f"Stderr: {res.stderr}")
                        print(f"Aborting push for file: {selected_file}\n")
                        self.SetCursor(wx.Cursor(wx.CURSOR_ARROW))
                        got_errors = True
                        errored_files.append(selected_file)
                        continue
                if got_errors:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while pushing the following files.")
                    print(f"Error pushing files: {errored_files}")
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in function select_file_and_push")
            traceback.print_exc()
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_push_to_tmp
    # -----------------------------------------------
    def _on_push_to_tmp(self, event):
        print("\n==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Push to /data/local/tmp/")
        print("==============================================================================")
        self.select_file_and_push('/data/local/tmp/')

    # -----------------------------------------------
    #                  _on_push_to_download
    # -----------------------------------------------
    def _on_push_to_download(self, event):
        print("\n==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Push to Download")
        print("==============================================================================")
        device = get_phone()
        if device and not ensure_device_unlocked(device, parent=self, action_name=f"{_('Push file(s) to')} /sdcard/Download"):
            return
        self.select_file_and_push('/sdcard/Download')

    # -----------------------------------------------
    #                  _on_reboot_system
    # -----------------------------------------------
    def _on_reboot_system(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Reboot System")
            print("==============================================================================")
            if self.config.device:
                self._on_spin('start')
                device = get_phone(True)
                if device:
                    res = device.reboot_system()
                    if res == -1:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to system")
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to system")
            traceback.print_exc()
        finally:
            self.refresh_device()
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_reboot_bootloader
    # -----------------------------------------------
    def _on_reboot_bootloader(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Reboot Bootloader")
            print("==============================================================================")
            if self.config.device:
                self._on_spin('start')
                device = get_phone(True)
                if device:
                    res = device.reboot_bootloader(fastboot_included = True)
                    if res == -1:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to bootloader")
                        self.clear_device_selection()
                        bootloader_issue_message()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to bootloader")
            self.clear_device_selection()
            traceback.print_exc()
        finally:
            self.refresh_device()
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_reboot_fastbootd
    # -----------------------------------------------
    def _on_reboot_fastbootd(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Reboot Fastbootd")
            print("==============================================================================")
            if self.config.device:
                self._on_spin('start')
                device = get_phone(True)
                if device:
                    res = device.reboot_fastboot()
                    if res == -1:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to fastbootd")
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to fatsbootd")
            traceback.print_exc()
        finally:
            self.refresh_device()
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_lock_bootloader
    # -----------------------------------------------
    def _on_lock_bootloader(self, event):
        print("\n==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Lock Bootloader")
        print("==============================================================================")
        if not self.config.device:
            return
        title = _("Lock Bootloader")
        message = _("         WARNING!!! WARNING!!! WARNING!!!\n\n")
        message += _("NEVER, EVER LOCK THE BOOTLOADER WITHOUT REVERTING\n")
        message += _("TO STOCK FIRMWARE OR YOUR PHONE WILL BE BRICKED!!!\n\n")
        message += _("       THIS WILL WIPE YOUR DEVICE DATA!!!\n\n")
        message += _("Do you want to continue to Lock the device bootloader?\n")
        message += _("       Press OK to continue or CANCEL to abort.\n")
        print(f"{datetime.now():%Y-%m-%d %H:%M:%S} {title}")
        print(f"\n*** Dialog ***\n{message}\n______________\n")
        set_message_box_title(title)
        set_message_box_message(message)
        try:
            dlg = MessageBoxEx(
                parent=self,
                title=title,
                message=message,
                button_texts=[_('OK'), _('CANCEL')],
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
                geometry_key="msg_lock_bootloader_warning",
            )
        except Exception:
            traceback.print_exc()
            return
        result = dlg.ShowModal()

        if result == 1:
            print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Ok.")
        else:
            print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Cancel.")
            print("Aborting ...\n")
            dlg.Destroy()
            return
        dlg.Destroy()

        title = _("Lock Bootloader")
        message = _("WARNING!!! THIS WILL ERASE ALL USER DATA FROM THE DEVICE\n\n")
        message += _("Make sure you first read either of the guides linked in the help menu.\n")
        message += _("Failing to follow the proper steps could potentially brick your phone.\n")
        message += _("\nNote: Pressing OK button will invoke a script that will utilize\n")
        message += _("fastboot commands, if your PC fastboot drivers are not properly setup,\n")
        message += _("fastboot will wait forever, and PixelFlasher will appear hung.\n")
        message += _("In such cases, killing the fastboot process will resume to normalcy.\n\n")
        message += _("      Do you want to continue to Lock the device bootloader?\n")
        message += _("              Press OK to continue or CANCEL to abort.\n")
        print(f"{datetime.now():%Y-%m-%d %H:%M:%S} {title}")
        print(f"\n*** Dialog ***\n{message}\n______________\n")
        set_message_box_title(title)
        set_message_box_message(message)
        dlg = MessageBoxEx(
            parent=self,
            title=title,
            message=message,
            button_texts=[_('OK'), _('CANCEL')],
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
            geometry_key="msg_lock_bootloader_confirm",
        )
        result = dlg.ShowModal()

        if result == 1:
            print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Ok.")
        else:
            print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Cancel.")
            print("Aborting ...\n")
            dlg.Destroy()
            return
        dlg.Destroy()

        try:
            self._on_spin('start')
            device = get_phone(True)
            if device:
                res = device.lock_bootloader()
                if res == -1:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while locking bootloader")
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Device not found.")
            if not self.config.no_reboot:
                print("echo rebooting to system ...\n")
                if device:
                    res = device.reboot_system()
                    if res == -1:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to system")
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Device not found.")
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while locking bootloader")
            traceback.print_exc()
        finally:
            self.refresh_device()
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_unlock_bootloader
    # -----------------------------------------------
    def _on_unlock_bootloader(self, event):
        print("\n==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Unlock Bootloader")
        print("==============================================================================")
        if not self.config.device:
            return
        title = _("Unlock Bootloader")
        message = _("WARNING!!! THIS WILL ERASE ALL USER DATA FROM THE DEVICE\n\n")
        message += _("Make sure you first read either of the guides linked in the help menu.\n")
        message += _("Failing to follow the proper steps could potentially brick your phone.\n")
        message += _("\nNote: Pressing OK button will invoke a script that will utilize\n")
        message += _("fastboot commands, if your PC fastboot drivers are not properly setup,\n")
        message += _("fastboot will wait forever, and PixelFlasher will appear hung.\n")
        message += _("In such cases, killing the fastboot process will resume to normalcy.\n\n")
        message += _("      Do you want to continue to Unlock the device bootloader?\n")
        message += _("              Press OK to continue or CANCEL to abort.\n")
        print(f"{datetime.now():%Y-%m-%d %H:%M:%S} {title}")
        print(f"\n*** Dialog ***\n{message}\n______________\n")
        set_message_box_title(title)
        set_message_box_message(message)
        dlg = MessageBoxEx(
            parent=self,
            title=title,
            message=message,
            button_texts=[_('OK'), _('CANCEL')],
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
            geometry_key="msg_unlock_bootloader",
        )
        result = dlg.ShowModal()

        if result == 1:
            print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Ok.")
        else:
            print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Cancel.")
            print("Aborting ...\n")
            dlg.Destroy()
            return
        dlg.Destroy()

        try:
            self._on_spin('start')
            device = get_phone(True)
            if device:
                res = device.unlock_bootloader()
                if res == -1:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while unlocking bootloader")
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Device not found.")
            if not self.config.no_reboot:
                print("echo rebooting to system ...\n")
                if device:
                    res = device.reboot_system()
                    if res == -1:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to system")
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Device not found.")
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while unlocking bootloader")
            traceback.print_exc()
        finally:
            self.refresh_device()
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_sos
    # -----------------------------------------------
    def _on_sos(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated SOS")
            print("==============================================================================")
            if not self.config.device:
                return
            title = _("Disable Magisk Modules")
            message = _("WARNING!!! This is an experimental feature to attempt disabling magisk modules.\n\n")
            message += _("You would only need to do this if your device is bootlooping due to\n")
            message += _("incompatible magisk modules, this is not guaranteed to work in all cases (YMMV).\n")
            message += _("\nNote: Pressing OK button will invoke a script that will wait forever to detect the device.\n")
            message += _("If your device is not detected PixelFlasher will appear hung.\n")
            message += _("In such cases, killing the adb process will resume to normalcy.\n\n")
            message += _("                        Press OK to continue or CANCEL to abort.\n")
            print(f"{datetime.now():%Y-%m-%d %H:%M:%S} {title}")
            print(f"\n*** Dialog ***\n{message}\n______________\n")
            set_message_box_title(title)
            set_message_box_message(message)
            dlg = MessageBoxEx(
                parent=self,
                title=title,
                message=message,
                button_texts=[_('OK'), _('CANCEL')],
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
                geometry_key="msg_disable_magisk_modules",
            )
            result = dlg.ShowModal()

            if result == 1:
                print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Ok.")
            else:
                print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Cancel.")
                print("Aborting ...\n")
                dlg.Destroy()
                return
            dlg.Destroy()

            self._on_spin('start')
            device = get_phone()
            if device:
                device.disable_magisk_modules()
            time.sleep(5)
            self._set_device_choice_items(get_connected_devices())
            self._select_configured_device()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error in SOS function")
            traceback.print_exc()
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_adb_shell
    # -----------------------------------------------
    def _on_adb_shell(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated ADB Shell")
            print("==============================================================================")
            if self.config.device:
                self._on_spin('start')
                device = get_phone(True)
                if device:
                    device.open_shell()
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Device not found.")
                    self.clear_device_selection()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while getting adb shell")
            traceback.print_exc()
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_scrcpy
    # -----------------------------------------------
    def _on_scrcpy(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Scrcpy")
            print("==============================================================================")
            if self.config.device:
                self._on_spin('start')
                device = get_phone(True)
                if device:
                    device.scrcpy()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while launching scrcpy")
            traceback.print_exc()
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_magisk
    # -----------------------------------------------
    def _on_magisk(self, event):
        print("\n==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Magisk Manager")
        print("==============================================================================")
        device = get_phone()
        if device and not ensure_device_unlocked(device, parent=self, action_name=_("Magisk")):
            return
        self._on_spin('start')
        dlg = None
        try:
            try:
                dlg = MagiskModules(parent=self, config=self.config)
            except Exception:
                traceback.print_exc()
                return
            if dlg is None or dlg.device is None:
                self.clear_device_selection()
                return
            self._on_spin('stop')
            try:
                result = dlg.ShowModal()
                if result != wx.ID_OK:
                    print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Cancel.")
                    print("Aborting Magisk Modules Management ...\n")
            except Exception:
                traceback.print_exc()
        finally:
            if dlg is not None:
                dlg.Destroy()
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_pif_manager
    # -----------------------------------------------
    def _on_pif_manager(self, event):
        print("\n==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated PIF Manager")
        print("==============================================================================")
        device = get_phone()
        if device and device.true_mode == 'adb' and not ensure_device_unlocked(device, parent=self, action_name=_("Pif Manager")):
            return
        # load xiaomi if not already loaded
        if not get_xiaomi() and os.path.exists(get_xiaomi_file_path()):
            with open(get_xiaomi_file_path(), "r", encoding='ISO-8859-1', errors="replace") as f:
                set_xiaomi(json.load(f))
        # load favorite_pifs if not already loaded
        if not get_favorite_pifs() and os.path.exists(get_favorite_pifs_file_path()):
            with open(get_favorite_pifs_file_path(), "r", encoding='ISO-8859-1', errors="replace") as f:
                set_favorite_pifs(json.load(f))
        self._on_spin('start')
        print("Launching Pif Manager ...\n")

        try:
            dlg = PifManager(parent=self, config=self.config)
        except Exception:
            traceback.print_exc()
            self._on_spin('stop')
            return
        self._on_spin('stop')
        result = dlg.Show()

    # -----------------------------------------------
    #                  _on_rooting_app
    # -----------------------------------------------
    def _on_rooting_app(self, event):
        print("\n==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Rooting App")
        print("==============================================================================")
        device = get_phone()
        if device and device.true_mode == 'adb' and not ensure_device_unlocked(device, parent=self, action_name=_("Rooting App")):
            return
        self._on_spin('start')
        dlg = None
        try:
            try:
                dlg = MagiskDownloads(self)
            except Exception:
                traceback.print_exc()
                return
            if dlg is None:
                return
            self._on_spin('stop')
            try:
                result = dlg.ShowModal()
                if result != wx.ID_OK:
                    print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Cancel.")
                    print("Closing Magisk Downloads ...\n")
            except Exception:
                traceback.print_exc()
        finally:
            if dlg is not None:
                dlg.Destroy()
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_backup_manager
    # -----------------------------------------------
    def _on_backup_manager(self, event):
        print("\n==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Backup Manager")
        print("==============================================================================")
        device = get_phone()
        if device and not ensure_device_unlocked(device, parent=self, action_name=_("Magisk Backup Manager")):
            return
        # device = get_phone(True)
        # device.get_magisk_backups()
        self._on_spin('start')
        dlg = None
        try:
            try:
                dlg = BackupManager(self)
            except Exception:
                traceback.print_exc()
                return
            if dlg is None or dlg.device is None:
                self.clear_device_selection()
                return
            self._on_spin('stop')
            try:
                result = dlg.ShowModal()
                if result != wx.ID_OK:
                    print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Cancel.")
                    print("Closing Backup Manager ...\n")
            except Exception:
                traceback.print_exc()
        finally:
            if dlg is not None:
                dlg.Destroy()
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_data_adb_backup
    # -----------------------------------------------
    def _on_data_adb_backup(self, event):
        print("\n==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Data ADB Backup")
        print("==============================================================================")
        try:
            device = get_phone(True)
            if device:
                if not ensure_device_unlocked(device, parent=self, action_name=_("Backup /data/adb")):
                    return
                timestr = time.strftime('%Y-%m-%d_%H-%M-%S')
                with wx.FileDialog(self, _("Save /data/adb backup file"), '', f"{device.hardware}_data_adb_{timestr}.tgz", wildcard="Data adb backup (*.tgz)|*.tgz",
                                style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as fileDialog:
                    if fileDialog.ShowModal() == wx.ID_CANCEL:
                        return     # the user changed their mind
                    pathname = fileDialog.GetPath()
                self._on_spin('start')
                device.data_adb_backup(pathname)
            else:
                self.clear_device_selection()
        except Exception:
            traceback.print_exc()
            return
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_data_adb_restore
    # -----------------------------------------------
    def _on_data_adb_restore(self, event):
        print("\n==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Data ADB restore")
        print("==============================================================================")
        try:
            device = get_phone(True)
            if device:
                if not ensure_device_unlocked(device, parent=self, action_name=_("Restore /data/adb")):
                    return
                with wx.FileDialog(self, _("Select /data/adb backup file"), '', '', wildcard="All files (*.tgz)|*.tgz", style=wx.FD_OPEN) as fileDialog:
                    if fileDialog.ShowModal() == wx.ID_CANCEL:
                        print("User cancelled file push.")
                        return
                    selected_file = fileDialog.GetPath()
                self._on_spin('start')
                device.data_adb_restore(selected_file)
            else:
                self.clear_device_selection()
        except Exception:
            traceback.print_exc()
            self._on_spin('stop')
            return
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_data_adb_clear
    # -----------------------------------------------
    def _on_data_adb_clear(self, event):
        print("\n==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Data ADB Clear")
        print("==============================================================================")
        dlg = None
        try:
            device = get_phone(True)
            if device:
                if not ensure_device_unlocked(device, parent=self, action_name=_("Clear /data/adb/*")):
                    return
                title = _("Clear /data/adb/ contents")
                message = _("WARNING!!! This will the clear contents of /data/adb\n\n")
                message += _("Do you want to continue to clear /data/adb/ contents?\n")
                message += _("      Press OK to continue or CANCEL to abort.\n")
                print(f"{datetime.now():%Y-%m-%d %H:%M:%S} {title}")
                print(f"\n*** Dialog ***\n{message}\n______________\n")
                set_message_box_title(title)
                set_message_box_message(message)
                dlg = MessageBoxEx(
                    parent=self,
                    title=title,
                    message=message,
                    button_texts=[_('OK'), _('CANCEL')],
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
                    geometry_key="msg_clear_data_adb",
                )
                result = dlg.ShowModal()
                if result == 1:
                    print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Ok.")
                    self._on_spin('start')
                    device.data_adb_clear()
                else:
                    print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Cancel.")
                    print("Aborting ...\n")
            else:
                self.clear_device_selection()
        except Exception:
            traceback.print_exc()
            self._on_spin('stop')
        finally:
            if dlg is not None:
                dlg.Destroy()
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_start_shizuku
    # -----------------------------------------------
    def _on_start_shizuku(self, event):
        print("\n==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Start Shizuku")
        print("==============================================================================")
        try:
            device = get_phone(True)
            if device:
                if not ensure_device_unlocked(device, parent=self, action_name=_("Start Shizuku")):
                    return
                _script_path = "/storage/emulated/0/Android/data/moe.shizuku.privileged.api/start.sh"
                _script_exists, unused = device.check_file(_script_path)
                if _script_exists == 1:
                    res = device.exec_cmd(f'sh {_script_path}')
                    if res:
                        print(res)
                else:
                    _pkg_path = device.exec_cmd("pm path moe.shizuku.privileged.api")
                    _pkg = _pkg_path.removeprefix("package:").removesuffix("/base.apk\n") + "/lib/arm64/libshizuku.so"
                    res = device.exec_cmd(_pkg)
                    if res:
                        print(res)
            else:
                self.clear_device_selection()
        except Exception:
            traceback.print_exc()
            return

    # -----------------------------------------------
    #                  _on_partition_manager
    # -----------------------------------------------
    def _on_partition_manager(self, event):
        print("\n==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Partition Manager")
        print("==============================================================================")
        self._on_spin('start')
        dlg = None
        try:
            try:
                dlg = PartitionManager(self)
            except Exception:
                traceback.print_exc()
                return
            if dlg is None or dlg.device is None:
                self.clear_device_selection()
                return
            self._on_spin('stop')
            try:
                result = dlg.ShowModal()
                if result != wx.ID_OK:
                    print("Closing Partition Manager ...\n")
            except Exception:
                traceback.print_exc()
        finally:
            if dlg is not None:
                dlg.Destroy()
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_logcat
    # -----------------------------------------------
    def _on_logcat(self, event):
        print("\n==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Logcat")
        print("==============================================================================")
        self._on_spin('start')
        dlg = None
        try:
            try:
                dlg = LogcatDialog(self)
            except Exception:
                traceback.print_exc()
                return
            if dlg is None:
                return
            # dlg.CentreOnParent(wx.BOTH)
            self._on_spin('stop')
            try:
                result = dlg.ShowModal()
                print("Closing Logcat ...\n")
            except Exception:
                traceback.print_exc()
        finally:
            if dlg is not None:
                dlg.Destroy()
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_update_engine_logcat
    # -----------------------------------------------
    def _on_update_engine_logcat(self, event):
        print("\n==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Logcat for Update Engine")
        print("==============================================================================")
        self._on_spin('start')
        dlg = None
        try:
            try:
                device = get_phone(True)
                if device:
                    device.open_update_engine_logcat()
            except Exception:
                traceback.print_exc()
                return
        finally:
            if dlg is not None:
                dlg.Destroy()
            self._on_spin('stop')

    # -----------------------------------------------
    #          _on_get_bootloader_versions
    # -----------------------------------------------
    def _on_get_bootloader_versions(self, event):
        print("\n==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Get Bootloader Versions")
        print("==============================================================================")
        self._on_spin('start')
        dlg = None
        try:
            try:
                get_bootloader_versions()
            except Exception:
                traceback.print_exc()
                return
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_switch_slot
    # -----------------------------------------------
    def _on_switch_slot(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Switch Slot")
            print("==============================================================================")
            if not self.config.device:
                return
            device = get_phone(True)
            if not device:
                return
            self._on_spin('start')
            if device.active_slot not in ['a', 'b']:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Unknown slot, is your device dual slot?")
                return
            print(f"User clicked on Switch Slot: Current Slot: [{device.active_slot}]")
            metadata = device.get_bootloader_metadata()
            to_continue = self.switch_slot_alert(metadata)
            if not to_continue:
                print("Aborting ...\n")
                return
            self.vbmeta_alert(show_alert=True)
            if device:
                res = device.switch_slot()
                if res == -1:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while switching slot")
            if not self.config.no_reboot and device:
                res = device.reboot_system()
                if res == -1:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while rebooting to system")
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while switching slot")
            traceback.print_exc()
        finally:
            self.refresh_device()
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _open_sdk_link
    # -----------------------------------------------
    def _open_sdk_link(self, event):
        try:
            self._on_spin('start')
            print("Launching browser for SDK download URL: https://developer.android.com/studio/releases/platform-tools.html")
            webbrowser.open_new('https://developer.android.com/studio/releases/platform-tools.html')
            puml(f":Open SDK Link;\nnote right\n=== Android Platform Tools\n[[https://developer.android.com/studio/releases/platform-tools.html]]\nend note\n", True)
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while opening skd link")
            traceback.print_exc()
        self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_wifi_manager
    # -----------------------------------------------
    def _on_wifi_manager(self, event):
        print("\n==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Wifi Manager")
        print("==============================================================================")
        self._on_spin('start')
        try:
            print("Opening Wireless Manager ...\n")
            dlg = Wireless(self)
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while loading wifi screen.")
            traceback.print_exc()
            self._on_spin('stop')
            return
        self._on_spin('stop')
        result = dlg.ShowModal()
        if result != wx.ID_OK:
            print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Cancel.")
            print("Closing Wireless Manager ...\n")
            dlg.Destroy()
            return
        dlg.Destroy()

    # -----------------------------------------------
    #                  _on_adb_kill_server
    # -----------------------------------------------
    def _on_adb_kill_server(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated ADB Kill")
            print("==============================================================================")
            dlg = wx.MessageDialog(None, _("This will invoke the command adb kill-server.\nAre you sure want to continue?"), _('ADB Kill Server'),wx.YES_NO | wx.ICON_EXCLAMATION)
            result = dlg.ShowModal()
            if result != wx.ID_YES:
                print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User canceled Killing ADB server.")
                return
            print("User pressed ok kill ADB server")
            puml(":Kill ADB Server;\n", True)
            self._on_spin('start')
            adb_kill_server(self)
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while killing adb server")
            traceback.print_exc()
        self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_custom_rom
    # -----------------------------------------------
    def _on_custom_rom(self, event):
        self.custom_rom_checkbox = event.GetEventObject()
        status = self.custom_rom_checkbox.GetValue()
        self.config.custom_rom = status
        if status:
            print(f"{datetime.now():%Y-%m-%d %H:%M:%S} Enabled Custom ROM")
            puml(":Custom ROM: ON;\n", True)
        else:
            print(f"{datetime.now():%Y-%m-%d %H:%M:%S} Disabled Custom ROM")
            puml(":Custom ROM: OFF;\n", True)
        populate_boot_list(self)
        self.update_widget_states()

    # -----------------------------------------------
    #                  _on_decode_binary_xml
    # -----------------------------------------------
    def _on_decode_binary_xml(self, event):
        try:
            with wx.FileDialog(self, _("Select binary xml file to decode"), '', '', wildcard="All files (*.xml;*.axml)|*.xml;*.axml", style=wx.FD_OPEN) as fileDialog:
                if fileDialog.ShowModal() == wx.ID_CANCEL:
                    print("User cancelled binary xml file decoding.")
                    return
                selected_file = fileDialog.GetPath()

				# Decode xml
                if path.exists(selected_file):
                    xml_content = axml2xml(selected_file)
                    print(f"Decoded XML content:\n{xml_content}")
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: binary xml file not found")

        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while decoding binary xml")
            traceback.print_exc()

    # -----------------------------------------------
    #                  _on_check_keybox
    # -----------------------------------------------
    def _on_check_keybox(self, event, selected_files=None):
        total_keyboxes = None
        result_categories = {}
        longest_desc = 0
        try:
            # Select keybox files
            total_keyboxes = None

            if selected_files is None and wx.GetKeyState(wx.WXK_CONTROL) and wx.GetKeyState(wx.WXK_SHIFT):
                kb_stats_ui(self)
                return

            if selected_files is None and wx.GetKeyState(wx.WXK_CONTROL) and wx.GetKeyState(wx.WXK_ALT):
                target_path = ''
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

                kb_add_missing_files(target_path=target_path, check_validity=True, dry_run=False, verbose=True)
                return

            if selected_files is None and wx.GetKeyState(wx.WXK_CONTROL):
                update_kb_index_with_crl()
                return

            if selected_files is None and wx.GetKeyState(wx.WXK_SHIFT):
                # Directory selection mode - get all xml files recursively
                with wx.DirDialog(self, _("Select directory containing keybox files")) as dirDialog:
                    if dirDialog.ShowModal() == wx.ID_CANCEL:
                        print("User cancelled keybox directory selection.")
                        return
                    selected_directory = dirDialog.GetPath()

                # Find all .xml files recursively in the selected directory
                selected_files = []
                for root, dirs, files in os.walk(selected_directory):
                    for file in files:
                        if file.lower().endswith('.xml'):
                            selected_files.append(os.path.join(root, file))

                if not selected_files:
                    print("No XML files found in the selected directory.")
                    return

                print(f"Found {len(selected_files)} XML files in directory: {selected_directory}")
            elif selected_files is None:
                # Multi-File selection mode (default)
                with wx.FileDialog(self, _("Select keybox to test"), '', '', wildcard="All files (*.xml)|*.xml", style=wx.FD_OPEN | wx.FD_MULTIPLE) as fileDialog:
                    if fileDialog.ShowModal() == wx.ID_CANCEL:
                        print("User cancelled keybox.xml check.")
                        return
                    selected_files = fileDialog.GetPaths()

            # Define all possible result categories
            result_categories = {
                'valid': {'count': 0, 'files': [], 'description': 'Not Revoked keyboxes'},
                'revoked': {'count': 0, 'files': [], 'description': 'Revoked keyboxes'},
                'aosp': {'count': 0, 'files': [], 'description': 'Self signed / AOSP keyboxes'},
                'invalid': {'count': 0, 'files': [], 'description': 'Invalid keyboxes'},
                'long_chain': {'count': 0, 'files': [], 'description': 'Long chain keyboxes'},
                'shadow_banned': {'count': 0, 'files': [], 'description': 'Shadow banned keyboxes'},
                'invalid_structure': {'count': 0, 'files': [], 'description': 'keyboxes with invalid structure'},
                'missing_private_key': {'count': 0, 'files': [], 'description': 'Keyboxes with missing private keys'},
                'missing_chain': {'count': 0, 'files': [], 'description': 'Keyboxes with missing certificate chains'},
                'invalid_chain': {'count': 0, 'files': [], 'description': 'Keyboxes with invalid certificate chains'},
                'invalid_private_key': {'count': 0, 'files': [], 'description': 'Keyboxes with invalid private keys'},
                'key_mismatch': {'count': 0, 'files': [], 'description': 'Keyboxes with Private / Public Key mismatches'},
                'missing_algorithms': {'count': 0, 'files': [], 'description': 'Keyboxes with missing algorithms'}
            }

            # Find the length of the longest description for formatting
            longest_desc = max(len(data['description']) for data in result_categories.values())

            total_keyboxes = len(selected_files)

            self._on_spin('start')
            wx.Yield()

            # Process each keybox file
            for selected_file in selected_files:
                wx.Yield()
                res = check_kb(selected_file)

                # Update counts and lists for each result type
                for result_type in res:
                    if result_type in result_categories:
                        result_categories[result_type]['count'] += 1
                        result_categories[result_type]['files'].append(selected_file)

                # Keybox analysis output
                if self.config.kb_index and total_keyboxes < 10:
                    res = analyze_kb_file(filepath=selected_file)

        except Exception as e:
            print(f"Error: {e}")
            traceback.print_exc()
        finally:
            self._on_spin('stop')

            if total_keyboxes is not None and total_keyboxes > 1:
                print("========================================================================")
                print(f"Total keyboxes checked: {total_keyboxes}")

                # Print summary for types with counts > 0
                for result_type, data in result_categories.items():
                    if data['count'] > 0:
                        spaces = ' ' * (longest_desc - len(data['description']) + 1)
                        print(f"{data['description']}:{spaces}{data['count']} / {total_keyboxes}")

                # Print detailed lists for each category with results
                for result_type, data in result_categories.items():
                    if data['count'] > 0:
                        print(f"\nList of {data['description'].lower()}:")
                        for keybox in data['files']:
                            print(f"    {keybox}")

                print("\n")

    # -----------------------------------------------
    #                  _on_check_device_keybox
    # -----------------------------------------------
    def _on_check_device_keybox(self, event):
        try:
            device = get_phone()
            if not device or not device.rooted or device.true_mode != 'adb':
                print("Cannot check device keybox: a rooted device in ADB mode is required.")
                return
            if not ensure_device_unlocked(device, parent=self, action_name=_("Check Device Keybox")):
                return

            targets = device.get_active_keybox_targets(refresh=True, fallback_to_existing=True)
            if not targets:
                print(
                    f"No active Tricky Store or TEESimulator module found and no keybox.xml found at "
                    f"{TRICKY_STORE_KEYBOX_PATH} or {TEESIM_KEYBOX_PATH}."
                )
                return

            active_targets = [t for t in targets if t.get('active')]
            unique_active_modules = list(dict.fromkeys(t['name'] for t in active_targets))
            if not active_targets:
                print("ℹ️ No active Tricky Store or TEESimulator module detected; checking existing keybox file(s) on device.")
            elif len(unique_active_modules) > 1:
                print(f"⚠️ Multiple active keybox modules detected: {', '.join(unique_active_modules)}")
            elif len(targets) > 1:
                print(f"ℹ️ Found {len(targets)} keyboxes configured for {unique_active_modules[0]}.")

            tmp_dir = os.path.join(get_config_path(), 'tmp')
            os.makedirs(tmp_dir, exist_ok=True)

            used_local_names = set()
            for idx, target in enumerate(targets):
                remote_path = target['path']
                mod_id = target['id'] or 'device'
                mod_name = target['name']
                profiles = target.get('profiles') or []
                profile_note = f" (profiles: {', '.join(profiles)})" if profiles else ""
                base_name = os.path.basename(remote_path) or 'keybox.xml'
                if base_name not in used_local_names:
                    local_filename = base_name
                else:
                    candidate = f"{mod_id}_{base_name}"
                    local_filename = candidate if candidate not in used_local_names else f"{mod_id}_{idx}_{base_name}"
                used_local_names.add(local_filename)
                keybox_path = os.path.join(tmp_dir, local_filename)

                print(
                    f"Active module: {mod_name}{profile_note}"
                    if target.get('active')
                    else f"Found keybox for: {mod_name}{profile_note}"
                )
                if target.get('exists') is False:
                    print(f"⚠️ Keybox file not found on device: {remote_path}{profile_note}")
                    continue

                print(f"Pulling {remote_path} from the device to {keybox_path} ...")
                if device.pull_file(remote_path, keybox_path, with_su=True) != 0:
                    print(f"Failed to pull {remote_path} from the device.")
                    continue

                self._on_check_keybox(None, [keybox_path])
        except Exception as e:
            print(f"Error checking device keybox: {e}")
            traceback.print_exc()

    # -----------------------------------------------
    #                  _on_customize_my_tools
    # -----------------------------------------------
    def _on_customize_my_tools(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Customize My Tools")
            print("==============================================================================")
            puml(":Customize My Tools;\n", True)
            dlg = MyToolsDialog(self, title=_('Customize My Tools'))
            dlg.ShowModal()
            dlg.Destroy()

            # Rebuild the tools menu
            self.build_my_tools_menu()

        except Exception as e:
            print(f"Error: {e}")
            traceback.print_exc()

    # -----------------------------------------------
    #                  build_my_tools_menu
    # -----------------------------------------------
    def build_my_tools_menu(self):
        try:
            # Clear the existing menu items
            menu_item_ids = self.my_tools_menu.GetMenuItems()
            for item in menu_item_ids:
                self.my_tools_menu.Remove(item.GetId())

            if os.path.exists(get_mytools_file_path()):
                with open(get_mytools_file_path(), "r", encoding='ISO-8859-1', errors="replace") as file:
                    tools_data = json.load(file)

                tool_added = False
                # Rebuild the menu with enabled items
                for i in range(1, tools_data['count'] + 1):
                    # Convert the current number to a string to match the keys in tools_data['tools']
                    tool_key = str(i)
                    tool = tools_data['tools'][tool_key]
                    if tool['title'] == "---":
                        self.my_tools_menu.AppendSeparator()
                    elif tool['enabled']:
                        menuItem = self.my_tools_menu.Append(wx.ID_ANY, tool['title'])
                        self.Bind(wx.EVT_MENU, lambda evt, t=tool: run_tool(t), menuItem)
                        tool_added = True
                if tool_added:
                    self.my_tools_menu.AppendSeparator()

            # Ensure the "Customize My Tools" menu item is kept at the end
            self.customize_my_tools_menu = self.my_tools_menu.Append(wx.ID_ANY, f"{_('Customize My Tools')}...", _("Add / Edit / Delete Custom menu items"))
            self.customize_my_tools_menu.SetBitmap(images.wrench_24.GetBitmap())
            self.Bind(wx.EVT_MENU, self._on_customize_my_tools, self.customize_my_tools_menu)

        except Exception as e:
            print(f"Error: {e}")
            traceback.print_exc()

    # -----------------------------------------------
    #                  _on_get_image_info
    # -----------------------------------------------
    def _on_get_image_info(self, event):
        try:
            with wx.FileDialog(self, _("Select Boot Image"), '', '', wildcard="All files (*.img)|*.img", style=wx.FD_OPEN) as fileDialog:
                if fileDialog.ShowModal() == wx.ID_CANCEL:
                    print("User cancelled file push.")
                    return
                selected_file = fileDialog.GetPath()

            self._on_spin('start')
            print(f"\n=== Getting AVB image info for: [{selected_file}] ...")
            res = get_boot_image_info(selected_file)
            # for key, value in res.items():
            #     print(f"Key: {key} - Value: {value}")
        except Exception as e:
            print(f"Error: {e}")
            traceback.print_exc()
        self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_show_all_boot
    # -----------------------------------------------
    def _on_show_all_boot(self, event):
        self.show_all_boot_checkBox = event.GetEventObject()
        status = self.show_all_boot_checkBox.GetValue()
        self.config.show_all_boot = status
        print("Show All Boot Images")
        puml(":Show all boot images;\n", True)
        populate_boot_list(self)

    # -----------------------------------------------
    #                  _on_boot_selected
    # -----------------------------------------------
    def _on_boot_selected(self, event):
        try:
            self.selected_partition_label.SetLabel("")
            x,y = event.GetPosition()
            row,flags = self.list.HitTest((x,y))
            boot = None
            for i in range (0, self.list.ItemCount):
                # deselect all items
                self.list.Select(i, 0)
                item = self.list.GetItem(i)
                # reset colors
                item.SetTextColour(theme.get_text_colour())
                self.list.SetItem(item)
            if row != -1:
                boot = Boot()
                self.list.Select(row)
                item = self.list.GetItem(row)
                if sys.platform == "win32":
                    item.SetTextColour(wx.WHITE if theme.is_dark_mode() else theme.get_accent_colour())
                self.list.SetItem(item)
                boot.boot_hash = self.list.GetItemText(row, col=0)
                # get the raw data from db, listctrl is just a formatted display
                con = get_db_con()
                if con is None:
                    return None

                query = f"{boot.boot_hash}%"
                sql = """
                    SELECT
                        BOOT.id as boot_id,
                        BOOT.boot_hash,
                        BOOT.file_path as boot_path,
                        BOOT.is_patched,
                        BOOT.patch_method,
                        BOOT.magisk_version,
                        BOOT.hardware,
                        BOOT.is_odin,
                        BOOT.epoch as boot_date,
                        PACKAGE.id as package_id,
                        PACKAGE.boot_hash as package_boot_hash,
                        PACKAGE.type as package_type,
                        PACKAGE.package_sig,
                        PACKAGE.file_path as package_path,
                        PACKAGE.epoch as package_date,
                        BOOT.is_stock_boot,
                        BOOT.is_init_boot,
                        BOOT.patch_source_sha1
                    FROM BOOT
                    JOIN PACKAGE_BOOT
                        ON BOOT.id = PACKAGE_BOOT.boot_id
                        AND BOOT.boot_hash LIKE ?
                    JOIN PACKAGE
                        ON PACKAGE.id = PACKAGE_BOOT.package_id;
                """
                with con:
                    data = con.execute(sql, (query,))
                    package_boot_count = 0
                    for row in data:
                        boot.boot_id = row[0]
                        boot.boot_hash = row[1]
                        boot.boot_path = row[2]
                        boot.is_patched = row[3]
                        boot.patch_method = row[4]
                        boot.magisk_version = row[5]
                        boot.hardware = row[6]
                        boot.is_odin = row[7]
                        boot.boot_epoch = row[8]
                        boot.package_id = row[9]
                        boot.package_boot_hash = row[10]
                        boot.package_type = row[11]
                        boot.package_sig = row[12]
                        boot.package_path = row[13]
                        boot.package_epoch = row[14]
                        boot.is_stock_boot = row[15]
                        boot.is_init_boot = row[16]
                        boot.patch_source_sha1 = row[17]
                        package_boot_count += 1

                # set partition type label
                partition_type = "boot"
                if boot.is_init_boot:
                    partition_type = "init_boot"
                elif boot.boot_path and "vendor_boot" in os.path.basename(boot.boot_path):
                    partition_type = "vendor_boot"
                self.selected_partition_label.SetLabel(partition_type)

                # Check if the original boot_path exists in case pf_home changed.
                original_path = boot.boot_path
                if original_path and not os.path.exists(original_path):
                    # Path doesn't exist, try to reconstruct it with pf_home
                    try:
                        if "boot_images4" in original_path:
                            path_parts = original_path.split("boot_images4", 1)
                            right_side = "boot_images4" + path_parts[1]
                            new_path = os.path.join(self.config.pf_home, right_side)

                            if os.path.exists(new_path):
                                # Update boot path in object and database
                                boot.boot_path = new_path
                                try:
                                    con = get_db_con()
                                    if con is not None:
                                        with con:
                                            con.execute("UPDATE BOOT SET file_path = ? WHERE id = ?", (new_path, boot.boot_id))
                                        print(f"ℹ️ Updated boot path from {original_path} to {new_path}")
                                except Exception as e:
                                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to update boot path in database: {e}")
                    except Exception as e:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Error processing boot path: {e}")

                self.config.boot_id = boot.boot_id
                self.config.selected_boot_md5 = boot.boot_hash
                print("==============")
                print("Selected Boot:")
                print("==============")
                puml(":Select Boot;\n", True)
                boot_path = boot.boot_path or ''
                message = f"File:                     {os.path.basename(urlparse(boot_path).path)}\n"
                message += f"Path:                     {boot_path}\n"
                message += f"SHA1:                     {boot.boot_hash}\n"
                if boot.is_patched == 1:
                    patched = True
                    message += f"Patched:                  {patched}\n"
                    if boot.patch_method:
                        message += f"Patched Method:           {boot.patch_method}\n"
                    if boot.patch_source_sha1:
                        message += f"Patch Source SHA1:        {boot.patch_source_sha1}\n"
                    if boot.patch_method in ["kernelsu", "kernelsu_lkm"]:
                        message += f"Patched With KernelSU:    {boot.magisk_version}\n"
                    if boot.patch_method and "kernelsu-next" in boot.patch_method:
                        message += f"Patched With KSU-Next:    {boot.magisk_version}\n"
                    elif boot.patch_method and "sukisu" in boot.patch_method:
                        message += f"Patched With SukiSU:      {boot.magisk_version}\n"
                    elif boot.patch_method and "wild_ksu" in boot.patch_method:
                        message += f"Patched With Wild_KSU:      {boot.magisk_version}\n"
                    elif boot.patch_method and "bakasu" in boot.patch_method:
                        message += f"Patched With BakaSU:      {boot.magisk_version}\n"
                    elif boot.patch_method and "apatch" in boot.patch_method:
                        message += f"Patched With Apatch:      {boot.magisk_version}\n"
                    else:
                        message += f"Patched With Magisk:      {boot.magisk_version}\n"
                    message += f"Patched on Device:        {boot.hardware}\n"
                else:
                    patched = False
                    message += f"Patched:                  {patched}\n"
                ts = datetime.fromtimestamp(boot.boot_epoch) if boot.boot_epoch else datetime.now()
                if boot.is_odin == 1:
                    message += f"Samsung Boot:             True\n"
                if boot.is_stock_boot == 0:
                    message += f"Stock Boot:               False\n"
                elif boot.is_stock_boot == 1:
                    message += f"Stock Boot:               True\n"

                # get boot image info
                boot_img_info = get_boot_image_info(boot.boot_path)
                if boot_img_info and boot_img_info['Partition Name']:
                    partition = boot_img_info['Partition Name']
                    set_selected_boot_partition(partition)
                    self.selected_partition_label.SetLabel(partition)
                else:
                    set_selected_boot_partition(None)
                    partition = None
                    self.selected_partition_label.SetLabel("")
                if boot_img_info and partition and f'com.android.build.{partition}.security_patch' in boot_img_info:
                    boot.spl = boot_img_info[f'com.android.build.{partition}.security_patch']
                if boot_img_info and partition and f'com.android.build.{partition}.fingerprint' in boot_img_info:
                    boot.fingerprint = boot_img_info[f'com.android.build.{partition}.fingerprint']
                message += f"Date:                     {ts.strftime('%Y-%m-%d %H:%M:%S')}\n"
                message += f"Firmware Fingerprint:     {boot.package_sig}\n"
                message += f"Firmware:                 {boot.package_path}\n"
                message += f"Type:                     {boot.package_type}\n"

                # Get kernel info
                if partition:
                    kernel_build, kernel_date = extract_kernel_info(boot.boot_path)
                    if kernel_build:
                        message += f"Selected Kernel Build:    {kernel_build}\n"
                    if kernel_date:
                        message += f"Selected Kernel Date:     {kernel_date}\n"
                # if there is a boot.img file in the same folder as the boot, get its kernel info too
                boot_dir = os.path.dirname(boot.boot_path) if boot.boot_path else ''
                stock_boot_path = os.path.join(boot_dir, "boot.img")
                if os.path.exists(stock_boot_path) and stock_boot_path != boot.boot_path:
                    stock_kernel_build, stock_kernel_date = extract_kernel_info(stock_boot_path)
                    if stock_kernel_build:
                        message += f"Stock Kernel Build:       {stock_kernel_build}\n"
                    if stock_kernel_date:
                        message += f"Stock Kernel Date:        {stock_kernel_date}\n"

                if package_boot_count > 1:
                    message += f"\nINFO: Multiple PACKAGE_BOOT records found for {boot.boot_hash}."
                print(f"{message}")
                puml(f"note right\n{message}\nend note\n")
            else:
                self.config.boot_id = None
                self.config.selected_boot_md5 = None
                set_selected_boot_partition(None)
                if self.list.ItemCount == 0 :
                    if self.config.firmware_path:
                        print("\nPlease Process the firmware!")
                else:
                    print("\nPlease select a boot/init_boot!")
            set_boot(boot)
            set_flash_button_state(self)
            self._update_custom_flash_options()
            self.update_widget_states()
        except Exception as e:
            print(f"Error: {e}")
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while selecting boot.")
            traceback.print_exc()

    # -----------------------------------------------
    #                  _on_get_boot_info
    # -----------------------------------------------
    def _on_get_boot_info(self, event):
        try:
            boot = get_boot()
            if boot:
                boot_path = boot.boot_path or ''
                info = get_boot_image_info(boot_path)

        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while getting boot info")
            traceback.print_exc()
        return

    # -----------------------------------------------
    #                  _on_add_boot
    # -----------------------------------------------
    def _on_add_boot(self, event):
        # TODO
        return

    # -----------------------------------------------
    #                  _on_delete_boot
    # -----------------------------------------------
    def _on_delete_boot(self, event):
        print("\n==============================================================================")
        print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Delete Boot Image")
        print("==============================================================================")
        try:
            self._on_spin('start')
            boot = get_boot()
            if boot and boot.boot_id and boot.package_id:
                print("Delete boot image button is pressed.")
                puml(":Delete boot image;\n", True)
                print(f"Deleting boot record,  ID:{boot.boot_id}  Boot_ID:{boot.boot_hash[:8] if boot.boot_hash else 'N/A'} ...")
                puml(f"note right\nID:{boot.boot_id}\nBoot_ID:{boot.boot_hash[:8] if boot.boot_hash else 'N/A'}\nend note\n")

                # from PACKAGE, find all other package ids that have the same boot_hash
                package_ids = find_package_ids_with_same_package_boot_hash(boot.package_boot_hash)

                # if the array has at least one entry, delete all package_boot records with this boot_id
                if len(package_ids) > 0  :
                    for package_id in package_ids:
                        # Delete PACKAGE_BOOT record
                        delete_package_boot_record(boot.boot_id, package_id)

                # Check to see if this is the last entry for the boot_id, if it is delete it,
                delete_last_boot_record(boot.boot_id, boot.boot_path if boot.boot_path else '')

                # Check to see if this is the last entry for the package_id, if it is,
                # delete the package from db and also delete unpacked files from factory_images cache
                boot_dir = os.path.dirname(boot.boot_path) if boot.boot_path else ''
                delete_last_package_record(package_ids, boot_dir)

        finally:
            set_boot(None)
            populate_boot_list(self)
            self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_boot_folder
    # -----------------------------------------------
    def _on_boot_folder(self, event):
        try:
            self._on_spin('start')
            boot = get_boot()
            if boot and boot.boot_path:
                open_folder(self, boot.boot_path, True)
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while opening boot folder")
            traceback.print_exc()
        self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_firmware_folder
    # -----------------------------------------------
    def _on_firmware_folder(self, event):
        try:
            self._on_spin('start')
            boot = get_boot()
            if boot:
                config_path = get_config_path()
                package_sig = get_firmware_id() or boot.package_sig or ''
                working_dir = os.path.join(config_path, 'factory_images', package_sig)
                open_folder(self, working_dir, False)
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while opening firmware folder")
            traceback.print_exc()
        self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_live_boot
    # -----------------------------------------------
    def _on_live_boot(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Live boot")
            print("==============================================================================")
            self._on_spin('start')
            live_flash_boot_phone(self, 'Live')
            self.update_widget_states()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while live booting")
            traceback.print_exc()
        self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_flash_boot
    # -----------------------------------------------
    def _on_flash_boot(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Flash Boot")
            print("==============================================================================")
            self._on_spin('start')
            live_flash_boot_phone(self, 'Flash')
            self.update_widget_states()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while flashing boot")
            traceback.print_exc()
        self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_paste_selection
    # -----------------------------------------------
    def _on_paste_selection(self, event):
        flag = True
        try:
            config_path = get_config_path()
            factory_images = os.path.join(config_path, 'factory_images')
            package_sig = get_firmware_id()
            package_dir_full = os.path.join(factory_images, package_sig if package_sig else '')
            image_mode = self.image_choice.Items[self.image_choice.GetSelection()]
            flag = True
            pasted_filename = None
            if image_mode == 'boot':
                boot = get_boot()
                if boot and boot.is_init_boot == 1:
                    if boot.is_patched == 1:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: The Selected file is not of type boot")
                        flag = False
                    else:
                        # if init_boot and stock, then we want to paste the stock boot.img path
                        print(f"Selected file is stock init_boot, looking for stock boot.img instead ...")
                        boot_dir = os.path.dirname(boot.boot_path) if boot.boot_path else ''
                        boot_img_path = os.path.join(boot_dir, 'boot.img')
                        pasted_filename = boot_img_path
                elif boot and boot.boot_path:
                    pasted_filename = boot.boot_path
            elif image_mode == 'init_boot':
                boot = get_boot()
                if boot and boot.is_init_boot != 1:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: The Selected file is not of type init_boot")
                    flag = False
                elif boot and boot.boot_path:
                    pasted_filename = boot.boot_path
            elif image_mode == "vbmeta":
                pasted_filename = find_file_by_prefix(package_dir_full, "vbmeta.img")
            elif image_mode == "bootloader":
                pasted_filename = find_file_by_prefix(package_dir_full, "bootloader-")
            elif image_mode == "radio":
                pasted_filename = find_file_by_prefix(package_dir_full, "radio-")
            elif image_mode == "dtbo":
                pasted_filename = find_file_by_prefix(package_dir_full, "dtbo.img")
            elif image_mode == "vendor_boot":
                pasted_filename = find_file_by_prefix(package_dir_full, "vendor_boot.img")
            elif image_mode == "vendor_kernel_boot":
                pasted_filename = find_file_by_prefix(package_dir_full, "vendor_kernel_boot.img")
            elif image_mode == "super_empty":
                pasted_filename = find_file_by_prefix(package_dir_full, "super_empty.img")
            else:
                flag = False
            if not flag:
                return
            if pasted_filename is None:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: file Not Found in {package_dir_full}")
                flag = False
                return
            if flag and os.path.exists(pasted_filename):
                print(f"Pasted {pasted_filename} to custom flash")
                puml(f":Paste boot path;\nnote right:{pasted_filename};\n", True)
                self.image_file_picker.SetPath(pasted_filename)
                set_image_path(pasted_filename)
                self._update_custom_flash_options()
                if self.config.flash_mode != 'customFlash':
                    set_flash_button_state(self)
            else:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: file: {pasted_filename} Not Found in {package_dir_full}")
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered while patching with Magisk")
            traceback.print_exc()
        finally:
            if not flag:
                print("Nothing to paste!")
                self.image_file_picker.SetPath('')

    # -----------------------------------------------
    #                  _on_magisk_patch_boot
    # -----------------------------------------------
    def _on_magisk_patch_boot(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Magisk Patch boot")
            print("==============================================================================")
            self._on_spin('start')
            patch_boot_img(self, 'Magisk')
            self.update_widget_states()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered while patching with Magisk")
            traceback.print_exc()
        self._on_spin('stop')

    # -----------------------------------------------
    #          _on_magisk_special_patch_boot
    # -----------------------------------------------
    def _on_magisk_special_patch_boot(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Special Magisk Patch boot")
            print("==============================================================================")
            self._on_spin('start')
            patch_boot_img(self, 'Magisk_Special')
            self.update_widget_states()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered while patching with Special Magisk")
            traceback.print_exc()
        self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_kernelsu_patch_boot
    # -----------------------------------------------
    def _on_kernelsu_patch_boot(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated KernelSU Patch boot")
            print("==============================================================================")
            self._on_spin('start')
            patch_boot_img(self, 'KernelSU')
            self.update_widget_states()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while patching with KernelSU")
            traceback.print_exc()
        self._on_spin('stop')

    # -----------------------------------------------
    #          _on_kernelsu_legacy_patch_boot
    # -----------------------------------------------
    def _on_kernelsu_legacy_patch_boot(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated KernelSU Legacy Patch boot")
            print("==============================================================================")
            self._on_spin('start')
            patch_boot_img(self, 'KernelSU-Legacy')
            self.update_widget_states()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while patching with KernelSU Legacy")
            traceback.print_exc()
        self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_sukisu_patch_boot
    # -----------------------------------------------
    def _on_sukisu_patch_boot(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated SukiSU Patch boot")
            print("==============================================================================")
            self._on_spin('start')
            patch_boot_img(self, 'SukiSU')
            self.update_widget_states()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while patching with SukiSU")
            traceback.print_exc()
        self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_wild_ksu_patch_boot
    # -----------------------------------------------
    def _on_wild_ksu_patch_boot(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Wild_KSU Patch boot")
            print("==============================================================================")
            self._on_spin('start')
            patch_boot_img(self, 'Wild_KSU')
            self.update_widget_states()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while patching with Wild_KSU")
            traceback.print_exc()
        self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_bakasu_patch_boot
    # -----------------------------------------------
    def _on_bakasu_patch_boot(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated BakaSU Patch boot")
            print("==============================================================================")
            self._on_spin('start')
            patch_boot_img(self, 'BakaSU')
            self.update_widget_states()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while patching with BakaSU")
            traceback.print_exc()
        self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_kernelsu_lkm_patch_boot
    # -----------------------------------------------
    def _on_kernelsu_lkm_patch_boot(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated KernelSU LKM Patch boot")
            print("==============================================================================")
            self._on_spin('start')
            patch_boot_img(self, 'KernelSU_LKM')
            self.update_widget_states()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while patching KernelSU LKM")
            traceback.print_exc()
        self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_sukisu_lkm_patch_boot
    # -----------------------------------------------
    def _on_sukisu_lkm_patch_boot(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated SukiSU LKM Patch boot")
            print("==============================================================================")
            self._on_spin('start')
            patch_boot_img(self, 'SukiSU_LKM')
            self.update_widget_states()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while patching SukiSU LKM")
            traceback.print_exc()
        self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_wild_ksu_lkm_patch_boot
    # -----------------------------------------------
    def _on_wild_ksu_lkm_patch_boot(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Wild_KSU LKM Patch boot")
            print("==============================================================================")
            self._on_spin('start')
            patch_boot_img(self, 'Wild_KSU_LKM')
            self.update_widget_states()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while patching Wild_KSU LKM")
            traceback.print_exc()
        self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_bakasu_lkm_patch_boot
    # -----------------------------------------------
    def _on_bakasu_lkm_patch_boot(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated BakaSU LKM Patch boot")
            print("==============================================================================")
            self._on_spin('start')
            patch_boot_img(self, 'BakaSU_LKM')
            self.update_widget_states()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while patching BakaSU LKM")
            traceback.print_exc()
        self._on_spin('stop')

    # -----------------------------------------------
    #          _on_kernelsu_next_patch_boot
    # -----------------------------------------------
    def _on_kernelsu_next_patch_boot(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated KernelSU-Next Patch boot")
            print("==============================================================================")
            self._on_spin('start')
            patch_boot_img(self, 'KernelSU-Next')
            self.update_widget_states()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while patching with KernelSU-Next")
            traceback.print_exc()
        self._on_spin('stop')

    # -----------------------------------------------
    #          _on_kernelsu_next_lkm_patch_boot
    # -----------------------------------------------
    def _on_kernelsu_next_lkm_patch_boot(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated KernelSU-Next LKM Patch boot")
            print("==============================================================================")
            self._on_spin('start')
            patch_boot_img(self, 'KernelSU-Next_LKM')
            self.update_widget_states()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while patching KernelSU-Next LKM")
            traceback.print_exc()
        self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_apatch_patch_boot
    # -----------------------------------------------
    def _on_apatch_patch_boot(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated APatch Patch boot")
            print("==============================================================================")
            self._on_spin('start')
            patch_boot_img(self, 'APatch')
            self.update_widget_states()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while patching with APatch")
            traceback.print_exc()
        self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_apatch_manual_patch_boot
    # -----------------------------------------------
    def _on_apatch_manual_patch_boot(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated APatch Alternate Patch boot")
            print("==============================================================================")
            self._on_spin('start')
            patch_boot_img(self, 'APatch_manual')
            self.update_widget_states()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while patching with APatch Alternate")
            traceback.print_exc()
        self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_patch_custom_boot
    # -----------------------------------------------
    def _on_patch_custom_boot(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Custom Patch boot")
            print("==============================================================================")
            self._on_spin('start')
            patch_boot_img(self, 'Custom')
            self.update_widget_states()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while patching custom boot")
            traceback.print_exc()
        self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_flash
    # -----------------------------------------------
    def _on_flash(self, event):
        try:
            print("\n==============================================================================")
            print(f" {datetime.now():%Y-%m-%d %H:%M:%S} User initiated Flash Device.")
            print("==============================================================================")
            self.spinner_label.Label = _("Please be patient ...\n\nDuring this process:\n ! Do not touch the device\n ! Do not unplug your device")
            self._on_spin('start')
            self.flash_button.Enable(False)
            res = flash_phone(self)
            if res == -1:
                print(f"\nℹ️ {datetime.now():%Y-%m-%d %H:%M:%S} INFO: Flashing was aborted.")
                print("This could be user initiated or a problem encountered during flashing.")
                device = get_phone()
                if device:
                    mode = device.get_device_state()
                    print(f"Current device mode: {mode}")
                print("You might need to manually reboot your device.\n")
                self.refresh_device()
            self._on_spin('stop')
            if self.config.flash_mode == 'customFlash':
                self._update_custom_flash_options()
            else:
                set_flash_button_state(self)
            self.update_widget_states()
            self.spinner_label.Label = _("Please be patient ...")
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while flashing")
            traceback.print_exc()
        self._on_spin('stop')

    # -----------------------------------------------
    #                  _on_clear
    # -----------------------------------------------
    def _on_clear(self, event):
        self.console_ctrl.SetValue("")
        puml(":Clear Console Logs;\n", True)

    # -----------------------------------------------
    #                  update_slot_image
    # -----------------------------------------------
    def update_slot_image(self, slot):
        try:
            slot_image = self.slot_image.GetBitmap()
            slot_image_height = 0

            will_be_visible = False
            if slot == "a":
                self.slot_image.SetBitmap(make_bitmap_bundle(images.slot_a_48, 32))
                will_be_visible = True
            elif slot == "b":
                self.slot_image.SetBitmap(make_bitmap_bundle(images.slot_b_48, 32))
                will_be_visible = True
            else:
                self.slot_image.SetBitmap(wx.NullBitmap)  # Set the bitmap to None
                will_be_visible = False

            with contextlib.suppress(Exception):
                slot_image_height = slot_image.GetHeight()

            was_visible = slot_image_height > 0

            if (not was_visible and will_be_visible) or (was_visible and not will_be_visible):
                self._refresh_ui()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while updating slot image")
            traceback.print_exc()

    # -----------------------------------------------
    #                  update_rooted_with_image
    # -----------------------------------------------
    def update_rooted_with_image(self, rooted_with, root_app_name=None):
        try:
            if root_app_name:
                root_app = root_app_name
            else:
                try:
                    root_app_version, root_app = rooted_with.rsplit(":", 1)
                except Exception as e:
                    root_app = rooted_with
            rooted_with_image = self.rooted_with_image.GetBitmap()
            rooted_with_image_height = 0
            if root_app_name and rooted_with and root_app_name.lower() not in str(rooted_with).lower():
                self.rooted_with_image.SetToolTip(_("Rooted With: %s (%s)") % (root_app_name, rooted_with))
            else:
                self.rooted_with_image.SetToolTip(_("Rooted With: %s") % rooted_with)

            will_be_visible = False
            if root_app in ("Magisk Special", "Magisk-Special", "Magisk_Special") or (
                root_app in ("MAGISKSU", "Magisk") and is_special_magisk_version(rooted_with)
            ):
                self.rooted_with_image.SetBitmap(make_bitmap_bundle(images.magisk_special_48, 32))
                will_be_visible = True
            elif root_app in ("MAGISKSU", "Magisk"):
                self.rooted_with_image.SetBitmap(make_bitmap_bundle(images.magisk_48, 32))
                will_be_visible = True
            elif root_app == "KernelSU":
                self.rooted_with_image.SetBitmap(make_bitmap_bundle(images.kernelsu_48, 32))
                will_be_visible = True
            elif root_app in ("KSU-Next", "KernelSU-Next"):
                self.rooted_with_image.SetBitmap(make_bitmap_bundle(images.kernelsu_next_48, 32))
                will_be_visible = True
            elif root_app == "SukiSU":
                self.rooted_with_image.SetBitmap(make_bitmap_bundle(images.sukisu_48, 32))
                will_be_visible = True
            elif root_app in ("WildKSU", "Wild_KSU"):
                self.rooted_with_image.SetBitmap(make_bitmap_bundle(images.wild_ksu_48, 32))
                will_be_visible = True
            elif root_app == "BakaSU":
                self.rooted_with_image.SetBitmap(make_bitmap_bundle(images.bakasu_48, 32))
                will_be_visible = True
            elif root_app == "APatch":
                self.rooted_with_image.SetBitmap(make_bitmap_bundle(images.apatch_48, 32))
                will_be_visible = True
            else:
                self.rooted_with_image.SetBitmap(wx.NullBitmap)  # Set the bitmap to None
                self.rooted_with_image.SetToolTip("")
                will_be_visible = False

            with contextlib.suppress(Exception):
                rooted_with_image_height = rooted_with_image.GetHeight()

            was_visible = rooted_with_image_height > 0

            if (not was_visible and will_be_visible) or (was_visible and not will_be_visible):
                self._refresh_ui()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while updating slot image")
            traceback.print_exc()

    # -----------------------------------------------
    #                  update_rooted_image
    # -----------------------------------------------
    def update_rooted_image(self, is_rooted=False):
        try:
            rooted_image = self.rooted_image.GetBitmap()
            rooted_image_height = 0

            will_be_visible = False
            if is_rooted:
                self.rooted_image.SetBitmap(make_bitmap_bundle(images.rooted, 32))
                will_be_visible = True
            else:
                self.rooted_image.SetBitmap(wx.NullBitmap)  # Set the bitmap to None
                will_be_visible = False

            with contextlib.suppress(Exception):
                rooted_image_height = rooted_image.GetHeight()

            was_visible = rooted_image_height > 0

            if (not was_visible and will_be_visible) or (was_visible and not will_be_visible):
                self._refresh_ui()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while updating root image")
            traceback.print_exc()

    # -----------------------------------------------
    #                  _on_show_device_download
    # -----------------------------------------------
    def _on_show_device_download(self, event):
        device = get_phone()
        if not device:
            return
        menu = GoogleImagesPopupMenu(self, device=device.hardware, date_filter=device.firmware_date)
        self.PopupMenu(menu)

    #-----------------------------------------------------------------------------
    #                                   _init_ui
    #-----------------------------------------------------------------------------
    def _init_ui(self):
        # -----------------------------------------------
        #                  _add_mode_radio_button
        # -----------------------------------------------
        def _add_mode_radio_button(sizer, index, flash_mode, label, tooltip):
            style = wx.RB_GROUP if index == 0 else 0
            self.mode_radio_button = wx.RadioButton(panel, name=f"mode-{flash_mode}", label=f"{label}", style=style)
            self.mode_radio_button.Bind(wx.EVT_RADIOBUTTON, self._on_mode_changed)
            setattr(self.mode_radio_button, 'mode', flash_mode)
            if flash_mode == self.config.flash_mode:
                self.mode_radio_button.SetValue(True)
            else:
                self.mode_radio_button.SetValue(False)
            self.mode_radio_button.SetToolTip(tooltip)
            sizer.Add(self.mode_radio_button, 0, wx.RIGHT | wx.TOP | wx.BOTTOM | wx.ALIGN_CENTER_VERTICAL, dip(panel, 4))

        # ==============
        # UI Setup Here
        # ==============
        self.main_panel = VerticalScrolledPanel(self)
        panel = self.main_panel
        vbox = wx.BoxSizer(orient=wx.VERTICAL)

        fgs1 = wx.FlexGridSizer(cols=2, vgap=dip(panel, 6), hgap=dip(panel, 8))

        # Add the toolbar
        self._build_toolbar(self.toolbar_flags)

        # 1st row widgets, Android platform tools
        self.platform_tools_label = wx.StaticText(parent=panel, id=wx.ID_ANY, label=_("Android Platform Tools"))
        self.sdk_link = make_icon_button(parent=panel, id=wx.ID_ANY, bitmap=make_bitmap_bundle(images.open_link_24, 20))
        self.sdk_link.SetToolTip(_("Download Latest Android Platform-Tools"))
        self.platform_tools_picker = ResizableButtonDirPickerCtrl(
            parent=panel,
            id=wx.ID_ANY,
            style=wx.DIRP_USE_TEXTCTRL | wx.DIRP_DIR_MUST_EXIST | wx.DIRP_SMALL,
            button_label=_("  Browse  ")
        )
        self.platform_tools_picker.SetMinSize(dip_size(panel, 120, -1))
        self.platform_tools_picker.SetToolTip(_("Select Android Platform-Tools Folder\nWhere adb and fastboot are located."))
        platform_tools_label_sizer = wx.BoxSizer(orient=wx.HORIZONTAL)
        platform_tools_label_sizer.Add(window=self.platform_tools_label, proportion=0, flag=wx.ALL, border=0)
        platform_tools_label_sizer.AddStretchSpacer()
        platform_tools_label_sizer.Add(window=self.sdk_link, flag=wx.LEFT|wx.ALIGN_CENTER_VERTICAL, border=dip(panel, 4))
        self.sdk_sizer = wx.BoxSizer(orient=wx.HORIZONTAL)
        self.sdk_sizer.Add(window=self.platform_tools_picker, proportion=1, flag=wx.EXPAND)

        # 2nd row widgets, Connected Devices
        self.device_label = wx.StaticText(parent=panel, id=wx.ID_ANY, label=_("ADB Connected Devices"))
        self.device_label.SetToolTip(_("Double click this label to issue the command:\nadb kill-server"))
        self.wifi_adb = make_icon_button(parent=panel, id=wx.ID_ANY, bitmap=make_bitmap_bundle(images.wifi_adb_24, 20))
        self.wifi_adb.SetToolTip(_("Open wireless manager dialog."))
        adb_label_sizer = wx.BoxSizer(orient=wx.HORIZONTAL)
        adb_label_sizer.Add(window=self.device_label, proportion=0, flag=wx.ALL, border=0)
        adb_label_sizer.AddStretchSpacer()
        adb_label_sizer.Add(window=self.wifi_adb, flag=wx.LEFT|wx.ALIGN_CENTER_VERTICAL, border=dip(panel, 4))
        self.device_choice = NoScrollComboBox(parent=panel, id=wx.ID_ANY, value=wx.EmptyString, pos=wx.DefaultPosition, size=wx.DefaultSize, choices=[], style=wx.CB_DROPDOWN | wx.CB_READONLY)
        self.device_choice.SetMinSize(dip_size(panel, 120, -1))
        self.device_choice.SetSelection(-1)
        self.device_choice.SetFont(font=get_mono_font(panel))
        device_tooltip = _("[root status] [device mode] [device id] [device model] [device firmware]\n\n")
        device_tooltip += _("✓ Rooted with Magisk.\n")
        device_tooltip += _("✗ Probably Not Root (Magisk Tools not found).\n")
        device_tooltip += _("?  Unable to determine the root status.\n\n")
        device_tooltip += _("(adb) device is in adb mode\n")
        device_tooltip += _("(f.b) device is in fastboot mode\n")
        device_tooltip += _("(sid) device is in sideload mode\n")
        device_tooltip += _("(rec) device is in recovery mode\n")
        self.device_choice.SetToolTip(device_tooltip)
        self.scan_button = make_button(parent=panel, label=_("Scan"))
        self.scan_button.SetToolTip(_("Scan only enabled Devices\nPlease manually select the device after the scan is completed."))
        self.scan_button.SetBitmap(make_bitmap_bundle(images.scan_24, 20))
        self.scan_button.SetBitmapMargins(dip_size(panel, 4, 0))
        self.scan_all_button = make_button(parent=panel, label=_("Scan All"))
        self.scan_all_button.SetToolTip(_("Scan all Devices\nPlease manually select the device after the scan is completed."))
        self.scan_all_button.SetBitmap(make_bitmap_bundle(images.scan_all_24, 20))
        self.scan_all_button.SetBitmapMargins(dip_size(panel, 4, 0))
        device_sizer = wx.BoxSizer(orient=wx.HORIZONTAL)
        device_sizer.Add(window=self.device_choice, proportion=1, flag=wx.EXPAND)
        device_sizer.Add(window=self.scan_all_button, flag=wx.LEFT, border=dip(panel, 3))
        device_sizer.Add(window=self.scan_button, flag=wx.LEFT, border=dip(panel, 3))

        # 3rd row Reboot buttons, device related buttons
        # removed

        # 4th row, empty row, static line
        self.staticline1 = make_divider(panel, wx.LI_HORIZONTAL)

        # 5th row widgets, firmware file
        firmware_label = wx.StaticText(parent=panel, label=_("Device Image"))
        self.firmware_button = make_icon_button(parent=panel, id=wx.ID_ANY, bitmap=make_bitmap_bundle(images.open_link_24, 20))
        self.firmware_button.SetToolTip(_("Download image file for current Pixel device."))
        self.firmware_picker = FilePickerComboBox(
            parent=panel,
            dialog_title=_("Select a file"),
            wildcard="Factory Image files (*.zip;*.tgz;*.tar)|*.zip;*.tgz;*.tar"
        )
        self.firmware_picker.SetToolTip(_("Select Pixel Firmware"))
        self.process_firmware = make_button(parent=panel, id=wx.ID_ANY, label=_("Process"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.process_firmware.SetBitmap(make_bitmap_bundle(images.process_file_24, 20))
        self.process_firmware.SetBitmapMargins(dip_size(panel, 4, 0))
        self.process_firmware.SetToolTip(_("Process the firmware file and extract the boot.img"))
        firmware_label_sizer = wx.BoxSizer(orient=wx.HORIZONTAL)
        firmware_label_sizer.Add(window=firmware_label, proportion=0, flag=wx.ALL, border=dip(panel, 2))
        firmware_label_sizer.AddStretchSpacer(1)
        firmware_label_sizer.Add(window=self.firmware_button, proportion=0, flag=wx.LEFT|wx.ALIGN_CENTER_VERTICAL, border=dip(panel, 4))
        self.firmware_sizer = wx.BoxSizer(orient=wx.HORIZONTAL)
        self.firmware_sizer.Add(window=self.firmware_picker, proportion=1, flag=wx.EXPAND)
        self.firmware_sizer.Add(window=self.process_firmware, flag=wx.LEFT, border=dip(panel, 3))

        # 6th row widgets, custom_rom
        self.custom_rom_checkbox = wx.CheckBox(parent=panel, id=wx.ID_ANY, label=_("Apply Custom ROM"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.custom_rom_checkbox.SetToolTip(_("Caution: Make sure you read the selected ROM documentation.\nThis might not work for your ROM"))
        self.custom_rom = ResizableButtonFilePickerCtrl(
            parent=panel,
            id=wx.ID_ANY,
            path=wx.EmptyString,
            message=_("Select a file"),
            wildcard="ROM files (*.zip;*.tgz;*.tar)|*.zip;*.tgz;*.tar",
            style=wx.FLP_USE_TEXTCTRL,
            button_label=_("Browse")
        )
        self.custom_rom.SetMinSize(dip_size(panel, 120, -1))
        self.custom_rom.SetToolTip(_("Select Custom ROM"))
        self.process_rom = make_button(parent=panel, id=wx.ID_ANY, label=_("Process"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.process_rom.SetBitmap(make_bitmap_bundle(images.process_file_24, 20))
        self.process_rom.SetBitmapMargins(dip_size(panel, 4, 0))
        self.process_rom.SetToolTip(_("Process the ROM file and extract the boot.img"))
        custom_rom_sizer = wx.BoxSizer(orient=wx.HORIZONTAL)
        custom_rom_sizer.Add(window=self.custom_rom, proportion=1, flag=wx.EXPAND)
        custom_rom_sizer.Add(window=self.process_rom, flag=wx.LEFT, border=dip(panel, 3))

        # 7th row widgets, boot.img related widgets
        self.select_boot_label = wx.StaticText(parent=panel, id=wx.ID_ANY, label=_("Select a boot/init_boot"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.show_all_boot_checkBox = wx.CheckBox(parent=panel, id=wx.ID_ANY, label=_("Show All boot/init_boot"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.show_all_boot_checkBox.SetToolTip(_("Show all boot/init_boot even if it is\nnot part of the selected firmware or ROM"))
        #
        self.selected_partition_label = wx.StaticText(parent=panel, id=wx.ID_ANY, label="")
        font = self.selected_partition_label.GetFont()
        font.MakeBold()
        font.SetPointSize(font.GetPointSize() + 2)
        self.selected_partition_label.SetFont(font)
        #
        self.slot_image = wx.StaticBitmap(panel, pos=(0, 0))
        self.slot_image.SetBitmap(wx.NullBitmap)
        self.rooted_image = wx.StaticBitmap(panel, pos=(0, 0))
        self.rooted_image.SetBitmap(wx.NullBitmap)
        self.rooted_with_image = wx.StaticBitmap(panel, pos=(0, 0))
        self.rooted_with_image.SetBitmap(wx.NullBitmap)
        self.rooted_with_image.SetToolTip("")
        # list control
        if use_modern_buttons():
            list_container = ModernSurfaceFrame(panel, field=False)
            list_parent = list_container
            list_style = wx.LC_REPORT | wx.BORDER_NONE
        else:
            list_container = None
            list_parent = panel
            list_style = wx.LC_REPORT | wx.BORDER_SUNKEN
        self.list = wx.ListCtrl(parent=list_parent, id=-1, size=wx.Size(dip(panel, 120), max(dip(panel, 96), panel.GetCharHeight() * 6)), style=list_style)
        self.list.SetMinSize(wx.Size(dip(panel, 120), max(dip(panel, 96), panel.GetCharHeight() * 6)))
        if list_container is not None:
            list_container.set_child(self.list)
        self._rebuild_boot_image_list()
        self.list.InsertColumn(0, _('SHA1  '), wx.LIST_FORMAT_LEFT, width=-1)
        self.list.InsertColumn(1, _('Source SHA1  '), wx.LIST_FORMAT_LEFT, width=-1)
        self.list.InsertColumn(2, _('Package Fingerprint  '), wx.LIST_FORMAT_LEFT, width=-1)
        self.list.InsertColumn(3, _('Patched with version '), wx.LIST_FORMAT_LEFT, -1)
        self.list.InsertColumn(4, _('Patch Method  '), wx.LIST_FORMAT_LEFT, -1)
        self.list.InsertColumn(5, _('Patched on Device  '), wx.LIST_FORMAT_LEFT, -1)
        self.list.InsertColumn(6, _('Date  '), wx.LIST_FORMAT_LEFT, -1)
        self.list.InsertColumn(7, _('Package Path  '), wx.LIST_FORMAT_LEFT, -1)
        theme.apply_list_header_style(self.list, get_list_header_font(panel, bold=True), accent_text=True)
        if sys.platform != "win32":
            self.list.SetFont(get_mono_font(panel))
        self.list.SetColumnWidth(0, -2)
        grow_column(self.list, 0, 20)
        self.list.SetColumnWidth(1, -2)
        grow_column(self.list, 1, 20)
        self.list.SetColumnWidth(2, -2)
        grow_column(self.list, 2, 20)
        self.list.SetColumnWidth(3, -2)
        grow_column(self.list, 3, 20)
        self.list.SetColumnWidth(4, -2)
        grow_column(self.list, 4, 20)
        self.list.SetColumnWidth(5, -2)
        grow_column(self.list, 5, 20)
        self.list.SetColumnWidth(6, -2)
        grow_column(self.list, 6, 20)
        self.list.SetColumnWidth(7, -2)
        grow_column(self.list, 7, 20)
        # Initialize column width to header column size
        column_widths = []
        for i in range(self.list.GetColumnCount()):
            column_widths.append(self.list.GetColumnWidth(i))
        # Create a new list (will be by value and not by reference)
        self.boot_column_widths = list(column_widths)
        #
        self.folders_button = DropDownButton(parent=panel, id=wx.ID_ANY, bitmap=make_bitmap_bundle(images.folder_24, 20), label=_("Open Folder"), pos=wx.DefaultPosition, style=0)
        self.boot_folder_button = self.folders_button.AddFunction(_("Open boot files folder"), lambda: self._on_boot_folder(None), make_bitmap_bundle(images.folder_24, 16))
        self.firmware_folder_button = self.folders_button.AddFunction(_("Open Working Directory"), lambda: self._on_firmware_folder(None), make_bitmap_bundle(images.folder_24, 16))
        #
        self.patch_button = DropDownButton(parent=panel, id=wx.ID_ANY, bitmap=make_bitmap_bundle(images.patch_24, 20), label=_("Patch"), pos=wx.DefaultPosition, style=0)
        self.patch_button.SetToolTip(_("Patch the selected item"))
        self.patch_magisk_button = self.patch_button.AddFunction(_("Patch with Magisk"), lambda: self._on_magisk_patch_boot(None), make_bitmap_bundle(images.magisk_48, 16))
        self.patch_magisk_special_button = self.patch_button.AddFunction(_("Patch with Special Magisk"), lambda: self._on_magisk_special_patch_boot(None), make_bitmap_bundle(images.magisk_special_48, 16))
        self.patch_kernelsu_button = self.patch_button.AddFunction(_("Patch with KernelSU"), lambda: self._on_kernelsu_patch_boot(None), make_bitmap_bundle(images.kernelsu_48, 16))
        self.patch_kernelsu_lkm_button = self.patch_button.AddFunction(_("Patch with KernelSU LKM"), lambda: self._on_kernelsu_lkm_patch_boot(None), make_bitmap_bundle(images.kernelsu_48, 16))
        self.patch_kernelsu_legacy_button = self.patch_button.AddFunction(_("Patch with KernelSU Legacy"), lambda: self._on_kernelsu_legacy_patch_boot(None), make_bitmap_bundle(images.kernelsu_48, 16))
        self.patch_kernelsu_next_button = self.patch_button.AddFunction(_("Patch with KernelSU-Next"), lambda: self._on_kernelsu_next_patch_boot(None), make_bitmap_bundle(images.kernelsu_next_48, 16))
        self.patch_kernelsu_next_lkm_button = self.patch_button.AddFunction(_("Patch with KernelSU-Next LKM"), lambda: self._on_kernelsu_next_lkm_patch_boot(None), make_bitmap_bundle(images.kernelsu_next_48, 16))
        self.patch_sukisu_button = self.patch_button.AddFunction(_("Patch with SukiSU"), lambda: self._on_sukisu_patch_boot(None), make_bitmap_bundle(images.sukisu_48, 16))
        self.patch_sukisu_lkm_button = self.patch_button.AddFunction(_("Patch with SukiSU LKM"), lambda: self._on_sukisu_lkm_patch_boot(None), make_bitmap_bundle(images.sukisu_48, 16))
        self.patch_wild_ksu_button = self.patch_button.AddFunction(_("Patch with Wild_KSU"), lambda: self._on_wild_ksu_patch_boot(None), make_bitmap_bundle(images.wild_ksu_48, 16))
        self.patch_wild_ksu_lkm_button = self.patch_button.AddFunction(_("Patch with Wild_KSU LKM"), lambda: self._on_wild_ksu_lkm_patch_boot(None), make_bitmap_bundle(images.wild_ksu_48, 16))
        self.patch_bakasu_button = self.patch_button.AddFunction(_("Patch with BakaSU"), lambda: self._on_bakasu_patch_boot(None), make_bitmap_bundle(images.bakasu_48, 16))
        self.patch_bakasu_lkm_button = self.patch_button.AddFunction(_("Patch with BakaSU LKM"), lambda: self._on_bakasu_lkm_patch_boot(None), make_bitmap_bundle(images.bakasu_48, 16))
        self.patch_apatch_button = self.patch_button.AddFunction(_("Patch with APatch"), lambda: self._on_apatch_patch_boot(None), make_bitmap_bundle(images.apatch_48, 16), False)
        self.patch_apatch_manual_button = self.patch_button.AddFunction(_("Patch with APatch Alternate"), lambda: self._on_apatch_manual_patch_boot(None), make_bitmap_bundle(images.apatch_48, 16), False)
        # self.patch_custom_boot_button = self.patch_button.AddFunction(_("Patch custom boot/init_boot with Magisk"), lambda: self._on_patch_custom_boot(None), images.custom_patch_24.GetBitmap())
        #
        self.delete_boot_button = DropDownButton(parent=panel, id=wx.ID_ANY, bitmap=make_bitmap_bundle(images.delete_24, 20), label=_("Delete"), pos=wx.DefaultPosition, style=0)
        self.delete_boot_button.SetToolTip(_("Delete the selected item"))
        #
        self.add_boot_button = DropDownButton(parent=panel, id=wx.ID_ANY, bitmap=make_bitmap_bundle(images.add_24, 20), label=_("Add"), pos=wx.DefaultPosition, style=0)
        self.add_boot_button.SetToolTip(_("Add a new boot item"))
        self.add_boot_button.Disable()
        self.add_boot_button.Hide()
        #
        self.get_boot_info_button = DropDownButton(parent=panel, id=wx.ID_ANY, bitmap=make_bitmap_bundle(images.about_24, 20), label=_("Info"), pos=wx.DefaultPosition, style=0)
        self.get_boot_info_button.SetToolTip(_("Get information about the selected item"))
        self.get_boot_info_button.Hide()
        #
        self.live_boot_button = DropDownButton(parent=panel, id=wx.ID_ANY, bitmap=make_bitmap_bundle(images.boot_24, 20), label=_("Live Boot"), pos=wx.DefaultPosition, style=0)
        self.live_boot_button.SetToolTip(_("Live boot to the selected item"))
        #
        self.flash_boot_button = DropDownButton(parent=panel, id=wx.ID_ANY, bitmap=make_bitmap_bundle(images.flash_24, 20), label=_("Flash Boot"), pos=wx.DefaultPosition, style=0)
        self.flash_boot_button.SetToolTip(_("Flash just the selected item"))
        #
        boot_label_v_sizer = wx.BoxSizer(wx.VERTICAL)
        boot_label_v_sizer.Add(window=self.select_boot_label, flag=wx.ALL, border=0)
        boot_label_v_sizer.AddSpacer(dip(panel, 8))
        boot_label_v_sizer.Add(window=self.show_all_boot_checkBox, flag=wx.ALL, border=0)
        boot_label_v_sizer.AddSpacer(dip(panel, 8))
        boot_label_v_sizer.Add(window=self.selected_partition_label, flag=wx.ALL, border=0)
        boot_label_v_sizer.AddStretchSpacer(1)
        slot_root_sizer = wx.BoxSizer(orient=wx.HORIZONTAL)
        slot_root_sizer.Add(window=self.slot_image, proportion=0, flag=wx.ALL, border=0)
        slot_root_sizer.Add(window=self.rooted_image, proportion=0, flag=wx.ALL, border=0)
        slot_root_sizer.Add(window=self.rooted_with_image, proportion=0, flag=wx.ALL, border=0)
        boot_label_v_sizer.Add(slot_root_sizer, proportion=0, flag=wx.ALL, border=0)
        image_buttons_sizer = wx.BoxSizer(orient=wx.VERTICAL)
        btn_border = dip(panel, 3)
        btn_v_gap = dip(panel, 2)
        image_buttons_sizer.Add(self.patch_button, proportion=1, flag=wx.LEFT, border=btn_border)
        image_buttons_sizer.AddSpacer(btn_v_gap)
        image_buttons_sizer.Add(self.delete_boot_button, proportion=1, flag=wx.LEFT, border=btn_border)
        image_buttons_sizer.AddSpacer(btn_v_gap)
        image_buttons_sizer.Add(self.add_boot_button, proportion=1, flag=wx.LEFT, border=btn_border)
        image_buttons_sizer.Add(self.get_boot_info_button, proportion=1, flag=wx.LEFT, border=btn_border)
        image_buttons_sizer.Add(self.folders_button, proportion=1, flag=wx.LEFT, border=btn_border)
        image_buttons_sizer.AddSpacer(btn_v_gap)
        image_buttons_sizer.Add(self.live_boot_button, proportion=1, flag=wx.LEFT, border=btn_border)
        image_buttons_sizer.AddSpacer(btn_v_gap)
        image_buttons_sizer.Add(self.flash_boot_button, proportion=1, flag=wx.LEFT, border=btn_border)
        list_sizer = wx.BoxSizer(orient=wx.HORIZONTAL)
        list_sizer.Add(list_container if list_container is not None else self.list, proportion=1, flag=wx.ALL|wx.EXPAND)
        list_sizer.Add(image_buttons_sizer, proportion=0, flag=wx.ALL|wx.EXPAND)

        # 8th row widgets (Flash Mode)
        mode_label = wx.StaticText(panel, label=_("Flash Mode"))
        self.mode_sizer = wx.WrapSizer(orient=wx.HORIZONTAL)
        # _add_mode_radio_button(sizer, index, flash_mode, label, tooltip)
        _add_mode_radio_button(sizer=self.mode_sizer, index=0, flash_mode='keepData', label=_("Keep Data"), tooltip=_("Data will be kept intact."))
        _add_mode_radio_button(sizer=self.mode_sizer, index=1, flash_mode='wipeData', label=_("WIPE all data"), tooltip=_("CAUTION: This will wipe your data"))
        _add_mode_radio_button(sizer=self.mode_sizer, index=2, flash_mode='dryRun', label=_("Dry Run"), tooltip=_("Dry Run, no flashing will be done.\nThe phone will reboot to fastboot and then\nback to normal.\nThis is for testing."))
        _add_mode_radio_button(sizer=self.mode_sizer, index=3, flash_mode='OTA', label=_("Full OTA"), tooltip=_("Flash full OTA, and have the choice of flashing patched image(s)."))
        _add_mode_radio_button(sizer=self.mode_sizer, index=4, flash_mode='customFlash', label=_("Custom Flash"), tooltip=_("Custom Flash, Advanced option to flash a single file.\nThis will not flash the factory image.\nIt will flash the single selected file."))


        # 9th row widgets (custom flash)
        self.live_boot_radio_button = wx.RadioButton(parent=panel, id=wx.ID_ANY, label=_("Live Boot"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=wx.RB_GROUP)
        self.live_boot_radio_button.Enable(False)
        self.live_boot_radio_button.SetToolTip(_("Live Boot to selected boot / init_boot"))
        self.flash_radio_button = wx.RadioButton(parent=panel, id=wx.ID_ANY, label=_("Flash"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.flash_radio_button.SetValue(True)
        self.flash_radio_button.Enable(False)
        self.flash_radio_button.SetToolTip(_("Flashes the selected boot / init_boot"))
        custom_advanced_options_sizer = wx.BoxSizer(orient=wx.HORIZONTAL)
        custom_advanced_options_sizer.Add(window=self.live_boot_radio_button, proportion=0, flag=wx.ALL|wx.ALIGN_CENTER_VERTICAL, border=0)
        custom_advanced_options_sizer.Add(window=self.flash_radio_button, proportion=0, flag=wx.ALL|wx.ALIGN_CENTER_VERTICAL, border=0)
        # 2nd column
        # https://android.googlesource.com/platform/system/core/+/refs/heads/master/fastboot/fastboot.cpp#144
        image_choices = [ "boot", "init_boot", "bootloader", "cache", "dtbo", "dts", "odm", "odm_dlkm", "product", "pvmfw", "radio", "recovery", "super", "super_empty", "system", "system_dlkm", "system_ext", "system_other", "userdata", "vbmeta", "vbmeta_system", "vbmeta_vendor", "vendor", "vendor_boot", "vendor_dlkm", "vendor_kernel_boot", "vendor_other", "image", "SIDELOAD" ]
        self.image_choice = NoScrollChoice(parent=panel, id=wx.ID_ANY, pos=wx.DefaultPosition, size=wx.DefaultSize, choices=image_choices, style=0)
        self.image_choice.SetSelection(-1)
        self.image_file_picker = ResizableButtonFilePickerCtrl(
            parent=panel,
            id=wx.ID_ANY,
            message=_("Select a file"),
            wildcard="Flashable files (*.img;*.zip)|*.img;*.zip",
            style=wx.FLP_USE_TEXTCTRL,
            button_label=_("Browse")
        )
        self.image_file_picker.SetMinSize(dip_size(panel, 120, -1))
        self.paste_selection = make_icon_button(parent=panel, id=wx.ID_ANY, bitmap=make_bitmap_bundle(images.paste_24, 20))
        self.paste_selection.SetToolTip(_("Depending on the flash selection, paste the appropriate path as custom image."))
        custom_flash_sizer = wx.BoxSizer(orient=wx.HORIZONTAL)
        custom_flash_sizer.Add(window=self.image_choice, proportion=0, flag=wx.ALL|wx.ALIGN_CENTER_VERTICAL, border=btn_border)
        custom_flash_sizer.Add(window=self.paste_selection, flag=wx.RIGHT|wx.ALIGN_CENTER_VERTICAL, border=btn_border)
        custom_flash_sizer.Add(window=self.image_file_picker, proportion=1, flag=wx.ALL|wx.ALIGN_CENTER_VERTICAL, border=0)


        # 10th row widgets, Flash options
        self.advanced_options_label = wx.StaticText(parent=panel, id=wx.ID_ANY, label=_("Flash Options"))
        self.flash_to_inactive_slot_checkBox = wx.CheckBox(parent=panel, id=wx.ID_ANY, label=_("Flash to inactive slot"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.flash_to_inactive_slot_checkBox.SetToolTip(_("This option when checked will flash to the alternate slot (inactive).\nKeeping the current slot intact."))
        self.flash_both_slots_checkBox = wx.CheckBox(parent=panel, id=wx.ID_ANY, label=_("Flash to both slots"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.flash_both_slots_checkBox.SetToolTip(_("This option when checked will flash to both slots."))
        self.disable_verity_checkBox = wx.CheckBox(parent=panel, id=wx.ID_ANY, label=_("Disable Verity"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.disable_verity_checkBox.SetToolTip(_("Disables Verity"))
        self.disable_verification_checkBox = wx.CheckBox(parent=panel, id=wx.ID_ANY, label=_("Disable Verification"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.disable_verification_checkBox.SetToolTip(_("Disables Verification"))
        self.fastboot_force_checkBox = wx.CheckBox(parent=panel, id=wx.ID_ANY, label=_("Force"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.fastboot_force_checkBox.SetToolTip(_("Force a flash operation that may be unsafe (will wipe your data)"))
        self.fastboot_verbose_checkBox = wx.CheckBox(parent=panel, id=wx.ID_ANY, label=_("Verbose"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.fastboot_verbose_checkBox.SetToolTip(_("Set fastboot option to verbose"))
        self.temporary_root_checkBox = wx.CheckBox(parent=panel, id=wx.ID_ANY, label=_("Temporary Root"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.temporary_root_checkBox.SetToolTip(_("This option when enabled will not flash patched boot\nInstead it will flash unpatched boot.img, but boot to Live Patched boot\nHandy to test if Magisk will cause a bootloop.\n\nPlease be aware that this temporary root will not survive a subsequent reboot.\nIf you want to make this permanent, just Flash Boot the patched boot image."))
        self.no_reboot_checkBox = wx.CheckBox(parent=panel, id=wx.ID_ANY, label=_("No reboot"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.no_reboot_checkBox.SetToolTip(_("Do not reboot after flashing\nThis is useful if you want to perform other actions before reboot."))
        self.wipe_checkBox = wx.CheckBox(parent=panel, id=wx.ID_ANY, label=_("Wipe"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.wipe_checkBox.SetToolTip(_("This will invoke data wipe operation at the end of custom flashing.\nOne use case would be when disabling verification for the first time."))
        self.advanced_options_sizer = wx.WrapSizer(orient=wx.HORIZONTAL)
        opt_border = dip(panel, 3)
        self.advanced_options_sizer.Add(window=self.flash_to_inactive_slot_checkBox, flag=wx.RIGHT|wx.TOP|wx.BOTTOM|wx.ALIGN_CENTER_VERTICAL, border=opt_border)
        self.advanced_options_sizer.Add(window=self.flash_both_slots_checkBox, proportion=0, flag=wx.RIGHT|wx.TOP|wx.BOTTOM|wx.ALIGN_CENTER_VERTICAL, border=opt_border)
        self.advanced_options_sizer.Add(window=self.disable_verity_checkBox, proportion=0, flag=wx.RIGHT|wx.TOP|wx.BOTTOM|wx.ALIGN_CENTER_VERTICAL, border=opt_border)
        self.advanced_options_sizer.Add(window=self.disable_verification_checkBox, proportion=0, flag=wx.RIGHT|wx.TOP|wx.BOTTOM|wx.ALIGN_CENTER_VERTICAL, border=opt_border)
        self.advanced_options_sizer.Add(window=self.fastboot_force_checkBox, proportion=0, flag=wx.RIGHT|wx.TOP|wx.BOTTOM|wx.ALIGN_CENTER_VERTICAL, border=opt_border)
        self.advanced_options_sizer.Add(window=self.fastboot_verbose_checkBox, proportion=0, flag=wx.RIGHT|wx.TOP|wx.BOTTOM|wx.ALIGN_CENTER_VERTICAL, border=opt_border)
        self.advanced_options_sizer.Add(window=self.temporary_root_checkBox, proportion=0, flag=wx.RIGHT|wx.TOP|wx.BOTTOM|wx.ALIGN_CENTER_VERTICAL, border=opt_border)
        self.advanced_options_sizer.Add(window=self.no_reboot_checkBox, proportion=0, flag=wx.RIGHT|wx.TOP|wx.BOTTOM|wx.ALIGN_CENTER_VERTICAL, border=opt_border)
        self.advanced_options_sizer.Add(window=self.wipe_checkBox, proportion=0, flag=wx.RIGHT|wx.TOP|wx.BOTTOM|wx.ALIGN_CENTER_VERTICAL, border=opt_border)

        # 11th row widgets, Flash button
        self.flash_button = make_button(parent=panel, id=-1, label=_("Flash Device"), pos=wx.DefaultPosition, size=dip_size(panel, -1, 40), variant="primary", center_content=True)
        self.flash_button.SetMinSize(dip_size(panel, -1, 40))
        self.flash_button.SetFont(get_bold_font(panel))
        self.flash_button.SetToolTip(_("Flashes the selected device with chosen flash options."))
        self.flash_button.SetBitmap(make_bitmap_bundle(images.flash_32, 24))
        self.flash_button.SetBitmapMargins(dip_size(panel, 4, 0))
        self.flash_button.Disable()

        # 12th row widgets, console
        console_label = wx.StaticText(parent=panel, id=wx.ID_ANY, label=_("Console"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.spinner = wx.ActivityIndicator(panel, -1, size=dip_size(panel, 48, 48), style=0)
        self.spinner.SetMinSize(dip_size(panel, 48, 48))
        self.spinner_label = wx.StaticText(parent=panel, id=wx.ID_ANY, label=_("Please be patient ..."), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.spinner_label.SetForegroundColour(theme.get_error_colour())
        self.spinner_label.SetFont(get_bold_font(panel))
        self.support_button = make_button(parent=panel, id=wx.ID_ANY, label=_("Support"), size=dip_size(panel, -1, 30), style=0)
        self.support_button.SetMinSize(dip_size(panel, -1, 30))
        self.support_button.SetBitmap(make_bitmap_bundle(images.support_24, 20))
        self.support_button.SetBitmapMargins(dip_size(panel, 8, -1))
        self.support_button.SetToolTip(_("Create encrypted and optionally sanitized support.zip file\nWhen sanitized all sensitive data is redacted.\n\nThis file is absolutely required when asking for help."))
        console_v_sizer = wx.BoxSizer(orient=wx.VERTICAL)
        console_v_sizer.Add(console_label, flag=wx.ALL, border=0)
        console_v_sizer.AddSpacer(dip(panel, 8))
        console_v_sizer.Add(self.spinner, flag=wx.LEFT, border=dip(panel, 8))
        console_v_sizer.AddSpacer(dip(panel, 8))
        console_v_sizer.Add(self.spinner_label, flag=wx.ALL, border=0)
        console_v_sizer.Add((0, 0), proportion=1, flag=wx.EXPAND, border=0)
        console_v_sizer.Add(self.support_button, proportion=0, flag=wx.ALL|wx.EXPAND, border=0)
        if use_modern_buttons():
            console_container = ModernSurfaceFrame(panel, field=False, bg_colour=theme.get_console_colours()[0])
            console_parent = console_container
            console_style = wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2 | wx.TE_NOHIDESEL | wx.BORDER_NONE
        else:
            console_container = None
            console_parent = panel
            console_style = wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2 | wx.TE_NOHIDESEL
        self.console_ctrl = wx.TextCtrl(parent=console_parent, id=wx.ID_ANY, style=console_style, pos=wx.DefaultPosition, size=wx.DefaultSize)
        self.console_ctrl.SetMinSize(dip_size(panel, 120, 120))
        if console_container is not None:
            console_container.set_child(self.console_ctrl)
        set_console_widget(self.console_ctrl)
        if not self.config.customize_font:
            self.spinner_label.SetFont(get_bold_font(panel))
            self.console_ctrl.SetFont(get_mono_font(panel))
        theme.apply_console_style(self.console_ctrl)

        # 13th row widgets, debug and clear button
        self.verbose_checkBox = wx.CheckBox(parent=panel, id=wx.ID_ANY, label=_("Debug"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.verbose_checkBox.SetToolTip(_("Enable Debug Messages in the console."))
        clear_button = make_button(parent=panel, id=-1, label=_("Clear Console"), pos=wx.DefaultPosition)

        # add the rows to flexgrid
        row_b = dip(panel, 4)
        fgs1.AddMany([
                    (platform_tools_label_sizer, 0, wx.EXPAND|wx.ALIGN_CENTER_VERTICAL, 0), (self.sdk_sizer, 1, wx.EXPAND|wx.ALIGN_CENTER_VERTICAL),
                    (adb_label_sizer, 0, wx.EXPAND|wx.ALIGN_CENTER_VERTICAL, 0), (device_sizer, 1, wx.EXPAND|wx.ALIGN_CENTER_VERTICAL),
                    # removed
                    # (wx.StaticText(panel, label="")), (wx.StaticText(panel, label="")),
                    (firmware_label_sizer, 0, wx.EXPAND|wx.ALIGN_CENTER_VERTICAL, row_b), (self.firmware_sizer, 1, wx.EXPAND|wx.ALIGN_CENTER_VERTICAL),
                    (self.custom_rom_checkbox, 0, wx.EXPAND|wx.ALIGN_CENTER_VERTICAL, row_b), (custom_rom_sizer, 1, wx.EXPAND|wx.ALIGN_CENTER_VERTICAL),
                    (boot_label_v_sizer, 0, wx.EXPAND), (list_sizer, 1, wx.EXPAND|wx.ALIGN_CENTER_VERTICAL),
                    # (wx.StaticText(panel, label="")), (wx.StaticText(panel, label="")),
                    (mode_label, 0, wx.EXPAND|wx.ALIGN_CENTER_VERTICAL, row_b), (self.mode_sizer, 1, wx.EXPAND|wx.ALIGN_CENTER_VERTICAL),
                    (custom_advanced_options_sizer, 0, wx.EXPAND|wx.ALIGN_CENTER_VERTICAL, row_b), (custom_flash_sizer, 1, wx.EXPAND|wx.ALIGN_CENTER_VERTICAL),
                    (self.advanced_options_label, 0, wx.EXPAND|wx.ALIGN_CENTER_VERTICAL, row_b), (self.advanced_options_sizer, 1, wx.EXPAND),
                    (wx.StaticText(panel, label="")), (self.flash_button, 1, wx.EXPAND),
                    # (wx.StaticText(panel, label="")), (wx.StaticText(panel, label="")),
                    (console_v_sizer, 0, wx.EXPAND), (console_container if console_container is not None else self.console_ctrl, 1, wx.EXPAND),
                    (self.verbose_checkBox), (clear_button, 1, wx.EXPAND)
        ])

        # this makes the second column expandable (index starts at 0)
        fgs1.AddGrowableCol(1, 1)

        row_count = fgs1.EffectiveRowsCount
        # this makes the console row expandable (index starts at 0)
        fgs1.AddGrowableRow(row_count - 2, 1)

        # add flexgrid to vbox
        vbox.Add(fgs1, proportion=1, flag=wx.ALL | wx.EXPAND, border=dip(panel, 8))

        # set the panel (vertical scrolling only when viewport is shorter than content)
        panel.SetSizer(vbox)
        self._arrange_frame_layout()

        # Connect Events
        self.device_choice.Bind(wx.EVT_COMBOBOX, self._on_select_device)
        self.scan_button.Bind(wx.EVT_BUTTON, self._on_scan)
        self.scan_all_button.Bind(wx.EVT_BUTTON, self._on_scan_all_devices)
        self.firmware_picker.Bind(wx.EVT_FILEPICKER_CHANGED, self._on_select_firmware)
        self.platform_tools_picker.Bind(wx.EVT_DIRPICKER_CHANGED, self._on_select_platform_tools)
        self.device_label.Bind(wx.EVT_LEFT_DCLICK, self._on_adb_kill_server)
        self.sdk_link.Bind(wx.EVT_BUTTON, self._open_sdk_link)
        self.wifi_adb.Bind(wx.EVT_BUTTON, self._on_wifi_manager)
        self.custom_rom_checkbox.Bind(wx.EVT_CHECKBOX, self._on_custom_rom)
        self.custom_rom.Bind(wx.EVT_FILEPICKER_CHANGED, self._on_select_custom_rom)
        self.disable_verification_checkBox.Bind(wx.EVT_CHECKBOX, self._on_disable_verification)
        self.flash_both_slots_checkBox.Bind(wx.EVT_CHECKBOX, self._on_flash_both_slots)
        self.flash_to_inactive_slot_checkBox.Bind(wx.EVT_CHECKBOX, self._on_flash_to_inactive_slot)
        self.no_reboot_checkBox.Bind(wx.EVT_CHECKBOX, self._on_no_reboot)
        self.wipe_checkBox.Bind(wx.EVT_CHECKBOX, self._on_wipe)
        self.disable_verity_checkBox.Bind(wx.EVT_CHECKBOX, self._on_disable_verity)
        self.fastboot_force_checkBox.Bind(wx.EVT_CHECKBOX, self._on_fastboot_force)
        self.fastboot_verbose_checkBox.Bind(wx.EVT_CHECKBOX, self._on_fastboot_verbose)
        self.temporary_root_checkBox.Bind(wx.EVT_CHECKBOX, self._on_temporary_root)
        self.flash_button.Bind(wx.EVT_BUTTON, self._on_flash)
        self.verbose_checkBox.Bind(wx.EVT_CHECKBOX, self._on_verbose)
        clear_button.Bind(wx.EVT_BUTTON, self._on_clear)
        self.image_file_picker.Bind(wx.EVT_FILEPICKER_CHANGED, self._on_image_select)
        self.image_choice.Bind(wx.EVT_CHOICE, self._on_image_choice)
        self.list.Bind(wx.EVT_LEFT_DOWN, self._on_boot_selected)
        self.delete_boot_button.Bind(wx.EVT_BUTTON, self._on_delete_boot)
        self.add_boot_button.Bind(wx.EVT_BUTTON, self._on_add_boot)
        self.get_boot_info_button.Bind(wx.EVT_BUTTON, self._on_get_boot_info)
        self.live_boot_button.Bind(wx.EVT_BUTTON, self._on_live_boot)
        self.flash_boot_button.Bind(wx.EVT_BUTTON, self._on_flash_boot)
        self.process_firmware.Bind(wx.EVT_BUTTON, self._on_process_firmware)
        self.process_rom.Bind(wx.EVT_BUTTON, self._on_process_rom)
        self.show_all_boot_checkBox.Bind(wx.EVT_CHECKBOX, self._on_show_all_boot)
        self.paste_selection.Bind(wx.EVT_BUTTON, self._on_paste_selection)
        self.support_button.Bind(wx.EVT_BUTTON, self._on_support_zip)
        self.list.Bind(wx.EVT_LIST_COL_CLICK, self.OnColClick)
        self.Bind(wx.EVT_CLOSE, self._on_close)
        self.Bind(wx.EVT_SIZE, self._on_resize)
        self.Bind(wx.EVT_MOVE_END, self._on_move_end)
        self.Bind(wx.EVT_BUTTON, self._on_show_device_download, self.firmware_button)
        if hasattr(wx, "EVT_DPI_CHANGED"):
            self.Bind(wx.EVT_DPI_CHANGED, self._on_dpi_changed)

        self._uniform_width_controls = [
            {'control': self.platform_tools_picker, 'type': 'picker'},
            {'control': self.scan_button, 'type': 'button'},
            {'control': self.scan_all_button, 'type': 'button'},
            {'control': self.firmware_picker, 'type': 'filepickercombo'},
            {'control': self.process_firmware, 'type': 'button'},
            {'control': self.custom_rom, 'type': 'filepickercombo'},
            {'control': self.process_rom, 'type': 'button'},
            {'control': self.patch_button, 'type': 'button'},
            {'control': self.delete_boot_button, 'type': 'button'},
            {'control': self.folders_button, 'type': 'button'},
            {'control': self.live_boot_button, 'type': 'button'},
            {'control': self.flash_boot_button, 'type': 'button'},
            {'control': self.image_file_picker, 'type': 'picker'}
        ]
        self._update_uniform_button_widths()

        # Update UI
        self.Layout()

    # -----------------------------------------------
    #             _rebuild_boot_image_list
    # -----------------------------------------------
    def _rebuild_boot_image_list(self):
        sources = [
            images.magisk_48,
            images.apatch_48,
            images.kernelsu_next_48,
            images.kernelsu_48,
            images.sukisu_48,
            images.wild_ksu_48,
            images.bakasu_48,
            images.magisk_special_48,
        ]
        self.il, idxs = create_scaled_image_list(self.list, sources, dip_icon_size=16)
        (
            self.idx_magisk,
            self.idx_apatch,
            self.idx_kernelsu_next,
            self.idx_kernelsu,
            self.idx_sukisu,
            self.idx_wild_ksu,
            self.idx_bakasu,
            self.idx_magisk_special,
        ) = idxs
        self.list.SetImageList(self.il, wx.IMAGE_LIST_SMALL)

    # -----------------------------------------------
    #          _update_uniform_button_widths
    # -----------------------------------------------
    def _update_uniform_button_widths(self):
        controls = getattr(self, '_uniform_width_controls', None)
        if not controls:
            return
        button_widths = []
        for item in controls:
            ctrl = item['control']
            if item['type'] == 'button':
                ctrl.SetMinSize(wx.DefaultSize)
                ctrl.InvalidateBestSize()
                button_widths.append(ctrl.GetBestSize().width)
            elif item['type'] in ('picker', 'filepickercombo') and ctrl.GetPickerCtrl():
                picker = ctrl.GetPickerCtrl()
                picker.SetMinSize(wx.DefaultSize)
                picker.InvalidateBestSize()
                button_widths.append(picker.GetBestSize().width)
        max_width = max(button_widths) if button_widths else dip(self, 100)
        for item in controls:
            if item['type'] == 'button':
                item['control'].SetMinSize(wx.Size(max_width, -1))
            elif item['type'] in ('picker', 'filepickercombo'):
                item['control'].SetButtonWidth(max_width)


    # -----------------------------------------------
    #                  update_google_images_menu
    # -----------------------------------------------
    def update_google_images_menu(self, update_icons_only=False):
        try:
            if not getattr(self, '_google_images_menu_built', False):
                update_icons_only = False
            if update_icons_only and isinstance(self.google_images_menu, GoogleImagesMenu):
                self.google_images_menu.update_for_device(notify=True)
            else:
                if isinstance(self.google_images_menu, GoogleImagesMenu):
                    self.google_images_menu.reset_menu_id()
                menu_index = self.menuBar.FindMenu(_("&Google Images"))
                if menu_index is not None and menu_index != -1:
                    self.menuBar.Remove(menu_index)
                    self.google_images_menu = GoogleImagesMenu(self)
                    self._google_images_menu_built = True
                    self.menuBar.Insert(menu_index, self.google_images_menu, _("&Google Images"))
                else:
                    print(f"❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Couldn't find Google Images Menu")
            self.Refresh()
            self.Update()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while updating Google Images Menu")
            traceback.print_exc()


# ============================================================================
#                               Class MySplashScreen
# ============================================================================
class MySplashScreen(adv.SplashScreen):
    def __init__(self):
        splash_img = images.Splash_dark.GetImage()
        area = get_display_client_area()
        max_w = max(320, int(area.width * 0.55))
        max_h = max(200, int(area.height * 0.55))
        orig_w, orig_h = splash_img.GetWidth(), splash_img.GetHeight()
        # Scale splash proportionally: shrink on tiny screens, scale up modestly on high-DPI
        scale = min(max_w / float(orig_w), max_h / float(orig_h))
        if scale < 1.0:
            splash_bmp = wx.Bitmap(
                splash_img.Scale(
                    max(1, int(round(orig_w * scale))),
                    max(1, int(round(orig_h * scale))),
                    wx.IMAGE_QUALITY_HIGH,
                )
            )
        else:
            splash_bmp = wx.Bitmap(splash_img)
        adv.SplashScreen.__init__(self, splash_bmp, adv.SPLASH_CENTRE_ON_SCREEN | adv.SPLASH_TIMEOUT, 20000, None, -1, wx.DefaultPosition, wx.DefaultSize, wx.NO_BORDER)
        self.Bind(wx.EVT_CLOSE, self._on_close)
        self.__fc = wx.CallLater(1000, self._show_main)

    def _on_close(self, evt):
        # Make sure the default handler runs too so this window gets
        # destroyed
        evt.Skip()
        self.Hide()

        # if the timer is still running then go ahead and show the
        # main frame now
        if self.__fc.IsRunning():
            self.__fc.Stop()
            self._show_main()

    def _show_main(self):
        frame = PixelFlasher(None, "PixelFlasher")
        if getattr(frame, '_pf_restart_pending', False):
            with contextlib.suppress(Exception):
                self.Hide()
            return
        frame.Show()
        with contextlib.suppress(Exception):
            self.Hide()
        if self.__fc.IsRunning():
            self.Raise()


# ============================================================================
#                               Class App
# ============================================================================
class App(wx.App, InspectionMixin):
    def __init__(self, global_args, *args, **kwargs):
        self.global_args = global_args
        super(App, self).__init__(*args, **kwargs)

    def OnInit(self):
        # see https://discuss.wxpython.org/t/wxpython4-1-1-python3-8-locale-wxassertionerror/35168
        self.ResetLocale()
        wx.SystemOptions.SetOption("mac.window-plain-transition", 1)
        self.SetAppName("PixelFlasher")
        print(f"global_args.config: {self.global_args.config}")

        if self.global_args.config:
            init_config_path(self.global_args.config)
        else:
            init_config_path()

        # Apply saved theme (System / Light / Dark) BEFORE creating any windows
        saved_theme = theme.read_saved_theme(get_config_file_path())
        theme.apply_app_theme(self, saved_theme)

        t = f"{datetime.now():%Y-%m-%d_%Hh%Mm%Ss}"
        pumlfile = os.path.join(get_config_path(), 'puml', f"PixelFlasher_{t}.puml")
        set_pumlfile(pumlfile)
        puml(f"@startuml {t}\nscale 2\nstart\n", False, "w")
        puml("<style>\n  note {\n    FontName Courier\n    FontSize 10\n  }\n</style>\n")

        if inspector:
            frame = PixelFlasher(None, "PixelFlasher")
            # frame.SetClientSize(frame.FromDIP(wx.Size(MAIN_WIDTH, MAIN_HEIGHT)))
            # frame.SetClientSize(wx.Size(MAIN_WIDTH, MAIN_HEIGHT))
            frame.Show()
        else:
            # Create and show the splash screen.  It will then create and
            # show the main frame when it is time to do so.  Normally when
            # using a SplashScreen you would create it, show it and then
            # continue on with the application's initialization, finally
            # creating and showing the main application window(s).  In
            # this case we have nothing else to do so we'll delay showing
            # the main frame until later (see ShowMain above) so the users
            # can see the SplashScreen effect.
            #
            splash = MySplashScreen()
            splash.Show()
        return True


# ============================================================================
#                               Class GlobalArgs
# ============================================================================
class GlobalArgs():
    pass


# ============================================================================
#                               Function parse_arguments
# ============================================================================
def parse_arguments():
    # sourcery skip: inline-immediately-returned-variable
    parser = argparse.ArgumentParser(description="Process command-line arguments")
    parser.add_argument("-c", "--config", help="Path to the configuration file")
    parser.add_argument("-l", "--console", action="store_true", help="Log to console as well")
    parser.add_argument("-lc", "--console-only", action="store_true", help="Log to console only")
    args  = parser.parse_args()
    return args


# ============================================================================
#                               Function ask
# ============================================================================
def ask(parent=None, message='', default_value=''):
    dlg = wx.TextEntryDialog(parent, message, value=default_value)
    dlg.ShowModal()
    result = dlg.GetValue()
    dlg.Destroy()
    return result


# ============================================================================
#                               Function Main
# ============================================================================
def main():
    # Parse the command-line arguments and store them in the global object
    global global_args
    try:
        global_args = parse_arguments()
    except SystemExit:
        # Handle the case where parsing arguments fails
        print("Failed to parse command-line arguments.")
        return

    app = App(global_args, False)
    if inspector:
        InspectionTool().Show()

    app.MainLoop()


# ---------------------------------------------------------------------------
if __name__ == '__main__':
    __name__ = 'Main'
    main()
