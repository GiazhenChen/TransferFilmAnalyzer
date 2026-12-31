# TransferFilmAnalyzer

Measure candidate PTFE transfer film and wear debris in optical micrographs of CrN surfaces. Use a brightness threshold for a quick inspection or train a random forest from brush annotations. A separate geometry mask lets you measure deposits inside grooves and pits while excluding those features from the load-bearing area.

**[Download for Windows x64](https://github.com/GiazhenChen/TransferFilmAnalyzer/releases/latest)** · [Try the synthetic example](examples/README.md) · [Measurement methods](docs/methods.md) · [Build and release](docs/distribution.md)

![TransferFilmAnalyzer displaying a synthetic surface, a threshold overlay, and area measurements](docs/synthetic-preview.png)

*The screenshot shows generated test data. All image processing runs locally.*

## Get started

1. From **Releases**, download the asset ending in `windows-x64.zip`. Extract the entire archive and keep the `_internal` folder beside `TransferFilmAnalyzer.exe`.
2. Double-click **TransferFilmAnalyzer.exe**. The portable build includes Python and its dependencies. It is unsigned. You can [verify the download](docs/distribution.md#verify-a-download) against the release checksums.
3. Select **Open synthetic demo** to practice or **Open images** to load individual TIFF, PNG, or JPEG micrographs. You can also drag files into the window.
4. Zoom with the mouse wheel, pan with the right or middle mouse button, and press **F** to fit the image.

## Measure coverage

### 1. Define the area to measure

| Feature in the image | Control | Effect on coverage |
| --- | --- | --- |
| Dark corners caused by the optics | **Exclude dark corners** | Only pixels inside the centered circular field remain valid. |
| Scale bars, labels, borders, or other invalid areas | **Exclude** | Removes the marked pixels from both the numerator and denominator. |
| Grooves or pits | **Texture geometry** | Removes the marked pixels from the bearing area while preserving predictions inside the texture. |
| Regions you cannot classify reliably | **Unknown / uncertain** | Reports these pixels separately and retains them in the applicable denominator. |

**Diameter** is a percentage of the longer image dimension. For a 1600 × 1200 image, 90% gives a radius of 720 pixels. Set the field using a reference image acquired under the same optical conditions. **Apply to all** copies the circular field to all open images. Check each image for residual vignetting and scale bars.

Use the cyan **Texture geometry** brush to trace the full footprint of grooves or pits. Purple **Surface texture (RF)** strokes train the classifier. If you already traced the entire footprint with class 4, select **Copy 4 to geometry** in threshold mode. The copy preserves existing geometry and can be undone.

### 2. Choose a segmentation method

#### Dark threshold

Drag the slider, enter a value from 0 to 255, or select **Pick from image** and click a reference pixel. The green overlay marks pixels with brightness strictly below the cutoff. A cutoff of 100 selects gray levels 0 through 99. The default of 128 is an initial setting without experimental calibration.

The cutoff carries over when you switch images. **Opacity** only changes the display. Shadows, scratches, and debris can also appear dark. Confirm the physical interpretation of the selected regions with independent evidence.

#### Random forest

1. Choose **Random forest** and paint examples of at least two classes from **Bare CrN**, **PTFE transfer film**, **PTFE wear debris**, and **Surface texture**. Sample interiors and edges at several locations. Leave ambiguous regions unlabeled or mark them uncertain.
2. Select **Train model**. The classifier learns from the current image and predicts the full image. Unlabeled, uncertain, and excluded pixels do not enter training.
3. Inspect **Segmentation**, **Overlay**, and **Confidence**. Increase **Min. confidence** to mark more predictions uncertain. Refine the training strokes and retrain as needed.
4. Select another image and choose **Predict image** to reuse the model. The model lasts for the current session. Training on the synthetic demo and predicting on imported images are kept separate.

### 3. Review and export

In **Overlay**, **Erase area** restores the original colors under the entire brush stroke and excludes those pixels from coverage. The exclusion persists when you change the threshold. To restore a region, use **Undo** or select **Exclude** in **Annotations** and erase the corresponding strokes. The annotation eraser operates on the selected layer.

For coverage on the load-bearing surface, read the **Bearing** row. **Valid** includes surface texture. **Base (px)** shows the denominator for each row. A dash indicates an empty denominator or a class the model has yet to learn.

- **Save labels** writes a new `.npz` file. **Load labels** checks that the image content matches. Switching images resets the 50-stroke undo history.
- **Export results** creates a new directory containing CSV measurements, full-resolution masks, an overlay, analysis parameters, and annotations. The original image stays unchanged.
- See [mask IDs, area definitions, and reproducibility](docs/methods.md) for details.

## Run from source

Use 64-bit Python 3.11–3.13. Run these commands from the directory containing `pyproject.toml`.

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt "pytest>=8,<10"
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m transferfilm
```

After setup, double-click `Start.cmd` to launch the application again.

**macOS** (source installation, untested)

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt "pytest>=8,<10"
.venv/bin/python -m pytest -q
.venv/bin/python -m transferfilm
```

You can also install the project in an active virtual environment with `python -m pip install ".[test]"` and run `transfer-film-analyzer`. Both launch methods accept image paths as arguments.

## Research scope

The automated tests use synthetic data. Accuracy on experimental micrographs has not been established. For an independent assessment, hold out complete images or specimens and keep related crops together. Record acquisition settings, thresholds, and exclusion criteria before comparing surfaces.

This version trains on one image at a time. It does not include automated validation scores, batch inference, model or project persistence, spatial calibration, illumination correction, or distance measurements along the sliding direction.

## License

The application source is released under the [MIT License](LICENSE). The Windows distribution includes separately licensed libraries. See the [third-party notices](https://github.com/GiazhenChen/TransferFilmAnalyzer/blob/main/tools/THIRD-PARTY.txt).
