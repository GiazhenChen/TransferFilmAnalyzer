# TransferFilmAnalyzer

本地 PTFE / CrN 光学显微图像分割工具，英文桌面界面。第一阶段 MVP 使用 PySide6、NumPy、OpenCV 和 scikit-learn。支持阈值法与交互式随机森林。运行时不需要网络。代码以 MIT 许可提供，项目中不含实验图像。

![Windows 界面，图中为内置合成示例](docs/synthetic-preview.png)

## Windows 用户快速开始

在 GitHub **Releases → Assets** 中选择名称以 **windows-x64.zip** 结尾的附件。下载后右键选择“全部解压”，打开解压后的文件夹，双击 **TransferFilmAnalyzer.exe**。保留旁边的 **_internal** 文件夹。无需安装 Python。点击 **Open synthetic demo** 即可体验，或用 **Open images** 导入显微原图。

Windows 包没有代码签名。请确认下载来源，可对照同一版本的 SHA256SUMS 文件核对下载。GitHub 的 **Code → Download ZIP** 和 **Source code** 提供源码。macOS 用户目前请按下文从源码运行。

## 从源码启动

本机已配置环境时，在项目目录双击 **Start.cmd**，或在 PowerShell 中运行以下命令。自行打包与 GitHub 发布见[发布说明](docs/distribution.md)。

```powershell
.\.venv\Scripts\python.exe -m transferfilm
```

新环境推荐使用 64 位 Python 3.11–3.13。Windows 安装示例使用已加入 PATH 的 Python。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt "pytest>=8,<10"
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m transferfilm
```

macOS 安装与启动方式如下。当前版本只在 Windows 上实测。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt "pytest>=8,<10"
.venv/bin/python -m pytest -q
.venv/bin/python -m transferfilm
```

也可在项目目录运行 `python -m pip install ".[test]"`，安装后执行 `transfer-film-analyzer`。可在启动命令后追加图片路径。

## 用颜色深浅圈出候选膜

1. 点击 **Open images** 或将原始 TIFF、PNG、JPEG 拖进窗口。使用单张原图分析。只想试用时点击 **Open synthetic demo**，详见[示例](examples/README.md)。
2. 默认进入 **Dark threshold**。拖动亮度滑块或在 **Film if brightness <** 输入 0–255。也可点击 **Pick from image**，在原图上单击一个像素，自动采用该处亮度。参考色块和 RGB 数值可帮助确认取样位置。
3. 严格小于阈值的像素在 **Overlay** 中显示为绿色候选膜。举例，阈值 100 会选中 0–99。要包含 100，输入 101。阈值越高，检出范围越大。初始值 128 只是滑块中点，未经实验标定。直方图表示有效区域内的原始灰度分布。
4. 选 **Exclude** 涂掉标尺、文字、边框等无效区域，选 **Texture geometry** 涂出沟槽或凹坑。选 **Unknown / uncertain** 标记无法判断的区域。点 **Preview** 返回叠加图。1–4 类笔迹只用于随机森林训练，不改变阈值规则。
5. 查看底部 **Film candidate (dark)** 的 **Bearing** 行。**Area (%)** 为候选膜占有效承载面积的百分比。相同阈值会沿用到下一张图。可通过上方 **Opacity** 调整叠加透明度，不改变计算结果。

深色也可能来自磨屑、沟槽阴影、照明不均等。亮区仅表示未达到深色条件。请用独立证据确认暗区能否代表 PTFE，并尽量保持照明、曝光和白平衡一致。不要按期望结论选择阈值。

## 排除镜头暗角

勾选 **Exclude dark corners** 后，圆形有效视场外的区域显示为红色，既不计作膜，也不计入有效区和承载区的分母。**Diameter** 是视场直径相对图片长边的百分比，默认从 90% 开始。例如 1600 × 1200 的图，90% 对应半径 720 px。缩小直径可排除更多边缘。**Valid area** 显示扣除暗角和手工排除区后保留的面积比例。

