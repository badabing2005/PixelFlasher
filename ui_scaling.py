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

"""Cross-platform DPI awareness, logical DIP sizing, display clamping,
bitmap bundling, and font scaling utilities for wxPython 4.2+.

Coordinate conventions:
- Logical sizes passed into these helpers are in 96-DPI DIPs (device-independent
  pixels).
- On Windows (wxMSW), ``window.FromDIP(...)`` converts DIPs to physical pixels
  using the window's active monitor DPI scale factor, and ``window.ToDIP(...)``
  converts back to DIPs.
- On macOS (wxOSX) and Linux (wxGTK3), window coordinates are already logical
  points/DIPs, so ``FromDIP``/``ToDIP`` act appropriately without double-scaling,
  while ``wx.BitmapBundle`` supplies high-DPI / Retina (@2x) bitmaps natively.
"""

import contextlib
import ctypes
import sys
from typing import Any, Optional, Union, overload
import wx
import theme
from i18n import _


_BUNDLE_CACHE: dict[Any, wx.BitmapBundle] = {}
_SCALE_STEPS = (1.0, 1.25, 1.5, 1.75, 2.0, 2.5)


def _get_stock_button_label(stock_id: int) -> Optional[str]:
    """Return a translated label for standard wx stock button IDs."""
    stock_labels: dict[int, str] = {
        wx.ID_OK: _("OK"),
        wx.ID_CANCEL: _("Cancel"),
        wx.ID_CLOSE: _("Close"),
        wx.ID_YES: _("Yes"),
        wx.ID_NO: _("No"),
        wx.ID_APPLY: _("Apply"),
        wx.ID_SAVE: _("Save"),
        wx.ID_HELP: _("Help"),
    }
    return stock_labels.get(stock_id)


# ============================================================================
#                 Class Vertical-Only Responsive ScrolledPanel
# ============================================================================
class VerticalScrolledPanel(wx.ScrolledWindow):
    """A cross-platform vertically-scrollable panel that always fits width to its viewport.

    Unlike ``wx.lib.scrolledpanel.ScrolledPanel`` with ``scroll_x=True``, this panel:
    - Always constrains its sizer and virtual width to the visible client width,
      so ``wx.WrapSizer`` rows wrap and right-edge buttons stay pinned on resize.
    - Only shows a vertical scrollbar when the wrapped content height exceeds the
      visible client height.
    - Suppresses ``EVT_CHILD_FOCUS`` auto-scroll jumps that otherwise push controls
      off-screen when a wide widget receives focus.
    """

    def __init__(self, parent, id=wx.ID_ANY, style=wx.TAB_TRAVERSAL | wx.VSCROLL):
        super().__init__(parent, id, style=style)
        self._in_resize = False
        self.SetScrollRate(0, 12)
        self.Bind(wx.EVT_SIZE, self._on_size)
        self.Bind(wx.EVT_CHILD_FOCUS, self._on_child_focus)

    def _on_child_focus(self, event):
        # Prevent wx.ScrolledWindow from jumping scrollbars when a child gets focus.
        event.Skip()

    def _on_size(self, event):
        self.update_virtual_size()
        event.Skip()

    def update_virtual_size(self):
        if self._in_resize:
            return
        sizer = self.GetSizer()
        if sizer is None:
            return
        self._in_resize = True
        try:
            cw, ch = self.GetClientSize()
            if cw <= 0 or ch <= 0:
                return

            # Lay out at current client width so WrapSizers calculate their wrapped height
            sx, sy = self.CalcScrolledPosition((0, 0))
            sizer.SetDimension(sx, sy, cw, ch)
            min_sz = sizer.CalcMin()
            target_h = max(ch, min_sz.height)

            if self.GetVirtualSize() != (cw, target_h):
                self.SetVirtualSize((cw, target_h))

            # Re-read client size in case the vertical scrollbar just appeared or disappeared
            cw2, ch2 = self.GetClientSize()
            if cw2 <= 0 or ch2 <= 0:
                return
            sx, sy = self.CalcScrolledPosition((0, 0))
            sizer.SetDimension(sx, sy, cw2, max(ch2, min_sz.height))
            min_sz2 = sizer.CalcMin()
            target_h2 = max(ch2, min_sz2.height)
            if self.GetVirtualSize() != (cw2, target_h2):
                self.SetVirtualSize((cw2, target_h2))
            sx, sy = self.CalcScrolledPosition((0, 0))
            sizer.SetDimension(sx, sy, cw2, target_h2)
        finally:
            self._in_resize = False

    def FitInside(self):
        self.update_virtual_size()


