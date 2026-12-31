"""Source-resolution brush with independent zoom, pan and sparse undo."""
import cv2
import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QWidget

from .data import COLORS, bearing_overlay, blend


def qimage(rgb):
    h, w = rgb.shape[:2]
    return QImage(rgb.data, w, h, rgb.strides[0], QImage.Format.Format_RGB888).copy()


class Canvas(QWidget):
    changed = Signal()
    picked = Signal(int, int)
    zoomed = Signal(float)
    inspected = Signal(int, int)
    painting = Signal()

    def __init__(self):
        super().__init__()
        self.setMouseTracking(True)
        self.setMinimumSize(240, 180)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.doc = None
        self.image = QImage()
        self.overlay_mask = None
        self.scale = 1.0
        self.origin = QPointF()
        self.fitted = True
        self.diameter = 13
        self.category = 1
        self.tool = "Brush"
        self.cursor_pos = self.drag = self.last = None
        self.history, self.future = [], []

    def attach(self, doc):
        self.doc = doc
        self.last = self.drag = None
        self.history.clear()
        self.future.clear()
        self.annotations()
        self.fit()

    def show_rgb(self, pixels):
        self.image = qimage(pixels)
        self.update()

    def annotation_pixels(self, ys=slice(None), xs=slice(None)):
        labels, invalid, geo = self.doc.layers[:, ys, xs]
        mask = labels.copy()
        mask[(geo != 0) & ((labels == 0) | (labels == 4))] = 8
        mask[invalid != 0] = 6
        if self.doc.outside is not None:
            mask[self.doc.outside[ys, xs]] = 6
        return blend(self.doc.rgb[ys, xs], mask, 0.82)

    def annotations(self):
        self.show_rgb(self.annotation_pixels())

    def fit(self):
        if not self.doc:
            return
        h, w = self.doc.rgb.shape[:2]
        self.scale = min((self.width() - 32) / w, (self.height() - 32) / h)
        self.origin = QPointF((self.width() - w * self.scale) / 2,
                              (self.height() - h * self.scale) / 2)
        self.fitted = True
        self.zoomed.emit(self.scale)
        self.update()

    def resizeEvent(self, event):
        if self.fitted:
            self.fit()

    def zoom(self, factor, anchor=None):
        if not self.doc:
            return
        if anchor is None:
            anchor = QPointF(self.rect().center())
        point = (anchor - self.origin) / self.scale
        self.scale = max(0.001, min(self.scale * factor, 80.0))
        self.origin = anchor - point * self.scale
        self.fitted = False
        self.zoomed.emit(self.scale)
        self.update()

    def wheelEvent(self, event):
        self.zoom(1.2 ** (event.angleDelta().y() / 120), event.position())

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#15212e"))
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, self.scale < 1)
        painter.save()
        painter.translate(self.origin)
        painter.scale(self.scale, self.scale)
        painter.drawImage(QPointF(), self.image)
        painter.restore()
        if self.cursor_pos is not None and self.tool in ("Brush", "Eraser") and self.drag is None:
            radius = self.diameter * self.scale / 2
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(QPen(QColor("#132031"), 3))
            painter.drawEllipse(self.cursor_pos, radius, radius)
            color = "#ffffff" if self.tool == "Eraser" else COLORS[self.category]
            painter.setPen(QPen(QColor(color), 1.6))
            painter.drawEllipse(self.cursor_pos, radius, radius)
        painter.end()

    def pixel(self, pos):
        p = (pos - self.origin) / self.scale
        if 0 <= p.x() < self.image.width() and 0 <= p.y() < self.image.height():
            return int(p.x()), int(p.y())

    def leaveEvent(self, event):
        self.cursor_pos = None
        self.update()

    def mousePressEvent(self, event):
        if not self.doc or self.last is not None:
            return
        if event.button() in (Qt.MouseButton.MiddleButton, Qt.MouseButton.RightButton) or self.tool == "Pan":
            self.drag = event.position()
            return
        point = self.pixel(event.position())
        if point is None:
            return
        if self.tool == "Pick":
            self.picked.emit(*point)
            return
        self.erasing_area = self.overlay_mask is not None and self.tool == "Eraser"
        if self.erasing_area:
            # Persist a veto in the independent exclusion layer, not in display pixels.
            self.layer, self.value = 1, 1
        else:
            self.painting.emit()
            self.layer = {6: 1, 8: 2}.get(self.category, 0)
            self.value = 0 if self.tool == "Eraser" else (1 if self.layer else self.category)
        self.before = self.doc.layers[self.layer].copy()
        self.last = point
        self.stroke(point)

    def stroke(self, point):
        arr = self.doc.layers[self.layer]
        # OpenCV rounds odd thicknesses up. Use the even diameter between
        # the two outermost pixel centers for an odd-width footprint.
        thickness = max(1, self.diameter - self.diameter % 2)
        cv2.line(arr, self.last, point, self.value, thickness)
        r = thickness // 2 + 2
        x0, y0 = self.last
        x1, y1 = point
        left, top = max(0, min(x0, x1) - r), max(0, min(y0, y1) - r)
        ys = slice(top, max(y0, y1) + r)
        xs = slice(left, max(x0, x1) + r)
        # Only rebuild the changed patch while dragging on a large image.
        if self.erasing_area:
            patch = bearing_overlay(self.doc.rgb[ys, xs], self.overlay_mask[ys, xs],
                                    self.doc.layers[:, ys, xs], self.overlay_opacity)
        else:
            patch = self.annotation_pixels(ys, xs)
        painter = QPainter(self.image)
        painter.drawImage(left, top, qimage(patch))
        painter.end()
        self.last = point
        self.update()

    def mouseMoveEvent(self, event):
        self.cursor_pos = event.position()
        point = self.pixel(self.cursor_pos)
        if self.drag is not None:
            self.origin += self.cursor_pos - self.drag
            self.drag = self.cursor_pos
            self.fitted = False
        elif point is not None:
            self.inspected.emit(*point)
            if self.last is not None:
                self.stroke(point)
        self.update()

    def mouseReleaseEvent(self, event):
        self.drag = None
        if self.last is None:
            return
        point = self.pixel(event.position())
        if point is not None:
            self.stroke(point)
        self.last = None
        arr = self.doc.layers[self.layer]
        idx = np.flatnonzero(self.before != arr)
        self.record(self.layer, idx, self.before.flat[idx], self.value)
        del self.before

    def record(self, layer, idx, before, value):
        if idx.size:
            self.history.append((layer, idx, before, value))
            self.history = self.history[-50:]
            self.future.clear()
            self.doc.dirty = True
            self.changed.emit()

    def copy_texture(self):
        """Add class 4 strokes without replacing any existing geometry or labels."""
        labels, _, geometry = self.doc.layers
        idx = np.flatnonzero((labels == 4) & (geometry == 0))
        before = geometry.flat[idx]
        geometry.flat[idx] = 1
        self.record(2, idx, before, 1)

    def undo(self, redo=False):
        source, dest = (self.future, self.history) if redo else (self.history, self.future)
        if not source or self.last is not None or not self.doc or not self.isEnabled():
            return
        layer, idx, before, value = source.pop()
        self.doc.layers[layer].flat[idx] = value if redo else before
        dest.append((layer, idx, before, value))
        self.doc.dirty = True
        self.changed.emit()