建议在同一光路和尺寸的空白参考图上确定视场，再用 **Apply to all** 套用至已打开的全部图片。逐张检查边缘、标尺等是否仍有遗漏，必要时用 **Exclude** 补涂。改变训练图视场后请重新训练。取消勾选会恢复整幅视场，手工标注不受影响。视场设置随 **Save labels** 和导出一同保存。

此功能默认关闭，不修改原图亮度。圆外真实沉积也会被排除，结果仅代表所选视场。若需要保留整个视场，请另用均匀参考场实施平场校正。

## 在结果图上直接擦去颜色

在 **Overlay** 视图点击上方的 **Erase area** 或右侧 **Eraser**，调节 **Brush size**，按住左键擦过想排除的区域。整笔范围都会恢复原图底色，写入独立的 Exclude 掩膜，同时从覆盖率分子和分母中排除。重新预览、调整阈值或透明度都不会重新着色。导出的 overlay.png 也保留底色。**Undo** 可撤销。要局部恢复，点击右侧 **Exclude** 进入 Annotations，再用 **Eraser** 擦除红色手工掩膜，返回 **Overlay** 复核。关闭前用 **Save labels** 保存。

仅想取消误标的类别示例时请在 **Annotations** 中选择该类别再使用橡皮擦。要保留沟槽内沉积物用于独立分析，请使用 Texture geometry。修改排除区会立即更新统计，已有随机森林的训练样本在再次训练时才会更新。

## 人工标注与随机森林

**排除沟槽和凹坑** 时直接用青色的 **Texture geometry** 涂出完整范围。在阈值模式下，紫色第 4 类是随机森林样本。如果已用第 4 类画好完整织构，点击结果表上方的 **Copy 4 to geometry**，把当前图的第 4 类笔迹加入几何层。保留原笔迹与既有几何，可撤销。仅画了训练样本时，请先确认范围，复制不会自动补齐边缘。用 **Save labels** 保存更新后的标注。

**Valid** 显示含织构的有效区覆盖率，**Bearing** 显示扣除织构后的承载区覆盖率。看承载面请读 Bearing 行。若载入旧版 .npz 标注，需重新设置原来的亮度阈值。切换到 **Annotations** 检查青色几何覆盖范围。**Overlay** 中手工几何区域保留原色。

1. 选择 **Random forest**，点击类别即启用 **Brush**。选 **Brush size** 设置原图像素直径，使用奇数。左键拖动画线，滚轮缩放，右键或中键拖动平移，**Fit** 或 F 恢复全图。
2. 在当前图上给至少两个 1–4 类画有代表性的样本，建议在多个位置标注各类内部和边缘。只涂有把握的区域。类别 5、无效区及未标注像素均不参加训练。需要统计沟槽内磨屑时，用独立几何层标出沟槽，在同一位置可以再画第 3 类。
3. 选 **Eraser** 擦除所选层。第 1–5 类共享一个语义层，两个独立掩膜分别擦除。**Undo / Redo** 支持最近 50 笔，切图后重置撤销记录。**Save labels** 存为新的 .npz 文件，**Load labels** 仅载入与当前图像内容匹配的标注。
4. 点击 **Train model**，只用当前图训练，完成后自动预测整张图。用视图菜单检查 **Original / Annotations / Segmentation / Overlay / Confidence**。提高 **Min. confidence** 会把更多低分像素归为不确定。回到训练图补充笔迹后重新训练。
5. 切换到另一张图，点 **Predict image** 使用已有模型。切换图像会清空预览，保留各图的标注。模型只在本次运行中保存。修改训练图的语义笔迹后，需要重新训练。合成演示与导入图禁止交叉预测。

## 保存与复核

点击 **Export results** 选择父文件夹。每次创建新目录，保留原图和以往结果。CSV 可用 Origin 打开。Mask 是原始分辨率的单通道编号图，在普通看图软件中看起来接近黑色，可查看 overlay.png 核对。详见[指标、掩膜编码与复现说明](docs/methods.md)。

训练图的拟合效果不能代表独立验证结果。请按整张原图或独立试样留出验证集，同源裁片不要跨组。第一阶段暂未实现验证集评分、批量预测、模型文件与完整项目恢复、空间标定、预处理面板和沿滑动方向的距离分析。未在真实样本上验证识别精度。
