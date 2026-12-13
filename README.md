# 魔兽争霸 III 安装器

支持 **Apple Silicon macOS** 和 **ARM64 Debian 系 Linux（含使用 APT 的 UOS）**。
先自行解压经典版《冰封王座》，再在安装器里选择游戏目录中的 `War3.exe`。
游戏文件留在原目录，不会被复制。

## 使用

- **macOS**：解压后打开「魔兽争霸 III 安装器.app」。应用未做 Apple 公证，
  首次打开时请在 Finder 中右键选择「打开」。
- **Linux**：解压后运行 `war3-installer`，旁边的 `installer/` 目录要一起保留。

界面左侧显示三个步骤：检查游戏目录、准备运行时、创建启动入口（含初始化 Wine 配置）。
需要授权或确认时，运行日志框会自动展开，确认按钮就在日志下方。三步完成即安装成功，
主按钮变成「启动游戏」。快捷方式在 Mac 上放进启动台（`~/Applications`）和桌面，
Linux 上放进应用菜单和桌面。

「卸载启动程序」会先在日志中列出要移除的路径，确认后移除快捷方式、启动脚本和
独立 Wine 配置。游戏目录、日志和公共运行时都会保留。

## 运行时

| | Apple Silicon macOS | ARM64 Linux |
|---|---|---|
| 运行时 | Rosetta 2 + Wine Stable 11.0，缺少时把发行包自带的 `thirdparty/wine-stable-11.0_1-macos-x64.tar.xz`（Gcenx 构建）解压到 `~/Applications`，不需要 Homebrew | Box64 0.4.4+ 和 x86-64 Wine 11.0+ WoW64，缺少时通过 APT 和 polkit 安装 |
| 图形 | `-opengl` | `-opengl`，Mesa 或 NVIDIA EGL，可手动选 Mesa GLX |
| 显示 | 游戏内部 `-window`，由 Win32 无边框助手去掉标题栏并铺满屏幕 | 1920×1080 全屏 |
| 日志 | `~/Library/Logs/Warcraft III Installer/` | `~/.local/state/war3-arm64/` |

## 打安装包

需要在 macOS 上打包（Apple Silicon 或 Intel 都可以），因为要用系统自带的 `sips`、`iconutil`、
`ditto` 和 `codesign` 生成 Mac 应用。另外需要 Go（版本见 `go.mod`）、`curl`、`rsync` 和 `zip`。
Linux 版是在 Mac 上交叉编译的，不需要 Linux 机器。

```sh
git clone https://github.com/kailunio/war3-installer.git
cd war3-installer
./build.sh                  # 或 VERSION=2.1 ./build.sh 指定版本号，默认 2.0
```

`build.sh` 会依次：

1. 编译 Mac 版，把 `installer/` 和自带的 Wine 打进「魔兽争霸 III 安装器.app」，生成应用图标，
   做本地签名（没有 Apple 公证）。
2. 如果没有 `thirdparty/wine-stable-11.0_1-macos-x64.tar.xz`，先从
   [Gcenx/macOS_Wine_builds](https://github.com/Gcenx/macOS_Wine_builds/releases/tag/11.0_1)
   下载（约 185 MB），再核对它的 SHA-256 是否和 `installer/runtime.py` 里的
   `BUNDLED_WINE_SHA256` 一致，不一致就停止打包。
3. 交叉编译 Linux ARM64 版，旁边放上 `installer/`（不带 Mac 专用的补丁）。

产物在 `dist/` 下，分享时直接发对应的 ZIP：

| 文件 | 内容 | 大小 |
|---|---|---|
| `war3-installer-macos-arm64.zip` | 「魔兽争霸 III 安装器.app」和使用说明，内含 Wine | 约 186 MB |
| `war3-installer-linux-arm64.zip` | `war3-installer`、`installer/` 和使用说明 | 约 8 MB |

换用新版 Wine 时，替换 `build.sh` 里的下载地址和文件名，以及 `installer/runtime.py` 里的
文件名和 `BUNDLED_WINE_SHA256`。
