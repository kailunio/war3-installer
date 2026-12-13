"""Find and install runtime packages from the configured apt sources."""
import os
import platform
import re
import shutil
import sys
import tempfile
import subprocess
from pathlib import Path


def output(command, env=None):
    try:
        return subprocess.check_output([str(p) for p in command], stderr=subprocess.STDOUT,
                                       env=env, timeout=25).decode('utf-8', errors='replace')
    except subprocess.CalledProcessError as exc:
        raise RuntimeError('{} 退出码 {}\n{}'.format(command[0], exc.returncode,
                           exc.output.decode('utf-8', errors='replace')))


def matches(version, minimum):
    upstream = re.sub(r'^\d+:', '', version.strip())
    match = re.fullmatch(r'(\d+)\.(\d+)(?:\.(\d+))?([+~_-].*)?', upstream)
    if not match:
        return False
    major, minor, patch = (int(value or 0) for value in match.groups()[:3])
    suffix = (match.group(4) or '').lower()
    if re.search(r'(?:alpha|beta|rc\d*|dev|staging|nightly|snapshot|git)', suffix):
        return False
    if suffix.startswith('~') and not suffix.startswith('~repack'):
        return False
    if minimum == '11.0' and minor != 0:
        # Upstream Wine uses 11.1, 11.2, etc. for development releases.
        return False
    target = tuple(map(int, (minimum + '.0').split('.')[:3]))
    return (major, minor, patch) >= target


VERIFIED_MAC_WINE_DEVEL = '11.21'


def checked_wine_version(command, env=None, allowed_devel=None):
    lines = output(command + ['--version'], env=env).splitlines()
    version = next((line.strip()[5:] for line in lines if line.strip().startswith('wine-')), '')
    if version != allowed_devel and not matches(version, '11.0'):
        raise RuntimeError('需要 Wine 11.0 或更新的稳定版，检测到: {}'.format(
            version or '未知版本'))
    return version


def installed_version(package):
    status = subprocess.run(['/usr/bin/dpkg-query', '-W', '-f=${db:Status-Status}\n${Version}', package],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            universal_newlines=True, timeout=10)
    lines = status.stdout.splitlines()
    if status.returncode == 0 and len(lines) == 2 and lines[0] == 'installed':
        return lines[1]
    return ''


def apt_candidate(package):
    env = dict(os.environ, LC_ALL='C')
    policy = output(['/usr/bin/apt-cache', 'policy', package], env=env)
    match = re.search(r'^\s*Candidate:\s*(\S+)', policy, re.MULTILINE)
    return match.group(1) if match and match.group(1) != '(none)' else ''


def select_package(names, version):
    for name in names:
        if not re.fullmatch(r'[a-z0-9][a-z0-9+.-]*(?::[a-z0-9]+)?', name):
            raise RuntimeError('APT 包名无效: {}'.format(name))
    for name in names:
        if matches(installed_version(name), version):
            return name, ''
    for name in names:
        candidate = apt_candidate(name)
        if matches(candidate, version):
            return name, candidate
    raise RuntimeError('当前 APT 软件源没有满足最低版本 {} 的稳定包（查找 {}）。请先配置含该运行时的可信软件源。'
                       .format(version, '、'.join(names)))


def apt_install(needed, confirm=None):
    pkexec = '/usr/bin/pkexec'
    if not os.access(pkexec, os.X_OK):
        raise RuntimeError('本机缺少 pkexec，请启用桌面的 polkit 授权组件')
    message = '将在系统授权后安装：{}'.format('、'.join(needed))
    while True:
        if confirm is not None:
            confirm(message, '授权安装')
        print('请在系统授权窗口确认 apt 安装运行时。', flush=True)
        result = subprocess.run([pkexec, '--disable-internal-agent', '/usr/bin/apt-get',
                                 '-y', '--no-install-recommends', '--no-remove', 'install']
                                + needed, stdin=subprocess.DEVNULL)
        if result.returncode != 126:
            break
        if confirm is None:
            raise RuntimeError('已取消系统授权，可以重新点击安装')
        message = '上次授权已取消。仍待安装：{}'.format('、'.join(needed))
    if result.returncode == 127:
        raise RuntimeError('系统未授权。请确认当前桌面已运行 polkit 图形认证代理')
    if result.returncode != 0:
        raise RuntimeError('apt 安装失败，退出码 {}。请查看上面的 apt 输出。'.format(result.returncode))


def is_elf(path, machine):
    try:
        if not path.is_file() or not os.access(str(path), os.X_OK):
            return False
        with path.open('rb') as stream:
            header = stream.read(20)
        return (len(header) == 20 and header[:6] == b'\x7fELF\x02\x01'
                and int.from_bytes(header[18:20], 'little') == machine)
    except OSError:
        return False


