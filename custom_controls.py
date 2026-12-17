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
import wx.lib.buttons as buttons
import os
import json
import traceback
import webbrowser
import contextlib
from datetime import datetime
from typing import Any, Optional, overload
from runtime import get_device_images_history_file_path, detect_encoding, puml, get_phone
from i18n import _
from ui_scaling import ModernButton, ModernSurfaceFrame, make_button


# ============================================================================
#                               Class FilePickerComboBox
# ============================================================================
class FilePickerComboBox(wx.Panel):
    def __init__(self, parent, dialog_title=None, wildcard="All files (*.*)|*.*"):
        super(FilePickerComboBox, self).__init__(parent)
        if dialog_title is None:
            dialog_title = _("Select a file")

        self.history_file = get_device_images_history_file_path()
        self.dialog_title = dialog_title
        self.wildcard = wildcard
        self.history = []

        self.combo_box = wx.ComboBox(self, wx.ID_ANY, style=wx.CB_READONLY)
        self.combo_box.SetMinSize(wx.Size(self.FromDIP(100), -1))
        self.browse_button = make_button(self, wx.ID_ANY, _('Browse'))

        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.combo_box, 1, wx.EXPAND)
        sizer.Add(self.browse_button, 0, wx.EXPAND | wx.LEFT, self.FromDIP(3))
        self.SetSizer(sizer)

        self.browse_button.Bind(wx.EVT_BUTTON, self.on_browse)
        self.combo_box.Bind(wx.EVT_MOUSEWHEEL, self.on_mousewheel)

        if os.path.exists(self.history_file):
            try:
                encoding = detect_encoding(self.history_file)
                with open(self.history_file, 'r', encoding=encoding, errors="replace") as f:
                    self.history = json.load(f)
                    self.combo_box.SetItems(self.history)
            except Exception as e:
                print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: encountered an exception during device_images_history_file loading.")
                print(f"Exception: {e}")
                print("Deleting the device_images_history_file to recover ...")
                os.remove(self.history_file)

    def SetButtonLabel(self, label):
        self.browse_button.SetLabel(label)

    def SetButtonWidth(self, width):
        self.browse_button.SetMinSize(wx.Size(width, -1))
        self.Layout()

    def GetButtonWidth(self):
        return self.browse_button.GetSize().GetWidth()

    def GetPickerCtrl(self):
        # Return the browse button to make the interface compatible with wx picker controls.
        return self.browse_button

    def on_browse(self, event):
        file_dialog = wx.FileDialog(self, self.dialog_title, wildcard=self.wildcard)
        if file_dialog.ShowModal() == wx.ID_OK:
            file_path = file_dialog.GetPath()
            if file_path not in self.history:
                self.history.insert(0, file_path)
                self.combo_box.Insert(file_path, 0)
                if len(self.history) > 16:
                    self.history.pop()
                if self.combo_box.Count > 16:
                    self.combo_box.Delete(self.combo_box.Count - 1)
            self.combo_box.SetValue(file_path)
            wx.PostEvent(self.combo_box, wx.CommandEvent(wx.EVT_COMBOBOX.typeId, self.combo_box.GetId()))

    def SetPath(self, path):
        if path and path != '' and path not in self.history:
            self.history.insert(0, path)
            self.combo_box.Insert(path, 0)
            if len(self.history) > 16:
                self.history.pop()
            if self.combo_box.Count > 16:
                self.combo_box.Delete(self.combo_box.Count - 1)
            with open(self.history_file, 'w', encoding='utf-8') as f:
                json.dump(self.history, f)
        self.combo_box.SetValue(path)

    def on_combo_box_change(self, event):
        path = event.GetString()
        if path == '':
            path = self.combo_box.GetValue()
        if not os.path.exists(path):
            self.history.remove(path)
            self.combo_box.Delete(self.combo_box.FindString(path))
        if path in self.history:
            self.history.remove(path)
            self.history.insert(0, path)
            self.combo_box.Delete(self.combo_box.FindString(path))
            self.combo_box.Insert(path, 0)
            self.combo_box.SetValue(path)
            with open(self.history_file, 'w', encoding='utf-8') as f:
                json.dump(self.history, f)

    def Bind(self, event, handler):  # type: ignore[reportIncompatibleMethodOverride]
        if event == wx.EVT_FILEPICKER_CHANGED:
            self.handler = handler
            self.combo_box.Bind(wx.EVT_COMBOBOX, self._on_combo_box_change)

    def _on_combo_box_change(self, event):
        self.handler(event)
        self.on_combo_box_change(event)

    def GetPath(self):
        return self.combo_box.GetStringSelection()

    @overload
    def SetToolTip(self, tip: wx.ToolTip) -> None: ...

    @overload
    def SetToolTip(self, tipString: str) -> None: ...

    def SetToolTip(self, *args: Any, **kwargs: Any) -> None:
        self.combo_box.SetToolTip(*args, **kwargs)

    def on_mousewheel(self, event):
        # Stop the event propagation to disable mouse wheel scrolling
        event.StopPropagation()


