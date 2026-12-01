"""RevD head geometry for nominal fastener and tool-access verification.

No measured interfaces are invented. Orange wire boxes are declared keep-out
study volumes, NOT TAU models. New blue parts are our proposed geometry.
Coordinate conversion is explicit: CAD Y = - reading-face Y.
"""
import json
import math
import csv
import sys
from pathlib import Path
import FreeCAD as App
import Part

ROOT = Path(r"C:\CES2026")
sys.path.insert(0,str(ROOT/'tools/freecad'))
from fastener_shapes import schedule,populate,interference,serial_group,DIMENSIONS,SOURCES
OUT = ROOT / 'output/freecad/head_revD'
OUT.mkdir(parents=True, exist_ok=True)
VIEWS = OUT / 'views'
VIEWS.mkdir(exist_ok=True)
V = App.Vector
doc = App.newDocument('SixPunchFastenedD')
features = []
reference_only = []
arrow_projections = {}
rows = []
BLUE = (.23, .58, .73)
STEEL = (.66, .69, .72)
ROWCOLORS = [(.18, .44, .66), (.57, .35, .66), (.32, .60, .39)]

def feature(name, shape, color, source, group='proposal'):
    assert shape.isValid() and shape.Volume > 0, name
    obj = doc.addObject('PartDesign::Feature', name)
    obj.Shape = shape
    for key, value in [('Evidence', source), ('Release', 'REVIEW ONLY - NO FABRICATION APPROVAL'), ('Kind', group)]:
        obj.addProperty('App::PropertyString', key, 'Traceability')
        setattr(obj, key, value)
    obj.addProperty('App::PropertyColor','DrawingColor','Traceability')
    obj.DrawingColor=color
    features.append(obj)
    if group == 'keepout_not_a_part':
        reference_only.append(obj)
    return obj

def box(l, w, h, x, y, z):
    return Part.makeBox(l, w, h, V(x, y, z))

def cylinder(r, h, x, y, z, direction=V(0, 0, 1)):
    return Part.makeCylinder(r, h, V(x, y, z), direction)

def hexagon(af, height, x, y, z):
    r = af / math.sqrt(3)
    pts = [V(x+r*math.cos(k*math.pi/3), y+r*math.sin(k*math.pi/3), z) for k in range(6)]
    return Part.Face(Part.makePolygon(pts+[pts[0]])).extrude(V(0,0,height))

def union(shapes):
    result = shapes[0]
    for s in shapes[1:]:
        result = result.fuse(s)
    return result.removeSplitter()

def capsule(a, b, width, height, z):
    delta = b-a
    u = V(delta.x, delta.y, 0)
    u.normalize()
    v = V(-u.y, u.x, 0)
    points = [a+v*width/2, b+v*width/2, b-v*width/2, a-v*width/2]
    points = [V(p.x,p.y,z) for p in points]
    web = Part.Face(Part.makePolygon(points+[points[0]])).extrude(V(0,0,height))
    return union([web, cylinder(width/2,height,a.x,a.y,z), cylinder(width/2,height,b.x,b.y,z)])

def oriented_box(t0, t1, v0, v1, z0, z1, origin, u):
    side = V(-u.y, u.x, 0)
    pts = [origin+u*t+side*v for t,v in [(t0,v0),(t1,v0),(t1,v1),(t0,v1)]]
    pts = [V(p.x,p.y,z0) for p in pts]
    return Part.Face(Part.makePolygon(pts+[pts[0]])).extrude(V(0,0,z1-z0))

def transform(shape, center, axis, theta_deg):
    s = shape.copy()
    s.rotate(center, axis, theta_deg)
    return s

def volume_overlap(a,b):
    if not a.BoundBox.intersect(b.BoundBox):
        return 0.0
    return a.common(b).Volume

