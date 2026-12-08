"""Original fine-stroke minimalist vector icons painted purely with PySide6 QPainter."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QIcon, QPainter, QPainterPath, QPen, QPixmap


def _draw_icon(painter: QPainter, name: str, color: QColor) -> None:
    """Draw a crisp 1.35px fine-stroke icon in a normalized 24x24 coordinate space."""
    pen = QPen(color, 1.35, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)

    if name == "home":
        path = QPainterPath()
        path.moveTo(4.0, 10.6)
        path.lineTo(12.0, 4.0)
        path.lineTo(20.0, 10.6)
        path.lineTo(20.0, 18.8)
        path.cubicTo(20.0, 19.6, 19.4, 20.0, 18.6, 20.0)
        path.lineTo(14.6, 20.0)
        path.lineTo(14.6, 14.2)
        path.cubicTo(14.6, 13.6, 14.2, 13.2, 13.6, 13.2)
        path.lineTo(10.4, 13.2)
        path.cubicTo(9.8, 13.2, 9.4, 13.6, 9.4, 14.2)
        path.lineTo(9.4, 20.0)
        path.lineTo(5.4, 20.0)
        path.cubicTo(4.6, 20.0, 4.0, 19.6, 4.0, 18.8)
        path.closeSubpath()
        painter.drawPath(path)

    elif name == "settings":
        # Fine minimalist gear icon
        cx, cy = 12.0, 12.0
        r_outer, r_inner = 8.8, 6.6
        teeth = 8
        path = QPainterPath()
        pts = []
        for i in range(teeth * 4):
            angle = (i * 2 * math.pi) / (teeth * 4) - math.pi / 2
            mod = i % 4
            r = r_outer if mod in (0, 1) else r_inner
            pts.append(QPointF(cx + r * math.cos(angle), cy + r * math.sin(angle)))
        path.moveTo(pts[0])
        for pt in pts[1:]:
            path.lineTo(pt)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawEllipse(QPointF(cx, cy), 3.1, 3.1)

    elif name == "edit":
        path = QPainterPath()
        path.moveTo(4.2, 19.8)
        path.lineTo(5.5, 15.2)
        path.lineTo(15.8, 4.9)
        path.cubicTo(16.6, 4.1, 17.8, 4.1, 18.6, 4.9)
        path.lineTo(19.1, 5.4)
        path.cubicTo(19.9, 6.2, 19.9, 7.4, 19.1, 8.2)
        path.lineTo(8.8, 18.5)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawLine(QPointF(14.0, 6.7), QPointF(17.3, 10.0))

    elif name == "people":
        painter.drawEllipse(QPointF(9.5, 8.2), 3.1, 3.1)
        path = QPainterPath()
        path.moveTo(4.0, 19.2)
        path.cubicTo(4.0, 15.2, 6.3, 13.8, 9.5, 13.8)
        path.cubicTo(12.7, 13.8, 15.0, 15.2, 15.0, 19.2)
        painter.drawPath(path)
        painter.drawEllipse(QPointF(16.4, 9.1), 2.3, 2.3)
        path2 = QPainterPath()
        path2.moveTo(16.2, 14.1)
        path2.cubicTo(18.6, 14.3, 20.2, 15.7, 20.2, 18.8)
        painter.drawPath(path2)

    elif name == "book":
        # Clean vertical bookshelf (3 slim books, one slightly tilted)
        painter.drawRoundedRect(QRectF(4.6, 4.6, 3.4, 14.8), 1.0, 1.0)
        painter.drawRoundedRect(QRectF(9.8, 4.6, 3.4, 14.8), 1.0, 1.0)
        path = QPainterPath()
        path.moveTo(15.2, 5.2)
        path.lineTo(18.3, 4.6)
        path.lineTo(20.2, 18.8)
        path.lineTo(17.1, 19.4)
        path.closeSubpath()
        painter.drawPath(path)

    elif name == "bot":
        # Clean minimalist robot head
        painter.drawLine(QPointF(12.0, 4.2), QPointF(12.0, 7.0))
        painter.drawEllipse(QPointF(12.0, 3.5), 1.1, 1.1)
        painter.drawRoundedRect(QRectF(4.6, 7.2, 14.8, 11.8), 4.0, 4.0)
        painter.drawLine(QPointF(3.0, 11.4), QPointF(4.6, 11.4))
        painter.drawLine(QPointF(3.0, 14.6), QPointF(4.6, 14.6))
        painter.drawLine(QPointF(19.4, 11.4), QPointF(21.0, 11.4))
        painter.drawLine(QPointF(19.4, 14.6), QPointF(21.0, 14.6))
        painter.setBrush(color)
        painter.drawEllipse(QPointF(9.3, 12.2), 1.1, 1.1)
        painter.drawEllipse(QPointF(14.7, 12.2), 1.1, 1.1)
        painter.setBrush(Qt.NoBrush)
        painter.drawLine(QPointF(9.2, 15.8), QPointF(14.8, 15.8))

    elif name == "chat":
        # Clean rounded speech bubble with 2 minimalist message lines
        path = QPainterPath()
        path.moveTo(5.6, 17.0)
        path.cubicTo(4.1, 16.0, 3.5, 14.2, 3.5, 11.8)
        path.cubicTo(3.5, 7.3, 7.2, 4.2, 12.0, 4.2)
        path.cubicTo(16.8, 4.2, 20.5, 7.3, 20.5, 11.8)
        path.cubicTo(20.5, 16.2, 16.8, 19.2, 12.0, 19.2)
        path.cubicTo(10.6, 19.2, 9.2, 18.9, 8.1, 18.4)
        path.lineTo(4.4, 19.8)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawLine(QPointF(8.6, 10.6), QPointF(15.4, 10.6))
        painter.drawLine(QPointF(8.6, 13.6), QPointF(13.2, 13.6))

    elif name == "theme":
        # Half-contrast sun icon matching WinUI 3 dark/light toggle
        cx, cy = 12.0, 12.0
        painter.drawEllipse(QPointF(cx, cy), 4.8, 4.8)
        half = QPainterPath()
        half.moveTo(cx, cy - 4.8)
        half.arcTo(QRectF(cx - 4.8, cy - 4.8, 9.6, 9.6), 90, -180)
        half.closeSubpath()
        painter.setBrush(color)
        painter.drawPath(half)
        painter.setBrush(Qt.NoBrush)
        for i in range(8):
            ang = i * math.pi / 4.0
            x1 = cx + 7.2 * math.cos(ang)
            y1 = cy + 7.2 * math.sin(ang)
            x2 = cx + 9.0 * math.cos(ang)
            y2 = cy + 9.0 * math.sin(ang)
            painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))

    elif name == "play":
        # Crisp hollow triangle stroke
        path = QPainterPath()
        path.moveTo(7.4, 5.2)
        path.lineTo(18.6, 12.0)
        path.lineTo(7.4, 18.8)
        path.closeSubpath()
        painter.drawPath(path)

    elif name == "pause":
        # Two crisp hollow vertical bars
        painter.drawRoundedRect(QRectF(6.6, 5.4, 3.6, 13.2), 1.0, 1.0)
        painter.drawRoundedRect(QRectF(13.8, 5.4, 3.6, 13.2), 1.0, 1.0)

    elif name == "sync":
        painter.drawArc(QRectF(4.8, 4.8, 14.4, 14.4), 35 * 16, 140 * 16)
        painter.drawArc(QRectF(4.8, 4.8, 14.4, 14.4), 215 * 16, 140 * 16)
        painter.drawLine(QPointF(17.4, 5.8), QPointF(18.0, 9.0))
        painter.drawLine(QPointF(14.8, 8.6), QPointF(18.0, 9.0))
        painter.drawLine(QPointF(6.6, 18.2), QPointF(6.0, 15.0))
        painter.drawLine(QPointF(9.2, 15.4), QPointF(6.0, 15.0))

    elif name in ("view", "eye"):
        path = QPainterPath()
        path.moveTo(2.8, 12.0)
        path.quadTo(12.0, 4.8, 21.2, 12.0)
        path.quadTo(12.0, 19.2, 2.8, 12.0)
        painter.drawPath(path)
        painter.drawEllipse(QPointF(12.0, 12.0), 2.6, 2.6)

    elif name in ("hide", "eye_off"):
        path = QPainterPath()
        path.moveTo(3.2, 12.0)
        path.quadTo(12.0, 5.2, 20.8, 12.0)
        path.quadTo(12.0, 18.8, 3.2, 12.0)
        painter.drawPath(path)
        painter.drawLine(QPointF(4.4, 19.2), QPointF(19.6, 4.8))

    elif name == "pin":
        # Tilted minimalist pushpin
        path = QPainterPath()
        path.moveTo(14.6, 4.2)
        path.lineTo(19.8, 9.4)
        path.lineTo(17.6, 10.6)
        path.lineTo(14.4, 13.8)
        path.lineTo(15.2, 16.4)
        path.lineTo(7.6, 8.8)
        path.lineTo(10.2, 9.6)
        path.lineTo(13.4, 6.4)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawLine(QPointF(11.4, 12.6), QPointF(4.8, 19.2))

    elif name == "document":
        path = QPainterPath()
        path.moveTo(6.2, 3.8)
        path.lineTo(14.0, 3.8)
        path.lineTo(18.0, 7.8)
        path.lineTo(18.0, 20.2)
        path.lineTo(6.2, 20.2)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawLine(QPointF(14.0, 3.8), QPointF(14.0, 7.8))
        painter.drawLine(QPointF(14.0, 7.8), QPointF(18.0, 7.8))
        painter.drawLine(QPointF(9.0, 12.4), QPointF(15.2, 12.4))
        painter.drawLine(QPointF(9.0, 15.8), QPointF(13.8, 15.8))

    elif name == "delete":
        painter.drawLine(QPointF(4.8, 7.0), QPointF(19.2, 7.0))
        painter.drawLine(QPointF(9.2, 4.4), QPointF(14.8, 4.4))
        painter.drawRoundedRect(QRectF(6.6, 7.0, 10.8, 12.8), 1.8, 1.8)
        painter.drawLine(QPointF(10.0, 10.4), QPointF(10.0, 16.4))
        painter.drawLine(QPointF(14.0, 10.4), QPointF(14.0, 16.4))

    elif name == "save":
        path = QPainterPath()
        path.moveTo(5.2, 4.6)
        path.lineTo(15.4, 4.6)
        path.lineTo(19.4, 8.6)
        path.lineTo(19.4, 18.4)
        path.cubicTo(19.4, 19.0, 19.0, 19.4, 18.4, 19.4)
        path.lineTo(5.6, 19.4)
        path.cubicTo(5.0, 19.4, 4.6, 19.0, 4.6, 18.4)
        path.lineTo(4.6, 5.6)
        path.cubicTo(4.6, 5.0, 5.0, 4.6, 5.6, 4.6)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawRoundedRect(QRectF(8.2, 4.6, 6.2, 4.8), 0.8, 0.8)
        painter.drawRoundedRect(QRectF(7.6, 13.0, 8.8, 6.4), 1.0, 1.0)

    elif name == "add":
        painter.drawLine(QPointF(12.0, 5.2), QPointF(12.0, 18.8))
        painter.drawLine(QPointF(5.2, 12.0), QPointF(18.8, 12.0))

    elif name == "folder":
        path = QPainterPath()
        path.moveTo(4.0, 6.2)
        path.lineTo(9.8, 6.2)
        path.lineTo(11.6, 8.2)
        path.lineTo(20.0, 8.2)
        path.lineTo(20.0, 18.6)
        path.lineTo(4.0, 18.6)
        path.closeSubpath()
        painter.drawPath(path)

    elif name == "search":
        painter.drawEllipse(QPointF(10.6, 10.6), 5.6, 5.6)
        painter.drawLine(QPointF(14.8, 14.8), QPointF(19.4, 19.4))

    elif name == "photo":
        painter.drawRoundedRect(QRectF(4.0, 5.2, 16.0, 13.6), 2.0, 2.0)
        painter.drawEllipse(QPointF(8.6, 9.5), 1.3, 1.3)
        path = QPainterPath()
        path.moveTo(4.4, 16.4)
        path.lineTo(9.6, 12.2)
        path.lineTo(13.2, 15.0)
        path.lineTo(16.0, 12.8)
        path.lineTo(19.6, 16.0)
        painter.drawPath(path)

    elif name in ("cancel", "close"):
        painter.drawLine(QPointF(6.8, 6.8), QPointF(17.2, 17.2))
        painter.drawLine(QPointF(17.2, 6.8), QPointF(6.8, 17.2))

    elif name == "check":
        path = QPainterPath()
        path.moveTo(5.2, 12.4)
        path.lineTo(10.0, 17.0)
        path.lineTo(18.8, 7.4)
        painter.drawPath(path)

    elif name == "info":
        painter.drawEllipse(QPointF(12.0, 12.0), 8.2, 8.2)
        painter.drawLine(QPointF(12.0, 11.0), QPointF(12.0, 16.2))
        painter.setBrush(color)
        painter.drawEllipse(QPointF(12.0, 8.0), 0.9, 0.9)

    elif name == "warning":
        path = QPainterPath()
        path.moveTo(12.0, 4.2)
        path.lineTo(20.2, 18.8)
        path.lineTo(3.8, 18.8)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawLine(QPointF(12.0, 9.6), QPointF(12.0, 13.8))
        painter.setBrush(color)
        painter.drawEllipse(QPointF(12.0, 16.3), 0.85, 0.85)


from collections import OrderedDict

_PIXMAP_CACHE: OrderedDict[tuple[str, str, int, int], QPixmap] = OrderedDict()
_PIXMAP_CACHE_MAX = 256


def make_pixmap(name: str, color: str, size: int = 18, dpr: float | None = None) -> QPixmap:
    """Render a HiDPI crisp pixmap for a named vector icon with bounded LRU cache."""
    if dpr is None:
        scr = QGuiApplication.primaryScreen()
        dpr = float(scr.devicePixelRatio()) if scr is not None else 2.0
    eff_dpr = max(2.0, float(dpr))
    safe_size = max(1, int(size))
    cache_key = (str(name), str(color), safe_size, int(round(eff_dpr * 100)))
    cached = _PIXMAP_CACHE.get(cache_key)
    if cached is not None and not cached.isNull():
        _PIXMAP_CACHE.move_to_end(cache_key)
        return cached

    px_size = max(12, int(round(safe_size * eff_dpr)))
    pm = QPixmap(px_size, px_size)
    pm.fill(Qt.transparent)
    pm.setDevicePixelRatio(eff_dpr)

    painter = QPainter(pm)
    if painter.isActive():
        try:
            painter.setRenderHint(QPainter.Antialiasing, True)
            scale = safe_size / 24.0
            painter.scale(scale, scale)
            # Slightly expand visual fill around canvas center (12, 12) for crisp legibility at 16px
            painter.translate(12.0, 12.0)
            painter.scale(1.10, 1.10)
            painter.translate(-12.0, -12.0)
            _draw_icon(painter, name, QColor(color))
        finally:
            painter.end()

    _PIXMAP_CACHE[cache_key] = pm
    if len(_PIXMAP_CACHE) > _PIXMAP_CACHE_MAX:
        _PIXMAP_CACHE.popitem(last=False)
    return pm


def make_icon(
    name: str,
    color: str,
    size: int = 16,
    dpr: float | None = None,
) -> QIcon:
    """Render a QIcon for a named vector icon."""
    return QIcon(make_pixmap(name, color, size=size, dpr=dpr))
