"""Combine the verified runtime, sources and tests into one desktop ZIP."""
from pathlib import Path, PurePosixPath
from zipfile import ZipFile, ZIP_DEFLATED
from datetime import datetime
import argparse
import hashlib
import json
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]

README = """Braille Studio — 실행 파일·전체 소스·테스트 통합본

먼저 이 ZIP의 압축을 전부 풀어 주세요. ZIP 안에서 EXE만 실행하지 마세요.

1. Windows에서 앱 실행
   이 폴더의 Run-Studio.cmd를 두 번 클릭하세요.
   또는 braille-studio/release/BrailleStudio-win32-x64/BrailleStudio.exe 실행.
   EXE 주변 파일은 함께 보관하세요. Node.js 설치 없이 실행할 수 있습니다.
   처음에는 2D 데모로 열리며 장치에 자동 연결하거나 코일을 구동하지 않습니다.

2. 소스 코드
   braille-studio/src/renderer : React 화면
   braille-studio/src/core     : 한글 점자 변환·A4 배치·2D 데모
   braille-studio/src/main     : Electron·USB 통신
   braille-studio/firmware/BRAILLE_PRINTER/BRAILLE_PRINTER.ino : Arduino IDE 코드
   braille-studio/START_HERE.html : 그림을 포함한 사용 설명
   braille-studio/public/holder/ : A4 고정틀 STL·CAD·조립 설명

3. 단위 테스트 실행
   Node.js 22.19 이상을 설치하고 Run-Tests.cmd를 두 번 클릭하세요.
   또는 터미널에서 braille-studio 폴더로 이동한 뒤 node --test 실행.
   이 단위 테스트에는 npm 의존성 설치나 실제 Uno 연결이 필요하지 않습니다.
   한글 변환, 점 배치, 데모 정지, 가상 USB 통신을 검사합니다.
   포장 직전에 소스만 별도 폴더에 풀어 실행한 결과가 TEST_RESULTS.txt에 있습니다.

4. 추가 통합 테스트
   tools/verify_studio_roundtrip.mjs : 한글 → USB 제어 → 가상 Uno HEX 왕복
   tools/verify_studio_firmware.mjs : 컴파일 HEX의 AVR GPIO 검사
   tools/verify_studio_ui.py : 브라우저 UI 검사
   tools/verify_studio_desktop.cjs : Electron 실행·저장 기능 검사
   validation/ : 기존 검증 결과
   tmp/qa_studio_device/ : AVR 검사에 쓰는 HEX·ELF·해시 정보

   AVR 검사를 실행하려면 이 안내 파일이 있는 폴더에서:
     npm ci --prefix tools/controller_validation
     node tools/verify_studio_roundtrip.mjs
     node tools/verify_studio_firmware.mjs

   UI 검사는 Python Playwright와 Chrome, localhost:5173 개발 서버가 필요합니다.
   Electron 검사는 Python Playwright가 필요합니다. 실행 파일을 인자로 지정하세요:
     node tools/verify_studio_desktop.cjs braille-studio/release/BrailleStudio-win32-x64/BrailleStudio.exe
   소스 개발 실행은 braille-studio에서 npm ci 후 npm start입니다.
   Uno 재컴파일 보조 스크립트는 기존 Windows Arduino IDE 설치 경로를 사용하므로
   다른 PC에서는 설치 경로를 맞추거나 Arduino IDE에서 직접 컴파일하세요.

5. macOS
   Windows EXE는 Windows용입니다. macOS에서는 Node.js 설치 후 터미널에서
   braille-studio 폴더로 이동해 sh Start-Studio.command를 실행하세요.
   첫 의존성 설치에는 인터넷이 필요합니다. 실제 Mac 실행은 아직 미시험입니다.

실물 사용
   Arduino IDE 업로드와 실제 배선은 사용자가 확인한 후 진행합니다.
   실물은 한 셀 출력 뒤 종이를 수동 이동합니다.
   소프트웨어 검증은 실제 코일 전류·발열·종이 성형 성공을 확인한 결과가 아닙니다.
"""

RUN_STUDIO = '@echo off\r\nstart "" "%~dp0braille-studio\\release\\BrailleStudio-win32-x64\\BrailleStudio.exe"\r\n'
RUN_TESTS = '''@echo off
cd /d "%~dp0braille-studio"
where node >nul 2>nul
if errorlevel 1 (
  echo Please install Node.js 22.19 or newer, then run this file again.
  pause
  exit /b 1
)
node --test
set "test_result=%errorlevel%"
echo.
if not "%test_result%"=="0" (echo Tests failed.) else (echo All tests passed.)
pause
exit /b %test_result%
'''.replace('\n', '\r\n')

