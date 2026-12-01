"""Saved-file checks including nominal fasteners, sampled motion and access.

Access is a declared geometric probe, not proof that an unknown real tool fits.
The bench, hands, print tolerances, forces and screw thread helix are excluded.
"""
import csv
import hashlib
import json
import math
import sys
from pathlib import Path
import FreeCAD as App
import Part
import MeshPart

ROOT=Path(r'C:\CES2026');OUT=ROOT/'output/freecad/head_revD'
sys.path.insert(0,str(ROOT/'tools/freecad'))
from fastener_shapes import interference,hex_prism,placed
V=App.Vector
doc=App.openDocument(str(OUT/'head_fastened_revD.FCStd'))
build=json.loads((OUT/'build_review.json').read_text(encoding='utf-8'))
actual=[o for o in doc.Objects if hasattr(o,'Kind')]
assert len(actual)==169
assert all(o.Shape.isValid() and len(o.Shape.Solids)==1 for o in actual)
step=Part.read(str(OUT/'head_fastened_revD.step'))
assert step.isValid() and len(step.Solids)==169
with (OUT/'point_coordinates.csv').open(encoding='utf-8-sig',newline='') as f:coords=list(csv.DictReader(f))
index={o.Name:o for o in actual}
def obj(n):return index[n]
def vector(a):return V(*a)
def moved(shape,shift):
    s=shape.copy();s.translate(shift);return s
def rotated(shape,center,axis,angle):
    s=shape.copy();s.rotate(center,axis,math.degrees(angle));return s
def role(o):
    if hasattr(o,'MotionRole'):return o.MotionRole
    for n in range(1,7):
        if o.Name in [f'J{n:02}_Lever',f'K{n:02}_RemovableKeeper']:return f'lever{n}'
        if o.Name==f'H{n:02}_LFormPunch':return f'pin{n}'
    if o.Name=='D01_MovingDieCarrier':return 'die'
    if o.Name=='T01_UpperToggleLink':return 'upper_link'
    if o.Name=='T02_LowerToggleLink':return 'lower_link'
    for n in [1,2]:
        if o.Name in [f'W{n:02}_RockerAndEmptyWeightCup',f'W{n:02}_CupCover']:return f'balance{n}'
    return 'fixed'
roles={o.Name:role(o) for o in actual}
def compare(moving,stationary,context,out):
    for name,shape in moving:
        for other in stationary:
            vol=interference(shape,other.Shape)
            if vol>.002:out.append({**context,'a':name,'b':other.Name,'volume_mm3':vol})
    for i,(an,a) in enumerate(moving):
        for bn,b in moving[i+1:]:
            vol=interference(a,b)
            if vol>.002:out.append({**context,'a':an,'b':bn,'volume_mm3':vol})

tips=[];punch_samples=[];punch_clashes=[]
for row in coords:
    n=int(row['dot']);arm=float(row['output_arm_mm']);z=float(row['tier_z'])
    p=V(float(row['pivot_x']),float(row['pivot_y']),z)
    ip=V(float(row['input_x']),float(row['input_y']),z);u=ip-p;u.normalize();axis=V(-u.y,u.x,0)
    assert abs(float(row['input_arm_mm'])/arm-2)<1e-8
    top=max((v.Point for v in obj(f'H{n:02}_LFormPunch').Shape.Vertexes),key=lambda p:p.z)
    assert abs(top.x-float(row['read_x']))<1e-6 and abs(top.y-float(row['cad_y']))<1e-6 and abs(top.z+.2)<1e-6
    tips.append({'dot':n,'xyz_mm':[top.x,top.y,top.z]})
    movers=[o for o in actual if roles[o.Name] in [f'lever{n}',f'pin{n}']]
    fixed=[o for o in actual if o not in movers]
    for fraction in [0,.25,.5,.75,1]:
        theta=math.asin(1.2/arm)*fraction;sn,cs=math.sin(theta),math.cos(theta)
        radial=math.sqrt(1-(sn*abs(u.x))**2)
        lo=(-1.2+sn*(arm-.1*abs(u.x))+radial)/cs-.2
        hi=(1.2+sn*(arm-4*abs(u.x))-radial)/cs-.2
        assert lo<hi
        for bound,delta in [('lower',lo+.003),('upper',hi-.003)]:
            context={'dot':n,'theta_deg':math.degrees(theta),'bound':bound,'pin_z_shift_mm':delta}
            punch_samples.append(context)
            moving=[(o.Name,moved(o.Shape,V(0,0,delta)) if roles[o.Name]==f'pin{n}' else rotated(o.Shape,p,axis,theta)) for o in movers]
            compare(moving,fixed,context,punch_clashes)

