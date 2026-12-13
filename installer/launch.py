#!/usr/bin/env python3
"""Desktop entry for the installed game. Edit only if troubleshooting."""
import fcntl
from datetime import datetime
import json
import os
import resource
import subprocess
import sys
from pathlib import Path

from runtime import wine_command, wine_env


def settings(profile):
    video = {
        'reswidth': 1920, 'resheight': 1080, 'colordepth': 32, 'refreshrate': 60,
        'animquality': 1, 'modeldetail': 1, 'texquality': 1, 'particles': 1,
        'occlusion': 0, 'unitshadows': 0, 'spellfilter': 1,
    }
    if profile == 'mac':
        video.update(reswidth=1280, resheight=800)
    lines = ['Windows Registry Editor Version 5.00', '']
    if profile == 'mac':
        lines += [r'[HKEY_CURRENT_USER\Software\Wine\Mac Driver]',
                  '"RetinaMode"="Y"', '"CaptureDisplaysForFullscreen"="N"',
                  '"CursorClippingLocksWindows"="N"', '"UseConfinementCursorClipping"="Y"']
    else:
        lines += [r'[HKEY_CURRENT_USER\Software\Wine\X11 Driver]', '"UseXVidMode"="N"',
                  '"UseEGL"="{}"'.format('N' if profile == 'mesa-glx' else 'Y')]
    lines += ['', r'[HKEY_CURRENT_USER\Software\Blizzard Entertainment\Warcraft III\Video]']
    lines.extend('"{}"=dword:{:08x}'.format(k, v) for k, v in video.items())
    return ('\r\n'.join(lines) + '\r\n\r\n').encode('utf-16')


