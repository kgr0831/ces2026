"""release/BrailleStudio-win32-x64 + 설치 스크립트 → release/BrailleStudio-Setup-win-x64.zip
먼저 braille-studio에서 npm run package:win."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

STUDIO = Path(__file__).resolve().parents[1] / 'braille-studio'
APP = STUDIO / 'release/BrailleStudio-win32-x64'
OUT = STUDIO / 'release/BrailleStudio-Setup-win-x64.zip'
GUIDE = """Braille Studio 설치

1. 이 ZIP의 압축을 모두 풉니다.
2. Install-BrailleStudio.cmd를 두 번 누릅니다. 관리자 권한은 필요 없습니다.
   바탕화면과 시작 메뉴에 Braille Studio 바로가기가 생기고 앱이 열립니다.
   "Windows의 PC 보호" 창이 뜨면 [추가 정보] → [실행]을 누릅니다 (서명하지 않은 앱).
3. 펌웨어(BRAILLE_PRINTER)를 올린 Uno를 USB로 꽂고, 위쪽 [USB 프린터] → [장치 연결].
   아두이노 시리얼 모니터는 닫아 둡니다. 호환 보드(CH340)는 그 드라이버가 필요할 수 있습니다.

지우기: Uninstall-BrailleStudio.cmd
"""

assert (APP / 'BrailleStudio.exe').exists(), 'npm run package:win 먼저'
with ZipFile(OUT, 'w', ZIP_DEFLATED) as z:
    for f in APP.rglob('*'):
        z.write(f, Path(APP.name) / f.relative_to(APP))
    for name in ['install-windows.ps1', 'Install-BrailleStudio.cmd', 'Uninstall-BrailleStudio.cmd']:
        z.write(STUDIO / 'scripts' / name, name)
    z.writestr('설치 안내.txt', GUIDE.replace('\n', '\r\n').encode('utf-8-sig'))
print(OUT, round(OUT.stat().st_size / 2**20), 'MiB')