turn=App.Rotation(V(0,0,1),90)
def tv(v):return turn.multVec(v)
h0=math.sqrt(225-.6**2);az=43;bz0=az-2*h0;kz0=az-h0
def cam_angle(lift):
    lo,hi=-.1,.2
    for _ in range(55):
        t=(lo+hi)/2
        if 20*math.sin(t)+3*(math.cos(t)-1)<lift:lo=t
        else:hi=t
    return (lo+hi)/2
toggle_samples=[];toggle_clashes=[];contacts=[]
for k in [.6,.3,0,-1,-2,-3,-4,-5]:
    h=math.sqrt(225-k*k);dz=(az-2*h)-bz0;dk=tv(V(k-.6,0,az-h-kz0))
    theta=cam_angle(dz)
    moving=[];movers=[]
    for o in actual:
        r=roles[o.Name]
        if r=='die':s=moved(o.Shape,V(0,0,dz))
        elif r=='knee':s=moved(o.Shape,dk)
        elif r=='upper_link':
            a=tv(V(0,-2.2,az));rot=App.Rotation(tv(V(.6,0,-h0)),tv(V(k,0,-h)))
            s=rotated(o.Shape,a,rot.Axis,rot.Angle)
        elif r=='lower_link':
            b=tv(V(0,2.2,bz0+dz));rot=App.Rotation(tv(V(.6,0,h0)),tv(V(k,0,h)))
            s=rotated(moved(o.Shape,V(0,0,dz)),b,rot.Axis,rot.Angle)
        elif r.startswith('balance'):
            n=int(r[-1]);s=rotated(o.Shape,V(33,-24 if n==1 else 24,8.2),V(0,1,0),theta)
        else:continue
        movers.append(o);moving.append((o.Name,s))
    context={'knee_offset_y_mm':k,'die_shift_mm':dz}
    toggle_samples.append(context)
    compare(moving,[o for o in actual if o not in movers],context,toggle_clashes)
    posed=dict(moving)
    for n in [1,2]:
        gap,points,_=posed[f'W{n:02}_RockerAndEmptyWeightCup'].distToShape(posed['D01_MovingDieCarrier'])
        pt=points[0][0]
        contacts.append({**context,'unit':n,'gap_mm':gap,'point_xyz_mm':[pt.x,pt.y,pt.z]})
        assert gap<1e-5 and abs(pt.z-(14.2+dz))<1e-5

# Nominal clearance probes; these are not BOM parts or unspecified real tools.
def excluded_after_guide(o):
    n=o.Name;r=roles[n]
    return n.startswith('G') or n.startswith('W') or n.startswith('TS_') or n.startswith('T0') or n.startswith('D01') or n.startswith('F01') or r in ['die','knee','upper_link','lower_link'] or r.startswith('balance') or (hasattr(o,'GroupID') and o.GroupID.startswith(('G','BR','CW','WC','T')))
def stage_objects(stage):
    if stage.startswith('keeper_') or stage.startswith('pivot_'):return [o for o in actual if not excluded_after_guide(o)]
    if stage=='upper_toggle':return [o for o in actual if o.Name in ['F01_ToggleBridgeAndStops','T01_UpperToggleLink','TS_A_PivotSleeve'] or (hasattr(o,'GroupID') and o.GroupID=='TA')]
    if stage=='lower_toggle':return [o for o in actual if o.Name in ['D01_MovingDieCarrier','T02_LowerToggleLink','TS_B_PivotSleeve'] or (hasattr(o,'GroupID') and o.GroupID=='TB')]
    return actual

# Whole subassembly insertion, including hardware already fitted at that stage.
# This is sampled rigid geometry; continuous swept clearance is not claimed.
core_insert_samples=[];core_insert_clashes=[]
def insert_stage(name,movers,fixed,offsets):
    for dz in offsets:
        core_insert_samples.append({'stage':name,'z_offset_mm':dz,'moving_parts':len(movers)})
        compare([(o.Name,moved(o.Shape,V(0,0,dz))) for o in movers],fixed,
            {'stage':name,'z_offset_mm':dz},core_insert_clashes)
def select(prefixes=(),ids=()):
    return [o for o in actual if o.Name.startswith(prefixes) or
        (hasattr(o,'GroupID') and o.GroupID in ids)]
