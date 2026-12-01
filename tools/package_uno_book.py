"""Package only the intended deliverables; never include local account/config files."""
from pathlib import Path
import hashlib
import json
import zipfile

ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/'output/uno_circuit_and_assembly_revB.zip'
files=[]
for rel in ['output/uno_revB','output/freecad/uno_revB']:
    for p in (ROOT/rel).rglob('*'):
        if p.is_file() and p.suffix.lower() in {
            '.html','.csv','.json','.txt','.png','.jpg','.ino','.fcstd','.step','.stl'}:
            files.append(p)
files.append(ROOT/'output/pdf/uno_assembly_book_revB.pdf')
files.append(ROOT/'tmp/qa_uno_revB/verification.json')
for rel in ['tools/build_uno_book.py','tools/check_uno_book.py','tools/package_uno_book.py',
            'tools/freecad/build_uno_fixture.py','tools/freecad/run_project.py',
            'tools/freecad/README.txt']:
    files.append(ROOT/rel)
for p in (ROOT/'tmp/source/arduino/cad/A000066-cad-files').glob('*'):
    if p.suffix.lower() in {'.brd','.sch','.txt'}:
        files.append(p)
assert len(files)==len(set(files))
assert all(p.is_file() for p in files)
assert all(p.is_relative_to(ROOT) and '.codex' not in p.parts and '.venv-zoo' not in p.parts for p in files)
with zipfile.ZipFile(DEST,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=7) as archive:
    for p in sorted(files):
        archive.write(p,p.relative_to(ROOT).as_posix())
with zipfile.ZipFile(DEST) as archive:
    assert archive.testzip() is None
    assert archive.read('output/pdf/uno_assembly_book_revB.pdf')==(ROOT/'output/pdf/uno_assembly_book_revB.pdf').read_bytes()
print(json.dumps({'archive':str(DEST),'files':len(files),'bytes':DEST.stat().st_size,
                  'sha256':hashlib.sha256(DEST.read_bytes()).hexdigest(),'zip_integrity':'passed'}))
