# 合成图练习

运行应用后点击 **Open synthetic demo**。示例由 transferfilm/data.py 的 demo() 在内存生成，包含带条纹的底色、蓝绿色椭圆、褐色斜带和暗色圆点。没有真实材料含义。

1. 在 **Dark threshold** 中先设 80，然后设 140，对比绿色区域如何扩大。点击 **Pick from image** 取一个像素，查看其 RGB 和灰度。
2. 试着用 **Texture geometry** 涂出中央褐色斜带，用 **Exclude** 涂一个角。比较 Bearing 与 Valid 的分母。
3. 切换到 **Random forest**。模拟标注时可将底色、椭圆、暗色圆点、斜带依次指定为 1–4 类，各画几笔。点击 **Train model** 并检查叠加效果。
4. 点击 **Save labels**。关闭示例并重新打开，用 **Load labels** 恢复笔迹。

已知面积测试在 tests/test_analysis.py 和 tests/test_gui.py 中独立构造。一个 160 × 80 的矩形里，左侧 40 列灰度为 77，其余灰度为 180。阈值为 77 应检出 0%，阈值为 78 应检出 25%。另一例 100 个像素中排除 10 个、织构 20 个、承载面积 70 个，膜 20 个，预期膜覆盖率为 20 / 70 × 100%。这些数值均只用于回归测试。
