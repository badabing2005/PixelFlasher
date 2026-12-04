#!/usr/bin/env python
# -*- coding: utf-8 -*-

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

"""Centralized theme and dark-mode management for PixelFlasher.

Provides:
- Application-level appearance opt-in (wxPython 4.3+ / wxWidgets 3.3+ on Windows,
  plus native macOS/Linux support) with graceful fallback on older wxPython 4.2.x.
- A single ``is_dark_mode()`` source of truth replacing scattered ``darkdetect`` calls.
- Accessible light/dark semantic color palettes (console, list rows, warnings,
  placeholders, list headers).
- Theming helpers for non-native widgets (``wx.stc.StyledTextCtrl`` and
  ``wx.html.HtmlWindow``).
- Automatic dark-mode contrast adaptation for monochrome/dark-body PNG icons.
"""

import contextlib
import json
import os
import sys
from typing import Optional

import wx
import wx.stc as stc

try:
    import darkdetect
except Exception:  # pragma: no cover - optional fallback
    darkdetect = None


THEME_SYSTEM = "system"
THEME_LIGHT = "light"
THEME_DARK = "dark"
VALID_THEMES = (THEME_SYSTEM, THEME_LIGHT, THEME_DARK)

_active_theme_mode = THEME_SYSTEM
_theme_applied = False
_msw_dark_capable: Optional[bool] = None


# ============================================================================
#                         Theme Discovery & Application
# ============================================================================
# ---------------------------------------
# Function normalize_theme
# ---------------------------------------
def normalize_theme(mode: Optional[str]) -> str:
    """Normalize a theme setting value to one of ``VALID_THEMES``."""
    if isinstance(mode, str):
        val = mode.strip().lower()
        if val in VALID_THEMES:
            return val
    return THEME_SYSTEM


# ---------------------------------------
# Function read_saved_theme
# ---------------------------------------
def read_saved_theme(config_file_path: Optional[str]) -> str:
    """Read only the ``theme`` field from ``PixelFlasher.json`` before UI creation."""
    if not config_file_path or not os.path.exists(config_file_path):
        return THEME_SYSTEM
    try:
        with open(config_file_path, "r", encoding="ISO-8859-1", errors="replace") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return normalize_theme(data.get("theme"))
    except Exception:
        pass
    return THEME_SYSTEM


# ---------------------------------------
# Function supports_app_appearance
# ---------------------------------------
def supports_app_appearance() -> bool:
    """Return True if the active wxPython runtime supports explicit app dark mode.

    On macOS and Linux GTK3, OS dark mode is supported natively across wxPython 4.2+.
    On Windows (wxMSW), dark mode requires wxPython 4.3+ (wxWidgets 3.3+) exposing
    ``wx.App.SetAppearance`` or ``wx.App.MSWEnableDarkMode``.
    """
    global _msw_dark_capable
    if sys.platform != "win32":
        return True
    if _msw_dark_capable is None:
        _msw_dark_capable = bool(
            (hasattr(wx.App, "SetAppearance") and hasattr(wx.App, "Appearance"))
            or hasattr(wx.App, "MSWEnableDarkMode")
        )
    return _msw_dark_capable


# ---------------------------------------
# Function get_active_theme_mode
# ---------------------------------------
def get_active_theme_mode() -> str:
    """Return the configured theme mode (``'system'``, ``'light'``, or ``'dark'``)."""
    return _active_theme_mode


# ---------------------------------------
# Function apply_app_theme
# ---------------------------------------
def apply_app_theme(app: Optional[wx.App], mode: str = THEME_SYSTEM) -> bool:
    """Apply the requested theme mode to ``app`` before any top-level window is created.

    Returns True if native appearance was configured on the app, False otherwise.
    """
    global _active_theme_mode, _theme_applied
    mode = normalize_theme(mode)
    _active_theme_mode = mode
    _theme_applied = True

    if app is None:
        return False

    # Prefer wxWidgets 3.3+ cross-platform wx.App.SetAppearance API
    set_appearance = getattr(app, "SetAppearance", None)
    appearance_enum = getattr(wx.App, "Appearance", None)
    if callable(set_appearance) and appearance_enum is not None:
        appearance_map = {
            THEME_SYSTEM: getattr(appearance_enum, "System", None),
            THEME_LIGHT: getattr(appearance_enum, "Light", None),
            THEME_DARK: getattr(appearance_enum, "Dark", None),
        }
        target_appearance = appearance_map.get(mode)
        if target_appearance is not None:
            try:
                set_appearance(target_appearance)
                return True
            except Exception:
                pass

    # Fallback for wxMSW builds exposing MSWEnableDarkMode without SetAppearance
    msw_enable_dark = getattr(app, "MSWEnableDarkMode", None)
    if sys.platform == "win32" and callable(msw_enable_dark):
        flag_map = {
            THEME_SYSTEM: getattr(wx.App, "DarkMode_Auto", 0),
            THEME_LIGHT: getattr(wx.App, "DarkMode_Never", 0),
            THEME_DARK: getattr(wx.App, "DarkMode_Always", 1),
        }
        try:
            msw_enable_dark(flag_map[mode])
            return True
        except Exception:
            pass

    return False