params = {
    'kind':'kinematic engineering proposal, not measured hardware',
    'coordinate_mapping':{'CAD_X':'reading X','CAD_Y':'minus reading Y','CAD_Z':'up from paper underside'},
    'reading_point_xy_mm':[[-1.2,-2.4],[-1.2,0],[-1.2,2.4],[1.2,-2.4],[1.2,0],[1.2,2.4]],
    'lever_tiers_z_mm':[-24,-56,-88], 'input_arms_mm':[40,80,40], 'output_arms_mm':[20,40,20],
    'lever_width_mm':8, 'lever_height_mm':10, 'central_material_limit_abs_x_mm':3.3,
    'punch_stock_diameter_mm':2, 'punch_neck_diameter_mm':1.5, 'guide_hole_diameter_mm':1.6,
    'punch_neck_start_z_mm':-15, 'punch_tip_max_off_z_mm':-.2,
    'bend_centerline_radius_mm':2, 'punch_leg_length_mm':4,
    'keeper_slot_height_mm':2.4, 'keeper_slot_width_y_mm':2.6,
    'lever_output_rise_mm':1.2, 'theta_max_deg_by_row':[math.degrees(math.asin(1.2/a)) for a in [20,40,20]],
    'bushing_od_mm':6, 'lever_bore_mm':6.1,
    'bearing_radial_play_target_mm':.05,
    'bearing_play_in_simulation':False,
    'paper_thickness_assumed_mm':.2, 'paper_thickness_measured':False,
    'die_cavity_radius_mm':1, 'die_cavity_depth_mm':.7,
    'toggle_link_centers_mm':15, 'toggle_knee_closed_offset_mm':.6, 'toggle_knee_open_offset_mm':-5,
    'toggle_plane':'CAD YZ; pin axes parallel CAD X', 'toggle_anchor_z_mm':43,
    'guide_support_half_y_mm':38,'guide_plate_mm':[50,96,3],'base_mm':[380,220,6],
    'actuator_interface':'omitted; factory fork, mount, spring and force not measured',
    'hardware_geometry':'nominal M3 envelopes; no helical threads, actual supply dimensions or strength verification',
    'coil_study_only':{'cube_mm':[30,30,30],'top_below_input_joint_mm':12,'actual_TAU_geometry':False},
    'counterbalance_proposal':{'contact_x_mm':13,'pivot_x_mm':33,'weight_x_mm':73,
        'contact_radius_mm':3,'arms_mm':[20,40],'weight_payload':'Existing spare M3 nuts, quantity not set or measured',
        'basis':'Two mirrored weight rockers bias carrier upward; not a demonstrated physical latch'},
    'punch_fabrication':'SUS grade, bend feasibility, neck machining and real tolerance not validated',
}
closed_separation=2*math.sqrt(15**2-.6**2)
open_separation=2*math.sqrt(15**2-5**2)
die_lift=closed_separation-open_separation
params['toggle_open_lift_mm']=die_lift

# All stock-aware sizes below are own design choices, not supplier dimensions.
base_shape=box(380,220,6,-150,-110,-141)
frame_mounts=[(-50,-44),(-50,44),(50,-44),(50,44)]
foot_centers=[(-140,-100),(-140,100),(220,-100),(220,100)]
for x,y in frame_mounts+foot_centers:base_shape=base_shape.cut(cylinder(1.7,8,x,y,-142))
base=feature('B00_ProposedBase380x220x6',base_shape,(.79,.69,.50),
    'Own outline from400x600x6 stock; nominal drilling plan, stock thickness and tools not measured.')
feet=[]
for i,(x,y) in enumerate(foot_centers,1):
    s=cylinder(6,15,x,y,-156).cut(cylinder(1.7,17,x,y,-157))
    s=s.cut(hexagon(6,2.8,x,y,-143.8))
    feet.append(feature(f'B{i:02}_CaptiveNutFoot15mm',s,BLUE,'Own Ø12 foot15mm tall; M3 nut pocketAF6x2.8, fit unverified.'))
frame_parts=[box(112,100,3,-56,-50,-135)]
lever_items=[]