def locate_box(package):
    for line in output(['/usr/bin/dpkg-query', '-L', package]).splitlines():
        path = Path(line)
        if path.name == 'box64' and is_elf(path, 183):
            return path
    raise RuntimeError('APT 包 {} 中没有 ARM64 Box64 可执行文件'.format(package))


def locate_wine(package):
    for line in output(['/usr/bin/dpkg-query', '-L', package]).splitlines():
        path = Path(line)
        if (path.name == 'wine' and is_elf(path, 62)
                and is_elf(path.with_name('wineserver'), 62)):
            wow64 = path.parent.parent / 'lib/wine/i386-windows/ntdll.dll'
            if wow64.is_file():
                return path.parent
    raise RuntimeError('APT 包 {} 缺少 Box64 需要的 amd64 Wine WoW64 运行时，普通 ARM64 Wine 不能代替'
                       .format(package))


def install_runtimes(confirm=None):
    rp16k = (Path('/proc/device-tree/model').is_file()
             and b'Raspberry Pi 5' in Path('/proc/device-tree/model').read_bytes()
             and os.sysconf('SC_PAGE_SIZE') == 16384)
    box_names = ['box64-rpi5arm64ps16k', 'box64'] if rp16k else ['box64']
    box_names.append('war3-box64')
    wine_names = ['wine-wow64', 'wine-amd64-wow64', 'war3-wine-wow64']
    if os.environ.get('WAR3_APT_BOX64_PACKAGE'):
        box_names = [os.environ['WAR3_APT_BOX64_PACKAGE']]
    if os.environ.get('WAR3_APT_WINE_PACKAGE'):
        wine_names = [os.environ['WAR3_APT_WINE_PACKAGE']]
    box, box_version = select_package(box_names, '0.4.4')
    wine, wine_version = select_package(wine_names, '11.0')
    needed = ['{}={}'.format(name, version)
              for name, version in ((box, box_version), (wine, wine_version)) if version]
    if needed:
        print('安装 APT 软件包: {}'.format('、'.join(needed)), flush=True)
        apt_install(needed, confirm)
    else:
        print('已安装所需的 APT 运行时，无需提权', flush=True)
    if not matches(installed_version(box), '0.4.4') or not matches(installed_version(wine), '11.0'):
        raise RuntimeError('apt 结束后未找到符合版本要求的运行时')
    return locate_box(box), locate_wine(wine)


def rosetta_available():
    try:
        return subprocess.run(['/usr/bin/arch', '-x86_64', '/usr/bin/true'],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              timeout=10).returncode == 0
    except subprocess.TimeoutExpired:
        return False


def ensure_rosetta(confirm=None):
    if rosetta_available():
        return
    major = int(platform.mac_ver()[0].split('.')[0] or 0)
    if major >= 28:
        raise RuntimeError('此 macOS 无法启动用于检测的 Intel 程序，本版 Wine 路径需要通用 Rosetta 2')
    command = ['/usr/sbin/softwareupdate', '--install-rosetta']
    if confirm is None and sys.stdin.isatty():
        print('请按 Apple 的提示阅读并确认 Rosetta 许可。', flush=True)
        if subprocess.call(command) == 0 and rosetta_available():
            return
        raise RuntimeError('Rosetta 安装未完成')
    if confirm is not None:
        confirm('Rosetta 尚未安装。请在终端按 Apple 提示阅读并确认许可。', '打开终端')
    # The Apple utility needs a terminal for the license prompt.
    with tempfile.NamedTemporaryFile(prefix='war3-rosetta-', suffix='.command', delete=False) as f:
        helper = Path(f.name)
        f.write(b'#!/bin/sh\n/bin/rm -f "$0"\n/usr/sbin/softwareupdate --install-rosetta\n')
    helper.chmod(0o700)
    if subprocess.call(['/usr/bin/open', '-a', 'Terminal', str(helper)]) != 0:
        if helper.exists():
            helper.unlink()
        raise RuntimeError('请在终端运行 softwareupdate --install-rosetta')
    if confirm is None:
        raise RuntimeError('已打开终端。请按 Apple 提示完成 Rosetta 安装后重试')
    message = '请等待终端中的 Rosetta 安装结束，再点击重新检测。'
    while True:
        confirm(message, '重新检测 Rosetta')
        if rosetta_available():
            return
        message = '尚未检测到 Rosetta。请检查终端提示，安装完成后重新检测。'


# Wine for macOS ships with the installer; path is relative to this installer directory.
BUNDLED_WINE = Path(__file__).resolve().parent.parent / 'thirdparty' / 'wine-stable-11.0_1-macos-x64.tar.xz'
BUNDLED_WINE_SHA256 = 'b50dc50ec7f41d58b115a6b685d4d1315ba3c797bd3aa0f49213f2703cb82388'
BUNDLED_WINE_APP = 'Wine Stable.app'