# ============================================================================
#                           Class _FlatToolButton
# ============================================================================
class _FlatToolButton(wx.Control):
    """Modern borderless flat toolbar button with smooth hover/press pills.

    - At rest: completely flat/transparent over the toolbar surface (no button box).
    - On hover / press: anti-aliased rounded pill via ``wx.GraphicsContext``.
    - Disabled: softly faded icon and subdued label text in both light & dark modes.
    - Keyboard accessible: supports focus outline and Space/Enter activation.
    """

    def __init__(
        self,
        parent: wx.Window,
        tool_id: int,
        label: str = "",
        bitmap: Optional[Union[wx.Bitmap, wx.BitmapBundle]] = None,
        bmp_disabled: Optional[Union[wx.Bitmap, wx.BitmapBundle]] = None,
        show_icon: bool = True,
        show_text: bool = True,
        fallback_bmp_size: Optional[wx.Size] = None,
    ):
        super().__init__(parent, id=tool_id, style=wx.BORDER_NONE | wx.WANTS_CHARS)
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self._label = label if show_text else ""
        if self._label:
            super().SetLabel(self._label)
        self._bitmap_source = bitmap if show_icon else None
        self._disabled_source = bmp_disabled if show_icon else None
        self._show_icon = show_icon
        self._show_text = show_text
        self._fallback_bmp_size = fallback_bmp_size or dip_size(self, 24, 24)
        self._hovered = False
        self._pressed = False
        self._cache_key: Optional[tuple[float, bool]] = None
        self._cached_normal: Optional[wx.Bitmap] = None
        self._cached_disabled: Optional[wx.Bitmap] = None

        if self._show_text:
            tb_font = get_base_font(self)
            tb_font.Scale(0.90)
            super().SetFont(tb_font)

        self.Bind(wx.EVT_PAINT, self._on_paint)
        self.Bind(wx.EVT_ERASE_BACKGROUND, lambda evt: None)
        self.Bind(wx.EVT_ENTER_WINDOW, self._on_enter)
        self.Bind(wx.EVT_LEAVE_WINDOW, self._on_leave)
        self.Bind(wx.EVT_LEFT_DOWN, self._on_left_down)
        self.Bind(wx.EVT_LEFT_DCLICK, self._on_left_down)
        self.Bind(wx.EVT_LEFT_UP, self._on_left_up)
        self.Bind(wx.EVT_MOTION, self._on_motion)
        self.Bind(wx.EVT_MOUSE_CAPTURE_LOST, self._on_capture_lost)
        self.Bind(wx.EVT_SET_FOCUS, self._on_focus_change)
        self.Bind(wx.EVT_KILL_FOCUS, self._on_focus_change)
        self.Bind(wx.EVT_KEY_DOWN, self._on_key_down)
        self.Bind(wx.EVT_SYS_COLOUR_CHANGED, self._on_theme_or_dpi_change)
        dpi_evt = getattr(wx, "EVT_DPI_CHANGED", None)
        if dpi_evt is not None:
            self.Bind(dpi_evt, self._on_theme_or_dpi_change)

        self.InvalidateBestSize()
        self.SetInitialSize(wx.DefaultSize)

    def _invalidate_bitmap_cache(self) -> None:
        self._cache_key = None
        self._cached_normal = None
        self._cached_disabled = None

    def _get_bitmaps(self) -> tuple[Optional[wx.Bitmap], Optional[wx.Bitmap]]:
        if not self._show_icon or self._bitmap_source is None:
            return None, None
        scale = float(self.GetDPIScaleFactor()) if hasattr(self, "GetDPIScaleFactor") else 1.0
        key = (round(scale, 2), theme.is_dark_mode())
        if self._cache_key != key:
            normal = _resolve_toolbar_bitmap(self, self._bitmap_source)
            disabled = _resolve_toolbar_bitmap(self, self._disabled_source)
            if disabled is None and normal is not None:
                disabled = _make_disabled_toolbar_bitmap(normal)
            self._cached_normal = normal
            self._cached_disabled = disabled
            self._cache_key = key
        return self._cached_normal, self._cached_disabled

    def GetLabel(self) -> str:
        return self._label

    def SetLabel(self, label: str) -> None:
        self._label = label if self._show_text else ""
        super().SetLabel(self._label)
        self.InvalidateBestSize()
        self.Refresh()

    def GetLabelText(self) -> str:  # type: ignore[reportIncompatibleMethodOverride]
        return wx.Control.RemoveMnemonics(self._label)

    def SetLabelText(self, text: str) -> None:
        self.SetLabel(wx.Control.EscapeMnemonics(text or ""))

    @property
    def Label(self) -> str:
        return self.GetLabel()

    @Label.setter
    def Label(self, value: str, /) -> None:
        self.SetLabel(value)

    @property
    def LabelText(self) -> str:
        return self.GetLabelText()

    @LabelText.setter
    def LabelText(self, value: str, /) -> None:
        self.SetLabelText(value)

    def GetBitmap(self) -> wx.Bitmap:
        normal, _ = self._get_bitmaps()
        return normal if normal is not None else wx.NullBitmap

    def SetFont(self, font: wx.Font) -> bool:
        res = super().SetFont(font)
        self.InvalidateBestSize()
        self.Refresh()
        return res

    @property
    def Font(self) -> wx.Font:
        return super().GetFont()

    @Font.setter
    def Font(self, value: wx.Font, /) -> None:
        self.SetFont(value)

    def Enable(self, enable: bool = True) -> bool:
        res = super().Enable(bool(enable))
        if not enable:
            if self.HasCapture():
                with contextlib.suppress(Exception):
                    self.ReleaseMouse()
            self._hovered = False
            self._pressed = False
        self.Refresh()
        return res

    @property
    def Enabled(self) -> bool:
        return self.IsEnabled()

    @Enabled.setter
    def Enabled(self, value: bool, /) -> None:
        self.Enable(value)

    def Disable(self) -> bool:
        return self.Enable(False)

    def DoGetBestClientSize(self) -> wx.Size:
        normal, _ = self._get_bitmaps()
        has_icon = normal is not None
        has_text = bool(self._label)

        bmp_w, bmp_h = _bitmap_logical_size(normal) if normal is not None else (0, 0)
        text_w, text_h = (0, 0)
        if has_text:
            dc = wx.ClientDC(self)
            dc.SetFont(self.GetFont())
            text_w, text_h = dc.GetTextExtent(self._label)

        if has_icon and has_text:
            pad_x = dip(self, 7)
            pad_y = dip(self, 4)
            gap = dip(self, 3)
            w = max(dip(self, 48), max(bmp_w, text_w) + 2 * pad_x)
            h = bmp_h + gap + text_h + 2 * pad_y
            return wx.Size(w, h)
        if has_icon:
            pad_x = dip(self, 7)
            pad_y = dip(self, 6)
            return wx.Size(bmp_w + 2 * pad_x, bmp_h + 2 * pad_y)
        if has_text:
            pad_x = dip(self, 9)
            pad_y = dip(self, 6)
            return wx.Size(max(dip(self, 44), text_w + 2 * pad_x), text_h + 2 * pad_y)
        return wx.Size(self._fallback_bmp_size.width + dip(self, 12), self._fallback_bmp_size.height + dip(self, 10))

    def _on_theme_or_dpi_change(self, event: wx.Event) -> None:
        self._invalidate_bitmap_cache()
        self.InvalidateBestSize()
        self.Refresh()
        event.Skip()

    def _on_focus_change(self, event: wx.FocusEvent) -> None:
        self.Refresh()
        event.Skip()

    def _on_enter(self, event: wx.MouseEvent) -> None:
        if self.IsEnabled() and not self._hovered:
            self._hovered = True
            self.Refresh()
        event.Skip()

    def _on_leave(self, event: wx.MouseEvent) -> None:
        if self._hovered and not self._pressed:
            self._hovered = False
            self.Refresh()
        event.Skip()

    def _on_left_down(self, event: wx.MouseEvent) -> None:
        if not self.IsEnabled():
            return
        self._pressed = True
        self._hovered = True
        if not self.HasCapture():
            with contextlib.suppress(Exception):
                self.CaptureMouse()
        self.Refresh()

    def _on_motion(self, event: wx.MouseEvent) -> None:
        if self._pressed and self.IsEnabled():
            inside = self.GetClientRect().Contains(event.GetPosition())
            if inside != self._hovered:
                self._hovered = inside
                self.Refresh()
        event.Skip()

    def _on_left_up(self, event: wx.MouseEvent) -> None:
        was_pressed = self._pressed
        if self.HasCapture():
            with contextlib.suppress(Exception):
                self.ReleaseMouse()
        inside = self.GetClientRect().Contains(event.GetPosition())
        self._pressed = False
        self._hovered = inside and self.IsEnabled()
        self.Refresh()
        if was_pressed and inside and self.IsEnabled():
            self._fire_click()

    def _on_capture_lost(self, _event: wx.MouseCaptureLostEvent) -> None:
        self._pressed = False
        self._hovered = False
        self.Refresh()

    def _on_key_down(self, event: wx.KeyEvent) -> None:
        if self.IsEnabled() and event.GetKeyCode() in (wx.WXK_SPACE, wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            self._fire_click()
            return
        event.Skip()

    def _fire_click(self) -> None:
        evt = wx.CommandEvent(wx.wxEVT_BUTTON, self.GetId())
        evt.SetEventObject(self)
        wx.PostEvent(self, evt)

    def _surface_bg(self) -> wx.Colour:
        parent = self.GetParent()
        if parent is not None:
            col = parent.GetBackgroundColour()
            if col.IsOk():
                return col
        return theme.get_panel_bg()

    def _on_paint(self, _event: wx.PaintEvent) -> None:
        dc = wx.AutoBufferedPaintDC(self)
        w, h = self.GetClientSize()
        if w <= 0 or h <= 0:
            return

        dark = theme.is_dark_mode()
        enabled = _is_control_enabled(self)
        if self._hovered and not self._pressed:
            with contextlib.suppress(Exception):
                if not self.GetScreenRect().Contains(wx.GetMousePosition()):
                    self._hovered = False
        bg = self._surface_bg()

        dc.SetBackground(wx.Brush(bg))
        dc.Clear()

        # Draw subtle rounded pill on hover / press, plus keyboard focus ring when focused
        show_pill = enabled and (self._hovered or self._pressed)
        show_focus = enabled and self.HasFocus()
        if show_pill or show_focus:
            gc = wx.GraphicsContext.Create(dc)
            if gc is not None:
                radius = float(dip(self, 5))
                if show_pill:
                    if self._pressed and self._hovered:
                        fill = wx.Colour(255, 255, 255, 38) if dark else wx.Colour(0, 0, 0, 26)
                        stroke = wx.Colour(255, 255, 255, 52) if dark else wx.Colour(0, 0, 0, 42)
                    else:
                        fill = wx.Colour(255, 255, 255, 22) if dark else wx.Colour(0, 0, 0, 14)
                        stroke = wx.Colour(255, 255, 255, 34) if dark else wx.Colour(0, 0, 0, 26)
                    gc.SetBrush(gc.CreateBrush(wx.Brush(fill)))
                    gc.SetPen(gc.CreatePen(wx.Pen(stroke, 1)))
                    gc.DrawRoundedRectangle(0.5, 0.5, max(1.0, w - 1.0), max(1.0, h - 1.0), radius)

                if show_focus:
                    acc = theme.get_accent_colour()
                    ring = wx.Colour(acc.Red(), acc.Green(), acc.Blue(), 190)
                    gc.SetBrush(wx.NullGraphicsBrush)
                    gc.SetPen(gc.CreatePen(wx.Pen(ring, 1)))
                    gc.DrawRoundedRectangle(1.0, 1.0, max(1.0, w - 2.0), max(1.0, h - 2.0), max(1.0, radius - 0.5))
                del gc

        normal, disabled = self._get_bitmaps()
        bmp = normal if enabled else (disabled if disabled is not None else normal)
        has_icon = bmp is not None and bmp.IsOk()
        has_text = bool(self._label)
        press_dy = 1 if (enabled and self._pressed and self._hovered) else 0

        bmp_w, bmp_h = _bitmap_logical_size(bmp) if (has_icon and bmp is not None) else (0, 0)
        text_w, text_h = (0, 0)
        if has_text:
            dc.SetFont(self.GetFont())
            text_w, text_h = dc.GetTextExtent(self._label)

        if has_icon and has_text and bmp is not None:
            gap = dip(self, 3)
            total_h = bmp_h + gap + text_h
            top = max(dip(self, 2), (h - total_h) // 2) + press_dy
            bx = (w - bmp_w) // 2
            dc.DrawBitmap(bmp, bx, top, True)
            tx = (w - text_w) // 2
            ty = top + bmp_h + gap
            fg = self._label_colour(enabled, dark)
            dc.SetTextForeground(fg)
            dc.DrawText(self._label, tx, ty)
        elif has_icon and bmp is not None:
            bx = (w - bmp_w) // 2
            by = (h - bmp_h) // 2 + press_dy
            dc.DrawBitmap(bmp, bx, by, True)
        elif has_text:
            tx = (w - text_w) // 2
            ty = (h - text_h) // 2 + press_dy
            fg = self._label_colour(enabled, dark)
            dc.SetTextForeground(fg)
            dc.DrawText(self._label, tx, ty)

    @staticmethod
    def _label_colour(enabled: bool, dark: bool) -> wx.Colour:
        if enabled:
            return wx.Colour(236, 236, 236) if dark else theme.get_text_colour()
        return wx.Colour(125, 125, 125) if dark else wx.Colour(145, 145, 145)


# ============================================================================
#                          Class _FlatToolSeparator
# ============================================================================
class _FlatToolSeparator(wx.Window):
    """Crisp 1px muted hairline divider for ``ResponsiveToolBar``."""

    def __init__(self, parent: wx.Window, vertical_bar: bool = False, height_hint: int = 24):
        super().__init__(parent, id=wx.ID_ANY, style=wx.BORDER_NONE)
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self._vertical_bar = vertical_bar
        if vertical_bar:
            self.SetMinSize(wx.Size(-1, dip(self, 9)))
        else:
            self.SetMinSize(wx.Size(dip(self, 9), max(dip(self, 20), height_hint)))
        self.Bind(wx.EVT_PAINT, self._on_paint)
        self.Bind(wx.EVT_ERASE_BACKGROUND, lambda evt: None)
        self.Bind(wx.EVT_SYS_COLOUR_CHANGED, self._on_sys_colour_changed)

    def _on_sys_colour_changed(self, event: wx.SysColourChangedEvent) -> None:
        self.Refresh()
        event.Skip()

    def AcceptsFocus(self) -> bool:
        return False

    def _on_paint(self, _event: wx.PaintEvent) -> None:
        dc = wx.AutoBufferedPaintDC(self)
        w, h = self.GetClientSize()
        if w <= 0 or h <= 0:
            return
        parent = self.GetParent()
        bg = parent.GetBackgroundColour() if parent is not None and parent.GetBackgroundColour().IsOk() else theme.get_panel_bg()
        dc.SetBackground(wx.Brush(bg))
        dc.Clear()

        line_col = wx.Colour(255, 255, 255, 42) if theme.is_dark_mode() else wx.Colour(0, 0, 0, 38)
        gc = wx.GraphicsContext.Create(dc)
        if gc is not None:
            gc.SetPen(gc.CreatePen(wx.Pen(line_col, 1)))
            if self._vertical_bar:
                margin = float(dip(self, 8))
                y = h / 2.0
                if w > 2 * margin:
                    gc.StrokeLine(margin, y, w - margin, y)
            else:
                x = w / 2.0
                pad = max(2.0, h * 0.16)
                if h > 2 * pad:
                    gc.StrokeLine(x, pad, x, h - pad)
            del gc


# ============================================================================
#                           Class _ResponsiveToolItem
# ============================================================================
class _ResponsiveToolItem:
    """Lightweight handle returned by ``ResponsiveToolBar.GetToolByPos``."""

    def __init__(self, tool_id: int, button: _FlatToolButton):
        self._id = tool_id
        self.button = button

    def GetId(self) -> int:
        return self._id


# ============================================================================
#                           Class ResponsiveToolBar
# ============================================================================
class ResponsiveToolBar(wx.Panel):
    """Cross-platform modern flat wrapping toolbar that never clips buttons or text.

    Drop-in compatible with the subset of ``wx.ToolBar`` API used by PixelFlasher:
    ``SetToolBitmapSize``, ``AddTool``, ``AddSeparator``, ``AddStretchableSpace``,
    ``SetToolSeparation``, ``Realize``, ``EnableTool``, ``GetToolsCount``,
    ``GetToolByPos``, and ``wx.EVT_TOOL`` / ``wx.EVT_TOOL_RCLICKED`` events.
    """

    def __init__(self, parent, flags=wx.TB_HORIZONTAL | wx.TB_TOP | wx.TB_TEXT):
        super().__init__(parent, id=wx.ID_ANY, style=wx.TAB_TRAVERSAL)
        self._flags = flags
        self._is_vertical = bool(flags & wx.TB_VERTICAL)
        self._show_text = bool(flags & wx.TB_TEXT)
        self._show_icons = not bool(flags & wx.TB_NOICONS)
        self._tool_sep = dip(self, 2)
        self._bitmap_size = dip_size(self, 24, 24)
        self._tools: list[_ResponsiveToolItem] = []
        self._tools_by_id: dict[int, _FlatToolButton] = {}
        self._realized = False
        self._has_tools = False
        self._pending_separator = False
        self._active_help_btn: Optional[_FlatToolButton] = None
        self._pushed_status_help = False
        self.Bind(wx.EVT_WINDOW_DESTROY, self._on_destroy)

        self._h_pad = dip(self, 8)
        self._v_pad = dip(self, 4)
        if self._is_vertical:
            self._container: wx.Window = VerticalScrolledPanel(self)
            self._wrap_sizer: wx.Sizer = wx.BoxSizer(wx.VERTICAL)
            self._container.SetSizer(self._wrap_sizer)
            outer = wx.BoxSizer(wx.VERTICAL)
            outer.Add(self._container, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP | wx.BOTTOM, dip(self, 4))
            self.SetSizer(outer)
        else:
            self._container = self
            self._wrap_sizer = wx.WrapSizer(wx.HORIZONTAL, flags=wx.REMOVE_LEADING_SPACES)
            inner_v = wx.BoxSizer(wx.VERTICAL)
            inner_v.Add(self._wrap_sizer, 1, wx.EXPAND | wx.TOP | wx.BOTTOM, self._v_pad)
            outer = wx.BoxSizer(wx.HORIZONTAL)
            outer.Add(inner_v, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, self._h_pad)
            self.SetSizer(outer)

    def SetToolBitmapSize(self, size):
        if isinstance(size, wx.Size):
            self._bitmap_size = size
        else:
            self._bitmap_size = wx.Size(int(size[0]), int(size[1]))

    def GetToolBitmapSize(self):
        return self._bitmap_size

    def SetToolSeparation(self, separation):
        self._tool_sep = max(1, int(separation))

    def GetMargins(self):
        return wx.Size(self._h_pad, self._v_pad)

    def _insert_separator_widget(self) -> None:
        if self._is_vertical:
            sep = _FlatToolSeparator(self._container, vertical_bar=True)
            self._wrap_sizer.Add(sep, 0, wx.EXPAND | wx.TOP | wx.BOTTOM, dip(self, 2))
        else:
            sep_h = max(dip(self, 24), self._bitmap_size.height + (dip(self, 14) if self._show_text else dip(self, 4)))
            sep = _FlatToolSeparator(self._container, vertical_bar=False, height_hint=sep_h)
            self._wrap_sizer.Add(sep, 0, wx.ALIGN_CENTER_VERTICAL)

    def AddTool(
        self,
        toolId: int,
        label: str = "",
        bitmap: Optional[Union[wx.Bitmap, wx.BitmapBundle]] = None,
        bmpDisabled: Optional[Union[wx.Bitmap, wx.BitmapBundle]] = None,
        kind: int = wx.ITEM_NORMAL,
        shortHelp: str = "",
        longHelp: str = "",
        clientData: Any = None,
    ):
        if self._pending_separator and self._has_tools:
            self._insert_separator_widget()
            self._pending_separator = False

        btn = _FlatToolButton(
            self._container,
            tool_id=toolId,
            label=label,
            bitmap=bitmap,
            bmp_disabled=bmpDisabled,
            show_icon=self._show_icons,
            show_text=self._show_text,
            fallback_bmp_size=self._bitmap_size,
        )

        if shortHelp:
            btn.SetToolTip(shortHelp)

        btn.Bind(wx.EVT_BUTTON, lambda evt, tid=toolId: self._emit_tool_event(wx.wxEVT_TOOL, tid))
        btn.Bind(wx.EVT_RIGHT_UP, lambda evt, tid=toolId: self._emit_tool_event(wx.wxEVT_TOOL_RCLICKED, tid))
        if longHelp:
            btn.Bind(wx.EVT_ENTER_WINDOW, lambda evt, b=btn, msg=longHelp: self._on_tool_enter(evt, b, msg))
            btn.Bind(wx.EVT_LEAVE_WINDOW, lambda evt, b=btn: self._on_tool_leave(evt, b))

        border = max(1, self._tool_sep // 2)
        flag = wx.ALL | wx.EXPAND if self._is_vertical else wx.ALL | wx.ALIGN_CENTER_VERTICAL
        self._wrap_sizer.Add(btn, 0, flag, border)

        item = _ResponsiveToolItem(toolId, btn)
        self._tools.append(item)
        self._tools_by_id[toolId] = btn
        self._has_tools = True
        return item

    def AddSeparator(self):
        # Deferred insertion prevents leading, trailing, or consecutive double '||' dividers.
        if self._has_tools:
            self._pending_separator = True

    def AddStretchableSpace(self):
        # WrapSizer flows items cleanly; group trailing tools with a single deduplicated divider.
        if not self._is_vertical:
            self.AddSeparator()

    def Realize(self):
        self._pending_separator = False
        self._realized = True
        self.reflow_for_parent()
        return True

    def EnableTool(self, tool_id, enable):
        btn = self._tools_by_id.get(tool_id)
        if btn is not None:
            btn.Enable(bool(enable))
            if not enable and self._active_help_btn is btn:
                self._clear_status_help()

    def GetToolsCount(self):
        return len(self._tools)

    def GetToolByPos(self, pos):
        return self._tools[pos]

    def reflow_for_parent(self):
        """Recompute wrapped toolbar height (horizontal) or fixed width (vertical) for current frame size."""
        parent = self.GetParent()
        if parent is None:
            return
        if self._is_vertical:
            max_w = max((t.button.GetBestSize().width for t in self._tools), default=dip(self, 64))
            sb_pad = dip(self, 24) + dip(self, 8)
            target_w = max_w + sb_pad
            if self.GetMinSize().width != target_w:
                self.SetMinSize(wx.Size(target_w, -1))
            if isinstance(self._container, VerticalScrolledPanel):
                self._container.update_virtual_size()
            return

        cw = parent.GetClientSize().width
        if cw <= 0:
            return
        avail_w = max(1, cw - 2 * self._h_pad)
        self._wrap_sizer.SetDimension(self._h_pad, self._v_pad, avail_w, -1)
        needed_h = self._wrap_sizer.CalcMin().height
        if needed_h <= 0:
            needed_h = self._bitmap_size.height + dip(self, 12)
        total_h = needed_h + 2 * self._v_pad
        if self.GetMinSize().height != total_h:
            self.SetMinSize(wx.Size(-1, total_h))
        self._wrap_sizer.SetDimension(self._h_pad, self._v_pad, avail_w, needed_h)

    def _emit_tool_event(self, event_type, tool_id):
        if self._active_help_btn is not None:
            self._clear_status_help()
        evt = wx.CommandEvent(event_type, tool_id)
        evt.SetEventObject(self)
        parent = self.GetParent()
        if parent is not None:
            wx.PostEvent(parent, evt)

    def _on_destroy(self, event):
        if event.GetEventObject() is self and self._active_help_btn is not None:
            self._clear_status_help()
        event.Skip()

    def _on_tool_enter(self, event, btn, text):
        self._active_help_btn = btn
        self._apply_status_help(text, True)
        event.Skip()

    def _on_tool_leave(self, event, btn):
        if self._active_help_btn is btn:
            self._clear_status_help()
        event.Skip()

    def _clear_status_help(self):
        self._active_help_btn = None
        self._apply_status_help("", False)

    def _apply_status_help(self, text: str, show: bool):
        with contextlib.suppress(Exception):
            frame = wx.GetTopLevelParent(self)
            if isinstance(frame, wx.Frame) and not frame.IsBeingDeleted():
                if frame.GetStatusBar() is not None:
                    frame.DoGiveHelp(text, show)
                    return
            parent: Any = self.GetParent()
            if (
                parent is not None
                and not parent.IsBeingDeleted()
                and hasattr(parent, "statusBar")
                and parent.statusBar
            ):
                if show:
                    if not self._pushed_status_help:
                        parent.statusBar.PushStatusText(text, 0)
                        self._pushed_status_help = True
                    else:
                        parent.statusBar.SetStatusText(text, 0)
                elif self._pushed_status_help:
                    parent.statusBar.PopStatusText(0)
                    self._pushed_status_help = False


# ============================================================================
#                             Class ModernButton
# ============================================================================
class ModernButton(wx.Control):
    """Windows 11 Fluent-style custom-drawn button, drop-in compatible with ``wx.Button``.

    Replaces Win32 ``DarkMode_Explorer`` sharp-cornered white-bordered buttons on Windows
    with smooth rounded buttons (``5 DIP`` radius) and low-contrast hairline borders that
    mesh cleanly with ``ResponsiveToolBar`` in both Dark and Light modes.

    Variants:
    - ``"default"``: subtle elevated surface with low-contrast hairline border.
    - ``"primary"``: Fluent accent fill when enabled (e.g. ``Flash Device``), receding to
      the neutral disabled surface when disabled.
    - ``"danger"``: Fluent critical/red fill when enabled (e.g. ``WIPE All Data``),
      receding to the neutral disabled surface when disabled.
    - ``"ghost"``: borderless at rest with a rounded hover/press pill (for icon buttons).
    """

    def __init__(
        self,
        parent: wx.Window,
        id: int = wx.ID_ANY,
        label: str = "",
        pos: wx.Point = wx.DefaultPosition,
        size: wx.Size = wx.DefaultSize,
        style: int = 0,
        *,
        bitmap: Optional[Union[wx.Bitmap, wx.BitmapBundle]] = None,
        variant: str = "default",
        center_content: bool = False,
    ):
        super().__init__(parent, id=id, pos=pos, size=size, style=wx.BORDER_NONE | wx.WANTS_CHARS)
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        resolved_label = label or ""
        if not resolved_label:
            stock_label = _get_stock_button_label(id)
            if stock_label is not None:
                resolved_label = stock_label
        self._label = resolved_label
        if self._label:
            super().SetLabel(self._label)
        self._variant = variant
        self._center_content = center_content
        self._bitmap_source: Optional[Union[wx.Bitmap, wx.BitmapBundle]] = bitmap
        self._disabled_source: Optional[Union[wx.Bitmap, wx.BitmapBundle]] = None
        self._bitmap_pos = wx.LEFT
        self._bitmap_margin_x = dip(self, 4)
        self._bitmap_margin_y = 0
        self._hovered = False
        self._pressed = False
        self._cache_key: Optional[tuple[float, bool]] = None
        self._cached_normal: Optional[wx.Bitmap] = None
        self._cached_disabled: Optional[wx.Bitmap] = None

        self.Bind(wx.EVT_PAINT, self._on_paint)
        self.Bind(wx.EVT_ERASE_BACKGROUND, lambda evt: None)
        self.Bind(wx.EVT_ENTER_WINDOW, self._on_enter)
        self.Bind(wx.EVT_LEAVE_WINDOW, self._on_leave)
        self.Bind(wx.EVT_LEFT_DOWN, self._on_left_down)
        self.Bind(wx.EVT_LEFT_DCLICK, self._on_left_down)
        self.Bind(wx.EVT_LEFT_UP, self._on_left_up)
        self.Bind(wx.EVT_MOTION, self._on_motion)
        self.Bind(wx.EVT_MOUSE_CAPTURE_LOST, self._on_capture_lost)
        self.Bind(wx.EVT_SET_FOCUS, self._on_focus_change)
        self.Bind(wx.EVT_KILL_FOCUS, self._on_focus_change)
        self.Bind(wx.EVT_KEY_DOWN, self._on_key_down)
        self.Bind(wx.EVT_SYS_COLOUR_CHANGED, self._on_theme_or_dpi_change)
        dpi_evt = getattr(wx, "EVT_DPI_CHANGED", None)
        if dpi_evt is not None:
            self.Bind(dpi_evt, self._on_theme_or_dpi_change)

        self.InvalidateBestSize()
        self.SetInitialSize(size)

    def _invalidate_bitmap_cache(self) -> None:
        self._cache_key = None
        self._cached_normal = None
        self._cached_disabled = None

    def _get_bitmaps(self) -> tuple[Optional[wx.Bitmap], Optional[wx.Bitmap]]:
        if self._bitmap_source is None:
            return None, None
        scale = float(self.GetDPIScaleFactor()) if hasattr(self, "GetDPIScaleFactor") else 1.0
        key = (round(scale, 2), theme.is_dark_mode())
        if self._cache_key != key:
            normal = _resolve_toolbar_bitmap(self, self._bitmap_source)
            disabled = _resolve_toolbar_bitmap(self, self._disabled_source)
            if disabled is None and normal is not None:
                disabled = _make_disabled_toolbar_bitmap(normal)
            self._cached_normal = normal
            self._cached_disabled = disabled
            self._cache_key = key
        return self._cached_normal, self._cached_disabled

    def SetVariant(self, variant: str) -> None:
        self._variant = variant
        self.Refresh()

    def GetLabel(self) -> str:
        return self._label

    def SetLabel(self, label: str) -> None:
        self._label = label or ""
        super().SetLabel(self._label)
        self.InvalidateBestSize()
        self.Refresh()

    def GetLabelText(self) -> str:  # type: ignore[reportIncompatibleMethodOverride]
        return wx.Control.RemoveMnemonics(self._label)

    def SetLabelText(self, text: str) -> None:
        self.SetLabel(wx.Control.EscapeMnemonics(text or ""))

    @property
    def Label(self) -> str:
        return self.GetLabel()

    @Label.setter
    def Label(self, value: str, /) -> None:
        self.SetLabel(value)

    @property
    def LabelText(self) -> str:
        return self.GetLabelText()

    @LabelText.setter
    def LabelText(self, value: str, /) -> None:
        self.SetLabelText(value)

    def _display_label(self) -> str:
        if not self._label:
            return ""
        return wx.Control.RemoveMnemonics(self._label).strip()

    def SetBitmap(self, bitmap: Optional[Union[wx.Bitmap, wx.BitmapBundle]], dir: int = wx.LEFT) -> None:
        self._bitmap_source = bitmap
        if dir:
            self._bitmap_pos = dir
        self._invalidate_bitmap_cache()
        self.InvalidateBestSize()
        if self.GetMinSize() == wx.DefaultSize:
            self.SetInitialSize(wx.DefaultSize)
        self.Refresh()

    def SetBitmapDisabled(self, bitmap: Optional[Union[wx.Bitmap, wx.BitmapBundle]]) -> None:
        self._disabled_source = bitmap
        self._invalidate_bitmap_cache()
        self.Refresh()

    def SetBitmapPosition(self, dir: int) -> None:
        self._bitmap_pos = dir
        self.InvalidateBestSize()
        self.Refresh()

    def SetBitmapMargins(self, x_or_size: Union[wx.Size, int], y: Optional[int] = None) -> None:
        if isinstance(x_or_size, wx.Size):
            if x_or_size.width >= 0:
                self._bitmap_margin_x = x_or_size.width
            if x_or_size.height >= 0:
                self._bitmap_margin_y = x_or_size.height
        else:
            if int(x_or_size) >= 0:
                self._bitmap_margin_x = int(x_or_size)
            if y is not None and int(y) >= 0:
                self._bitmap_margin_y = int(y)
        self.InvalidateBestSize()
        self.Refresh()

    def GetBitmap(self) -> wx.Bitmap:
        normal, _ = self._get_bitmaps()
        return normal if normal is not None else wx.NullBitmap

    Bitmap = property(GetBitmap, SetBitmap)

    def SetFont(self, font: wx.Font) -> bool:
        res = super().SetFont(font)
        self.InvalidateBestSize()
        self.Refresh()
        return res

    @property
    def Font(self) -> wx.Font:
        return super().GetFont()

    @Font.setter
    def Font(self, value: wx.Font, /) -> None:
        self.SetFont(value)

    def SetDefault(self) -> None:
        self._variant = "primary"
        self.Refresh()

    def Enable(self, enable: bool = True) -> bool:
        res = super().Enable(bool(enable))
        if not enable:
            if self.HasCapture():
                with contextlib.suppress(Exception):
                    self.ReleaseMouse()
            self._hovered = False
            self._pressed = False
        self.Refresh()
        return res

    @property
    def Enabled(self) -> bool:
        return self.IsEnabled()

    @Enabled.setter
    def Enabled(self, value: bool, /) -> None:
        self.Enable(value)

    def Disable(self) -> bool:
        return self.Enable(False)

    def DoGetBestClientSize(self) -> wx.Size:
        normal, _ = self._get_bitmaps()
        has_icon = normal is not None
        display_text = self._display_label()
        has_text = bool(display_text)

        bmp_w, bmp_h = _bitmap_logical_size(normal) if normal is not None else (0, 0)
        text_w, text_h = (0, 0)
        if has_text:
            dc = wx.ClientDC(self)
            dc.SetFont(self.GetFont())
            text_w, text_h = dc.GetTextExtent(display_text)

        if self._variant == "ghost" and has_icon and not has_text:
            pad_x = dip(self, 4)
            pad_y = dip(self, 4)
            return wx.Size(bmp_w + 2 * pad_x, bmp_h + 2 * pad_y)

        pad_x = dip(self, 10)
        pad_y = dip(self, 3)
        min_h = dip(self, 24)
        if has_icon and has_text:
            gap = max(dip(self, 6), self._bitmap_margin_x + dip(self, 2))
            if self._bitmap_pos in (wx.TOP, wx.BOTTOM):
                w = max(dip(self, 56), max(bmp_w, text_w) + 2 * pad_x)
                h = max(min_h, bmp_h + dip(self, 3) + text_h + 2 * pad_y)
            else:
                w = max(dip(self, 68), pad_x + bmp_w + gap + text_w + pad_x)
                h = max(min_h, max(bmp_h, text_h) + 2 * pad_y)
            return wx.Size(w, h)
        if has_icon:
            pad_icon = dip(self, 4)
            return wx.Size(max(dip(self, 28), bmp_w + 2 * pad_icon), max(min_h, bmp_h + 2 * pad_icon))
        if has_text:
            return wx.Size(max(dip(self, 64), text_w + 2 * dip(self, 12)), max(min_h, text_h + 2 * pad_y))
        return wx.Size(dip(self, 64), min_h)

    def _on_theme_or_dpi_change(self, event: wx.Event) -> None:
        self._invalidate_bitmap_cache()
        self.InvalidateBestSize()
        self.Refresh()
        event.Skip()

    def _on_focus_change(self, event: wx.FocusEvent) -> None:
        self.Refresh()
        event.Skip()

    def _on_enter(self, event: wx.MouseEvent) -> None:
        if self.IsEnabled() and not self._hovered:
            self._hovered = True
            self.Refresh()
        event.Skip()

    def _on_leave(self, event: wx.MouseEvent) -> None:
        if self._hovered and not self._pressed:
            self._hovered = False
            self.Refresh()
        event.Skip()

    def _on_left_down(self, event: wx.MouseEvent) -> None:
        if not self.IsEnabled():
            return
        self._pressed = True
        self._hovered = True
        if not self.HasCapture():
            with contextlib.suppress(Exception):
                self.CaptureMouse()
        self.Refresh()

    def _on_motion(self, event: wx.MouseEvent) -> None:
        if self._pressed and self.IsEnabled():
            inside = self.GetClientRect().Contains(event.GetPosition())
            if inside != self._hovered:
                self._hovered = inside
                self.Refresh()
        event.Skip()

    def _on_left_up(self, event: wx.MouseEvent) -> None:
        was_pressed = self._pressed
        if self.HasCapture():
            with contextlib.suppress(Exception):
                self.ReleaseMouse()
        inside = self.GetClientRect().Contains(event.GetPosition())
        self._pressed = False
        self._hovered = inside and self.IsEnabled()
        self.Refresh()
        if was_pressed and inside and self.IsEnabled():
            self._fire_click()

    def _on_capture_lost(self, _event: wx.MouseCaptureLostEvent) -> None:
        self._pressed = False
        self._hovered = False
        self.Refresh()

    def _on_key_down(self, event: wx.KeyEvent) -> None:
        if self.IsEnabled() and event.GetKeyCode() in (wx.WXK_SPACE, wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            self._fire_click()
            return
        event.Skip()

    def _fire_click(self) -> None:
        evt = wx.CommandEvent(wx.wxEVT_BUTTON, self.GetId())
        evt.SetEventObject(self)
        wx.PostEvent(self, evt)

    def _surface_bg(self) -> wx.Colour:
        parent = self.GetParent()
        if parent is not None:
            col = parent.GetBackgroundColour()
            if col.IsOk():
                return col
        return theme.get_panel_bg()

    def _resolve_colors(self, enabled: bool, dark: bool) -> tuple[Optional[wx.Colour], Optional[wx.Colour], wx.Colour]:
        """Return ``(fill_colour, border_colour, text_colour)`` for current state."""
        hovered = enabled and self._hovered
        pressed = enabled and self._pressed and self._hovered

        if self._variant == "ghost":
            text_col = (
                (wx.Colour(236, 236, 236) if dark else theme.get_text_colour())
                if enabled
                else (wx.Colour(120, 120, 120) if dark else wx.Colour(150, 150, 150))
            )
            if pressed:
                fill = wx.Colour(255, 255, 255, 38) if dark else wx.Colour(0, 0, 0, 26)
                border = wx.Colour(255, 255, 255, 50) if dark else wx.Colour(0, 0, 0, 40)
                return fill, border, text_col
            if hovered:
                fill = wx.Colour(255, 255, 255, 24) if dark else wx.Colour(0, 0, 0, 14)
                border = wx.Colour(255, 255, 255, 34) if dark else wx.Colour(0, 0, 0, 26)
                return fill, border, text_col
            return None, None, text_col

        if self._variant == "primary" and enabled:
            text_col = wx.Colour(255, 255, 255)
            if dark:
                if pressed:
                    return wx.Colour(0, 101, 179), wx.Colour(255, 255, 255, 26), text_col
                if hovered:
                    return wx.Colour(25, 134, 218), wx.Colour(255, 255, 255, 50), text_col
                return wx.Colour(0, 120, 212), wx.Colour(255, 255, 255, 36), text_col
            else:
                if pressed:
                    return wx.Colour(0, 86, 161), wx.Colour(0, 0, 0, 32), text_col
                if hovered:
                    return wx.Colour(24, 117, 198), wx.Colour(0, 0, 0, 32), text_col
                return wx.Colour(0, 103, 192), wx.Colour(0, 0, 0, 26), text_col

        if self._variant == "danger" and enabled:
            text_col = wx.Colour(255, 255, 255)
            if dark:
                if pressed:
                    return wx.Colour(168, 35, 22), wx.Colour(255, 255, 255, 26), text_col
                if hovered:
                    return wx.Colour(216, 59, 43), wx.Colour(255, 255, 255, 50), text_col
                return wx.Colour(196, 43, 28), wx.Colour(255, 255, 255, 36), text_col
            else:
                if pressed:
                    return wx.Colour(153, 30, 19), wx.Colour(0, 0, 0, 32), text_col
                if hovered:
                    return wx.Colour(178, 36, 23), wx.Colour(0, 0, 0, 32), text_col
                return wx.Colour(196, 43, 28), wx.Colour(0, 0, 0, 26), text_col

        # Default (or disabled primary/danger)
        if not enabled:
            if dark:
                return wx.Colour(34, 34, 36), wx.Colour(255, 255, 255, 14), wx.Colour(118, 118, 118)
            return wx.Colour(243, 243, 243), wx.Colour(0, 0, 0, 20), wx.Colour(152, 152, 152)

        if dark:
            text_col = wx.Colour(238, 238, 238)
            if pressed:
                return wx.Colour(37, 37, 40), wx.Colour(255, 255, 255, 22), text_col
            if hovered:
                return wx.Colour(56, 56, 60), wx.Colour(255, 255, 255, 46), text_col
            return wx.Colour(45, 45, 48), wx.Colour(255, 255, 255, 28), text_col
        else:
            text_col = theme.get_text_colour()
            if pressed:
                return wx.Colour(232, 232, 232), wx.Colour(0, 0, 0, 44), text_col
            if hovered:
                return wx.Colour(243, 243, 243), wx.Colour(0, 0, 0, 52), text_col
            return wx.Colour(252, 252, 252), wx.Colour(0, 0, 0, 38), text_col

    def _on_paint(self, _event: wx.PaintEvent) -> None:
        dc = wx.AutoBufferedPaintDC(self)
        w, h = self.GetClientSize()
        if w <= 0 or h <= 0:
            return

        dark = theme.is_dark_mode()
        enabled = _is_control_enabled(self)
        if self._hovered and not self._pressed:
            with contextlib.suppress(Exception):
                if not self.GetScreenRect().Contains(wx.GetMousePosition()):
                    self._hovered = False
        bg = self._surface_bg()

        dc.SetBackground(wx.Brush(bg))
        dc.Clear()

        fill, border, text_col = self._resolve_colors(enabled, dark)
        show_focus = enabled and self.HasFocus()
        if fill is not None or border is not None or show_focus:
            gc = wx.GraphicsContext.Create(dc)
            if gc is not None:
                radius = float(dip(self, 5))
                if fill is not None or border is not None:
                    gc.SetBrush(gc.CreateBrush(wx.Brush(fill)) if fill is not None else wx.NullGraphicsBrush)
                    gc.SetPen(gc.CreatePen(wx.Pen(border, 1)) if border is not None else wx.NullGraphicsPen)
                    gc.DrawRoundedRectangle(0.5, 0.5, max(1.0, w - 1.0), max(1.0, h - 1.0), radius)
                if show_focus:
                    acc = theme.get_accent_colour()
                    ring = wx.Colour(255, 255, 255, 210) if self._variant in ("primary", "danger") else wx.Colour(acc.Red(), acc.Green(), acc.Blue(), 195)
                    gc.SetBrush(wx.NullGraphicsBrush)
                    gc.SetPen(gc.CreatePen(wx.Pen(ring, 1)))
                    gc.DrawRoundedRectangle(1.5, 1.5, max(1.0, w - 3.0), max(1.0, h - 3.0), max(1.0, radius - 1.0))
                del gc

        normal, disabled = self._get_bitmaps()
        bmp = normal if enabled else (disabled if disabled is not None else normal)
        has_icon = bmp is not None and bmp.IsOk()
        display_text = self._display_label()
        has_text = bool(display_text)
        press_dy = 1 if (enabled and self._pressed and self._hovered) else 0

        bmp_w, bmp_h = _bitmap_logical_size(bmp) if (has_icon and bmp is not None) else (0, 0)
        text_w, text_h = (0, 0)
        if has_text:
            dc.SetFont(self.GetFont())
            text_w, text_h = dc.GetTextExtent(display_text)

        if has_icon and has_text and bmp is not None:
            gap = max(dip(self, 6), self._bitmap_margin_x + dip(self, 2))
            if self._bitmap_pos in (wx.TOP, wx.BOTTOM):
                v_gap = dip(self, 3)
                total_h = bmp_h + v_gap + text_h
                top = max(dip(self, 2), (h - total_h) // 2) + press_dy
                dc.DrawBitmap(bmp, (w - bmp_w) // 2, top, True)
                dc.SetTextForeground(text_col)
                dc.DrawText(display_text, (w - text_w) // 2, top + bmp_h + v_gap)
            elif self._center_content:
                total_w = bmp_w + gap + text_w
                start_x = max(dip(self, 8), (w - total_w) // 2)
                dc.DrawBitmap(bmp, start_x, (h - bmp_h) // 2 + press_dy, True)
                dc.SetTextForeground(text_col)
                dc.DrawText(display_text, start_x + bmp_w + gap, (h - text_h) // 2 + press_dy)
            else:
                left_pad = max(dip(self, 8), self._bitmap_margin_x + dip(self, 4))
                bx = left_pad
                by = (h - bmp_h) // 2 + press_dy
                dc.DrawBitmap(bmp, bx, by, True)
                content_left = bx + bmp_w + gap
                avail_w = max(text_w, w - content_left - dip(self, 6))
                tx = content_left + max(0, (avail_w - text_w) // 2)
                ty = (h - text_h) // 2 + press_dy
                dc.SetTextForeground(text_col)
                dc.DrawText(display_text, tx, ty)
        elif has_icon and bmp is not None:
            dc.DrawBitmap(bmp, (w - bmp_w) // 2, (h - bmp_h) // 2 + press_dy, True)
        elif has_text:
            dc.SetTextForeground(text_col)
            dc.DrawText(display_text, (w - text_w) // 2, (h - text_h) // 2 + press_dy)


# ============================================================================
#                          Class ModernSurfaceFrame
# ============================================================================
class ModernSurfaceFrame(wx.Panel):
    """Windows 11 Fluent-style rounded container that replaces harsh Win32 borders.

    Wraps a borderless child (``wx.TextCtrl``, ``wx.ListCtrl``, etc.) inside a
    ``5 DIP`` rounded surface with a low-contrast hairline border (and a subtle
    Fluent accent focus underline/ring when ``field=True``).
    """

    def __init__(
        self,
        parent: wx.Window,
        *,
        field: bool = False,
        bg_colour: Optional[wx.Colour] = None,
    ):
        super().__init__(parent, id=wx.ID_ANY, style=wx.BORDER_NONE | wx.TAB_TRAVERSAL | wx.CLIP_CHILDREN)
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self._field = field
        self._custom_bg = bg_colour
        self._child: Optional[wx.Window] = None
        self._focused = False

        self.Bind(wx.EVT_PAINT, self._on_paint)
        self.Bind(wx.EVT_ERASE_BACKGROUND, lambda evt: None)
        self.Bind(wx.EVT_SIZE, self._on_size)
        self.Bind(wx.EVT_SYS_COLOUR_CHANGED, self._on_sys_colour_changed)

    def _on_size(self, event: wx.SizeEvent) -> None:
        self.Refresh()
        event.Skip()

    def _on_sys_colour_changed(self, event: wx.SysColourChangedEvent) -> None:
        self._sync_child_bg()
        self.Refresh()
        event.Skip()

    def _surface_fill(self) -> wx.Colour:
        if self._custom_bg is not None and self._custom_bg.IsOk():
            return self._custom_bg
        dark = theme.is_dark_mode()
        if self._field:
            if not _is_control_enabled(self):
                return wx.Colour(28, 28, 30) if dark else wx.Colour(244, 244, 244)
            return wx.Colour(43, 43, 43) if dark else wx.Colour(255, 255, 255)
        return theme.get_window_bg()

    def _sync_child_bg(self) -> None:
        if self._child is None:
            return
        if self._field:
            fill = self._surface_fill()
            self._child.SetBackgroundColour(fill)
            self._child.SetForegroundColour(theme.get_text_colour())

    def set_child(self, child: wx.Window) -> wx.Window:
        """Attach ``child`` inside the rounded surface and bind focus tracking."""
        self._child = child
        self._sync_child_bg()
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        if self._field:
            pad_x = dip(self, 7)
            pad_y = dip(self, 4)
            v_wrap = wx.BoxSizer(wx.VERTICAL)
            v_wrap.AddStretchSpacer(1)
            v_wrap.Add(child, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, pad_x)
            v_wrap.AddStretchSpacer(1)
            sizer.Add(v_wrap, 1, wx.EXPAND | wx.TOP | wx.BOTTOM, pad_y)
            self.SetMinSize(wx.Size(dip(self, 80), dip(self, 26)))
        else:
            pad = dip(self, 3)
            sizer.Add(child, 1, wx.EXPAND | wx.ALL, pad)
        self.SetSizer(sizer)
        if self._field:
            child.Bind(wx.EVT_SET_FOCUS, self._on_child_focus)
            child.Bind(wx.EVT_KILL_FOCUS, self._on_child_blur)
        return child

    def _on_child_focus(self, event: wx.FocusEvent) -> None:
        self._focused = True
        if self._field:
            self.Refresh(False)
        event.Skip()

    def _on_child_blur(self, event: wx.FocusEvent) -> None:
        self._focused = False
        if self._field:
            self.Refresh(False)
        event.Skip()

    def Enable(self, enable: bool = True) -> bool:
        res = super().Enable(bool(enable))
        self._sync_child_bg()
        self.Refresh()
        if self._child is not None:
            self._child.Refresh()
        return res

    def Disable(self) -> bool:
        return self.Enable(False)

    def _parent_bg(self) -> wx.Colour:
        parent = self.GetParent()
        if parent is not None:
            col = parent.GetBackgroundColour()
            if col.IsOk():
                return col
        return theme.get_panel_bg()

    def _on_paint(self, _event: wx.PaintEvent) -> None:
        dc = wx.AutoBufferedPaintDC(self)
        w, h = self.GetClientSize()
        if w <= 0 or h <= 0:
            return
        dark = theme.is_dark_mode()
        dc.SetBackground(wx.Brush(self._parent_bg()))
        dc.Clear()

        enabled = _is_control_enabled(self)
        fill = self._surface_fill()
        if not enabled:
            border = wx.Colour(255, 255, 255, 14) if dark else wx.Colour(0, 0, 0, 20)
        elif self._field and self._focused:
            acc = theme.get_accent_colour()
            border = wx.Colour(acc.Red(), acc.Green(), acc.Blue(), 190)
        else:
            border = wx.Colour(255, 255, 255, 28) if dark else wx.Colour(0, 0, 0, 38)

        gc = wx.GraphicsContext.Create(dc)
        if gc is not None:
            radius = float(dip(self, 5))
            gc.SetBrush(gc.CreateBrush(wx.Brush(fill)))
            gc.SetPen(gc.CreatePen(wx.Pen(border, 1)))
            gc.DrawRoundedRectangle(0.5, 0.5, max(1.0, w - 1.0), max(1.0, h - 1.0), radius)
            if self._field and self._focused and enabled:
                acc = theme.get_accent_colour()
                inset = max(2.0, radius * 0.65)
                if w > 2 * inset:
                    gc.SetPen(gc.CreatePen(wx.Pen(acc, 2)))
                    gc.StrokeLine(inset, h - 1.0, w - inset, h - 1.0)
            del gc


# ============================================================================
#                            Class ModernDivider
# ============================================================================
class ModernDivider(wx.Window):
    """Subtle 1px hairline divider replacing harsh etched Win32 ``wx.StaticLine``."""

    def __init__(self, parent: wx.Window, orient: int = wx.LI_HORIZONTAL):
        super().__init__(parent, id=wx.ID_ANY, style=wx.BORDER_NONE)
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self._is_vertical = bool(orient & wx.LI_VERTICAL)
        thickness = max(1, dip(self, 1))
        if self._is_vertical:
            self.SetMinSize(wx.Size(thickness, -1))
        else:
            self.SetMinSize(wx.Size(-1, thickness))
        self.Bind(wx.EVT_PAINT, self._on_paint)
        self.Bind(wx.EVT_ERASE_BACKGROUND, lambda evt: None)
        self.Bind(wx.EVT_SIZE, self._on_size)
        self.Bind(wx.EVT_SYS_COLOUR_CHANGED, self._on_sys_colour_changed)

    def AcceptsFocus(self) -> bool:
        return False

    def _on_size(self, event: wx.SizeEvent) -> None:
        self.Refresh()
        event.Skip()

    def _on_sys_colour_changed(self, event: wx.SysColourChangedEvent) -> None:
        self.Refresh()
        event.Skip()

    def _on_paint(self, _event: wx.PaintEvent) -> None:
        dc = wx.AutoBufferedPaintDC(self)
        w, h = self.GetClientSize()
        if w <= 0 or h <= 0:
            return
        parent = self.GetParent()
        bg = parent.GetBackgroundColour() if parent is not None and parent.GetBackgroundColour().IsOk() else theme.get_panel_bg()
        dc.SetBackground(wx.Brush(bg))
        dc.Clear()

        line_col = wx.Colour(255, 255, 255, 26) if theme.is_dark_mode() else wx.Colour(0, 0, 0, 26)
        gc = wx.GraphicsContext.Create(dc)
        if gc is not None:
            gc.SetPen(gc.CreatePen(wx.Pen(line_col, 1)))
            if self._is_vertical:
                x = w / 2.0
                gc.StrokeLine(x, 0.0, x, float(h))
            else:
                y = h / 2.0
                gc.StrokeLine(0.0, y, float(w), y)
            del gc


# ============================================================================
#                            Class ModernTextCtrl
# ============================================================================
class ModernTextCtrl(ModernSurfaceFrame):
    """Windows Fluent rounded single-line text input, drop-in compatible with ``wx.TextCtrl``."""

    def __init__(
        self,
        parent: wx.Window,
        id: int = wx.ID_ANY,
        value: str = "",
        pos: wx.Point = wx.DefaultPosition,
        size: wx.Size = wx.DefaultSize,
        style: int = 0,
    ):
        super().__init__(parent, field=True)
        inner_style = (style & ~wx.BORDER_MASK) | wx.BORDER_NONE
        self._text = wx.TextCtrl(self, id=wx.ID_ANY, value=value or "", style=inner_style)
        self._text.SetMinSize(wx.Size(dip(self, 24), -1))
        self.set_child(self._text)
        min_w = size.width if (isinstance(size, wx.Size) and size.width > 0) else dip(self, 60)
        min_h = size.height if (isinstance(size, wx.Size) and size.height > 0) else dip(self, 26)
        self.SetMinSize(wx.Size(min_w, min_h))

        self._text.Bind(wx.EVT_TEXT, self._forward_text)
        if inner_style & wx.TE_PROCESS_ENTER:
            self._text.Bind(wx.EVT_TEXT_ENTER, self._forward_enter)

    def _forward_text(self, event: wx.CommandEvent) -> None:
        evt = wx.CommandEvent(wx.wxEVT_TEXT, self.GetId())
        evt.SetEventObject(self)
        evt.SetString(self._text.GetValue())
        self.ProcessWindowEvent(evt)
        event.Skip()

    def _forward_enter(self, event: wx.CommandEvent) -> None:
        evt = wx.CommandEvent(wx.wxEVT_TEXT_ENTER, self.GetId())
        evt.SetEventObject(self)
        evt.SetString(self._text.GetValue())
        self.ProcessWindowEvent(evt)
        event.Skip()

    def SetMinSize(self, size: Union[wx.Size, tuple[int, int]]) -> None:
        w = size.width if isinstance(size, wx.Size) else int(size[0])
        h = size.height if isinstance(size, wx.Size) else int(size[1])
        if h <= 0:
            h = dip(self, 26)
        super().SetMinSize(wx.Size(w, h))

    def GetValue(self) -> str:
        return self._text.GetValue()

    def SetValue(self, value: str) -> None:
        self._text.SetValue(value or "")

    @property
    def Value(self) -> str:
        return self.GetValue()

    @Value.setter
    def Value(self, value: str) -> None:
        self.SetValue(value)

    def ChangeValue(self, value: str) -> None:
        self._text.ChangeValue(value or "")

    def Clear(self) -> None:
        self._text.Clear()

    def IsEmpty(self) -> bool:
        return self._text.IsEmpty()

    def GetHint(self) -> str:
        return self._text.GetHint()

    def SetHint(self, hint: str) -> bool:
        return self._text.SetHint(hint)

    @property
    def Hint(self) -> str:
        return self.GetHint()

    @Hint.setter
    def Hint(self, hint: str) -> None:
        self.SetHint(hint)

    @overload
    def SetToolTip(self, tip: wx.ToolTip) -> None: ...

    @overload
    def SetToolTip(self, tipString: str) -> None: ...

    def SetToolTip(self, *args: Any, **kwargs: Any) -> None:
        super().SetToolTip(*args, **kwargs)
        self._text.SetToolTip(*args, **kwargs)

    def SetFont(self, font: wx.Font) -> bool:
        super().SetFont(font)
        return self._text.SetFont(font)

    def SetInsertionPointEnd(self) -> None:
        self._text.SetInsertionPointEnd()

    def SelectAll(self) -> None:
        self._text.SelectAll()

    def SetSelection(self, from_: int, to_: int) -> None:
        self._text.SetSelection(from_, to_)

    def SetFocus(self) -> None:
        self._text.SetFocus()

    def GetTextCtrl(self) -> wx.TextCtrl:
        return self._text


# ============================================================================
#                      Class _SearchIconWidget
# ============================================================================
class _SearchIconWidget(wx.Window):
    """Crisp anti-aliased magnifying glass or clear-X glyph inside ``ModernSearchCtrl``."""

    def __init__(self, parent: "ModernSearchCtrl", kind: str, on_click):
        super().__init__(parent, id=wx.ID_ANY, style=wx.BORDER_NONE)
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self._owner = parent
        self._kind = kind  # "search" or "clear"
        self._on_click = on_click
        self._hovered = False
        sz = dip(self, 20)
        self.SetMinSize(wx.Size(sz, sz))
        self.Bind(wx.EVT_PAINT, self._on_paint)
        self.Bind(wx.EVT_ERASE_BACKGROUND, lambda evt: None)
        self.Bind(wx.EVT_ENTER_WINDOW, self._on_enter)
        self.Bind(wx.EVT_LEAVE_WINDOW, self._on_leave)
        self.Bind(wx.EVT_LEFT_UP, self._on_left_up)

    def AcceptsFocus(self) -> bool:
        return False

    def _on_enter(self, event: wx.MouseEvent) -> None:
        if self._kind == "clear" and self.IsEnabled():
            self._hovered = True
            self.Refresh()
        event.Skip()

    def _on_leave(self, event: wx.MouseEvent) -> None:
        if self._hovered:
            self._hovered = False
            self.Refresh()
        event.Skip()

    def _on_left_up(self, _event: wx.MouseEvent) -> None:
        if self.IsEnabled() and callable(self._on_click):
            self._on_click()

    def _on_paint(self, _event: wx.PaintEvent) -> None:
        dc = wx.AutoBufferedPaintDC(self)
        w, h = self.GetClientSize()
        if w <= 0 or h <= 0:
            return
        bg = self._owner._surface_fill()
        dc.SetBackground(wx.Brush(bg))
        dc.Clear()

        dark = theme.is_dark_mode()
        gc = wx.GraphicsContext.Create(dc)
        if gc is None:
            return
        cx, cy = w / 2.0, h / 2.0
        if self._kind == "search":
            col = wx.Colour(165, 165, 165) if dark else wx.Colour(110, 110, 110)
            r = float(dip(self, 4))
            gc.SetPen(gc.CreatePen(wx.Pen(col, max(1, dip(self, 1)))))
            gc.SetBrush(wx.NullGraphicsBrush)
            gc.DrawEllipse(cx - r - 1.0, cy - r - 1.0, r * 2.0, r * 2.0)
            handle = float(dip(self, 3))
            gc.StrokeLine(cx + r * 0.55, cy + r * 0.55, cx + r * 0.55 + handle, cy + r * 0.55 + handle)
        else:
            if self._hovered:
                pill = wx.Colour(255, 255, 255, 28) if dark else wx.Colour(0, 0, 0, 18)
                pr = float(dip(self, 8))
                gc.SetBrush(gc.CreateBrush(wx.Brush(pill)))
                gc.SetPen(wx.NullGraphicsPen)
                gc.DrawEllipse(cx - pr, cy - pr, pr * 2.0, pr * 2.0)
            col = (
                (wx.Colour(220, 220, 220) if self._hovered else wx.Colour(150, 150, 150))
                if dark
                else (wx.Colour(60, 60, 60) if self._hovered else wx.Colour(120, 120, 120))
            )
            arm = float(dip(self, 3))
            gc.SetPen(gc.CreatePen(wx.Pen(col, max(1, dip(self, 1)))))
            gc.StrokeLine(cx - arm, cy - arm, cx + arm, cy + arm)
            gc.StrokeLine(cx + arm, cy - arm, cx - arm, cy + arm)
        del gc


# ============================================================================
#                           Class ModernSearchCtrl
# ============================================================================
class ModernSearchCtrl(ModernSurfaceFrame):
    """Windows Fluent rounded search/input box, drop-in compatible with ``wx.SearchCtrl``."""

    def __init__(
        self,
        parent: wx.Window,
        id: int = wx.ID_ANY,
        value: str = "",
        pos: wx.Point = wx.DefaultPosition,
        size: wx.Size = wx.DefaultSize,
        style: int = 0,
    ):
        super().__init__(parent, field=True)
        self._show_search = True
        self._show_cancel = False

        inner_style = wx.BORDER_NONE | wx.TE_PROCESS_ENTER
        self._search_glyph = _SearchIconWidget(self, "search", self._on_search_clicked)
        self._text = wx.TextCtrl(self, id=wx.ID_ANY, value=value or "", style=inner_style)
        self._text.SetMinSize(wx.Size(dip(self, 40), -1))
        self._clear_glyph = _SearchIconWidget(self, "clear", self._on_clear_clicked)
        self._clear_glyph.Hide()

        self._child = self._text
        self._sync_child_bg()

        row = wx.BoxSizer(wx.HORIZONTAL)
        pad_x = dip(self, 6)
        pad_y = dip(self, 3)
        row.Add(self._search_glyph, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, dip(self, 4))
        text_wrap = wx.BoxSizer(wx.VERTICAL)
        text_wrap.AddStretchSpacer(1)
        text_wrap.Add(self._text, 0, wx.EXPAND)
        text_wrap.AddStretchSpacer(1)
        row.Add(text_wrap, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP | wx.BOTTOM, pad_y)
        row.Add(self._clear_glyph, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, dip(self, 4))
        outer = wx.BoxSizer(wx.HORIZONTAL)
        outer.Add(row, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, max(1, pad_x // 3))
        self.SetSizer(outer)

        min_w = size.width if (isinstance(size, wx.Size) and size.width > 0) else dip(self, 120)
        min_h = size.height if (isinstance(size, wx.Size) and size.height > 0) else dip(self, 26)
        self.SetMinSize(wx.Size(min_w, min_h))

        self._text.Bind(wx.EVT_SET_FOCUS, self._on_child_focus)
        self._text.Bind(wx.EVT_KILL_FOCUS, self._on_child_blur)
        self._text.Bind(wx.EVT_TEXT, self._on_text)
        self._text.Bind(wx.EVT_TEXT_ENTER, self._on_enter)
        self._update_clear_visibility()

    def _update_clear_visibility(self) -> None:
        want = self._show_cancel and bool(self._text.GetValue())
        if self._clear_glyph.IsShown() != want:
            self._clear_glyph.Show(want)
            self.Layout()
            self.Refresh()

    def _on_text(self, event: wx.CommandEvent) -> None:
        self._update_clear_visibility()
        evt = wx.CommandEvent(wx.wxEVT_TEXT, self.GetId())
        evt.SetEventObject(self)
        evt.SetString(self._text.GetValue())
        self.ProcessWindowEvent(evt)
        event.Skip()

    def _on_enter(self, _event: wx.CommandEvent) -> None:
        val = self._text.GetValue()
        enter_evt = wx.CommandEvent(wx.wxEVT_TEXT_ENTER, self.GetId())
        enter_evt.SetEventObject(self)
        enter_evt.SetString(val)
        self.ProcessWindowEvent(enter_evt)
        search_evt = wx.CommandEvent(wx.wxEVT_SEARCH, self.GetId())
        search_evt.SetEventObject(self)
        search_evt.SetString(val)
        self.ProcessWindowEvent(search_evt)

    def _on_search_clicked(self) -> None:
        search_evt = wx.CommandEvent(wx.wxEVT_SEARCH, self.GetId())
        search_evt.SetEventObject(self)
        search_evt.SetString(self._text.GetValue())
        self.ProcessWindowEvent(search_evt)

    def _on_clear_clicked(self) -> None:
        self._text.SetValue("")
        self._text.SetFocus()
        cancel_evt = wx.CommandEvent(wx.wxEVT_SEARCHCTRL_CANCEL_BTN, self.GetId())
        cancel_evt.SetEventObject(self)
        cancel_evt.SetString("")
        self.ProcessWindowEvent(cancel_evt)

    def SetMinSize(self, size: Union[wx.Size, tuple[int, int]]) -> None:
        w = size.width if isinstance(size, wx.Size) else int(size[0])
        h = size.height if isinstance(size, wx.Size) else int(size[1])
        if h <= 0:
            h = dip(self, 26)
        super().SetMinSize(wx.Size(w, h))

    def ShowSearchButton(self, show: bool = True) -> None:
        self._show_search = bool(show)
        self._search_glyph.Show(self._show_search)
        self.Layout()
        self.Refresh()

    def ShowCancelButton(self, show: bool = True) -> None:
        self._show_cancel = bool(show)
        self._update_clear_visibility()

    def GetDescriptiveText(self) -> str:
        return self._text.GetHint()

    def SetDescriptiveText(self, text: str) -> None:
        self._text.SetHint(text or "")

    @property
    def DescriptiveText(self) -> str:
        return self.GetDescriptiveText()

    @DescriptiveText.setter
    def DescriptiveText(self, text: str) -> None:
        self.SetDescriptiveText(text)

    def GetHint(self) -> str:
        return self._text.GetHint()

    def SetHint(self, hint: str) -> bool:
        return self._text.SetHint(hint or "")

    @property
    def Hint(self) -> str:
        return self.GetHint()

    @Hint.setter
    def Hint(self, hint: str) -> None:
        self.SetHint(hint)

    def GetValue(self) -> str:
        return self._text.GetValue()

    def SetValue(self, value: str) -> None:
        self._text.SetValue(value or "")
        self._update_clear_visibility()

    @property
    def Value(self) -> str:
        return self.GetValue()

    @Value.setter
    def Value(self, value: str) -> None:
        self.SetValue(value)

    def ChangeValue(self, value: str) -> None:
        self._text.ChangeValue(value or "")
        self._update_clear_visibility()

    def Clear(self) -> None:
        self._text.Clear()
        self._update_clear_visibility()

    def IsEmpty(self) -> bool:
        return self._text.IsEmpty()

    @overload
    def SetToolTip(self, tip: wx.ToolTip) -> None: ...

    @overload
    def SetToolTip(self, tipString: str) -> None: ...

    def SetToolTip(self, *args: Any, **kwargs: Any) -> None:
        super().SetToolTip(*args, **kwargs)
        self._text.SetToolTip(*args, **kwargs)

    def SetFont(self, font: wx.Font) -> bool:
        super().SetFont(font)
        return self._text.SetFont(font)

    def SetSelection(self, from_: int, to_: int) -> None:
        self._text.SetSelection(from_, to_)

    def SetFocus(self) -> None:
        self._text.SetFocus()

    def Enable(self, enable: bool = True) -> bool:
        res = super().Enable(enable)
        self._search_glyph.Refresh()
        self._clear_glyph.Refresh()
        return res


# ============================================================================
#                            Class ModernRadioBox
# ============================================================================
class ModernRadioBox(ModernSurfaceFrame):
    """Windows Fluent rounded radio group replacing sharp white-bordered ``wx.RadioBox``."""

    def __init__(
        self,
        parent: wx.Window,
        choices: list[str],
        style: int = wx.RA_VERTICAL,
    ):
        dark = theme.is_dark_mode()
        card_bg = wx.Colour(34, 34, 36) if dark else wx.Colour(246, 246, 246)
        super().__init__(parent, field=False, bg_colour=card_bg)
        self.SetBackgroundColour(card_bg)
        self._choices = list(choices)
        self._radios: list[wx.RadioButton] = []
        self._selection = 0 if self._choices else wx.NOT_FOUND

        orient = wx.HORIZONTAL if (style & wx.RA_HORIZONTAL) else wx.VERTICAL
        inner = wx.BoxSizer(orient)
        gap = dip(self, 3)
        for idx, text in enumerate(self._choices):
            rb_style = wx.RB_GROUP if idx == 0 else 0
            rb = wx.RadioButton(self, wx.ID_ANY, text, style=rb_style)
            rb.SetBackgroundColour(card_bg)
            if idx == 0:
                rb.SetValue(True)
            rb.Bind(wx.EVT_RADIOBUTTON, lambda evt, i=idx: self._on_radio_selected(i))
            self._radios.append(rb)
            inner.Add(rb, 0, wx.ALL, gap)

        outer = wx.BoxSizer(wx.VERTICAL)
        outer.Add(inner, 1, wx.EXPAND | wx.ALL, dip(self, 5))
        self.SetSizer(outer)

    def _on_radio_selected(self, idx: int) -> None:
        self._selection = idx
        evt = wx.CommandEvent(wx.wxEVT_RADIOBOX, self.GetId())
        evt.SetEventObject(self)
        evt.SetInt(idx)
        if 0 <= idx < len(self._choices):
            evt.SetString(self._choices[idx])
        self.ProcessWindowEvent(evt)

    def GetSelection(self) -> int:
        return self._selection

    def SetSelection(self, n: int) -> None:
        if 0 <= n < len(self._radios):
            self._selection = n
            self._radios[n].SetValue(True)

    @property
    def Selection(self) -> int:
        return self.GetSelection()

    @Selection.setter
    def Selection(self, value: int) -> None:
        self.SetSelection(value)

    def GetStringSelection(self) -> str:
        if 0 <= self._selection < len(self._choices):
            return self._choices[self._selection]
        return ""

    @property
    def StringSelection(self) -> str:
        return self.GetStringSelection()

    def GetString(self, n: int) -> str:
        return self._choices[n]

    def GetCount(self) -> int:
        return len(self._choices)

    def Enable(self, enable: bool = True) -> bool:
        res = super().Enable(enable)
        for rb in self._radios:
            rb.Enable(enable)
        return res


# ---------------------------------------
# Function make_radio_box
# ---------------------------------------
def make_radio_box(
    parent: wx.Window,
    choices: list[str],
    style: int = wx.RA_VERTICAL,
) -> Union[ModernRadioBox, wx.RadioBox]:
    """Create a ``ModernRadioBox`` on Windows, or native ``wx.RadioBox`` elsewhere."""
    if use_modern_buttons():
        return ModernRadioBox(parent, choices=choices, style=style)
    return wx.RadioBox(parent, choices=choices, style=style)


# ---------------------------------------
# Function show_confirm_dialog
# ---------------------------------------
def show_confirm_dialog(
    parent: Optional[wx.Window],
    title: str,
    message: str,
    yes_label: Optional[str] = None,
    no_label: Optional[str] = None,
    icon_art: Union[str, bytes] = wx.ART_INFORMATION,
    geometry_key: Optional[str] = None,
) -> int:
    """Show a modern themed confirmation dialog on Windows, or native ``wx.MessageDialog`` elsewhere.

    Returns ``wx.ID_YES`` when the primary action is chosen, ``wx.ID_NO`` otherwise.
    """
    if yes_label is None:
        yes_label = _("OK")
    if no_label is None:
        no_label = _("Cancel")
    if not use_modern_buttons():
        dlg = wx.MessageDialog(parent, message, title, wx.YES_NO | wx.YES_DEFAULT | wx.ICON_INFORMATION)
        with contextlib.suppress(Exception):
            dlg.SetYesNoLabels(yes_label, no_label)
        try:
            return dlg.ShowModal()
        finally:
            dlg.Destroy()

    dlg = wx.Dialog(parent, title=title, style=wx.DEFAULT_DIALOG_STYLE)
    pad = dip(dlg, 16)
    root = wx.BoxSizer(wx.VERTICAL)

    body = wx.BoxSizer(wx.HORIZONTAL)
    icon_bundle = wx.ArtProvider.GetBitmapBundle(icon_art, wx.ART_MESSAGE_BOX, wx.Size(32, 32))
    if icon_bundle.IsOk():
        icon_bmp = wx.StaticBitmap(dlg, bitmap=icon_bundle)
        body.Add(icon_bmp, 0, wx.RIGHT | wx.ALIGN_TOP, dip(dlg, 14))

    msg_text = wx.StaticText(dlg, label=message)
    msg_text.Wrap(dip(dlg, 380))
    body.Add(msg_text, 1, wx.ALIGN_CENTER_VERTICAL)
    root.Add(body, 1, wx.EXPAND | wx.ALL, pad)

    root.Add(make_divider(dlg, wx.LI_HORIZONTAL), 0, wx.EXPAND)

    btn_row = wx.BoxSizer(wx.HORIZONTAL)
    btn_row.AddStretchSpacer()
    yes_btn = make_button(dlg, wx.ID_YES, yes_label, variant="primary")
    no_btn = make_button(dlg, wx.ID_NO, no_label)
    yes_best = yes_btn.GetBestSize()
    no_best = no_btn.GetBestSize()
    yes_btn.SetMinSize(wx.Size(max(dip(dlg, 108), yes_best.width), max(dip(dlg, 30), yes_best.height)))
    no_btn.SetMinSize(wx.Size(max(dip(dlg, 92), no_best.width), max(dip(dlg, 30), no_best.height)))
    yes_btn.Bind(wx.EVT_BUTTON, lambda _e: dlg.EndModal(wx.ID_YES))
    no_btn.Bind(wx.EVT_BUTTON, lambda _e: dlg.EndModal(wx.ID_NO))
    btn_row.Add(yes_btn, 0, wx.RIGHT, dip(dlg, 8))
    btn_row.Add(no_btn, 0)
    root.Add(btn_row, 0, wx.EXPAND | wx.ALL, dip(dlg, 12))

    dlg.Bind(wx.EVT_CHAR_HOOK, lambda e: dlg.EndModal(wx.ID_NO) if e.GetKeyCode() == wx.WXK_ESCAPE else (dlg.EndModal(wx.ID_YES) if e.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) else e.Skip()))
    dlg.SetSizerAndFit(root)
    if geometry_key:
        attach_window_geometry(
            dlg,
            geometry_key,
            remember_size=False,
            remember_pos=True,
        )
    else:
        dlg.CentreOnParent() if parent is not None else dlg.Centre()
        dlg.Bind(wx.EVT_SHOW, lambda e: (wx.CallAfter(hide_focus_cues, dlg) if e.IsShown() else None, e.Skip()))
    try:
        return dlg.ShowModal()
    finally:
        dlg.Destroy()


# ---------------------------------------
# Function enable_dpi_awareness
# ---------------------------------------
def enable_dpi_awareness():
    """Enable Per-Monitor DPI Awareness v2 on Windows before creating any wx.App.

    Safe no-op on macOS and Linux (handled natively by Cocoa/GTK3).
    """
    if sys.platform != "win32":
        return

    # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 == (DPI_AWARENESS_CONTEXT)-4
    with contextlib.suppress(Exception):
        user32 = ctypes.windll.user32
        user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        user32.SetProcessDpiAwarenessContext.restype = ctypes.c_bool
        if user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
            return

    # Fallback: Windows 8.1+ Per-Monitor v1 (2), then System-DPI (1)
    with contextlib.suppress(Exception):
        shcore = ctypes.windll.shcore
        if shcore.SetProcessDpiAwareness(2) == 0:
            return
    with contextlib.suppress(Exception):
        shcore = ctypes.windll.shcore
        if shcore.SetProcessDpiAwareness(1) == 0:
            return

    # Legacy Windows Vista/7 fallback
    with contextlib.suppress(Exception):
        ctypes.windll.user32.SetProcessDPIAware()


# ============================================================================
#                            DIP Conversion Helpers
# ============================================================================
# ---------------------------------------
# Function dip
# ---------------------------------------
def dip(window, value):
    """Convert an integer DIP dimension to window coordinates."""
    if value is None or value == wx.DefaultCoord:
        return value
    if window is not None and hasattr(window, "FromDIP"):
        return window.FromDIP(int(value))
    return int(value)


# ---------------------------------------
# Function dip_size
# ---------------------------------------
def dip_size(window, width, height):
    """Convert a (width, height) pair in DIPs to a wx.Size in window coords.

    Preserves ``-1`` (``wx.DefaultCoord``) on either axis.
    """
    w = wx.DefaultCoord if width is None else int(width)
    h = wx.DefaultCoord if height is None else int(height)
    if window is not None and hasattr(window, "FromDIP"):
        return window.FromDIP(wx.Size(w, h))
    return wx.Size(w, h)


# ---------------------------------------
# Function to_dip_size
# ---------------------------------------
def to_dip_size(window, size):
    """Convert a wx.Size or (w, h) in window coordinates to (w, h) DIPs."""
    if isinstance(size, wx.Size):
        s = size
    else:
        s = wx.Size(int(size[0]), int(size[1]))
    if window is not None and hasattr(window, "ToDIP"):
        d = window.ToDIP(s)
        return (int(d.width), int(d.height))
    return (int(s.width), int(s.height))


# ---------------------------------------
# Function get_scale_factor
# ---------------------------------------
def get_scale_factor(window=None):
    """Return effective DPI/backing scale factor for a window (at least 1.0)."""
    if window is not None:
        with contextlib.suppress(Exception):
            # On MSW GetDPIScaleFactor reflects 1.0/1.25/1.5/2.0;
            # on macOS Retina GetContentScaleFactor reflects 2.0.
            dpi_scale = float(window.GetDPIScaleFactor())
            content_scale = float(window.GetContentScaleFactor())
            return max(1.0, dpi_scale, content_scale)
    return 1.0


# ============================================================================
#                          Display & Geometry Helpers
# ============================================================================
# ---------------------------------------
# Function _display_index_for_window
# ---------------------------------------
def _display_index_for_window(window=None, pos=None):
    """Find the wx.Display index for a window, its parent, or a screen point."""
    idx = wx.NOT_FOUND
    if pos is not None:
        with contextlib.suppress(Exception):
            pt = pos if isinstance(pos, wx.Point) else wx.Point(int(pos[0]), int(pos[1]))
            idx = wx.Display.GetFromPoint(pt)
    if idx == wx.NOT_FOUND and window is not None:
        with contextlib.suppress(Exception):
            idx = wx.Display.GetFromWindow(window)
        if idx == wx.NOT_FOUND:
            parent = None
            with contextlib.suppress(Exception):
                parent = window.GetParent()
            if parent is not None:
                with contextlib.suppress(Exception):
                    idx = wx.Display.GetFromWindow(parent)
    if idx == wx.NOT_FOUND or idx < 0:
        idx = 0
    return idx


# ---------------------------------------
# Function get_display_client_area
# ---------------------------------------
def get_display_client_area(window=None, pos=None):
    """Return usable work area (excluding taskbar/dock/menubar) as wx.Rect."""
    with contextlib.suppress(Exception):
        count = wx.Display.GetCount()
        if count > 0:
            idx = _display_index_for_window(window, pos=pos)
            if idx >= count:
                idx = 0
            display = wx.Display(idx)
            rect = display.GetClientArea()
            if rect.width > 0 and rect.height > 0:
                return rect
            rect = display.GetGeometry()
            if rect.width > 0 and rect.height > 0:
                return rect
    with contextlib.suppress(Exception):
        rect = wx.GetClientDisplayRect()
        if rect.width > 0 and rect.height > 0:
            return rect
    w, h = wx.GetDisplaySize()
    return wx.Rect(0, 0, max(640, w), max(480, h))


# ---------------------------------------
# Function clamp_size_to_display
# ---------------------------------------
def clamp_size_to_display(window, desired_size, max_ratio=0.92, min_dip=None, pos=None):
    """Clamp a window-coordinate size to fit comfortably inside the active display."""
    area = get_display_client_area(window, pos=pos)
    max_w = max(200, int(area.width * max_ratio))
    max_h = max(150, int(area.height * max_ratio))

    if isinstance(desired_size, wx.Size):
        w, h = desired_size.width, desired_size.height
    else:
        w, h = int(desired_size[0]), int(desired_size[1])

    if min_dip is not None:
        min_px = dip_size(window, min_dip[0], min_dip[1])
        if min_px.width > 0:
            w = max(w, min(min_px.width, max_w))
        if min_px.height > 0:
            h = max(h, min(min_px.height, max_h))

    w = min(w, max_w)
    h = min(h, max_h)
    return wx.Size(max(100, w), max(100, h))


# ---------------------------------------
# Function ensure_window_on_screen
# ---------------------------------------
def ensure_window_on_screen(window, preferred_pos=None):
    """Move ``window`` if necessary so its title bar and body remain visible on-screen."""
    if window is None:
        return

    size = window.GetSize()
    pos = preferred_pos
    if pos is not None:
        px, py = (pos.x, pos.y) if isinstance(pos, wx.Point) else (int(pos[0]), int(pos[1]))
        # Guard against Windows minimized sentinel (-32000, -32000) or bogus coords
        if px <= -10000 or py <= -10000:
            pos = None
        else:
            pos = wx.Point(px, py)

    if pos is None:
        pos = window.GetPosition()

    # Check if the point belongs to any connected display; if not, fall back to parent/primary
    idx = wx.NOT_FOUND
    with contextlib.suppress(Exception):
        idx = wx.Display.GetFromPoint(pos)
    if idx == wx.NOT_FOUND:
        # Also test the center of the window in case top-left is slightly off-edge
        center_pt = wx.Point(pos.x + size.width // 2, pos.y + size.height // 2)
        with contextlib.suppress(Exception):
            idx = wx.Display.GetFromPoint(center_pt)

    area = get_display_client_area(window, pos=pos if idx != wx.NOT_FOUND else None)

    # First ensure size fits inside the target display client area
    new_w = min(size.width, area.width)
    new_h = min(size.height, area.height)
    if new_w != size.width or new_h != size.height:
        window.SetSize(wx.Size(new_w, new_h))
        size = wx.Size(new_w, new_h)

    if idx == wx.NOT_FOUND:
        # Center on the fallback display
        x = area.x + max(0, (area.width - size.width) // 2)
        y = area.y + max(0, (area.height - size.height) // 2)
    else:
        max_x = area.x + max(0, area.width - size.width)
        max_y = area.y + max(0, area.height - size.height)
        x = max(area.x, min(pos.x, max_x))
        y = max(area.y, min(pos.y, max_y))

    window.SetPosition(wx.Point(int(x), int(y)))


# ---------------------------------------
# Function fit_window_to_display
# ---------------------------------------
def fit_window_to_display(
    window,
    desired_dip=None,
    min_dip=None,
    max_ratio=0.92,
    center=True,
    allow_grow_from_sizer=False,
):
    """Size a frame or dialog using DIPs, clamp to the active display, and center safely.

    Parameters
    ----------
    window : wx.TopLevelWindow
        The frame or dialog to size.
    desired_dip : tuple[int, int] | None
        Preferred (width, height) in logical 96-DPI DIPs. If None, uses the
        sizer's fitting size.
    min_dip : tuple[int, int] | None
        Minimum (width, height) in DIPs. Clamped to at most 85% of the display
        client area so tiny screens are never forced off-screen.
    max_ratio : float
        Maximum fraction of the active display's client area to occupy.
    center : bool
        If True, center on parent (when visible) or active display, then ensure
        the window stays completely inside the display work area.
    allow_grow_from_sizer : bool
        If True and ``desired_dip`` is provided, take ``max(desired, sizer_best)``
        before clamping to ``max_ratio`` of the display.
    """
    area = get_display_client_area(window)
    max_min_w = max(200, int(area.width * 0.85))
    max_min_h = max(150, int(area.height * 0.85))

    min_px = None
    if min_dip is not None:
        raw_min = dip_size(window, min_dip[0], min_dip[1])
        mw = min(raw_min.width, max_min_w) if raw_min.width > 0 else -1
        mh = min(raw_min.height, max_min_h) if raw_min.height > 0 else -1
        min_px = wx.Size(mw, mh)
        window.SetMinSize(min_px)

    sizer = window.GetSizer()
    best_px = wx.Size(0, 0)
    if sizer is not None:
        with contextlib.suppress(Exception):
            best_px = sizer.ComputeFittingWindowSize(window)
    if best_px.width <= 0 or best_px.height <= 0:
        best_px = window.GetBestSize()

    if desired_dip is not None:
        target = dip_size(window, desired_dip[0], desired_dip[1])
        if target.width <= 0:
            target.width = best_px.width
        if target.height <= 0:
            target.height = best_px.height
        if allow_grow_from_sizer:
            target.width = max(target.width, best_px.width)
            target.height = max(target.height, best_px.height)
    else:
        target = wx.Size(best_px.width, best_px.height)

    clamped = clamp_size_to_display(window, target, max_ratio=max_ratio, min_dip=min_dip)

    # Ensure existing min size does not force the window larger than clamped display bounds
    cur_min = window.GetMinSize()
    if (cur_min.width > 0 and cur_min.width > clamped.width) or (
        cur_min.height > 0 and cur_min.height > clamped.height
    ):
        adj_w = min(cur_min.width, clamped.width) if cur_min.width > 0 else -1
        adj_h = min(cur_min.height, clamped.height) if cur_min.height > 0 else -1
        window.SetMinSize(wx.Size(adj_w, adj_h))

    window.SetSize(clamped)
    window.Layout()

    if center:
        parent = window.GetParent()
        if parent is not None and parent.IsShown():
            window.CentreOnParent(wx.BOTH)
        else:
            window.CentreOnScreen(wx.BOTH)
        ensure_window_on_screen(window)


# ---------------------------------------
# Function restore_window_geometry
# ---------------------------------------
def restore_window_geometry(
    window,
    saved_width,
    saved_height,
    default_dip,
    is_dip=True,
    min_dip=None,
    saved_pos=None,
    max_ratio=0.95,
):
    """Restore a persisted window size (and optional position) safely across monitors/DPIs."""
    # First position on the intended monitor (if valid) so FromDIP uses that monitor's DPI
    valid_pos = None
    if saved_pos is not None:
        px, py = saved_pos
        if px is not None and py is not None and px > -10000 and py > -10000:
            with contextlib.suppress(Exception):
                if wx.Display.GetFromPoint(wx.Point(int(px), int(py))) != wx.NOT_FOUND:
                    valid_pos = wx.Point(int(px), int(py))
                    window.SetPosition(valid_pos)

    area = get_display_client_area(window, pos=valid_pos)
    max_min_w = max(200, int(area.width * 0.85))
    max_min_h = max(150, int(area.height * 0.85))
    if min_dip is not None:
        raw_min = dip_size(window, min_dip[0], min_dip[1])
        window.SetMinSize(
            wx.Size(
                min(raw_min.width, max_min_w) if raw_min.width > 0 else -1,
                min(raw_min.height, max_min_h) if raw_min.height > 0 else -1,
            )
        )

    if saved_width and saved_height and saved_width > 0 and saved_height > 0:
        if is_dip:
            desired_px = dip_size(window, saved_width, saved_height)
        else:
            # Legacy config saved raw physical pixels: use directly once, clamped to display
            desired_px = wx.Size(int(saved_width), int(saved_height))
    else:
        desired_px = dip_size(window, default_dip[0], default_dip[1])

    clamped = clamp_size_to_display(
        window, desired_px, max_ratio=max_ratio, min_dip=min_dip, pos=valid_pos
    )
    window.SetSize(clamped)

    if valid_pos is not None:
        ensure_window_on_screen(window, preferred_pos=valid_pos)
    else:
        parent = window.GetParent()
        if parent is not None and parent.IsShown():
            window.CentreOnParent(wx.BOTH)
        else:
            window.CentreOnScreen(wx.BOTH)
        ensure_window_on_screen(window)


# ---------------------------------------
# Function save_window_size_dip
# ---------------------------------------
def save_window_size_dip(window):
    """Return current window size in DIPs as (width, height), or None if minimized/invalid."""
    if window is None:
        return None
    with contextlib.suppress(Exception):
        if hasattr(window, "IsIconized") and window.IsIconized():
            return None
        if hasattr(window, "IsMaximized") and window.IsMaximized():
            return None
    size = window.GetSize()
    if size.width <= 0 or size.height <= 0:
        return None
    return to_dip_size(window, size)


# ---------------------------------------
# Function _get_live_config
# ---------------------------------------
def _get_live_config(window=None):
    """Resolve the active Config object without introducing circular imports."""
    with contextlib.suppress(Exception):
        import runtime
        cfg = runtime.get_config()
        if cfg is not None:
            return cfg
    if window is not None:
        with contextlib.suppress(Exception):
            parent = window.GetParent()
            while parent is not None:
                cfg = getattr(parent, "config", None)
                if cfg is not None:
                    return cfg
                parent = parent.GetParent()
    return None


# ---------------------------------------
# Function _persist_config
# ---------------------------------------
def _persist_config(cfg):
    """Persist ``cfg`` to PixelFlasher.json if a config path is configured."""
    if cfg is None:
        return
    with contextlib.suppress(Exception):
        app = wx.GetApp()
        top = app.GetTopWindow() if isinstance(app, wx.PyApp) else None
        if top is not None and getattr(top, "_pf_restart_pending", False):
            return
    with contextlib.suppress(Exception):
        import runtime
        cfg_path = runtime.get_config_file_path()
        if cfg_path:
            cfg.save(cfg_path)


# ---------------------------------------
# Function capture_window_geometry
# ---------------------------------------
def capture_window_geometry(window):
    """Return ``{'w': dip_w, 'h': dip_h, 'x': pos_x, 'y': pos_y}`` or None if invalid/minimized."""
    if window is None:
        return None
    dip_wh = save_window_size_dip(window)
    if dip_wh is None:
        return None
    with contextlib.suppress(Exception):
        pos = window.GetPosition()
        if pos.x <= -10000 or pos.y <= -10000:
            return None
        return {
            "w": int(dip_wh[0]),
            "h": int(dip_wh[1]),
            "x": int(pos.x),
            "y": int(pos.y),
        }
    return None


# ---------------------------------------
# Function attach_window_geometry
# ---------------------------------------
def attach_window_geometry(
    window,
    key: str,
    default_dip=None,
    min_dip=None,
    max_ratio: float = 0.92,
    allow_grow_from_sizer: bool = False,
    remember_size: bool = True,
    remember_pos: bool = True,
    legacy_width=None,
    legacy_height=None,
    legacy_is_dip: bool = True,
    on_save=None,
):
    """Restore and automatically persist a window/dialog's size and position.

    - Restores saved DIP size and screen position from ``config.window_geometry[key]``
      (falling back to ``legacy_width``/``legacy_height`` if provided), clamped safely
      to the active monitor's work area.
    - Tracks live ``EVT_MOVE`` and ``EVT_SIZE`` while shown and flushes updates to
      ``config.window_geometry[key]`` and ``PixelFlasher.json`` on hide/close/destroy
      (covering ``EndModal``, ``Hide``, ``Close``, and ``Destroy``).
    """
    if window is None:
        return

    cfg = _get_live_config(window)
    geom_map = getattr(cfg, "window_geometry", None) if cfg is not None else None
    saved = geom_map.get(key) if isinstance(geom_map, dict) else None
    if not isinstance(saved, dict):
        saved = {}

    saved_w = saved.get("w") if remember_size else None
    saved_h = saved.get("h") if remember_size else None
    is_dip = True
    if remember_size and (not saved_w or not saved_h) and legacy_width and legacy_height:
        saved_w = legacy_width
        saved_h = legacy_height
        is_dip = legacy_is_dip

    saved_pos = None
    if remember_pos:
        sx, sy = saved.get("x"), saved.get("y")
        if sx is not None and sy is not None and sx > -10000 and sy > -10000:
            saved_pos = (int(sx), int(sy))

    if remember_size and saved_w and saved_h and saved_w > 0 and saved_h > 0:
        fallback_dip = default_dip if default_dip is not None else (saved_w, saved_h)
        restore_window_geometry(
            window,
            saved_w,
            saved_h,
            default_dip=fallback_dip,
            is_dip=is_dip,
            min_dip=min_dip,
            saved_pos=saved_pos,
            max_ratio=max_ratio,
        )
    else:
        valid_pos = None
        if saved_pos is not None:
            with contextlib.suppress(Exception):
                if wx.Display.GetFromPoint(wx.Point(saved_pos[0], saved_pos[1])) != wx.NOT_FOUND:
                    valid_pos = wx.Point(saved_pos[0], saved_pos[1])
                    window.SetPosition(valid_pos)
        fit_window_to_display(
            window,
            desired_dip=default_dip,
            min_dip=min_dip,
            max_ratio=max_ratio,
            center=(valid_pos is None),
            allow_grow_from_sizer=allow_grow_from_sizer,
        )
        if valid_pos is not None:
            ensure_window_on_screen(window, preferred_pos=valid_pos)

    if getattr(window, "_pf_geom_attached", False):
        return
    window._pf_geom_attached = True

    state = {
        "last": None,
        "persisted": dict(saved) if saved else None,
        "dirty": False,
    }

    def _record(force: bool = False):
        if not window:
            return
        if not force:
            with contextlib.suppress(Exception):
                if not window.IsShown():
                    return
        geom = capture_window_geometry(window)
        if geom is None:
            return
        entry = {}
        if remember_size:
            entry["w"] = geom["w"]
            entry["h"] = geom["h"]
        if remember_pos:
            entry["x"] = geom["x"]
            entry["y"] = geom["y"]
        if entry and entry != state["last"]:
            state["last"] = entry
            if entry != state["persisted"]:
                state["dirty"] = True

    def _flush():
        _record(force=False)
        if not state["dirty"] or not state["last"]:
            return
        live_cfg = _get_live_config(window)
        if live_cfg is None or isinstance(live_cfg, dict):
            return
        if not isinstance(getattr(live_cfg, "window_geometry", None), dict):
            live_cfg.window_geometry = {}
        live_cfg.window_geometry[key] = dict(state["last"])
        if callable(on_save):
            with contextlib.suppress(Exception):
                on_save(live_cfg, state["last"])
        _persist_config(live_cfg)
        state["persisted"] = dict(state["last"])
        state["dirty"] = False

    def _on_move_or_size(event):
        _record(force=False)
        event.Skip()

    _focus_cleared = {"done": False}

    def _on_activate(event):
        if event.GetActive() and not _focus_cleared["done"]:
            _focus_cleared["done"] = True
            wx.CallAfter(hide_focus_cues, window)
        event.Skip()

    def _on_show(event):
        if event.IsShown():
            _focus_cleared["done"] = False
            hide_focus_cues(window)
            wx.CallAfter(hide_focus_cues, window)
            _record(force=True)
        else:
            _flush()
        event.Skip()

    def _on_close(event):
        _flush()
        event.Skip()

    def _on_destroy(event):
        if event.GetEventObject() is window:
            _flush()
        event.Skip()

    def _on_init_dialog(event):
        wx.CallAfter(hide_focus_cues, window)
        event.Skip()

    window.Bind(wx.EVT_MOVE, _on_move_or_size)
    window.Bind(wx.EVT_SIZE, _on_move_or_size)
    window.Bind(wx.EVT_ACTIVATE, _on_activate)
    window.Bind(wx.EVT_SHOW, _on_show)
    if isinstance(window, wx.Dialog):
        window.Bind(wx.EVT_INIT_DIALOG, _on_init_dialog)
    window.Bind(wx.EVT_CLOSE, _on_close)
    window.Bind(wx.EVT_WINDOW_DESTROY, _on_destroy)


# ============================================================================
#                         Bitmap & BitmapBundle Helpers
# ============================================================================
# ---------------------------------------
# Function _to_wx_image
# ---------------------------------------
def _to_wx_image(source):
    """Extract a wx.Image from a PyEmbeddedImage, wx.Bitmap, or wx.Image."""
    if source is None:
        return None
    if isinstance(source, wx.Image):
        return source
    if isinstance(source, wx.Bitmap):
        return source.ConvertToImage() if source.IsOk() else None
    if hasattr(source, "GetImage"):
        return source.GetImage()
    if hasattr(source, "GetBitmap"):
        bmp = source.GetBitmap()
        return bmp.ConvertToImage() if bmp.IsOk() else None
    return None


# ---------------------------------------
# Function make_bitmap_bundle
# ---------------------------------------
def make_bitmap_bundle(source: Any, dip_size_spec: Any = None) -> wx.BitmapBundle:
    """Build a multi-DPI ``wx.BitmapBundle`` from an embedded image or bitmap.

    Parameters
    ----------
    source : PyEmbeddedImage | wx.Bitmap | wx.Image
        Source image (ideally highest available resolution, e.g., 64px or 48px).
    dip_size_spec : int | tuple[int, int] | None
        Target logical size at 100% (96 DPI):
        - ``int``: target DIP height; width is scaled proportionally (square
          images produce ``(dip_size_spec, dip_size_spec)``).
        - ``(w, h)``: explicit DIP width and height.
        - ``None``: keep the image's natural pixel dimensions as 1x DIP size.
    """
    if source is None:
        return wx.BitmapBundle()

    dark = theme.is_dark_mode()
    is_cacheable = hasattr(source, "GetImage") and not isinstance(source, (wx.Image, wx.Bitmap))
    cache_key = (id(source), dip_size_spec, dark) if is_cacheable else None
    if cache_key is not None:
        cached = _BUNDLE_CACHE.get(cache_key)
        if cached is not None:
            return cached

    img = _to_wx_image(source)
    if img is None or not img.IsOk():
        return wx.BitmapBundle()
    img = theme.adapt_image_for_theme(img, dark=dark)

    orig_w, orig_h = img.GetWidth(), img.GetHeight()
    if orig_w <= 0 or orig_h <= 0:
        return wx.BitmapBundle()

    if dip_size_spec is None:
        base_w, base_h = orig_w, orig_h
    elif isinstance(dip_size_spec, (tuple, list)):
        base_w, base_h = int(dip_size_spec[0]), int(dip_size_spec[1])
    else:
        base_h = int(dip_size_spec)
        base_w = max(1, int(round(orig_w * (base_h / float(orig_h)))))

    bitmaps = []
    seen_dims = set()
    for scale in _SCALE_STEPS:
        tw = max(1, int(round(base_w * scale)))
        th = max(1, int(round(base_h * scale)))
        if (tw, th) in seen_dims:
            continue
        seen_dims.add((tw, th))
        if tw == orig_w and th == orig_h:
            scaled_img = img
        else:
            scaled_img = img.Scale(tw, th, wx.IMAGE_QUALITY_HIGH)
        bitmaps.append(wx.Bitmap(scaled_img))

    bundle = wx.BitmapBundle.FromBitmaps(bitmaps)
    if cache_key is not None:
        _BUNDLE_CACHE[cache_key] = bundle
    return bundle


# ---------------------------------------
# Function scaled_bitmap
# ---------------------------------------
def scaled_bitmap(window, source, dip_size_spec=None):
    """Return a single ``wx.Bitmap`` sized for ``window``'s current DPI."""
    bundle = make_bitmap_bundle(source, dip_size_spec=dip_size_spec)
    if not bundle.IsOk():
        return wx.NullBitmap
    if window is not None:
        return bundle.GetBitmapFor(window)
    return bundle.GetBitmap(bundle.GetDefaultSize())


_THEMED_BITMAP_CACHE: dict[tuple[int, bool], wx.Bitmap] = {}


# ---------------------------------------
# Function themed_bitmap
# ---------------------------------------
def themed_bitmap(source: Any) -> wx.Bitmap:
    """Return a theme-adapted ``wx.Bitmap`` for menu items and icon widgets."""
    if source is None:
        return wx.NullBitmap
    dark = theme.is_dark_mode()
    is_cacheable = hasattr(source, "GetImage") and not isinstance(source, (wx.Image, wx.Bitmap))
    cache_key = (id(source), dark) if is_cacheable else None
    if cache_key is not None:
        cached = _THEMED_BITMAP_CACHE.get(cache_key)
        if cached is not None:
            return cached
    bmp: Optional[wx.Bitmap] = None
    get_bitmap = getattr(source, "GetBitmap", None)
    if not dark and callable(get_bitmap):
        raw_bmp = get_bitmap()
        if isinstance(raw_bmp, wx.Bitmap):
            bmp = raw_bmp
    if bmp is None:
        img = _to_wx_image(source)
        if img is None or not img.IsOk():
            return wx.NullBitmap
        img = theme.adapt_image_for_theme(img, dark=dark)
        bmp = wx.Bitmap(img)
    if cache_key is not None and bmp.IsOk():
        _THEMED_BITMAP_CACHE[cache_key] = bmp
    return bmp


# ---------------------------------------
# Function create_scaled_image_list
# ---------------------------------------
def create_scaled_image_list(window, sources, dip_icon_size=16):
    """Create a DPI-scaled ``wx.ImageList`` and return ``(image_list, indices)``.

    Compatible with ``wx.ListCtrl`` and ``ColumnSorterMixin`` across Windows,
    macOS, and Linux.
    """
    icon_px = max(12, dip(window, dip_icon_size))
    il = wx.ImageList(icon_px, icon_px)
    dark = theme.is_dark_mode()
    indices = []
    for src in sources:
        img = _to_wx_image(src)
        if img is None or not img.IsOk():
            indices.append(-1)
            continue
        img = theme.adapt_image_for_theme(img, dark=dark)
        if img.GetWidth() != icon_px or img.GetHeight() != icon_px:
            img = img.Scale(icon_px, icon_px, wx.IMAGE_QUALITY_HIGH)
        indices.append(il.Add(wx.Bitmap(img)))
    return il, indices


# ============================================================================
#                           Cross-Platform Font Helpers
# ============================================================================
# ---------------------------------------
# Function get_base_font
# ---------------------------------------
def get_base_font(window=None):
    """Return the platform's native GUI font."""
    font = wx.SystemSettings.GetFont(wx.SYS_DEFAULT_GUI_FONT)
    if not font.IsOk() and window is not None:
        font = window.GetFont()
    if not font.IsOk():
        font = wx.NORMAL_FONT
    return wx.Font(font)


# ---------------------------------------
# Function get_title_font
# ---------------------------------------
def get_title_font(window=None, scale=1.2, bold=True):
    """Return a scaled header/title font derived from the native GUI font."""
    font = get_base_font(window)
    if scale and scale != 1.0:
        font.Scale(scale)
    if bold:
        font.MakeBold()
    return font


# ---------------------------------------
# Function get_bold_font
# ---------------------------------------
def get_bold_font(window=None, scale=1.0):
    """Return a bold variant of the native GUI font."""
    return get_title_font(window, scale=scale, bold=True)


# ---------------------------------------
# Function get_mono_font
# ---------------------------------------
def get_mono_font(window=None, face_name=None, point_size=None, bold=False, italic=False):
    """Return a monospace font sized consistently with the platform's native GUI font."""
    base = get_base_font(window)
    size = int(point_size) if point_size else base.GetPointSize()
    weight = wx.FONTWEIGHT_BOLD if bold else wx.FONTWEIGHT_NORMAL
    style = wx.FONTSTYLE_ITALIC if italic else wx.FONTSTYLE_NORMAL
    if face_name:
        return wx.Font(size, wx.FONTFAMILY_TELETYPE, style, weight, False, face_name)
    return wx.Font(size, wx.FONTFAMILY_TELETYPE, style, weight)


# ---------------------------------------
# Function get_list_header_font
# ---------------------------------------
def get_list_header_font(window=None, bold=True):
    """Return a list-header font derived from the native GUI font."""
    font = get_base_font(window)
    if bold:
        font.MakeBold()
    return font

# ---------------------------------------
# Function _make_disabled_toolbar_bitmap
# ---------------------------------------
def _make_disabled_toolbar_bitmap(bmp: wx.Bitmap) -> wx.Bitmap:
    """Create a softly desaturated, translucent disabled icon for both light and dark themes.

    Standard ``wx.Bitmap.ConvertToDisabled()`` turns dark-mode icons into bright
    washed-out gray boxes. Softly desaturating and reducing alpha makes disabled
    tools recede cleanly against both light and dark toolbar surfaces.
    """
    if not bmp.IsOk():
        return bmp
    try:
        img = bmp.ConvertToImage()
        if not img.IsOk():
            return bmp.ConvertToDisabled()
        if not img.HasAlpha():
            img.InitAlpha()
        rgb = bytes(img.GetData())
        alpha = bytes(img.GetAlpha())
        out_rgb = bytearray(len(rgb))
        for i in range(0, len(rgb), 3):
            r = rgb[i]
            g = rgb[i + 1]
            b = rgb[i + 2]
            lum = (77 * r + 150 * g + 29 * b) >> 8
            # 65% grayscale + 35% original hue keeps icons recognizable while clearly muted
            out_rgb[i] = (65 * lum + 35 * r) // 100
            out_rgb[i + 1] = (65 * lum + 35 * g) // 100
            out_rgb[i + 2] = (65 * lum + 35 * b) // 100
        out_alpha = bytes((a * 38) // 100 for a in alpha)
        img.SetData(bytes(out_rgb))
        img.SetAlpha(out_alpha)
        disabled_bmp = wx.Bitmap(img)
        if disabled_bmp.IsOk():
            scale = bmp.GetScaleFactor()
            if scale and scale != 1.0:
                set_scale = getattr(disabled_bmp, "SetScaleFactor", None)
                if callable(set_scale):
                    with contextlib.suppress(Exception):
                        set_scale(scale)
            return disabled_bmp
    except Exception:
        pass
    return bmp.ConvertToDisabled()


# ---------------------------------------
# Function _resolve_toolbar_bitmap
# ---------------------------------------
def _resolve_toolbar_bitmap(
    win: wx.Window,
    source: Optional[Union[wx.Bitmap, wx.BitmapBundle]],
) -> Optional[wx.Bitmap]:
    """Resolve a ``wx.Bitmap`` or ``wx.BitmapBundle`` to a valid ``wx.Bitmap`` for ``win``."""
    if source is None:
        return None
    if isinstance(source, wx.BitmapBundle):
        if not source.IsOk():
            return None
        bmp = source.GetBitmapFor(win)
        return bmp if bmp.IsOk() else None
    if isinstance(source, wx.Bitmap):
        return source if source.IsOk() else None
    return None


# ---------------------------------------
# Function use_modern_buttons
# ---------------------------------------
def use_modern_buttons() -> bool:
    """Return True on Windows where custom-drawn Fluent buttons replace legacy Win32 dark borders."""
    return sys.platform == "win32"


# ---------------------------------------
# Function make_button
# ---------------------------------------
def make_button(
    parent: wx.Window,
    id: int = wx.ID_ANY,
    label: str = "",
    pos: wx.Point = wx.DefaultPosition,
    size: wx.Size = wx.DefaultSize,
    style: int = 0,
    *,
    bitmap: Optional[Union[wx.Bitmap, wx.BitmapBundle]] = None,
    variant: str = "default",
    center_content: bool = False,
) -> Union[ModernButton, wx.Button]:
    """Create a ``ModernButton`` on Windows, or a native ``wx.Button`` on macOS/Linux."""
    if use_modern_buttons():
        return ModernButton(
            parent,
            id=id,
            label=label,
            pos=pos,
            size=size,
            style=style,
            bitmap=bitmap,
            variant=variant,
            center_content=center_content,
        )
    btn = wx.Button(parent, id=id, label=label, pos=pos, size=size, style=style)
    if bitmap is not None:
        is_ok = bitmap.IsOk() if isinstance(bitmap, (wx.Bitmap, wx.BitmapBundle)) else False
        if is_ok:
            btn.SetBitmap(bitmap)
            btn.SetBitmapMargins(dip_size(btn, 4, 0))
    return btn


# ---------------------------------------
# Function make_icon_button
# ---------------------------------------
def make_icon_button(
    parent: wx.Window,
    id: int = wx.ID_ANY,
    bitmap: Optional[Union[wx.Bitmap, wx.BitmapBundle]] = None,
    pos: wx.Point = wx.DefaultPosition,
    size: wx.Size = wx.DefaultSize,
    style: int = wx.BU_AUTODRAW,
    *,
    ghost: bool = True,
) -> Union[ModernButton, wx.BitmapButton]:
    """Create a ``ModernButton`` icon control on Windows, or native ``wx.BitmapButton`` elsewhere.

    Pass ``ghost=False`` for toolbar/header icon actions that should show a subtle
    button surface at rest rather than blending invisibly until hovered.
    """
    if use_modern_buttons():
        return ModernButton(
            parent,
            id=id,
            label="",
            pos=pos,
            size=size,
            bitmap=bitmap,
            variant="ghost" if ghost else "default",
        )
    bmp_arg: Any = bitmap if bitmap is not None else wx.NullBitmap
    return wx.BitmapButton(parent, id=id, bitmap=bmp_arg, pos=pos, size=size, style=style)


# ---------------------------------------
# Function _is_control_enabled
# ---------------------------------------
def _is_control_enabled(win: wx.Window) -> bool:
    """Return whether ``win`` should paint as enabled.

    Checks ``IsThisEnabled()`` on ``win`` and non-top-level ancestor panels so
    explicitly disabling a control or panel renders disabled, while a child
    modal dialog temporarily disabling the top-level window does not paint
    buttons/fields gray (matching native Win32 controls).
    """
    cur: Optional[wx.Window] = win
    while cur is not None and not isinstance(cur, wx.TopLevelWindow):
        if not cur.IsThisEnabled():
            return False
        cur = cur.GetParent()
    return True


# ---------------------------------------
# Function _bitmap_logical_size
# ---------------------------------------
def _bitmap_logical_size(bmp: wx.Bitmap) -> tuple[int, int]:
    """Return ``(width, height)`` in DC drawing coordinates (physical pixels on MSW, points on Retina)."""
    if sys.platform == "win32":
        return bmp.GetWidth(), bmp.GetHeight()
    scale = bmp.GetScaleFactor()
    if scale and scale > 1.0:
        return max(1, round(bmp.GetWidth() / scale)), max(1, round(bmp.GetHeight() / scale))
    return bmp.GetWidth(), bmp.GetHeight()


# ---------------------------------------
# Function hide_focus_cues
# ---------------------------------------
def hide_focus_cues(window: Optional[wx.Window]) -> None:
    """Clear initial Win32 focus from checkboxes/radios when a dialog opens.

    Uses standard Win32 ``WM_UPDATEUISTATE`` (``UIS_SET | UISF_HIDEFOCUS``) and,
    when initial dialog activation focused a checkbox/radio, calls
    ``SetFocus(NULL)`` so no control opens with a focus rectangle while leaving
    the dialog active for mouse clicks, ``Tab``, and ``Esc``.
    """
    if sys.platform != "win32" or window is None:
        return
    with contextlib.suppress(Exception):
        if not window:
            return
        user32 = ctypes.windll.user32
        # WM_UPDATEUISTATE = 0x0128; MAKEWPARAM(UIS_SET=1, UISF_HIDEFOCUS=1) = 0x00010001
        stack: list[wx.Window] = [window]
        while stack:
            cur = stack.pop()
            hwnd = cur.GetHandle()
            if hwnd:
                user32.SendMessageW(ctypes.c_void_p(hwnd), 0x0128, 0x00010001, 0)
            children = cur.GetChildren()
            for idx in range(len(children)):
                stack.append(children[idx])
        focused = wx.Window.FindFocus()
        if (
            focused is not None
            and isinstance(focused, (wx.CheckBox, wx.RadioButton))
            and focused.GetTopLevelParent() is window
        ):
            user32.SetFocus(ctypes.c_void_p(0))
        window.Refresh()


# ---------------------------------------
# Function make_divider
# ---------------------------------------
def make_divider(parent: wx.Window, orient: int = wx.LI_HORIZONTAL) -> Union[ModernDivider, wx.StaticLine]:
    """Create a subtle ``ModernDivider`` on Windows, or native ``wx.StaticLine`` elsewhere."""
    if use_modern_buttons():
        return ModernDivider(parent, orient=orient)
    return wx.StaticLine(parent, id=wx.ID_ANY, style=orient)


# ---------------------------------------
# Function make_text_ctrl
# ---------------------------------------
def make_text_ctrl(
    parent: wx.Window,
    id: int = wx.ID_ANY,
    value: str = "",
    pos: wx.Point = wx.DefaultPosition,
    size: wx.Size = wx.DefaultSize,
    style: int = 0,
) -> Union[ModernTextCtrl, wx.TextCtrl]:
    """Create a ``ModernTextCtrl`` on Windows, or native ``wx.TextCtrl`` elsewhere."""
    if use_modern_buttons():
        return ModernTextCtrl(parent, id=id, value=value, pos=pos, size=size, style=style)
    return wx.TextCtrl(parent, id=id, value=value, pos=pos, size=size, style=style)


# ---------------------------------------
# Function make_search_ctrl
# ---------------------------------------
def make_search_ctrl(
    parent: wx.Window,
    id: int = wx.ID_ANY,
    value: str = "",
    pos: wx.Point = wx.DefaultPosition,
    size: wx.Size = wx.DefaultSize,
    style: int = 0,
) -> Union[ModernSearchCtrl, wx.SearchCtrl]:
    """Create a ``ModernSearchCtrl`` on Windows, or native ``wx.SearchCtrl`` elsewhere."""
    if use_modern_buttons():
        return ModernSearchCtrl(parent, id=id, value=value, pos=pos, size=size, style=style)
    return wx.SearchCtrl(parent, id=id, value=value, pos=pos, size=size, style=style)


