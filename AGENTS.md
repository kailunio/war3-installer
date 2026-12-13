# Notes for agents

- Build/check: `gofmt -l . && go vet ./... && go build -o war3-installer .`
- Linux cross-build: `CGO_ENABLED=0 GOOS=linux GOARCH=arm64 go build -trimpath .`
- Package both ZIPs: `./build.sh` (output in `dist/`).
- Visual check without installing: `WAR3_INSTALLER_DIR=$PWD WAR3_UI_DEMO=<idle|running|prompt|done|failed> WAR3_UI_SCREENSHOT=out.png ./war3-installer` (renders via Go-Gui soft backend).
- `installer/` Python is the install logic shared with the original project; the Go UI talks to it via JSON Lines on fd 3 and replies on stdin.
- Icons: `art/make_icons.py` builds every icon from `art/arthas-portrait.png` (needs Chrome + ImageMagick):  `art/installer-icon-1024.png` (installer .app, download badge), `installer/app-icon.png` (installer window), `installer/warcraft-wine*.png` (installed game shortcut, wine-glass badge).
- Mac release bundles `thirdparty/wine-stable-11.0_1-macos-x64.tar.xz` (gitignored, 185 MB; `build.sh` downloads it from the Gcenx GitHub release when missing and checks the SHA-256) into `Contents/Resources/thirdparty/`; `installer/runtime.py` pins its SHA-256 (`BUNDLED_WINE_SHA256`), update it when replacing the tarball.
