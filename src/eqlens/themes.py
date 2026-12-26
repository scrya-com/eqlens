"""Color themes for eqlens cards, inline HTML fragments, and interactive benches.

A theme controls the ground, card surface, text ink, dim/mark roles, popover colors,
canvas plot accents, and an 8-slot symbol palette. Leaving ``theme=None`` keeps the
exact original dark defaults byte-for-byte.
"""

from __future__ import annotations

import colorsys
from dataclasses import dataclass

from eqlens.engine import FormulaError


@dataclass(frozen=True)
class Theme:
    name: str
    label: str
    mode: str  # "dark" or "light"
    bg: str
    card: str
    fg: str
    dim: str
    mark: str
    line: str
    pop_bg: str
    pop_line: str
    link: str
    ghost: str
    applied: str
    # 8 hue slots: orange, blue, green, purple, pink, yellow, cyan, red
    palette: tuple[str, ...]

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "label": self.label,
            "mode": self.mode,
            "bg": self.bg,
            "card": self.card,
            "fg": self.fg,
            "dim": self.dim,
            "mark": self.mark,
            "line": self.line,
            "pop_bg": self.pop_bg,
            "pop_line": self.pop_line,
            "link": self.link,
            "ghost": self.ghost,
            "applied": self.applied,
            "palette": list(self.palette),
        }


THEMES: dict[str, Theme] = {
    "dark": Theme(
        name="dark",
        label="Dark",
        mode="dark",
        bg="#0b0d12",
        card="#12141a",
        fg="#f2f2f7",
        dim="#8b949e",
        mark="#c9d1d9",
        line="#262a33",
        pop_bg="#1c1f27",
        pop_line="#343a46",
        link="#79c0ff",
        ghost="#4a5160",
        applied="#c9d1d9",
        palette=("#ffa657", "#79c0ff", "#7ee787", "#d2a8ff", "#f778ba", "#f2cc60", "#56d4dd", "#ff7b72"),
    ),
    "grok": Theme(
        name="grok",
        label="Grok",
        mode="dark",
        bg="#000000",
        card="#060606",
        fg="#ececee",
        dim="#9a9aa2",
        mark="#c8c8d0",
        line="#2e2e31",
        pop_bg="#0c0c0e",
        pop_line="#2e2e31",
        link="#5eb0ff",
        ghost="#525258",
        applied="#d4d4dc",
        palette=("#ff9f43", "#5eb0ff", "#3ecf8e", "#c792ea", "#ff6ba8", "#ffd166", "#4fd1c5", "#ff6b70"),
    ),
    "light": Theme(
        name="light",
        label="Light",
        mode="light",
        bg="#ffffff",
        card="#f8f9fa",
        fg="#11181c",
        dim="#5f686e",
        mark="#2c353b",
        line="#e6e8eb",
        pop_bg="#ffffff",
        pop_line="#d8dde2",
        link="#0a5cb8",
        ghost="#b0b8c1",
        applied="#374151",
        palette=("#c2410c", "#0369a1", "#15803d", "#7e22ce", "#be185d", "#a16207", "#0e7490", "#b91c1c"),
    ),
    "paper": Theme(
        name="paper",
        label="Paper",
        mode="light",
        bg="#f9f8f7",
        card="#ffffff",
        fg="#11181c",
        dim="#5f686e",
        mark="#2c353b",
        line="#e3e1de",
        pop_bg="#ffffff",
        pop_line="#dfdcd8",
        link="#0a5cb8",
        ghost="#b5b0a8",
        applied="#3b3732",
        palette=("#b45309", "#1d4ed8", "#15803d", "#6d28d9", "#9d174d", "#92400e", "#0f766e", "#b91c1c"),
    ),
    "nord": Theme(
        name="nord",
        label="Nord",
        mode="dark",
        bg="#2e3440",
        card="#3b4252",
        fg="#eceff4",
        dim="#9aa5b8",
        mark="#d8dee9",
        line="#4c566a",
        pop_bg="#3b4252",
        pop_line="#4c566a",
        link="#88c0d0",
        ghost="#616e88",
        applied="#d8dee9",
        palette=("#d08770", "#88c0d0", "#a3be8c", "#b48ead", "#e091b0", "#ebcb8b", "#8fbcbb", "#bf616a"),
    ),
    "tokyo": Theme(
        name="tokyo",
        label="Tokyo Night",
        mode="dark",
        bg="#1a1b26",
        card="#24283b",
        fg="#c0caf5",
        dim="#7982a9",
        mark="#a9b1d6",
        line="#3b4261",
        pop_bg="#24283b",
        pop_line="#414868",
        link="#7aa2f7",
        ghost="#565f89",
        applied="#a9b1d6",
        palette=("#ff9e64", "#7aa2f7", "#9ece6a", "#bb9af7", "#f7768e", "#e0af68", "#7dcfff", "#ff757f"),
    ),
    "solarized-dark": Theme(
        name="solarized-dark",
        label="Solarized Dark",
        mode="dark",
        bg="#002b36",
        card="#073642",
        fg="#eee8d5",
        dim="#839496",
        mark="#93a1a1",
        line="#1b4d5a",
        pop_bg="#073642",
        pop_line="#265c6b",
        link="#268bd2",
        ghost="#586e75",
        applied="#93a1a1",
        palette=("#cb4b16", "#268bd2", "#859900", "#6c71c4", "#d33682", "#b58900", "#2aa198", "#dc322f"),
    ),
    "solarized-light": Theme(
        name="solarized-light",
        label="Solarized Light",
        mode="light",
        bg="#fdf6e3",
        card="#eee8d5",
        fg="#586e75",
        dim="#657b83",
        mark="#475b62",
        line="#d8d0ba",
        pop_bg="#fdf6e3",
        pop_line="#d8d0ba",
        link="#268bd2",
        ghost="#93a1a1",
        applied="#586e75",
        palette=("#cb4b16", "#268bd2", "#859900", "#6c71c4", "#d33682", "#b58900", "#2aa198", "#dc322f"),
    ),
    "rose-pine": Theme(
        name="rose-pine",
        label="Rosé Pine",
        mode="dark",
        bg="#191724",
        card="#1f1d2e",
        fg="#e0def4",
        dim="#908caa",
        mark="#c4c0dc",
        line="#393552",
        pop_bg="#26233a",
        pop_line="#403d52",
        link="#9ccfd8",
        ghost="#6e6a86",
        applied="#c4c0dc",
        palette=("#ea9a97", "#9ccfd8", "#3e8fb0", "#c4a7e7", "#eb6f92", "#f6c177", "#56949f", "#eb6f92"),
    ),
    "mono-dark": Theme(
        name="mono-dark",
        label="Mono Dark",
        mode="dark",
        bg="#000000",
        card="#080808",
        fg="#f2f2f2",
        dim="#8e8e93",
        mark="#d1d1d6",
        line="#2c2c2e",
        pop_bg="#111113",
        pop_line="#2c2c2e",
        link="#ffffff",
        ghost="#55555a",
        applied="#d1d1d6",
        palette=("#ffffff", "#d4d4d8", "#a1a1aa", "#e4e4e7", "#c4c4cc", "#b4b4bc", "#fafafa", "#d4d4d8"),
    ),
    "mono-light": Theme(
        name="mono-light",
        label="Mono Light",
        mode="light",
        bg="#ffffff",
        card="#f7f7f7",
        fg="#111111",
        dim="#666666",
        mark="#333333",
        line="#e2e2e2",
        pop_bg="#ffffff",
        pop_line="#d4d4d4",
        link="#111111",
        ghost="#999999",
        applied="#333333",
        palette=("#111111", "#333333", "#525252", "#222222", "#444444", "#5a5a5a", "#000000", "#2e2e2e"),
    ),
}

