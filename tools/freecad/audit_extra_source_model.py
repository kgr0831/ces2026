"""Read-only check of the remaining workspace CAD against the Uno fixture."""
from pathlib import Path
import json
import FreeCAD as App

ROOT=Path('C:/CES2026');OUT=ROOT/'tmp/qa_build_dependency';OUT.mkdir(exist_ok=True)
def inspect(rel):
    doc=App.openDocument(str(ROOT/rel))
    result={}
    for o in doc.Objects:
        if hasattr(o,'Shape') and not o.Shape.isNull():
            s=o.Shape;bb=s.BoundBox
            result[o.Name]={'label':o.Label,'volume_mm3':s.Volume,'solids':len(s.Solids),
                'bbox_mm':[bb.XMin,bb.YMin,bb.ZMin,bb.XMax,bb.YMax,bb.ZMax]}
    App.closeDocument(doc.Name)
    return result
extra=inspect('tools/freecad/CES2026_1.FCStd')
known=inspect('output/freecad/uno_revB/uno_mount_fit_check.FCStd')
different=[]
for name in set(extra)|set(known):
    if name not in extra or name not in known:different.append(name);continue
    a,b=extra[name],known[name]
    if abs(a['volume_mm3']-b['volume_mm3'])>1e-6 or any(abs(x-y)>1e-6 for x,y in zip(a['bbox_mm'],b['bbox_mm'])):
        different.append(name)
result={'extra_file':'tools/freecad/CES2026_1.FCStd','known_file':'output/freecad/uno_revB/uno_mount_fit_check.FCStd',
 'extra_object_count':len(extra),'known_object_count':len(known),'different_geometry_envelopes':sorted(different),
 'scope':'Volume and world bounding boxes only; not a dimensional qualification of supplied hardware',
 'extra_objects':extra,'known_objects':known,'files_saved_or_modified':False}
(OUT/'extra_cad.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k not in ['extra_objects','known_objects']},ensure_ascii=False))