# ---------------------------------------
# Function is_dark_mode
# ---------------------------------------
def is_dark_mode() -> bool:
    """Single source of truth for whether PixelFlasher is currently rendering dark."""
    # On Windows with legacy wxPython 4.2.x, never report dark mode so we never mix
    # dark custom widgets with light Win32 native controls.
    if sys.platform == "win32" and not supports_app_appearance():
        return False

    # Prefer wx's own live appearance query when wx.App is initialized
    try:
        if wx.GetApp() is not None:
            appearance = wx.SystemSettings.GetAppearance()
            if appearance is not None:
                return bool(appearance.IsDark())
    except Exception:
        pass

    # Fallback when queried without a running wx.App (e.g. headless unit tests)
    if _active_theme_mode == THEME_DARK:
        return True
    if _active_theme_mode == THEME_LIGHT:
        return False
    if darkdetect is not None:
        with contextlib.suppress(Exception):
            return bool(darkdetect.isDark())
    return False


# ============================================================================
#                         Semantic Color Palette
# ============================================================================
# ---------------------------------------
# Function colour_to_hex
# ---------------------------------------
def colour_to_hex(colour: wx.Colour) -> str:
    """Convert a ``wx.Colour`` to a ``#RRGGBB`` hex string."""
    return f"#{colour.Red():02X}{colour.Green():02X}{colour.Blue():02X}"


# ---------------------------------------
# Function _luminance
# ---------------------------------------
def _luminance(col: wx.Colour) -> float:
    return 0.299 * col.Red() + 0.587 * col.Green() + 0.114 * col.Blue()


# ---------------------------------------
# Function get_window_bg
# ---------------------------------------
def get_window_bg() -> wx.Colour:
    """Primary content background color (text inputs, editors, lists)."""
    dark = is_dark_mode()
    try:
        if wx.GetApp() is not None:
            col = wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOW)
            if col.IsOk() and ((_luminance(col) < 128) == dark):
                return col
    except Exception:
        pass
    return wx.Colour(25, 25, 25) if dark else wx.Colour(255, 255, 255)


# ---------------------------------------
# Function get_panel_bg
# ---------------------------------------
def get_panel_bg() -> wx.Colour:
    """Panel / dialog surface background color."""
    dark = is_dark_mode()
    try:
        if wx.GetApp() is not None:
            col = wx.SystemSettings.GetColour(wx.SYS_COLOUR_BTNFACE)
            if col.IsOk() and ((_luminance(col) < 128) == dark):
                return col
    except Exception:
        pass
    return wx.Colour(45, 45, 45) if dark else wx.Colour(240, 240, 240)


# ---------------------------------------
# Function get_text_colour
# ---------------------------------------
def get_text_colour() -> wx.Colour:
    """Standard foreground text color."""
    dark = is_dark_mode()
    try:
        if wx.GetApp() is not None:
            col = wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOWTEXT)
            if col.IsOk() and ((_luminance(col) >= 128) == dark):
                return col
    except Exception:
        pass
    return wx.Colour(240, 240, 240) if dark else wx.Colour(0, 0, 0)


# ---------------------------------------
# Function get_muted_colour
# ---------------------------------------
def get_muted_colour() -> wx.Colour:
    """Muted / placeholder / disabled-item text color."""
    return wx.Colour(160, 160, 160) if is_dark_mode() else wx.Colour(115, 115, 115)


# ---------------------------------------
# Function get_accent_colour
# ---------------------------------------
def get_accent_colour() -> wx.Colour:
    """Accent text color (selected rows, user packages, highlights)."""
    return wx.Colour(108, 180, 255) if is_dark_mode() else wx.BLUE


