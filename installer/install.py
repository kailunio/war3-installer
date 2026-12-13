#!/usr/bin/env python3
"""Command line and desktop front end share this installation entry."""
import argparse
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import traceback

from detect import check_host, profile_for
from game import game_executable, mac_shortcut, shortcuts, write_file
from runtime import (VERIFIED_MAC_WINE_DEVEL, checked_wine_version, install_runtimes,
                     mac_wine, wine_command, wine_env)
from uninstall import uninstall


class InstallCancelled(Exception):
    pass


class InstallEvents:
    def __init__(self, stream):
        self.stream = stream
        self.current_step = ''

    def emit(self, kind, **fields):
        if self.stream is not None:
            print(json.dumps(dict(kind=kind, step=self.current_step, **fields),
                             ensure_ascii=True), file=self.stream, flush=True)

    @contextmanager
    def step(self, name, title):
        self.current_step = name
        self.emit('start', message=title)
        print(title, flush=True)
        try:
            yield
        except InstallCancelled:
            self.emit('cancelled')
            raise
        except Exception as exc:
            self.emit('failed', message=str(exc))
            raise
        else:
            self.emit('done')

    def confirm(self, message, button, cancel_button='取消安装'):
        if self.stream is None:
            print(message + ' 输入 y 确认。', flush=True)
        self.emit('confirm', message=message, button=button, cancel_button=cancel_button)
        expected = 'continue' if self.stream is not None else 'y'
        if sys.stdin.readline().strip().lower() != expected:
            raise InstallCancelled()
        self.emit('resume')


def configure(args, events):
    if args.uninstall:
        host = check_host(require_apt=False)
        data, root = install_paths(host)
        uninstall(host, data, root, events)
        return
    with events.step('check', '检查系统和已解压的游戏目录'):
        host = check_host()
        exe = game_executable(args.game)

    data, root = install_paths(host)
    root.mkdir(parents=True, exist_ok=True)
    with (root / 'install.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('已有一个安装任务正在运行')
        install(args, exe, data, root, host, events)


def install_paths(host):
    home = Path.home()
    data = Path(os.environ.get('XDG_DATA_HOME') or str(home / '.local/share'))
    root = (home / 'Library/Application Support/Warcraft III Installer'
            if host == 'mac' else data / 'war3-arm64')
    return data, root


def install(args, exe, data, root, host, events):
    confirm = events.confirm if events.stream is not None else None
    with events.step('runtime', '准备 Wine 和兼容运行时'):
        cfg, profile, box, wine, prefix, wine_version = prepare_runtime(args, root, host, confirm)
    with events.step('shortcut', '保存启动配置并创建快捷方式'):
        log = create_launchers(data, root, host, cfg, profile, box, wine, prefix, exe, wine_version)
        print('正在初始化游戏的 Wine 配置…', flush=True)
        if subprocess.call([sys.executable, str(root / 'launch.py'), '--prepare'],
                           stdin=subprocess.DEVNULL, timeout=600) != 0:
            raise RuntimeError('初始化 Wine 配置失败，详见游戏日志：{}'.format(log))
    print('安装完成。', flush=True)


def prepare_runtime(args, root, host, confirm):
    cfg = root / 'config.json'
    previous = json.loads(cfg.read_text(encoding='utf-8')) if cfg.is_file() else {}
    if host == 'mac':
        if args.profile != 'auto':
            raise RuntimeError('--profile 只用于 Linux OpenGL 后端')
        profile = 'mac'
        print('新建 Mac 游戏配置: 1280×800 窗口', flush=True)
    else:
        profile = (previous.get('profile') or profile_for('auto')
                   if args.profile == 'auto' else args.profile)
        print('图形方案: {}；默认 1920×1080 全屏'.format(profile), flush=True)
    box, wine = (None, mac_wine(confirm)) if host == 'mac' else install_runtimes(confirm)
    prefix = root / 'prefix'
    env = wine_env(box, wine, prefix, profile)
    version = checked_wine_version(wine_command(box, wine), env=env,
                                   allowed_devel=VERIFIED_MAC_WINE_DEVEL if host == 'mac' else None)
    print('运行时校验通过: Wine {}'.format(version), flush=True)
    if host == 'mac' and version == '11.0':
        print('游戏渲染模式：OpenGL。Wine Direct3D 后端：Vulkan。', flush=True)
    return cfg, profile, box, wine, prefix, version


def create_launchers(data, root, host, cfg, profile, box, wine, prefix, exe, wine_version):
    home = Path.home()
    state = (home / 'Library/Logs/Warcraft III Installer' if host == 'mac' else
             Path(os.environ.get('XDG_STATE_HOME') or str(home / '.local/state')) / 'war3-arm64')
    info = {'executable': str(exe), 'box64': str(box) if box else None, 'wine': str(wine),
            'prefix': str(prefix), 'state': str(state), 'profile': profile, 'wine_version': wine_version}
    for name in ('launch.py', 'runtime.py'):
        write_file(root / name, Path(__file__).with_name(name).read_bytes(),
                   0o755 if name == 'launch.py' else 0o644)
    write_file(cfg, json.dumps(info, ensure_ascii=False, indent=2).encode('utf-8'))
    if host == 'mac':
        if wine_version == '11.0':
            source = Path(__file__).with_name('fixes')
            if (root / 'fixes').is_symlink():
                raise RuntimeError('补丁目录是符号链接，请核对路径：{}'.format(root / 'fixes'))
            for name in ('GLCompatibility.c', 'GLCompatibility.dylib', 'NativeCursorFix-v2.m',
                         'NativeCursorFix-v2.dylib', 'BorderlessHelper.c', 'BorderlessHelper.exe'):
                write_file(root / 'fixes' / name, (source / name).read_bytes())
        desktop = mac_shortcut(root / 'launch.py', Path(sys.executable).absolute())
    else:
        desktop = shortcuts(root / 'launch.py', data)
    print('已创建快捷方式: {}'.format(desktop), flush=True)
    return state / 'game.log'


def main():
    parser = argparse.ArgumentParser(description='安装魔兽争霸 III 到当前 macOS 或 ARM64 Linux 用户目录')
    operation = parser.add_mutually_exclusive_group(required=True)
    operation.add_argument('game', type=Path, nargs='?', help='已解压游戏目录中的 War3.exe')
    operation.add_argument('--uninstall', action='store_true', help='移除启动程序和独立 Wine 配置')
    parser.add_argument('--profile', choices=('auto', 'nvidia', 'mesa', 'mesa-glx'), default='auto')
    parser.add_argument('--event-fd', type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if sys.version_info < (3, 6):
        parser.exit(1, '需要 Python 3.6 或更高版本\n')
    stream = (os.fdopen(args.event_fd, 'w', encoding='utf-8')
              if args.event_fd is not None else None)
    try:
        configure(args, InstallEvents(stream))
    except InstallCancelled:
        parser.exit(2, '已取消本次操作。\n')
    except Exception as exc:
        if os.environ.get('WAR3_INSTALL_TRACEBACK') == '1':
            traceback.print_exc()
        parser.exit(1, '{}失败: {}\n'.format('卸载' if args.uninstall else '安装', exc))
    finally:
        if stream is not None:
            stream.close()


if __name__ == '__main__':
    main()
