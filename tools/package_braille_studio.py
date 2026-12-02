"""Package only named project outputs. Never includes credentials or workspace state."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import hashlib,json,tarfile

ROOT=Path(__file__).resolve().parents[1]
APP=ROOT/'braille-studio'
OUT=ROOT/'output'
REPORT=ROOT/'tmp/qa_studio'

def archive(target,items):
    if target.exists():
        raise FileExistsError(f'Choose a new archive name rather than replacing {target}')
    with ZipFile(target,'w',ZIP_DEFLATED,compresslevel=6) as z:
        for source,name in items:z.write(source,name)
    with ZipFile(target) as z:
        assert z.testzip() is None
        names=z.namelist()
        assert not any('/.env' in n or '/.git/' in n or 'api-token' in n.lower() for n in names)
    return {'path':str(target.relative_to(ROOT)),'files':len(names),'bytes':target.stat().st_size,'sha256':hashlib.sha256(target.read_bytes()).hexdigest()}

def main():
    portable=APP/'release/BrailleStudio-win32-x64'
    assert (portable/'BrailleStudio.exe').is_file()
    for name in ['START_HERE.html','README.txt','DESIGN.txt','THIRD_PARTY_NOTICES.txt']:
        assert (APP/name).is_file(),name
    for name in ['packaged-result.json','ui-result.json']:
        assert json.loads((REPORT/name).read_text(encoding='utf8'))['ok']
    for path in (APP/'vendor/liblouis/source').glob('*.tar.gz'):
        with tarfile.open(path,'r:gz') as tf:assert len(tf.getmembers())>10
    docs=[(APP/name,name) for name in ['START_HERE.html','README.txt','DESIGN.txt','THIRD_PARTY_NOTICES.txt']]
    docs += [(p,p.relative_to(APP).as_posix()) for p in (APP/'docs').rglob('*') if p.is_file()]
    items=[(p,('release/BrailleStudio-win32-x64/'+p.relative_to(portable).as_posix())) for p in portable.rglob('*') if p.is_file()]
    items+=docs
    # Beginner guide links and firmware work directly after extracting the Windows ZIP.
    for folder in ['public/holder','firmware']:
        items += [(p,p.relative_to(APP).as_posix()) for p in (APP/folder).rglob('*') if p.is_file()]
    results=[archive(OUT/'BrailleStudio_Windows.zip',items)]
    source=[]
    for folder in ['src','vendor','public','firmware','tests','scripts','docs','dist']:
        source += [(p,'braille-studio/'+p.relative_to(APP).as_posix()) for p in (APP/folder).rglob('*') if p.is_file()]
    for name in ['package.json','package-lock.json','tsconfig.json','vite.config.mjs','index.html','.gitignore','Start-Studio.cmd','Start-Studio.command','START_HERE.html','README.txt','DESIGN.txt','THIRD_PARTY_NOTICES.txt']:
        source.append((APP/name,'braille-studio/'+name))
    selected=['translation_vendor.mjs','translation_browser_probe.py','verify_studio_ui.py','verify_studio_desktop.cjs','verify_studio_firmware.py','verify_studio_roundtrip.mjs','verify_studio_usb.mjs','virtual_uno.mjs','package_braille_studio.py']
    for name in selected:source.append((ROOT/'tools'/name,'tools/'+name))
    for name in ['package.json','package-lock.json']:
        source.append((ROOT/'tools/controller_validation'/name,'tools/controller_validation/'+name))
    for name in ['build.json','artifacts/BRAILLE_PRINTER.ino.hex','artifacts/BRAILLE_PRINTER.ino.elf']:
        source.append((ROOT/'tmp/qa_studio_device'/name,'tmp/qa_studio_device/'+name))
    for folder in ['qa_studio','qa_studio_device']:
        for name in ['ui-result.json','desktop-result.json','packaged-result.json','emulation.json','roundtrip.json','build.json']:
            p=ROOT/'tmp'/folder/name
            if p.is_file():source.append((p,'validation/'+folder+'/'+name))
    results.append(archive(OUT/'BrailleStudio_Source_Windows_macOS.zip',source))
    (OUT/'braille_studio_delivery.json').write_text(json.dumps({'packages':results,'windowsTested':True,'macOSTested':False,'actualHardwareTested':False},ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps(results,ensure_ascii=False))

if __name__=='__main__':main()
