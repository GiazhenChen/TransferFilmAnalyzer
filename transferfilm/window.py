"""Controller for the interactive microscopy workbench."""
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import Qt, QSignalBlocker, QThread, QTimer
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QFileDialog, QListWidgetItem, QMainWindow, QMessageBox, QTableWidgetItem,
)

from .analysis import areas, brightness, classify, dark_mask
from .canvas import qimage
from .data import Document, LUT, bearing_overlay, demo
from .export import export
from .layout import Layout
from .model import train, predict
from .style import swatch


class Worker(QThread):
    def __init__(self, parent, doc, model):
        super().__init__(parent)
        self.doc, self.model = doc, model
        self.error = None

    def run(self):
        try:
            if self.model is None:
                self.model = train(self.doc)
            self.raw = predict(self.model, self.doc)
        except Exception as exc:
            self.error = str(exc)


class Window(QMainWindow, Layout):
    def __init__(self):
        super().__init__()
        self.docs = []
        self.doc = self.model = self.mask = self.raw = self.job = None
        self.setup()
        self.timer = QTimer(self, singleShot=True, interval=45)
        self.timer.timeout.connect(self.refresh)
        self.select(-1)

    @property
    def dark(self):
        return self.method.currentIndex() == 0

    def warn(self, message):
        QMessageBox.warning(self, "TransferFilmAnalyzer", str(message))

    def open_files(self):
        if self.job:
            return
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Open original images", "", "Microscopy images (*.png *.jpg *.jpeg *.tif *.tiff)")
        self.import_paths(paths)

    def dragEnterEvent(self, event):
        if not self.job and event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        if not self.job:
            self.import_paths([url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()])

    def import_paths(self, paths):
        first = None
        for path in paths:
            try:
                index = next((i for i, d in enumerate(self.docs) if d.path == Path(path).resolve()), None)
                if index is None:
                    index = self.add(Document.open(path))
                if first is None:
                    first = index
            except Exception as exc:
                self.warn(f"{path}\n{exc}")
        if first is not None:
            self.images.setCurrentRow(first)

    def open_demo(self):
        index = next((i for i, d in enumerate(self.docs) if d.synthetic), None)
        self.images.setCurrentRow(self.add(demo()) if index is None else index)

    def add(self, doc):
        thumbnail = qimage(doc.rgb).scaled(92, 84, Qt.AspectRatioMode.KeepAspectRatio,
                                          Qt.TransformationMode.SmoothTransformation)
        item = QListWidgetItem(QIcon(QPixmap.fromImage(thumbnail)), doc.name)
        item.setToolTip(str(doc.path or "Synthetic illustration only"))
        self.docs.append(doc)
        self.images.addItem(item)
        self.total.setText(str(len(self.docs)))
        return len(self.docs) - 1

    def select(self, index):
        self.timer.stop()
        self.doc = self.docs[index] if index >= 0 else None
        self.mask = self.raw = None
        active = self.doc is not None
        for widget in (self.save_btn, self.load_btn, self.remove, self.view, self.controls):
            widget.setEnabled(active)
        self.stage.setCurrentIndex(int(active))
        self.position.setText("Wheel to zoom   •   Right-drag to pan")
        self.reference.setText("Darker pixels appear in green.")
        self.update_chip(self.cut.value())
        if active:
            self.gray = brightness(self.doc.rgb)
            self.sync_field()
            self.canvas.attach(self.doc)
            h, w = self.gray.shape
            kind = "SYNTHETIC • Demo only" if self.doc.synthetic else "Original image"
            self.info.setText(f"{kind}\n{w} × {h} px")
            self.switch_method()
        else:
            self.canvas.doc = None
            self.canvas.history.clear()
            self.canvas.future.clear()
            self.info.setText("No image selected")
            for widget in self.counts.values():
                widget.setText("0")
            self.hist.bins.fill(0)
            self.hist.update()
            self.field_panel.hide()
            self.refresh()

    def confirm_discard(self):
        return QMessageBox.question(self, "Unsaved labels", "Discard unsaved annotations?",
                                    QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
                                    QMessageBox.StandardButton.Cancel) == QMessageBox.StandardButton.Discard

    def close_image(self):
        if not self.doc or (self.doc.dirty and not self.confirm_discard()):
            return
        index = self.images.currentRow()
        self.images.blockSignals(True)
        self.images.takeItem(index)
        self.docs.pop(index)
        self.total.setText(str(len(self.docs)))
        self.images.setCurrentRow(min(index, len(self.docs) - 1))
        self.images.blockSignals(False)
        self.select(self.images.currentRow())

    def closeEvent(self, event):
        if self.job or (any(d.dirty for d in self.docs) and not self.confirm_discard()):
            event.ignore()
        else:
            event.accept()

    def save_labels(self):
        if not self.doc or self.job:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save new annotation file",
                                              Path(self.doc.name).stem + ".npz", "Annotations (*.npz)")
        if path:
            try:
                if not path.lower().endswith(".npz"):
                    path += ".npz"
                self.doc.save(path)
                self.update_counts()
                self.statusBar().showMessage(f"Labels saved • {path}")
            except FileExistsError:
                self.warn("Choose a new file name. Existing files are protected.")
            except Exception as exc:
                self.warn(exc)

    def load_labels(self):
        path, _ = QFileDialog.getOpenFileName(self, "Load matching annotations", "", "Annotations (*.npz)")
        if path and (not self.doc.dirty or self.confirm_discard()):
            try:
                self.doc.load(path)
                self.sync_field()
                self.canvas.attach(self.doc)
                self.edited()
                self.statusBar().showMessage(f"Loaded • {path}")
            except Exception as exc:
                self.warn(exc)

    def export_results(self):
        if self.mask is None:
            return
        parent = QFileDialog.getExistingDirectory(self, "Choose parent folder for a new result folder")
        if parent:
            try:
                folder = export(parent, self.doc, self.mask, self.opacity.value() / 100,
                                cutoff=self.cut.value() if self.dark else None,
                                model=self.model, threshold=self.confidence.value() / 100)
                self.statusBar().showMessage(f"Exported • {folder}")
                QMessageBox.information(self, "Export complete", f"Results written to\n{folder}")
            except Exception as exc:
                self.warn(exc)

    def set_tool(self, name):
        self.canvas.tool = name
        self.erase_area.setChecked(name == "Eraser" and self.view.currentIndex() == 3)
        for tool, btn in self.tools.items():
            btn.setChecked(tool == name)
        self.dropper.setChecked(name == "Pick")
        self.canvas.setCursor({"Pick": Qt.CursorShape.CrossCursor, "Pan": Qt.CursorShape.OpenHandCursor}
                              .get(name, Qt.CursorShape.CrossCursor))
        if name == "Pick":
            self.view.setCurrentIndex(0)
            self.reference.setText("Click the reference shade on the image.")
        elif name == "Eraser" and self.view.currentIndex() == 3:
            self.statusBar().showMessage("Erase area removes color and excludes pixels from the denominator. Undo restores them.")
        elif name in ("Brush", "Eraser"):
            self.view.setCurrentIndex(1)

    def category(self, k):
        self.canvas.category = k
        self.set_tool("Brush")
        if k == 4 and self.dark:
            self.statusBar().showMessage("Class 4 trains the forest. Use Texture geometry to exclude grooves or pits.")

    def copy_texture(self):
        if not self.doc or self.job:
            return
        self.canvas.copy_texture()
        self.classes.button(8).setChecked(True)
        self.canvas.category = 8
        self.preview()
        self.statusBar().showMessage("Texture geometry now shows original colors. Check the cyan mask in Annotations.")

    def switch_method(self):
        self.options.setCurrentIndex(self.method.currentIndex())
        self.set_tool("Pan")
        self.view.setCurrentIndex(3 if self.dark or self.raw is not None else 1)
        self.refresh()

    def inspect(self, x, y):
        r, g, b = self.doc.rgb[y, x]
        self.position.setText(f"x {x}   y {y}     RGB {r}, {g}, {b}     Gray {self.gray[y, x]}")

    def pick(self, x, y):
        r, g, b = self.doc.rgb[y, x]
        self.cut.setValue(int(self.gray[y, x]))
        self.chip.setPixmap(swatch(f"#{r:02x}{g:02x}{b:02x}").pixmap(16, 16))
        self.reference.setText(f"RGB {r}, {g}, {b}   ·   Gray {self.gray[y, x]}")
        self.preview()

    def update_chip(self, value):
        self.chip.setPixmap(swatch("#" + f"{value:02x}" * 3).pixmap(16, 16))

    def change_cut(self, value):
        self.update_chip(value)
        self.level.setValue(value)
        self.hist.cutoff = value
        self.hist.update()
        self.reference.setText("Darker pixels appear in green.")
        if self.canvas.tool != "Pan":
            self.set_tool("Pan")
        if self.view.currentIndex() != 3:
            self.view.setCurrentIndex(3)
        self.export_btn.setEnabled(False)
        self.timer.start()

    def preview(self):
        self.set_tool("Pan")
        self.view.setCurrentIndex(3)
        self.refresh()

    def sync_field(self):
        pct = self.doc.field_pct
        with QSignalBlocker(self.field_toggle), QSignalBlocker(self.field_size):
            self.field_toggle.setChecked(bool(pct))
            self.field_size.setValue(pct or 90)
            self.field_slider.setValue(pct or 90)
        self.field_panel.setVisible(bool(pct))
        self.update_valid_area()

    def update_valid_area(self):
        valid = self.doc.analysis_layers[1] == 0
        self.hist.load(self.gray[valid])
        radius = max(valid.shape) * self.doc.field_pct / 200
        self.field_info.setText(f"Radius {radius:g} px   ·   Valid area {valid.mean():.1%}")

    def set_document_field(self, doc, pct):
        if doc.field_pct == pct:
            return
        doc.set_field(pct)
        if self.model and self.model.key == doc.key and self.model.field_pct != pct:
            self.model = self.raw = None
            self.statusBar().showMessage("Training field changed. Train the model again.")

    def field_changed(self):
        if not self.doc:
            return
        enabled = self.field_toggle.isChecked()
        self.field_panel.setVisible(enabled)
        self.set_document_field(self.doc, self.field_size.value() if enabled else 0)
        self.update_valid_area()
        self.set_tool("Pan")
        self.view.setCurrentIndex(3 if self.dark or self.raw is not None else 1)
        self.export_btn.setEnabled(False)
        self.timer.start()

    def apply_field_to_all(self):
        for doc in self.docs:
            self.set_document_field(doc, self.doc.field_pct)
        self.refresh()
        field = f"Diameter {self.doc.field_pct}%" if self.doc.field_pct else "Full image"
        self.statusBar().showMessage(f"{field} applied to {len(self.docs)} images. Manual masks kept.")

    def update_counts(self):
        if not self.doc:
            return
        labels, invalid, geo = self.doc.layers
        numbers = np.bincount(labels.ravel(), minlength=6)
        for k, widget in self.counts.items():
            n = invalid.sum() if k == 6 else geo.sum() if k == 8 else numbers[k]
            widget.setText(f"{n:,}")
        self.undo_btn.setEnabled(bool(self.canvas.history))
        self.redo_btn.setEnabled(bool(self.canvas.future))
        self.images.currentItem().setText(self.doc.name + (" *" if self.doc.dirty else ""))

    def edited(self):
        self.update_valid_area()
        if self.model and self.doc.key == self.model.key:
            if (self.model.field_pct != self.doc.field_pct or
                    not np.array_equal(self.doc.layers[0], self.model.layers[0])):
                self.model = self.raw = None
            elif not np.array_equal(self.doc.layers[1], self.model.layers[1]):
                self.statusBar().showMessage("Exclusions applied. Train again to update the training samples.")
        if self.view.currentIndex() != 3 or (not self.dark and self.raw is None):
            self.view.setCurrentIndex(1)
        self.refresh()

    def run(self, training):
        if self.job or not self.doc:
            return
        self.centralWidget().setEnabled(False)
        self.statusBar().showMessage("Training and predicting…" if training else "Predicting…")
        self.job = Worker(self, self.doc, None if training else self.model)
        self.job.finished.connect(self.completed)
        self.job.start()

    def completed(self):
        job, self.job = self.job, None
        self.centralWidget().setEnabled(True)
        job.deleteLater()
        if job.error is not None:
            self.statusBar().showMessage("Model operation failed")
            self.warn(job.error)
            return
        self.model, self.raw = job.model, job.raw
        self.preview()
        self.statusBar().showMessage("Prediction complete • Check the overlay and unknown fraction.")

    def refresh(self):
        self.timer.stop()
        self.mask = None
        if self.doc:
            if self.dark:
                self.mask = dark_mask(self.gray, self.cut.value(), self.doc.analysis_layers)
            elif self.raw is not None:
                self.mask = classify(*self.raw, self.doc.analysis_layers, self.confidence.value() / 100)
            self.update_counts()
        ready = self.mask is not None
        self.texture_notice.setVisible(bool(self.doc and self.dark and
            np.any((self.doc.layers[0] == 4) & (self.doc.layers[2] == 0))))
        self.export_btn.setEnabled(ready)
        self.view.model().item(2).setEnabled(ready)
        self.view.model().item(3).setEnabled(ready)
        self.view.model().item(4).setEnabled(not self.dark and self.raw is not None)
        self.predict_btn.setEnabled(bool(self.model and self.doc and self.model.synthetic == self.doc.synthetic))
        if self.model:
            self.model_info.setText(f"Trained on {self.model.source}\n"
                                    f"{sum(self.model.counts.values()):,} samples • Classes "
                                    + ", ".join(map(str, self.model.counts)))
        else:
            self.model_info.setText("Paint at least two classes (1–4).\nTraining uses this image only.")
        self.render()
        trained = self.model.counts if self.model else None
        rows = areas(self.mask, self.doc.layers[2], self.dark, trained) if ready else []
        self.table.setRowCount(len(rows))
        for i, data in enumerate(rows):
            for j, value in enumerate(data.values()):
                if value is None:
                    value = "—"
                elif j == 4:
                    value = f"{value:.4f}"
                cell = QTableWidgetItem(str(value))
                if j >= 2:
                    cell.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.table.setItem(i, j, cell)
        if ready:
            val = rows[0]["percent"]
            title = "Dark candidate" if self.dark else "Film"
            missing = "Film class not trained" if rows[0]["pixels"] is None else "No bearing area"
            valid = next(r for r in rows if r["domain"] == "Valid" and r["metric"] == rows[0]["metric"])
            if val is not None and valid["denominator_px"] != rows[0]["denominator_px"]:
                self.summary.setText(f"Valid {valid['percent']:.4f}%   ·   Bearing {val:.4f}%")
            else:
                self.summary.setText(f"{title} / bearing   {val:.4f}%" if val is not None else missing)
        else:
            self.summary.setText("No prediction")

    def transparency(self, value):
        self.alpha.setText(f"{value}%")
        if self.view.currentIndex() == 3:
            self.render()

    def render(self):
        self.canvas.overlay_mask = None
        overlay = self.view.currentIndex() == 3 and self.mask is not None
        self.erase_area.setVisible(overlay)
        self.erase_area.setChecked(overlay and self.canvas.tool == "Eraser")
        self.tools["Eraser"].setToolTip("Exclude brushed areas from coverage and restore original colors."
                                     if overlay else "Erase strokes on the selected annotation layer.")
        if not self.doc:
            return
        mode = self.view.currentIndex()
        if mode == 0:
            self.canvas.show_rgb(self.doc.rgb)
        elif mode == 1 or self.mask is None:
            self.canvas.annotations()
        elif mode == 2:
            self.canvas.show_rgb(LUT[self.mask])
        elif mode == 3:
            self.canvas.overlay_mask = self.mask
            self.canvas.overlay_opacity = self.opacity.value() / 100
            self.canvas.show_rgb(bearing_overlay(self.doc.rgb, self.mask, self.doc.layers,
                                                 self.opacity.value() / 100))
        elif mode == 4 and self.raw is not None:
            gray = np.rint(self.raw[1] * 255).astype(np.uint8)
            self.canvas.show_rgb(cv2.cvtColor(gray, cv2.COLOR_GRAY2RGB))
