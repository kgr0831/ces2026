"""Independently reopen the native CAD and STEP in a separate FreeCAD process."""
from pathlib import Path
import hashlib
import json
import math
import zipfile
import FreeCAD as App
import Part

ROOT=Path(r'C:\CES2026')
OUT=ROOT/'output/freecad/head_revC'
native=OUT/'head_motion_review_revC.FCStd'
step=OUT/'head_motion_review_revC.step'
with zipfile.ZipFile(native) as archive:assert archive.testzip() is None
doc=App.openDocument(str(native))
actual=[o for o in doc.Objects if hasattr(o,'Kind') and o.Kind!='keepout_not_a_part']
references=[o for o in doc.Objects if hasattr(o,'Kind') and o.Kind=='keepout_not_a_part']
assert len(actual)==42 and len(references)==6
records=[]
for obj in actual:
    assert obj.Shape.isValid(),obj.Name
    assert len(obj.Shape.Solids)==1,(obj.Name,len(obj.Shape.Solids))
    records.append({'name':obj.Name,'solids':len(obj.Shape.Solids),'volume_mm3':obj.Shape.Volume})
tips=[]
for n in range(1,7):
    pin=doc.getObject(f'H{n:02}_LFormPunch')
    top=max((v.Point for v in pin.Shape.Vertexes),key=lambda p:p.z)
    expected_x=-1.2 if n<=3 else 1.2
    expected_y=-(((n-1)%3)-1)*2.4
    assert abs(top.z+.2)<1e-6 and abs(top.x-expected_x)<1e-6 and abs(top.y-expected_y)<1e-6,(n,top)
    tips.append({'dot':n,'xyz_mm':[top.x,top.y,top.z]})
imported=Part.read(str(step))
assert imported.isValid() and len(imported.Solids)==42
result={'native_zip_integrity':'passed','independent_freecad_file_reopen':'passed',
    'native_actual_solids':42,'reference_volumes_excluded_from_STEP':6,
    'step_solids':len(imported.Solids),'all_native_parts_single_solid':True,
    'point_tips_read_from_saved_BRep':tips,'parts':records,
    'native_sha256':hashlib.sha256(native.read_bytes()).hexdigest(),
    'step_sha256':hashlib.sha256(step.read_bytes()).hexdigest(),
    'fabrication_released':False,'physical_test':False}
(OUT/'saved_file_audit.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
App.closeDocument(doc.Name)
print(json.dumps({k:v for k,v in result.items() if k not in ['parts','point_tips_read_from_saved_BRep']}))
