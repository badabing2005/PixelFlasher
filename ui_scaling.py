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
from typing import Any, Optional, Union
import wx
import theme


_BUNDLE_CACHE: dict[Any, wx.BitmapBundle] = {}
_SCALE_STEPS = (1.0, 1.25, 1.5, 1.75, 2.0, 2.5)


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
#                           Class _ResponsiveToolItem
# ============================================================================
class _ResponsiveToolItem:
    """Lightweight handle returned by ``ResponsiveToolBar.GetToolByPos``."""

    def __init__(self, tool_id, button):
        self._id = tool_id
        self.button = button

    def GetId(self):
        return self._id


# ============================================================================
#                           Class ResponsiveToolBar
# ============================================================================
class ResponsiveToolBar(wx.Panel):
    """Cross-platform wrapping toolbar that never clips buttons or text on resize.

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
        self._bitmap_size = dip_size(self, 28, 28)
        self._tools = []            # list[_ResponsiveToolItem]
        self._tools_by_id = {}      # dict[int, wx.Button]
        self._realized = False

        self._h_pad = dip(self, 6)
        if self._is_vertical:
            self._container = VerticalScrolledPanel(self)
            self._wrap_sizer = wx.BoxSizer(wx.VERTICAL)
            self._container.SetSizer(self._wrap_sizer)
            outer = wx.BoxSizer(wx.VERTICAL)
            outer.Add(self._container, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, dip(self, 4))
            self.SetSizer(outer)
        else:
            self._container = self
            self._wrap_sizer = wx.WrapSizer(wx.HORIZONTAL, flags=wx.REMOVE_LEADING_SPACES)
            outer = wx.BoxSizer(wx.HORIZONTAL)
            outer.Add(self._wrap_sizer, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, self._h_pad)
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
        return wx.Size(0, 0)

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
        btn_label = label if self._show_text else ""
        btn = wx.Button(
            self._container,
            id=toolId,
            label=btn_label,
            style=wx.BORDER_NONE | wx.BU_EXACTFIT,
        )
        if self._show_text:
            tb_font = get_base_font(btn)
            tb_font.Scale(0.92)
            btn.SetFont(tb_font)

        if self._show_icons and bitmap is not None:
            is_valid = False
            if isinstance(bitmap, wx.BitmapBundle):
                is_valid = bitmap.IsOk()
            elif isinstance(bitmap, wx.Bitmap):
                is_valid = bitmap.IsOk()
            if is_valid:
                btn.SetBitmap(bitmap)
                if self._show_text:
                    btn.SetBitmapPosition(wx.TOP)
                btn.SetBitmapMargins(dip_size(btn, 2, 2))

        if self._show_icons and bmpDisabled is not None:
            is_dis_valid = False
            if isinstance(bmpDisabled, wx.BitmapBundle):
                is_dis_valid = bmpDisabled.IsOk()
            elif isinstance(bmpDisabled, wx.Bitmap):
                is_dis_valid = bmpDisabled.IsOk()
            if is_dis_valid:
                with contextlib.suppress(Exception):
                    btn.SetBitmapDisabled(bmpDisabled)

        if shortHelp:
            btn.SetToolTip(shortHelp)

        btn.Bind(wx.EVT_BUTTON, lambda evt, tid=toolId: self._emit_tool_event(wx.wxEVT_TOOL, tid))
        btn.Bind(wx.EVT_RIGHT_UP, lambda evt, tid=toolId: self._emit_tool_event(wx.wxEVT_TOOL_RCLICKED, tid))
        if longHelp:
            btn.Bind(wx.EVT_ENTER_WINDOW, lambda evt, msg=longHelp: self._set_status_help(evt, msg))
            btn.Bind(wx.EVT_LEAVE_WINDOW, lambda evt: self._set_status_help(evt, ""))

        border = max(1, self._tool_sep // 2)
        flag = wx.ALL | wx.EXPAND if self._is_vertical else wx.ALL | wx.ALIGN_CENTER_VERTICAL
        self._wrap_sizer.Add(btn, 0, flag, border)

        item = _ResponsiveToolItem(toolId, btn)
        self._tools.append(item)
        self._tools_by_id[toolId] = btn
        return item

    def AddSeparator(self):
        if self._is_vertical:
            line = wx.StaticLine(self._container, style=wx.LI_HORIZONTAL)
            self._wrap_sizer.Add(line, 0, wx.EXPAND | wx.TOP | wx.BOTTOM, dip(self, 3))
        else:
            line = wx.StaticLine(self._container, style=wx.LI_VERTICAL)
            line_h = max(dip(self, 20), self._bitmap_size.height)
            line.SetMinSize(wx.Size(dip(self, 2), line_h))
            self._wrap_sizer.Add(line, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT | wx.RIGHT, dip(self, 3))

    def AddStretchableSpace(self):
        # WrapSizer flows items tightly; add a small visual separator instead of pushing items off-screen.
        if not self._is_vertical:
            self.AddSeparator()

    def Realize(self):
        self._realized = True
        self.reflow_for_parent()
        return True

    def EnableTool(self, tool_id, enable):
        btn = self._tools_by_id.get(tool_id)
        if btn is not None:
            btn.Enable(bool(enable))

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
        self._wrap_sizer.SetDimension(self._h_pad, 0, avail_w, -1)
        needed_h = self._wrap_sizer.CalcMin().height
        if needed_h <= 0:
            needed_h = self._bitmap_size.height + dip(self, 12)
        if self.GetMinSize().height != needed_h:
            self.SetMinSize(wx.Size(-1, needed_h))
        self._wrap_sizer.SetDimension(self._h_pad, 0, avail_w, needed_h)

    def _emit_tool_event(self, event_type, tool_id):
        evt = wx.CommandEvent(event_type, tool_id)
        evt.SetEventObject(self)
        parent = self.GetParent()
        if parent is not None:
            wx.PostEvent(parent, evt)

    def _set_status_help(self, event, text):
        parent = self.GetParent()
        if parent is not None and hasattr(parent, "statusBar") and parent.statusBar:
            with contextlib.suppress(Exception):
                if text:
                    parent.statusBar.SetStatusText(text, 0)
                else:
                    parent.statusBar.SetStatusText("", 0)
        event.Skip()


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
        if live_cfg is None:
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

    def _on_show(event):
        if event.IsShown():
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

    window.Bind(wx.EVT_MOVE, _on_move_or_size)
    window.Bind(wx.EVT_SIZE, _on_move_or_size)
    window.Bind(wx.EVT_SHOW, _on_show)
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