# ---------------------------------------
# Function get_error_colour
# ---------------------------------------
def get_error_colour() -> wx.Colour:
    """Error / warning text color with comfortable contrast on both themes."""
    return wx.Colour(255, 110, 110) if is_dark_mode() else wx.RED


# ---------------------------------------
# Function get_success_colour
# ---------------------------------------
def get_success_colour() -> wx.Colour:
    """Success text color with comfortable contrast on both themes."""
    return wx.Colour(102, 217, 122) if is_dark_mode() else wx.Colour(0, 110, 0)


# ---------------------------------------
# Function get_console_colours
# ---------------------------------------
def get_console_colours() -> tuple[wx.Colour, wx.Colour]:
    """Return ``(background, foreground)`` colours for the main console ``wx.TextCtrl``."""
    if is_dark_mode():
        return get_window_bg(), wx.Colour(156, 220, 254)
    return wx.WHITE, wx.BLUE


# ============================================================================
#                         Widget Theming Helpers
# ============================================================================
# ---------------------------------------
# Function apply_console_style
# ---------------------------------------
def apply_console_style(text_ctrl: wx.TextCtrl) -> None:
    """Apply light/dark colours to the main console ``wx.TextCtrl``."""
    if text_ctrl is None:
        return
    bg, fg = get_console_colours()
    text_ctrl.SetBackgroundColour(bg)
    text_ctrl.SetForegroundColour(fg)
    text_ctrl.SetDefaultStyle(wx.TextAttr(fg, bg))


# ---------------------------------------
# Function apply_list_header_style
# ---------------------------------------
def apply_list_header_style(
    list_ctrl: wx.ListCtrl,
    font: wx.Font,
    accent_text: bool = False,
) -> None:
    """Style a ``wx.ListCtrl`` header cleanly for both light and dark modes."""
    if list_ctrl is None:
        return
    if is_dark_mode():
        text_col = wx.Colour(126, 192, 255) if accent_text else wx.Colour(235, 235, 235)
        bg_col = wx.Colour(45, 45, 45)
        list_ctrl.SetHeaderAttr(wx.ItemAttr(text_col, bg_col, font))
    else:
        text_col = wx.Colour("BLUE") if accent_text else wx.Colour("BLACK")
        bg_col = wx.Colour("DARK GREY")
        list_ctrl.SetHeaderAttr(wx.ItemAttr(text_col, bg_col, font))


# ---------------------------------------
# Function get_html_colours
# ---------------------------------------
def get_html_colours(surface: str = "window") -> tuple[str, str, str]:
    """Return ``(bg_hex, fg_hex, link_hex)`` for ``wx.html.HtmlWindow`` content."""
    if is_dark_mode():
        bg = get_panel_bg() if surface == "panel" else get_window_bg()
        return colour_to_hex(bg), "#E8E8E8", "#6CB4FF"
    if surface == "panel":
        return "#DCDCDC", "#000000", "#004CE5"
    return "#FFFFFF", "#000000", "#004CE5"


# ---------------------------------------
# Function wrap_html
# ---------------------------------------
def wrap_html(
    body_html: str,
    surface: str = "window",
    extra_body_style: str = "",
) -> str:
    """Wrap an HTML fragment in a themed document compatible with ``wx.html.HtmlWindow``.

    Uses both legacy HTML ``<body>`` attributes (``bgcolor``, ``text``, ``link``,
    ``vlink``) and inline CSS so ``wx.html.HtmlWindow`` renders identically across
    Windows, macOS, and Linux.
    """
    bg_hex, fg_hex, link_hex = get_html_colours(surface=surface)
    style = f"background-color:{bg_hex}; color:{fg_hex};"
    if extra_body_style:
        style = f"{style} {extra_body_style}"
    return (
        "<!DOCTYPE html>\n"
        "<html>\n"
        f'<body bgcolor="{bg_hex}" text="{fg_hex}" link="{link_hex}" vlink="{link_hex}" style="{style}">\n'
        f"{body_html or ''}\n"
        "</body>\n"
        "</html>\n"
    )


# ---------------------------------------
# Function set_themed_html
# ---------------------------------------
def set_themed_html(
    html_win,
    body_html: str = "",
    surface: str = "window",
    extra_body_style: str = "",
) -> None:
    """Set themed HTML content and matching background colour on a ``wx.html.HtmlWindow``."""
    if html_win is None:
        return
    bg_hex, _, _ = get_html_colours(surface=surface)
    with contextlib.suppress(Exception):
        html_win.SetBackgroundColour(wx.Colour(bg_hex))
    html_win.SetPage(wrap_html(body_html, surface=surface, extra_body_style=extra_body_style))


