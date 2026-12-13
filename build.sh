#!/bin/sh
# Build the macOS .app and the Linux ARM64 folder, then zip both into dist/.
set -eu
cd "$(dirname "$0")"
app_name="魔兽争霸 III 安装器.app"
version="${VERSION:-2.0}"
rm -rf dist
mkdir -p dist

mac="dist/war3-installer-macos-arm64"
app="$mac/$app_name"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
CGO_ENABLED=0 GOOS=darwin GOARCH=arm64 go build -trimpath -ldflags "-s -w" -o "$app/Contents/MacOS/war3-installer" .
rsync -a --exclude __pycache__ --exclude '*.pyc' installer "$app/Contents/Resources/"
# Wine for macOS; runtime.py finds it at ../thirdparty relative to installer/.
wine_tarball=thirdparty/wine-stable-11.0_1-macos-x64.tar.xz
wine_url=https://github.com/Gcenx/macOS_Wine_builds/releases/download/11.0_1/wine-stable-11.0_1-macos-x64.tar.xz
wine_sha=$(sed -n "s/^BUNDLED_WINE_SHA256 = '\([0-9a-f]*\)'$/\1/p" installer/runtime.py)
if [ ! -f "$wine_tarball" ]; then
	echo "未找到 ${wine_tarball}，从 ${wine_url} 下载"
	mkdir -p thirdparty
	curl -fL --retry 3 -o "$wine_tarball.part" "$wine_url"
	mv "$wine_tarball.part" "$wine_tarball"
fi
if [ "$(shasum -a 256 "$wine_tarball" | cut -d' ' -f1)" != "$wine_sha" ]; then
	echo "$wine_tarball 的 SHA-256 与 installer/runtime.py 中的 BUNDLED_WINE_SHA256 不一致" >&2
	exit 1
fi
mkdir -p "$app/Contents/Resources/thirdparty"
cp "$wine_tarball" "$app/Contents/Resources/thirdparty/"
iconset="$(mktemp -d)/AppIcon.iconset"
mkdir -p "$iconset"
for size in 16 32 128 256 512; do
	sips -z $size $size art/installer-icon-1024.png --out "$iconset/icon_${size}x${size}.png" >/dev/null
	sips -z $((size * 2)) $((size * 2)) art/installer-icon-1024.png --out "$iconset/icon_${size}x${size}@2x.png" >/dev/null
done
iconutil -c icns "$iconset" -o "$app/Contents/Resources/AppIcon.icns"
cat > "$app/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>CFBundleExecutable</key><string>war3-installer</string>
	<key>CFBundleIdentifier</key><string>local.war3.installer</string>
	<key>CFBundleName</key><string>魔兽争霸 III 安装器</string>
	<key>CFBundlePackageType</key><string>APPL</string>
	<key>CFBundleIconFile</key><string>AppIcon</string>
	<key>CFBundleShortVersionString</key><string>$version</string>
	<key>CFBundleVersion</key><string>$(date +%Y%m%d)</string>
	<key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
PLIST
cp README.md "$mac/使用说明.md"
xattr -cr "$app"
if command -v codesign >/dev/null 2>&1; then codesign --force --deep --sign - "$app"; fi
(cd dist && ditto -c -k --keepParent war3-installer-macos-arm64 war3-installer-macos-arm64.zip 2>/dev/null \
	|| zip -qry war3-installer-macos-arm64.zip war3-installer-macos-arm64)

linux="dist/war3-installer-linux-arm64"
mkdir -p "$linux"
CGO_ENABLED=0 GOOS=linux GOARCH=arm64 go build -trimpath -ldflags "-s -w" -o "$linux/war3-installer" .
rsync -a --exclude __pycache__ --exclude '*.pyc' --exclude fixes --exclude warcraft-wine-1024.png installer "$linux/"
cp README.md "$linux/使用说明.md"
(cd dist && zip -qry war3-installer-linux-arm64.zip war3-installer-linux-arm64)
ls -lh dist/*.zip
