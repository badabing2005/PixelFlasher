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

import os
import threading
import wx
import wx.lib.mixins.listctrl as listmix
import traceback
import images as images
import darkdetect
import markdown
from wx import html as wx_html
import webbrowser
from datetime import datetime
from runtime import *
from constants import *
from message_box_ex import MessageBoxEx
from i18n import _
import theme
from ui_scaling import (
    dip,
    dip_size,
    create_scaled_image_list,
    attach_window_geometry,
    save_window_size_dip,
    get_title_font,
    get_list_header_font,
    VerticalScrolledPanel,
    make_button,
    make_divider,
)


# ============================================================================
#                               Class HtmlWindow
# ============================================================================
class HtmlWindow(wx_html.HtmlWindow):
    def OnLinkClicked(self, link):
        webbrowser.open(link.GetHref())

    def CopySelectedText(self):
        selection = self.SelectionToText()
        if selection:
            data = wx.TextDataObject()
            data.SetText(selection)
            clipboard = wx.Clipboard.Get()
            clipboard.Open()
            clipboard.SetData(data)
            clipboard.Close()

# ============================================================================
#                               Class ListCtrl
# ============================================================================
class ListCtrl(wx.ListCtrl, listmix.ListCtrlAutoWidthMixin):
    def __init__(self, parent, ID, pos=wx.DefaultPosition, size=wx.DefaultSize, style=0):
        wx.ListCtrl.__init__(self, parent, ID, pos, size, style)
        listmix.ListCtrlAutoWidthMixin.__init__(self)