def run(info, root, log):
    requested_args = sys.argv[1:]
    box = Path(info['box64']) if info.get('box64') else None
    wine, prefix, executable = (Path(info[k]) for k in ('wine', 'prefix', 'executable'))
    profile = info['profile']
    # Older Mac configurations saved the path to Frozen Throne.exe.
    if profile == 'mac' and executable.name.lower() != 'war3.exe':
        executable = next((path for path in executable.parent.glob('*')
                           if path.name.lower() == 'war3.exe' and path.is_file()), executable)
        if executable.name.lower() != 'war3.exe':
            raise FileNotFoundError('游戏目录里找不到 War3.exe，请在安装器中重新选择。')
    if not executable.is_file():
        raise FileNotFoundError('游戏程序已移动或不可读，请在安装器中重新选择 War3.exe。')
    env = wine_env(box, wine, prefix, profile)
    command = wine_command(box, wine)
    if profile == 'mac':
        env.pop('DYLD_INSERT_LIBRARIES', None)
        env.update(LANG='zh_CN.UTF-8', LC_ALL='zh_CN.UTF-8')
        soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
        target = 65520 * 1024
        if hard != resource.RLIM_INFINITY:
            target = min(target, hard)
        if soft != resource.RLIM_INFINITY and soft < target:
            # Set the limit before exec, while the shell is still using a small stack.
            command = ['/bin/sh', '-c', 'ulimit -S -s "$1" || exit; shift; exec "$@"',
                       'wine-stack', str(target // 1024)] + command
    options = {'env': env, 'stdout': log, 'stderr': subprocess.STDOUT}
    config = root / 'game-defaults.reg'
    marker = root / 'prefix-configured'
    configured = not marker.exists() or marker.read_text(encoding='utf-8') != profile
    if not marker.exists():
        config.write_bytes(settings(profile))
        subprocess.check_call(command + ['reg', 'import', str(config)], timeout=150, **options)
        marker.write_text(profile, encoding='utf-8')
    elif marker.read_text(encoding='utf-8') != profile:
        mode = 'N' if profile == 'mesa-glx' else 'Y'
        subprocess.check_call(command + ['reg', 'add', r'HKCU\Software\Wine\X11 Driver',
                              '/v', 'UseEGL', '/t', 'REG_SZ', '/d', mode, '/f'],
                              timeout=40, **options)
        marker.write_text(profile, encoding='utf-8')
    if profile == 'mac':
        renderer_marker = prefix / '.war3-wine-11.0-renderer-v1'
        if info.get('wine_version') == '11.0' and not renderer_marker.exists():
            subprocess.check_call(command + ['reg', 'add', r'HKCU\Software\Wine\Direct3D',
                                  '/v', 'renderer', '/t', 'REG_SZ', '/d', 'vulkan', '/f'],
                                  timeout=40, **options)
            renderer_marker.touch()
            configured = True
            print('已配置 Wine Direct3D 后端：Vulkan。', file=log, flush=True)
        intro_marker = prefix / '.war3-skip-intro-v1'
        if not intro_marker.exists():
            subprocess.check_call(command + ['reg', 'add',
                                  r'HKCU\Software\Blizzard Entertainment\Warcraft III\Misc',
                                  '/v', 'seenintromovie', '/t', 'REG_DWORD', '/d', '1', '/f'],
                                  timeout=40, **options)
            intro_marker.touch()
            configured = True
    if configured:
        # Start the game in a fresh Wine session so the Mac driver picks up
        # Retina mode from the start; otherwise the cursor stays clipped to the
        # first, smaller window size.
        server = wine_command(box, wine, 'wineserver')
        try:
            subprocess.call(server + ['-w'], timeout=60, **options)
        except subprocess.TimeoutExpired:
            subprocess.call(server + ['-k'], timeout=15, **options)
    if '--prepare' in requested_args:
        return 0
    args = ['-opengl']
    if profile == 'mac' or os.environ.get('WAR3_WINDOWED') == '1':
        args.append('-window')
    args.append('-skipintro')
    game_options = dict(options, cwd=str(executable.parent))
    game_args = [executable.name] + args + requested_args
    if profile == 'mac' and info.get('wine_version') == '11.0':
        # Set the injection after the native shell raises the stack limit.
        libraries = ':'.join(str(root / 'fixes' / name) for name in
                             ('GLCompatibility.dylib', 'NativeCursorFix-v2.dylib'))
        game_command = command[:-1] + ['/usr/bin/env', 'DYLD_INSERT_LIBRARIES=' + libraries,
                                       command[-1]] + game_args
        with subprocess.Popen(game_command, **game_options) as game:
            if os.environ.get('WAR3_WINDOWED') != '1':
                try:
                    helper = command + [str(root / 'fixes/BorderlessHelper.exe')]
                    result = subprocess.call(helper, timeout=20, **options)
                    if result == 8 and game.poll() is None:
                        print('窗口仍在切换，重试无边框助手。', file=log, flush=True)
                        result = subprocess.call(helper, timeout=20, **options)
                    print('无边框助手退出码 {}'.format(result), file=log, flush=True)
                except (OSError, subprocess.TimeoutExpired) as exc:
                    print('无边框助手失败：{}'.format(exc), file=log, flush=True)
            rc = game.wait()
    else:
        rc = subprocess.call(command + game_args, **game_options)
    print('游戏退出，退出码 {}'.format(rc), file=log, flush=True)
    subprocess.call(wine_command(box, wine, 'wineserver') + ['-w'], **options)
    return rc


def main():
    root = Path(__file__).resolve().parent
    if sys.argv[1:] in (['--stop-game'], ['--restore-window']):
        info = json.loads((root / 'config.json').read_text(encoding='utf-8'))
        prefix = root / 'prefix'
        if (info['profile'] != 'mac' or prefix.is_symlink()
                or Path(info['prefix']).resolve() != prefix):
            raise RuntimeError('无法确认游戏的独立 Wine prefix')
        wine = Path(info['wine'])
        env = wine_env(None, wine, prefix, 'mac')
        env.pop('DYLD_INSERT_LIBRARIES', None)
        if sys.argv[1] == '--stop-game':
            return subprocess.call(wine_command(None, wine, 'wineserver') + ['-k'],
                                   env=env, timeout=15)
        helper = root / 'fixes/BorderlessHelper.exe'
        if info.get('wine_version') != '11.0' or not helper.is_file():
            raise RuntimeError('当前配置没有无边框助手')
        return subprocess.call(wine_command(None, wine) + [str(helper), '--restore'],
                               env=env, timeout=15)
    with (root / 'game.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return 0
        info = json.loads((root / 'config.json').read_text(encoding='utf-8'))
        state = Path(info['state'])
        state.mkdir(parents=True, exist_ok=True)
        with (state / 'game.log').open('a', encoding='utf-8') as log:
            try:
                print('{} 启动配置: {}'.format(datetime.now().isoformat(timespec='seconds'),
                                             info['profile']), file=log, flush=True)
                return run(info, root, log)
            except (OSError, subprocess.SubprocessError) as exc:
                print('游戏启动失败: {}'.format(exc), file=log, flush=True)
                return 1


if __name__ == '__main__':
    sys.exit(main())
