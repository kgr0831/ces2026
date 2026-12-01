"""Compile BRAILLE_LIVE for Uno. No USB detection or upload is performed."""
from pathlib import Path
import hashlib,json,subprocess

ROOT=Path(__file__).resolve().parents[1]
CLI=Path('C:/Users/kimga/AppData/Local/Programs/Arduino IDE/resources/app/lib/backend/resources/arduino-cli.exe')
SOURCE=ROOT/'braille-studio/firmware/BRAILLE_LIVE'
QA=ROOT/'tmp/qa_studio_device';QA.mkdir(exist_ok=True)
def run(args):
    r=subprocess.run([str(CLI),*args],capture_output=True,encoding='utf-8',errors='replace')
    if r.returncode:raise RuntimeError(r.stdout+'\n'+r.stderr)
    return r.stdout+r.stderr
version=run(['version']).strip()
log=run(['compile','--fqbn','arduino:avr:uno','--warnings','all',
    '--build-path',str(QA/'build'),'--output-dir',str(QA/'artifacts'),str(SOURCE)])
(QA/'compile.txt').write_text(log,encoding='utf-8')
hexfile=QA/'artifacts/BRAILLE_LIVE.ino.hex'
sketch=SOURCE/'BRAILLE_LIVE.ino'
report={'cli':version,'fqbn':'arduino:avr:uno','upload_performed':False,
    'source':str(sketch.relative_to(ROOT)),'source_sha256':hashlib.sha256(sketch.read_bytes()).hexdigest(),
    'hex':str(hexfile.relative_to(ROOT)),'hex_sha256':hashlib.sha256(hexfile.read_bytes()).hexdigest()}
nm=Path('C:/Users/kimga/AppData/Local/Arduino15/packages/arduino/tools/avr-gcc/7.3.0-atmel3.6.1-arduino7/bin/avr-nm.exe')
symbols=subprocess.run([str(nm),'-n',str(QA/'artifacts/BRAILLE_LIVE.ino.elf')],capture_output=True,text=True,check=True).stdout
millis_line=next(line for line in symbols.splitlines() if line.endswith(' timer0_millis'))
report['timer0_millis_sram_address']=int(millis_line.split()[0],16)-0x800000
(QA/'build.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report))
