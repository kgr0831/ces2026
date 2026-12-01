"""Independent saved-file checks of the actual printable A4 fixture geometry."""
from pathlib import Path
import hashlib,json,math,sys
import FreeCAD as App
import Part,Mesh

ROOT=Path('C:/CES2026');OUT=ROOT/'output/a4_holder'
sys.path.insert(0,str(OUT))
from nominal_fasteners import interference,hex_prism,placed
V=App.Vector
r=json.loads((OUT/'build_report.json').read_text(encoding='utf-8'))
assert r['native_sha256']==hashlib.sha256((OUT/'A4_holder_assembly.FCStd').read_bytes()).hexdigest()
assert r['step_sha256']==hashlib.sha256((OUT/'A4_holder_assembly.step').read_bytes()).hexdigest()
doc=App.openDocument(str(OUT/'A4_holder_assembly.FCStd'))
all_parts=[o for o in doc.Objects if hasattr(o,'Kind')]
physical=[o for o in all_parts if o.Kind!='reference']
assert len(physical)==36
assert len([o for o in physical if o.Kind=='printed'])==12
assert len([o for o in physical if o.Kind=='hardware'])==24
assert all(o.Shape.isValid() and len(o.Shape.Solids)==1 for o in all_parts)
index={o.Name:o for o in all_parts}
step=Part.read(str(OUT/'A4_holder_assembly.step'))
assert step.isValid() and len(step.Solids)==36
P=r['parameters'];W,H,T=r['overall_mm'];IW,IH=r['opening_mm'];FH=P['foot_height_mm']
IX=(W-IW)/2;IY=(H-IH)/2
paper=index['REFERENCE_A4_Paper'].Shape
assert abs(paper.BoundBox.XLength-210)<1e-6 and abs(paper.BoundBox.YLength-297)<1e-6
assert abs(index['F02_BR'].Shape.BoundBox.XMin-index['F01_BL'].Shape.BoundBox.XMax-P['split_gap_mm'])<1e-6
assert abs(index['F03_TL'].Shape.BoundBox.YMin-index['F01_BL'].Shape.BoundBox.YMax-P['split_gap_mm'])<1e-6
clashes=[]
def compare(name,shape,others,context):
    for o in others:
        volume=interference(shape,o.Shape)
        if volume>.002:clashes.append({**context,'moving':name,'fixed':o.Name,'volume_mm3':volume})
for i,a in enumerate(physical):compare(a.Name,a.Shape,physical[i+1:],{'test':'static'})
compare('paper',paper,physical,{'test':'paper_penetration'})
aperture=Part.makeBox(IW,IH,T+FH+45,V(IX,IY,-FH-1))
compare('central_access_prism',aperture,physical,{'test':'unobstructed_central_opening'})
contacts=[]
for j in r['joints']:
    c=index['C_'+j['id']+'_ToeClamp'].Shape
    gap,points,_=c.distToShape(paper)
    assert gap<1e-6,(j['id'],gap)
    pt=points[0][0]
    assert abs(pt.z-(T+r['paper_nominal_mm'][2]))<1e-6
    assert not (IX<pt.x<IX+IW and IY<pt.y<IY+IH),'Paper contact must have frame support underneath.'
    contacts.append({'clamp':j['id'],'gap_mm':gap,'actual_BRep_contact_xyz_mm':[pt.x,pt.y,pt.z]})

stls=[]
for p in r['print_files']:
    mesh=Mesh.Mesh(str(OUT/'STL'/p['file']))
    bb=mesh.BoundBox
    assert mesh.CountFacets>0 and mesh.isSolid(),p['file']
    assert min(bb.XMin,bb.YMin,bb.ZMin)>-.001,p['file']
    assert max(bb.XLength,bb.YLength)<=180.001,p['file']
    expected=p['bbox_mm']
    actual=[bb.XMin,bb.YMin,bb.ZMin,bb.XMax,bb.YMax,bb.ZMax]
    assert max(abs(a-b) for a,b in zip(actual,expected))<.03,(p['file'],actual,expected)
    stls.append({'file':p['file'],'quantity':p['quantity'],'facets':mesh.CountFacets,'closed_solid':True,
        'measured_STL_build_mm':[bb.XLength,bb.YLength,bb.ZLength]})

def moved(s,shift):s=s.copy();s.translate(shift);return s
def rotated(s,p,angle):s=s.copy();s.rotate(p,V(0,0,1),angle);return s
# Captive nuts go into the uncovered feet before the frame is fitted.
nut_samples=0
feet=[o for o in physical if o.Name.startswith('S_')]
for o in physical:
    if not o.Name.endswith('_Nut'):continue
    for dz in [8,4,1,0]:
        nut_samples+=1;compare(o.Name,moved(o.Shape,V(0,0,dz)),feet,{'test':'nut_loading','z_offset_mm':dz})
# Each whole frame quarter lowers onto feet/nuts, with other quarters in place.
frame_samples=0
frames=[o for o in physical if o.Name.startswith('F0')]
for o in frames:
    stationary=feet+[n for n in physical if n.Name.endswith('_Nut')]+[f for f in frames if f!=o]
    for dz in [20,10,5,0]:
        frame_samples+=1;compare(o.Name,moved(o.Shape,V(0,0,dz)),stationary,{'test':'quarter_loading','z_offset_mm':dz})
