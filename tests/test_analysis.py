import csv
import json

import cv2
import numpy as np
import pytest

from transferfilm.analysis import areas, brightness, classify, dark_mask
from transferfilm.data import Document, blend, demo, read_rgb, write_png
from transferfilm.export import export
from transferfilm.model import blocks, features, predict, train


def test_release_text_has_no_cjk_glyphs():
    """Keep the English distribution consistent, including bundled documentation."""
    import re
    from tools.build_windows import FILES, ROOT

    cjk = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")
    for name in FILES:
        if name.endswith(".png"):
            continue
        assert not cjk.search((ROOT / name).read_text("utf-8")), name


def test_vignette_does_not_count_as_deposit_or_bearing(tmp_path):
    # 5 x 5 grid, radius 2. Exactly 13 pixel centers inside or on the circle.
    gray = np.array([[0, 0, 210, 0, 0],
                     [0, 210, 210, 210, 0],
                     [210, 210, 50, 210, 210],
                     [0, 210, 210, 210, 0],
                     [0, 0, 210, 0, 0]], np.uint8)
    doc = Document("corners", np.repeat(gray[..., None], 3, axis=2), synthetic=True)
    doc.set_field(80)
    assert np.array_equal(doc.outside, gray == 0)
    doc.layers[1, 0, 0] = 1  # Overlap must not be counted twice.
    doc.layers[1, 0, 2] = 1
    doc.layers[0, 2, 3] = 5
    doc.layers[2, 2, 0] = 1
    mask = dark_mask(gray, 135, doc.analysis_layers)
    rows = areas(mask, doc.layers[2], True)
    assert rows[0]["pixels"] == 1 and rows[0]["denominator_px"] == 11
    assert rows[2]["pixels"] == 1 and (mask == 6).sum() == 13
    folder = export(tmp_path, doc, mask, 0.55, cutoff=135)
    meta = json.loads((folder / "parameters.json").read_text(encoding="utf-8"))
    assert meta["field_of_view"]["radius_px"] == 2
    assert meta["field_of_view"]["outside_px"] == 12
    np.testing.assert_array_equal(read_rgb(folder / "valid.png")[..., 0], (mask != 6) * 255)
    doc.set_field(0)
    assert doc.outside is None and doc.analysis_layers[1].sum() == 2
    doc.load(folder / "annotations.npz")
    assert doc.field_pct == 80 and doc.outside.sum() == 12
    old = tmp_path / "legacy.npz"
    np.savez(old, version=1, image=doc.key, layers=doc.layers)
    doc.load(old)
    assert doc.outside is None and doc.layers[1].sum() == 2


def test_field_training_and_prediction():
    doc = Document("synthetic", np.zeros((40, 60, 3), np.uint8), synthetic=True)
    doc.layers[0, :3, :3] = 3
    doc.layers[0, 20, 25:30] = 1
    doc.layers[0, 20, 30:35] = 2
    doc.set_field(80)
    model = train(doc)
    assert model.counts == {1: 5, 2: 5}
    mask = classify(*predict(model, doc), doc.analysis_layers, 0.6)
    np.testing.assert_array_equal(mask == 6, doc.outside)
    assert np.array_equal(doc.outside, doc.outside[::-1, ::-1])


def test_known_areas():
    # Constructed ground truth: 100 pixels, 10 invalid, 20 texture (5 filled).
    mask = np.array([1]*30 + [2]*20 + [3]*10 + [5]*10 + [4]*15 + [3]*5 + [6]*10,
                    np.uint8).reshape(10, 10)
    geometry = np.zeros_like(mask)
    geometry.flat[75:100] = 1  # Some overlap with class 4 and exclusions.
    rows = areas(mask, geometry)
    for row, n, base in zip(rows, [20, 10, 30, 10, 30, 20, 5, 10, 30, 20, 15, 15, 10],
                            [70]*5 + [90, 20, 100] + [90]*5, strict=True):
        assert row["pixels"] == n
        assert row["denominator_px"] == base
        assert row["percent"] == pytest.approx(100 * n / base)


def test_empty_domain_and_invalid_map():
    blank = np.zeros((3, 5), np.uint8)
    with pytest.raises(ValueError):
        areas(blank, blank)
    assert areas(blank + 6, blank)[0]["percent"] is None
    assert areas(blank + 1, blank + 1)[0]["percent"] is None
    assert areas(blank + 2, blank)[0]["percent"] == 100


def test_untrained_class_is_not_a_zero_measurement():
    mask = np.ones((3, 6), dtype=np.uint8)
    rows = areas(mask, mask * 0, trained={1, 2})
    assert rows[0]["percent"] == 0
    assert rows[1]["percent"] is None and rows[1]["pixels"] is None
    assert rows[4]["percent"] is None