def safe_member(name):
    part = PurePosixPath(name)
    if part.is_absolute() or '..' in part.parts or any(':' in p for p in part.parts):
        raise ValueError(f'Unsafe archive path: {name}')
    if any(p.lower() in {'.env','.git','.npmrc','credentials.json','token.json','session.json'} for p in part.parts):
        raise ValueError(f'Unexpected private file: {name}')
    return name

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--desktop',type=Path,required=True)
    args=parser.parse_args()
    desktop=args.desktop.resolve()
    if not desktop.is_dir():raise NotADirectoryError(desktop)
    stamp=datetime.now().strftime('%Y-%m-%d')
    scratch=(ROOT/'tmp'/('desktop-bundle-check-'+datetime.now().strftime('%Y%m%d-%H%M%S'))).resolve()
    assert (ROOT/'tmp').resolve() in scratch.parents
    scratch.mkdir(parents=True,exist_ok=False)
    source_zip=ROOT/'output/BrailleStudio_Source_Windows_macOS.zip'
    windows_zip=ROOT/'output/BrailleStudio_Windows.zip'
    with ZipFile(source_zip) as src:
        for item in src.infolist():
            name=safe_member(item.filename)
            destination=(scratch/name).resolve()
            assert scratch in destination.parents
            destination.parent.mkdir(parents=True,exist_ok=True)
            with src.open(item) as incoming,destination.open('xb') as outgoing:
                shutil.copyfileobj(incoming,outgoing)
    tested=subprocess.run(['node','--test'],cwd=scratch/'braille-studio',capture_output=True,encoding='utf-8',errors='replace',timeout=60)
    test_log=tested.stdout+'\n'+tested.stderr
    (scratch/'TEST_RESULTS.txt').write_text(test_log,encoding='utf-8')
    if tested.returncode:raise RuntimeError(test_log)
    assert re.search(r'# fail 0\b',test_log)
    target=desktop/f'BrailleStudio_실행파일_소스_테스트_{stamp}.zip'
    serial=2
    while target.exists():
        target=desktop/f'BrailleStudio_실행파일_소스_테스트_{stamp}_{serial}.zip';serial+=1
    with ZipFile(source_zip) as src,ZipFile(windows_zip) as win,ZipFile(target,'x',ZIP_DEFLATED,compresslevel=6) as out:
        included={}
        for archive,prefix in [(src,''),(win,'braille-studio/')]:
            for item in archive.infolist():
                name=safe_member(prefix+item.filename)
                if name in included:
                    with archive.open(item) as incoming:
                        digest=hashlib.file_digest(incoming,'sha256').hexdigest()
                    assert included[name]==digest,f'Conflicting duplicate: {name}'
                    continue
                digest=hashlib.sha256()
                with archive.open(item) as incoming,out.open('BrailleStudio/'+name,'w',force_zip64=True) as outgoing:
                    while chunk:=incoming.read(1024*1024):digest.update(chunk);outgoing.write(chunk)
                included[name]=digest.hexdigest()
        for name,text in [('처음_읽어주세요.txt',README),('Run-Studio.cmd',RUN_STUDIO),('Run-Tests.cmd',RUN_TESTS),('TEST_RESULTS.txt',test_log)]:
            out.writestr('BrailleStudio/'+name,text.encode('utf-8'))
    with ZipFile(target) as zipped:
        assert zipped.testzip() is None
        names=zipped.namelist()
        for name in ['braille-studio/release/BrailleStudio-win32-x64/BrailleStudio.exe','braille-studio/src/renderer/main.tsx','braille-studio/src/main/device.cjs','braille-studio/tests/device.test.cjs','braille-studio/tests/translation.test.mjs','braille-studio/tests/layout-demo.test.mjs','braille-studio/firmware/BRAILLE_PRINTER/BRAILLE_PRINTER.ino','tools/verify_studio_roundtrip.mjs']:
            assert 'BrailleStudio/'+name in names,name
    report={'archive':str(target),'files':len(names),'bytes':target.stat().st_size,'unitTestsPassed':int(re.search(r'# pass (\d+)',test_log).group(1)),'zipCRC':'passed','freshSourceWithoutNodeModules':True}
    (scratch/'package-result.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))

if __name__=='__main__':main()