# ============================================================================
#                               Class NoScrollComboBox
# ============================================================================
class NoScrollComboBox(wx.ComboBox):
    def __init__(self, *args, **kwargs):
        super(NoScrollComboBox, self).__init__(*args, **kwargs)
        self.Bind(wx.EVT_MOUSEWHEEL, self.on_mousewheel)

    def on_mousewheel(self, event):
        # Stop the event propagation to disable mouse wheel scrolling
        event.StopPropagation()


# ============================================================================
#                               Class NoScrollChoice
# ============================================================================
class NoScrollChoice(wx.Choice):
    def __init__(self, *args, **kwargs):
        super(NoScrollChoice, self).__init__(*args, **kwargs)
        self.Bind(wx.EVT_MOUSEWHEEL, self.on_mousewheel)

    def on_mousewheel(self, event):
        # Stop the event propagation to disable mouse wheel scrolling
        event.StopPropagation()


# ============================================================================
#                               Class DropDownLink
# ============================================================================
class DropDownLink(wx.BitmapButton):
    def __init__(self, parent, id=wx.ID_ANY, bitmap=wx.NullBitmap, pos=wx.DefaultPosition, size=wx.DefaultSize, style=wx.BU_AUTODRAW):
        super().__init__(parent, id, bitmap, pos, size, style)
        self.Bind(wx.EVT_BUTTON, self.OnButtonClick)
        self.popup_menu = wx.Menu()

    def OnButtonClick(self, event):
        self.PopupMenu(self.popup_menu)

    def AddLink(self, label, url, icon=None):
        item = self.popup_menu.Append(wx.ID_ANY, label)
        if icon:
            item.SetBitmap(icon)
        self.Bind(wx.EVT_MENU, lambda event, url=url: self.OnLinkSelected(event, url), item)

    def OnLinkSelected(self, event, url):
        # Handle the selected link here
        print(f"Selected link: {url}")
        open_device_image_download_link(url)


# ============================================================================
#                               Class DropDownButton
# ============================================================================
class _DropDownMenuMixin:
    popup_menu: wx.Menu

    def _init_dropdown(self, owner: wx.Window) -> None:
        owner.Bind(wx.EVT_BUTTON, self.OnButtonClick)
        self.popup_menu = wx.Menu()

    def OnButtonClick(self, event):
        if self.popup_menu.GetMenuItemCount() > 0:
            self.PopupMenu(self.popup_menu)  # type: ignore[attr-defined]
        else:
            event.Skip()

    def AddFunction(self, label, function, icon_bitmap=None, enabled=True):
        item = self.popup_menu.Append(wx.ID_ANY, label)
        item.Enable(enabled)
        if icon_bitmap:
            item.SetBitmap(icon_bitmap)
        self.Bind(wx.EVT_MENU, lambda event, function=function: self.OnFunctionSelected(event, function), item)  # type: ignore[attr-defined]
        return item

    def OnFunctionSelected(self, event, function):
        # Call the selected function here
        function()


