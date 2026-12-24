"""Colour/font helpers shared by every screen."""

import customtkinter as ctk

from ..config import CHART_COLORS

FONTS = {}


def init_fonts():
    """Create the shared fonts. Call once after the main window exists."""
    FONTS.update({
        "body": ctk.CTkFont(size=13),
        "bold": ctk.CTkFont(size=13, weight="bold"),
        "small": ctk.CTkFont(size=11),
        "small_bold": ctk.CTkFont(size=11, weight="bold"),
        "h2": ctk.CTkFont(size=16, weight="bold"),
        "title": ctk.CTkFont(size=22, weight="bold"),
        "big": ctk.CTkFont(size=24, weight="bold"),
        "huge": ctk.CTkFont(size=30, weight="bold"),
    })


def F(name="body"):
    return FONTS[name]


def resolve(pair):
    """Turn a (light, dark) colour pair into the colour for the current mode."""
    if isinstance(pair, str):
        return pair
    return pair[1] if ctk.get_appearance_mode() == "Dark" else pair[0]


def category_color(name):
    """A stable colour for each category name."""
    return CHART_COLORS[sum(ord(c) for c in name) % len(CHART_COLORS)]
