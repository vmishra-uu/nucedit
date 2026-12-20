"""Icons drawn with QPainter: app logo (atom), language badges, file-tree icons."""

from __future__ import annotations

import math
import os
import re

from PyQt6.QtCore import QFileInfo, QPointF, QRectF, Qt
from PyQt6.QtGui import (QBrush, QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                         QRadialGradient)
from PyQt6.QtWidgets import QFileIconProvider

LANG_BADGES = {  # id -> (letter, colour)
    "serpent": ("S", "#4FC1E9"),
    "mcnp": ("M", "#F6BB42"),
    "openmc_py": ("Py", "#7DCB5E"),
    "openmc_xml": ("<>", "#ED5565"),
    "sources4c": ("α", "#AC92EC"),
    "shell": ("$", "#A0D468"),
    "plain": ("T", "#AAB2BD"),
    "serpent_out": ("S▸", "#2FA4CF"),
    "serpent_bumat": ("Sb", "#2FA4CF"),
    "sources4c_out": ("α▸", "#8C6FD6"),
    "mcnp_out": ("M▸", "#D99A1E"),
    "scale": ("Sc", "#48CFAD"),
    "scale_out": ("Sc▸", "#2BAF8C"),
}

EXT_LANG = {".sss": "serpent", ".serp": "serpent", ".serpent": "serpent", ".srp": "serpent", ".s2": "serpent",
            ".i": "mcnp", ".inp": "mcnp", ".mcnp": "mcnp", ".imcnp": "mcnp", ".py": "openmc_py", ".xml": "openmc_xml",
            ".s4c": "sources4c", ".tape1": "sources4c", ".sh": "shell", ".slurm": "shell", ".sbatch": "shell",
            ".job": "shell", ".txt": "plain", ".md": "plain", ".log": "plain", ".m": "serpent_out",
            ".o": "mcnp_out", ".outp": "mcnp_out", ".scale": "scale", ".scl": "scale"}


def sniff_language(path: str, ext: str):
    """Cheap content check for ambiguous extensions (.inp may be MCNP or SCALE, .out MCNP or SCALE)."""
    if ext not in (".inp", ".out", ".i"):
        return None
    try:
        with open(path, "r", errors="replace") as fh:
            head = fh.read(4096).lower()
    except OSError:
        return None
    if ext in (".inp", ".i"):
        if re.search(r"(?m)^\s*[=#]\s*(csas|t-|t5-|t6-|t-depl|polaris|origen|origami|mavric|tsunami|sampler|xsdrnpm|newt|kenov|arp|opus|couple|shell|monaco|tsurfer|tsar)", head):
            return "scale"
        return None
    if "oak ridge national laboratory" in head or "program verification information" in head or "will be called" in head:
        return "scale_out"
    if "mcnp" in head:
        return "mcnp_out"
    return None


def draw_atom(p: QPainter, rect: QRectF, orbit: QColor, nucleus: QColor, width: float = 2.0, electrons=True):
    c = rect.center()
    rx, ry = rect.width() * 0.46, rect.height() * 0.17
    pen = QPen(orbit, width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    for ang in (0, 60, 120):
        p.save()
        p.translate(c)
        p.rotate(ang)
        p.drawEllipse(QPointF(0, 0), rx, ry)
        if electrons:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(orbit)
            t = math.radians(35 + ang)
            p.drawEllipse(QPointF(rx * math.cos(t), ry * math.sin(t)), width * 1.3, width * 1.3)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
        p.restore()
    g = QRadialGradient(c, rect.width() * 0.09)
    g.setColorAt(0, nucleus.lighter(140))
    g.setColorAt(1, nucleus)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(g))
    p.drawEllipse(c, rect.width() * 0.085, rect.width() * 0.085)


def _squircle(r: QRectF, n: float = 5.0, steps: int = 180) -> QPainterPath:
    """Superellipse |x|^n + |y|^n = 1 — the soft 'squircle' used for app icons."""
    path = QPainterPath()
    cx, cy, a, b = r.center().x(), r.center().y(), r.width() / 2, r.height() / 2
    for i in range(steps + 1):
        t = 2 * math.pi * i / steps
        ct, st = math.cos(t), math.sin(t)
        x = cx + a * math.copysign(abs(ct) ** (2 / n), ct)
        y = cy + b * math.copysign(abs(st) ** (2 / n), st)
        (path.moveTo if i == 0 else path.lineTo)(x, y)
    path.closeSubpath()
    return path


