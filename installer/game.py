"""Validate an existing game directory and create desktop shortcuts."""
import os
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

from detect import desktop_directory

MAC_GAME_APP = '魔兽争霸 III.app'
MAC_BUNDLE_ID = 'local.war3.installer.game'
LINUX_SHORTCUT = 'war3-arm64.desktop'
LINUX_ICON = 'icons/hicolor/256x256/apps/war3-arm64.png'


def game_executable(selected):
    selected = selected.expanduser()
    if selected.name.lower() != 'war3.exe' or not selected.is_file():
        raise RuntimeError('请选择已解压游戏目录里的 War3.exe')
    selected = selected.parent.resolve() / selected.name
    files = {path.name.lower() for path in selected.parent.iterdir() if path.is_file()}
    missing = [name for name in ('game.dll', 'war3.mpq', 'war3x.mpq') if name not in files]
    if missing:
        raise RuntimeError('游戏目录缺少 {}，请完整解压经典版冰封王座。'.format('、'.join(missing)))
    with selected.open('rb') as stream:
        header = stream.read(64)
        if len(header) == 64 and header[:2] == b'MZ':
            stream.seek(struct.unpack_from('<I', header, 60)[0])
            signature = stream.read(6)
        else:
            signature = b''
    if signature != b'PE\x00\x00\x4c\x01':
        raise RuntimeError('所选文件不是经典版需要的 32 位 Windows 程序')
    print('使用已解压的游戏目录: {}'.format(selected.parent), flush=True)
    return selected


def write_file(dest, data, mode=0o644):
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=str(dest.parent), delete=False) as stream:
        temp = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            temp.chmod(mode)
            temp.replace(dest)
        finally:
            if temp.exists():
                temp.unlink()


def desktop_argument(path):
    # The Exec value passes through both .desktop string and argument escaping.
    text = str(path)
    if '\n' in text or '\r' in text:
        raise RuntimeError('安装路径不能包含换行')
    text = text.replace('%', '%%')
    for char in ('\\', '"', '$', '`'):
        text = text.replace(char, '\\' + char)
    return '"' + text.replace('\\', '\\\\') + '"'


def shortcuts(launcher, data_home):
    icon = data_home / LINUX_ICON
    write_file(icon, bundled_icon())
    entry = ('[Desktop Entry]\n'
             'Type=Application\nName=魔兽争霸 III\n'
             'Comment=启动冰封王座\n'
             'Exec={}\nIcon=war3-arm64\n'
             'Terminal=false\nStartupNotify=false\nCategories=Game;StrategyGame;\n'
             ).format(desktop_argument(launcher)).encode('utf-8')
    desktop = desktop_directory() / LINUX_SHORTCUT
    write_file(data_home / 'applications' / LINUX_SHORTCUT, entry)
    write_file(desktop, entry, 0o755)
    gio = shutil.which('gio')
    if gio:
        try:
            subprocess.run([gio, 'set', str(desktop), 'metadata::trusted', 'true'],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
        except (OSError, subprocess.SubprocessError):
            pass
    return desktop


def bundled_icon():
    return Path(__file__).with_name('warcraft-wine.png').read_bytes()


def mac_icon():
    entries = b''
    for kind, name in ((b'ic08', 'warcraft-wine.png'), (b'ic10', 'warcraft-wine-1024.png')):
        path = Path(__file__).with_name(name)
        if path.is_file():
            png = path.read_bytes()
            entries += struct.pack('>4sI', kind, len(png) + 8) + png
    return struct.pack('>4sI', b'icns', len(entries) + 8) + entries


def mac_shortcut(launcher, python):
    import plistlib
    import shlex

    home = Path.home()
    app = home / 'Applications' / MAC_GAME_APP
    desktop = home / 'Desktop' / MAC_GAME_APP
    binary = app / 'Contents/MacOS/Warcraft3'
    info = {
        'CFBundleIdentifier': MAC_BUNDLE_ID,
        'CFBundleName': '魔兽争霸 III',
        'CFBundleExecutable': binary.name,
        'CFBundleIconFile': 'warcraft-wine.icns',
        'CFBundlePackageType': 'APPL',
        'CFBundleVersion': '1',
    }
    plist = app / 'Contents/Info.plist'
    if app.exists() and (not plist.is_file() or
                         plistlib.loads(plist.read_bytes()).get('CFBundleIdentifier')
                         != info['CFBundleIdentifier']):
        raise RuntimeError('已存在另一个同名应用: {}'.format(app))
    if desktop.is_symlink():
        if desktop.resolve() != app.resolve():
            raise RuntimeError('桌面已有其他同名快捷方式: {}'.format(desktop))
    elif desktop.exists():
        raise RuntimeError('桌面已有同名文件: {}'.format(desktop))
    command = '#!/bin/sh\nexec {} {} "$@"\n'.format(
        shlex.quote(str(python)), shlex.quote(str(launcher)))
    write_file(binary, command.encode('utf-8'), 0o755)
    write_file(app / 'Contents/Resources/warcraft-wine.icns', mac_icon())
    write_file(plist, plistlib.dumps(info))
    os.utime(str(app))
    for name, option in (('恢复普通窗口.command', '--restore-window'),
                         ('强制退出魔兽争霸 III.command', '--stop-game')):
        command = '#!/bin/sh\nexec {} {} {}\n'.format(
            shlex.quote(str(python)), shlex.quote(str(launcher)), option)
        write_file(launcher.parent / name, command.encode('utf-8'), 0o755)
    desktop.parent.mkdir(parents=True, exist_ok=True)
    if not desktop.is_symlink():
        desktop.symlink_to(app, target_is_directory=True)
    return desktop
