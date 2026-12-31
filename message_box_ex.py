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

import re
import webbrowser

import darkdetect
import markdown
import wx
from wx import html as wx_html
import wx.lib.scrolledpanel as scrolled

from runtime import *
from i18n import _
import theme
from ui_scaling import dip, dip_size, attach_window_geometry, get_mono_font, get_display_client_area, make_button

class MessageBoxEx(wx.Dialog):
    def __init__(
            self,
            *args,
            title=None,
            message=None,
            button_texts=None,
            default_button=None,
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
            radio_default_none=False,
            enable_buttons_on_radio=None,
            on_radio_change=None,
            geometry_key=None,
            **kwargs
        ):
        style = kwargs.get('style', wx.DEFAULT_DIALOG_STYLE) | wx.RESIZE_BORDER
        kwargs['style'] = style
        wx.Dialog.__init__(self, *args, **kwargs)
        self.SetTitle(title or "")
        self.button_texts = button_texts or []
        self.default_button = default_button
        self.buttons = []
        self.return_value = None
        self.checkboxes = []
        self.checkboxes2 = []
        self.checkbox_labels = checkbox_labels
        self.checkbox_labels2 = checkbox_labels2
        self.radio_buttons = []
        self.radio_labels = radio_labels
        self.radio_initial_value = radio_initial_value
        self.radio_default_none = radio_default_none
        self.enable_buttons_on_radio = enable_buttons_on_radio
        self.on_radio_change = on_radio_change
        self.auto_dismissed = False
        self.auto_dismiss_data = None
        if checkbox_initial_values is not None:
            self.checkbox_initial_values = checkbox_initial_values
        else:
            self.checkbox_initial_values = []
        if checkbox_initial_values2 is not None:
            self.checkbox_initial_values2 = checkbox_initial_values2
        else:
            self.checkbox_initial_values2 = []

        self._close_button_index = None
        if self.button_texts:
            cancel_keywords = {
                "cancel", "abort", "no", "stop",
                _("Cancel").strip().lower(),
                _("CANCEL").strip().lower(),
                _("No").strip().lower(),
                _("Abort").strip().lower(),
                _("Stop").strip().lower(),
            }
            for idx, label in enumerate(self.button_texts):
                normalized = (label or "").strip().lower()
                tokens = normalized.replace('-', ' ').replace('_', ' ').split()
                if any(keyword and (keyword == normalized or keyword in tokens) for keyword in cancel_keywords):
                    self._close_button_index = idx
                    break
            if self._close_button_index is None:
                if len(self.button_texts) > 1:
                    self._close_button_index = len(self.button_texts) - 1
                elif self.default_button:
                    self._close_button_index = max(0, min(len(self.button_texts) - 1, self.default_button - 1))
                else:
                    self._close_button_index = 0

        vSizer = wx.BoxSizer(wx.VERTICAL)
        message_sizer = wx.BoxSizer(wx.HORIZONTAL)

        if is_md:
            area = get_display_client_area(self)
            req_px = dip_size(self, size[0], size[1])
            html_size = wx.Size(
                min(req_px.width, max(dip(self, 360), int(area.width * 0.80))),
                min(req_px.height, max(dip(self, 220), int(area.height * 0.68))),
            )
            self.html = wx_html.HtmlWindow(self, wx.ID_ANY, size=html_size)
            if message:
                message = message.strip()  # Remove leading/trailing whitespace
            md_html = markdown.markdown(message or "", extensions=['extra'])

            theme.set_themed_html(self.html, md_html, surface="window")
            if "gtk2" in wx.PlatformInfo or "gtk3" in wx.PlatformInfo or sys.platform == "darwin":
                self.html.SetStandardFonts()

            self.html.Bind(wx_html.EVT_HTML_LINK_CLICKED, self._onLinkClicked)
            message_sizer.Add(self.html, 1, wx.ALL | wx.EXPAND, dip(self, 12))
        else:
            msg_scroll = scrolled.ScrolledPanel(self)
            msg_scroll_sizer = wx.BoxSizer(wx.VERTICAL)
            self.message_label = wx.StaticText(msg_scroll, wx.ID_ANY, wx.EmptyString, wx.DefaultPosition, wx.DefaultSize, 0)
            self.message_label.Wrap(-1)
            self.message_label.SetFont(get_mono_font(msg_scroll))
            self.message_label.Label = message or ""
            msg_scroll_sizer.Add(self.message_label, 1, wx.ALL | wx.EXPAND, dip(msg_scroll, 8))
            msg_scroll.SetSizer(msg_scroll_sizer)
            msg_scroll.SetupScrolling(scroll_x=True, scroll_y=True, rate_x=10, rate_y=10, scrollToTop=True)
            best = self.message_label.GetBestSize()
            area = get_display_client_area(self)
            pad_w = dip(self, 36)
            pad_h = dip(self, 32)
            scroll_w = min(best.width + pad_w, max(dip(self, 360), int(area.width * 0.80)))
            scroll_h = min(best.height + pad_h, max(dip(self, 120), int(area.height * 0.62)))
            msg_scroll.SetMinSize(wx.Size(scroll_w, scroll_h))
            message_sizer.Add(msg_scroll, 1, wx.ALL | wx.EXPAND, dip(self, 10))

        vSizer.Add(message_sizer, 1, wx.EXPAND, 5)

        if checkbox_labels is not None or checkbox_labels2 is not None:
            if vertical_checkboxes:
                # For vertical layout: create horizontal sizer for columns
                main_checkbox_sizer = wx.BoxSizer(wx.HORIZONTAL)

                if checkbox_labels is not None:
                    checkbox_box = wx.StaticBox(self, wx.ID_ANY, _("Options"))
                    checkbox_sizer = wx.StaticBoxSizer(checkbox_box, wx.VERTICAL)
                    for i in range(len(checkbox_labels)):
                        checkbox_label = checkbox_labels[i]
                        checkbox = wx.CheckBox(checkbox_box, wx.ID_ANY, checkbox_label, wx.DefaultPosition, wx.DefaultSize, 0)
                        if i < len(self.checkbox_initial_values):
                            checkbox.SetValue(self.checkbox_initial_values[i])
                        if disable_checkboxes is not None and i + 1 in disable_checkboxes:
                            checkbox.Enable(False)
                        self.checkboxes.append(checkbox)
                        checkbox_sizer.Add(checkbox, 0, wx.ALL, 5)
                    main_checkbox_sizer.Add(checkbox_sizer, 1, wx.EXPAND | wx.ALL, 5)

                if checkbox_labels2 is not None:
                    checkbox_box2 = wx.StaticBox(self, wx.ID_ANY, _("Additional Options"))
                    checkbox_sizer2 = wx.StaticBoxSizer(checkbox_box2, wx.VERTICAL)
                    for i in range(len(checkbox_labels2)):
                        checkbox_label = checkbox_labels2[i]
                        checkbox = wx.CheckBox(checkbox_box2, wx.ID_ANY, checkbox_label, wx.DefaultPosition, wx.DefaultSize, 0)
                        if i < len(self.checkbox_initial_values2):
                            checkbox.SetValue(self.checkbox_initial_values2[i])
                        if disable_checkboxes2 is not None and i + 1 in disable_checkboxes2:
                            checkbox.Enable(False)
                        self.checkboxes2.append(checkbox)
                        checkbox_sizer2.Add(checkbox, 0, wx.ALL, 5)
                    main_checkbox_sizer.Add(checkbox_sizer2, 1, wx.EXPAND | wx.ALL, 5)

                vSizer.Add(main_checkbox_sizer, 0, wx.EXPAND | wx.ALL, 10)
            else:
                # For horizontal layout: create vertical sizer for rows
                main_checkbox_sizer = wx.BoxSizer(wx.VERTICAL)

                if checkbox_labels is not None:
                    checkbox_box = wx.StaticBox(self, wx.ID_ANY, _("Options"))
                    checkbox_sizer = wx.StaticBoxSizer(checkbox_box, wx.HORIZONTAL)
                    for i in range(len(checkbox_labels)):
                        checkbox_label = checkbox_labels[i]
                        checkbox = wx.CheckBox(checkbox_box, wx.ID_ANY, checkbox_label, wx.DefaultPosition, wx.DefaultSize, 0)
                        if i < len(self.checkbox_initial_values):
                            checkbox.SetValue(self.checkbox_initial_values[i])
                        if disable_checkboxes is not None and i + 1 in disable_checkboxes:
                            checkbox.Enable(False)
                        self.checkboxes.append(checkbox)
                        checkbox_sizer.Add(checkbox, 0, wx.ALL, 5)
                    main_checkbox_sizer.Add(checkbox_sizer, 0, wx.EXPAND | wx.ALL, 5)

                if checkbox_labels2 is not None:
                    checkbox_box2 = wx.StaticBox(self, wx.ID_ANY, _("Additional Options"))
                    checkbox_sizer2 = wx.StaticBoxSizer(checkbox_box2, wx.HORIZONTAL)
                    for i in range(len(checkbox_labels2)):
                        checkbox_label = checkbox_labels2[i]
                        checkbox = wx.CheckBox(checkbox_box2, wx.ID_ANY, checkbox_label, wx.DefaultPosition, wx.DefaultSize, 0)
                        if i < len(self.checkbox_initial_values2):
                            checkbox.SetValue(self.checkbox_initial_values2[i])
                        if disable_checkboxes2 is not None and i + 1 in disable_checkboxes2:
                            checkbox.Enable(False)
                        self.checkboxes2.append(checkbox)
                        checkbox_sizer2.Add(checkbox, 0, wx.ALL, 5)
                    main_checkbox_sizer.Add(checkbox_sizer2, 0, wx.EXPAND | wx.ALL, 5)

                vSizer.Add(main_checkbox_sizer, 0, wx.EXPAND | wx.ALL, 10)

        if radio_labels is not None:
            orientation = wx.VERTICAL if vertical_radios else wx.HORIZONTAL
            radio_box = wx.StaticBox(self, wx.ID_ANY, _("Select Option"))
            radio_sizer = wx.StaticBoxSizer(radio_box, orientation)
            for i, radio_label in enumerate(radio_labels):
                # First radio button should have RB_GROUP style to start a new group
                style = wx.RB_GROUP if i == 0 else 0
                radio_button = wx.RadioButton(radio_box, wx.ID_ANY, radio_label, wx.DefaultPosition, wx.DefaultSize, style)
                if self.radio_initial_value is not None and self.radio_initial_value == i:
                    radio_button.SetValue(True)
                elif self.radio_initial_value is None and i == 0 and not self.radio_default_none:
                    radio_button.SetValue(True)  # Default to first option
                if disable_radios is not None and i + 1 in disable_radios:
                    radio_button.Enable(False)
                radio_button.Bind(wx.EVT_RADIOBUTTON, self._onRadioChanged)
                self.radio_buttons.append(radio_button)
                radio_sizer.Add(radio_button, 0, wx.ALL, 5)
            vSizer.Add(radio_sizer, 0, wx.EXPAND | wx.ALL, 10)

        buttons_sizer = wx.WrapSizer(wx.HORIZONTAL)
        # do this to not have any focus on the buttons, if default_button is set, then the corresponding button will have focus
        self.SetFocus()
        if button_texts is not None:
            btn_pad = dip(self, 10)
            for i, button_text in enumerate(button_texts):
                button = make_button(self, wx.ID_ANY, button_text, wx.DefaultPosition, wx.DefaultSize, 0)
                self.buttons.append(button)
                buttons_sizer.Add(button, 0, wx.ALL, btn_pad)
                button.Bind(wx.EVT_BUTTON, lambda e, i=i: self._onButtonClick(e, i))
                if self.default_button == i + 1:
                    self._setDefaultButton(button)
                if disable_buttons is not None and i + 1 in disable_buttons:
                    button.Disable()

        vSizer.Add(buttons_sizer, 0, wx.ALIGN_CENTER_HORIZONTAL | wx.ALL, dip(self, 5))

        # Apply initial disabled state for buttons gated on radio selection
        if self.enable_buttons_on_radio is not None and self.radio_default_none:
            for btn_idx in self.enable_buttons_on_radio:
                if btn_idx - 1 < len(self.buttons):
                    self.buttons[btn_idx - 1].Disable()

        # Restore saved position and size clamped to active display using a unique key per dialog
        self.SetSizer(vSizer)
        if not geometry_key:
            slug = re.sub(r"[^a-z0-9]+", "_", (title or "").lower()).strip("_")
            if slug:
                geometry_key = f"msg_{slug}"
            else:
                geometry_key = "message_box_md_untitled" if is_md else "message_box_untitled"
        attach_window_geometry(
            self,
            geometry_key,
            min_dip=(340, 180),
            max_ratio=0.90,
            remember_size=True,
            remember_pos=True,
        )
        self.Bind(wx.EVT_CLOSE, self._onDialogClose)

    def _setDefaultButton(self, button):
        button.SetDefault()
        button.SetFocus()

    def _onButtonClick(self, e, button_index):
        self._emit_modal_result(button_index + 1)

    def _onLinkClicked(self, event):
        url = event.GetLinkInfo().GetHref()
        # wx.LaunchDefaultBrowser(url)
        webbrowser.open(url)

    def _onRadioChanged(self, event):
        if self.enable_buttons_on_radio is not None:
            for btn_idx in self.enable_buttons_on_radio:
                if btn_idx - 1 < len(self.buttons):
                    self.buttons[btn_idx - 1].Enable(True)
        if self.on_radio_change is not None:
            for i, radio_button in enumerate(self.radio_buttons):
                if radio_button.GetValue():
                    self.on_radio_change(self, i)
                    break
        event.Skip()

    def _emit_modal_result(self, button_value):
        self.return_value = {'button': button_value}

        if self.checkbox_labels is not None:
            checkbox_values = [checkbox.IsChecked() for checkbox in self.checkboxes]
            set_dlg_checkbox_values(checkbox_values)
            self.return_value['checkboxes'] = checkbox_values

        if self.checkbox_labels2 is not None:
            checkbox_values2 = [checkbox.IsChecked() for checkbox in self.checkboxes2]
            self.return_value['checkboxes2'] = checkbox_values2

        if self.radio_labels is not None:
            for i, radio_button in enumerate(self.radio_buttons):
                if radio_button.GetValue():
                    self.return_value['radio'] = i
                    break

        self.EndModal(button_value)

    def auto_dismiss(self, button_value=1, data=None):
        """Safely dismiss a modal MessageBoxEx from any thread."""
        def _do_dismiss():
            try:
                if self and self.IsModal():
                    self.auto_dismissed = True
                    self.auto_dismiss_data = data
                    self._emit_modal_result(button_value)
            except RuntimeError:
                pass
        wx.CallAfter(_do_dismiss)

    def _onDialogClose(self, event):
        if self.IsModal():
            if self.button_texts:
                close_index = self._close_button_index if self._close_button_index is not None else 0
                close_index = max(0, min(len(self.button_texts) - 1, close_index))
                self._emit_modal_result(close_index + 1)
            else:
                self.EndModal(wx.ID_CANCEL)
        else:
            event.Skip()
