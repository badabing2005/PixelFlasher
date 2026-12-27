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

import webbrowser
from typing import Any
from urllib.parse import urlparse

import pyperclip
import darkdetect
import markdown
import traceback
import wx
from wx import html as wx_html
import wx.lib.mixins.listctrl as listmix
import wx.lib.wxpTag

import images as images
from runtime import *
from constants import *
from i18n import _
import theme
from ui_scaling import (
    dip,
    dip_size,
    create_scaled_image_list,
    attach_window_geometry,
    get_title_font,
    get_list_header_font,
    make_button,
)


# ============================================================================
#                               Class HtmlWindow
# ============================================================================
class HtmlWindow(wx_html.HtmlWindow):
    def OnLinkClicked(self, link):
        webbrowser.open(link.GetHref())

# ============================================================================
#                               Class ListCtrl
# ============================================================================
class ListCtrl(wx.ListCtrl, listmix.ListCtrlAutoWidthMixin):
    def __init__(self, parent, ID, pos=wx.DefaultPosition, size=wx.DefaultSize, style=0):
        wx.ListCtrl.__init__(self, parent, ID, pos, size, style)
        listmix.ListCtrlAutoWidthMixin.__init__(self)

# ============================================================================
#                               Class MagiskDownloads
# ============================================================================
class MagiskDownloads(wx.Dialog):
    def __init__(self, *args, **kwargs):
        style = kwargs.get('style', wx.DEFAULT_DIALOG_STYLE) | wx.RESIZE_BORDER
        kwargs['style'] = style
        wx.Dialog.__init__(self, *args, **kwargs)
        self.SetTitle(_("Download and Install Rooting Application"))
        self.url =  None
        self.channel = None
        self.version = None
        self.versionCode = None
        self.filename = None
        self.release_notes = None
        self.package = None

        vSizer = wx.BoxSizer(wx.VERTICAL)
        message_sizer = wx.BoxSizer(wx.HORIZONTAL)
        message_sizer.Add((0, 0), 1, wx.EXPAND, 5)

        self.message_label = wx.StaticText(self, wx.ID_ANY, wx.EmptyString, wx.DefaultPosition, wx.DefaultSize, 0)
        self.message_label.Wrap(-1)
        self.message_label.Label = _("Select rooting app to install.")
        self.message_label.SetFont(get_title_font(self, scale=1.15, bold=True))

        message_sizer.Add(self.message_label, 0, wx.ALL, dip(self, 10))
        message_sizer.Add((0, 0), 1, wx.EXPAND, 5)

        vSizer.Add(message_sizer, 0, wx.EXPAND, 5)

        list_sizer = wx.BoxSizer(wx.HORIZONTAL)
        # list control
        self.il, [
            self.idx_magisk,
            self.idx_magisk_special,
            self.idx_kernelsu,
            self.idx_kernelsu_next,
            self.idx_apatch,
            self.idx_sukisu,
            self.idx_wild_ksu,
            self.idx_bakasu,
        ] = create_scaled_image_list(
            self,
            [
                images.magisk_48,
                images.magisk_special_48,
                images.kernelsu_48,
                images.kernelsu_next_48,
                images.apatch_48,
                images.sukisu_48,
                images.wild_ksu_48,
                images.bakasu_48,
            ],
            dip_icon_size=16,
        )
        self.list  = ListCtrl(self, -1, size=wx.Size(-1, max(dip(self, 160), self.GetCharHeight() * 10)), style = wx.LC_REPORT)
        self.list.SetImageList(self.il, wx.IMAGE_LIST_SMALL)

        device = get_phone(True)
        if not device:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: You must first select a valid device to be able to install.")
            print("You can still download the rooting app, but you will not be able to install it.")
            parent_win: Any = self.Parent
            parent_win.clear_device_selection()

        apks = get_rooting_app_apks()

        max_url_column_width = dip(self, 500)
        self.list.InsertColumn(0, _('Root App'), width = -1)
        self.list.InsertColumn(1, _('Version'), wx.LIST_FORMAT_LEFT, -1)
        self.list.InsertColumn(2, _('VersionCode'), wx.LIST_FORMAT_LEFT,  -1)
        self.list.InsertColumn(3, _('URL'), wx.LIST_FORMAT_LEFT, -1)
        self.list.SetColumnWidth(3, min(self.list.GetColumnWidth(3), max_url_column_width))
        self.list.InsertColumn(4, _('Package'), wx.LIST_FORMAT_LEFT,  -1)
        if sys.platform == "win32":
            theme.apply_list_header_style(self.list, get_list_header_font(self, bold=True), accent_text=True)

        i = 0
        if not apks:
            return
        for apk in apks:
            index = self.list.InsertItem(i, apk.type if apk.type else '')
            if apk.type:
                apk_type_lower = apk.type.lower()
                if apk_type_lower.startswith('magisk special'):
                    self.list.SetItemColumnImage(i, 0, self.idx_magisk_special)
                elif apk_type_lower.startswith('magisk') and 'zygote' not in apk_type_lower:
                    self.list.SetItemColumnImage(i, 0, self.idx_magisk)
                elif apk_type_lower.startswith('kernelsu-next'):
                    self.list.SetItemColumnImage(i, 0, self.idx_kernelsu_next)
                elif apk_type_lower.startswith('kernelsu'):
                    self.list.SetItemColumnImage(i, 0, self.idx_kernelsu)
                elif apk_type_lower.startswith('apatch'):
                    self.list.SetItemColumnImage(i, 0, self.idx_apatch)
                elif apk_type_lower.startswith('sukisu'):
                    self.list.SetItemColumnImage(i, 0, self.idx_sukisu)
                elif apk_type_lower.startswith('wild_ksu'):
                    self.list.SetItemColumnImage(i, 0, self.idx_wild_ksu)
                elif apk_type_lower.startswith('bakasu'):
                    self.list.SetItemColumnImage(i, 0, self.idx_bakasu)
                else:
                    self.list.SetItemColumnImage(i, 0, -1)
            if apk.version:
                self.list.SetItem(index, 1, apk.version)
            if apk.versionCode:
                self.list.SetItem(index, 2, apk.versionCode)
            if apk.link:
                self.list.SetItem(index, 3, apk.link)
            if apk.package:
                self.list.SetItem(index, 4, apk.package)
            i += 1

        self.list.SetColumnWidth(0, -2)
        grow_column(self.list, 0, 20)
        self.list.SetColumnWidth(1, -2)
        grow_column(self.list, 1, 20)
        self.list.SetColumnWidth(2, -2)
        grow_column(self.list, 2, 20)
        self.list.SetColumnWidth(3, -2)
        grow_column(self.list, 3, 20)
        self.list.SetColumnWidth(3, min(self.list.GetColumnWidth(3), max_url_column_width))  # Set maximum width after growing
        self.list.SetColumnWidth(4, -1)
        grow_column(self.list, 4, 20)

        pad = dip(self, 10)
        list_sizer.Add(self.list, 1, wx.ALL|wx.EXPAND, pad)

        vSizer.Add(list_sizer, 1, wx.EXPAND, dip(self, 5))

        # Release Notes
        self.html = HtmlWindow(self, wx.ID_ANY, size=dip_size(self, 420, 180))
        theme.set_themed_html(self.html, "")
        if "gtk2" in wx.PlatformInfo or "gtk3" in wx.PlatformInfo:
            self.html.SetStandardFonts()
        vSizer.Add(self.html , 1, wx.EXPAND | wx.ALL, pad)

        buttons_sizer = wx.BoxSizer(wx.HORIZONTAL)
        buttons_sizer.Add((0, 0), 1, wx.EXPAND, 5)

        btn_pad = dip(self, 10)
        self.install_button = make_button(self, wx.ID_ANY, _("Install"), wx.DefaultPosition, wx.DefaultSize, 0, variant="primary")
        self.install_button.SetToolTip(_("WARNING! Do not install magisk if you already have a hidden (stub) Magisk installed.\nFirst unhide Magisk before attempting an install."))
        self.install_button.Enable(False)
        buttons_sizer.Add(self.install_button, 0, wx.ALL, btn_pad)

        self.download_button = make_button(self, wx.ID_ANY, _("Download"), wx.DefaultPosition, wx.DefaultSize, 0)
        self.download_button.SetToolTip(_("Download the rooting app."))
        self.download_button.Enable(False)
        buttons_sizer.Add(self.download_button, 0, wx.ALL, btn_pad)

        self.cancel_button = make_button(self, wx.ID_ANY, _("Cancel"), wx.DefaultPosition, wx.DefaultSize, 0)
        buttons_sizer.Add(self.cancel_button, 0, wx.ALL, btn_pad)
        buttons_sizer.Add((0, 0), 1, wx.EXPAND, 5)

        vSizer.Add(buttons_sizer, 0, wx.EXPAND, 5)

        self.SetSizer(vSizer)

        # Connect Events
        self.install_button.Bind(wx.EVT_BUTTON, self._onOk)
        self.download_button.Bind(wx.EVT_BUTTON, self._OnDownloadMagisk)
        self.cancel_button.Bind(wx.EVT_BUTTON, self._onCancel)
        self.list.Bind(wx.EVT_LEFT_DOWN, self._on_apk_selected)
        self.list.Bind(wx.EVT_RIGHT_DOWN, self._onRightDown)
        # for wxMSW
        self.list.Bind(wx.EVT_COMMAND_RIGHT_CLICK, self._onRightClick)
        # for wxGTK
        self.list.Bind(wx.EVT_RIGHT_UP, self._onRightClick)
        self.Bind(wx.EVT_LIST_ITEM_SELECTED, self._onItemSelected, self.list)
        self.Bind(wx.EVT_CLOSE, self._onCancel)

        # Restore saved size/position or autosize in DIPs clamped to the active display
        self.list.PostSizeEventToParent()
        attach_window_geometry(
            self,
            "magisk_downloads",
            default_dip=(960, 720),
            min_dip=(520, 400),
            max_ratio=0.90,
        )

        print("\nOpening Root App Installer / Downloader ...")
        puml(f":Open Root App Installer / Downloader;\n", True)


    # -----------------------------------------------
    #                  _onItemSelected
    # -----------------------------------------------
    def _onItemSelected(self, event):
        self.currentItem = event.Index
        print(f"{self.list.GetItemText(self.currentItem)} is selected.")
        puml(f":Select {self.list.GetItemText(self.currentItem)};\n")
        event.Skip()

    # -----------------------------------------------
    #                  _onRightDown
    # -----------------------------------------------
    def _onRightDown(self, event):
        x = event.GetX()
        y = event.GetY()
        # print("x, y = %s\n" % str((x, y)))
        item, flags = self.list.HitTest((x, y))
        if item != wx.NOT_FOUND and flags & wx.LIST_HITTEST_ONITEM:
            self.list.Select(item)
        event.Skip()

    # -----------------------------------------------
    #                  _onRightClick
    # -----------------------------------------------
    def _onRightClick(self, event):
        # print("OnRightClick %s\n" % self.list.GetItemText(self.currentItem))

        # only do this part the first time so the events are only bound once
        if not hasattr(self, "popupDisable"):
            self.popupCopyURL = wx.NewIdRef()
            self.popupCopyPackageId = wx.NewIdRef()
            self.popupDownloadMagisk = wx.NewIdRef()

            self.Bind(wx.EVT_MENU, self._OnCopyURL, id=self.popupCopyURL)
            self.Bind(wx.EVT_MENU, self._OnCopyPackageId, id=self.popupCopyPackageId)
            self.Bind(wx.EVT_MENU, self._OnDownloadMagisk, id=self.popupDownloadMagisk)

        # build the menu
        menu = wx.Menu()
        menu.Append(self.popupCopyURL, _("Copy URL to Clipboard"))
        menu.Append(self.popupCopyPackageId, _("Copy Package ID to Clipboard"))
        menu.Append(self.popupDownloadMagisk, _("Download Selected Rooting App"))

        # Popup the menu.  If an item is selected then its handler
        # will be called before PopupMenu returns.
        self.PopupMenu(menu)
        menu.Destroy()

    # -----------------------------------------------
    #                  _OnCopyPackageId
    # -----------------------------------------------
    def _OnCopyPackageId(self, event):
        item = self.list.GetItem(self.currentItem, 4)
        pyperclip.copy(item.Text)

    # -----------------------------------------------
    #                  _OnCopyURL
    # -----------------------------------------------
    def _OnCopyURL(self, event):
        item = self.list.GetItem(self.currentItem, 3)
        pyperclip.copy(item.Text)

    # -----------------------------------------------
    #                  _OnDownloadMagisk
    # -----------------------------------------------
    def _OnDownloadMagisk(self, event):
        url = self.list.GetItem(self.currentItem, 3).Text
        version = self.list.GetItem(self.currentItem, 1).Text
        versionCode = self.list.GetItem(self.currentItem, 2).Text
        app = (self.channel or '').replace(' ', '_')
        filename = f"{app}_{version}_{versionCode}.apk"
        dialog = wx.FileDialog(None, _("Save File"), defaultFile=filename, wildcard="All files (*.*)|*.*", style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT)
        if dialog.ShowModal() == wx.ID_OK:
            destination_path = dialog.GetPath()
            print(f"Downloading {destination_path} from {url}...")
            download_file(url=url, filename=destination_path, callback=None, stream=False)

    # -----------------------------------------------
    #                  __del__
    # -----------------------------------------------
    def __del__(self):
        pass

    # -----------------------------------------------
    #                  _onCancel
    # -----------------------------------------------
    def _onCancel(self, e):
        puml(f":Cancelled Magisk Downloader/Installer;\n", True)
        self.EndModal(wx.ID_CANCEL)

    # -----------------------------------------------
    #                  _on_apk_selected
    # -----------------------------------------------
    def _on_apk_selected(self, e):
        x,y = e.GetPosition()
        row,flags = self.list.HitTest((x,y))
        for i in range (0, self.list.ItemCount):
            # deselect all items
            self.list.Select(i, 0)
            item = self.list.GetItem(i)
            # reset colors
            item.SetTextColour(theme.get_text_colour())
            self.list.SetItem(item)
        if row != -1:
            self.list.Select(row)
            item = self.list.GetItem(row)
            if sys.platform == "win32":
                item.SetTextColour(wx.WHITE if theme.is_dark_mode() else theme.get_accent_colour())
            self.list.SetItem(item)
            self.channel = self.list.GetItemText(row, col=0)
            self.version = self.list.GetItemText(row, col=1)
            self.versionCode = self.list.GetItemText(row, col=2)
            self.url = self.list.GetItemText(row, col=3)
            self.filename = os.path.basename(urlparse(self.url).path)
            self.package = self.list.GetItemText(row, col=4)
            device = get_phone()
            apks = get_rooting_app_apks()
            if not apks:
                return
            self.download_button.Enable(True)
            release_notes = apks[row].release_notes
            # convert markdown to html
            self.release_notes = markdown.markdown(release_notes)
            theme.set_themed_html(self.html, self.release_notes)
            if device:
                self.install_button.Enable(True)
        else:
            self.install_button.Enable(False)
            self.download_button.Enable(False)

    # -----------------------------------------------
    #                  _onOk
    # -----------------------------------------------
    def _onOk(self, e):
        proceed = True
        print(f"{datetime.now():%Y-%m-%d %H:%M:%S} User Pressed Ok.")
        app = (self.channel or '').replace(' ', '_')
        filename = f"{app}_{self.version}_{self.versionCode}.apk"
        device = get_phone(True)
        if not device:
            print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: You must first select a valid device to be able to install.")
            return
        if not ensure_device_unlocked(device, parent=self, action_name=_("Install APK")):
            return

        if self.url and 'Namelesswonder' in self.url and not device.has_init_boot:
            print(f"WARNING: The selected Magisk is not supported for your device: {device.hardware}")
            print("         Only Pixel 7 (panther) and Pixel 7 Pro (cheetah) and Pixel 7a (lynx) and Pixel Tablet (tangorpro) are currently supported.")
            print("         See details at: https://xdaforums.com/t/magisk-magisk-zygote64_32-enabling-32-bit-support-for-apps.4521029/")

            title = _("Device Not Supported")
            message_en =  f"ERROR: Your phone model is: {device.hardware}\n\n"
            message_en += "The selected Magisk is not supported for your device\n"
            message_en += "Only Pixel 7 (panther) and Pixel 7 Pro (cheetah) and Pixel 7a (lynx) and Pixel Tablet (tangorpro) are currently supported.\n\n"
            message_en += "Unless you know what you are doing, if you choose to continue\n"
            message_en += "you risk running into serious issues, proceed only if you are absolutely\n"
            message_en += "certain that this is what you want, you have been warned.\n\n"
            message_en += "Click OK to accept and continue.\n"
            message_en += "or Hit CANCEL to abort."
            message =  _("ERROR: Your phone model is: %s\n\n") % device.hardware
            message += _("The selected Magisk is not supported for your device\n")
            message += _("Only Pixel 7 (panther) and Pixel 7 Pro (cheetah) and Pixel 7a (lynx) and Pixel Tablet (tangorpro) are currently supported.\n\n")
            message += _("Unless you know what you are doing, if you choose to continue\n")
            message += _("you risk running into serious issues, proceed only if you are absolutely\n")
            message += _("certain that this is what you want, you have been warned.\n\n")
            message += _("Click OK to accept and continue.\n")
            message += _("or Hit CANCEL to abort.")
            print(f"\n*** Dialog ***\n{message_en}\n______________\n")
            # puml(":Dialog;\n")
            # puml(f"note right\n{message_en}\nend note\n")
            dlg = wx.MessageDialog(None, message, title, wx.CANCEL | wx.OK | wx.ICON_EXCLAMATION)
            result = dlg.ShowModal()
            if result == wx.ID_OK:
                print("User pressed ok.")
                # puml(":User Pressed OK;\n")
            else:
                print("User pressed cancel.")
                print("Aborting ...\n")
                # puml(":User Pressed Cancel to abort;<<#pink>>\n}\n")
                proceed = False
        if proceed:
            self._on_spin('start')
            print(f"Downloading {app}: {self.channel} version: {self.version} versionCode: {self.versionCode} ...")
            download_file(self.url, filename)
            config_path = get_config_path()
            app = os.path.join(config_path, 'tmp', filename)
            package_name = get_apk_package_name(app)
            if not package_name:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Could not determine package name from {app}")
                self._on_spin('stop')
                return
            if device.install_apk(app, fastboot_included = True) != 0:
                self._on_spin('stop')
                return

            self.package = package_name
            self.list.SetItem(self.currentItem, 4, package_name)
            print(f"Installed rooting app package name from manifest: {package_name}")
            package_key = get_rooting_app_package_key(self.channel or '')
            parent_win: Any = self.Parent
            if package_key:
                parent_win.config.rooting_app_packages[package_key] = package_name
                set_rooting_app_packages(parent_win.config.rooting_app_packages)
            parent_win.config.save(get_config_file_path())
            print('')
            self._on_spin('stop')
            self.EndModal(wx.ID_OK)

    # -----------------------------------------------
    #                  _on_spin
    # -----------------------------------------------
    def _on_spin(self, state):
        wx.YieldIfNeeded()
        parent_win: Any = self.Parent
        if state == 'start':
            self.SetCursor(wx.Cursor(wx.CURSOR_WAIT))
            parent_win._on_spin('start')
        else:
            self.SetCursor(wx.Cursor(wx.CURSOR_ARROW))
            parent_win._on_spin('stop')