# ---------------------------------------
# Function apply_stc_theme
# ---------------------------------------
def apply_stc_theme(
    stc_ctrl: stc.StyledTextCtrl,
    lexer_type: Optional[str] = "json",
    font: Optional[wx.Font] = None,
    bold_font: Optional[wx.Font] = None,
    italic_font: Optional[wx.Font] = None,
) -> None:
    """Apply complete light or dark Scintilla styling to a ``wx.stc.StyledTextCtrl``.

    Supported ``lexer_type`` values: ``'json'``, ``'prop'``, ``'batch'``, ``'bash'``,
    ``'plain'`` (or ``None`` to skip lexer changes while still theming the base surface).
    """
    if stc_ctrl is None:
        return

    dark = is_dark_mode()
    if dark:
        bg_hex = colour_to_hex(get_window_bg())
        fg_hex = "#E6E6E6"
        margin_bg = "#252526"
        margin_fg = "#858585"
        caret_col = wx.Colour(240, 240, 240)
        sel_bg = wx.Colour(38, 79, 120)
    else:
        bg_hex = "#FFFFFF"
        fg_hex = "#000000"
        margin_bg = "#F0F0F0"
        margin_fg = "#606060"
        caret_col = wx.BLACK
        sel_bg = wx.Colour(173, 214, 255)

    # Base default style (propagated to all styles by StyleClearAll)
    stc_ctrl.StyleSetBackground(stc.STC_STYLE_DEFAULT, wx.Colour(bg_hex))
    stc_ctrl.StyleSetForeground(stc.STC_STYLE_DEFAULT, wx.Colour(fg_hex))
    if font is not None:
        stc_ctrl.StyleSetFont(stc.STC_STYLE_DEFAULT, font)
    stc_ctrl.StyleClearAll()

    # Gutter / line-number margin, caret, and selection
    stc_ctrl.StyleSetBackground(stc.STC_STYLE_LINENUMBER, wx.Colour(margin_bg))
    stc_ctrl.StyleSetForeground(stc.STC_STYLE_LINENUMBER, wx.Colour(margin_fg))
    if font is not None:
        stc_ctrl.StyleSetFont(stc.STC_STYLE_LINENUMBER, font)
    stc_ctrl.SetCaretForeground(caret_col)
    stc_ctrl.SetSelBackground(True, sel_bg)
    if dark:
        stc_ctrl.SetSelForeground(True, wx.Colour(255, 255, 255))
    else:
        stc_ctrl.SetSelForeground(False, wx.NullColour)
    with contextlib.suppress(Exception):
        stc_ctrl.SetBackgroundColour(wx.Colour(bg_hex))

    def _style(style_id: int, fore: str, style_font: Optional[wx.Font] = None, bold: bool = False) -> None:
        spec = f"fore:{fore},back:{bg_hex}"
        if bold:
            spec += ",bold"
        stc_ctrl.StyleSetSpec(style_id, spec)
        if style_font is not None:
            stc_ctrl.StyleSetFont(style_id, style_font)

    if lexer_type == "prop":
        stc_ctrl.SetLexer(stc.STC_LEX_PROPERTIES)
        if dark:
            _style(stc.STC_PROPS_DEFAULT, "#CE9178", font)
            _style(stc.STC_PROPS_COMMENT, "#6A9955", italic_font)
            _style(stc.STC_PROPS_SECTION, "#569CD6", bold_font, bold=True)
            _style(stc.STC_PROPS_ASSIGNMENT, "#D4D4D4", bold_font, bold=True)
            _style(stc.STC_PROPS_DEFVAL, "#CE9178", font)
            _style(stc.STC_PROPS_KEY, "#9CDCFE", font)
        else:
            _style(stc.STC_PROPS_DEFAULT, "#7F007F", font)
            _style(stc.STC_PROPS_COMMENT, "#808080", italic_font)
            _style(stc.STC_PROPS_SECTION, "#0000FF", bold_font, bold=True)
            _style(stc.STC_PROPS_ASSIGNMENT, "#FF0000", bold_font, bold=True)
            _style(stc.STC_PROPS_DEFVAL, "#7F007F", font)
            _style(stc.STC_PROPS_KEY, "#007F00", font)

    elif lexer_type == "json":
        stc_ctrl.SetLexer(stc.STC_LEX_JSON)
        if dark:
            _style(stc.STC_JSON_DEFAULT, "#D4D4D4", font)
            _style(stc.STC_JSON_NUMBER, "#B5CEA8", font)
            _style(stc.STC_JSON_STRING, "#CE9178", font)
            _style(stc.STC_JSON_PROPERTYNAME, "#9CDCFE", font)
            _style(stc.STC_JSON_ESCAPESEQUENCE, "#D7BA7D", font)
            _style(stc.STC_JSON_KEYWORD, "#569CD6", bold_font, bold=True)
            _style(stc.STC_JSON_OPERATOR, "#D4D4D4", font)
            if hasattr(stc, "STC_JSON_LINECOMMENT"):
                _style(stc.STC_JSON_LINECOMMENT, "#6A9955", italic_font)
            if hasattr(stc, "STC_JSON_BLOCKCOMMENT"):
                _style(stc.STC_JSON_BLOCKCOMMENT, "#6A9955", italic_font)
        else:
            _style(stc.STC_JSON_DEFAULT, "#000000", font)
            _style(stc.STC_JSON_NUMBER, "#007F7F", font)
            _style(stc.STC_JSON_STRING, "#7F007F", font)
            _style(stc.STC_JSON_PROPERTYNAME, "#007F00", font)
            _style(stc.STC_JSON_ESCAPESEQUENCE, "#7F7F00", font)
            _style(stc.STC_JSON_KEYWORD, "#00007F", bold_font, bold=True)
            _style(stc.STC_JSON_OPERATOR, "#7F0000", font)
            if hasattr(stc, "STC_JSON_LINECOMMENT"):
                _style(stc.STC_JSON_LINECOMMENT, "#808080", italic_font)
            if hasattr(stc, "STC_JSON_BLOCKCOMMENT"):
                _style(stc.STC_JSON_BLOCKCOMMENT, "#808080", italic_font)

    elif lexer_type == "batch":
        stc_ctrl.SetLexer(stc.STC_LEX_BATCH)
        stc_ctrl.SetKeyWords(0, " ".join(["if else goto echo set", "cd dir rd md del", "call start exit rem"]))
        if dark:
            _style(stc.STC_BAT_DEFAULT, "#D4D4D4", font)
            _style(stc.STC_BAT_COMMENT, "#6A9955", italic_font)
            _style(stc.STC_BAT_WORD, "#569CD6", bold_font, bold=True)
            _style(stc.STC_BAT_COMMAND, "#4EC9B0", font)
            _style(stc.STC_BAT_LABEL, "#DCDCAA", font)
            _style(stc.STC_BAT_HIDE, "#858585", font)
            _style(stc.STC_BAT_IDENTIFIER, "#CE9178", font)
            _style(stc.STC_BAT_OPERATOR, "#C586C0", font)
        else:
            _style(stc.STC_BAT_DEFAULT, "#000000", font)
            _style(stc.STC_BAT_COMMENT, "#008000", italic_font)
            _style(stc.STC_BAT_WORD, "#0000FF", bold_font, bold=True)
            _style(stc.STC_BAT_COMMAND, "#0080C0", font)
            _style(stc.STC_BAT_LABEL, "#0080C0", font)
            _style(stc.STC_BAT_HIDE, "#808080", font)
            _style(stc.STC_BAT_IDENTIFIER, "#FF8000", font)
            _style(stc.STC_BAT_OPERATOR, "#FF00FF", font)

    elif lexer_type == "bash":
        stc_ctrl.SetLexer(stc.STC_LEX_BASH)
        stc_ctrl.SetKeyWords(0, " ".join(["if else elif fi echo set", "cd dir rd md rm", "exit"]))
        if dark:
            _style(stc.STC_SH_DEFAULT, "#D4D4D4", font)
            _style(stc.STC_SH_COMMENTLINE, "#6A9955", italic_font)
            _style(stc.STC_SH_WORD, "#569CD6", bold_font, bold=True)
            _style(stc.STC_SH_OPERATOR, "#4EC9B0", font)
            _style(stc.STC_SH_STRING, "#CE9178", font)
            _style(stc.STC_SH_IDENTIFIER, "#9CDCFE", font)
        else:
            _style(stc.STC_SH_DEFAULT, "#000000", font)
            _style(stc.STC_SH_COMMENTLINE, "#008000", italic_font)
            _style(stc.STC_SH_WORD, "#0000FF", bold_font, bold=True)
            _style(stc.STC_SH_OPERATOR, "#0080C0", font)
            _style(stc.STC_SH_STRING, "#CD925D", font)
            _style(stc.STC_SH_IDENTIFIER, "#FF8000", font)

    elif lexer_type == "plain":
        stc_ctrl.SetLexer(stc.STC_LEX_NULL)

    stc_ctrl.Colourise(0, -1)
    stc_ctrl.Refresh()