for n in range(1,7):
    row=(n-1)%3
    sign=-1 if n<=3 else 1
    ry=(row-1)*2.4
    z=[-24,-56,-88][row]
    arm=[20,40,20][row]
    out=V(sign*3.2,-ry,0)
    u=V(sign*math.cos(math.pi/6),-(row-1)*.5,0) if row!=1 else V(sign,0,0)
    axis=V(-u.y,u.x,0)
    pivot_xy=out+u*arm
    pivot=V(pivot_xy.x,pivot_xy.y,z)
    input_xy=out+u*(3*arm)
    stem_x=sign*1.2

    body=capsule(out,out+u*(3*arm-9),8,10,z-5)
    tongue=oriented_box(3*arm-12,3*arm+3,-1.1,1.1,z-3,z+3,out,u)
    body=body.fuse(tongue)
    central_cut=box(13.3,200,200,-10,-100,-150) if sign==1 else box(13.3,200,200,-3.3,-100,-150)
    body=body.cut(central_cut)
    slot=box(15,2.6,2.4,-6 if sign==1 else -9, -ry-1.3,z-1.2)
    body=body.cut(slot)
    front_upper=oriented_box(-6,15,-8,8,z+1.2,z+6,out,u)
    keeper=body.common(front_upper)
    body=body.cut(front_upper)
    # Register ribs make a one-bolt removable keeper resist yaw. They are
    # explicitly modeled, so rod installation is not trapped in a closed slot.
    for v0,v1 in [(-4,-3),(3,4)]:
        body=body.fuse(oriented_box(8,15,v0,v1,z+1.2,z+2.4,out,u))
        keeper=keeper.cut(oriented_box(7.85,15.1,v0-.15,v1+.15,z+1.19,z+2.55,out,u))
    bolt_xy=out+u*11
    vertical_hole=cylinder(1.7,16,bolt_xy.x,bolt_xy.y,z-7)
    body=body.cut(vertical_hole)
    keeper=keeper.cut(vertical_hole)
    nut=hexagon(6,2.6,bolt_xy.x,bolt_xy.y,z-5)
    body=body.cut(nut)
    pivot_hole=cylinder(3.05,20,pivot.x-axis.x*10,pivot.y-axis.y*10,z,axis)
    body=body.cut(pivot_hole).removeSplitter()
    input_hole=cylinder(1.7,10,input_xy.x-axis.x*5,input_xy.y-axis.y*5,z,axis)
    body=body.cut(input_hole).removeSplitter()
    keeper=keeper.removeSplitter()
    lever=feature(f'J{n:02}_Lever',body,ROWCOLORS[row],
        f'Own {2*arm}:{arm} lever proposal; middle row widened for fastener/tool clearance. Not a factory part.')
    cap=feature(f'K{n:02}_RemovableKeeper',keeper,BLUE,
        'Own removable return cap; print fit, strength and fastener retention unvalidated.')

    # Stock rod: real analytic straight sections plus a swept R2 quarter bend.
    # The horizontal leg center is0.2 above the neutral lever output point.
    leg_z=z+.2
    start=V(stem_x,-ry,leg_z+2)
    end=V(sign*3.2,-ry,leg_z)
    middle=V(sign*(3.2-math.sqrt(2)),-ry,leg_z+2-math.sqrt(2))
    path=Part.Wire([Part.Arc(start,middle,end).toShape()])
    profile=Part.Wire([Part.makeCircle(1,start,V(0,0,1))])
    bend=path.makePipeShell([profile],True,True)
    main=cylinder(1,-16-start.z,stem_x,-ry,start.z)
    taper=Part.makeCone(1,.75,1,V(stem_x,-ry,-16))
    neck=cylinder(.75,14.05,stem_x,-ry,-15)
    tip=Part.makeSphere(.75,V(stem_x,-ry,-.95))
    leg=cylinder(1,4,end.x,end.y,end.z,V(sign,0,0))
    pin_shape=union([bend,main,taper,neck,tip,leg])
    pin=feature(f'H{n:02}_LFormPunch',pin_shape,STEEL,
        'Own stock-derived punch: Ø2 rod, machined Ø1.5 neck, R2 bend; fabrication/force not validated.')

    # Integral support tower: posts and ears are fused into one proposed frame.
    frame_parts.append(oriented_box(arm-4,arm+4,-4,4,-132,z-15,out,u))
    frame_parts.append(oriented_box(arm-8,arm+8,-9,9,z-15,z-12,out,u))
    for va,vb in [(-7.2,-4.2),(4.2,7.2)]:
        ear=oriented_box(arm-5,arm+5,va,vb,z-12,z+5,out,u)
        ear=ear.cut(cylinder(1.7,24,pivot.x-axis.x*12,pivot.y-axis.y*12,z,axis))
        frame_parts.append(ear)
    bush=cylinder(3,8.4,pivot.x-axis.x*4.2,pivot.y-axis.y*4.2,z,axis)
    bush=bush.cut(cylinder(1.7,10,pivot.x-axis.x*5,pivot.y-axis.y*5,z,axis))
    bearing=feature(f'S{n:02}_PivotSleeve',bush,BLUE,'Own Ø6 sleeve, nominal8.4 long; target fit must be measured.')

    # 30x30x30 is a bounding-study choice. It is deliberately not a model of TAU.
    envelope=feature(f'R{n:02}_UNKNOWN_COIL_KEEPOUT',
        box(30,30,30,input_xy.x-15,input_xy.y-15,z-42),(.95,.57,.18),
        'Not a purchased part. 30mm cube study envelope, excludes wires/fork/factory mounting.',
        'keepout_not_a_part')
    length=-z+4.741592653589793
    rows.append({'dot':n,'read_x':stem_x,'read_y':ry,'cad_y':-ry,'tier_z':z,
                 'pivot_x':pivot.x,'pivot_y':pivot.y,'input_x':input_xy.x,'input_y':input_xy.y,
                 'rod_centerline_approx_mm':length,'cut_blank_study_mm':math.ceil(length+5),
                 'output_arm_mm':arm,'input_arm_mm':2*arm})
    lever_items.append({'n':n,'row':row,'sign':sign,'out':out,'u':u,'axis':axis,'pivot':pivot,
        'lever':lever,'keeper':cap,'pin':pin,'bearing':bearing,'envelope':envelope,
        'arm':arm,'nominal_shapes':{'lever':body,'keeper':keeper,'pin':pin_shape}})

