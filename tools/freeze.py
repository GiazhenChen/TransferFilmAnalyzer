"""Freeze only imported code and the metadata required by the export dialog."""
from pathlib import Path
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
APP = "TransferFilmAnalyzer"


def freeze(work):
    from PySide6.QtWidgets import QApplication
    sys.path.insert(0, str(ROOT))
    from transferfilm.style import logo

    app = QApplication.instance() or QApplication([])
    icon = work / "app.ico"
    if not logo().pixmap(72, 72).save(str(icon), "ICO"):
        raise RuntimeError("Could not create the Windows icon")
    args = [sys.executable, "-m", "PyInstaller", "--onedir", "--windowed",
            "--noupx", "--name", APP, "--icon", str(icon), "--paths", str(ROOT),
            "--distpath", str(work / "frozen"), "--workpath", str(work / "cache"),
            "--specpath", str(work), "--log-level", "WARN",
            "--hidden-import", "sklearn.utils._cython_blas",
            "--hidden-import", "sklearn.tree._utils",
            "--hidden-import", "sklearn.utils._weight_vector"]
    for mod in ("pytest", "IPython", "PIL", "skimage", "matplotlib", "tkinter"):
        args.extend(["--exclude-module", mod])
    for dist in ("numpy", "opencv-python-headless", "scikit-learn", "scipy",
                 "PySide6-Essentials", "shiboken6", "joblib", "threadpoolctl",
                 "narwhals", "cloudpickle", "packaging"):
        args.extend(["--copy-metadata", dist])
    subprocess.run([*args, str(ROOT / "tools" / "launcher.py")], cwd=ROOT, check=True,
                   env={**os.environ, "PYINSTALLER_CONFIG_DIR": str(work / "config")})
    return work / "frozen" / APP
