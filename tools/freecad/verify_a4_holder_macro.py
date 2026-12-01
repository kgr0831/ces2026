"""Smoke-test the exported macro with only the portable folder assets present."""
from pathlib import Path
import hashlib,json,shutil
import FreeCAD as App

ROOT=Path('C:/CES2026');OUT=ROOT/'output/a4_holder'
before=hashlib.sha256((OUT/'A4_holder_assembly.FCStd').read_bytes()).hexdigest()
TEMP=OUT/'_macro_smoke';TEMP.mkdir(exist_ok=True)
for name in ['A4_holder_assembly.FCStd','Regenerate_A4_Holder.FCMacro','parameters.json','nominal_fasteners.py']:
    shutil.copy2(OUT/name,TEMP/name)
macro=TEMP/'Regenerate_A4_Holder.FCMacro'
code=macro.read_text(encoding='utf-8')
# Emulate a delivery folder on a machine with no source repository path.
code=code.replace("ROOT=Path('C:/CES2026')","ROOT=Path('/nonexistent/a4_holder_portability_test')")
opened=App.openDocument(str(TEMP/'A4_holder_assembly.FCStd'))
exec(compile(code,str(macro),'exec'),{'__file__':str(macro),'__name__':'__main__'})
result=json.loads((TEMP/'build_report.json').read_text(encoding='utf-8'))
check=App.openDocument(str(TEMP/'A4_holder_assembly.FCStd'))
physical=[o for o in check.Objects if hasattr(o,'Kind') and o.Kind!='reference']
assert len(physical)==36
assert all(o.Shape.isValid() and len(o.Shape.Solids)==1 for o in physical)
assert len(list((TEMP/'STL').glob('*.stl')))==7
assert result['static_collisions']==[] and result['paper_collisions']==[]
assert before==hashlib.sha256((OUT/'A4_holder_assembly.FCStd').read_bytes()).hexdigest()
App.closeDocument(check.Name)
report={'standalone_macro_regeneration_succeeded':True,'repository_path_disabled_in_test':True,
    'physical_valid_single_solids':36,'STL_files':7,'original_native_unchanged':True,
    'original_native_sha256':before,'scope':'FreeCAD1.1.4 Windows headless test; macOS GUI execution not tested'}
(OUT/'macro_smoke.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report))