def install_bundled_wine(confirm=None):
    import hashlib

    target = Path.home() / 'Applications' / BUNDLED_WINE_APP
    if target.exists() or target.is_symlink():
        raise RuntimeError('{} 已存在但未通过 Wine 版本检查，请先移除或修复后重试'.format(target))
    if confirm is not None:
        confirm('未找到可用的 Wine，将用安装包自带的 Wine Stable 11.0 安装到 {}。'.format(target.parent),
                '安装 Wine')
    print('校验自带的 Wine 安装包：{}'.format(BUNDLED_WINE.name), flush=True)
    digest = hashlib.sha256()
    with BUNDLED_WINE.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    if digest.hexdigest() != BUNDLED_WINE_SHA256:
        raise RuntimeError('自带的 Wine 安装包校验失败，请重新下载安装器')
    names = output(['/usr/bin/tar', '-tJf', BUNDLED_WINE]).splitlines()
    if not names or any(not (name == BUNDLED_WINE_APP + '/' or name.startswith(BUNDLED_WINE_APP + '/'))
                        or '..' in Path(name).parts for name in names):
        raise RuntimeError('自带的 Wine 安装包内容异常')
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix='.war3-wine-', dir=str(target.parent)))
    try:
        print('正在解压 Wine，请稍候…', flush=True)
        result = subprocess.run(['/usr/bin/tar', '-xJf', str(BUNDLED_WINE), '-C', str(staging)],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=900)
        if result.returncode != 0:
            raise RuntimeError('解压 Wine 失败：{}'.format(result.stdout.decode('utf-8', 'replace')))
        # The build is not notarized; drop any quarantine copied from the archive.
        subprocess.run(['/usr/bin/xattr', '-dr', 'com.apple.quarantine', str(staging / BUNDLED_WINE_APP)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
        (staging / BUNDLED_WINE_APP).rename(target)
    finally:
        shutil.rmtree(str(staging), ignore_errors=True)
    print('已安装 Wine：{}'.format(target), flush=True)


def mac_wine(confirm=None):
    ensure_rosetta(confirm)
    explicit = os.environ.get('WAR3_MAC_WINE_APP')
    roots = (Path.home() / 'Applications', Path('/Applications'))
    apps = [Path(explicit).expanduser()] if explicit else [p / 'Wine Stable.app' for p in roots]

    def find():
        for app in apps:
            wine = app / 'Contents/Resources/wine/bin'
            if not all(os.access(str(wine / name), os.X_OK) for name in ('wine', 'wineserver')):
                continue
            try:
                version = checked_wine_version([str(wine / 'wine')],
                                               allowed_devel=VERIFIED_MAC_WINE_DEVEL)
                print('检测到 Wine {}：{}'.format(version, app), flush=True)
                return wine
            except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
                print('Wine 检查失败: {}'.format(exc), flush=True)
        return None

    wine = find()
    if wine:
        return wine
    if explicit:
        raise RuntimeError('WAR3_MAC_WINE_APP 指向的应用未通过 Wine 版本检查')
    if not BUNDLED_WINE.is_file():
        raise RuntimeError('安装包缺少 thirdparty/{}，请重新下载完整的安装器'.format(BUNDLED_WINE.name))
    install_bundled_wine(confirm)
    wine = find()
    if not wine:
        raise RuntimeError('Wine 安装后未通过版本检查，请查看日志')
    return wine


def wine_command(box, wine, program='wine'):
    return ([str(box)] if box else []) + [str(wine / program)]


def wine_env(box, wine, prefix, profile):
    env = dict(os.environ)
    paths = [str(wine)] + ([str(box.parent)] if box else []) + [env.get('PATH', '')]
    env.update({
        'PATH': os.pathsep.join(paths),
        'WINEPREFIX': str(prefix),
        'WINESERVER': str(wine / 'wineserver'),
        'WINEDLLOVERRIDES': 'mscoree,mshtml=',
        'WINEDEBUG': env.get('WINEDEBUG', '-all,err+all'),
    })
    if not box:
        env.setdefault('MVK_CONFIG_LOG_LEVEL', '0')
        return env
    env.update(BOX64_X11THREADS='1', BOX64_DYNAREC_STRONGMEM='1')
    deepin = Path('/opt/deepinwine/runtime-amd64')
    if deepin.is_dir():
        paths = [str(deepin / 'lib/x86_64-linux-gnu'), str(deepin / 'usr/lib/x86_64-linux-gnu')]
        paths.extend(filter(None, [env.get('BOX64_LD_LIBRARY_PATH')]))
        env['BOX64_LD_LIBRARY_PATH'] = os.pathsep.join(paths)
    nvidia = Path('/usr/share/glvnd/egl_vendor.d/10_nvidia.json')
    if profile == 'nvidia' and nvidia.is_file():
        env['__EGL_VENDOR_LIBRARY_FILENAMES'] = str(nvidia)
    return env
