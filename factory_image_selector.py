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
from urllib.parse import urlparse

import wx
from i18n import _
from ui_scaling import dip, attach_window_geometry, make_button


def show_factory_image_dialog(parent, title, instruction, root_label, nodes, size=(850, 620), download_button=False, geometry_key="factory_image_selector"):
    dialog = wx.Dialog(parent, title=title, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
    instruction_label = wx.StaticText(dialog, label=instruction)
    tree_ctrl = wx.TreeCtrl(dialog, style=wx.TR_DEFAULT_STYLE | wx.TR_SINGLE)
    root = tree_ctrl.AddRoot(root_label)

    def add_nodes(parent_item, items):
        if not isinstance(items, list):
            return
        for node in items:
            if not isinstance(node, dict):
                continue
            label = str(node.get('label', ''))
            item = tree_ctrl.AppendItem(parent_item, label)
            if 'data' in node:
                tree_ctrl.SetItemData(item, node.get('data'))
            children = node.get('children') or []
            if children:
                add_nodes(item, children)

    add_nodes(root, nodes)
    tree_ctrl.Expand(root)

    button_sizer = wx.BoxSizer(wx.HORIZONTAL)
    ok_button = make_button(dialog, wx.ID_OK, variant="primary")
    cancel_button = make_button(dialog, wx.ID_CANCEL)
    download_btn = None
    button_sizer.AddStretchSpacer()
    button_sizer.Add(ok_button, 0, wx.RIGHT, 5)
    if download_button:
        download_btn = make_button(dialog, wx.ID_ANY, _("Download"))
        button_sizer.Add(download_btn, 0, wx.RIGHT, 5)
    button_sizer.Add(cancel_button, 0)
    ok_button.Enable(False)
    ok_button.SetDefault()
    if download_btn:
        download_btn.Enable(False)

    def update_button_states():
        selected_item = tree_ctrl.GetSelection()
        if selected_item and selected_item != root:
            item_data = tree_ctrl.GetItemData(selected_item)
            is_valid = item_data is not None
            ok_button.Enable(is_valid)
            if download_btn:
                url = item_data.get('url') if isinstance(item_data, dict) else None
                download_btn.Enable(is_valid and bool(url))
        else:
            ok_button.Enable(False)
            if download_btn:
                download_btn.Enable(False)

    def on_tree_selection(event):
        update_button_states()

    tree_ctrl.Bind(wx.EVT_TREE_SEL_CHANGED, on_tree_selection)

    def on_download(event):
        if not download_btn:
            return
        selected_item = tree_ctrl.GetSelection()
        if not selected_item or selected_item == root:
            return
        item_data = tree_ctrl.GetItemData(selected_item)
        if not isinstance(item_data, dict):
            return
        url = item_data.get('url')
        if not url:
            return
        parsed = urlparse(url)
        filename = os.path.basename(parsed.path) if parsed.path else ''
        if not filename:
            filename = "download"

        launched = wx.LaunchDefaultBrowser(url)
        if launched:
            wx.MessageBox(
                _("Opened in your browser. Use it to download:\n%s") % filename,
                _("Download in Browser"),
                style=wx.OK | wx.ICON_INFORMATION,
                parent=dialog,
            )
        else:
            wx.MessageBox(
                _("Unable to open default browser for:\n%s") % url,
                _("Download Error"),
                style=wx.OK | wx.ICON_ERROR,
                parent=dialog,
            )

    if download_btn:
        download_btn.Bind(wx.EVT_BUTTON, on_download)

    pad = dip(dialog, 10)
    dialog_sizer = wx.BoxSizer(wx.VERTICAL)
    dialog_sizer.Add(instruction_label, 0, wx.ALL, pad)
    dialog_sizer.Add(tree_ctrl, 1, wx.EXPAND | wx.ALL, pad)
    dialog_sizer.Add(button_sizer, 0, wx.ALIGN_CENTER | wx.ALL, pad)
    dialog.SetSizer(dialog_sizer)
    attach_window_geometry(
        dialog,
        geometry_key,
        default_dip=size,
        min_dip=(480, 360),
        max_ratio=0.90,
    )
    update_button_states()

    selected_data = None
    if dialog.ShowModal() == wx.ID_OK:
        selected_item = tree_ctrl.GetSelection()
        if selected_item and selected_item != root:
            selected_data = tree_ctrl.GetItemData(selected_item)

    dialog.Destroy()
    return selected_data
