# Build and distribute TransferFilmAnalyzer

## Verify a download

Download the Windows x64 ZIP and the matching SHA256SUMS file from the [release page](https://github.com/GiazhenChen/TransferFilmAnalyzer/releases/latest). Run the following command in PowerShell from the download directory.

```powershell
Get-FileHash .\TransferFilmAnalyzer-0.2.2-windows-x64.zip -Algorithm SHA256
```

Compare the output with the entry for that exact filename. The checksums cover the Windows and source ZIP files uploaded by the maintainer. GitHub also generates separate source archives.

Extract the entire Windows ZIP. Keep the executable, `_internal`, license files, and third-party notices together. Start **TransferFilmAnalyzer.exe** and select **Open synthetic demo**. For macOS, follow the [source installation instructions](../README.md#run-from-source).

## Build the Windows package

Use 64-bit CPython 3.13 on Windows x64. Run these commands from the source root.

```powershell
python -m venv .venv-build
.\.venv-build\Scripts\python.exe -m pip install -r tools\windows-requirements.txt
.\.venv-build\Scripts\python.exe -m tools.build_windows
```

Dependency installation requires access to a package index. The build runs locally and does not publish anything. It runs the tests, creates the executable icon, bundles the runtime, extracts the ZIP in a temporary directory, and runs a self-test without Python on the search path.

After verification, the script writes two ZIP files and a SHA-256 checksum file to `dist/`. Rebuilding the same version replaces its local outputs. Keep a copy of any published artifacts before rebuilding.

## Release checklist

1. Keep the version consistent in `pyproject.toml`, `transferfilm/__init__.py`, the user guides, and third-party notices.
2. Update the explicit `FILES` list in `tools/build_windows.py` when adding a source file. Inspect the resulting archive and the Git changes. Exclude virtual environments, build directories, experimental images, annotations, trained models, and analysis outputs.
3. Check publication rights and institutional agreements. Review the [Qt licensing guidance](https://www.qt.io/development/open-source-lgpl-obligations). Include the license texts and notices, and maintain access to corresponding library sources. The current build uses [Qt 6.12.1](https://download.qt.io/official_releases/qt/6.12/6.12.1/single/) and [PySide6 and Shiboken 6.12.1](https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/).
4. Commit the reviewed source and verify the target commit on GitHub. From **Releases**, choose **Draft a new release** and select the version tag. See [GitHub release management](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository).
5. Attach the portable ZIP, source ZIP, and checksum file from `dist/`. State the platform, signing status, and scope of testing in English. After publication, verify the public download links, file sizes, and digests.
