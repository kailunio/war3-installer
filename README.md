# 魔兽争霸 III ARM64 安装器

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

## 开发

- `main.go`、`view.go`、`theme.go`、`state.go`、`runner.go`：Go 图形界面（[Go-Gui](https://github.com/go-gui-org/go-gui)，不需要 cgo）。
- `installer/`：Python 安装逻辑，只用 Python 3.6+ 标准库，可单独运行：
  `python3 installer/install.py "/游戏目录/War3.exe"`。

```sh
go build -o war3-installer . && WAR3_INSTALLER_DIR=$PWD ./war3-installer   # 本地运行
./build.sh                                                                # 生成 dist/ 下的两个 ZIP
```

界面截图（不实际安装）：

```sh
WAR3_INSTALLER_DIR=$PWD WAR3_UI_DEMO=prompt WAR3_UI_SCREENSHOT=/tmp/ui.png ./war3-installer
```

`WAR3_UI_DEMO` 可选 `idle`、`running`、`prompt`、`done`、`failed`。
