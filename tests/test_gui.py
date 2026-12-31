"""Drive a real Qt widget tree with synthetic pixels and mouse events."""
import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from transferfilm.data import read_rgb, write_png
from transferfilm.export import export
from transferfilm.window import Window


def test_overlay_eraser_survives_recalculation_and_export(tmp_path):
    app = QApplication.instance() or QApplication([])
    w = Window()
    w.show()
    rgb = np.full((100, 160, 3), 50, np.uint8)
    rgb[:, 80:] = 200
    source = tmp_path / "test.png"
    write_png(source, rgb)
    w.import_paths([source])
    app.processEvents()
    c = w.canvas
    point = (c.origin + c.scale * QPointF(40.5, 50.5)).toPoint()
    def color():
        return c.image.pixelColor(40, 50).getRgb()[:3]
    assert w.erase_area.isVisible() and color() != (50, 50, 50)
    w.erase_area.click()
    QTest.mousePress(c, Qt.MouseButton.LeftButton, pos=point)
    assert color() == (50, 50, 50)
    QTest.mouseRelease(c, Qt.MouseButton.LeftButton, pos=point)
    n = int(w.doc.layers[1].sum())
    assert n > 0 and w.mask[50, 40] == 6
    assert w.view.currentText() == "Overlay" and color() == (50, 50, 50)
    assert int(w.table.item(0, 2).text()) == 8000 - n
    assert int(w.table.item(0, 3).text()) == 16000 - n
    w.undo_btn.click()
    assert w.mask[50, 40] == 2 and color() != (50, 50, 50)
    w.redo_btn.click()
    w.cut.setValue(220)
    w.preview()
    w.opacity.setValue(100)
    assert color() == (50, 50, 50) and w.mask[50, 40] == 6
    folder = export(tmp_path, w.doc, w.mask, 1, cutoff=220)
    np.testing.assert_array_equal(read_rgb(folder / "overlay.png")[50, 40], rgb[50, 40])
    w.doc.save(tmp_path / "labels.npz")
    w.close_image()
    w.import_paths([source])
    w.doc.load(tmp_path / "labels.npz")
    w.edited()
    w.preview()
    assert color() == (50, 50, 50) and w.mask[50, 40] == 6
    w.classes.button(6).click()
    w.tools["Eraser"].click()
    QTest.mouseClick(c, Qt.MouseButton.LeftButton, pos=point)
    w.preview()
    assert w.mask[50, 40] == 2 and color() != (50, 50, 50)
    w.doc.save(tmp_path / "restored.npz")
    w.close()


def test_copy_texture_from_saved_labels(tmp_path):
    app = QApplication.instance() or QApplication([])
    w = Window()
    w.show()
    img = np.full((10, 10, 3), 200, np.uint8)
    img[:4] = 100
    write_png(tmp_path / "groove.png", img)
    w.import_paths([tmp_path / "groove.png"])
    w.cut.setValue(150)
    labels, invalid, geo = w.doc.layers
    labels[:2] = 4
    geo[0] = 1
    geo[9] = 1
    invalid[0, 0] = 1
    file = tmp_path / "saved.npz"
    w.doc.save(file)
    w.doc.load(file)
    w.edited()
    app.processEvents()
    assert w.copy_btn.isVisible()
    assert w.table.item(0, 2).text() == "30" and w.table.item(0, 3).text() == "80"
    w.copy_btn.click()
    assert w.doc.dirty and (labels == 4).sum() == 20 and geo.sum() == 30
    assert not w.copy_btn.isVisible()
    assert w.table.item(0, 2).text() == "20" and w.table.item(0, 3).text() == "70"
    assert "Valid 39.3939%" in w.summary.text() and "Bearing 28.5714%" in w.summary.text()
    assert w.mask[0, 0] == 6 and w.mask[1, 0] == 2
    assert w.view.currentText() == "Overlay"
    assert w.canvas.image.pixelColor(0, 1).getRgb()[:3] == (100, 100, 100)
    w.undo_btn.click()
    assert geo.sum() == 20 and w.table.item(0, 4).text() == "37.5000"
    w.redo_btn.click()
    assert geo.sum() == 30 and w.table.item(0, 4).text() == "28.5714"
    w.doc.save(tmp_path / "converted.npz")
    w.close()


def test_field_control(tmp_path):
    app = QApplication.instance() or QApplication([])
    w = Window()
    w.show()
    # Known dark corners plus a real dark center patch in a synthetic field.
    rgb = np.full((120, 160, 3), 200, np.uint8)
    rgb[:12, :12] = rgb[-12:, -12:] = 5
    rgb[55:65, 75:85] = 50
    paths = [tmp_path / "a.png", tmp_path / "b.png"]
    for path in paths:
        write_png(path, rgb)
    w.import_paths(paths)
    assert (w.mask == 2).sum() == 388
    w.field_toggle.click()
    w.field_slider.setValue(85)
    QTest.qWait(120)
    assert w.field_size.value() == 85 and (w.mask == 2).sum() == 100
    assert int(w.table.item(0, 3).text()) == (w.mask != 6).sum()
    assert w.docs[1].field_pct == 0
    w.apply_field.click()
    w.images.setCurrentRow(1)
    assert w.field_toggle.isChecked() and w.doc.field_pct == 85
    assert (w.mask == 2).sum() == 100
    w.field_toggle.click()
    QTest.qWait(120)
    assert (w.mask == 2).sum() == 388
    w.images.setCurrentRow(0)
    assert w.field_size.value() == 85 and w.mask[0, 0] == 6
    w.close()
    app.processEvents()


