"""Build two local archives. This script never publishes a release."""
import hashlib
import os
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from tools.freeze import APP, ROOT, freeze
from transferfilm import __version__

BASE = f"{APP}-{__version__}"
SOURCE = f"{BASE}-source"
WINDOWS = f"{BASE}-windows-x64"
# Explicit paths protect research files even if they are inside the project.
FILES = """
.gitignore LICENSE README.md pyproject.toml requirements.txt Start.cmd
docs/methods.md docs/distribution.md docs/synthetic-preview.png examples/README.md
tools/build_windows.py tools/launcher.py tools/freeze.py tools/windows-requirements.txt
tools/START-HERE.txt tools/THIRD-PARTY.txt tools/licenses/GPL-3.0.txt tools/licenses/LGPL-3.0.txt
tests/test_gui.py tests/test_analysis.py
transferfilm/__init__.py transferfilm/__main__.py transferfilm/analysis.py
transferfilm/canvas.py transferfilm/data.py transferfilm/export.py transferfilm/layout.py
transferfilm/model.py transferfilm/style.py transferfilm/window.py
""".split()


def runtime_file(path):
    # The GUI works with still images. Skip video codecs and bundled ML datasets.
    name = path.as_posix()
    if path.name.startswith("opencv_videoio_ffmpeg") or path.name == "opengl32sw.dll":
        return False
    if name.startswith(("_internal/cv2/data/", "_internal/PySide6/translations/")):
        return False
    if name.startswith("_internal/sklearn/datasets/") and path.suffix not in (".dll", ".pyd"):
        return False
    if name.startswith("_internal/sklearn/") and path.suffix in (".pxd", ".pyx", ".lib"):
        return False
    return True


def write_archives(frozen, dest):
    source = dest / (SOURCE + ".zip")
    binary = dest / (WINDOWS + ".zip")
    with ZipFile(source, "x", ZIP_DEFLATED, compresslevel=6) as z:
        for rel in FILES:
            path = ROOT / rel
            if path.resolve() != path or not path.is_file():
                raise ValueError(f"Missing or redirected source: {rel}")
            z.write(path, f"{SOURCE}/{rel}")

    with ZipFile(binary, "x", ZIP_DEFLATED, compresslevel=6) as z:
        for path in sorted(frozen.rglob("*")):
            rel = path.relative_to(frozen)
            if path.is_file() and runtime_file(rel):
                z.write(path, f"{WINDOWS}/{rel.as_posix()}")
        for rel in ("LICENSE", "README.md", "docs/methods.md", "docs/distribution.md",
                    "examples/README.md", "docs/synthetic-preview.png", "tools/START-HERE.txt",
                    "tools/THIRD-PARTY.txt", "tools/licenses/LGPL-3.0.txt", "tools/licenses/GPL-3.0.txt"):
            z.write(ROOT / rel, f"{WINDOWS}/{rel.removeprefix('tools/')}")
        z.write(Path(sys.base_prefix) / "LICENSE.txt", f"{WINDOWS}/licenses/Python.txt")
        z.write(source, f"{WINDOWS}/{source.name}")
    return source, binary


def verify(source, binary, work):
    with ZipFile(source) as z:
        if z.testzip() or set(z.namelist()) != {f"{SOURCE}/{p}" for p in FILES}:
            raise RuntimeError("Source archive verification failed")
    extracted = work / "portable test – 25 µm"
    with ZipFile(binary) as z:
        z.extractall(extracted)
    # Exercise the installed files without access to a Python installation via PATH.
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(("PYTHON", "QT_", "VIRTUAL_ENV"))}
    env["PATH"] = str(Path(os.environ["SystemRoot"]) / "System32")
    env["QT_QPA_PLATFORM"] = "offscreen"
    exe = extracted / WINDOWS / (APP + ".exe")
    result = subprocess.run([str(exe), "--self-test"], cwd=extracted, env=env, timeout=120)
    if result.returncode:
        log = extracted / "self-test-error.txt"
        raise RuntimeError(log.read_text("utf8") if log.exists() else f"EXE failed: {result.returncode}")
    print("Verified the extracted EXE, GUI, segmentation, training and export.")


def package(frozen, work):
    files = write_archives(frozen, work)
    verify(*files, work)
    dest = ROOT / "dist"
    dest.mkdir(exist_ok=True)
    checks = []
    for path in files:
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        checks.append(f"{digest}  {path.name}\n")
        path.replace(dest / path.name)
        print(dest / path.name)
    (dest / f"{BASE}-SHA256SUMS.txt").write_text("".join(checks), encoding="ascii")


def main():
    if sys.platform != "win32" or platform.machine() != "AMD64" or sys.maxsize < 2**32:
        raise SystemExit("Build on Windows x64 with 64-bit Python 3.13.")
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=ROOT, check=True)
    (ROOT / "build").mkdir(exist_ok=True)
    with TemporaryDirectory(dir=ROOT / "build") as tmp:
        work = Path(tmp)
        package(freeze(work), work)


if __name__ == "__main__":
    main()
