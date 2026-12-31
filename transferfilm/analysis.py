"""Explicit denominators and independent geometry for pixel counting."""
import cv2
import numpy as np

from .data import NAMES


def classify(labels, confidence, layers, threshold):
    """Keep manual uncertainty and invalid areas separate from RF decisions."""
    out = labels.copy()
    out[(confidence < threshold) | (layers[0] == 5)] = 5
    out[layers[1] != 0] = 6
    return out


def brightness(rgb):
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)


def dark_mask(gray, cutoff, layers):
    if not 0 <= cutoff <= 255:
        raise ValueError("Brightness threshold must be in [0, 255].")
    out = np.where(gray < cutoff, np.uint8(2), np.uint8(7))
    out[layers[0] == 5] = 5
    out[layers[1] != 0] = 6
    return out


def areas(mask, geometry, dark=False, trained=None):
    allowed = [2, 5, 6, 7] if dark else range(1, 7)
    if mask.shape != geometry.shape or not np.isin(mask, allowed).all():
        raise ValueError("Mask IDs or geometry size do not match the segmentation method.")
    valid = mask != 6
    texture = valid & ((geometry != 0) | (mask == 4))
    bearing = valid & ~texture
    deposit = (mask == 2) | (mask == 3)
    rows = []

    def add(metric, selection, domain, base, required=()):
        available = dark or trained is None or all(k in trained for k in required if k <= 4)
        count = int(np.count_nonzero(selection & base)) if available else None
        total = int(np.count_nonzero(base))
        rows.append(dict(metric=metric, domain=domain, pixels=count,
                         denominator_px=total, percent=100 * count / total if total and available else None))

    def name(k):
        return "Film candidate (dark)" if dark and k == 2 else NAMES[k]

    classes = (2, 7, 5) if dark else (2, 3, 1, 5)
    for k in classes:
        add(name(k), mask == k, "Bearing", bearing, (k,))
    if not dark:
        add("Visible deposit", deposit, "Bearing", bearing, (2, 3))
    add("Texture footprint", texture, "Valid", valid)
    if not dark:
        add("Debris in texture", mask == 3, "Texture", texture, (3,))
    add("Excluded", ~valid, "Image", np.ones_like(valid))
    for k in (classes if dark else range(1, 6)):
        add(name(k), mask == k, "Valid", valid, (k,))
    return rows
