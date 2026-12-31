# Measurement methods and file formats

## Image input

Open individual grayscale or color TIFF, PNG, or JPEG files. The application reads the first frame of a multipage TIFF. Split a stack into individual files before analysis. Pixel order follows the stored image without automatic orientation correction.

The working image is RGB8. Grayscale input is replicated across three channels. Unsigned 16-bit values are divided by 257 and rounded to the nearest 8-bit value. This can reduce contrast for data stored in a 16-bit container with a smaller effective range. Images with partially or fully transparent pixels are rejected. No per-image contrast stretching, histogram equalization, or illumination correction is applied.

## Coverage and denominators

Each row reports the number of selected pixels within a specific domain. The percentage is `100 × pixels / denominator_px`.

| Domain | Pixels included |
| --- | --- |
| Image | All pixels in the input image |
| Valid | Image pixels remaining after manual exclusions and the circular field restriction |
| Texture | Valid pixels inside the manual geometry mask or classified as surface texture (class 4), counting overlaps once |
| Bearing | Valid pixels outside Texture |

For example, if 90 pixels are valid and 20 of them are texture, the bearing area is 70 pixels. If 14 of those 70 are film and 7 are uncertain, film coverage is 20% and the uncertain fraction is 10%. Both percentages use the same denominator.

- **Film candidate (dark)** counts pixels below the brightness cutoff after applying uncertainty and exclusions.
- **PTFE transfer film**, **PTFE wear debris**, and **Bare CrN** count the respective random forest predictions.
- **Visible deposit** combines predicted film and wear debris within Bearing. Both classes must have training samples.
- **Texture footprint** measures Texture as a percentage of Valid.
- **Debris in texture** counts class 3 within Texture. The independent geometry mask allows a groove pixel to carry a debris prediction.
- **Excluded** measures all excluded pixels as a percentage of Image. Overlapping exclusions count once.

Uncertain pixels remain in the denominator of their domain. Empty denominators produce an empty percentage in the CSV and a dash in the table. Metrics requiring an untrained class have empty counts and percentages. Rows can overlap or use different denominators. Avoid summing the entire table.

## Masks and annotations

| ID | Label | Meaning |
| --- | --- | --- |
| 0 | Unlabeled | Annotation layer only. These pixels do not enter training. |
| 1 | Bare CrN | Exposed substrate predicted by the forest |
| 2 | PTFE transfer film | Film prediction or dark candidate, depending on the method |
| 3 | PTFE wear debris | Debris predicted by the forest |
| 4 | Surface texture | Texture predicted by the forest |
| 5 | Unknown / uncertain | Manually marked uncertainty or a prediction below the confidence threshold |
| 6 | Exclude | Manual exclusion or outside the selected field. Takes precedence over every other label. |
| 7 | No dark detection | Brightness at or above the cutoff in threshold mode |

The saved `layers` array has type `uint8` and shape `(3, H, W)`. The first plane holds class labels 0–5. The next two are independent binary masks for manual exclusion and texture geometry. A SHA-256 fingerprint of the decoded RGB8 dimensions and pixel values ties each annotation file to its image. File metadata does not enter the fingerprint.

In **Annotations**, manual exclusions appear red. Geometry appears cyan on unlabeled pixels and class 4 strokes. Other class strokes remain visible over geometry. **Copy 4 to geometry** adds existing class 4 strokes to the geometry mask. The layers can then be edited independently. In threshold mode only the geometry mask identifies texture.

In **Overlay**, **Erase area** marks every pixel under the brush as excluded. This immediately changes both Valid and Bearing. In **Annotations**, **Eraser** clears strokes from the selected layer. Changes to exclusions affect an existing model's training samples only after retraining.

The preview and `overlay.png` show the original RGB8 colors under manual exclusions and geometry. **Segmentation** and `mask.png` preserve classifications inside the geometry mask. Manual exclusions have ID 6.

## Circular field of view

**Exclude dark corners** retains pixel centers within a circle centered at `((W − 1) / 2, (H − 1) / 2)`. Its radius in pixels is `max(W, H) × Diameter / 200`. The diameter ranges from 20% to 142% of the longer side. The circle can extend beyond the shorter side.

Pixels outside the circle are excluded from training, the brightness histogram, and the Valid and Bearing domains. This restriction also excludes any deposits outside the circle. It leaves the original brightness values and brush strokes intact.

Annotation format version 2 stores the relative diameter in `field_pct`, with zero for the full image. Version 1 files restore the full field. Changing the field alone does not trigger the unsaved-strokes warning. **Apply to all** copies the relative field setting to all open images and leaves their annotations intact.

## Segmentation methods

### Dark threshold

OpenCV converts RGB8 to grayscale with `COLOR_RGB2GRAY`, approximately the rounded value of `0.299 R + 0.587 G + 0.114 B`. A candidate must satisfy `gray < cutoff`. **Pick from image** samples one source pixel. The histogram shows the square root of each valid pixel count to make sparse brightness levels easier to see. Manual uncertainty and exclusions override threshold decisions.

### Random forest

The classifier uses 18 features. Ten channels come from RGB, HSV, OpenCV 8-bit Lab, and grayscale intensity. At each Gaussian scale of 1 and 3 pixels, four further features describe smoothed intensity, Sobel magnitude, the Laplacian, and local standard deviation. The neighborhood width is 6σ + 1 pixels. Computation uses 512-pixel tiles with a 10-pixel margin where neighboring pixels are available.

The forest uses 80 trees, balanced class weights, and random seed 42. Training uses up to 50,000 randomly selected valid labeled pixels per class from one image. Only classes 1–4 participate. The forest predicts the full image without forcing those predictions to match the training strokes.

**Confidence** displays the maximum predicted class probability, with white near 1. These scores are uncalibrated. Probabilities below **Min. confidence** produce class 5. A model can assign a high score to a material absent from its training set. Check performance on independent images or specimens.

## Export and reproduction

| File | Contents |
| --- | --- |
| `areas.csv` | UTF-8 with BOM. Filter by method, metric, and domain when plotting in Origin. A blank field diameter means the entire frame was used before manual exclusions. |
| `mask.png` | Single-channel, full-resolution class IDs. A standard viewer may display it as nearly black. |
| `valid.png` | Valid pixels in white (255) and exclusions in black (0), before removing texture |
| `geometry.png` | Manual texture geometry in white (255) |
| `overlay.png` | RGB8 image with the chosen overlay opacity. Class 7 retains the original color. |
| `parameters.json` | Image fingerprint, versions, palette, field settings, and segmentation parameters. Forest exports include the training source, sampling counts, seed, model settings, feature order, and feature importance. |
| `annotations.npz` | Current image annotations and field setting |
| `training.npz` | Annotation snapshot from model training, included for forest predictions |

Keep the original images and dependency versions. For threshold analysis, reload the annotations and set the recorded cutoff. For forest analysis, open the training image, load `training.npz`, and retrain. Then open the target image, load its annotations, set the recorded confidence threshold, and predict.

Synthetic exports use a `SYNTHETIC` directory prefix and carry a synthetic flag. They serve only as examples and software checks.
