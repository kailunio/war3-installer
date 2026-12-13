"""Identify the machine and choose a graphics configuration."""
import os
import platform
from pathlib import Path
import shutil
import subprocess


def os_release():
    path = Path('/etc/os-release')
    if not path.is_file():
        return {}
    pairs = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        key, sep, value = line.partition('=')
        if sep:
            pairs[key] = value.strip('"\'')
    return pairs


def check_host(require_apt=True):
    if os.geteuid() == 0:
        raise RuntimeError('请用将要玩游戏的桌面用户运行安装器')
    system = platform.system()
    if system == 'Darwin' and platform.machine() == 'arm64':
        print('系统 macOS {}；Apple Silicon'.format(platform.mac_ver()[0]), flush=True)
        return 'mac'
    if system != 'Linux' or platform.machine() not in ('aarch64', 'arm64'):
        raise RuntimeError('支持 Apple Silicon macOS 与使用 APT 的 ARM64 Linux')
    if not require_apt:
        return 'linux'
    if not all(Path(tool).is_file() for tool in ('/usr/bin/dpkg-query', '/usr/bin/apt-get', '/usr/bin/apt-cache')):
        raise RuntimeError('需要提供 apt 和 dpkg 的 Linux 发行版')
    info = os_release()
    families = {info.get('ID', '')} | set(info.get('ID_LIKE', '').split())
    if not families.intersection({'debian', 'ubuntu', 'uos', 'deepin'}):
        raise RuntimeError('Linux 只支持 Debian 系发行版及使用 APT 的 UOS')
    print('系统 {}；{}；内存页 {} 字节；桌面 {}'.format(
        info.get('PRETTY_NAME', 'Linux'), platform.machine(), os.sysconf('SC_PAGE_SIZE'),
        os.environ.get('XDG_SESSION_TYPE', '未知')), flush=True)
    return 'linux'


def profile_for(requested):
    if requested != 'auto':
        return requested
    devices = Path('/sys/bus/pci/devices')
    for vendor in devices.glob('*/vendor'):
        try:
            if vendor.read_text().strip() == '0x10de' and vendor.with_name('class').read_text().startswith('0x03'):
                if Path('/usr/share/glvnd/egl_vendor.d/10_nvidia.json').is_file():
                    return 'nvidia'
        except OSError:
            continue
    return 'mesa'


def desktop_directory():
    xdg = shutil.which('xdg-user-dir')
    if xdg:
        try:
            result = subprocess.check_output([xdg, 'DESKTOP'], timeout=5).decode().strip()
            if result and Path(result).is_absolute() and Path(result) != Path.home():
                return Path(result)
        except (OSError, subprocess.SubprocessError, UnicodeError):
            pass
    return Path.home() / 'Desktop'