guide_holes=[(-18,-38),(-18,38),(18,-38),(18,38)]
for x,y in guide_holes:
    post=box(8,8,116,x-4,y-4,-132)
    flange=box(12,12,3,x-6,y-6,-16)
    post=post.fuse(flange)
    post=post.cut(cylinder(1.7,12,x,y,-23))
    post=post.cut(hexagon(6,2.8,x,y,-18.6))
    post=post.cut(box(8,6.6,2.8,x-8,y-3.3,-18.6))
    frame_parts.append(post)
frame_shape=union(frame_parts)
for x,y in frame_mounts:frame_shape=frame_shape.cut(cylinder(1.7,6,x,y,-136))
frame=feature('F00_IntegralSupportProposal',frame_shape,BLUE,
    'Own one-piece support tower, includes six pivot brackets and four guide supports. No print/strength approval.')

def guide_shape(z):
    s=box(50,96,3,-25,-48,z)
    for n in range(1,7):
        row=(n-1)%3;x=-1.2 if n<=3 else 1.2;y=-(row-1)*2.4
        s=s.cut(cylinder(.8,5,x,y,z-1))
    for x,y in guide_holes:
        s=s.cut(cylinder(1.7,5,x,y,z-1))
    return s

lower=feature('G01_LowerGuide',guide_shape(-13),BLUE,'Own guide proposal; Ø1.6 actual hole fit unvalidated.')
upper_shape=guide_shape(-3)
for y in [-24,24]:
    rail=cylinder(5,58,0,y,0)
    rail=rail.cut(cylinder(1.7,12,0,y,48))
    rail=rail.cut(hexagon(6,2.8,0,y,51))
    rail=rail.cut(box(6,6.6,2.8,-6,y-3.3,51))
    upper_shape=upper_shape.fuse(rail)
    # Integral ears for a20:40 gravity counterbalance rocker. No purchased spring.
    wing=box(18,18,3,24,y-9,0)
    wing=wing.cut(cylinder(6.2,8.4,33,y-4.2,8.2,V(0,1,0)))
    upper_shape=upper_shape.fuse(wing)
    for ya,yb in [(y-7.2,y-4.2),(y+4.2,y+7.2)]:
        ear=box(10,yb-ya,11.2,28,ya,3)
        ear=ear.cut(cylinder(1.7,20,33,y-10,8.2,V(0,1,0)))
        upper_shape=upper_shape.fuse(ear)
