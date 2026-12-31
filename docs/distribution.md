# 本地打包与 GitHub 发布

## 下载和验证

Windows x64 便携包名为 `TransferFilmAnalyzer-0.2.2-windows-x64.zip`。请整体解压，在解压后的目录中运行 TransferFilmAnalyzer.exe。保留 _internal、许可证及第三方说明。首次启动建议先打开内置合成图。应用在本地运行，原始图片无需上传。macOS 目前请按 README 从源码启动。

在下载目录的 PowerShell 中可用以下命令核对 SHA-256。比较输出与发布页相同文件名对应的值。

```powershell
Get-FileHash .\TransferFilmAnalyzer-0.2.2-windows-x64.zip -Algorithm SHA256
```

## 维护者重新打包

在 Windows x64 上使用 64 位 CPython 3.13，在源码根目录打开 PowerShell。以下操作只在本机构建，不会连接 GitHub。安装依赖需要访问软件包索引。

```powershell
python -m venv .venv-build
.\.venv-build\Scripts\python.exe -m pip install -r tools\windows-requirements.txt
.\.venv-build\Scripts\python.exe -m tools.build_windows
```

脚本运行测试、生成程序图标、打包依赖、解压自测，再将两个 ZIP 和 SHA256SUMS.txt 写入 dist。重新打包会更新相同版本的输出。新版本请同步更新 pyproject.toml、transferfilm/__init__.py、说明文件和第三方版本信息。新增源码文件时更新 tools/build_windows.py 中的 FILES 清单。

## 第一次发布

1. 在本机将 source.zip 解压到独立目录。打开包含 README.md 的那一层，核对清单。仅包含程序代码、合成示例、说明、测试和构建工具。不要把自己的 .venv、build、dist、实验图片、导出数据、标注和模型加入仓库。
2. 在 [GitHub 新建仓库](https://github.com/new)，建议名称为 TransferFilmAnalyzer。可先选 Private 进行复核。源码已有 MIT 许可证、README 和 .gitignore，创建空仓库即可。
3. 在仓库的上传文件页面上传解压后的源码目录内容，保留子目录和 .gitignore。也可在解压后的源码根目录执行以下命令，将 YOUR-NAME 替换为 GitHub 用户名。先检查 git status，再提交。
   
   ```powershell
   git init -b main
   git add .
   git status --short
   git commit -m "Release TransferFilmAnalyzer 0.2.2"
   git remote add origin https://github.com/YOUR-NAME/TransferFilmAnalyzer.git
   git push -u origin main
   ```
4. 确认有权公开项目，检查单位和合作方的约定。公开二进制包前核对 [Qt LGPL 说明](https://www.qt.io/development/open-source-lgpl-obligations)。包内含动态库、许可文本和上游源码链接。发布者应保证接收者能持续取得对应源码。可将 [Qt 6.12.1 源码](https://download.qt.io/official_releases/qt/6.12/6.12.1/single/) 和 [PySide6 / Shiboken 6.12.1 源码](https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/) 的对应 .tar.xz 文件随版本提供。
5. 进入 [Releases → Draft a new release](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository)，创建标签 v0.2.2，上传 dist 中的 Windows ZIP、源码 ZIP 和校验文件。发布说明中标明 Windows x64、未签名、仅做过合成图验证。复核附件后再发布。公开仓库中的发布包可供其他人直接下载。

## 建议的发布说明

**TransferFilmAnalyzer v0.2.2** 是面向 PTFE / CrN 显微图像的本地分析工具，支持深色阈值、随机森林、独立织构掩膜、暗角排除及 CSV / Mask 导出。

Windows x64 用户请下载 windows-x64.zip，全部解压后双击 TransferFilmAnalyzer.exe。无需安装 Python。程序未签名，已用合成数据进行功能测试。阈值分割得到的深色候选区域需要结合实验信息复核。
