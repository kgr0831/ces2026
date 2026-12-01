"""Add actual nominal M3 envelopes to the previous head and measure clashes."""
import csv
import json
import sys
from pathlib import Path
import FreeCAD as App
import Part

ROOT=Path(r'C:\CES2026')
sys.path.insert(0,str(ROOT/'tools/freecad'))
from fastener_shapes import schedule,populate,interference,serial_group,DIMENSIONS,SOURCES

OUT=ROOT/'tmp/qa_fasteners_revD'
OUT.mkdir(parents=True,exist_ok=True)
doc=App.openDocument(str(ROOT/'output/freecad/head_revC/head_motion_review_revC.FCStd'))
with (ROOT/'output/freecad/head_revC/point_coordinates.csv').open(encoding='utf-8-sig',newline='') as f:
    coords=list(csv.DictReader(f))
core=[o for o in doc.Objects if hasattr(o,'Kind') and o.Kind!='keepout_not_a_part']
groups=schedule(coords)
hardware=populate(doc,groups)
collisions=[]
for part in hardware:
    for other in core:
        vol=interference(part.Shape,other.Shape)
        if vol>.002:collisions.append({'hardware':part.Name,'other':other.Name,'volume_mm3':vol})
for i,a in enumerate(hardware):
    for b in hardware[i+1:]:
        vol=interference(a.Shape,b.Shape)
        if vol>.002:collisions.append({'hardware':a.Name,'other':b.Name,'volume_mm3':vol})
probe={}
try:
    import TechDraw
    probe['projectToSVG_doc']=str(TechDraw.projectToSVG.__doc__)[:2200]
    drawing=TechDraw.projectToSVG(Part.makeBox(10,12,6),App.Vector(1,-1,1))
    (OUT/'native_projection_probe.svg').write_text(drawing,encoding='utf-8')
    probe['native_hidden_line_projection']=True
except Exception as exc:probe['error']=str(exc)
report={'source':'Saved RevC plus nominal M3 fastener geometry',
    'dimensions':DIMENSIONS,'sources':SOURCES,'hardware_parts':len(hardware),
    'fastener_groups':[serial_group(g) for g in groups],
    'collisions':collisions,'projection_probe':probe,
    'fabrication_released':False,'physical_measurements':False}
(OUT/'initial_fastener_collisions.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
App.closeDocument(doc.Name)
print(json.dumps({'hardware_parts':len(hardware),'collisions':len(collisions),'projection':probe}))