def paint_app_icon(p: QPainter, size: int):
    """NucEdit logo: Cherenkov-blue atom over a dark squircle, with a strip of code below."""
    s = float(size)
    small = size <= 48
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    m = s * (0.06 if small else 0.098)            # macOS grid margin (~100/1024)
    body = QRectF(m, m * (0.8 if not small else 1), s - 2 * m, s - 2 * m)
    sq = _squircle(body)

    # soft drop shadow: draw small, scale up smoothly (= cheap blur)
    if not small:
        k = 8
        sp = QPixmap(max(1, int(s / k)), max(1, int(s / k)))
        sp.fill(Qt.GlobalColor.transparent)
        q = QPainter(sp)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        b2 = QRectF(body.left() / k, (body.top() + s * 0.018) / k, body.width() / k, body.height() / k)
        q.fillPath(_squircle(b2.adjusted(0.4, 0.6, -0.4, 0.2)), QColor(0, 0, 0, 120))
        q.end()
        p.drawPixmap(QRectF(0, 0, s, s), sp.scaled(int(s), int(s), Qt.AspectRatioMode.IgnoreAspectRatio,
                                                   Qt.TransformationMode.SmoothTransformation), QRectF(0, 0, s, s))

    # background: deep navy with a blue Cherenkov glow
    g = QLinearGradient(body.topLeft(), body.bottomRight())
    g.setColorAt(0.0, QColor("#16245A"))
    g.setColorAt(1.0, QColor("#060A1E"))
    p.fillPath(sq, QBrush(g))
    p.save()
    p.setClipPath(sq)
    c = QPointF(body.center().x(), body.top() + body.height() * (0.43 if not small else 0.5))
    glow = QRadialGradient(c, body.width() * 0.55)
    glow.setColorAt(0.0, QColor(70, 150, 255, 150))
    glow.setColorAt(0.45, QColor(40, 100, 255, 55))
    glow.setColorAt(1.0, QColor(20, 40, 120, 0))
    p.fillRect(body, QBrush(glow))
    # glossy top highlight
    if not small:
        hl = QLinearGradient(body.topLeft(), QPointF(body.left(), body.top() + body.height() * 0.5))
        hl.setColorAt(0, QColor(255, 255, 255, 34))
        hl.setColorAt(1, QColor(255, 255, 255, 0))
        p.fillRect(QRectF(body.left(), body.top(), body.width(), body.height() * 0.5), QBrush(hl))
    p.restore()
    # thin rim
    p.setPen(QPen(QColor(140, 190, 255, 60), max(1.0, s / 512)))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(sq)

    # orbits with glow
    rx, ry = body.width() * (0.33 if not small else 0.42), body.width() * (0.125 if not small else 0.16)
    core = max(1.2, s * (0.022 if not small else 0.05))
    for ang in (0, 60, 120):
        p.save()
        p.translate(c)
        p.rotate(ang)
        if not small:
            for w, a in ((core * 4.0, 22), (core * 2.4, 45)):
                p.setPen(QPen(QColor(80, 170, 255, a), w))
                p.drawEllipse(QPointF(0, 0), rx, ry)
        grad = QLinearGradient(QPointF(-rx, 0), QPointF(rx, 0))
        grad.setColorAt(0, QColor("#7FE6FF"))
        grad.setColorAt(1, QColor("#3D7BFF"))
        pen = QPen(QBrush(grad), core)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawEllipse(QPointF(0, 0), rx, ry)
        if not small:  # electron
            t = math.radians(-40 + ang * 0.7)
            e = QPointF(rx * math.cos(t), ry * math.sin(t))
            eg = QRadialGradient(e, core * 2.6)
            eg.setColorAt(0, QColor("#FFFFFF"))
            eg.setColorAt(0.5, QColor("#9FEAFF"))
            eg.setColorAt(1, QColor(80, 180, 255, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(eg))
            p.drawEllipse(e, core * 2.6, core * 2.6)
        p.restore()

    # nucleus: shaded cluster of protons (red) and neutrons (white)
    rn = body.width() * (0.045 if not small else 0.075)
    pts = [(0, 0, "p")] if small else [(-0.9, -0.5, "n"), (0.9, -0.5, "p"), (0, -1.05, "p"), (-0.95, 0.55, "p"),
                                       (0.95, 0.55, "n"), (0, 1.0, "n"), (0, 0, "p")]
    for dx, dy, kind in pts:
        q = QPointF(c.x() + dx * rn * 0.95, c.y() + dy * rn * 0.95)
        base = QColor("#FF5A6E") if kind == "p" else QColor("#E9F1FF")
        rg = QRadialGradient(QPointF(q.x() - rn * 0.35, q.y() - rn * 0.35), rn * 1.3)
        rg.setColorAt(0, base.lighter(135))
        rg.setColorAt(0.6, base)
        rg.setColorAt(1, base.darker(160))
        p.setPen(QPen(QColor(0, 0, 0, 60), max(0.5, s / 1024)))
        p.setBrush(QBrush(rg))
        p.drawEllipse(q, rn, rn)

    # code strip (editor motif)
    if not small:
        y0 = body.top() + body.height() * 0.805
        lh = body.height() * 0.032
        x0 = body.left() + body.width() * 0.2
        rows = [[(0.13, "#FF79C6"), (0.10, "#8BE9FD"), (0.20, "#E6EDF3")],
                [(0.07, "#3D7BFF"), (0.16, "#F1FA8C"), (0.09, "#BD93F9")]]
        for r_i, row in enumerate(rows):
            x = x0 + (0.04 * body.width() if r_i else 0)
            for frac, col in row:
                w = body.width() * frac
                cc = QColor(col)
                cc.setAlpha(225)
                path = QPainterPath()
                path.addRoundedRect(QRectF(x, y0 + r_i * lh * 1.9, w, lh), lh / 2, lh / 2)
                p.fillPath(path, cc)
                x += w + body.width() * 0.025
        # caret
        cx_ = x0 + body.width() * 0.04 + sum(body.width() * (f + 0.025) for f, _ in rows[1])
        p.fillRect(QRectF(cx_, y0 + lh * 1.9 - lh * 0.35, max(1.5, s / 300), lh * 1.7), QColor("#7FE6FF"))


def app_icon_pixmap(size: int) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    paint_app_icon(p, size)
    p.end()
    return pm


def app_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256, 512):
        icon.addPixmap(app_icon_pixmap(size))
    return icon