core=[o for o in actual if not excluded_after_guide(o)]
gnuts=[obj(f'G{i}_Nut') for i in range(1,5)]
lo=select(('G01_',));spacers=select(('G03_','G04_','G05_','G06_'))
bed=select(('G02_',));gfast=select(ids=tuple(f'G{i}' for i in range(1,5)))
balance=select(('W01_','W02_'),('WC1A','WC1B','WC2A','WC2B'))
cw=select(ids=('CW1','CW2'));brnuts=[obj('BR1_Nut'),obj('BR2_Nut')]
carrier=select(('D01_','T02_','TS_B_'),('TB',))
bridge=select(('F01_','T01_','TS_A_'),('TA',))
insert_stage('lower_guide_from_above',lo,core+gnuts,[24,16,8,0])
insert_stage('bed_and_rails_from_above',bed,core+lo+spacers+gnuts,[24,16,8,0])
insert_stage('balance_before_carrier',balance,core+lo+bed+spacers+gfast+brnuts,[24,16,8,0])
insert_stage('carrier_with_lower_link',carrier,core+lo+bed+spacers+gfast+balance+cw+brnuts,[70,40,20,10,0])
insert_stage('upper_link_into_uninstalled_bridge',select(('T01_',)),select(('F01_',)),[-16,-12,-8,-4,0])
insert_stage('bridge_with_upper_link',bridge,core+lo+bed+spacers+gfast+balance+cw+carrier+brnuts,[24,16,8,0])
tool_clashes=[];insertion_clashes=[];tool_checks=[];insert_checks=[]
nut_load_checks=[];nut_load_clashes=[]
captured=lambda g:g.startswith(('K','G','BR','WC','FT'))
for g in build['fastener_groups']:
    name=g['id'];axis=vector(g['axis']);origin=vector(g['origin']);at=vector(g['nut_at'])
    staged=stage_objects(g['stage'])
    key=placed(hex_prism(2.5,25),origin-axis*3.2,-axis)
    compare([(name+'_KeyShaftProbe',key)],staged,{'group':name,'probe':'AF2.5 straight shaft25mm','stage':g['stage']},tool_clashes)
    tool_checks.append({'group':name,'probe':'key_shaft','stage':g['stage']})
    if not captured(name):
        socket=Part.makeCylinder(5,20).cut(hex_prism(5.7,2.6,-.1))
        socket=socket.cut(Part.makeCylinder(1.7,22,V(0,0,-1)))
        socket=placed(socket,at,axis)
        compare([(name+'_NutToolProbe',socket)],staged,{'group':name,'probe':'OD10 through-socket envelope20mm','stage':g['stage']},tool_clashes)
        tool_checks.append({'group':name,'probe':'nut_socket','stage':g['stage']})
    target=obj(name+'_Bolt')
    fixed=[o for o in staged if o!=target]
    for factor in [1,.75,.5,.25,0]:
        distance=(g['length']+4)*factor
        insert_checks.append({'group':name,'distance_mm':distance,'kind':'bolt'})
        compare([(target.Name,moved(target.Shape,-axis*distance))],fixed,
                {'group':name,'distance_mm':distance,'kind':'bolt'},insertion_clashes)
    nut_part=obj(name+'_Nut')
    if not captured(name):
        for distance in [6,3,0]:
            nut_load_checks.append({'group':name,'offset_mm':distance,'kind':'free_nut_axial'})
            compare([(nut_part.Name,moved(nut_part.Shape,axis*distance))],
                [o for o in staged if o!=nut_part],{'group':name,'offset_mm':distance},nut_load_clashes)
    elif not name.startswith('K'):
        # Captive nuts enter before their bolt. Captured gravity resting height
        # is below the clamped roof; the bolt later pulls the nut to its seat.
        if name.startswith('FT'):
            i=int(name[2:]);stage=[obj(f'B{i:02}_CaptiveNutFoot15mm')]
            offsets=[V(0,0,z-.4) for z in [5,2.5,0]]
        elif name.startswith('BR'):
            stage=[o for o in actual if o.Name not in ['F01_ToggleBridgeAndStops','T01_UpperToggleLink','TS_A_PivotSleeve'] and not (hasattr(o,'GroupID') and o.GroupID.startswith(('BR','TA')))]
            offsets=[V(x,0,-.4) for x in [-8,-4,0]]
        elif name.startswith('G'):
            stage=[o for o in actual if not excluded_after_guide(o)]
            offsets=[V(x,0,-.4) for x in [-8,-4,0]]
        else:
            unit=int(name[2]);cy=-24 if unit==1 else 24;away=1 if at.y>cy else -1
            stage=[o for o in actual if not (hasattr(o,'GroupID') and o.GroupID==name)]
            offsets=[V(0,away*d,-.2) for d in [8,4,0]]
        for shift in offsets:
            nut_load_checks.append({'group':name,'offset_xyz_mm':[shift.x,shift.y,shift.z],'kind':'captive_nut'})
            compare([(nut_part.Name,moved(nut_part.Shape,shift))],
                [o for o in stage if o!=nut_part],{'group':name,'offset_xyz_mm':[shift.x,shift.y,shift.z]},nut_load_clashes)

