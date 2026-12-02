"""Compile BRAILLE_PRINTER for Uno. No USB detection or upload is performed."""
from pathlib import Path
import hashlib,json,subprocess

ROOT=Path(__file__).resolve().parents[1]
CLI=Path('C:/Users/kimga/AppData/Local/Programs/Arduino IDE/resources/app/lib/backend/resources/arduino-cli.exe')
SOURCE=ROOT/'braille-studio/firmware/BRAILLE_PRINTER'
QA=ROOT/'tmp/qa_studio_device';QA.mkdir(parents=True,exist_ok=True)
def run(args):
    r=subprocess.run([str(CLI),*args],capture_output=True,encoding='utf-8',errors='replace')
    if r.returncode:raise RuntimeError(r.stdout+'\n'+r.stderr)
    return r.stdout+r.stderr
version=run(['version']).strip()
log=run(['compile','--fqbn','arduino:avr:uno','--warnings','all',
    '--build-path',str(QA/'build_printer'),'--output-dir',str(QA/'artifacts'),str(SOURCE)])
(QA/'compile.txt').write_text(log,encoding='utf-8')
hexfile=QA/'artifacts/BRAILLE_PRINTER.ino.hex'
sketch=SOURCE/'BRAILLE_PRINTER.ino'
report={'cli':version,'fqbn':'arduino:avr:uno','upload_performed':False,
    'source':sketch.relative_to(ROOT).as_posix(),'source_sha256':hashlib.sha256(sketch.read_bytes()).hexdigest(),
    'hex':hexfile.relative_to(ROOT).as_posix(),'hex_sha256':hashlib.sha256(hexfile.read_bytes()).hexdigest()}
(QA/'build.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(log[-1500:]);print(json.dumps(report))
