"""Colour themes and the application stylesheet.

Each theme maps highlighter *format keys* to colours, plus editor chrome
colours. Palettes follow the published colour schemes they are named
after (Dracula, One Dark, Nord, Gruvbox, Tokyo Night, Catppuccin,
Solarized, GitHub).

Format keys used by highlighters:
  card option type name number nuclide string comment operator builtin
  function tag attr title error section
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from PyQt6.QtGui import QColor, QFont, QTextCharFormat


@dataclass
class Theme:
    name: str
    background: str
    foreground: str
    current_line: str
    selection: str
    gutter_bg: str
    gutter_fg: str
    gutter_fg_active: str
    ruler: str
    match_bg: str
    bracket_bg: str
    find_bg: str
    inlay: str
    sidebar_bg: str
    panel_bg: str
    accent: str
    formats: dict = field(default_factory=dict)  # key -> (color, bold, italic, bg)
    dark: bool = True
    caret: Optional[str] = None
    status_bg: Optional[str] = None
    status_fg: Optional[str] = None
    guide: Optional[str] = None
    diff_add: str = "#73C991"
    diff_mod: str = "#E2C08D"
    diff_del: str = "#E06C75"
    border: Optional[str] = None
    original: bool = False      # designed for NucEdit (not a port of a published scheme)
    tagline: str = ""

    # resolved helpers
    @property
    def caret_c(self):
        return self.caret or self.accent

    @property
    def status_bg_c(self):
        return self.status_bg or self.sidebar_bg

    @property
    def status_fg_c(self):
        return self.status_fg or self.gutter_fg

    @property
    def guide_c(self):
        return self.guide or self.ruler

    @property
    def border_c(self):
        return self.border or self.selection

    def char_format(self, key: str) -> QTextCharFormat:
        fmt = QTextCharFormat()
        spec = self.formats.get(key)
        if not spec:
            return fmt
        color, bold, italic, bg = (list(spec) + [None, False, False, None])[:4]
        if color:
            fmt.setForeground(QColor(color))
        if bold:
            fmt.setFontWeight(QFont.Weight.Bold)
        if italic:
            fmt.setFontItalic(True)
        if bg:
            fmt.setBackground(QColor(bg))
        return fmt


def _fmt(card, option, type_, name, number, nuclide, string, comment, operator, builtin, function, tag, attr,
         title, error_bg, section=None):
    return {
        "card": (card, True), "option": (option, False, True), "type": (type_,), "name": (name,),
        "number": (number,), "nuclide": (nuclide, True), "string": (string,), "comment": (comment, False, True),
        "operator": (operator,), "builtin": (builtin, False, True), "function": (function,), "tag": (tag,),
        "attr": (attr, False, True), "title": (title, True, True), "error": (None, False, False, error_bg),
        "section": (section or comment, False, True),
    }


MONOKAI = Theme(
    "Monokai", "#272822", "#F8F8F2", "#3E3D32", "#49483E", "#272822", "#75715E", "#F8F8F2", "#3B3A32",
    "#4a4a3a", "#5a5a4a", "#6b5d1e", "#6f6c5a", "#1e1f1c", "#2d2e27", "#A6E22E",
    _fmt("#F92672", "#66D9EF", "#A6E22E", "#FD971F", "#AE81FF", "#E6DB74", "#E6DB74", "#75715E", "#F92672",
         "#66D9EF", "#A6E22E", "#F92672", "#A6E22E", "#E6DB74", "#5c2730"),
    caret="#F8F8F0")

MARIANA = Theme(
    "Mariana", "#303841", "#D8DEE9", "#3a434d", "#4e5a65", "#303841", "#65737e", "#D8DEE9", "#3d4751",
    "#46525d", "#56636f", "#6a5a2a", "#6c7a86", "#252b31", "#343d46", "#5FB4B4",
    _fmt("#C695C6", "#5FB4B4", "#99C794", "#F9AE58", "#F99157", "#FAC863", "#99C794", "#A6ACB9", "#F97B58",
         "#EC5F66", "#6699CC", "#EC5F66", "#C695C6", "#FAC863", "#5a3038"),
    caret="#F9AE58")

DRACULA = Theme(
    "Dracula", "#282A36", "#F8F8F2", "#343746", "#44475A", "#282A36", "#6272A4", "#F8F8F2", "#343746",
    "#3d4053", "#4f536b", "#6b5a24", "#6272A4", "#21222C", "#2b2d3a", "#BD93F9",
    _fmt("#FF79C6", "#8BE9FD", "#50FA7B", "#FFB86C", "#BD93F9", "#F1FA8C", "#F1FA8C", "#6272A4", "#FF79C6",
         "#8BE9FD", "#50FA7B", "#FF79C6", "#50FA7B", "#F1FA8C", "#5c2a3a"),
    caret="#F8F8F2", status_bg="#BD93F9", status_fg="#282A36")

ONE_DARK = Theme(
    "One Dark", "#282C34", "#ABB2BF", "#2C313C", "#3E4451", "#282C34", "#4B5263", "#ABB2BF", "#30353f",
    "#353b45", "#454c59", "#5c5530", "#5C6370", "#21252B", "#2a2e36", "#61AFEF",
    _fmt("#C678DD", "#56B6C2", "#E5C07B", "#E06C75", "#D19A66", "#E5C07B", "#98C379", "#5C6370", "#56B6C2",
         "#E06C75", "#61AFEF", "#E06C75", "#D19A66", "#E5C07B", "#5a2d33"),
    caret="#528BFF", status_bg="#21252B")

NORD = Theme(
    "Nord", "#2E3440", "#D8DEE9", "#3B4252", "#434C5E", "#2E3440", "#4C566A", "#D8DEE9", "#3B4252",
    "#3f4758", "#4C566A", "#5e5638", "#616E88", "#272C36", "#323846", "#88C0D0",
    _fmt("#81A1C1", "#8FBCBB", "#88C0D0", "#D08770", "#B48EAD", "#EBCB8B", "#A3BE8C", "#616E88", "#81A1C1",
         "#BF616A", "#88C0D0", "#81A1C1", "#8FBCBB", "#EBCB8B", "#5a3a42"),
    caret="#D8DEE9", status_bg="#3B4252", status_fg="#88C0D0")

GRUVBOX = Theme(
    "Gruvbox Dark", "#282828", "#EBDBB2", "#32302F", "#504945", "#282828", "#7C6F64", "#EBDBB2", "#3C3836",
    "#3c3836", "#504945", "#6b5a1e", "#928374", "#1D2021", "#2c2a29", "#FABD2F",
    _fmt("#FB4934", "#83A598", "#B8BB26", "#FE8019", "#D3869B", "#FABD2F", "#B8BB26", "#928374", "#8EC07C",
         "#FB4934", "#B8BB26", "#FB4934", "#FABD2F", "#FABD2F", "#5a2622"),
    caret="#EBDBB2")

TOKYO = Theme(
    "Tokyo Night", "#1A1B26", "#C0CAF5", "#24283B", "#33467C", "#1A1B26", "#3B4261", "#C0CAF5", "#232433",
    "#292e42", "#3b4261", "#5a4a1e", "#565F89", "#16161E", "#1f2030", "#7AA2F7",
    _fmt("#BB9AF7", "#7DCFFF", "#73DACA", "#FF9E64", "#FF9E64", "#E0AF68", "#9ECE6A", "#565F89", "#89DDFF",
         "#F7768E", "#7AA2F7", "#F7768E", "#BB9AF7", "#E0AF68", "#4a2233"),
    caret="#C0CAF5", status_bg="#16161E", status_fg="#7AA2F7")

CATPPUCCIN = Theme(
    "Catppuccin Mocha", "#1E1E2E", "#CDD6F4", "#2A2B3C", "#45475A", "#1E1E2E", "#6C7086", "#CDD6F4", "#2a2b3c",
    "#313244", "#45475A", "#5c5236", "#7F849C", "#181825", "#232334", "#CBA6F7",
    _fmt("#CBA6F7", "#89DCEB", "#A6E3A1", "#FAB387", "#FAB387", "#F9E2AF", "#A6E3A1", "#6C7086", "#89DCEB",
         "#F38BA8", "#89B4FA", "#F38BA8", "#F9E2AF", "#F9E2AF", "#4d2a3a"),
    caret="#F5E0DC", status_bg="#CBA6F7", status_fg="#1E1E2E")

BREAKERS = Theme(
    "Breakers (light)", "#FBFFFF", "#333333", "#EEF4F8", "#D6E4EE", "#F4F8FA", "#9AA7B0", "#333333", "#E2E8EC",
    "#E3EDF3", "#CFE0EA", "#FFF0A8", "#A8B4BC", "#EEF3F6", "#F4F8FA", "#2F8F9D",
    _fmt("#B02E8C", "#2F8F9D", "#2E7D32", "#C05A00", "#D9480F", "#7A5C00", "#2E7D32", "#8C99A3", "#C2185B",
         "#C2185B", "#1565C0", "#C2185B", "#7B1FA2", "#7A5C00", "#FBE3E6"),
    dark=False)

SOLARIZED = Theme(
    "Solarized Light", "#FDF6E3", "#586E75", "#EEE8D5", "#E3DCC6", "#EEE8D5", "#93A1A1", "#586E75", "#E6DFCB",
    "#EAE3CC", "#D9D2BC", "#F5E3A1", "#93A1A1", "#F5EFDC", "#EEE8D5", "#268BD2",
    _fmt("#859900", "#2AA198", "#B58900", "#CB4B16", "#D33682", "#B58900", "#2AA198", "#93A1A1", "#DC322F",
         "#6C71C4", "#268BD2", "#268BD2", "#B58900", "#CB4B16", "#F7DCD2"),
    dark=False, caret="#DC322F", status_bg="#EEE8D5", status_fg="#657B83")

GITHUB = Theme(
    "GitHub Light", "#FFFFFF", "#24292F", "#F6F8FA", "#DDF4FF", "#FFFFFF", "#8C959F", "#24292F", "#EAEEF2",
    "#EAEEF2", "#D0D7DE", "#FFF8C5", "#8C959F", "#F6F8FA", "#F6F8FA", "#0969DA",
    _fmt("#CF222E", "#0550AE", "#8250DF", "#953800", "#0550AE", "#953800", "#0A3069", "#6E7781", "#CF222E",
         "#8250DF", "#8250DF", "#116329", "#0550AE", "#0A3069", "#FFEBE9"),
    dark=False, caret="#0969DA", status_bg="#0969DA", status_fg="#FFFFFF")

LATTE = Theme(
    "Catppuccin Latte", "#EFF1F5", "#4C4F69", "#E6E9EF", "#CCD0DA", "#EFF1F5", "#9CA0B0", "#4C4F69", "#DCE0E8",
    "#DCE0E8", "#BCC0CC", "#F6E3B4", "#9CA0B0", "#E6E9EF", "#E6E9EF", "#8839EF",
    _fmt("#8839EF", "#179299", "#40A02B", "#FE640B", "#FE640B", "#DF8E1D", "#40A02B", "#9CA0B0", "#04A5E5",
         "#D20F39", "#1E66F5", "#D20F39", "#DF8E1D", "#DF8E1D", "#F5D0D8"),
    dark=False, caret="#DC8A78", status_bg="#8839EF", status_fg="#EFF1F5")

# --------------------------------------------------------------------------
# NucEdit originals
# --------------------------------------------------------------------------

SEDONA = Theme(
    "Sedona Dusk", "#2A1E24", "#F2DFD0", "#36262F", "#4D3442", "#2A1E24", "#8C6F72", "#F7E6D8", "#3A2A32",
    "#42303a", "#5a4050", "#6b4a22", "#8C6F72", "#22181D", "#2F2229", "#F28C4E",
    _fmt("#F2785C", "#E8B86D", "#9CC9A8", "#F4A261", "#C59AE0", "#F6C177", "#A8C98A", "#8C6F72", "#E76F51",
         "#7FB7BE", "#F6C177", "#F2785C", "#E8B86D", "#F6C177", "#5a2a2a"),
    caret="#F28C4E", status_bg="#B9472F", status_fg="#FFF1E6", diff_add="#A8C98A", diff_mod="#E8B86D",
    original=True, tagline="red rock & juniper at sundown")

NORDIC_GLOW = Theme(
    "Nordic Glow", "#0F1B24", "#DCE7EE", "#172632", "#1F3A4A", "#0F1B24", "#4E6878", "#E6F1F7", "#182833",
    "#1a2e3b", "#24465a", "#3d4a24", "#4E6878", "#0B151D", "#12202A", "#5FF2C8",
    _fmt("#7FD1FF", "#5FF2C8", "#B48CFF", "#F2C97D", "#B48CFF", "#F2E17D", "#8FE39F", "#4E6878", "#7FD1FF",
         "#FF8FA3", "#5FD7F5", "#7FD1FF", "#5FF2C8", "#F2E17D", "#4a2230"),
    caret="#5FF2C8", status_bg="#0B151D", status_fg="#5FF2C8", diff_add="#5FF2C8", diff_mod="#B48CFF",
    original=True, tagline="aurora over a polar night")

MIAMI = Theme(
    "Miami Sunset", "#1E1530", "#F4E8FF", "#2A1D42", "#3D2A5E", "#1E1530", "#7A6699", "#FFF4FF", "#2b1f44",
    "#33264f", "#4a3670", "#6a3a4e", "#7A6699", "#170F26", "#22183A", "#FF6EC7",
    _fmt("#FF6EC7", "#4DEEEA", "#FFD166", "#FF9F68", "#FFB86B", "#FFD166", "#72F1B8", "#7A6699", "#FF6EC7",
         "#4DEEEA", "#36F9F6", "#FF6EC7", "#FEDE5D", "#FFD166", "#55203a"),
    caret="#4DEEEA", status_bg="#FF6EC7", status_fg="#1E1530", diff_add="#72F1B8", diff_mod="#FFD166",
    original=True, tagline="neon palms & synthwave")

CHERENKOV = Theme(
    "Cherenkov Glow", "#070B18", "#CFE3FF", "#0E1630", "#1A2A55", "#070B18", "#3A4C78", "#DDEBFF", "#0f1832",
    "#13204a", "#1f3366", "#3a3a1e", "#4A5C88", "#050812", "#0A1022", "#3D9BFF",
    _fmt("#6CB8FF", "#7FE6FF", "#A78BFA", "#FFB46B", "#C4A7FF", "#FF6B81", "#7FE6C4", "#4A5C88", "#6CB8FF",
         "#FF6B81", "#7FE6FF", "#6CB8FF", "#7FE6FF", "#FFD580", "#3a1630"),
    caret="#7FE6FF", status_bg="#0B4DCC", status_fg="#EAF3FF", diff_add="#7FE6C4", diff_mod="#A78BFA",
    original=True, tagline="the blue glow of a reactor pool")

SAKURA = Theme(
    "Sakura Dawn", "#FFF8F9", "#4A3B47", "#FCEEF1", "#F7D6DF", "#FDF1F4", "#B8A0AC", "#4A3B47", "#F6E4EA",
    "#F7E3E9", "#EFCAD6", "#FFE9A8", "#B8A0AC", "#FBEFF2", "#FDF3F5", "#D9577F",
    _fmt("#C2185B", "#8E5AAE", "#3F8F6B", "#C05A3A", "#7A4FB8", "#A6721E", "#3F8F6B", "#B3A0AA", "#D9577F",
         "#2F7FA8", "#2F7FA8", "#C2185B", "#8E5AAE", "#A6721E", "#FCE0E6"),
    dark=False, caret="#D9577F", status_bg="#F3C6D3", status_fg="#6B3A52", diff_add="#3F8F6B", diff_mod="#D9A21E",
    original=True, tagline="cherry blossom, first light")

ALPINE = Theme(
    "Alpine Snow", "#FAFCFE", "#23313F", "#EEF4FA", "#D3E4F5", "#F3F7FB", "#9AAABB", "#23313F", "#E3EBF3",
    "#E6EEF6", "#C9DAEC", "#FFF1B8", "#9AAABB", "#EEF3F8", "#F3F7FB", "#2E86DE",
    _fmt("#1F5FAD", "#0E8A8A", "#6A4FC9", "#C2571A", "#B83280", "#8A6100", "#2D7D46", "#9AAABB", "#1F5FAD",
         "#B83280", "#2E86DE", "#1F5FAD", "#0E8A8A", "#8A6100", "#FDE2E2"),
    dark=False, caret="#2E86DE", status_bg="#2E86DE", status_fg="#FFFFFF",
    original=True, tagline="crisp air above the tree line")

THEMES = {t.name: t for t in (MONOKAI, MARIANA, DRACULA, ONE_DARK, NORD, GRUVBOX, TOKYO, CATPPUCCIN,
                              BREAKERS, SOLARIZED, GITHUB, LATTE,
                              SEDONA, NORDIC_GLOW, MIAMI, CHERENKOV, SAKURA, ALPINE)}
DEFAULT_THEME = TOKYO.name


# --------------------------------------------------------------------------
# Theme-tinted SVG icons (written once per theme to a cache folder)
# --------------------------------------------------------------------------

ICON_DIR = Path(os.path.expanduser("~/.cache/nucedit/icons"))

_SVGS = {
    "close": '<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 14 14"><path d="M4 4l6 6M10 4l-6 6" stroke="{fg}" stroke-width="1.5" stroke-linecap="round"/></svg>',
    "close_hover": '<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 14 14"><circle cx="7" cy="7" r="7" fill="{sel}"/><path d="M4.5 4.5l5 5M9.5 4.5l-5 5" stroke="{fg2}" stroke-width="1.5" stroke-linecap="round"/></svg>',
    "chev_right": '<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 12 12"><path d="M4.5 2.5L8 6l-3.5 3.5" fill="none" stroke="{fg}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    "chev_down": '<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 12 12"><path d="M2.5 4.5L6 8l3.5-3.5" fill="none" stroke="{fg}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    "check": '<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 12 12"><path d="M2.5 6.5l2.3 2.3L9.5 3.5" fill="none" stroke="{acc_fg}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    "arrow_down": '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10" viewBox="0 0 10 10"><path d="M2 3.5L5 6.5 8 3.5" fill="none" stroke="{fg}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>',
}


def icon_paths(t: Theme) -> dict:
    d = ICON_DIR / "".join(c if c.isalnum() else "_" for c in t.name)
    d.mkdir(parents=True, exist_ok=True)
    acc_fg = t.background if t.dark else "#FFFFFF"
    out = {}
    for k, svg in _SVGS.items():
        p = d / f"{k}.svg"
        content = svg.format(fg=t.gutter_fg, fg2=t.foreground, sel=t.selection, acc_fg=acc_fg)
        if not p.exists() or p.read_text() != content:
            p.write_text(content)
        out[k] = str(p).replace("\\", "/")
    return out


def _mix(c1: str, c2: str, f: float) -> str:
    a, b = QColor(c1), QColor(c2)
    return QColor(int(a.red() * (1 - f) + b.red() * f), int(a.green() * (1 - f) + b.green() * f),
                  int(a.blue() * (1 - f) + b.blue() * f)).name()


def app_stylesheet(t: Theme) -> str:
    """Qt stylesheet for the chrome around the editor."""
    ic = icon_paths(t)
    fg = t.foreground
    muted = t.gutter_fg
    hover = _mix(t.sidebar_bg, t.foreground, 0.06)
    tab_inactive = t.sidebar_bg
    acc_fg = t.background if t.dark else "#FFFFFF"
    return f"""
    * {{ outline: 0; }}
    QMainWindow, QWidget {{ background: {t.panel_bg}; color: {fg}; }}
    QMainWindow::separator {{ background: {t.sidebar_bg}; width: 1px; height: 1px; }}

    /* --- tree / lists ------------------------------------------------ */
    QTreeView, QListWidget, QTextBrowser, QTreeWidget {{
        background: {t.sidebar_bg}; color: {fg}; border: none;
        selection-background-color: {t.selection}; selection-color: {fg};
    }}
    QTreeView::item, QTreeWidget::item {{ padding: 3px 2px; border-radius: 4px; }}
    QTreeView::item:hover, QTreeWidget::item:hover, QListWidget::item:hover {{ background: {hover}; }}
    QTreeView::item:selected, QTreeWidget::item:selected, QListWidget::item:selected {{
        background: {t.selection}; color: {fg}; }}
    QTreeView::branch {{ background: transparent; }}
    QTreeView::branch:has-children:!has-siblings:closed, QTreeView::branch:closed:has-children:has-siblings {{
        image: url({ic['chev_right']}); }}
    QTreeView::branch:open:has-children:!has-siblings, QTreeView::branch:open:has-children:has-siblings {{
        image: url({ic['chev_down']}); }}
    QListWidget::item {{ padding: 4px 6px; border-radius: 4px; }}

    /* --- tabs ---------------------------------------------------------- */
    QTabWidget::pane {{ border: none; background: {t.background}; }}
    QTabWidget::tab-bar {{ border: none; }}
    QTabBar {{ background: {t.sidebar_bg}; border: none; qproperty-drawBase: 0; }}
    QTabBar::tab {{
        background: {tab_inactive}; color: {muted}; padding: 7px 12px 7px 12px; border: none;
        margin: 5px 1px 0 1px; border-top-left-radius: 7px; border-top-right-radius: 7px; min-width: 60px;
    }}
    QTabBar::tab:hover {{ color: {fg}; background: {hover}; }}
    QTabBar::tab:selected {{ background: {t.background}; color: {fg}; border-top: 2px solid {t.accent}; }}
    QTabBar::close-button {{ image: url({ic['close']}); subcontrol-position: right; margin: 2px; }}
    QTabBar::close-button:hover {{ image: url({ic['close_hover']}); }}
    QTabBar QToolButton {{ background: {t.sidebar_bg}; border: none; }}

    /* --- inputs -------------------------------------------------------- */
    QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit {{
        background: {t.background}; color: {fg}; border: 1px solid {t.border_c};
        border-radius: 6px; padding: 4px 8px; selection-background-color: {t.selection};
    }}
    QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{ border: 1px solid {t.accent}; }}
    QComboBox::drop-down {{ border: none; width: 20px; }}
    QComboBox::down-arrow {{ image: url({ic['arrow_down']}); }}
    QComboBox QAbstractItemView {{ background: {t.panel_bg}; border: 1px solid {t.border_c};
        selection-background-color: {t.selection}; border-radius: 6px; padding: 4px; }}
    QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{
        border: none; width: 14px; }}
    QCheckBox {{ spacing: 6px; }}
    QCheckBox::indicator {{ width: 14px; height: 14px; border-radius: 4px; border: 1px solid {t.border_c};
        background: {t.background}; }}
    QCheckBox::indicator:checked {{ background: {t.accent}; border-color: {t.accent}; image: url({ic['check']}); }}

    /* --- buttons ------------------------------------------------------- */
    QPushButton, QToolButton {{
        background: {t.current_line}; color: {fg}; border: 1px solid {t.border_c};
        border-radius: 6px; padding: 4px 12px;
    }}
    QPushButton:hover, QToolButton:hover {{ border-color: {t.accent}; background: {hover}; }}
    QPushButton:pressed, QToolButton:pressed {{ background: {t.selection}; }}
    QPushButton:checked, QToolButton:checked {{ background: {t.accent}; color: {acc_fg}; border-color: {t.accent}; }}
    QPushButton:default {{ background: {t.accent}; color: {acc_fg}; border-color: {t.accent}; }}

    /* --- status bar ---------------------------------------------------- */
    QStatusBar {{ background: {t.status_bg_c}; color: {t.status_fg_c}; border: none; min-height: 24px; }}
    QStatusBar::item {{ border: none; }}
    QStatusBar QLabel {{ color: {t.status_fg_c}; background: transparent; border: none; padding: 0 10px; }}
    QStatusBar QToolButton {{ color: {t.status_fg_c}; background: transparent; border: none; padding: 1px 10px;
        border-radius: 4px; }}
    QStatusBar QToolButton:hover {{ background: rgba(127,127,127,0.18); }}
    QStatusBar QToolButton::menu-indicator {{ image: none; width: 0; }}

    /* --- docks ----------------------------------------------------------*/
    QDockWidget {{ color: {muted}; font-weight: 600; font-size: 11px; }}
    QDockWidget::title {{ background: {t.sidebar_bg}; padding: 7px 10px; text-align: left; }}
    QDockWidget > QWidget {{ background: {t.sidebar_bg}; }}

    /* --- menus ----------------------------------------------------------*/
    QMenuBar {{ background: {t.sidebar_bg}; color: {fg}; padding: 2px; }}
    QMenuBar::item {{ padding: 4px 10px; border-radius: 4px; background: transparent; }}
    QMenuBar::item:selected {{ background: {t.selection}; }}
    QMenu {{ background: {t.panel_bg}; color: {fg}; border: 1px solid {t.border_c}; border-radius: 8px; padding: 5px; }}
    QMenu::item {{ padding: 5px 26px 5px 14px; border-radius: 5px; }}
    QMenu::item:selected {{ background: {t.accent}; color: {acc_fg}; }}
    QMenu::separator {{ height: 1px; background: {t.border_c}; margin: 5px 8px; }}
    QMenu::indicator:checked {{ image: url({ic['check']}); }}

    /* --- scroll bars (thin, rounded) -------------------------------------*/
    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
    QScrollBar::handle:vertical {{ background: {_mix(t.background, t.foreground, 0.18)}; border-radius: 4px;
        min-height: 36px; margin: 2px; }}
    QScrollBar::handle:vertical:hover {{ background: {_mix(t.background, t.foreground, 0.32)}; }}
    QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 0; }}
    QScrollBar::handle:horizontal {{ background: {_mix(t.background, t.foreground, 0.18)}; border-radius: 4px;
        min-width: 36px; margin: 2px; }}
    QScrollBar::handle:horizontal:hover {{ background: {_mix(t.background, t.foreground, 0.32)}; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}

    QToolTip {{ background: {t.panel_bg}; color: {fg}; border: 1px solid {t.accent}; border-radius: 6px; padding: 6px; }}
    QSplitter::handle {{ background: {t.sidebar_bg}; }}
    QHeaderView::section {{ background: {t.sidebar_bg}; color: {muted}; border: none; padding: 4px; }}
    QDialog {{ background: {t.panel_bg}; }}
    QLabel {{ background: transparent; }}
    """