if sys.platform == "win32":
    class DropDownButton(ModernButton, _DropDownMenuMixin):
        def __init__(self, parent, id, bitmap, label, pos=wx.DefaultPosition, size=wx.DefaultSize, style=0):
            super().__init__(parent, id, label=label, pos=pos, size=size, style=style)
            if bitmap is not None and bitmap.IsOk():
                super().SetBitmap(bitmap)
                self.SetBitmapPosition(wx.LEFT)
                self.SetBitmapMargins(self.FromDIP(wx.Size(4, 0)))
            self._init_dropdown(self)

        def SetBitmap(self, bitmap, dir: int = wx.LEFT):
            if bitmap is not None and bitmap.IsOk():
                super().SetBitmap(bitmap, dir)
            else:
                print("Invalid bitmap")
else:
    class DropDownButton(wx.Button, _DropDownMenuMixin):
        def __init__(self, parent, id, bitmap, label, pos=wx.DefaultPosition, size=wx.DefaultSize, style=0):
            super().__init__(parent, id, label=label, pos=pos, size=size, style=style)
            if bitmap is not None and bitmap.IsOk():
                super().SetBitmap(bitmap)
                self.SetBitmapPosition(wx.LEFT)
                self.SetBitmapMargins(self.FromDIP(wx.Size(4, 0)))
            self._init_dropdown(self)

        def SetBitmap(self, bitmap, dir: int = wx.LEFT):
            if bitmap is not None and bitmap.IsOk():
                super().SetBitmap(bitmap, dir)
                self.InvalidateBestSize()
            else:
                print("Invalid bitmap")


# ============================================================================
#       Class _ModernPickerBase (Windows Modern Composite Picker Base)
# ============================================================================
class _ModernPickerBase(wx.Panel):
    """Windows-only composite picker using ``wx.TextCtrl`` + ``ModernButton``.

    Preserves the ``wx.DirPickerCtrl`` / ``wx.FilePickerCtrl`` API (``GetPath``,
    ``SetPath``, ``GetTextCtrl``, ``GetPickerCtrl``, ``SetButtonLabel``,
    ``SetButtonWidth``, ``GetButtonWidth``, ``SetToolTip``, and
    ``EVT_DIRPICKER_CHANGED`` / ``EVT_FILEPICKER_CHANGED``) without Win32's
    legacy white-bordered dark-mode button.
    """

    def __init__(
        self,
        parent: wx.Window,
        id: int = wx.ID_ANY,
        path: str = "",
        message: str = "",
        button_label: Optional[str] = None,
        button_width=None,
    ):
        super().__init__(parent, id=id)
        if button_label is None:
            button_label = _("Browse")
        self._message = message
        self._path = path or ""
        self._field_frame = ModernSurfaceFrame(self, field=True)
        self._text_ctrl = wx.TextCtrl(self._field_frame, wx.ID_ANY, value=self._path, style=wx.BORDER_NONE)
        self._text_ctrl.SetMinSize(wx.Size(self.FromDIP(60), -1))
        self._field_frame.set_child(self._text_ctrl)
        self._browse_button = ModernButton(self, wx.ID_ANY, label=button_label)

        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self._field_frame, 1, wx.EXPAND)
        sizer.Add(self._browse_button, 0, wx.EXPAND | wx.LEFT, self.FromDIP(3))
        self.SetSizer(sizer)

        if button_width is not None:
            self.SetButtonWidth(button_width)

        self._browse_button.Bind(wx.EVT_BUTTON, self._on_browse)
        self._text_ctrl.Bind(wx.EVT_TEXT, self._on_text_edited)

    def _event_type(self) -> int:
        raise NotImplementedError

    def _run_dialog(self) -> str:
        raise NotImplementedError

    def _emit_changed(self, new_path: str) -> None:
        evt = wx.FileDirPickerEvent(self._event_type(), self, self.GetId(), new_path)
        wx.PostEvent(self, evt)

    def _on_browse(self, _event: wx.CommandEvent) -> None:
        chosen = self._run_dialog()
        if chosen:
            self._path = chosen
            self._text_ctrl.ChangeValue(chosen)
            self._emit_changed(chosen)

    def _on_text_edited(self, _event: wx.CommandEvent) -> None:
        new_path = self._text_ctrl.GetValue()
        if new_path != self._path:
            self._path = new_path
            self._emit_changed(new_path)

    def GetPath(self) -> str:
        return self._text_ctrl.GetValue()

    def SetPath(self, path: str) -> None:
        self._path = path or ""
        self._text_ctrl.ChangeValue(self._path)

    def GetTextCtrl(self) -> wx.TextCtrl:
        return self._text_ctrl

    def GetPickerCtrl(self) -> ModernButton:
        return self._browse_button

    def SetButtonLabel(self, label: str) -> None:
        self._browse_button.SetLabel(label)

    def SetButtonWidth(self, width: int) -> None:
        self._browse_button.SetMinSize(wx.Size(width, -1))
        self.Layout()

    def GetButtonWidth(self) -> int:
        return self._browse_button.GetSize().GetWidth()

    @overload
    def SetToolTip(self, tip: wx.ToolTip) -> None: ...

    @overload
    def SetToolTip(self, tipString: str) -> None: ...

    def SetToolTip(self, *args: Any, **kwargs: Any) -> None:
        super().SetToolTip(*args, **kwargs)
        self._text_ctrl.SetToolTip(*args, **kwargs)
        self._browse_button.SetToolTip(*args, **kwargs)


