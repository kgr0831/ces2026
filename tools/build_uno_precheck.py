"""Compile locally with the installed official Arduino CLI. Never upload."""
from pathlib import Path
import hashlib,json,subprocess

ROOT=Path(__file__).resolve().parents[1]
CLI=Path('C:/Users/kimga/AppData/Local/Programs/Arduino IDE/resources/app/lib/backend/resources/arduino-cli.exe')
CORE=Path('C:/Users/kimga/AppData/Local/Arduino15/packages/arduino/hardware/avr/1.8.8')
QA=ROOT/'tmp/qa_controller_revE';QA.mkdir(exist_ok=True)
sources=[ROOT/'output/uno_revB/software/ALL_OFF_ONLY',ROOT/'output/controller_revE/software/UNO_PRECHECK']
def run(args):
    p=subprocess.run([str(CLI),*args],capture_output=True,encoding='utf-8',errors='replace')
    if p.returncode:raise RuntimeError(p.stdout+'\n'+p.stderr)
    return p.stdout+p.stderr
version=run(['version']).strip()
report={'cli':version,'fqbn':'arduino:avr:uno','core_version':'1.8.8',
    'upload_performed':False,'physical_board_detected_or_used':False,'builds':[]}
for source in sources:
    name=source.name
    dest=QA/name;dest.mkdir(exist_ok=True)
    log=run(['compile','--fqbn','arduino:avr:uno','--warnings','all',
        '--build-path',str(dest/'build'),'--output-dir',str(dest/'artifacts'),str(source)])
    (dest/'compile.txt').write_text(log,encoding='utf-8')
    hexfile=dest/'artifacts'/(name+'.ino.hex')
    assert hexfile.is_file()
    sketch=source/(name+'.ino')
    report['builds'].append({'name':name,'source':str(sketch.relative_to(ROOT)),
        'source_sha256':hashlib.sha256(sketch.read_bytes()).hexdigest(),
        'hex':str(hexfile.relative_to(ROOT)),'hex_sha256':hashlib.sha256(hexfile.read_bytes()).hexdigest(),
        'compile_log':str((dest/'compile.txt').relative_to(ROOT)),
        'core_platform_sha256':hashlib.sha256((CORE/'platform.txt').read_bytes()).hexdigest()})
(QA/'build.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))