# Hue centers (0..360) for each of the 8 palette slots:
# orange, blue, green, purple, pink, yellow, cyan, red
_SLOT_HUES = (28.0, 210.0, 125.0, 268.0, 328.0, 48.0, 184.0, 3.0)


def get_theme(name: str | None) -> Theme:
    """Look up a theme by name. ``None`` or empty returns the default ``dark`` theme."""
    if not name:
        return THEMES["dark"]
    key = name.strip().lower()
    if key not in THEMES:
        raise FormulaError(f"unknown theme: {name}. Choose one of: {', '.join(THEMES)}")
    return THEMES[key]


def list_themes() -> list[dict]:
    """All built-in themes as JSON-ready dicts."""
    return [theme.to_dict() for theme in THEMES.values()]


def _hex_to_rgb(value: str) -> tuple[float, float, float] | None:
    text = (value or "").strip().lstrip("#")
    if len(text) == 3:
        text = "".join(ch * 2 for ch in text)
    if len(text) != 6:
        return None
    try:
        return (int(text[0:2], 16) / 255.0, int(text[2:4], 16) / 255.0, int(text[4:6], 16) / 255.0)
    except ValueError:
        return None


def _hue_slot(hex_color: str) -> int:
    rgb = _hex_to_rgb(hex_color)
    if rgb is None:
        return 0
    hue, _sat, _val = colorsys.rgb_to_hsv(*rgb)
    deg = hue * 360.0
    best_slot = 0
    best_dist = 361.0
    for slot, center in enumerate(_SLOT_HUES):
        dist = min(abs(deg - center), 360.0 - abs(deg - center))
        if dist < best_dist:
            best_dist = dist
            best_slot = slot
    return best_slot


def recolor(hex_color: str | None, theme: Theme) -> str | None:
    """Map a dark-mode symbol color to the matching hue slot in ``theme``."""
    if not hex_color:
        return hex_color
    if theme.name == "dark":
        return hex_color
    lowered = hex_color.strip().lower()
    if lowered in ("#c9d1d9", "#d2d8e0"):
        return theme.mark
    if lowered in ("#8b949e",):
        return theme.dim
    if lowered in ("#f2f2f7",):
        return theme.fg
    return theme.palette[_hue_slot(hex_color)]


def css_vars(theme: Theme) -> str:
    """Inline CSS custom property overrides for an ``eqlens`` HTML fragment."""
    return (
        f"--eq-fg:{theme.fg};--eq-bg:{theme.card};--eq-dim:{theme.dim};--eq-mark:{theme.mark};"
        f"--eq-pop-bg:{theme.pop_bg};--eq-pop-line:{theme.pop_line};--eq-link:{theme.link}"
    )