upper=feature('G02_BedAndPrintedSlideRails',upper_shape.removeSplitter(),BLUE,
    'Own paper bed plus two Ø10 PLA rail proposals. Paper undersideZ0. Printed slide wear/fit not validated.')
spacers=[]
for i,(x,y) in enumerate(guide_holes,1):
    s=cylinder(3,7,x,y,-10).cut(cylinder(1.7,9,x,y,-11))
    spacers.append(feature(f'G{i+2:02}_GuideSpacer7mm',s,BLUE,'Own seven-mm spacer. Guide center spacing10mm.'))

# Moving female die; fixed rails are outside the30mm proposed paper strip.
die_shape=box(40,32,4,-20,-16,.2)
for n in range(1,7):
    row=(n-1)%3;x=-1.2 if n<=3 else 1.2;y=-(row-1)*2.4
    die_shape=die_shape.cut(Part.makeSphere(1,V(x,y,-.1)))
for y in [-24,24]:
    tube=cylinder(8,16,0,y,4.2).cut(cylinder(5.2,18,0,y,3.2))
    arm=box(12,abs(y),5,-6,min(0,y),4.2)
    arm=arm.cut(cylinder(5.2,7,0,y,3.2))
    die_shape=die_shape.fuse(tube).fuse(arm)
    die_shape=die_shape.fuse(box(11,8,4,6,y-4,14.2))
toggle_rotation=App.Rotation(V(0,0,1),90)
def rotate_toggle(shape):
    result=shape.copy();result.rotate(V(0,0,0),V(0,0,1),90);return result
A=V(0,-2.2,43)
B=V(0,2.2,43-closed_separation)
for ya,yb in [(-2.6,-.1),(4.5,7)]:
    ear=box(8,yb-ya,B.z+4-4.2,-4,ya,4.2)
    ear=ear.cut(cylinder(1.7,20,0,-8,B.z,V(0,1,0)))
    die_shape=die_shape.fuse(rotate_toggle(ear))
die_shape=die_shape.cut(rotate_toggle(box(10.6,4.6,B.z+5.3-4.2,-5.3,-.1,4.2)))
die=feature('D01_MovingDieCarrier',die_shape.removeSplitter(),(.84,.59,.28),
    'Own female die trial geometry. Closed underside0.2 is assumed paper thickness, not a measurement.')

bridge_shape=box(32,60,10,-16,-30,50)
for y in [-24,24]:
    bridge_shape=bridge_shape.cut(cylinder(5.2,8.01,0,y,49.99))
    bridge_shape=bridge_shape.cut(cylinder(1.7,12,0,y,49))
for ya,yb in [(-7,-4.5),(.1,2.6)]:
    ear=box(8,yb-ya,11,-4,ya,39)
    ear=ear.cut(cylinder(1.7,20,0,-10,43,V(0,1,0)))
    bridge_shape=bridge_shape.fuse(rotate_toggle(ear))
bridge_shape=bridge_shape.fuse(rotate_toggle(box(6,9,25,5.6,-4.5,25)))
bridge_shape=bridge_shape.fuse(rotate_toggle(box(6,9,25,-16,-4.5,25)))
bridge=feature('F01_ToggleBridgeAndStops',bridge_shape.removeSplitter(),BLUE,
    'Own over-center stop proposal. Stop contact and all link lengths are checked geometrically; load not tested.')

