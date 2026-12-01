"""Local handoff archive, explicit allowlist; excludes credentials and settings."""
from pathlib import Path
import hashlib
import json
import zipfile

ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/'output/braille_printer_design_revC.zip'
files=[ROOT/'output/START_HERE.txt']
allowed={'.html','.csv','.json','.txt','.png','.jpg','.ino','.fcstd','.step','.stl'}
for rel in ['output/uno_revB','output/head_revC','output/freecad/uno_revB','output/freecad/head_revC']:
    files += [p for p in (ROOT/rel).rglob('*') if p.is_file() and p.suffix.lower() in allowed]
for rel in ['output/pdf/uno_assembly_book_revB.pdf','output/pdf/head_assembly_review_revC.pdf',
            'output/design_completion_audit.json','tmp/qa_uno_revB/verification.json',
            'tmp/qa_head_revC/verification.json','tmp/qa_head_revC/initial_collision.json',
            'tools/build_uno_book.py','tools/check_uno_book.py','tools/build_head_book.py',
            'tools/check_head_book.py','tools/package_design_revC.py',
            'tools/freecad/build_uno_fixture.py','tools/freecad/build_head_review.py',
            'tools/freecad/audit_head_file.py','tools/freecad/run_project.py',
            'tools/freecad/launch_mcp.py','tools/freecad/README.txt']:
    files.append(ROOT/rel)
files += list((ROOT/'tmp/source/arduino/cad/A000066-cad-files').glob('*'))
assert len(files)==len(set(files))
assert all(p.is_file() and p.is_relative_to(ROOT) for p in files)
assert not any(p.suffix.lower() in {'.fcbak','.dpapi','.env'} or '.codex' in p.parts for p in files)
with zipfile.ZipFile(DEST,'w',zipfile.ZIP_DEFLATED,compresslevel=7) as z:
    for p in sorted(files):z.write(p,p.relative_to(ROOT).as_posix())
with zipfile.ZipFile(DEST) as z:
    assert z.testzip() is None
    for name in ['output/pdf/uno_assembly_book_revB.pdf','output/pdf/head_assembly_review_revC.pdf',
                 'output/freecad/head_revC/head_motion_review_revC.FCStd']:
        assert z.read(name)==(ROOT/name).read_bytes()
print(json.dumps({'archive':str(DEST),'files':len(files),'bytes':DEST.stat().st_size,
    'sha256':hashlib.sha256(DEST.read_bytes()).hexdigest(),'integrity':'passed'}))