# ============================================================================
#                     Class ResizableButtonDirPickerCtrl
# ============================================================================
if sys.platform == "win32":
    class ResizableButtonDirPickerCtrl(_ModernPickerBase):
        # Custom DirPickerCtrl with modern Fluent browse button on Windows.

        def __init__(self, parent, id=wx.ID_ANY, path="", message=None,
                    style=wx.DIRP_USE_TEXTCTRL | wx.DIRP_DIR_MUST_EXIST,
                    button_label=None, button_width=None):
            if message is None:
                message = _("Select a folder")
            self._picker_style = style
            super().__init__(
                parent,
                id=id,
                path=path,
                message=message,
                button_label=button_label if button_label is not None else _("Browse"),
                button_width=button_width,
            )

        def _event_type(self) -> int:
            return wx.wxEVT_DIRPICKER_CHANGED

        def _run_dialog(self) -> str:
            dlg_style = wx.DD_DEFAULT_STYLE
            if self._picker_style & wx.DIRP_DIR_MUST_EXIST:
                dlg_style |= wx.DD_DIR_MUST_EXIST
            initial = self.GetPath() if os.path.isdir(self.GetPath()) else ""
            with wx.DirDialog(self, self._message, defaultPath=initial, style=dlg_style) as dlg:
                if dlg.ShowModal() == wx.ID_OK:
                    return dlg.GetPath()
            return ""
else:
    class ResizableButtonDirPickerCtrl(wx.DirPickerCtrl):
        # Custom DirPickerCtrl with ability to easily resize the browse button.

        def __init__(self, parent, id=wx.ID_ANY, path="", message=None,
                     style=wx.DIRP_USE_TEXTCTRL | wx.DIRP_DIR_MUST_EXIST,
                     button_label=None, button_width=None):
            if message is None:
                message = _("Select a folder")
            super().__init__(parent, id, path, message, style=style)

            # Set button label if provided
            if button_label is not None:
                self.SetButtonLabel(button_label)

            # Set button width if provided
            if button_width is not None:
                self.SetButtonWidth(button_width)

        def SetButtonLabel(self, label):
            if self.GetPickerCtrl():
                self.GetPickerCtrl().SetLabel(label)

        def SetButtonWidth(self, width):
            if self.GetPickerCtrl():
                self.GetPickerCtrl().SetMinSize(wx.Size(width, -1))
                self.Layout()

        def GetButtonWidth(self):
            if self.GetPickerCtrl():
                return self.GetPickerCtrl().GetSize().GetWidth()
            return 0