def test_workbench(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    w = Window()
    w.show()
    app.processEvents()
    errors = []
    monkeypatch.setattr(w, "warn", errors.append)
    source = tmp_path / "known.png"
    pixels = np.full((80, 160, 3), 180, np.uint8)
    pixels[:, :40] = 77
    write_png(source, pixels)
    original = source.read_bytes()
    w.import_paths([source])
    app.processEvents()
    c = w.canvas
    click = Qt.MouseButton.LeftButton

    def pos(x, y):
        return (c.origin + c.scale * QPointF(x + 0.5, y + 0.5)).toPoint()

    assert w.table.item(0, 4).text() == "25.0000"
    w.dropper.click()
    QTest.mouseClick(c, click, pos=pos(20, 20))
    assert w.cut.value() == 77 and (w.mask == 7).all()
    w.level.setValue(78)
    QTest.qWait(120)
    assert w.table.item(0, 4).text() == "25.0000"
    w.opacity.setValue(80)
    zoom = c.scale
    c.zoom(1.25)
    assert c.scale > zoom
    start, end = pos(20, 20), pos(24, 24)
    origin = QPointF(c.origin)
    QTest.mousePress(c, click, pos=start)
    QTest.mouseMove(c, end)
    QTest.mouseRelease(c, click, pos=end)
    assert c.origin != origin
    c.fit()
    w.method.setCurrentIndex(1)
    for k, x in [(1, 90), (2, 20), (8, 35), (6, 140)]:
        w.classes.button(k).click()
        QTest.mousePress(c, click, pos=pos(x, 20))
        QTest.mouseMove(c, pos(x, 50))
        QTest.mouseRelease(c, click, pos=pos(x, 50))
    assert w.doc.layers[:, 30, [90, 35, 140]].sum() == 3
    w.undo_btn.click()
    assert not w.doc.layers[1].any()
    w.redo_btn.click()
    assert w.doc.layers[1].any()
    w.tools["Eraser"].click()
    QTest.mouseClick(c, click, pos=pos(140, 30))
    assert not w.doc.layers[1, 30, 140]
    labels = tmp_path / "example.npz"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a: (str(labels), ""))
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a: (str(labels), ""))
    w.save_btn.click()
    arr = w.doc.layers.copy()
    w.close_image()
    w.import_paths([source])
    w.load_btn.click()
    np.testing.assert_array_equal(w.doc.layers, arr)
    w.train_btn.click()
    until = time.monotonic() + 20
    while w.job and time.monotonic() < until:
        app.processEvents()
        time.sleep(0.01)
    assert not errors and not w.job
    assert w.raw is not None and w.mask[30, 20] == 2 and w.mask[30, 90] == 1
    assert w.view.currentText() == "Overlay"
    for i in (0, 1, 2, 4, 3):
        w.view.setCurrentIndex(i)
        app.processEvents()
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *a: str(tmp_path))
    monkeypatch.setattr(QMessageBox, "information", lambda *a: None)
    w.export_btn.click()
    assert len(list(tmp_path.glob("*/areas.csv"))) == 1
    assert source.read_bytes() == original and not errors
    saved_model = w.model
    w.tools["Eraser"].click()
    QTest.mouseClick(c, click, pos=pos(20, 30))
    assert w.mask[30, 20] == 6 and w.model is saved_model
    w.undo_btn.click()
    assert w.mask[30, 20] == 2
    w.doc.save(tmp_path / "after-undo.npz")
    other = tmp_path / "other.png"
    write_png(other, np.ascontiguousarray(pixels[:, ::-1]))
    w.import_paths([other])
    assert w.raw is None and w.mask is None and not w.export_btn.isEnabled()
    assert w.predict_btn.isEnabled()
    w.predict_btn.click()
    until = time.monotonic() + 20
    while w.job and time.monotonic() < until:
        app.processEvents()
        time.sleep(0.01)
    assert w.model is saved_model and not errors and not w.job
    assert w.mask[30, 20] == 1 and w.mask[30, 145] == 2
    assert w.table.item(1, 4).text() == "—"
    w.method.setCurrentIndex(0)
    assert w.cut.value() == 78
    w.export_btn.click()
    assert len(list(tmp_path.glob("*/areas.csv"))) == 2
    w.images.setCurrentRow(0)
    np.testing.assert_array_equal(w.doc.layers, arr)
    w.classes.button(2).click()
    QTest.mouseClick(c, click, pos=pos(30, 67))
    assert w.model is None
    monkeypatch.setattr(w, "confirm_discard", lambda: True)
    w.close()
