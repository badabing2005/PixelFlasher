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

import sys

import wx
import wx.stc as stc

from runtime import *
from i18n import _
import theme

# ============================================================================
#                               Class FileEditor
# ============================================================================
from ui_scaling import dip, attach_window_geometry, get_mono_font, make_button, make_divider


class FileEditor(wx.Dialog):
    def __init__(self, parent, file_path, language='batch', width=1050, height=700):
        super().__init__(parent=parent, title=_("File Editor"), style=wx.DEFAULT_DIALOG_STYLE|wx.RESIZE_BORDER)

        self.file_path = file_path
        self.language = language
        self.width = width
        self.height = height
        self.create_widgets()
        self.load_file()
        attach_window_geometry(
            self,
            "file_editor",
            default_dip=(self.width, self.height),
            min_dip=(440, 320),
            max_ratio=0.92,
        )

    def create_widgets(self):
        self.text_ctrl = stc.StyledTextCtrl(self)
        font = get_mono_font(self)
        bold_font = get_mono_font(self, bold=True)
        italic_font = get_mono_font(self, italic=True)
        if self.language == "batch":
            lexer = "batch" if sys.platform == "win32" else "bash"
        elif self.language == "json":
            lexer = "json"
        else:
            lexer = "plain"
        theme.apply_stc_theme(self.text_ctrl, lexer, font=font, bold_font=bold_font, italic_font=italic_font)

        self.text_ctrl.SetMarginType(1, stc.STC_MARGIN_NUMBER)
        self.text_ctrl.SetMarginWidth(1, dip(self, 30))

        self.open_folder = make_button(self, label=_("Open Folder"))
        self.open_shell = make_button(self, label=_("Open Shell"))
        self.save_button = make_button(self, label=_("Save and Continue"), variant="primary")
        self.cancel_button = make_button(self, label=_("Cancel and Abort"))
        if sys.platform in ["win32", "darwin"]:
            self.open_folder.SetToolTip(_("Open Folder in working directory"))
            self.open_shell.SetToolTip(_("Open command shell in working directory"))
        else:
            self.open_folder.SetToolTip(_("Open Folder in working directory\nNote: PF_FILEMANAGER needs to be set."))
            self.open_shell.SetToolTip(_("Open Terminal shell in working directory"))
        self.save_button.SetToolTip(_("Save the file and continue."))
        self.cancel_button.SetToolTip(_("Cancel and Abort."))

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.text_ctrl, proportion=1, flag=wx.EXPAND|wx.ALL, border=10)
        sizer.Add(make_divider(self, wx.LI_HORIZONTAL), proportion=0, flag=wx.EXPAND|wx.LEFT|wx.RIGHT, border=10)

        button_sizer = wx.BoxSizer(wx.HORIZONTAL)
        button_sizer.Add((0, 0), 1, wx.EXPAND, 5)
        button_sizer.Add(self.open_folder, proportion=0, flag=wx.ALL, border=5)
        button_sizer.Add(self.open_shell, proportion=0, flag=wx.ALL, border=5)
        button_sizer.Add(self.save_button, proportion=0, flag=wx.ALL, border=5)
        button_sizer.Add(self.cancel_button, proportion=0, flag=wx.ALL, border=5)
        button_sizer.Add((0, 0), 1, wx.EXPAND, 5)
        sizer.Add(button_sizer, proportion=0, flag=wx.EXPAND|wx.LEFT|wx.RIGHT|wx.BOTTOM, border=10)

        self.SetSizer(sizer)

        self.open_folder.Bind(wx.EVT_BUTTON, self.on_open_folder)
        self.open_shell.Bind(wx.EVT_BUTTON, self.on_open_shell)
        self.save_button.Bind(wx.EVT_BUTTON, self.on_save)
        self.cancel_button.Bind(wx.EVT_BUTTON, self.on_cancel)
        self.Bind(wx.EVT_CLOSE, self.on_cancel)
        self.Bind(wx.EVT_SIZE, self._on_resize)
        self.Bind(wx.EVT_SHOW, self._on_show)
        self.text_ctrl.Bind(stc.EVT_STC_CHANGE, self._on_text_change)

        # fix horizontal scroll bar
        self.text_ctrl.SetWrapMode(stc.STC_WRAP_NONE)
        self.text_ctrl.SetScrollWidthTracking(False)
        self.text_ctrl.SetScrollWidth(1)
        self.text_ctrl.SetUseHorizontalScrollBar(False)

        # vertical scrolling
        self.text_ctrl.SetUseVerticalScrollBar(True)

        # center the dialog
        self.CenterOnParent()

        # set tab width
        self.text_ctrl.SetTabWidth(4)

        # set indentation
        self.text_ctrl.SetIndent(4)

    def load_file(self):
        if self.file_path.lower().endswith('.bat'):
            encoding = get_batch_file_encoding(self.file_path)
        else:
            encoding = 'ISO-8859-1'
        with open(self.file_path, 'r', encoding=encoding, errors="strict") as f:
            contents = f.read()
            self.text_ctrl.SetValue(contents)
        wx.CallAfter(update_stc_horizontal_scrollbar, self.text_ctrl)

    def on_open_folder(self, event):
        open_folder(self.Parent, self.file_path, True)

    def on_open_shell(self, event):
        open_terminal(self.Parent, self.file_path, True)

    def on_save(self, event):
        if self.file_path.lower().endswith('.bat'):
            encoding = get_batch_file_encoding(self.file_path)
        else:
            encoding = 'ISO-8859-1'
        with open(self.file_path, 'w', encoding=encoding, errors="strict", newline='\n') as f:
            f.write(self.text_ctrl.GetValue())
        self.EndModal(wx.ID_OK)

    def on_cancel(self, event):
        self.EndModal(wx.ID_CANCEL)

    def _on_text_change(self, event):
        wx.CallAfter(update_stc_horizontal_scrollbar, self.text_ctrl)
        event.Skip()

    def _on_show(self, event):
        if self.IsShown():
            wx.CallAfter(update_stc_horizontal_scrollbar, self.text_ctrl)
        event.Skip()

    def _on_resize(self, event):
        self.Layout()
        wx.CallAfter(update_stc_horizontal_scrollbar, self.text_ctrl)
        event.Skip(True)