# ============================================================================
#                     Class ResizableButtonFilePickerCtrl
# ============================================================================
if sys.platform == "win32":
    class ResizableButtonFilePickerCtrl(_ModernPickerBase):
        # Custom FilePickerCtrl with modern Fluent browse button on Windows.

        def __init__(self, parent, id=wx.ID_ANY, path="", message=None,
                     wildcard="All files (*.*)|*.*", style=wx.FLP_USE_TEXTCTRL,
                     button_label=None, button_width=None):
            if message is None:
                message = _("Select a file")
            self._wildcard = wildcard
            self._picker_style = style
            super().__init__(
                parent,
                id=id,
                path=path,
                message=message,
                button_label=button_label if button_label is not None else _("Browse"),
                button_width=button_width,
            )

        def _event_type(self) -> int:
            return wx.wxEVT_FILEPICKER_CHANGED

        def _run_dialog(self) -> str:
            dlg_style = wx.FD_SAVE if (self._picker_style & wx.FLP_SAVE) else wx.FD_OPEN
            if self._picker_style & wx.FLP_FILE_MUST_EXIST:
                dlg_style |= wx.FD_FILE_MUST_EXIST
            if self._picker_style & wx.FLP_OVERWRITE_PROMPT:
                dlg_style |= wx.FD_OVERWRITE_PROMPT
            cur = self.GetPath()
            default_dir = os.path.dirname(cur) if cur and os.path.isdir(os.path.dirname(cur)) else ""
            default_file = os.path.basename(cur) if cur else ""
            with wx.FileDialog(
                self,
                self._message,
                defaultDir=default_dir,
                defaultFile=default_file,
                wildcard=self._wildcard,
                style=dlg_style,
            ) as dlg:
                if dlg.ShowModal() == wx.ID_OK:
                    return dlg.GetPath()
            return ""
else:
    class ResizableButtonFilePickerCtrl(wx.FilePickerCtrl):
        # Custom FilePickerCtrl with ability to easily resize the browse button.

        def __init__(self, parent, id=wx.ID_ANY, path="", message=None,
                     wildcard="All files (*.*)|*.*", style=wx.FLP_USE_TEXTCTRL,
                     button_label=None, button_width=None):
            if message is None:
                message = _("Select a file")
            super().__init__(parent, id, path, message, wildcard, style=style)

            # Set button label if provided
            if button_label is not None:
                self.SetButtonLabel(button_label)

            # Set button width if provided
            if button_width is not None:
                self.SetButtonWidth(button_width)

        def SetButtonLabel(self, label):
            if self.GetPickerCtrl():
                self.GetPickerCtrl().SetLabel(label)

        def SetButtonWidth(self, width):
            if self.GetPickerCtrl():
                self.GetPickerCtrl().SetMinSize(wx.Size(width, -1))
                self.Layout()

        def GetButtonWidth(self):
            if self.GetPickerCtrl():
                return self.GetPickerCtrl().GetSize().GetWidth()
            return 0


# ============================================================================
#                    Function _open_device_image_download_link
# ============================================================================
def open_device_image_download_link(url):
    hardware = ''
    try:
        with contextlib.suppress(Exception):
            device = get_phone()
            if device:
                hardware = device.hardware
            else:
                hardware = ''
        print(f"Launching browser for Google image download URL: {url}#{hardware}")
        webbrowser.open_new(f"{url}#{hardware}")
        puml(f":Open Link;\nnote right\n=== {hardware} Firmware Link\n[[{url}#{hardware}]]\nend note\n", True)
    except Exception as e:
        print(f"\n❌ {datetime.now():%Y-%m-%d %H:%M:%S} ERROR: Encountered an error while opening firmware link")
        traceback.print_exc()