# Bolt axial insertion is checked against already-placed printed parts,
# washers and captive nuts. No helical thread/torque proof is claimed.
bolt_samples=0;tool_checks=0;tip_clearances=[]
for fr in r['fasteners']:
    gid=fr['id'];o=index['H_'+gid+'_Bolt'];axis=V(*fr['inward_axis']);under=V(*fr['under_head_xyz_mm'])
    for travel in [24,18,12,6,0]:
        bolt_samples+=1;compare(o.Name,moved(o.Shape,-axis*travel),[p for p in physical if p!=o],
            {'test':'bolt_insertion','travel_mm':travel})
    tool=placed(hex_prism(2.5,25),under-axis*3.2,-axis)
    tool_checks+=1;compare('AF2.5_key_'+gid,tool,physical,{'test':'key_access'})
    clearance=o.Shape.BoundBox.ZMin+FH
    assert clearance>=1.4,(gid,clearance)
    tip_clearances.append({'joint':gid,'screw_tip_above_feet_bottom_mm':clearance})

# To insert the sheet, loosen bolts2mm, lift clamps1mm and turn90deg away
# from each neighboring seam bolt. The same physical
# model is used, with only actual source parts transformed.
open_shapes={}
for o in physical:
    s=o.Shape.copy()
    if o.Name.startswith('C_'):
        j=next(j for j in r['joints'] if j['id']==o.Name[2]);pivot=V(*j['holes'][j['clamp_hole']])
        s=moved(s,V(0,0,1));s=rotated(s,pivot,j['open_angle_deg'])
    elif o.Kind=='hardware' and o.PartType in ['M3x20','M3 washer']:
        fr=next(f for f in r['fasteners'] if f['id']==o.JointID)
        if fr['clamp']:s=moved(s,-V(*fr['inward_axis'])*2)
    open_shapes[o.Name]=s
for name,shape in open_shapes.items():
    for other,other_shape in open_shapes.items():
        if name>=other:continue
        volume=interference(shape,other_shape)
        if volume>.002:clashes.append({'test':'open_pose','moving':name,'fixed':other,'volume_mm3':volume})
clamp_motion_samples=0
for j in r['joints']:
    name='C_'+j['id']+'_ToeClamp';closed=index[name].Shape;pivot=V(*j['holes'][j['clamp_hole']])
    candidates=[('lift',dz,0) for dz in [0,.25,.5,1]]+[
        ('swing',1,j['open_angle_deg']*fraction) for fraction in [0,1/6,2/6,3/6,4/6,5/6,1]]
    for phase,dz,angle in candidates:
        clamp_motion_samples+=1;s=rotated(moved(closed,V(0,0,dz)),pivot,angle)
        for other,fixed in [*open_shapes.items(),('paper',paper)]:
            if other==name:continue
            volume=interference(s,fixed)
            if volume>.002:clashes.append({'test':'clamp_motion','clamp':name,'phase':phase,
                'lift_mm':dz,'yaw_deg':angle,'fixed':other,'volume_mm3':volume})
paper_insert_samples=0
for dz in [20,10,2,0]:
    paper_insert_samples+=1;s=moved(paper,V(0,0,dz))
    for name,shape in open_shapes.items():
        volume=interference(s,shape)
        if volume>.002:clashes.append({'test':'paper_vertical_loading','z_offset_mm':dz,'fixed':name,'volume_mm3':volume})

report={'native_physical_single_solids':36,'native_reference_paper':1,'STEP_single_solids':36,
 'STL_files':stls,'paper_reference_mm':[210,297,r['paper_nominal_mm'][2]],
 'part_build_xy_limit_mm':180,'largest_measured_STL_xy_mm':max(max(p['measured_STL_build_mm'][:2]) for p in stls),
 'central_vertical_access_opening_mm':[IW,IH],'contacts':contacts,
 'nominal_collision_results':clashes,'nut_loading_positions':nut_samples,'frame_quarter_loading_positions':frame_samples,
 'bolt_insertion_positions':bolt_samples,'key_access_checks':tool_checks,'paper_insert_positions':paper_insert_samples,
 'clamp_lift_and_swing_positions':clamp_motion_samples,
 'bolt_tip_clearances':tip_clearances,
 'actual_3D_printing_or_load_test_performed':False,
 'scope_limits':['Nominal rigid geometry and sampled poses only','No helical thread, preload, friction or PLA stiffness model',
    'No actual actuator mount or die alignment qualification','Contact at nominal paper0.2mm; actual fit must be checked'],
 'native_sha256':hashlib.sha256((OUT/'A4_holder_assembly.FCStd').read_bytes()).hexdigest(),
 'step_sha256':hashlib.sha256((OUT/'A4_holder_assembly.step').read_bytes()).hexdigest()}
(OUT/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
App.closeDocument(doc.Name)
print(json.dumps({'physical_solids':36,'STL_files':len(stls),'largest_XY':report['largest_measured_STL_xy_mm'],
    'collisions':clashes,'paper_contacts':len(contacts),'nut_load':nut_samples,'bolt_insert':bolt_samples,'paper_insert':paper_insert_samples},ensure_ascii=False))
assert not clashes,'Fix actual geometry before releasing the holder.'