def badge_pixmap(lang_id: str, size: int = 16, dpr: float = 2.0) -> QPixmap:
    letter, color = LANG_BADGES.get(lang_id, LANG_BADGES["plain"])
    pm = QPixmap(int(size * dpr), int(size * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    r = QRectF(1, 1, size - 2, size - 2)
    path = QPainterPath()
    path.addRoundedRect(r, size * 0.28, size * 0.28)
    p.fillPath(path, QColor(color))
    f = QFont()
    f.setBold(True)
    f.setPixelSize(int(size * (0.62 if len(letter) == 1 else 0.48)))
    p.setFont(f)
    p.setPen(QColor("#1b1d23"))
    p.drawText(r, Qt.AlignmentFlag.AlignCenter, letter)
    p.end()
    return pm


def badge_icon(lang_id: str, size: int = 16) -> QIcon:
    return QIcon(badge_pixmap(lang_id, size))


def folder_icon(color: str, open_: bool = False, size: int = 16) -> QIcon:
    dpr = 2.0
    pm = QPixmap(int(size * dpr), int(size * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    c = QColor(color)
    back = QPainterPath()
    back.addRoundedRect(QRectF(1.5, 3, size - 3, size - 5), 2.2, 2.2)
    tab = QPainterPath()
    tab.addRoundedRect(QRectF(1.5, 2, size * 0.42, 3.5), 1.5, 1.5)
    dark = QColor(c)
    dark.setAlphaF(0.65)
    p.fillPath(tab, dark)
    p.fillPath(back, dark)
    front = QPainterPath()
    front.addRoundedRect(QRectF(1.5, 5.5, size - 3, size - 7.5), 2.0, 2.0)
    p.fillPath(front, c)
    p.end()
    return QIcon(pm)


class FileIcons(QFileIconProvider):
    """Language badges for input files and theme-tinted folders in the sidebar."""

    def __init__(self, folder_color: str):
        super().__init__()
        self._folder = folder_icon(folder_color)
        self._badges = {k: badge_icon(k) for k in LANG_BADGES}
        self._generic = badge_icon("plain")

    def icon(self, arg):
        if isinstance(arg, QFileInfo):
            if arg.isDir():
                return self._folder
            name = arg.fileName().lower()
            if ".bumat" in name:
                return self._badges["serpent_bumat"]
            if name in ("tape6", "tape7", "tape8", "tape9"):
                return self._badges["sources4c_out"]
            if name in ("outp", "outq"):
                return self._badges["mcnp_out"]
            if name == "tape1" or "tape1" in name:
                return self._badges["sources4c"]
            ext = os.path.splitext(name)[1]
            lang = sniff_language(arg.absoluteFilePath(), ext) or EXT_LANG.get(ext)
            if lang:
                return self._badges[lang]
            return self._generic
        return super().icon(arg)