def test_strict_brightness_rule_and_precedence():
    rgb = np.repeat(np.arange(256, dtype=np.uint8)[None, :, None], 3, axis=2)
    layers = np.zeros((3, 1, 256), np.uint8)
    gray = brightness(rgb)
    for cutoff in [0, 1, 128, 255]:
        mask = dark_mask(gray, cutoff, layers)
        assert np.all(mask[:, :cutoff] == 2)
        assert np.all(mask[:, cutoff:] == 7)
        assert areas(mask, layers[2], True)[0]["percent"] == 100 * cutoff / 256
    layers[0, 0, :2] = 5
    layers[1, 0, 0] = 1
    layers[2, 0, 2:12] = 1
    mask = dark_mask(gray, 128, layers)
    assert mask[0, :3].tolist() == [6, 5, 2]
    assert areas(mask, layers[2], True)[0]["percent"] == pytest.approx(11600 / 245)
    assert np.array_equal(blend(rgb, mask, 0), rgb)
    assert np.array_equal(blend(rgb, mask, 1)[:, 128:], rgb[:, 128:])
    assert brightness(np.array([[[255, 0, 0], [0, 255, 0], [0, 0, 255]]], np.uint8)).tolist() == [[76, 150, 29]]


def test_confidence():
    layers = np.zeros((3, 1, 5), np.uint8)
    layers[0, 0, 3:] = 5
    layers[1, 0, 4] = 1
    raw = np.array([[1, 2, 3, 4, 1]], np.uint8)
    conf = np.array([[0.59, 0.60, 0.8, 1, 1]])
    assert classify(raw, conf, layers, 0.6).tolist() == [[5, 2, 3, 5, 6]]
    assert raw.tolist() == [[1, 2, 3, 4, 1]]


@pytest.mark.parametrize("ext", [".png", ".tiff", ".jpg"])
def test_import(tmp_path, ext):
    path = tmp_path / ("sample 25 µm" + ext)
    img = np.full((8, 10, 3), [66, 12, 210], np.uint8)
    cv2.imencode(ext, img[..., ::-1])[1].tofile(path)
    original = path.read_bytes()
    np.testing.assert_allclose(read_rgb(path), img, atol=2)
    with pytest.raises(FileExistsError):
        write_png(path, img)
    assert path.read_bytes() == original


def test_uint16_and_annotation_integrity(tmp_path):
    path = tmp_path / "test.tif"
    a = np.array([[0, 32768, 65535]], np.uint16)
    cv2.imencode(".tif", a)[1].tofile(path)
    doc = Document.open(path)
    assert doc.rgb[..., 0].tolist() == [[0, 128, 255]]
    doc.layers[0] = [3, 1, 5]
    doc.layers[1] = [0, 1, 0]
    doc.layers[2] = [1, 0, 0]
    labels = tmp_path / "labels.npz"
    doc.save(labels)
    restored = Document.open(path)
    restored.load(labels)
    np.testing.assert_array_equal(doc.layers, restored.layers)
    with pytest.raises(ValueError):
        Document("different", 255 - doc.rgb).load(labels)
    with pytest.raises(FileExistsError):
        doc.save(path)


def test_tile_halo():
    rgb = demo().rgb[:85, :120]
    expected = features(rgb)
    for region, tile in blocks(rgb, tile=35):
        np.testing.assert_allclose(tile, expected[region], atol=0.003)


def test_training_and_exports(tmp_path):
    rgb = np.zeros((40, 60, 3), np.uint8)
    rgb[:, 30:] = 240
    doc = Document("known.png", rgb, synthetic=True)
    doc.layers[0, :10, :10] = 2
    doc.layers[0, :10, 10:20] = 5
    doc.layers[0, :10, 50:] = 1
    doc.layers[1, :10, 50:] = 1
    with pytest.raises(ValueError):
        train(doc)
    doc.layers[1].fill(0)
    model = train(doc)
    assert model.counts == {1: 100, 2: 100}
    labels, conf = predict(model, doc)
    assert (labels[:, :30] == 2).all() and (labels[:, 30:] == 1).all()
    np.testing.assert_array_equal(labels, predict(train(doc), doc)[0])
    with pytest.raises(ValueError):
        predict(model, Document("other", rgb))
    final = classify(labels, conf, doc.layers, 0.5)
    for params in [dict(model=model, threshold=0.5), dict(cutoff=128)]:
        mask = final if "model" in params else dark_mask(brightness(rgb), 128, doc.layers)
        folder = export(tmp_path, doc, mask, 0.4, **params)
        np.testing.assert_array_equal(read_rgb(folder / "mask.png")[..., 0], mask)
        np.testing.assert_array_equal(read_rgb(folder / "overlay.png"), blend(rgb, mask, 0.4))
        meta = json.loads((folder / "parameters.json").read_text(encoding="utf-8"))
        assert meta["synthetic"]
        if "model" in params:
            assert meta["rf"]["random_state"] == 42
            assert (folder / "training.npz").exists()
        else:
            assert meta["cutoff"] == 128
        with (folder / "areas.csv").open(encoding="utf-8-sig") as stream:
            row = next(csv.DictReader(stream))
            assert int(row["pixels"]) == 1100
            assert int(row["denominator_px"]) == 2400