# ============================================================================
#                               Class MagiskModules
# ============================================================================
class MagiskModules(wx.Dialog):
    def __init__(self, *args, parent=None, config=None, **kwargs):
        wx.Dialog.__init__(self, parent, *args, **kwargs, style=wx.DEFAULT_DIALOG_STYLE|wx.RESIZE_BORDER)

        self.device = get_phone(True)
        if not self.device:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: You must first select a valid device.")
            wx.MessageBox(_("❌ ERROR: You must first select a valid device."), _("Error"), wx.OK | wx.ICON_ERROR)
            self.Close()
            return

        self.config = config
        self.SetTitle(_("Manage Modules / Magisk Settings"))
        self.pif_json_path = PIF_JSON_PATH

        # Instance variable to store current selected module
        self.module = None
        self.root_app_name = "Magisk"
        self.pi_app = 'gr.nikolasspyr.integritycheck'
        self.coords = Coords()
        self._operation_in_progress = False
        self._saved_control_states = []

        # Message label
        self.message_label = wx.StaticText(self, wx.ID_ANY, wx.EmptyString, wx.DefaultPosition, wx.DefaultSize, 0)
        self.message_label.Wrap(-1)
        self.message_label.Label = _("When you press the OK button, the Modules with checkbox selected will be enabled and the rest will be disabled.")
        self.message_label.SetFont(get_title_font(self, scale=1.15, bold=True))
        self.message_label.SetForegroundColour(theme.get_error_colour())

        # Module label
        self.modules_label = wx.StaticText(parent=self, id=wx.ID_ANY, label=_("Modules"))
        self.modules_label.SetToolTip(_("Enable / Disable modules"))
        self.modules_label.SetFont(get_title_font(self, scale=1.1, bold=False))

        # Modules list control
        self.il, [self.idx1] = create_scaled_image_list(self, [images.download_24], dip_icon_size=16)
        self.list = ListCtrl(self, -1, size=wx.Size(-1, max(dip(self, 140), self.GetCharHeight() * 10)), style=wx.LC_REPORT | wx.LC_SINGLE_SEL)
        self.list.SetImageList(self.il, wx.IMAGE_LIST_SMALL)

        # Change Log
        self.html = HtmlWindow(self, wx.ID_ANY, size=dip_size(self, -1, 180))
        theme.set_themed_html(self.html, "")
        if "gtk2" in wx.PlatformInfo or "gtk3" in wx.PlatformInfo:
            self.html.SetStandardFonts()

        # Ok button
        self.ok_button = make_button(self, wx.ID_ANY, _("OK"), wx.DefaultPosition, wx.DefaultSize, 0, variant="primary")

        # Vertically-scrollable sidebar that never clips buttons under its scrollbar
        self.buttons_panel = VerticalScrolledPanel(self)
        bp = self.buttons_panel

        # Install module button
        self.install_module_button = make_button(bp, wx.ID_ANY, _("Install Module"), wx.DefaultPosition, wx.DefaultSize, 0)
        self.install_module_button.SetToolTip(_("Install %s module.") % self.root_app_name)

        # update module button
        self.update_module_button = make_button(bp, wx.ID_ANY, _("Update Module"), wx.DefaultPosition, wx.DefaultSize, 0)
        self.update_module_button.SetToolTip(_("Update %s module.") % self.root_app_name)
        self.update_module_button.Enable(False)

        # UnInstall module button
        self.uninstall_module_button = make_button(bp, wx.ID_ANY, _("Uninstall Module"), wx.DefaultPosition, wx.DefaultSize, 0)
        self.uninstall_module_button.SetToolTip(_("Uninstall %s module.") % self.root_app_name)
        self.uninstall_module_button.Enable(False)

        # Run Module Action button
        self.run_action_button = make_button(bp, wx.ID_ANY, _("Run Action"), wx.DefaultPosition, wx.DefaultSize, 0)
        self.run_action_button.SetToolTip(_("Run Module action.sh."))
        self.run_action_button.Enable(False)

        # Play Integrity Fix Install button
        self.pif_install_button = make_button(bp, wx.ID_ANY, _("Install Pif / TS / TargetedFix Module"), wx.DefaultPosition, wx.DefaultSize, 0)
        self.pif_install_button.SetToolTip(_("Install Play Integrity Fix related modules."))

        # Zygisk Install button
        self.zygisk_install_button = make_button(bp, wx.ID_ANY, _("Install Zygisk Module"), wx.DefaultPosition, wx.DefaultSize, 0)
        self.zygisk_install_button.SetToolTip(_("Install ZygiskNext, ReZygisk or NeoZygisk module."))

        # Systemless hosts button
        self.systemless_hosts_button = make_button(bp, wx.ID_ANY, _("Systemless Hosts"), wx.DefaultPosition, wx.DefaultSize, 0)
        self.systemless_hosts_button.SetToolTip(_("Add Systemless Hosts Module."))

        # Magisk DB bounding box group (child buttons parented to the StaticBox)
        self.magisk_db_box = wx.StaticBox(bp, wx.ID_ANY, _("Magisk DB"))
        magisk_db_sizer = wx.StaticBoxSizer(self.magisk_db_box, wx.VERTICAL)

        # Enable zygisk button
        self.enable_zygisk_button = make_button(self.magisk_db_box, wx.ID_ANY, _("Enable Zygisk"), wx.DefaultPosition, wx.DefaultSize, 0)
        self.enable_zygisk_button.SetToolTip(_("Enable Magisk zygisk (requires reboot)"))

        # Disable zygisk button
        self.disable_zygisk_button = make_button(self.magisk_db_box, wx.ID_ANY, _("Disable Zygisk"), wx.DefaultPosition, wx.DefaultSize, 0)
        self.disable_zygisk_button.SetToolTip(_("Disable Magisk zygisk (requires reboot)"))

        # Enable denlylist button
        self.enable_denylist_button = make_button(self.magisk_db_box, wx.ID_ANY, _("Enable Denylist"), wx.DefaultPosition, wx.DefaultSize, 0)
        self.enable_denylist_button.SetToolTip(_("Enable Magisk denylist"))

        # Disable denylist button
        self.disable_denylist_button = make_button(self.magisk_db_box, wx.ID_ANY, _("Disable Denylist"), wx.DefaultPosition, wx.DefaultSize, 0)
        self.disable_denylist_button.SetToolTip(_("Disable Magisk denylist"))

        # Superuser Access button
        self.superuser_access_button = make_button(self.magisk_db_box, wx.ID_ANY, _("Superuser Access"), wx.DefaultPosition, wx.DefaultSize, 0)
        self.superuser_access_button.SetToolTip(_("Superuser Access (requires reboot)"))

        # Refresh
        self.refresh_button = make_button(bp, wx.ID_ANY, _("Refresh"), wx.DefaultPosition, wx.DefaultSize, 0)
        self.refresh_button.SetToolTip(_("Refresh modules list."))

        # static line
        self.staticline1 = make_divider(bp, wx.LI_HORIZONTAL)

        # Cancel button
        self.cancel_button = make_button(self, wx.ID_ANY, _("Cancel"), wx.DefaultPosition, wx.DefaultSize, 0)

        # Sidebar buttons list (stretched uniformly by v_buttons_sizer inside VerticalScrolledPanel)
        top_sidebar_buttons = [
            self.install_module_button,
            self.update_module_button,
            self.uninstall_module_button,
            self.run_action_button,
            self.pif_install_button,
            self.zygisk_install_button,
            self.systemless_hosts_button,
        ]
        self.magisk_db_buttons = [
            self.enable_zygisk_button,
            self.disable_zygisk_button,
            self.enable_denylist_button,
            self.disable_denylist_button,
            self.superuser_access_button,
        ]

        # Label for managing denylist and SU Permissions
        management_label = wx.StaticText(parent=self, id=wx.ID_ANY, label=_("To manage denylist or to manage SU permissions, use PixelFlasher's App Manager feature."))
        management_label.SetToolTip(_("Use Pixelflasher's App Manager functionality to add/remove items to denylist or su permissions."))
        font = management_label.GetFont()
        font.SetStyle(wx.FONTSTYLE_ITALIC)
        management_label.SetFont(font)

        # populate the list
        res = self.PopulateList()
        if res == -1:
            self.Close()
            return
        self.add_magisk_details()

        # Sizers
        pad = dip(self, 10)
        pad_sm = dip(self, 5)
        message_sizer = wx.BoxSizer(wx.HORIZONTAL)
        message_sizer.Add((0, 0), 1, wx.EXPAND, pad_sm)
        message_sizer.Add(self.message_label, 0, wx.ALL, pad)
        message_sizer.Add((0, 0), 1, wx.EXPAND, pad_sm)

        h_buttons_sizer = wx.BoxSizer(wx.HORIZONTAL)
        h_buttons_sizer.Add((0, 0), 1, wx.EXPAND, pad_sm)
        h_buttons_sizer.Add(self.ok_button, 0, wx.ALL, pad)
        h_buttons_sizer.Add(self.cancel_button, 0, wx.ALL, pad)
        h_buttons_sizer.Add((0, 0), 1, wx.EXPAND, pad_sm)

        pad_xs = dip(bp, 2)
        v_buttons_sizer = wx.BoxSizer(wx.VERTICAL)
        for btn in top_sidebar_buttons:
            btn.SetMinSize(wx.DefaultSize)
            v_buttons_sizer.Add(btn, 0, wx.EXPAND | wx.TOP, pad_xs)
        for idx, btn in enumerate(self.magisk_db_buttons):
            btn.SetMinSize(wx.DefaultSize)
            flags = wx.EXPAND | wx.TOP | wx.LEFT | wx.RIGHT
            if idx == len(self.magisk_db_buttons) - 1:
                flags |= wx.BOTTOM
            magisk_db_sizer.Add(btn, 0, flags, pad_xs)
        v_buttons_sizer.Add(magisk_db_sizer, 0, wx.EXPAND | wx.TOP, pad_sm)
        self.refresh_button.SetMinSize(wx.DefaultSize)
        v_buttons_sizer.Add(self.refresh_button, 0, wx.EXPAND | wx.TOP, pad_sm)
        v_buttons_sizer.Add(self.staticline1, 0, wx.EXPAND | wx.TOP, pad_sm)

        bp_outer = wx.BoxSizer(wx.VERTICAL)
        bp_outer.Add(v_buttons_sizer, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, pad_sm)
        bp.SetSizer(bp_outer)
        vscroll_w = wx.SystemSettings.GetMetric(wx.SYS_VSCROLL_X, bp)
        if vscroll_w <= 0:
            vscroll_w = dip(bp, 18)
        bp.SetMinSize(wx.Size(bp_outer.CalcMin().width + vscroll_w + dip(bp, 4), -1))

        modules_sizer = wx.BoxSizer(wx.VERTICAL)
        modules_sizer.Add(self.list, 2, wx.EXPAND | wx.ALL, pad)
        modules_sizer.Add(self.html, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, pad)

        outside_modules_sizer = wx.BoxSizer(wx.HORIZONTAL)
        outside_modules_sizer.Add(modules_sizer, 1, wx.EXPAND | wx.ALL, 0)
        outside_modules_sizer.Add(bp, 0, wx.EXPAND | wx.ALL, 0)

        vSizer = wx.BoxSizer(wx.VERTICAL)
        vSizer.Add(message_sizer, 0, wx.EXPAND, pad_sm)
        vSizer.Add(self.modules_label, 0, wx.LEFT, pad)
        vSizer.Add(outside_modules_sizer, 1, wx.EXPAND, 0)
        vSizer.Add(management_label, 0, wx.LEFT | wx.RIGHT, pad)
        vSizer.Add(h_buttons_sizer, 0, wx.EXPAND, pad_sm)

        self.SetSizer(vSizer)
        saved_w = config.magisk_width if config else None
        saved_h = config.magisk_height if config else None
        is_dip = getattr(config, 'geometry_in_dip', True) if config else True

        def _sync_magisk_size(cfg, geom):
            if "w" in geom and "h" in geom:
                cfg.magisk_width, cfg.magisk_height = geom["w"], geom["h"]

        attach_window_geometry(
            self,
            "magisk_modules",
            default_dip=(MAGISK_WIDTH, MAGISK_HEIGHT),
            min_dip=(560, 420),
            max_ratio=0.92,
            legacy_width=saved_w,
            legacy_height=saved_h,
            legacy_is_dip=is_dip,
            on_save=_sync_magisk_size,
        )
        self.Layout()

        # Connect Events
        self.ok_button.Bind(wx.EVT_BUTTON, self.onOk)
        self.install_module_button.Bind(wx.EVT_BUTTON, self.onInstallModule)
        self.update_module_button.Bind(wx.EVT_BUTTON, self.onUpdateModule)
        self.uninstall_module_button.Bind(wx.EVT_BUTTON, self.onUninstallModule)
        self.run_action_button.Bind(wx.EVT_BUTTON, self.onRunModuleAction)
        self.pif_install_button.Bind(wx.EVT_BUTTON, self.onInstallPif)
        self.zygisk_install_button.Bind(wx.EVT_BUTTON, self.onInstallZygiskModule)
        self.systemless_hosts_button.Bind(wx.EVT_BUTTON, self.onSystemlessHosts)
        self.enable_zygisk_button.Bind(wx.EVT_BUTTON, self.onEnableZygisk)
        self.disable_zygisk_button.Bind(wx.EVT_BUTTON, self.onDisableZygisk)
        self.enable_denylist_button.Bind(wx.EVT_BUTTON, self.onEnableDenylist)
        self.disable_denylist_button.Bind(wx.EVT_BUTTON, self.onDisableDenylist)
        self.superuser_access_button.Bind(wx.EVT_BUTTON, self.onSuperuserAccess)
        self.refresh_button.Bind(wx.EVT_BUTTON, self.onRefresh)
        self.cancel_button.Bind(wx.EVT_BUTTON, self.onCancel)
        self.Bind(wx.EVT_LIST_ITEM_SELECTED, self.onItemSelected, self.list)
        self.html.Bind(wx.EVT_CONTEXT_MENU, self.onContextMenu)
        self.list.Bind(wx.EVT_LEFT_DOWN, self.onModuleSelection)
        self.Bind(wx.EVT_SIZE, self.OnResize)
        self.Bind(wx.EVT_CLOSE, self.onCancel)

        # Autosize the dialog
        # self.list.PostSizeEventToParent()
        # self.SetSizerAndFit(vSizer)
        # a = self.list.GetViewRect()
        # self.SetSize(vSizer.MinSize.Width + 120, vSizer.MinSize.Height + 140)

        print("\nOpening Modules Manager ...")

    # -----------------------------------------------
    #              Function PopulateList
    # -----------------------------------------------
    def PopulateList(self, refresh=False):
        assert self.device is not None
        if not refresh and hasattr(self.device, 'wait_for_module_updates'):
            self.device.wait_for_module_updates()

        su_lower = (self.device.su_version or '').lower()
        if "apatch" in su_lower:
            modules = self.device.get_apatch_detailed_modules(refresh)
            self.systemless_hosts_button.Enable(False)
        elif is_ksu_su_version(su_lower):
            modules = self.device.get_ksu_detailed_modules(refresh)
            self.systemless_hosts_button.Enable(False)
        else:
            modules = self.device.get_magisk_detailed_modules(refresh)
            self.systemless_hosts_button.Enable(bool(self.device.rooted))

        # Enable Magisk DB buttons iff /data/adb/magisk.db exists (even when rooted with another solution)
        has_magisk_db = False
        if self.device.rooted:
            res_db, unused = self.device.check_file('/data/adb/magisk.db', with_su=True, verbose=False)
            has_magisk_db = (res_db == 1)
        for btn in self.magisk_db_buttons:
            btn.Enable(has_magisk_db)

        self.pif_install_button.Enable(bool(self.device.rooted))
        if not self.device.rooted:
            self.install_module_button.Enable(False)
            self.update_module_button.Enable(False)
            self.uninstall_module_button.Enable(False)
            self.run_action_button.Enable(False)
            self.zygisk_install_button.Enable(False)
            self.systemless_hosts_button.Enable(False)
            self.refresh_button.Enable(False)

        self.list.InsertColumn(0, _('ID'), width = -1)
        self.list.InsertColumn(1, _('Name'), width = -1)
        self.list.InsertColumn(2, _('Version'), wx.LIST_FORMAT_LEFT, -1)
        self.list.InsertColumn(3, _('VersionCode'), wx.LIST_FORMAT_LEFT, -1)
        self.list.InsertColumn(4, _('Description'), wx.LIST_FORMAT_LEFT,  -1)
        if sys.platform == "win32":
            theme.apply_list_header_style(self.list, get_list_header_font(self, bold=True), accent_text=True)

        self.list.EnableCheckBoxes()
        if modules:
            i = 0
            for module in modules:
                if module.id == '' and module.name == '' or module.dirname == '*':
                    continue
                if module.id == '':
                    if len(modules) == 1:
                        continue
                    else:
                        index = self.list.InsertItem(i, module.dirname)
                else:
                    index = self.list.InsertItem(i, module.id)

                # disable pif button if it is already installed.
                if module.id in ["playintegrityfix", "playintegrityfork"] and "Play Integrity" in module.name:
                    if module.name == "Play Integrity Fork":
                        res, unused = self.device.check_file('/data/adb/modules/playintegrityfork', True, False)
                        pif_module_path = '/data/adb/modules/playintegrityfork' if res == 1 else '/data/adb/modules/playintegrityfix'
                        self.pif_json_path = f'{pif_module_path}/custom.pif.json'
                    elif module.name == "tricky_store":
                        self.pif_json_path = '/data/adb/tricky_store/spoof_build_vars'
                    elif module.name != "Play Integrity NEXT":
                        self.pif_json_path = '/data/adb/pif.json'
                    if module.version in ["PROPS-v2.1", "PROPS-v2.0"]:
                        self.pif_json_path = '/data/adb/modules/playintegrityfix/pif.json'

                # disable Systemless Hosts button if it is already installed.
                if module.id == "hosts" and module.name == "Systemless Hosts":
                    self.systemless_hosts_button.Enable(False)

                self.list.SetItemColumnImage(i, 0, -1)
                with contextlib.suppress(Exception):
                    if module.updateAvailable:
                        self.list.SetItemColumnImage(i, 0, 0)

                self.list.SetItem(index, 1, module.name)
                self.list.SetItem(index, 2, module.version)
                self.list.SetItem(index, 3, module.versionCode)
                self.list.SetItem(index, 4, module.description)

                if module.state == 'enabled':
                    self.list.CheckItem(index, check=True)
                elif module.state == 'remove':
                    self.list.SetItemTextColour(index, theme.get_muted_colour())

                i += 1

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

    # -----------------------------------------------
    #                  add_magisk_details
    # -----------------------------------------------
    def add_magisk_details(self):
        device = get_phone()
        if not device:
            return

        root_app_name, manager_version, root_version = device.get_active_rooting_app_info()
        self.root_app_name = root_app_name
        lbl_manager = f"{root_app_name} Manager Version:"
        lbl_version = f"{root_app_name} Version:"
        pad_w = max(len(lbl_manager), len(lbl_version)) + 2
        data = f"{lbl_manager:<{pad_w}}{manager_version}\n"
        if device.rooted:
            data += f"{lbl_version:<{pad_w}}{root_version}\n"
        data += f"\n{root_app_name} Modules"
        self.modules_label.SetLabel(data)
        self.modules_label.SetToolTip(_("Enable / Disable %s modules") % root_app_name)
        self.install_module_button.SetToolTip(_("Install %s module.") % root_app_name)
        self.update_module_button.SetToolTip(_("Update %s module.") % root_app_name)
        if self.uninstall_module_button.GetLabel() == _('Restore Module'):
            self.uninstall_module_button.SetToolTip(_("Restore %s module.") % root_app_name)
        else:
            self.uninstall_module_button.SetToolTip(_("Uninstall %s module.") % root_app_name)
        self.refresh_button.SetToolTip(_("Refresh %s modules list.") % root_app_name)

    # -----------------------------------------------
    #                  __del__
    # -----------------------------------------------
    def __del__(self):
        pass

    # -----------------------------------------------
    #                  onModuleSelection
    # -----------------------------------------------
    def onModuleSelection(self, event):
        x,y = event.GetPosition()
        row,flags = self.list.HitTest((x,y))
        if row == -1:
            self.uninstall_module_button.Enable(False)
            self.uninstall_module_button.SetLabel(_('Uninstall Module'))
            self.uninstall_module_button.SetToolTip(_("Uninstall %s module.") % self.root_app_name)
            self.run_action_button.Enable(False)
        else:
            self.uninstall_module_button.Enable(True)
            if self.list.GetItemTextColour(row) == theme.get_muted_colour():
                self.uninstall_module_button.SetLabel(_('Restore Module'))
                self.uninstall_module_button.SetToolTip(_("Restore %s module.") % self.root_app_name)
            else:
                self.uninstall_module_button.SetLabel(_('Uninstall Module'))
                self.uninstall_module_button.SetToolTip(_("Uninstall %s module.") % self.root_app_name)
        event.Skip()

    # -----------------------------------------------
    #                  onItemSelected
    # -----------------------------------------------
    def onItemSelected(self, event):
        self.currentItem = event.Index
        device = get_phone()
        if not device:
            return
        if not device.rooted:
            return
        print(f"Magisk Module {self.list.GetItemText(self.currentItem)} is selected.")
        # puml(f":Select Magisk Module {self.list.GetItemText(self.currentItem)};\n")

        # Get the module object for the selected item
        su_ver = self.device.su_version if self.device else ''
        if "apatch" in su_ver.lower():
            modules = device.get_apatch_detailed_modules(refresh=False)
        elif is_ksu_su_version(su_ver):
            modules = device.get_ksu_detailed_modules(refresh=False)
        else:
            modules = device.get_magisk_detailed_modules(refresh=False)
        self.module = modules[self.currentItem]
        theme.set_themed_html(self.html, "")
        if self.module.updateAvailable:
            self.update_module_button.Enable(True)
        if self.module.updateDetails and self.module.updateDetails.changelog:
            changelog_md = f"# Change Log:\n{self.module.updateDetails.changelog}"
            self.outputMessage(changelog_md)
        else:
            self.update_module_button.Enable(False)
        # if module has has_action then enable run action button
        if self.module.hasAction == 'True' or "apatch" in su_ver.lower() or is_ksu_su_version(su_ver):
            self.run_action_button.Enable(True)
        else:
            self.run_action_button.Enable(False)
        event.Skip()

    # -----------------------------------------------
    #                  outputMessage
    # -----------------------------------------------
    def outputMessage(self, md_message):
        # convert markdown to html
        html_message = markdown.markdown(md_message)
        theme.set_themed_html(self.html, html_message)

    # -----------------------------------------------
    #                  onCancel
    # -----------------------------------------------
    def onCancel(self, e):
        if getattr(self, '_operation_in_progress', False):
            print("An operation is currently in progress. Please wait for it to complete.")
            if isinstance(e, wx.CloseEvent) and e.CanVeto():
                e.Veto()
            return
        self.EndModal(wx.ID_CANCEL)

    # -----------------------------------------------
    #             _get_action_controls
    # -----------------------------------------------
    def _get_action_controls(self):
        return [
            self.list,
            self.ok_button,
            self.cancel_button,
            self.install_module_button,
            self.update_module_button,
            self.uninstall_module_button,
            self.run_action_button,
            self.pif_install_button,
            self.zygisk_install_button,
            self.systemless_hosts_button,
            self.refresh_button,
            *self.magisk_db_buttons,
        ]

    # -----------------------------------------------
    #          _set_operation_in_progress
    # -----------------------------------------------
    def _set_operation_in_progress(self, busy: bool):
        if busy:
            self._operation_in_progress = True
            self._saved_control_states = [
                (ctrl, ctrl.IsEnabled()) for ctrl in self._get_action_controls()
            ]
            for ctrl, _was_enabled in self._saved_control_states:
                ctrl.Enable(False)
            self._on_spin('start')
        else:
            self._operation_in_progress = False
            for ctrl, was_enabled in self._saved_control_states:
                with contextlib.suppress(Exception):
                    ctrl.Enable(was_enabled)
            self._saved_control_states = []
            self._on_spin('stop')

    # -----------------------------------------------
    #            _format_output_markdown
    # -----------------------------------------------
    @staticmethod
    def _format_output_markdown(header_md: str, output_lines: list[str]) -> str:
        if not output_lines:
            return header_md
        indented = "\n".join(f"    {line}" for line in output_lines)
        return f"{header_md}\n\n{indented}"

    # -----------------------------------------------
    #             _run_async_operation
    # -----------------------------------------------
    def _run_async_operation(self, status_title: str, worker_fn, on_done, error_label: str = "module operation"):
        if self._operation_in_progress:
            return

        self._set_operation_in_progress(True)
        output_lines: list[str] = []
        output_lock = threading.Lock()
        update_scheduled = [False]

        self.outputMessage(f"### {status_title}\n\nPlease wait...")

        def _flush_html():
            with output_lock:
                update_scheduled[0] = False
                if not self._operation_in_progress:
                    return
                snapshot = list(output_lines)
            if not self or self.IsBeingDeleted():
                return
            self.outputMessage(self._format_output_markdown(f"### {status_title}", snapshot))

        def _on_line(line: str):
            should_schedule = False
            with output_lock:
                output_lines.append(line)
                if not update_scheduled[0]:
                    update_scheduled[0] = True
                    should_schedule = True
            if should_schedule:
                with contextlib.suppress(Exception):
                    wx.CallAfter(_flush_html)

        def _worker():
            result = None
            error = None
            try:
                result = worker_fn(_on_line)
            except Exception as exc:
                error = exc
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during {error_label}")
                traceback.print_exc()

            with output_lock:
                final_lines = list(output_lines)

            def _finish():
                if not self or self.IsBeingDeleted():
                    return
                try:
                    self._set_operation_in_progress(False)
                    on_done(result, error, final_lines)
                except Exception:
                    traceback.print_exc()

            wx.CallAfter(_finish)

        threading.Thread(target=_worker, name="pf-module-op", daemon=True).start()

    # -----------------------------------------------
    #                  onEnableZygisk
    # -----------------------------------------------
    def onEnableZygisk(self, e):
        try:
            device = get_phone(True)
            if not device:
                return
            if not device.rooted:
                return
            print("Enable Zygisk")
            self._on_spin('start')
            res = device.magisk_enable_zygisk(True)
            if res == 0:
                self.outputMessage(_("## You need to reboot your device for the changes to take effect."))
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception in function onEnableZygisk")
            traceback.print_exc()
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  onDisableZygisk
    # -----------------------------------------------
    def onDisableZygisk(self, e):
        try:
            device = get_phone(True)
            if not device:
                return
            if not device.rooted:
                return
            print("Disable Zygisk")
            self._on_spin('start')
            res = device.magisk_enable_zygisk(False)
            if res == 0:
                self.outputMessage(_("## You need to reboot your device for the changes to take effect."))
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception in function onDisableZygisk")
            traceback.print_exc()
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  onEnableDenylist
    # -----------------------------------------------
    def onEnableDenylist(self, e):
        try:
            device = get_phone(True)
            if not device:
                return
            if not device.rooted:
                return
            print("Enable Denylist")
            self._on_spin('start')
            device.magisk_enable_denylist(True)
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception in function onEnableDenylist")
            traceback.print_exc()
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  onDisableDenylist
    # -----------------------------------------------
    def onDisableDenylist(self, e):
        try:
            device = get_phone(True)
            if not device:
                return
            if not device.rooted:
                return
            print("Disable Denylist")
            self._on_spin('start')
            device.magisk_enable_denylist(False)
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception in function onDisableDenylist")
            traceback.print_exc()
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  onSuperuserAccess
    # -----------------------------------------------
    def onSuperuserAccess(self, e):
        try:
            device = get_phone(True)
            if not device:
                return
            if not device.rooted:
                return
            buttons_text = [_("Disabled"), _("Apps Only"), _("ADB Only"), _("Apps and ADB"), _("Cancel")]
            dlg = MessageBoxEx(
                parent=self,
                title=_('Magisk'),
                message=_("Superuser Access"),
                button_texts=buttons_text,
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
                geometry_key="msg_magisk_superuser_access",
            )
            result = dlg.ShowModal()
            dlg.Destroy()
            print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed {buttons_text[result -1]}")
            value = None
            if result <= 4:
                value = str(result - 1)
            else:
                print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Cancel.")
                print("Aborting ...\n")
                return -1

            self._on_spin('start')
            debug(f"Superuser Access: {value}")
            res = device.magisk_modify_root_access(value)
            if res == 0:
                self.outputMessage(_("## You need to reboot your device for the changes to take effect."))
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception in function onSuperuserAccess")
            traceback.print_exc()
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  onRefresh
    # -----------------------------------------------
    def onRefresh(self, e):
        self.refresh_modules()

    # -----------------------------------------------
    #                  onSystemlessHosts
    # -----------------------------------------------
    def onSystemlessHosts(self, e):
        try:
            device = get_phone(True)
            if not device:
                return
            if not device.rooted:
                return
            print("Add Systemless Hosts")
            self._on_spin('start')
            device.magisk_add_systemless_hosts()
            self.refresh_modules()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception in function onSystemlessHosts")
            traceback.print_exc()
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  onInstallPif
    # -----------------------------------------------
    def onInstallPif(self, e):
        try:
            device = get_phone(True)
            if not device:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: You must first select a valid device.")
                return
            if not device.rooted:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: The selected device is not rooted.")
                return
            buttons_text = [_("osm0sis PlayIntegrityFork"), "TrickyStore", "Tricky Store OSS", "TEESimulator", "TEESimulator-RS", "TargetedFix", _("Cancel")]
            dlg = MessageBoxEx(
                parent=self,
                title=_('PIF Module'),
                message=_("Select the module you want to install"),
                button_texts=buttons_text,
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
                geometry_key="msg_install_pif_module",
            )
            result = dlg.ShowModal()
            dlg.Destroy()
            print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed {buttons_text[result -1]}")
            module_update_url = None
            gh_latest_url = None
            if result == 1:
                module_update_url = OSM0SIS_PIF_UPDATE_URL
            elif result == 2:
                gh_latest_url = get_gh_latest_release_asset_regex('5ec1cff', 'TrickyStore', r'^Tricky\-Store.*\-release\.zip$')
            elif result == 3:
                gh_latest_url = get_gh_latest_release_asset_regex('beakthoven', 'TrickyStoreOSS', r'^Tricky\-Store\-OSS.*\-Release\.zip$')
            elif result == 4:
                gh_latest_url = get_gh_latest_release_asset_regex('JingMatrix', 'TEESimulator', r'^TEESimulator.*\-Release\.zip$')
            elif result == 5:
                gh_latest_url = get_gh_latest_release_asset_regex('Enginex0', 'TEESimulator-RS', r'^TEESimulator-RS.*\-Release\.zip$')
            elif result == 6:
                module_update_url = TARGETEDFIX_UPDATE_URL
                # gh_latest_url = get_gh_latest_release_asset_regex('VisionR1', 'TargetedFix', r'^TargetedFix.*\.zip$')
                # gh_latest_url = get_gh_pre_release_asset_regex('VisionR1', 'TargetedFix', r'^TargetedFix.*\.zip$')
            else:
                print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Cancel.")
                print("Aborting ...\n")
                return -1

            url = None
            if gh_latest_url is not None:
                url = gh_latest_url
            elif module_update_url is not None:
                url_obj = check_module_update(module_update_url)
                if url_obj is not None:
                    url = url_obj.zipUrl
            if url is None or url == '':
                print(f"{datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to get module download link.")
                print("Aborting ...\n")
                return -1

            def _worker(on_line):
                downloaded_file_path = download_file(url)
                if not downloaded_file_path or downloaded_file_path == 'ERROR':
                    return -1
                print(f"Installing Play Integrity Fix (PIF) module. URL: {downloaded_file_path} ...")
                return device.magisk_install_module(downloaded_file_path, on_line=on_line)

            def _on_done(res, error, output_lines):
                if res == 0:
                    self.outputMessage(
                        self._format_output_markdown(
                            _("## You need to reboot your device to complete the installation."),
                            output_lines,
                        )
                    )
                else:
                    self.outputMessage(
                        self._format_output_markdown(
                            "### ❌ Failed to install Play Integrity Fix module",
                            output_lines,
                        )
                    )
                self.refresh_modules()

            self._run_async_operation(
                _("Installing Play Integrity Fix module ..."),
                _worker,
                _on_done,
                error_label="Play Integrity Fix module installation.",
            )
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during Play Integrity Fix module installation.")
            traceback.print_exc()
            self._on_spin('stop')

    # -----------------------------------------------
    #                  onInstallZygiskModule
    # -----------------------------------------------
    def onInstallZygiskModule(self, e):
        try:
            device = get_phone(True)
            if not device:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: You must first select a valid device.")
                return
            if not device.rooted:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: The selected device is not rooted.")
                return
            buttons_text = [_("ZygiskNext"), _("ReZygisk"), _("NeoZygisk"), _("Cancel")]
            dlg = MessageBoxEx(
                parent=self,
                title=_('Zygisk Module'),
                message=_("Select the Zygisk module you want to install"),
                button_texts=buttons_text,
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
                geometry_key="msg_install_zygisk_module",
            )
            result = dlg.ShowModal()
            dlg.Destroy()
            print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed {buttons_text[result -1]}")
            module_update_url = None
            if result == 1:
                module_update_url = ZYGISK_NEXT_UPDATE_URL
            elif result == 2:
                module_update_url = REZYGISK_UPDATE_URL
            elif result == 3:
                module_update_url = NEOZYGISK_UPDATE_URL
            else:
                print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Cancel.")
                print("Aborting ...\n")
                return -1

            url = check_module_update(module_update_url)
            if url is None:
                print(f"{datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to get module download link.")
                print("Aborting ...\n")
                return -1

            def _worker(on_line):
                downloaded_file_path = download_file(url.zipUrl)
                if not downloaded_file_path or downloaded_file_path == 'ERROR':
                    return -1
                print(f"Installing Zygisk module. URL: {downloaded_file_path} ...")
                return device.magisk_install_module(downloaded_file_path, on_line=on_line)

            def _on_done(res, error, output_lines):
                if res == 0:
                    self.outputMessage(
                        self._format_output_markdown(
                            _("## You need to reboot your device to complete the installation."),
                            output_lines,
                        )
                    )
                else:
                    self.outputMessage(
                        self._format_output_markdown(
                            "### ❌ Failed to install Zygisk module",
                            output_lines,
                        )
                    )
                self.refresh_modules()

            self._run_async_operation(
                _("Installing Zygisk module ..."),
                _worker,
                _on_done,
                error_label="Zygisk module installation.",
            )
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during Zygisk module installation.")
            traceback.print_exc()
            self._on_spin('stop')

    # -----------------------------------------------
    #                  onRunModuleAction
    # -----------------------------------------------
    def onRunModuleAction(self, e):
        # run the action.sh script
        try:
            device = get_phone(True)
            if not device:
                return
            if not device.rooted:
                return
            dirname = self.module.dirname if self.module else ''

            def _worker(on_line):
                return device.magisk_run_module_action(dirname, on_line=on_line)

            def _on_done(res, error, output_lines):
                header = (
                    f"### Action completed for {dirname}"
                    if res == 0
                    else f"### ❌ Action failed for {dirname}"
                )
                self.outputMessage(self._format_output_markdown(header, output_lines))

            self._run_async_operation(
                f"Running action for {dirname} ...",
                _worker,
                _on_done,
                error_label="Magisk modules run action.",
            )
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during Magisk modules run action.")
            traceback.print_exc()
            self._on_spin('stop')

    # -----------------------------------------------
    #                  onUninstallModule
    # -----------------------------------------------
    def onUninstallModule(self, e):
        try:
            device = get_phone(True)
            if not device:
                return
            if not device.rooted:
                return
            id = self.list.GetItem(self.currentItem, 0).Text
            name = self.list.GetItem(self.currentItem, 1).Text
            if "apatch" in (self.device.su_version if self.device else '').lower():
                modules = device.get_apatch_detailed_modules()
            elif is_ksu_su_version(self.device.su_version if self.device else ''):
                modules = device.get_ksu_detailed_modules()
            else:
                modules = device.get_magisk_detailed_modules()
            self._on_spin('start')
            for i in range(0, self.list.ItemCount, 1):
                if modules[i].dirname == id:
                    if modules[i].state == 'remove':
                        print(f"Restoring Module {name} ...")
                        res = device.restore_magisk_module(modules[i].dirname)
                    else:
                        print(f"Uninstalling Module {name} ...")
                        res = device.magisk_uninstall_module(modules[i].dirname)
                    if res == 0:
                        modules[i].state = 'remove'
                        self.refresh_modules()
                        self.outputMessage(_("## You need to reboot your device for the changes to take effect."))
                    else:
                        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to remove module: {modules[i].name}")
                    break
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during Magisk modules uninstall")
            traceback.print_exc()
        finally:
            self._on_spin('stop')

    # -----------------------------------------------
    #                  onUpdateModule
    # -----------------------------------------------
    def onUpdateModule(self, e):
        try:
            device = get_phone(True)
            if not device:
                return
            if not device.rooted:
                return
            id = self.list.GetItem(self.currentItem, 0).Text
            name = self.list.GetItem(self.currentItem, 1).Text
            print(f"Updating Module {name} ...")
            if self.module and self.module.updateAvailable and self.module.updateDetails and (self.module.id and self.module.id == id) and (self.module.name and self.module.name == name):
                url = self.module.updateDetails.zipUrl

                def _worker(on_line):
                    print(f"Downloading Module: {name} URL: {url} ...")
                    downloaded_file_path = download_file(url)
                    if not downloaded_file_path or downloaded_file_path == 'ERROR':
                        return -1
                    return device.magisk_install_module(downloaded_file_path, on_line=on_line)

                def _on_done(res, error, output_lines):
                    if res == 0:
                        self.outputMessage(
                            self._format_output_markdown(
                                _("## You need to reboot your device to complete the update."),
                                output_lines,
                            )
                        )
                    else:
                        self.outputMessage(
                            self._format_output_markdown(
                                f"### ❌ Failed to update {name}",
                                output_lines,
                            )
                        )
                    self.refresh_modules()

                self._run_async_operation(
                    f"Updating {name} ...",
                    _worker,
                    _on_done,
                    error_label="modules update",
                )
            else:
                self.refresh_modules()
        except Exception as e:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Exception during modules update")
            traceback.print_exc()
            self._on_spin('stop')

    # -----------------------------------------------
    #                  onInstallModule
    # -----------------------------------------------
    def onInstallModule(self, e):
        device = get_phone(True)
        if not device:
            return
        if not device.rooted:
            return
        print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Install Module.")
        with wx.FileDialog(self, _("Select %s module file to install") % self.root_app_name, '', '', wildcard=f"{self.root_app_name} Modules (*.zip)|*.zip", style=wx.FD_OPEN) as fileDialog:
            if fileDialog.ShowModal() == wx.ID_CANCEL:
                print("User cancelled module install.")
                return
            # save the current contents in the file
            pathname = fileDialog.GetPath()
            print(f"\nSelected {pathname} for installation.")
            module_basename = os.path.basename(pathname)

            def _worker(on_line):
                return device.magisk_install_module(pathname, on_line=on_line)

            def _on_done(res, error, output_lines):
                if isinstance(error, IOError):
                    wx.LogError(_("Cannot install module file '%s'.") % pathname)
                elif res == 0:
                    self.outputMessage(
                        self._format_output_markdown(
                            _("## You need to reboot your device to complete the installation."),
                            output_lines,
                        )
                    )
                else:
                    self.outputMessage(
                        self._format_output_markdown(
                            f"### ❌ Failed to install {module_basename}",
                            output_lines,
                        )
                    )
                self.refresh_modules()

            self._run_async_operation(
                f"Installing {module_basename} ...",
                _worker,
                _on_done,
                error_label="module installation",
            )

    # -----------------------------------------------
    #                  onContextMenu
    # -----------------------------------------------
    def onContextMenu(self, event):
        menu = wx.Menu()
        copy_item = menu.Append(wx.ID_COPY, _("Copy"))
        select_all_item = menu.Append(wx.ID_SELECTALL, _("Select All"))
        self.Bind(wx.EVT_MENU, self.onCopy, copy_item)
        self.Bind(wx.EVT_MENU, self.onSelectAll, select_all_item)

        self.PopupMenu(menu)
        menu.Destroy()

    # -----------------------------------------------
    #                  onCopy
    # -----------------------------------------------
    def onCopy(self, event):
        self.html.CopySelectedText()

    # -----------------------------------------------
    #                  onSelectAll
    # -----------------------------------------------
    def onSelectAll(self, event):
        self.html.SelectAll()

    # -----------------------------------------------
    #                  onOk
    # -----------------------------------------------
    def onOk(self, e):
        device = get_phone(True)
        if not device:
            self.EndModal(wx.ID_OK)
            return
        if not device.rooted:
            self.EndModal(wx.ID_OK)
        print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Ok.")
        if "apatch" in (self.device.su_version if self.device else '').lower():
            modules = device.get_apatch_detailed_modules()
        elif is_ksu_su_version(self.device.su_version if self.device else ''):
            modules = device.get_ksu_detailed_modules()
        else:
            modules = device.get_magisk_detailed_modules()
        for i in range(0, self.list.ItemCount, 1):
            if modules[i].state == 'enabled':
                module_state = True
            else:
                module_state = False
            list_state = self.list.IsItemChecked(i)

            if list_state == module_state:
                print(f"Module: {modules[i].name:<36} state has not changed,   Nothing to do. [Kept {modules[i].state.upper()}]")
            elif list_state:
                print(f"Module: {modules[i].name:<36} state has changed,       ENABLING  the module ...")
                res = device.enable_magisk_module(modules[i].dirname)
                if res == 0:
                    modules[i].state = 'enabled'
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to disable module: {modules[i].name}")
            else:
                print(f"Module: {modules[i].name:<36} state has changed,       DISABLING the module ...")
                res = device.disable_magisk_module(modules[i].dirname)
                if res == 0:
                    modules[i].state = 'disabled'
                else:
                    print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Failed to disable module: {modules[i].name}")
        print('')
        self.EndModal(wx.ID_OK)

    # -----------------------------------------------
    #                  _on_spin
    # -----------------------------------------------
    def _on_spin(self, state):
        wx.YieldIfNeeded()
        on_spin = getattr(self.Parent, '_on_spin', None)
        if state == 'start':
            self.SetCursor(wx.Cursor(wx.CURSOR_WAIT))
            if callable(on_spin):
                on_spin('start')
        else:
            self.SetCursor(wx.Cursor(wx.CURSOR_ARROW))
            if callable(on_spin):
                on_spin('stop')

    # ----------------------------------------------------------------------------
    #                               refresh_modules
    # ----------------------------------------------------------------------------
    def refresh_modules(self):
        # self.Freeze()
        self.list.ClearAll()
        self.PopulateList(True)
        self.add_magisk_details()
        # self.Thaw

    # -----------------------------------------------
    #                  Layout
    # -----------------------------------------------
    def Layout(self):
        res = super().Layout()
        if hasattr(self, 'buttons_panel') and self.buttons_panel:
            self.buttons_panel.update_virtual_size()
        return res

    # -----------------------------------------------
    #                  OnResize
    # -----------------------------------------------
    def OnResize(self, event):
        self.resizing = True
        dip_wh = save_window_size_dip(self)
        parent_config = getattr(self.Parent, 'config', None)
        if dip_wh is not None and parent_config is not None:
            parent_config.magisk_width, parent_config.magisk_height = dip_wh

        self.Layout()
        event.Skip(True)

