"""Remove files owned by the Warcraft III launcher installer."""
import fcntl
import json
from pathlib import Path
import plistlib
import shutil

from detect import desktop_directory
from game import (LINUX_ICON, LINUX_SHORTCUT, MAC_BUNDLE_ID, MAC_GAME_APP,
                  bundled_icon, desktop_argument)


def shortcut_paths(host, data, root):
    if host == 'mac':
        app = Path.home() / 'Applications' / MAC_GAME_APP
        desktop = Path.home() / 'Desktop' / MAC_GAME_APP
        paths = []
        owned_app = False
        plist = app / 'Contents/Info.plist'
        if not app.is_symlink() and plist.is_file():
            try:
                owned_app = plistlib.loads(plist.read_bytes()).get('CFBundleIdentifier') == MAC_BUNDLE_ID
            except (OSError, ValueError, plistlib.InvalidFileException):
                pass
        if owned_app or (not app.exists() and not app.is_symlink()):
            if desktop.is_symlink() and desktop.resolve() == app.resolve():
                paths.append(desktop)
        if owned_app:
            paths.append(app)
        return paths

    paths = []
    launcher = 'Exec=' + desktop_argument(root / 'launch.py')
    for path in (desktop_directory() / LINUX_SHORTCUT, data / 'applications' / LINUX_SHORTCUT):
        if path not in paths and not path.is_symlink() and path.is_file():
            if launcher in path.read_text(encoding='utf-8', errors='replace').splitlines():
                paths.append(path)
    icon = data / LINUX_ICON
    if not icon.is_symlink() and icon.is_file() and icon.read_bytes() == bundled_icon():
        paths.append(icon)
    return paths


def removal_paths(host, data, root):
    if root.is_symlink():
        raise RuntimeError('启动配置目录是符号链接，请核对路径：{}'.format(root))
    prefix = root / 'prefix'
    config = root / 'config.json'
    if config.is_file() and not config.is_symlink() and prefix.is_dir() and not prefix.is_symlink():
        executable = json.loads(config.read_text(encoding='utf-8')).get('executable')
        if executable and prefix.resolve() in Path(executable).resolve().parents:
            raise RuntimeError('游戏文件位于独立 Wine prefix 内，请先把游戏移到其他目录。')
    owned = ('launch.py', 'runtime.py', 'game-defaults.reg', 'prefix-configured',
             '__pycache__', 'prefix', 'config.json',
             '恢复普通窗口.command', '强制退出魔兽争霸 III.command')
    if host == 'mac':
        owned += tuple('fixes/' + name for name in (
            'GLCompatibility.c', 'GLCompatibility.dylib', 'NativeCursorFix-v2.m',
            'NativeCursorFix-v2.dylib', 'BorderlessHelper.c', 'BorderlessHelper.exe'))
        if (root / 'fixes').is_symlink():
            raise RuntimeError('补丁目录是符号链接，请核对路径：{}'.format(root / 'fixes'))
    return shortcut_paths(host, data, root) + [
        root / name for name in owned if (root / name).exists() or (root / name).is_symlink()
    ]


def uninstall(host, data, root, events):
    with events.step('remove', '卸载游戏启动程序'):
        paths = removal_paths(host, data, root)
        if not paths:
            print('未找到本安装器创建的启动程序或配置。', flush=True)
            return
        for path in paths:
            print('将移除：{}'.format(path), flush=True)
        events.confirm('将移除快捷方式和独立 Wine 配置，请确认。', '确认卸载', '取消')
        root.mkdir(parents=True, exist_ok=True)
        # Keep the lock files so other processes always lock the same inodes.
        with (root / 'install.lock').open('a') as install_lock, (root / 'game.lock').open('a') as game_lock:
            try:
                fcntl.flock(install_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.flock(game_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise RuntimeError('请先关闭游戏和其他安装任务，再重试卸载。')
            for path in removal_paths(host, data, root):
                if path.is_symlink() or not path.is_dir():
                    path.unlink()
                else:
                    shutil.rmtree(str(path))
                print('已移除：{}'.format(path), flush=True)
            fixes = root / 'fixes'
            if host == 'mac' and fixes.is_dir() and not any(fixes.iterdir()):
                fixes.rmdir()
