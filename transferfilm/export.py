"""Create a new results directory every time, never write to an input file."""
import csv
import json
from datetime import datetime
from importlib.metadata import version
from pathlib import Path
from tempfile import mkdtemp

from . import __version__
from .analysis import areas
from .data import COLORS, NAMES, bearing_overlay, save_layers, write_png
from .model import CAP, FEATURES, SCALES


def export(parent, doc, mask, opacity, *, cutoff=None, model=None, threshold=None):
    dark = cutoff is not None
    rows = areas(mask, doc.layers[2], dark, None if dark else model.counts)
    prefix = "SYNTHETIC" if doc.synthetic else Path(doc.name).stem[:64]
    folder = Path(mkdtemp(prefix=f"{prefix}_{datetime.now():%Y%m%d_%H%M%S}_", dir=parent))
    meta = dict(software="TransferFilmAnalyzer", version=__version__, image=doc.name,
                rgb_sha256=doc.key, synthetic=doc.synthetic, shape_yx=list(mask.shape),
                mask_ids={k: NAMES[k] for k in range(1, 8)}, palette=COLORS,
                opacity=opacity, calibration=None, preprocessing=[],
                decoding="RGB8, uint16 rounded after division by 257",
                versions={p: version(p) for p in ("numpy", "opencv-python-headless",
                                                  "scikit-learn", "scipy", "PySide6-Essentials")})
    meta["field_of_view"] = dict(
        shape="circle" if doc.field_pct else "full",
        diameter_pct_long_side=doc.field_pct or None,
        radius_px=max(mask.shape) * doc.field_pct / 200 if doc.field_pct else None,
        center_xy=[(d - 1) / 2 for d in mask.shape[::-1]],
        outside_px=int(doc.outside.sum()) if doc.outside is not None else 0,
    )
    if dark:
        meta.update(method="dark_threshold", brightness="OpenCV RGB2GRAY < cutoff",
                    cutoff=cutoff)
        meta["mask_ids"][2] = "Film candidate (dark)"
    else:
        meta.update(method="random_forest", min_confidence=threshold,
                    training_image=model.source, training_rgb_sha256=model.key,
                    training_counts=model.counts, cap_per_class=CAP,
                    features=FEATURES, scales_px=SCALES, rf=model.forest.get_params(),
                    feature_importance=model.forest.feature_importances_.tolist())
        meta["training_field_pct"] = model.field_pct
        save_layers(folder / "training.npz", model.key, model.layers, model.field_pct)
    write_png(folder / "mask.png", mask)
    write_png(folder / "valid.png", (mask != 6).astype("uint8") * 255)
    write_png(folder / "geometry.png", doc.layers[2] * 255)
    write_png(folder / "overlay.png", bearing_overlay(doc.rgb, mask, doc.layers, opacity))
    save_layers(folder / "annotations.npz", doc.key, doc.layers, doc.field_pct)
    (folder / "parameters.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False),
                                             encoding="utf-8")
    with (folder / "areas.csv").open("x", newline="", encoding="utf-8-sig") as stream:
        info = dict(image=doc.name, synthetic=doc.synthetic, method=meta["method"],
                    brightness_lt=cutoff, min_confidence=None if dark else threshold,
                    field_diameter_pct=doc.field_pct or None)
        writer = csv.DictWriter(stream, fieldnames=[*info, *rows[0]])
        writer.writeheader()
        writer.writerows({**info, **row} for row in rows)
    return folder
