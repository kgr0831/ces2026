import json
from pathlib import Path
import FreeCAD as App,Part,TechDraw
import math
out=Path('C:/CES2026/tmp/qa_head_revD')
result={}
V=App.Vector
f=V(1,-1,1);f.normalize();r=V(0,0,1).cross(f);r.normalize();u=f.cross(r);u.normalize()
m=App.Matrix()
m.A11,m.A12,m.A13=r.x,r.y,r.z
m.A21,m.A22,m.A23=u.x,u.y,u.z
m.A31,m.A32,m.A33=f.x,f.y,f.z
p=V(24.37,10.73,-9)
s=Part.makeSphere(.1,p);comp=Part.makeCompound([s]);rot=comp.copy();rot.transformShape(m)
result['mapping']={'dot':[r.dot(p),u.dot(p),f.dot(p)],'matrix':list(m.A),
 'multVec':str(m.multVec(p)),'center':str(rot.BoundBox.Center)}
for name,point in [('origin',(0,0,0)),('x100',(100,0,0)),('y100',(0,100,0)),('z100',(0,0,100))]:
    s=Part.makeBox(2,4,6,App.Vector(*point))
    raw=TechDraw.projectToSVG(s,App.Vector(0,0,1))
    result[name]=raw
(out/'projection_probe.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result))