# Existing-nut placement: the holder enters the7mm gap, then withdraws along
# an open U-slot after the bolt engages. It is a PLA fitting tool, not hardware.
fork=Part.makeBox(32,8,2,V(-4,-4,0)).cut(Part.makeBox(7,3.4,4,V(-5,-1.7,-1)))
assert fork.isValid() and len(fork.Solids)==1
fork_checks=[];fork_clashes=[]
for row in coords:
    n=int(row['dot']);tier=float(row['tier_z'])
    p=V(float(row['pivot_x']),float(row['pivot_y']),tier);ip=V(float(row['input_x']),float(row['input_y']),tier)
    u=ip-p;u.normalize();out=V(-3.2 if n<=3 else 3.2,float(row['cad_y']),tier);center=out+u*11
    angle=App.Rotation(V(0,0,1),math.degrees(math.atan2(u.y,u.x)))
    tool=fork.copy();tool.Placement=App.Placement(V(center.x,center.y,tier-7),angle)
    g=next(g for g in build['fastener_groups'] if g['id']==f'K{n}')
    nut=obj(f'K{n}_Nut')
    staged=[o for o in stage_objects(g['stage']) if o!=nut]
    for dz in [-4,-2,0]:
        nut_shape=moved(nut.Shape,V(0,0,dz-.2));tool_shape=moved(tool,V(0,0,dz))
        fork_checks.append({'dot':n,'phase':'load','z_offset_mm':dz})
        compare([('nut',nut_shape),('holder',tool_shape)],staged,
            {'dot':n,'phase':'load','z_offset_mm':dz},fork_clashes)
    for d in [0,2,4,8,16,32]:
        fork_checks.append({'dot':n,'phase':'withdraw','distance_mm':d})
        compare([('holder',moved(tool,u*d))],stage_objects(g['stage']),
            {'dot':n,'phase':'withdraw','distance_mm':d},fork_clashes)

# Geometric thread projection target, not an ISO strength or engagement proof.
thread_records=[]
for g in build['fastener_groups']:
    axis=vector(g['axis']);origin=vector(g['origin']);at=vector(g['nut_at'])
    projection=g['length']-((at-origin).dot(axis)+2.4)
    thread_records.append({'group':g['id'],'bolt':f'M3x{g["length"]}','beyond_nut_mm':projection})
    assert projection>=1-1e-6,(g['id'],projection)

result={'release':'REVIEW ONLY - NO FABRICATION APPROVAL','printer_complete':False,
    'native_and_step_solids':169,'point_tips':tips,'punch_pose_count':len(punch_samples),
    'punch_collisions':punch_clashes,'toggle_pose_count':len(toggle_samples),'toggle_collisions':toggle_clashes,
    'counterbalance_contacts':contacts,'tool_checks':tool_checks,'tool_collisions':tool_clashes,
    'bolt_insertion_sample_count':len(insert_checks),'bolt_insertion_collisions':insertion_clashes,
    'nut_holder_sample_count':len(fork_checks),'nut_holder_collisions':fork_clashes,
    'nut_loading_sample_count':len(nut_load_checks),'nut_loading_collisions':nut_load_clashes,
    'subassembly_insertion_sample_count':len(core_insert_samples),
    'subassembly_insertion_samples':core_insert_samples,
    'subassembly_insertion_collisions':core_insert_clashes,
    'thread_projection':thread_records,
    'scope':['Nominal rigid geometry only','Specified stages and sampled paths only',
        'Key shaft and OD10 socket probes do not specify an unknown real tool',
        'No hands, handles, bench, forces, tolerance, wear or thread helix modeled'],
    'native_sha256':hashlib.sha256((OUT/'head_fastened_revD.FCStd').read_bytes()).hexdigest(),
    'step_sha256':hashlib.sha256((OUT/'head_fastened_revD.step').read_bytes()).hexdigest()}
(OUT/'validation.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
tool_doc=App.newDocument('NutLoadingForkFitCheck')
fork_obj=tool_doc.addObject('PartDesign::Feature','NutLoadingFork')
fork_obj.Shape=fork
tool_doc.recompute()
tool_doc.saveAs(str(OUT/'nut_loading_fork_fit_check.FCStd'))
stl_dir=OUT/'FIT_CHECK_STL';stl_dir.mkdir(exist_ok=True)
MeshPart.meshFromShape(Shape=fork,LinearDeflection=.05,AngularDeflection=.15,Relative=False).write(str(stl_dir/'nut_loading_fork_print1.stl'))
App.closeDocument(tool_doc.Name);App.closeDocument(doc.Name)
print(json.dumps({'punch_poses':len(punch_samples),'punch_collisions':len(punch_clashes),
    'toggle_collisions':len(toggle_clashes),'tool_collisions':len(tool_clashes),
    'bolt_insertion_collisions':len(insertion_clashes),'nut_holder_collisions':len(fork_clashes)}))
