# Practice with the synthetic image

Select **Open synthetic demo**. The application generates a striped background, blue-green ellipses, a slanted brown band, and dark dots in memory. These shapes have no experimental material identity.

## Compare threshold and classifier results

1. In **Dark threshold**, set the cutoff to 80, then 140. Notice which regions turn green. Use **Pick from image** to inspect the RGB and gray values of a reference pixel.
2. Paint the brown band with **Texture geometry**. Use **Exclude** on one corner. Compare the **Base (px)** values for **Valid** and **Bearing**.
3. Switch to **Random forest**. For this exercise, label the background as class 1, the ellipses as class 2, the dots as class 3, and the band as class 4. Paint a few strokes per class and select **Train model**.
4. Inspect the **Confidence** view around edges. Adjust **Min. confidence** and compare the fraction of uncertain pixels.
5. Save the labels, close the demo, reopen it, and select **Load labels** to restore the strokes.

## Check the arithmetic

The automated tests use separate synthetic images with known areas.

- In a 160 × 80 image, the leftmost 40 columns have gray level 77 and the rest have gray level 180. A cutoff of 77 selects 0%. A cutoff of 78 selects 25%.
- In a 100-pixel image with 10 invalid pixels and 20 valid texture pixels, the bearing area contains 70 pixels. If 20 of those are film, the bearing coverage is 20 / 70 × 100 = 28.57%.

The demo and test images are for software checks only. See the [measurement definitions](../docs/methods.md).