def link_shape(a,b,y0):
    # Capsule directly in XZ; no reflective coordinate transform of a solid.
    aa,bb=V(a.x,y0,a.z),V(b.x,y0,b.z)
    delta=bb-aa;delta.normalize()
    normal=V(-delta.z,0,delta.x)
    pts=[aa+normal*5,bb+normal*5,bb-normal*5,aa-normal*5]
    web=Part.Face(Part.makePolygon(pts+[pts[0]])).extrude(V(0,4,0))
    s=union([web,cylinder(5,4,a.x,y0,a.z,V(0,1,0)),cylinder(5,4,b.x,y0,b.z,V(0,1,0))])
    for p in [a,b]:
        s=s.cut(cylinder(3.05,8,p.x,y0-2,p.z,V(0,1,0)))
    return rotate_toggle(s.removeSplitter())

def toggle_pose(kx):
    half=math.sqrt(225-kx*kx)
    b=V(0,2.2,43-2*half)
    k=V(kx,0,43-half)
    return b,k

b0,k0=toggle_pose(.6)
link_top=feature('T01_UpperToggleLink',link_shape(A,k0,-4.2),(.72,.30,.30),
    'Own upper toggle,15mm between pivots; nominal sleeve and M3 fasteners included separately.')
link_bottom=feature('T02_LowerToggleLink',link_shape(k0,b0,.2),(.72,.30,.30),
    'Own lower toggle,15mm between pivots; phase includes the0.024mm center-crossing dip.')
toggle_sleeves={}
for name,start,length in [('A',V(0,-4.5,43),4.6),('B',V(0,-.1,b0.z),4.6),('K',V(.6,-4.4,k0.z),8.8)]:
    s=cylinder(3,length,start.x,start.y,start.z,V(0,1,0))
    s=s.cut(cylinder(1.7,length+2,start.x,start.y-1,start.z,V(0,1,0)))
    toggle_sleeves[name]=feature('TS_'+name+'_PivotSleeve',rotate_toggle(s),BLUE,
        'Own clamp sleeve: bolt force bypasses the rotating link faces. Nominal fit, no wear/strength proof.')

balances=[]
for index,y in enumerate([-24,24],1):
    rocker=capsule(V(13,y,0),V(73,y,0),8,8,4.2)
    rocker=rocker.fuse(cylinder(6,8,33,y-4,8.2,V(0,1,0)))
    # A cylindrical cam gives line contact across6mm rather than a point load.
    rocker=rocker.fuse(cylinder(3,6,13,y-3,11.2,V(0,1,0)))
    cup=box(24,16,24,61,y-8,10.2).cut(box(20,12,22.2,63,y-6,12.2))
    for by in [y-8,y+8]:
        boss=cylinder(4,8,73,by,26.2)
        boss=boss.cut(cylinder(1.7,10,73,by,27))
        boss=boss.cut(hexagon(6,2.6,73,by,28.2))
        cup=cup.fuse(boss)
    # Recut after fusion: otherwise the cup wall refills the holes and traps.
    for by in [y-8,y+8]:
        cup=cup.cut(cylinder(1.7,14,73,by,24))
        cup=cup.cut(hexagon(6,2.6,73,by,28.2))
        cup=cup.cut(box(6.8,7,2.6,69.6,by if by>y else by-7,28.2))
    rocker=rocker.fuse(cup)
    rocker=rocker.cut(cylinder(3.05,20,33,y-10,8.2,V(0,1,0))).removeSplitter()
    lid=box(24,24,2,61,y-12,34.2)
    for by in [y-8,y+8]:lid=lid.cut(cylinder(1.7,4,73,by,33.2))
    obj=feature(f'W{index:02}_RockerAndEmptyWeightCup',rocker,(.54,.66,.24),
        'Own20:40 counterbalance proposal. Empty cup shown: spare-nut payload must be adjusted by physical test.')
    lid_obj=feature(f'W{index:02}_CupCover',lid,(.54,.66,.24),
        'Own cover proposal; nominal M3x12 retention fasteners included separately. Payload not set.')
    sleeve=cylinder(3,8.4,33,y-4.2,8.2,V(0,1,0)).cut(cylinder(1.7,10,33,y-5,8.2,V(0,1,0)))
    sleeve_obj=feature(f'W{index:02}_PivotSleeve',sleeve,BLUE,'Own Ø6/3.4 sleeve; nominal M3x20 pivot fastener included separately.')
    balances.append({'rocker':obj,'lid':lid_obj,'sleeve':sleeve_obj,'pivot':V(33,y,8.2),
        'rocker_shape':rocker,'lid_shape':lid})

