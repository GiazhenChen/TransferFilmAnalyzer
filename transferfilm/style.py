"""Small reusable widgets for the desktop workbench."""
import numpy as np
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap, QIcon
from PySide6.QtWidgets import QLabel, QWidget, QPushButton, QHBoxLayout, QVBoxLayout


def label(text, role=""):
    item = QLabel(text)
    item.setProperty("role", role)
    return item


def button(text, action, role="", tip=""):
    item = QPushButton(text)
    item.setProperty("role", role)
    item.setCursor(Qt.CursorShape.PointingHandCursor)
    item.clicked.connect(lambda: action())
    if tip:
        item.setToolTip(tip)
    return item


def box(horizontal=False, margin=0, spacing=7):
    widget = QWidget()
    layout = QHBoxLayout(widget) if horizontal else QVBoxLayout(widget)
    layout.setContentsMargins(margin, margin, margin, margin)
    layout.setSpacing(spacing)
    return widget, layout


def row(*widgets, spacing=6):
    widget, layout = box(True, spacing=spacing)
    for item in widgets:
        if item is None:
            layout.addStretch()
        else:
            layout.addWidget(item)
    return widget


def swatch(color):
    pixmap = QPixmap(16, 16)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(color))
    painter.drawRoundedRect(QRectF(1, 1, 14, 14), 4, 4)
    painter.end()
    return QIcon(pixmap)


def logo():
    image = QPixmap(72, 72)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#0b887e"))
    p.drawRoundedRect(0, 0, 72, 72, 16, 16)
    pen = QPen(QColor("#f0ffff"), 5)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    for y in (16, 31, 46):
        p.drawLine(QPointF(14, y + 5), QPointF(36, y + 12))
        p.drawLine(QPointF(36, y + 12), QPointF(58, y + 5))
    p.end()
    return QIcon(image)


class Histogram(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(58)
        self.bins = np.zeros(256)
        self.cutoff = 128
        self.setToolTip("Original brightness inside the valid area (square-root height)")

    def load(self, gray):
        counts = np.sqrt(np.bincount(gray.ravel(), minlength=256))
        self.bins = counts / max(1, counts.max())
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#eef3f7"))
        dx = self.width() / 256
        for i, value in enumerate(self.bins):
            height = value * 46
            color = "#0b9385" if i < self.cutoff else "#94a6b9"
            painter.fillRect(QRectF(i * dx, 49 - height, dx + 0.7, height), QColor(color))
            painter.fillRect(QRectF(i * dx, 51, dx + 1, 7), QColor(i, i, i))
        painter.setPen(QPen(QColor("#172539"), 2))
        painter.drawLine(int(self.cutoff * dx), 0, int(self.cutoff * dx), 58)
        painter.end()


STYLE = """
QWidget {color:#203348; font-size:13px;}
QMainWindow, QWidget#root {background:#e1e7ed;}
QFrame#panel, QWidget#panel, QWidget#header {background:#ffffff;}
QWidget#bar {background:#f4f7fa;}
QLabel[role="brand"] {font-size:18px; font-weight:700; color:#162e42;}
QLabel[role="title"] {font-size:14px; font-weight:650;}
QLabel[role="muted"] {color:#627589; font-size:12px;}
QLabel[role="tag"] {color:#08746c; background:#e0f5ef; padding:4px 8px; border-radius:5px; font-weight:600;}
QPushButton, QComboBox {border:1px solid #d3dde6; background:white;
    border-radius:5px; padding:6px 9px; min-height:16px;}
QPushButton:hover, QComboBox:hover {background:#eef6f8; border-color:#96b5bc;}
QPushButton:checked {background:#dcf5ef; color:#006e65; border-color:#28a395;}
QPushButton[role="primary"] {background:#087e74; color:white; border-color:#087e74; font-weight:600;}
QPushButton[role="primary"]:hover {background:#06675f;}
QPushButton[role="flat"] {border:none; background:transparent; color:#486175; padding:5px 7px;}
QPushButton[role="flat"]:hover {background:#e5ebf1;}
QPushButton:disabled, QPushButton[role="primary"]:disabled {background:#eff3f6; color:#98a7b6; border-color:#e3e9ee;}
QPushButton[role="class"] {text-align:left; padding:4px 7px; border-color:transparent;}
QPushButton[role="class"]:checked {border-color:#91cbc3;}
QComboBox {padding-right:19px;}
QSpinBox {min-width:72px; min-height:27px;}
QListWidget {background:white; border:none; outline:none;}
QListWidget::item {border:1px solid transparent; border-radius:5px; padding:8px 4px;}
QListWidget::item:selected {background:#e4f5f2; color:#086d67; border-color:#aeddd7;}
QSlider::groove:horizontal {height:5px; background:#d9e2ea; border-radius:2px;}
QSlider::sub-page:horizontal {background:#13887c; border-radius:2px;}
QSlider::handle:horizontal {width:13px; margin:-4px 0; border-radius:6px; background:#087e74;}
QTabBar::tab {background:#edf2f6; color:#53667a; padding:8px 6px; border-bottom:2px solid transparent;}
QTabBar::tab:selected {color:#07796f; font-weight:600; border-bottom:2px solid #088678; background:#e8f7f4;}
QTableWidget {border:none; background:white; alternate-background-color:#f5f8fb;
    selection-background-color:#d8efe9; selection-color:#142c3d; font-size:12px;}
QHeaderView::section {background:#edf2f6; color:#52687d; border:none; padding:5px; font-size:12px; font-weight:600;}
QScrollArea {border:none; background:white;}
QStatusBar {background:#f3f6f9; color:#52687d;}
QSplitter::handle {background:#dbe3ea;}
QToolTip {color:white; background:#15212e; padding:4px;}
"""
