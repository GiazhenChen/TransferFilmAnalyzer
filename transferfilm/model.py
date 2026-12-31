"""Local random forest. Only labeled pixels enter training."""
from dataclasses import dataclass

import cv2
import numpy as np
from sklearn.ensemble import RandomForestClassifier

from .analysis import brightness
from .data import Document

SCALES = (1, 3)
SEED = 42
CAP = 50000
FEATURES = ["R", "G", "B", "H", "S", "V", "L", "a", "b", "gray"] + [
    f"{name}_{sigma}" for sigma in SCALES
    for name in ("gaussian", "sobel", "laplacian", "local_std")
]


def features(rgb):
    channels = []
    for color in (rgb, cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV),
                  cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)):
        channels.extend(cv2.split(color))
    gray = brightness(rgb).astype(np.float32)
    channels.append(gray)
    for sigma in SCALES:
        size = (6 * sigma + 1,) * 2
        smooth = cv2.GaussianBlur(gray, size, sigma)
        gx = cv2.Sobel(smooth, cv2.CV_32F, 1, 0)
        gy = cv2.Sobel(smooth, cv2.CV_32F, 0, 1)
        variance = cv2.blur(gray * gray, size) - cv2.blur(gray, size) ** 2
        channels.extend((smooth, cv2.magnitude(gx, gy),
                         cv2.Laplacian(smooth, cv2.CV_32F),
                         np.sqrt(np.maximum(0, variance))))
    return np.stack(channels, axis=-1)


def blocks(rgb, needed=None, tile=512):
    # Include the support of the Gaussian and the following derivative.
    pad = 3 * max(SCALES) + 1
    h, w = rgb.shape[:2]
    for y in range(0, h, tile):
        for x in range(0, w, tile):
            ys, xs = slice(y, y + tile), slice(x, x + tile)
            if needed is not None and not needed[ys, xs].any():
                continue
            top, left = max(0, y - pad), max(0, x - pad)
            patch = rgb[top:y + tile + pad, left:x + tile + pad]
            dy, dx = y - top, x - left
            yield (ys, xs), features(patch)[dy:dy + tile, dx:dx + tile]


@dataclass
class Model:
    forest: RandomForestClassifier
    source: str
    key: str
    layers: np.ndarray
    synthetic: bool
    counts: dict
    field_pct: int


def train(doc: Document):
    labels, excluded, _ = doc.analysis_layers
    rng = np.random.default_rng(SEED)
    take = np.zeros_like(labels, dtype=bool)
    counts = {}
    for k in range(1, 5):
        indices = np.flatnonzero((labels == k) & (excluded == 0))
        if not indices.size:
            continue
        if indices.size > CAP:
            indices = rng.choice(indices, CAP, replace=False)
        take.flat[indices] = True
        counts[k] = len(indices)
    if len(counts) < 2:
        raise ValueError("Paint samples for at least two classes (1–4) outside excluded areas.")
    X, y = [], []
    for region, planes in blocks(doc.rgb, take):
        X.append(planes[take[region]])
        y.append(labels[region][take[region]])
    forest = RandomForestClassifier(n_estimators=80, random_state=SEED,
                                    n_jobs=2, class_weight="balanced")
    forest.fit(np.concatenate(X), np.concatenate(y))
    return Model(forest, doc.name, doc.key, doc.layers.copy(), doc.synthetic, counts, doc.field_pct)


def predict(model: Model, doc: Document):
    if doc.synthetic != model.synthetic:
        raise ValueError("Keep synthetic demonstrations and imported images separate.")
    labels = np.empty(doc.rgb.shape[:2], np.uint8)
    confidence = np.empty(labels.shape, np.float32)
    for region, planes in blocks(doc.rgb):
        prob = model.forest.predict_proba(planes.reshape(-1, len(FEATURES)))
        dims = planes.shape[:2]
        labels[region] = model.forest.classes_[prob.argmax(axis=1)].reshape(dims)
        confidence[region] = prob.max(axis=1).reshape(dims)
    return labels, confidence