def rocker_theta(lift):
    # Round cam touching a horizontal tab:20*sin(theta)+3*(cos(theta)-1)=lift.
    lo,hi=-.1,.2
    for _ in range(55):
        mid=(lo+hi)/2
        height=20*math.sin(mid)+3*(math.cos(mid)-1)
        if height<lift:lo=mid
        else:hi=mid
    return (lo+hi)/2
doc.recompute()

# Every loaded collar has a stationary sleeve; these roles are reused by the
# independent saved-file motion audit.
for name,role in [('A','fixed'),('B','die'),('K','knee')]:
    toggle_sleeves[name].addProperty('App::PropertyString','MotionRole','Motion')
    toggle_sleeves[name].MotionRole=role
groups=schedule(rows,toggle_rotation=90,guide_half_y=38,toggle_anchor_z=43,
                include_base=True,seat_captive_nuts=True,counterbalance_heads_outward=True)
hardware=populate(doc,groups)
actual=[o for o in features if o not in reference_only]+hardware
collisions=[]
for i,a in enumerate(actual):
    for b in actual[i+1:]:
        vol=interference(a.Shape,b.Shape)
        if vol>.002:collisions.append({'a':a.Name,'b':b.Name,'volume_mm3':vol})

# Study volumes are data, not supplied parts. Do not ship solid dummy actuators.
coil_study=[]
for o in reference_only:
    bb=o.Shape.BoundBox
    coil_study.append({'id':o.Name,'bounds_mm':[bb.XMin,bb.YMin,bb.ZMin,bb.XMax,bb.YMax,bb.ZMax]})
    doc.removeObject(o.Name)
doc.recompute()
native=OUT/'head_fastened_revD.FCStd'
step=OUT/'head_fastened_revD.step'
doc.saveAs(str(native))
Part.export(actual,str(step))
with (OUT/'point_coordinates.csv').open('w',encoding='utf-8-sig',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
report={'release':'REVIEW ONLY - NO FABRICATION APPROVAL','printer_complete':False,
    'physical_measurements':False,'force_test':False,'parameters':params,
    'nominal_fastener_dimensions':DIMENSIONS,'fastener_dimension_sources':SOURCES,
    'part_count':len(actual),'core_part_count':len(actual)-len(hardware),
    'hardware_part_count':len(hardware),'fastener_groups':[serial_group(g) for g in groups],
    'static_collisions':collisions,'all_shapes_valid':all(o.Shape.isValid() for o in actual),
    'all_parts_single_solid':all(len(o.Shape.Solids)==1 for o in actual),
    'coil_study_not_actual_parts':coil_study,'coil_study_in_native_file':False,
    'changes_from_C':['M3 hardware and base mounts added','Middle row arms40/80, ratio2 retained',
        'Guide support rows moved toY+/-38','Base380x220, printed frame deck112x100',
        'Toggle rotated toYZ, pin axesX, anchorZ43','Toggle eyesOD10, bores6.1 with sleeves',
        'Keeper nut access gap enlarged from5 to7','Weight cup holes recut after fusion; external nut-loading windows'],
    'remaining':['Actual TAU interface and force','Actual roller and shaft interface','SUS punch forming and strength',
        'Actual fastener dimensions and print fit','Balance payload/friction/retention','IRF520 current/voltage/thermal test',
        'Sensing and full operation','See independent validation.json for sampled fastener/tool/insertion/motion checks'],
    'purchase_new_components':False,'hosted_api_used':False}
(OUT/'build_review.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'native':str(native),'parts':len(actual),'hardware_parts':len(hardware),
    'static_collisions':collisions,'single_solids':report['all_parts_single_solid']}))
App.closeDocument(doc.Name)

