#!/usr/bin/env python3
"""Build the installer and game icons from art/arthas-portrait.png.

Needs Google Chrome (renders the SVG) and ImageMagick. Writes:
  art/installer-icon-1024.png         installer .app icon (build.sh)
  installer/app-icon.png              installer window and sidebar logo (256)
  installer/warcraft-wine.png         game shortcut icon, Linux (256)
  installer/warcraft-wine-1024.png    game shortcut icon, Mac icns
"""
import base64
import subprocess
import tempfile
from pathlib import Path

ART = Path(__file__).resolve().parent
INSTALLER = ART.parent / 'installer'
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'

BASE = '''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"
     width="1024" height="1024" viewBox="0 0 1024 1024">
  <defs>
    <linearGradient id="gold" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#fff1b8"/>
      <stop offset="0.25" stop-color="#e2b04a"/>
      <stop offset="0.5" stop-color="#8a5a1c"/>
      <stop offset="0.75" stop-color="#e8bd5c"/>
      <stop offset="1" stop-color="#6e4614"/>
    </linearGradient>
    <radialGradient id="corner" cx="0.78" cy="0.78" r="0.4">
      <stop offset="0" stop-color="#000" stop-opacity="0.55"/>
      <stop offset="1" stop-color="#000" stop-opacity="0"/>
    </radialGradient>
    <filter id="shadow" x="-20%" y="-20%" width="140%" height="140%">
      <feDropShadow dx="0" dy="18" stdDeviation="22" flood-color="#000" flood-opacity="0.45"/>
    </filter>
    <filter id="badgeShadow" x="-30%" y="-30%" width="160%" height="160%">
      <feDropShadow dx="0" dy="10" stdDeviation="14" flood-color="#000" flood-opacity="0.6"/>
    </filter>
  </defs>

  <g filter="url(#shadow)"><rect x="100" y="100" width="824" height="824" rx="120" fill="#05080f"/></g>
  <clipPath id="tile"><rect x="100" y="100" width="824" height="824" rx="120"/></clipPath>
  <g clip-path="url(#tile)">
    <image x="100" y="100" width="824" height="824" href="data:image/png;base64,{portrait}"/>
    {corner}
  </g>
  <rect x="101" y="101" width="822" height="822" rx="119" fill="none" stroke="#000" stroke-opacity="0.6" stroke-width="3"/>
  {badge}
</svg>
'''

CORNER = '<rect x="100" y="100" width="824" height="824" fill="url(#corner)"/>'

INSTALL_BADGE = '''<g filter="url(#badgeShadow)">
    <circle cx="768" cy="768" r="132" fill="#05080f"/>
    <circle cx="768" cy="768" r="120" fill="url(#badgeBlue)" stroke="url(#gold)" stroke-width="12"/>
  </g>
  <defs>
    <linearGradient id="badgeBlue" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#5cc2ff"/><stop offset="1" stop-color="#0d4f9e"/>
    </linearGradient>
  </defs>
  <g fill="none" stroke="#ffffff" stroke-width="22" stroke-linecap="round" stroke-linejoin="round"
     transform="translate(768 768) scale(0.72) translate(-768 -768)">
    <path d="M768 696 L768 790"/>
    <path d="M726 752 L768 794 L810 752"/>
    <path d="M716 830 L820 830"/>
  </g>'''

WINE_BADGE = '''<defs>
    <linearGradient id="wine" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#e2324f"/><stop offset="1" stop-color="#7a0718"/>
    </linearGradient>
    <linearGradient id="badgeDark" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#2a1530"/><stop offset="1" stop-color="#0d0812"/>
    </linearGradient>
    <clipPath id="bowl">
      <path d="M708 662 L828 662 C830 742 806 786 768 790 C730 786 706 742 708 662 Z"/>
    </clipPath>
  </defs>
  <g filter="url(#badgeShadow)">
    <circle cx="768" cy="768" r="132" fill="#05080f"/>
    <circle cx="768" cy="768" r="120" fill="url(#badgeDark)" stroke="url(#gold)" stroke-width="12"/>
  </g>
  <g transform="translate(768 762) scale(0.72) translate(-768 -759)">
    <path d="M708 662 L828 662 C830 742 806 786 768 790 C730 786 706 742 708 662 Z" fill="#ffffff" fill-opacity="0.12"/>
    <rect x="700" y="712" width="140" height="90" fill="url(#wine)" clip-path="url(#bowl)"/>
    <ellipse cx="768" cy="712" rx="58" ry="7" fill="#ff6b84" opacity="0.8" clip-path="url(#bowl)"/>
    <path d="M708 662 L828 662 C830 742 806 786 768 790 C730 786 706 742 708 662 Z" fill="none" stroke="#ffffff" stroke-width="9" stroke-linejoin="round"/>
    <path d="M724 678 C722 720 730 748 744 764" fill="none" stroke="#ffffff" stroke-opacity="0.7" stroke-width="7" stroke-linecap="round"/>
    <path d="M768 790 L768 848" stroke="#ffffff" stroke-width="10" stroke-linecap="round"/>
    <path d="M726 856 C740 846 796 846 810 856" fill="none" stroke="#ffffff" stroke-width="10" stroke-linecap="round"/>
  </g>'''


def render(svg, out):
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / 'icon.svg'
        page.write_text(svg, encoding='utf-8')
        subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars',
                        '--default-background-color=00000000', '--force-device-scale-factor=1',
                        '--window-size=1024,1024', '--screenshot=' + str(out), page.as_uri()],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def shrink(src, dst, size):
    subprocess.run(['magick', str(src), '-filter', 'Lanczos', '-resize', '{0}x{0}'.format(size),
                    '-strip', str(dst)], check=True)


def main():
    data = base64.b64encode((ART / 'arthas-portrait.png').read_bytes()).decode('ascii')
    common = dict(portrait=data, corner=CORNER)
    render(BASE.format(badge=INSTALL_BADGE, **common), ART / 'installer-icon-1024.png')
    render(BASE.format(badge=WINE_BADGE, **common), INSTALLER / 'warcraft-wine-1024.png')
    shrink(ART / 'installer-icon-1024.png', INSTALLER / 'app-icon.png', 256)
    shrink(INSTALLER / 'warcraft-wine-1024.png', INSTALLER / 'warcraft-wine.png', 256)


if __name__ == '__main__':
    main()
