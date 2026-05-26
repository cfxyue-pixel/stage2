"""Theme constants and helpers for GUI rendering."""

from __future__ import annotations

from typing import Tuple

from models import TileType

WINDOW_BG = "#EAF3FB"
CARD_BG = "#FFFFFF"
CARD_BORDER = "#CFE0F2"
TEXT_MAIN = "#213A59"
TEXT_SUB = "#56769E"

COLOR_SUCCESS = "#31A266"
COLOR_WARNING = "#D7882A"
COLOR_ERROR = "#CC4F4F"

ACCENT_BLUE = "#5AA7E8"
ACCENT_DEEP_BLUE = "#2E6CB6"

TERRAIN_COLORS = {
    TileType.PLAINS: "#DCE9B3",
    TileType.FOREST: "#7BC57A",
    TileType.MOUNTAIN: "#A8B6C7",
    TileType.RIVER: "#9FDFFF",
    TileType.WASTELAND: "#C9B9A8",
}


def _hex_to_rgb(color: str) -> Tuple[int, int, int]:
    code = color.strip().lstrip("#")
    return int(code[0:2], 16), int(code[2:4], 16), int(code[4:6], 16)


def _rgb_to_hex(rgb: Tuple[int, int, int]) -> str:
    r, g, b = rgb
    return f"#{max(0, min(255, r)):02X}{max(0, min(255, g)):02X}{max(0, min(255, b)):02X}"


def blend(base: str, overlay: str, alpha: float) -> str:
    """Blend overlay onto base with alpha in [0, 1]."""
    alpha = max(0.0, min(1.0, alpha))
    b = _hex_to_rgb(base)
    o = _hex_to_rgb(overlay)
    out = (
        int((1.0 - alpha) * b[0] + alpha * o[0]),
        int((1.0 - alpha) * b[1] + alpha * o[1]),
        int((1.0 - alpha) * b[2] + alpha * o[2]),
    )
    return _rgb_to_hex(out)


def tile_background(tile_type: TileType, *, selected: bool, in_control: bool) -> str:
    base = TERRAIN_COLORS[tile_type]
    if in_control:
        base = blend(base, "#CBE7FF", 0.35)
    if selected:
        base = blend(base, "#B7D7FF", 0.42)
    return base


def tile_border(*, selected: bool, in_control: bool, has_city: bool) -> str:
    if selected:
        return "3px solid #2F74D0"
    if has_city:
        return "2px solid #1D4E8A"
    if in_control:
        return "2px dashed #4F83C2"
    return "1px solid #AFC4DA"

