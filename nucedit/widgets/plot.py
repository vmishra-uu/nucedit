"""A small, theme-aware plot widget drawn with QPainter (no matplotlib needed).

Supports line / step (histogram) / points / bar series, linear or log axes, 1σ error bars,
a legend and hover read-out of the nearest point.
"""

from __future__ import annotations

import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QWidget

from nucedit.outputs.model import PlotData, fmt_num


def nice_ticks(lo, hi, n=6):
    if hi <= lo:
        hi = lo + 1.0
    span = hi - lo
    raw = span / max(1, n)
    mag = 10 ** math.floor(math.log10(raw))
    step = min((1, 2, 2.5, 5, 10), key=lambda m: abs(m * mag - raw)) * mag
    start = math.ceil(lo / step) * step
    ticks = []
    t = start
    while t <= hi + step * 1e-9 and len(ticks) < 50:
        ticks.append(0.0 if abs(t) < step * 1e-9 else t)
        t += step
    return ticks


def tick_label(v):
    if v == 0:
        return "0"
    a = abs(v)
    if 1e-3 <= a < 1e5:
        s = f"{v:.6g}"
        return s
    return f"{v:.0e}".replace("e+0", "e").replace("e-0", "e-").replace("e+", "e")


class PlotWidget(QWidget):
    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.data: PlotData | None = None
        self.message = "Nothing to plot"
        self.hover = None
        self.setMouseTracking(True)
        self.setMinimumHeight(150)
        self._pts = []    # (screen QPointF, series idx, x, y, err)

    def set_theme(self, t):
        self.theme = t
        self.update()

    def set_data(self, data: PlotData | None, message: str = "Nothing to plot"):
        self.data = data
        self.message = message
        self.hover = None
        self.update()

    def palette_colors(self):
        f = self.theme.formats
        keys = ["option", "card", "nuclide", "type", "function", "name", "builtin", "string", "number", "attr", "tag"]
        out = []
        for k in keys:
            c = (f.get(k) or (None,))[0]
            if c and c not in out:
                out.append(c)
        return [QColor(c) for c in out] or [QColor(self.theme.accent)]

    # ------------------------------------------------------------------ geometry
    def _ranges(self):
        d = self.data
        xs, ys = [], []
        for s in d.series:
            if s.kind == "bar":
                xs += [-0.6, len(s.ys) - 0.4]
            else:
                xs += [x for x in s.xs if not d.logx or x > 0]
            for k, y in enumerate(s.ys):
                e = s.errs[k] if s.errs and k < len(s.errs) and s.errs[k] is not None else 0
                for v in (y - e, y + e, y):
                    if not d.logy or v > 0:
                        ys.append(v)
        if any(s.kind == "bar" for s in d.series) and not d.logy:
            ys.append(0.0)
        if not xs or not ys:
            return None
        x0, x1 = min(xs), max(xs)
        y0, y1 = min(ys), max(ys)
        if d.logx:
            x0, x1 = math.log10(x0), math.log10(x1)
        if d.logy:
            y0, y1 = math.log10(y0), math.log10(y1)
            if y1 - y0 < 1e-9:
                y0, y1 = y0 - 0.5, y1 + 0.5
            y0 = math.floor(y0 * 4) / 4 if y1 - y0 < 2 else math.floor(y0)
            y1 = math.ceil(y1 * 4) / 4 if y1 - y0 < 2 else math.ceil(y1)
        else:
            pad = (y1 - y0) * 0.08 or abs(y1) * 0.05 or 1.0
            y0, y1 = y0 - pad, y1 + pad
            if any(s.kind == "bar" for s in d.series) and min(ys) >= 0:
                y0 = 0.0
        if x1 - x0 < 1e-12:
            x0, x1 = x0 - 0.5, x1 + 0.5
        return x0, x1, y0, y1

    def paintEvent(self, e):
        t = self.theme
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(t.background))
        fm = QFontMetrics(self.font())
        muted = QColor(t.gutter_fg)
        if not self.data or not self.data.series:
            p.setPen(muted)
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.message)
            return
        d = self.data
        rng = self._ranges()
        if not rng:
            p.setPen(muted)
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "No positive values for a log axis")
            return
        x0, x1, y0, y1 = rng
        bar_mode = any(s.kind == "bar" for s in d.series)
        bottom_pad = 44 if not bar_mode else 64
        R = QRectF(70, 30 if d.title else 16, self.width() - 70 - 18, self.height() - (30 if d.title else 16) - bottom_pad)
        if R.width() < 40 or R.height() < 40:
            return

        def X(v):
            if d.logx and not bar_mode:
                v = math.log10(v) if v > 0 else x0
            return R.left() + (v - x0) / (x1 - x0) * R.width()

        def Y(v):
            if d.logy:
                v = math.log10(v) if v > 0 else y0
            return R.bottom() - (v - y0) / (y1 - y0) * R.height()

        # grid + ticks
        grid = QColor(t.foreground)
        grid.setAlpha(22)
        p.setFont(self.font())
        if d.logy:
            yt = [10 ** k for k in range(math.floor(y0), math.ceil(y1) + 1)]
            if sum(1 for v in yt if y0 <= math.log10(v) <= y1) < 3:
                yt = sorted({m * 10 ** k for k in range(math.floor(y0) - 1, math.ceil(y1) + 1) for m in (1, 2, 5)})
        else:
            yt = nice_ticks(y0, y1)
        for v in yt:
            yy = Y(v)
            if R.top() - 1 <= yy <= R.bottom() + 1:
                p.setPen(QPen(grid, 1))
                p.drawLine(QPointF(R.left(), yy), QPointF(R.right(), yy))
                p.setPen(muted)
                lab = tick_label(v)
                p.drawText(QRectF(0, yy - 8, R.left() - 8, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, lab)
        if not bar_mode:
            if d.logx:
                xt = [10 ** k for k in range(math.floor(x0), math.ceil(x1) + 1)]
            else:
                xt = nice_ticks(x0, x1, max(3, int(R.width() / 90)))
            for v in xt:
                xx = X(v)
                if R.left() - 1 <= xx <= R.right() + 1:
                    p.setPen(QPen(grid, 1))
                    p.drawLine(QPointF(xx, R.top()), QPointF(xx, R.bottom()))
                    p.setPen(muted)
                    p.drawText(QRectF(xx - 40, R.bottom() + 4, 80, 16), Qt.AlignmentFlag.AlignHCenter, tick_label(v))
        # axes frame
        p.setPen(QPen(QColor(t.ruler), 1))
        p.drawRect(R)
        # labels
        p.setPen(muted)
        if d.xlabel:
            p.drawText(QRectF(R.left(), self.height() - 20, R.width(), 18), Qt.AlignmentFlag.AlignHCenter, d.xlabel)
        if d.ylabel:
            p.save()
            p.translate(14, R.center().y())
            p.rotate(-90)
            p.drawText(QRectF(-R.height() / 2, -9, R.height(), 18), Qt.AlignmentFlag.AlignHCenter,
                       fm.elidedText(d.ylabel, Qt.TextElideMode.ElideRight, int(R.height())))
            p.restore()
        if d.title:
            f = QFont(self.font())
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor(t.foreground))
            p.drawText(QRectF(R.left(), 4, R.width(), 20), Qt.AlignmentFlag.AlignLeft, d.title)
            p.setFont(self.font())

        colors = self.palette_colors()
        self._pts = []
        p.save()
        p.setClipRect(R.adjusted(-2, -2, 2, 2))
        nbar = sum(1 for s in d.series if s.kind == "bar")
        bi = 0
        for si, s in enumerate(d.series):
            col = colors[si % len(colors)]
            errc = QColor(col)
            errc.setAlpha(150)
            if s.kind == "bar":
                n = len(s.ys)
                w = R.width() / max(1, n) * 0.7 / max(1, nbar)
                for k, y in enumerate(s.ys):
                    cx = X(k) + (bi - (nbar - 1) / 2) * w
                    top = Y(y) if (not d.logy or y > 0) else R.bottom()
                    base = Y(10 ** y0) if d.logy else Y(max(y0, 0.0))
                    rect = QRectF(cx - w / 2, min(top, base), w, abs(base - top))
                    fill = QColor(col)
                    fill.setAlpha(200)
                    path = QPainterPath()
                    path.addRoundedRect(rect, 3, 3)
                    p.fillPath(path, fill)
                    if s.errs and k < len(s.errs) and s.errs[k]:
                        self._errbar(p, cx, y, s.errs[k], Y, errc, d.logy)
                    self._pts.append((QPointF(cx, top), si, s.categories[k] if s.categories else k, y,
                                      s.errs[k] if s.errs and k < len(s.errs) else None))
                bi += 1
                continue
            pen = QPen(col, 2)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            if s.kind == "step" and len(s.xs) == len(s.ys) + 1:
                path = QPainterPath()
                started = False
                for k, y in enumerate(s.ys):
                    if (d.logy and y <= 0) or (d.logx and s.xs[k] <= 0):
                        started = False
                        continue
                    xa, xb, yy = X(s.xs[k]), X(s.xs[k + 1]), Y(y)
                    if not started:
                        path.moveTo(xa, yy)
                        started = True
                    else:
                        path.lineTo(xa, yy)
                    path.lineTo(xb, yy)
                    xm = math.sqrt(s.xs[k] * s.xs[k + 1]) if d.logx and s.xs[k] > 0 else (s.xs[k] + s.xs[k + 1]) / 2
                    if s.errs and k < len(s.errs) and s.errs[k]:
                        self._errbar(p, X(xm), y, s.errs[k], Y, errc, d.logy)
                        p.setPen(pen)
                    self._pts.append((QPointF(X(xm), yy), si, xm, y, s.errs[k] if s.errs and k < len(s.errs) else None))
                p.setPen(pen)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(path)
                continue
            pts = [(x, y, (s.errs[k] if s.errs and k < len(s.errs) else None)) for k, (x, y) in enumerate(zip(s.xs, s.ys))
                   if (not d.logx or x > 0) and (not d.logy or y > 0)]
            if s.kind != "points" and len(pts) > 1:
                path = QPainterPath(QPointF(X(pts[0][0]), Y(pts[0][1])))
                for x, y, _ in pts[1:]:
                    path.lineTo(X(x), Y(y))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(path)
            for x, y, er in pts:
                if er:
                    self._errbar(p, X(x), y, er, Y, errc, d.logy)
                if len(pts) <= 80 or s.kind == "points":
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(col)
                    p.drawEllipse(QPointF(X(x), Y(y)), 3.2, 3.2)
                self._pts.append((QPointF(X(x), Y(y)), si, x, y, er))
            p.setBrush(Qt.BrushStyle.NoBrush)
        p.restore()

        # bar category labels
        if bar_mode:
            s0 = next(s for s in d.series if s.kind == "bar")
            if s0.categories:
                p.setPen(muted)
                n = len(s0.categories)
                for k, lab in enumerate(s0.categories):
                    cx = X(k)
                    p.save()
                    p.translate(cx, R.bottom() + 6)
                    if n > 6:
                        p.rotate(35)
                        p.drawText(QRectF(0, -2, 120, 16), Qt.AlignmentFlag.AlignLeft, str(lab))
                    else:
                        p.drawText(QRectF(-60, 0, 120, 16), Qt.AlignmentFlag.AlignHCenter, str(lab))
                    p.restore()

        # legend
        if len(d.series) > 1 or (d.series and not bar_mode):
            lw = max(fm.horizontalAdvance(s.label) for s in d.series) + 30
            lh = fm.height() + 4
            box = QRectF(R.right() - lw - 8, R.top() + 8, lw, lh * len(d.series) + 6)
            bg = QColor(t.panel_bg)
            bg.setAlpha(225)
            path = QPainterPath()
            path.addRoundedRect(box, 6, 6)
            p.fillPath(path, bg)
            for k, s in enumerate(d.series):
                yy = box.top() + 3 + k * lh + lh / 2
                p.setPen(QPen(colors[k % len(colors)], 3))
                p.drawLine(QPointF(box.left() + 8, yy), QPointF(box.left() + 20, yy))
                p.setPen(QColor(t.foreground))
                p.drawText(QRectF(box.left() + 25, yy - lh / 2, lw - 28, lh), Qt.AlignmentFlag.AlignVCenter, s.label)

        # hover read-out
        if self.hover is not None and self.hover < len(self._pts):
            pt, si, x, y, er = self._pts[self.hover]
            col = colors[si % len(colors)]
            p.setPen(QPen(col, 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(pt.x(), R.top()), QPointF(pt.x(), R.bottom()))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            p.drawEllipse(pt, 5, 5)
            xs = x if isinstance(x, str) else fmt_num(x)
            txt = f"{d.series[si].label}\n{d.xlabel or 'x'}: {xs}\nvalue: {fmt_num(y)}" + (f" ± {fmt_num(er)}" if er else "")
            lines = txt.split("\n")
            w = max(fm.horizontalAdvance(l) for l in lines) + 16
            h = fm.height() * len(lines) + 10
            bx = pt.x() + 12 if pt.x() + 12 + w < self.width() else pt.x() - 12 - w
            by = max(4, min(pt.y() - h / 2, self.height() - h - 4))
            box = QRectF(bx, by, w, h)
            path = QPainterPath()
            path.addRoundedRect(box, 6, 6)
            p.fillPath(path, QColor(t.panel_bg))
            p.setPen(QPen(col, 1))
            p.drawPath(path)
            p.setPen(QColor(t.foreground))
            for k, l in enumerate(lines):
                p.drawText(QRectF(bx + 8, by + 5 + k * fm.height(), w - 16, fm.height()), Qt.AlignmentFlag.AlignVCenter, l)

    def _errbar(self, p, xx, y, er, Y, col, logy):
        lo, hi = y - er, y + er
        if logy and lo <= 0:
            lo = y * 0.5
        p.setPen(QPen(col, 1.2))
        p.drawLine(QPointF(xx, Y(lo)), QPointF(xx, Y(hi)))
        p.drawLine(QPointF(xx - 3, Y(lo)), QPointF(xx + 3, Y(lo)))
        p.drawLine(QPointF(xx - 3, Y(hi)), QPointF(xx + 3, Y(hi)))

    def mouseMoveEvent(self, e):
        if not self._pts:
            return
        pos = e.position()
        best, bd = None, 1e18
        for k, (pt, *_r) in enumerate(self._pts):
            dd = (pt.x() - pos.x()) ** 2 + (pt.y() - pos.y()) ** 2 * 0.25
            if dd < bd:
                best, bd = k, dd
        new = best if bd < 60 ** 2 else None
        if new != self.hover:
            self.hover = new
            self.update()

    def leaveEvent(self, e):
        self.hover = None
        self.update()