# ============================================================================
#                         Dark-Mode Icon Contrast Adaptation
# ============================================================================
# ---------------------------------------
# Function adapt_image_for_theme
# ---------------------------------------
def adapt_image_for_theme(img: wx.Image, dark: Optional[bool] = None) -> wx.Image:
    """Adapt predominantly dark monochrome / black-body icons for dark backgrounds.

    In light mode, returns ``img`` unchanged.
    In dark mode, inspects visible pixels (alpha >= 32). If a significant fraction
    of pixels are dark neutral/achromatic (e.g., black line icons like ``settings``,
    ``shell``, ``reboot``, ``save``, ``json``, ``xml``, ``reboot-bootloader``),
    lifts those dark neutral pixels to crisp light gray while keeping colored
    accents and alpha transparency untouched.
    """
    if img is None or not img.IsOk():
        return img
    if dark is None:
        dark = is_dark_mode()
    if not dark:
        return img

    w, h = img.GetWidth(), img.GetHeight()
    # Skip large illustrations/splash screens
    if w <= 0 or h <= 0 or max(w, h) > 96:
        return img

    rgb = bytearray(img.GetData())
    has_alpha = img.HasAlpha()
    alpha = bytes(img.GetAlpha()) if has_alpha else None
    n_pixels = w * h

    visible_count = 0
    dark_neutral_count = 0
    lum_sum = 0.0

    for i in range(n_pixels):
        if alpha is not None and alpha[i] < 32:
            continue
        p = i * 3
        r, g, b = rgb[p], rgb[p + 1], rgb[p + 2]
        visible_count += 1
        lum = 0.299 * r + 0.587 * g + 0.114 * b
        lum_sum += lum
        mx = r if r >= g and r >= b else (g if g >= b else b)
        mn = r if r <= g and r <= b else (g if g <= b else b)
        sat = (mx - mn) / mx if mx > 0 else 0.0
        if lum < 90.0 and sat < 0.25:
            dark_neutral_count += 1

    if visible_count == 0:
        return img

    avg_lum = lum_sum / visible_count
    dark_neutral_ratio = dark_neutral_count / visible_count

    # Case 1: predominantly dark neutral/monochrome icons (settings, shell, reboot,
    # save, json, xml, arrows, etc.) -> invert dark neutral strokes to crisp light gray.
    if dark_neutral_ratio >= 0.45 and avg_lum < 95.0:
        for i in range(n_pixels):
            if alpha is not None and alpha[i] < 16:
                continue
            p = i * 3
            r, g, b = rgb[p], rgb[p + 1], rgb[p + 2]
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            mx = r if r >= g and r >= b else (g if g >= b else b)
            mn = r if r <= g and r <= b else (g if g <= b else b)
            sat = (mx - mn) / mx if mx > 0 else 0.0
            if lum < 105.0 and sat < 0.28:
                lifted = int(round(232 - lum * 0.7))
                lifted = max(145, min(235, lifted))
                rgb[p] = lifted
                rgb[p + 1] = lifted
                rgb[p + 2] = lifted
        adapted = img.Copy()
        adapted.SetData(bytes(rgb))
        if alpha is not None:
            adapted.SetAlpha(alpha)
        return adapted

    # Case 2: very dark saturated/colored icons (e.g., navy reboot-bootloader,
    # dark purple reboot-fastbootd, deep blue open-url, dark green apatch) ->
    # lift luminance toward white while preserving hue.
    if avg_lum < 58.0:
        boost = min(0.55, max(0.32, (95.0 - avg_lum) / 140.0))
        for i in range(n_pixels):
            if alpha is not None and alpha[i] < 16:
                continue
            p = i * 3
            r, g, b = rgb[p], rgb[p + 1], rgb[p + 2]
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            if lum < 130.0:
                rgb[p] = min(255, int(round(r + (255 - r) * boost)))
                rgb[p + 1] = min(255, int(round(g + (255 - g) * boost)))
                rgb[p + 2] = min(255, int(round(b + (255 - b) * boost)))
        adapted = img.Copy()
        adapted.SetData(bytes(rgb))
        if alpha is not None:
            adapted.SetAlpha(alpha)
        return adapted

    return img
