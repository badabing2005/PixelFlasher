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

import wx
import images as images
import webbrowser
import sys
from typing import Any, Optional
from runtime import *
from constants import *
from config import DEFAULT_ROOTING_APP_PACKAGES
from i18n import _
import theme
from ui_scaling import (
    dip,
    dip_size,
    make_bitmap_bundle,
    attach_window_geometry,
    use_modern_buttons,
    ModernSurfaceFrame,
    make_button,
    make_icon_button,
    make_divider,
    make_text_ctrl,
    make_search_ctrl,
)
from custom_controls import ResizableButtonFilePickerCtrl, NoScrollChoice, NoScrollComboBox


# ============================================================================
#                               Class AdvancedSettings
# ============================================================================
class AdvancedSettings(wx.Dialog):
    def __init__(self, parent, *args, **kwargs):
        wx.Dialog.__init__(self, parent, *args, **kwargs, style=wx.DEFAULT_DIALOG_STYLE|wx.RESIZE_BORDER)

        self.SetTitle(_("Advanced Configuration Settings"))

        # Top Part:
        top_panel = wx.Panel(self)
        top_sizer = wx.BoxSizer(wx.VERTICAL)

        # advanced options
        advanced_options_sizer = wx.BoxSizer(wx.HORIZONTAL)
        self.advanced_options_checkbox = wx.CheckBox(parent=top_panel, id=wx.ID_ANY, label=_("Enable Advanced Options (only enable this if you know what you're doing)"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.advanced_options_checkbox.SetToolTip(_("Expert mode"))
        advanced_options_sizer.Add(self.advanced_options_checkbox, proportion=0, flag=wx.ALL, border=5)
        top_sizer.Add(advanced_options_sizer, proportion=0, flag=wx.EXPAND, border=5)

        # static line
        staticline = make_divider(top_panel, wx.LI_HORIZONTAL)
        top_sizer.Add(staticline, proportion=0, flag=wx.EXPAND | wx.TOP | wx.BOTTOM, border=dip(top_panel, 3))

        top_panel.SetSizer(top_sizer)

        # Middle Part: Scrolled panel with widgets
        scrolled_panel = wx.ScrolledWindow(self, style=wx.VSCROLL | wx.HSCROLL)
        middle_sizer = wx.BoxSizer(wx.VERTICAL)

        fgs1 = wx.FlexGridSizer(cols=2, vgap=5, hgap=10)
        # this makes the second column expandable (index starts at 0)
        fgs1.AddGrowableCol(1, 1)

        self.rooting_app_package_names = {
            'magisk': _("Magisk Package Name"),
            'kernelsu': _("KernelSU Package Name"),
            'ksu_next': _("KernelSU-Next Package Name"),
            'sukisu': _("SukiSU Package Name"),
            'wild_ksu': _("Wild_KSU Package Name"),
            'bakasu': _("BakaSU Package Name"),
            'apatch': _("APatch Package Name"),
            'apatch_next': _("APatch Next Package Name")
        }
        self.rooting_app_package_controls = {}
        self.rooting_app_package_labels = {}
        self.rooting_app_package_sizers = {}
        for package_key, package_label in self.rooting_app_package_names.items():
            label = wx.StaticText(parent=scrolled_panel, label=package_label)
            package_control = make_text_ctrl(parent=scrolled_panel, id=wx.ID_ANY, size=wx.Size(-1, -1))
            package_control.SetToolTip(_("Set the package name used to detect this rooting app."))
            reset_button = make_icon_button(parent=scrolled_panel, id=wx.ID_ANY, bitmap=make_bitmap_bundle(images.scan_24, 20))
            reset_button.SetToolTip(_("Reset package name to default: %s") % DEFAULT_ROOTING_APP_PACKAGES[package_key])
            reset_button.Bind(wx.EVT_BUTTON, lambda event, key=package_key, control=package_control: control.SetValue(DEFAULT_ROOTING_APP_PACKAGES[key]))
            package_sizer = wx.BoxSizer(orient=wx.HORIZONTAL)
            package_sizer.Add(package_control, proportion=1, flag=wx.ALL|wx.ALIGN_CENTER_VERTICAL, border=0)
            package_sizer.Add(reset_button, proportion=0, flag=wx.LEFT|wx.ALIGN_CENTER_VERTICAL, border=5)
            self.rooting_app_package_controls[package_key] = package_control
            self.rooting_app_package_labels[package_key] = label
            self.rooting_app_package_sizers[package_key] = package_sizer

        # only add if we're on linux
        file_explorer_label = None
        file_explorer_sizer = None
        shell_label = None
        shell_sizer = None
        if sys.platform.startswith("linux"):
            # Linux File Explorer
            file_explorer_label = wx.StaticText(scrolled_panel, label=_("Linux File Explorer:"))
            self.file_explorer = wx.TextCtrl(scrolled_panel, -1, size=dip_size(scrolled_panel, 260, -1))
            self.file_explorer.SetToolTip(_("Set full path to File Explorer.\nDefault: Nautilus"))
            file_explorer_sizer = wx.BoxSizer(orient=wx.HORIZONTAL)
            file_explorer_sizer.Add(self.file_explorer, proportion=1, flag=wx.EXPAND)

            # Linux Shell
            shell_label = wx.StaticText(parent=scrolled_panel, label=_("Linux Shell:"))
            self.shell = wx.TextCtrl(parent=scrolled_panel, id=wx.ID_ANY, size=dip_size(scrolled_panel, 260, -1))
            self.shell.SetToolTip(_("Set full path to Linux Shell.\nDefault: gnome-terminal"))
            shell_sizer = wx.BoxSizer(orient=wx.HORIZONTAL)
            shell_sizer.Add(self.shell, proportion=1, flag=wx.EXPAND)

        # only add if we're on macOS
        macos_terminal_label = None
        macos_terminal_sizer = None
        self.macos_terminal: Optional[NoScrollComboBox] = None
        if sys.platform == "darwin":
            macos_terminal_label = wx.StaticText(parent=scrolled_panel, label=_("macOS Terminal:"))
            self.macos_terminal = NoScrollComboBox(
                parent=scrolled_panel,
                id=wx.ID_ANY,
                choices=MACOS_TERMINAL_PRESETS,
                size=dip_size(scrolled_panel, 260, -1),
                style=wx.CB_DROPDOWN,
            )
            self.macos_terminal.SetToolTip(_(
                "Select or enter the macOS terminal app used for adb shell, logcat, scrcpy, and opening shells.\n"
                "Default: Terminal\n"
                "Presets: Terminal, iTerm2, Ghostty, Kitty, Alacritty, WezTerm, Warp.\n"
                "You can also enter a .app path, a CLI binary path, or a custom command template using {script} (and optionally {dir})."
            ))
            macos_terminal_browse_btn = make_button(parent=scrolled_panel, id=wx.ID_ANY, label=_("Browse"))
            macos_terminal_browse_btn.SetToolTip(_("Browse for a terminal application (.app) or executable"))
            macos_terminal_browse_btn.Bind(wx.EVT_BUTTON, self._on_browse_macos_terminal)
            macos_terminal_sizer = wx.BoxSizer(orient=wx.HORIZONTAL)
            macos_terminal_sizer.Add(self.macos_terminal, proportion=1, flag=wx.ALIGN_CENTER_VERTICAL)
            macos_terminal_sizer.Add(macos_terminal_browse_btn, proportion=0, flag=wx.LEFT | wx.ALIGN_CENTER_VERTICAL, border=5)

        # Offer Patch methods
        self.patch_methods_checkbox = wx.CheckBox(parent=scrolled_panel, id=wx.ID_ANY, label=_("Offer Patch Methods"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.patch_methods_checkbox.SetToolTip(_("When patching the choice of method is presented."))
        self.recovery_patch_checkbox = wx.CheckBox(parent=scrolled_panel, id=wx.ID_ANY, label=_("Patching Recovery Partition"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.recovery_patch_checkbox.SetToolTip(_("Enabling this will show an option to patch a recovery partition.\nThis should be kept disabled unless you have an old device.\n(most A-only devices launched with Android 9, legacy SAR)"))
        self.keep_temp_files_checkbox = wx.CheckBox(parent=scrolled_panel, id=wx.ID_ANY, label=_("Keep Temp Files"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.keep_temp_files_checkbox.SetToolTip(_("Enabling this will keep temporary files used for patching.\nThis is useful for debugging purposes.\nIt is recommended to keep this disabled."))

        # Use Busybox Shell
        self.use_busybox_shell_checkbox = wx.CheckBox(parent=scrolled_panel, id=wx.ID_ANY, label=_("Use Busybox Shell"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.use_busybox_shell_checkbox.SetToolTip(_("When creating a patch, if this is checked, busybox ash will be used as shell."))

        # Enable Low Memory
        self.low_mem_checkbox = wx.CheckBox(parent=scrolled_panel, id=wx.ID_ANY, label=_("System has low memory"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.low_mem_checkbox.SetToolTip(_("Use this option to sacrifice speed in favor of memory."))

        # Extra img extraction
        self.extra_img_extracts_checkbox = wx.CheckBox(parent=scrolled_panel, id=wx.ID_ANY, label=_("Extra img extraction"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.extra_img_extracts_checkbox.SetToolTip(_("When checked and available in payload.bin\nAlso extract vendor_boot.img, vendor_kernel_boot.img, dtbo.img, super_empty.img"))

        # Show Notifications
        self.show_notifications_checkbox = wx.CheckBox(parent=scrolled_panel, id=wx.ID_ANY, label=_("Show notifications"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.show_notifications_checkbox.SetToolTip(_("When checked PixelFlasher will display system toast notifications."))

        # Always Create boot.tar
        self.create_boot_tar_checkbox = wx.CheckBox(parent=scrolled_panel, id=wx.ID_ANY, label=_("Always create boot.tar"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.create_boot_tar_checkbox.SetToolTip(_("When checked, PixelFlasher always creates boot.tar of the patched boot file.\nIf unchecked, only for Samsung firmware boot.tar will be created."))
        self.create_boot_tar_checkbox.Disable()

        # Check for updates options
        self.check_for_update_checkbox = wx.CheckBox(parent=scrolled_panel, id=wx.ID_ANY, label=_("Check for updates"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.check_for_update_checkbox.SetToolTip(_("Checks for available updates on startup"))

        # Check for Minimum Disk space option
        self.check_for_disk_space_checkbox = wx.CheckBox(parent=scrolled_panel, id=wx.ID_ANY, label=_("Check for Minimum Disk (5Gb)"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.check_for_disk_space_checkbox.SetToolTip(_("Enforces minimum disk space of 5 Gb to allow flashing.\nThis avoids storage related issues."))

        # Check for Bootloader unlocked option
        self.check_for_bootloader_unlocked_checkbox = wx.CheckBox(parent=scrolled_panel, id=wx.ID_ANY, label=_("Check for bootloader unlocked"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.check_for_bootloader_unlocked_checkbox.SetToolTip(_("Checks to make sure bootloader is unlocked before flashing."))

        # Check for Firmware hash validity option
        self.check_for_firmware_hash_validity_checkbox = wx.CheckBox(parent=scrolled_panel, id=wx.ID_ANY, label=_("Check for firmware hash validity"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.check_for_firmware_hash_validity_checkbox.SetToolTip(_("Checks for sha256 portion to be in the image filename to detect Pixel compatible image."))

        # Keep temporary support files option
        self.keep_temporary_support_files_checkbox = wx.CheckBox(parent=scrolled_panel, id=wx.ID_ANY, label=_("Keep temporary support files"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.keep_temporary_support_files_checkbox.SetToolTip(_("It keeps the temporary support files.\nUseful for inspecting what data is included in support.zip."))

        # Check if Magisk modules have updates
        self.check_module_updates = wx.CheckBox(parent=scrolled_panel, id=wx.ID_ANY, label=_("Check Magisk modules for updates"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.check_module_updates.SetToolTip(_("It checks if the module has updates.\nDisable this if you don't want to check for updates or\n if some module update server has issues and delays the process."))

        # Show custom ROM options
        self.show_custom_rom_options = wx.CheckBox(parent=scrolled_panel, id=wx.ID_ANY, label=_("Show custom ROM options"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.show_custom_rom_options.SetToolTip(_("Make sure you check if your ROM is supported."))

        # Sanitize support files
        self.sanitize_support_files = wx.CheckBox(parent=scrolled_panel, id=wx.ID_ANY, label=_("Sanitize (Redact) support files"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.sanitize_support_files.SetToolTip(_("The support files are always encrypted.\nThis option redacts sensitive information from the support files.\nBut impedes support and is not recommended."))

        # KB Indexing
        self.kb_index_cb = wx.CheckBox(parent=scrolled_panel, id=wx.ID_ANY, label=_("Keybox Index"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.kb_index_cb.SetToolTip(_("This will enable keybox indexing.\nThis is useful if you process multiple keyboxes.\nWhich can be used to analyze keyboxes and compare them to previously processed ones.\nThis can help in identifying duplicate keyboxes"))

        # Auto-detect connected devices
        self.auto_detect_devices_checkbox = wx.CheckBox(parent=scrolled_panel, id=wx.ID_ANY, label=_("Auto-detect connected devices"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.auto_detect_devices_checkbox.SetToolTip(_("Automatically monitor for connected, disconnected, or mode-changed ADB/Fastboot devices while idle.\nAutomatically pauses during flashing, patching, and other operations."))

        # Kill ADB server on exit
        self.kill_adb_on_exit_checkbox = wx.CheckBox(parent=scrolled_panel, id=wx.ID_ANY, label=_("Kill ADB server on exit"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.kill_adb_on_exit_checkbox.SetToolTip(_("Stop the ADB server (adb kill-server) when PixelFlasher exits so adb does not stay running in the background.\nDo not enable this if you use other ADB clients such as scrcpy, Android Studio, or ADB Wi-Fi, as it will disconnect them."))

        # Force codepage
        self.force_codepage_checkbox = wx.CheckBox(parent=scrolled_panel, id=wx.ID_ANY, label=_("Force codepage to"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.force_codepage_checkbox.SetToolTip(_("Uses specified code page instead of system code page"))
        self.code_page = make_text_ctrl(parent=scrolled_panel, id=wx.ID_ANY, size=wx.Size(-1, -1))

        # Reboot to system timeout
        self.reboot_to_system_timeout_label = wx.StaticText(parent=scrolled_panel, id=wx.ID_ANY, label=_("Reboot to system timeout (seconds)"))
        self.reboot_to_system_timeout_label.SetToolTip(_("Sets the timeout for rebooting to system"))
        self.reboot_to_system_timeout = make_search_ctrl(scrolled_panel, style=wx.TE_LEFT)
        self.reboot_to_system_timeout.ShowCancelButton(True)
        self.reboot_to_system_timeout.SetDescriptiveText(_("Example: 90"))
        self.reboot_to_system_timeout.ShowSearchButton(False)

        # Delete Bundle libs
        self.delete_bundled_libs_label = wx.StaticText(parent=scrolled_panel, id=wx.ID_ANY, label=_("Delete bundled libs"))
        self.delete_bundled_libs_label.SetToolTip(_("The listed libraries would be deleted from the PF bundle to allow system defined ones to be used."))
        self.delete_bundled_libs = make_search_ctrl(scrolled_panel, style=wx.TE_LEFT)
        self.delete_bundled_libs.ShowCancelButton(True)
        self.delete_bundled_libs.SetDescriptiveText(_("Example: libreadline.so.8, libgdk*"))
        self.delete_bundled_libs.ShowSearchButton(False)

        # Override KMI
        self.override_kmi_label = wx.StaticText(parent=scrolled_panel, id=wx.ID_ANY, label=_("Override KMI"))
        self.override_kmi_label.SetToolTip(_("This will override the Kernel Module Interface (KMI) to the specified value.\nThis is useful for devices with custom kernels.\nThe value will be passed to KernelSU as the KMI value."))
        self.override_kmi = make_search_ctrl(scrolled_panel, style=wx.TE_LEFT)
        self.override_kmi.ShowCancelButton(True)
        self.override_kmi.SetDescriptiveText(_("Example: 5.15.131-android14"))
        self.override_kmi.ShowSearchButton(False)

        # Theme Selection
        self.theme_label = wx.StaticText(parent=scrolled_panel, id=wx.ID_ANY, label=_("Theme"))
        self._theme_modes = [theme.THEME_SYSTEM, theme.THEME_LIGHT, theme.THEME_DARK]
        self._theme_labels = [_("System (Auto)"), _("Light"), _("Dark")]
        self.theme_choice = NoScrollChoice(parent=scrolled_panel, id=wx.ID_ANY, choices=self._theme_labels)
        self.theme_choice.SetToolTip(_("Select application appearance theme.\nRequires PixelFlasher restart to take effect."))

        # Use Custom Font
        self.use_custom_font_checkbox = wx.CheckBox(parent=scrolled_panel, id=wx.ID_ANY, label=_("Use Custom Fontface"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        self.use_custom_font_checkbox.SetToolTip(_("Use custom font for monospace fonts\nMight require PixelFlasher restart to properly apply to the Console window."))

        # Font Selection
        fonts = wx.FontEnumerator()
        fonts.EnumerateFacenames(wx.FONTENCODING_SYSTEM, fixedWidthOnly=True)
        font_list = fonts.GetFacenames(wx.FONTENCODING_SYSTEM, fixedWidthOnly=True)
        if use_modern_buttons():
            font_container = ModernSurfaceFrame(scrolled_panel, field=False)
            self.font = wx.ListBox(parent=font_container, id=wx.ID_ANY, size=dip_size(scrolled_panel, 240, 100), choices=font_list, style=wx.BORDER_NONE)
            font_container.set_child(self.font)
        else:
            font_container = None
            self.font = wx.ListBox(parent=scrolled_panel, id=wx.ID_ANY, size=dip_size(scrolled_panel, 240, 100), choices=font_list)
        parent_win: Any = self.Parent
        self.font_size = wx.SpinCtrl(parent=scrolled_panel, id=wx.ID_ANY, min=6, max=50, initial=parent_win.config.pf_font_size)
        self.sample = wx.StaticText(parent=scrolled_panel, id=wx.ID_ANY, label=_("Sample "))
        fonts_sizer = wx.BoxSizer(wx.HORIZONTAL)
        fonts_sizer.Add(font_container if font_container is not None else self.font, proportion=0, flag=wx.ALL|wx.ALIGN_CENTER_VERTICAL, border=0)
        fonts_sizer.Add(self.font_size, proportion=0, flag=wx.ALL|wx.ALIGN_CENTER_VERTICAL, border=5)
        fonts_sizer.Add(self.sample, proportion=1, flag=wx.ALL|wx.ALIGN_CENTER_VERTICAL, border=5)
        self.font.SetSelection(-1)
        self.font_size.SetToolTip(_('Select font size'))
        self._onFontSelect(None)

        # build the StaticBox for scrcpy first so its child widgets are parented to it
        scrcpy_sb = wx.StaticBox(scrolled_panel, -1, _("Scrcpy settings"))
        scrcpy_vsizer = wx.StaticBoxSizer(scrcpy_sb, wx.VERTICAL)

        # scrcpy 1st row widgets, select path
        self.scrcpy_path_label = wx.StaticText(parent=scrcpy_sb, id=wx.ID_ANY, label=_("scrcpy Path"))
        self.scrcpy_link = make_icon_button(parent=scrcpy_sb, id=wx.ID_ANY, bitmap=make_bitmap_bundle(images.open_link_24, 20))
        self.scrcpy_link.SetToolTip(_("Download scrcpy"))
        self.scrcpy_path_picker = ResizableButtonFilePickerCtrl(parent=scrcpy_sb, id=wx.ID_ANY, path=wx.EmptyString, message=_("Select scrcpy executable"), wildcard=_("Scrcpy executable (*.exe;*)|*.exe;*"), style=wx.FLP_USE_TEXTCTRL)

        self.scrcpy_path_picker.SetToolTip(_("Select scrcpy executable"))
        self.scrcpy_h1sizer = wx.BoxSizer(orient=wx.HORIZONTAL)
        self.scrcpy_h1sizer.Add(window=self.scrcpy_path_label, proportion=0, flag=wx.EXPAND)
        self.scrcpy_h1sizer.AddSpacer(5)
        self.scrcpy_h1sizer.Add(window=self.scrcpy_link, proportion=0, flag=wx.EXPAND)
        self.scrcpy_h1sizer.AddSpacer(5)
        self.scrcpy_h1sizer.Add(window=self.scrcpy_path_picker, proportion=1, flag=wx.EXPAND)

        # scrcpy 2nd row flags
        self.scrcpy_flags = make_search_ctrl(scrcpy_sb, style=wx.TE_LEFT)
        self.scrcpy_flags.ShowCancelButton(True)
        self.scrcpy_flags.SetDescriptiveText(_("Flags / Arguments (Example: --video-bit-rate 2M --max-fps=30 --max-size 1024)"))
        self.scrcpy_flags.ShowSearchButton(False)

        scrcpy_vsizer.Add(self.scrcpy_h1sizer, proportion=1, flag=wx.ALL|wx.EXPAND, border=5)
        scrcpy_vsizer.Add(self.scrcpy_flags, proportion=1, flag=wx.ALL|wx.EXPAND, border=5)
        #
        scrcpy_outer_sizer = wx.BoxSizer(wx.HORIZONTAL)
        scrcpy_outer_sizer.AddSpacer(5)
        scrcpy_outer_sizer.Add(scrcpy_vsizer, proportion=1, flag=wx.EXPAND, border=10)
        scrcpy_outer_sizer.AddSpacer(5)

        # Set Widget values from config
        self.advanced_options_checkbox.SetValue(parent_win.config.advanced_options)
        for package_key, package_control in self.rooting_app_package_controls.items():
            package_control.SetValue(parent_win.config.rooting_app_packages.get(package_key, DEFAULT_ROOTING_APP_PACKAGES[package_key]))
        self.patch_methods_checkbox.SetValue(parent_win.config.offer_patch_methods)
        self.recovery_patch_checkbox.SetValue(parent_win.config.show_recovery_patching_option)
        self.keep_temp_files_checkbox.SetValue(parent_win.config.keep_patch_temporary_files)
        self.use_busybox_shell_checkbox.SetValue(parent_win.config.use_busybox_shell)
        self.low_mem_checkbox.SetValue(parent_win.config.low_mem)
        self.extra_img_extracts_checkbox.SetValue(parent_win.config.extra_img_extracts)
        self.show_notifications_checkbox.SetValue(parent_win.config.show_notifications)
        self.create_boot_tar_checkbox.SetValue(parent_win.config.create_boot_tar)
        self.check_for_update_checkbox.SetValue(parent_win.config.update_check)
        self.check_for_disk_space_checkbox.SetValue(parent_win.config.check_for_disk_space)
        self.check_for_bootloader_unlocked_checkbox.SetValue(parent_win.config.check_for_bootloader_unlocked)
        self.check_for_firmware_hash_validity_checkbox.SetValue(parent_win.config.check_for_firmware_hash_validity)
        self.keep_temporary_support_files_checkbox.SetValue(parent_win.config.keep_temporary_support_files)
        self.check_module_updates.SetValue(parent_win.config.check_module_updates)
        self.show_custom_rom_options.SetValue(parent_win.config.show_custom_rom_options)
        self.sanitize_support_files.SetValue(parent_win.config.sanitize_support_files)
        self.kb_index_cb.SetValue(parent_win.config.kb_index)
        self.auto_detect_devices_checkbox.SetValue(getattr(parent_win.config, 'auto_detect_devices', True))
        self.kill_adb_on_exit_checkbox.SetValue(getattr(parent_win.config, 'kill_adb_on_exit', False))
        self.force_codepage_checkbox.SetValue(parent_win.config.force_codepage)
        self.reboot_to_system_timeout.SetValue(str(parent_win.config.reboot_to_system_timeout))
        self.delete_bundled_libs.SetValue(parent_win.config.delete_bundled_libs)
        self.override_kmi.SetValue(parent_win.config.override_kmi)
        self.code_page.SetValue(str(parent_win.config.custom_codepage))
        current_theme = theme.normalize_theme(getattr(parent_win.config, 'theme', theme.THEME_SYSTEM))
        self.theme_choice.SetSelection(self._theme_modes.index(current_theme))
        self.use_custom_font_checkbox.SetValue(parent_win.config.customize_font)
        self.font.SetStringSelection(parent_win.config.pf_font_face)

        if parent_win.config.scrcpy and parent_win.config.scrcpy['path'] != '' and os.path.exists(parent_win.config.scrcpy['path']):
            self.scrcpy_path_picker.SetPath(parent_win.config.scrcpy['path'])
        if parent_win.config.scrcpy and parent_win.config.scrcpy['flags'] != '':
            self.scrcpy_flags.SetValue(parent_win.config.scrcpy['flags'])

        if sys.platform.startswith("linux"):
            self.file_explorer.SetValue(parent_win.config.linux_file_explorer)
            self.shell.SetValue(parent_win.config.linux_shell)
        elif sys.platform == "darwin" and self.macos_terminal is not None:
            self.macos_terminal.SetValue(getattr(parent_win.config, 'macos_terminal', '') or "Terminal")

        package_options_sizer = wx.BoxSizer(wx.HORIZONTAL)
        for checkbox in (self.patch_methods_checkbox, self.recovery_patch_checkbox, self.keep_temp_files_checkbox):
            package_options_sizer.Add(checkbox, proportion=1, flag=wx.EXPAND)

        # add the widgets to the grid in two columns, first fix size, the second expandable.
        if (
            sys.platform.startswith("linux")
            and file_explorer_label is not None
            and file_explorer_sizer is not None
            and shell_label is not None
            and shell_sizer is not None
        ):
            # only add if we're on linux
            fgs1.Add(file_explorer_label, 0, wx.EXPAND)
            fgs1.Add(file_explorer_sizer, 1, wx.EXPAND)
            fgs1.Add(shell_label, 0, wx.EXPAND)
            fgs1.Add(shell_sizer, 1, wx.EXPAND)
        elif (
            sys.platform == "darwin"
            and macos_terminal_label is not None
            and macos_terminal_sizer is not None
        ):
            # only add if we're on macOS
            fgs1.Add(macos_terminal_label, 0, wx.ALIGN_CENTER_VERTICAL)
            fgs1.Add(macos_terminal_sizer, 1, wx.EXPAND)

        fgs1.Add(self.use_busybox_shell_checkbox, 0, wx.EXPAND)
        fgs1.Add(self.low_mem_checkbox, 0, wx.EXPAND)
        fgs1.Add(self.extra_img_extracts_checkbox, 0, wx.EXPAND)
        fgs1.Add(self.show_notifications_checkbox, 0, wx.EXPAND)
        fgs1.Add(self.create_boot_tar_checkbox, 0, wx.EXPAND)
        fgs1.Add(self.check_for_update_checkbox, 0, wx.EXPAND)
        fgs1.Add(self.check_for_disk_space_checkbox, 0, wx.EXPAND)
        fgs1.Add(self.check_for_bootloader_unlocked_checkbox, 0, wx.EXPAND)
        fgs1.Add(self.check_for_firmware_hash_validity_checkbox, 0, wx.EXPAND)
        fgs1.Add(self.keep_temporary_support_files_checkbox, 0, wx.EXPAND)
        fgs1.Add(self.check_module_updates, 0, wx.EXPAND)
        fgs1.Add(self.show_custom_rom_options, 0, wx.EXPAND)
        fgs1.Add(self.sanitize_support_files, 0, wx.EXPAND)
        fgs1.Add(self.kb_index_cb, 0, wx.EXPAND)
        fgs1.Add(self.auto_detect_devices_checkbox, 0, wx.EXPAND)
        fgs1.Add(self.kill_adb_on_exit_checkbox, 0, wx.EXPAND)

        for package_key in self.rooting_app_package_controls:
            fgs1.Add(self.rooting_app_package_labels[package_key], 0, wx.ALIGN_CENTER_VERTICAL)
            fgs1.Add(self.rooting_app_package_sizers[package_key], 0, wx.EXPAND)

        fgs1.Add(self.force_codepage_checkbox, 0, wx.EXPAND)
        fgs1.Add(self.code_page, 1, wx.EXPAND)

        fgs1.Add(self.reboot_to_system_timeout_label, 0, wx.EXPAND)
        fgs1.Add(self.reboot_to_system_timeout, 1, wx.EXPAND)

        fgs1.Add(self.delete_bundled_libs_label, 0, wx.EXPAND)
        fgs1.Add(self.delete_bundled_libs, 1, wx.EXPAND)

        fgs1.Add(self.override_kmi_label, 0, wx.EXPAND)
        fgs1.Add(self.override_kmi, 1, wx.EXPAND)

        fgs1.Add(self.theme_label, 0, wx.ALIGN_CENTER_VERTICAL)
        fgs1.Add(self.theme_choice, 0, wx.EXPAND)

        fgs1.Add(self.use_custom_font_checkbox, 0, wx.EXPAND)
        fgs1.Add(fonts_sizer, 1, wx.EXPAND)

        fgs1.Add((0, 0))
        fgs1.Add((0, 0))
        last_row = (fgs1.GetItemCount() + fgs1.GetCols() - 1) // fgs1.GetCols() - 1
        fgs1.AddGrowableRow(last_row, 1)
        middle_sizer.Add(package_options_sizer, proportion=0, flag=wx.EXPAND|wx.BOTTOM, border=5)
        middle_sizer.Add(fgs1, proportion=1, flag=wx.EXPAND)
        middle_sizer.Add(scrcpy_outer_sizer, proportion=0, flag=wx.EXPAND, border=5)
        scrolled_panel.SetSizer(middle_sizer)
        scrolled_panel.SetScrollRate(10, 10)

        # Bottom Part: OK and Cancel buttons
        bottom_panel = wx.Panel(self)
        bottom_sizer = wx.BoxSizer(wx.HORIZONTAL)
        bottom_sizer.Add((0, 0), proportion=1, flag=wx.EXPAND, border=5)
        self.ok_button = make_button(parent=bottom_panel, id=wx.ID_ANY, label=_("OK"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0, variant="primary")
        bottom_sizer.Add(self.ok_button, proportion=0, flag=wx.ALL, border=dip(bottom_panel, 10))
        self.cancel_button = make_button(parent=bottom_panel, id=wx.ID_ANY, label=_("Cancel"), pos=wx.DefaultPosition, size=wx.DefaultSize, style=0)
        bottom_sizer.Add(self.cancel_button, proportion=0, flag=wx.ALL, border=dip(bottom_panel, 10))
        bottom_sizer.Add((0, 0), proportion=1, flag=wx.EXPAND, border=5)
        bottom_panel.SetSizer(bottom_sizer)

        # Main Sizer
        main_sizer = wx.BoxSizer(wx.VERTICAL)
        main_sizer.Add(top_panel, 0, wx.EXPAND | wx.ALL, dip(self, 5))
        main_sizer.Add(scrolled_panel, proportion=1, flag=wx.ALL | wx.EXPAND, border=dip(self, 10))
        main_sizer.Add(bottom_panel, proportion=0, flag=wx.EXPAND, border=dip(self, 5))

        self.SetSizer(main_sizer)

        # Connect Events
        self.ok_button.Bind(wx.EVT_BUTTON, self._onOk)
        self.cancel_button.Bind(wx.EVT_BUTTON, self._onCancel)
        self.font.Bind(wx.EVT_LISTBOX, self._onFontSelect)
        self.font_size.Bind(wx.EVT_SPINCTRL, self._onFontSelect)
        self.scrcpy_link.Bind(wx.EVT_BUTTON, self._open_scrcpy_link)
        self.patch_methods_checkbox.Bind(wx.EVT_CHECKBOX, self._on_offer_patch_methods)
        self.use_custom_font_checkbox.Bind(wx.EVT_CHECKBOX, self._on_use_custom_fontface)
        self.Bind(wx.EVT_INIT_DIALOG, self.on_init_dialog)
        self.Bind(wx.EVT_CLOSE, self._onCancel)

        # Enable / Disable Widgets
        self.enable_disable_widgets()


    def on_init_dialog(self, event):
        # Re-sync theme selection in case it was updated via File -> Theme
        parent_win: Any = self.Parent
        current_theme = theme.normalize_theme(getattr(parent_win.config, 'theme', theme.THEME_SYSTEM))
        if current_theme in self._theme_modes:
            self.theme_choice.SetSelection(self._theme_modes.index(current_theme))
        # Restore saved size/position or autosize in DIPs clamped to the active monitor
        attach_window_geometry(
            self,
            "advanced_settings",
            default_dip=(860, 780),
            min_dip=(520, 400),
            max_ratio=0.90,
        )
        event.Skip()


    def enable_disable_widgets(self):
        if self.patch_methods_checkbox.GetValue():
            self.recovery_patch_checkbox.Enable()
        else:
            self.recovery_patch_checkbox.Disable()
        if self.use_custom_font_checkbox.GetValue():
            self.font.Enable()
            self.font_size.Enable()
            self.sample.Enable()
        else:
            self.font.Disable()
            self.font_size.Disable()
            self.sample.Disable()


    def _on_offer_patch_methods(self, event):
        self.enable_disable_widgets()


    def _on_use_custom_fontface(self, event):
        self.enable_disable_widgets()


    def _on_browse_macos_terminal(self, event):
        default_dir = "/Applications" if os.path.isdir("/Applications") else os.path.expanduser("~")
        with wx.FileDialog(
            self,
            _("Select macOS Terminal Application"),
            defaultDir=default_dir,
            wildcard=_("Applications (*.app)|*.app|All files (*)|*"),
            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST,
        ) as fileDialog:
            if fileDialog.ShowModal() == wx.ID_OK and self.macos_terminal is not None:
                self.macos_terminal.SetValue(fileDialog.GetPath())


    def _onFontSelect(self, evt):
        facename = self.font.GetStringSelection()
        size = self.font_size.GetValue()
        font = wx.Font(size, family=wx.FONTFAMILY_DEFAULT, style=wx.FONTSTYLE_NORMAL, weight=wx.FONTWEIGHT_NORMAL, underline=False, faceName=facename)
        self.sample.SetLabel(facename)
        self.sample.SetFont(font)
        self.Refresh()

    def _open_scrcpy_link(self, event):
        try:
            sys.stdout.write(f"Launching browser for scrcpy download URL: {SCRCPYURL}\n")
            webbrowser.open_new(SCRCPYURL)
            puml(f":Open scrcpy Link;\nnote right\n=== scrcpy\n[[{SCRCPYURL}]]\nend note\n", True)
        except Exception as e:
            sys.stdout.write(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while opening skd link\n")
            traceback.print_exc()

    def _onCancel(self, e):
        self.EndModal(wx.ID_CANCEL)


    def _onOk(self, e):
        try:
            parent_win: Any = self.Parent
            if self.advanced_options_checkbox.GetValue() != parent_win.config.advanced_options:
                sys.stdout.write(f"Setting Enable Advanced Options to: {self.advanced_options_checkbox.GetValue()}\n")
            parent_win.config.advanced_options = self.advanced_options_checkbox.GetValue()

            if self.patch_methods_checkbox.GetValue() != parent_win.config.offer_patch_methods:
                sys.stdout.write(f"Setting Offer Patch Methods to: {self.patch_methods_checkbox.GetValue()}\n")
            parent_win.config.offer_patch_methods = self.patch_methods_checkbox.GetValue()

            if self.recovery_patch_checkbox.GetValue() != parent_win.config.show_recovery_patching_option:
                sys.stdout.write(f"Setting Patching Recovery Partition to: {self.recovery_patch_checkbox.GetValue()}\n")
            parent_win.config.show_recovery_patching_option = self.recovery_patch_checkbox.GetValue()

            if self.keep_temp_files_checkbox.GetValue() != parent_win.config.keep_patch_temporary_files:
                sys.stdout.write(f"Keep Temp Files to: {self.keep_temp_files_checkbox.GetValue()}\n")
            parent_win.config.keep_patch_temporary_files = self.keep_temp_files_checkbox.GetValue()

            if self.use_busybox_shell_checkbox.GetValue() != parent_win.config.use_busybox_shell:
                sys.stdout.write(f"Setting Use Busybox Shell to: {self.use_busybox_shell_checkbox.GetValue()}\n")
            parent_win.config.use_busybox_shell = self.use_busybox_shell_checkbox.GetValue()

            if self.low_mem_checkbox.GetValue() != parent_win.config.low_mem:
                sys.stdout.write(f"Setting Low Memory to: {self.low_mem_checkbox.GetValue()}\n")
            parent_win.config.low_mem = self.low_mem_checkbox.GetValue()
            set_low_memory(self.low_mem_checkbox.GetValue())

            if self.extra_img_extracts_checkbox.GetValue() != parent_win.config.extra_img_extracts:
                sys.stdout.write(f"Setting Extra img extraction to: {self.extra_img_extracts_checkbox.GetValue()}\n")
            parent_win.config.extra_img_extracts = self.extra_img_extracts_checkbox.GetValue()

            if self.show_notifications_checkbox.GetValue() != parent_win.config.show_notifications:
                sys.stdout.write(f"Setting Show notifications to: {self.show_notifications_checkbox.GetValue()}\n")
            parent_win.config.show_notifications = self.show_notifications_checkbox.GetValue()

            if self.create_boot_tar_checkbox.GetValue() != parent_win.config.create_boot_tar:
                sys.stdout.write(f"Setting Always create boot.tar: {self.create_boot_tar_checkbox.GetValue()}\n")
            parent_win.config.create_boot_tar = self.create_boot_tar_checkbox.GetValue()

            if self.check_for_update_checkbox.GetValue() != parent_win.config.update_check:
                sys.stdout.write(f"Setting Check for updates to: {self.check_for_update_checkbox.GetValue()}\n")
            parent_win.config.update_check = self.check_for_update_checkbox.GetValue()

            if self.check_for_disk_space_checkbox.GetValue() != parent_win.config.check_for_disk_space:
                sys.stdout.write(f"Setting Check for Minimum Disk Space to: {self.check_for_disk_space_checkbox.GetValue()}\n")
            parent_win.config.check_for_disk_space = self.check_for_disk_space_checkbox.GetValue()

            if self.check_for_bootloader_unlocked_checkbox.GetValue() != parent_win.config.check_for_bootloader_unlocked:
                sys.stdout.write(f"Setting Check for Minimum Disk Space to: {self.check_for_bootloader_unlocked_checkbox.GetValue()}\n")
            parent_win.config.check_for_bootloader_unlocked = self.check_for_bootloader_unlocked_checkbox.GetValue()

            if self.check_for_firmware_hash_validity_checkbox.GetValue() != parent_win.config.check_for_firmware_hash_validity:
                sys.stdout.write(f"Setting Check for Firmware Hash Validity to: {self.check_for_firmware_hash_validity_checkbox.GetValue()}\n")
            parent_win.config.check_for_firmware_hash_validity = self.check_for_firmware_hash_validity_checkbox.GetValue()

            if self.keep_temporary_support_files_checkbox.GetValue() != parent_win.config.keep_temporary_support_files:
                sys.stdout.write(f"Setting Keep temporary support files to: {self.keep_temporary_support_files_checkbox.GetValue()}\n")
            parent_win.config.keep_temporary_support_files = self.keep_temporary_support_files_checkbox.GetValue()

            if self.check_module_updates.GetValue() != parent_win.config.check_module_updates:
                sys.stdout.write(f"Setting Check Magisk modules for updates to: {self.check_module_updates.GetValue()}\n")
            parent_win.config.check_module_updates = self.check_module_updates.GetValue()

            if self.show_custom_rom_options.GetValue() != parent_win.config.show_custom_rom_options:
                sys.stdout.write(f"Setting Show custom ROM options to: {self.show_custom_rom_options.GetValue()}\n")
            parent_win.config.show_custom_rom_options = self.show_custom_rom_options.GetValue()

            if self.sanitize_support_files.GetValue() != parent_win.config.sanitize_support_files:
                sys.stdout.write(f"Setting Sanitize Support Files options to: {self.sanitize_support_files.GetValue()}\n")
            parent_win.config.sanitize_support_files = self.sanitize_support_files.GetValue()

            if self.kb_index_cb.GetValue() != parent_win.config.kb_index:
                sys.stdout.write(f"Setting Keybox Indexing options to: {self.kb_index_cb.GetValue()}\n")
            parent_win.config.kb_index = self.kb_index_cb.GetValue()

            if self.auto_detect_devices_checkbox.GetValue() != getattr(parent_win.config, 'auto_detect_devices', True):
                sys.stdout.write(f"Setting Auto-detect connected devices to: {self.auto_detect_devices_checkbox.GetValue()}\n")
            parent_win.config.auto_detect_devices = self.auto_detect_devices_checkbox.GetValue()

            if self.kill_adb_on_exit_checkbox.GetValue() != getattr(parent_win.config, 'kill_adb_on_exit', False):
                sys.stdout.write(f"Setting Kill ADB server on exit to: {self.kill_adb_on_exit_checkbox.GetValue()}\n")
            parent_win.config.kill_adb_on_exit = self.kill_adb_on_exit_checkbox.GetValue()

            for package_key, package_control in self.rooting_app_package_controls.items():
                package_name = package_control.GetValue().strip()
                if package_name and package_name != parent_win.config.rooting_app_packages.get(package_key):
                    sys.stdout.write(f"Setting {self.rooting_app_package_names[package_key]} to: {package_name}\n")
                    parent_win.config.rooting_app_packages[package_key] = package_name
            set_rooting_app_packages(parent_win.config.rooting_app_packages)

            if sys.platform.startswith("linux"):
                with contextlib.suppress(Exception):
                    if self.file_explorer.GetValue() != parent_win.config.linux_file_explorer:
                        sys.stdout.write(f"Setting Linux File Explorer to: {self.file_explorer.GetValue()}\n")
                    parent_win.config.linux_file_explorer = self.file_explorer.GetValue()

                with contextlib.suppress(Exception):
                    if self.shell.GetValue() != parent_win.config.linux_shell:
                        sys.stdout.write(f"Setting Linux Shell to: {self.shell.GetValue()}\n")
                    set_linux_shell(self.shell.GetValue())
                    parent_win.config.linux_shell = self.shell.GetValue()
            elif sys.platform == "darwin" and self.macos_terminal is not None:
                with contextlib.suppress(Exception):
                    new_terminal = self.macos_terminal.GetValue().strip()
                    old_terminal = getattr(parent_win.config, 'macos_terminal', '') or ''
                    if (new_terminal or "Terminal") != (old_terminal or "Terminal"):
                        sys.stdout.write(f"Setting macOS Terminal to: {new_terminal or 'Terminal'}\n")
                    saved_terminal = '' if new_terminal.lower() == 'terminal' else new_terminal
                    set_macos_terminal(saved_terminal)
                    parent_win.config.macos_terminal = saved_terminal

            parent_win.config.force_codepage = self.force_codepage_checkbox.GetValue()
            if self.code_page.GetValue() and self.code_page.GetValue().isnumeric():
                parent_win.config.custom_codepage = int(self.code_page.GetValue())

            value = self.reboot_to_system_timeout.GetValue()
            if value not in ('', None) and value.isnumeric():
                value = int(value)
            else:
                value = 90
            if value != parent_win.config.reboot_to_system_timeout:
                sys.stdout.write(f"Setting Reboot to system timeout to: {value}\n")
                parent_win.config.reboot_to_system_timeout = value

            value = self.delete_bundled_libs.GetValue()
            if value is None:
                value = ''
            if value != parent_win.config.delete_bundled_libs:
                sys.stdout.write(f"Setting Delete bundled libs to: {value}\n")
                parent_win.config.delete_bundled_libs = value

            value = self.override_kmi.GetValue()
            if value is None:
                value = ''
            if value != parent_win.config.override_kmi:
                sys.stdout.write(f"Setting Kernel KMI to: {value}\n")
                parent_win.config.override_kmi = value

            font_settings_changed = False
            if self.use_custom_font_checkbox.GetValue() != parent_win.config.customize_font:
                sys.stdout.write("Enabling Custom Font\n")
                font_settings_changed = True
            if self.font.GetStringSelection() != parent_win.config.pf_font_face:
                sys.stdout.write(f"Setting Application Font to: {self.font.GetStringSelection()}\n")
                if self.use_custom_font_checkbox.GetValue():
                    font_settings_changed = True
            if self.font_size.GetValue() != parent_win.config.pf_font_size:
                sys.stdout.write(f"Setting Application Font Size to: {self.font_size.GetValue()}\n")
                if self.use_custom_font_checkbox.GetValue():
                    font_settings_changed = True
            parent_win.config.customize_font = self.use_custom_font_checkbox.GetValue()
            parent_win.config.pf_font_face = self.font.GetStringSelection()
            parent_win.config.pf_font_size = self.font_size.GetValue()

            value = self.scrcpy_path_picker.GetPath()
            if value is None:
                value = ''
            if value != parent_win.config.scrcpy['path'] and os.path.exists(value):
                sys.stdout.write(f"Setting scrcpy path path to: {value}\n")
                parent_win.config.scrcpy['path'] = value

            value = self.scrcpy_flags.GetValue()
            if value is None:
                value = ''
            if value != parent_win.config.scrcpy['flags']:
                sys.stdout.write(f"Setting scrcpy flags to: {value}\n")
                parent_win.config.scrcpy['flags'] = value

            theme_sel = self.theme_choice.GetSelection()
            new_theme = self._theme_modes[theme_sel] if 0 <= theme_sel < len(self._theme_modes) else theme.THEME_SYSTEM
            old_theme = theme.normalize_theme(getattr(parent_win.config, 'theme', theme.THEME_SYSTEM))
            theme_changed = new_theme != old_theme
            if theme_changed:
                sys.stdout.write(f"Setting Theme to: {new_theme}\n")
                parent_win.config.theme = new_theme
                if hasattr(parent_win, 'theme_menu_items'):
                    target_item = parent_win.theme_menu_items.get(new_theme)
                    if target_item is not None:
                        target_item.Check(True)

            # update the runtime config
            set_config(parent_win.config)

            if font_settings_changed:
                parent_win.set_ui_fonts()
            if theme_changed:
                parent_win.config.save(get_config_file_path())
                if hasattr(parent_win, 'prompt_restart_for_theme'):
                    parent_win.prompt_restart_for_theme(new_theme, parent=self)
        finally:
            self.EndModal(wx.ID_OK)
