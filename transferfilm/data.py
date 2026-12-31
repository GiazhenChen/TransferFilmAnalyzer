"""Image identity, annotation layers and non-destructive storage."""
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path

import cv2
import numpy as np

NAMES = ("Unlabeled", "Bare CrN", "PTFE transfer film", "PTFE wear debris",
         "Surface texture", "Unknown / uncertain", "Exclude", "No dark detection",
         "Texture geometry")
COLORS = ("#000000", "#4292f4", "#13c59a", "#ff903f", "#ab83ea",
          "#f7cf49", "#ef5367", "#37465a", "#27d6ed")
LUT = np.array([list(bytes.fromhex(c[1:])) for c in COLORS], dtype=np.uint8)
SUFFIXES = {".jpeg", ".jpg", ".png", ".tif", ".tiff"}


def read_rgb(path):
    path = Path(path)
    if path.suffix.lower() not in SUFFIXES:
        raise ValueError("Choose a TIFF, PNG or JPEG image.")
    raw = np.fromfile(path, np.uint8)
    if not raw.size:
        raise ValueError("Empty image file.")
    image = cv2.imdecode(raw, cv2.IMREAD_UNCHANGED)
    if image is None or image.dtype not in (np.uint8, np.uint16):
        raise ValueError("Expected an unsigned 8- or 16-bit image.")
    if image.ndim == 3 and image.shape[2] == 4:
        if np.any(image[..., 3] != np.iinfo(image.dtype).max):
            raise ValueError("Flatten transparent pixels before analysis.")
        image = image[..., :3]
    if image.dtype == np.uint16:
        image = np.rint(image / np.float32(257)).astype(np.uint8)
    code = cv2.COLOR_GRAY2RGB if image.ndim == 2 else cv2.COLOR_BGR2RGB
    return cv2.cvtColor(image, code)


def write_png(path, pixels):
    if pixels.ndim == 3:
        pixels = cv2.cvtColor(pixels, cv2.COLOR_RGB2BGR)
    ok, data = cv2.imencode(".png", pixels)
    if not ok:
        raise OSError("PNG encoding failed.")
    with Path(path).open("xb") as stream:
        stream.write(data.tobytes())


def fingerprint(array):
    digest = sha256(str(array.shape).encode())
    digest.update(np.ascontiguousarray(array))
    return digest.hexdigest()


def outside_field(shape, diameter_pct):
    """Circular field, centered between pixel centers for even dimensions."""
    if not diameter_pct:
        return None
    if not isinstance(diameter_pct, int) or not 20 <= diameter_pct <= 142:
        raise ValueError("Field diameter must be 20–142% of the longer side.")
    h, w = shape
    radius = max(h, w) * diameter_pct / 200
    x2 = (np.arange(w) - (w - 1) / 2) ** 2
    y2 = (np.arange(h) - (h - 1) / 2) ** 2
    return y2[:, None] + x2 > radius ** 2


@dataclass(eq=False)
class Document:
    name: str
    rgb: np.ndarray
    path: Path | None = None
    synthetic: bool = False
    dirty: bool = False
    layers: np.ndarray = field(init=False)
    key: str = field(init=False)
    field_pct: int = field(init=False, default=0)
    outside: np.ndarray | None = field(init=False, default=None, repr=False)

    def __post_init__(self):
        self.key = fingerprint(self.rgb)
        # Independent semantic, excluded and geometric layers, in source coordinates.
        self.layers = np.zeros((3, *self.rgb.shape[:2]), np.uint8)

    @classmethod
    def open(cls, path):
        path = Path(path).resolve()
        return cls(path.name, read_rgb(path), path)

    def set_field(self, diameter_pct):
        self.outside = outside_field(self.rgb.shape[:2], diameter_pct)
        self.field_pct = diameter_pct

    @property
    def analysis_layers(self):
        labels, invalid, geometry = self.layers
        if self.outside is not None:
            invalid = invalid | self.outside
        return labels, invalid, geometry

    def save(self, path):
        save_layers(path, self.key, self.layers, self.field_pct)
        self.dirty = False

    def load(self, path):
        with np.load(path, allow_pickle=False) as pack:
            version = pack["version"].item()
            if version not in (1, 2) or pack["image"].item() != self.key:
                raise ValueError("Annotation version or image fingerprint mismatch.")
            layers = pack["layers"]
            if (layers.dtype != np.uint8 or layers.shape != self.layers.shape
                    or layers[0].max() > 5 or layers[1:].max() > 1):
                raise ValueError("Invalid annotation layers.")
            self.set_field(pack["field_pct"].item() if version == 2 else 0)
            self.layers[:] = layers
        self.dirty = False


def save_layers(path, key, layers, field_pct=0):
    with Path(path).open("xb") as stream:
        np.savez_compressed(stream, version=2, image=key, layers=layers, field_pct=field_pct)


def blend(rgb, mask, opacity):
    result = cv2.addWeighted(rgb, 1 - opacity, LUT[mask], opacity, 0)
    passthrough = (mask == 0) | (mask == 7)
    result[passthrough] = rgb[passthrough]
    return result


def bearing_overlay(rgb, mask, layers, opacity):
    """Restore original colors under manual exclusions and geometry."""
    display = mask.copy()
    display[(layers[1] != 0) | (layers[2] != 0)] = 0
    return blend(rgb, display, opacity)


def demo():
    """Deterministic illustration only. It has no material interpretation."""
    rng = np.random.default_rng(42)
    y, x = np.indices((440, 720))
    pattern = x + y * 0.15
    gray = 8 * np.sin(pattern / 3) + 4 * np.cos(pattern / 1.7)
    gray += rng.normal(0, 4, x.shape)
    ids = np.ones(x.shape, np.uint8)
    for center, axes, angle in [((140, 134), (85, 49), -32),
                                ((520, 260), (125, 77), 25),
                                ((224, 331), (74, 38), 6),
                                ((572, 74), (54, 35), 25)]:
        cv2.ellipse(ids, center, axes, angle, 0, 360, 2, -1)
    ids[(pattern > 345) & (pattern < 388)] = 4
    for _ in range(56):
        center = tuple(map(int, rng.integers((12, 12), (708, 428))))
        cv2.circle(ids, center, int(rng.integers(4, 15)), 3, -1)
    colors = np.array([[0, 0, 0], [183, 164, 139], [97, 126, 130],
                       [60, 48, 40], [135, 107, 83]])
    rgb = np.clip(colors[ids] + gray[..., None], 0, 255).astype(np.uint8)
    return Document("Synthetic demo", rgb, synthetic=True)
