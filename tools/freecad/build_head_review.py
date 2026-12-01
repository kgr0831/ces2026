"""Six-punch head: actual solids and a bounded kinematic review, not fabrication.

No measured interfaces are invented. Orange wire boxes are declared keep-out
study volumes, NOT TAU models. New blue parts are our proposed geometry.
Coordinate conversion is explicit: CAD Y = - reading-face Y.
"""
import json
import math
import csv
from pathlib import Path
import FreeCAD as App
import FreeCADGui as Gui
import Part
from pivy import coin
from PySide import QtCore

ROOT = Path(r"C:\CES2026")
OUT = ROOT / 'output/freecad/head_revC'
OUT.mkdir(parents=True, exist_ok=True)
VIEWS = OUT / 'views'
VIEWS.mkdir(exist_ok=True)
V = App.Vector
doc = App.newDocument('SixPunchMotionReviewC')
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
    obj.ViewObject.ShapeColor = color
    obj.ViewObject.LineColor = (.12, .14, .16)
    obj.ViewObject.DisplayMode = 'Flat Lines'
    obj.ViewObject.LineWidth = 1.4
    features.append(obj)
    if group == 'keepout_not_a_part':
        reference_only.append(obj)
        obj.ViewObject.Transparency = 85
        obj.ViewObject.DisplayMode = 'Wireframe'
        obj.ViewObject.LineColor = (.9, .42, .06)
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

def settle():
    event_loop = QtCore.QEventLoop()
    QtCore.QTimer.singleShot(700,event_loop.quit)
    event_loop.exec_()
    Gui.updateGui()

def save_view(name, visible=None, orientation='iso', arrows=None):
    for obj in features:
        obj.ViewObject.Visibility = visible is None or obj in visible
    doc.recompute()
    view = Gui.activeDocument().activeView()
    {'iso':view.viewAxonometric,'top':view.viewTop,'front':view.viewFront,'right':view.viewRight,'bottom':view.viewBottom}[orientation]()
    settle()
    view.fitAll()
    Gui.updateGui()
    view.saveImage(str(VIEWS/(name+'.png')),1800,1200,'White')
    if arrows:
        cam=view.getCameraNode();p=V(*cam.position.getValue().getValue())
        inv=view.getCameraOrientation().inverted();height=cam.height.getValue()
        def project(point):
            v=inv.multVec(point-p)
            return [900+v.x*1200/height,600-v.y*1200/height]
        arrow_projections[name+'.png']=[{'start':project(a),'end':project(b)} for a,b in arrows]

params = {
    'kind':'kinematic engineering proposal, not measured hardware',
    'coordinate_mapping':{'CAD_X':'reading X','CAD_Y':'minus reading Y','CAD_Z':'up from paper underside'},
    'reading_point_xy_mm':[[-1.2,-2.4],[-1.2,0],[-1.2,2.4],[1.2,-2.4],[1.2,0],[1.2,2.4]],
    'lever_tiers_z_mm':[-24,-56,-88], 'input_arm_mm':40, 'output_arm_mm':20,
    'lever_width_mm':8, 'lever_height_mm':10, 'central_material_limit_abs_x_mm':3.3,
    'punch_stock_diameter_mm':2, 'punch_neck_diameter_mm':1.5, 'guide_hole_diameter_mm':1.6,
    'punch_neck_start_z_mm':-15, 'punch_tip_max_off_z_mm':-.2,
    'bend_centerline_radius_mm':2, 'punch_leg_length_mm':4,
    'keeper_slot_height_mm':2.4, 'keeper_slot_width_y_mm':2.6,
    'lever_output_rise_mm':1.2, 'theta_max_deg':math.degrees(math.asin(1.2/20)),
    'bushing_od_mm':6, 'lever_bore_mm':6.1,
    'bearing_radial_play_target_mm':.05,
    'bearing_play_in_simulation':False,
    'paper_thickness_assumed_mm':.2, 'paper_thickness_measured':False,
    'die_cavity_radius_mm':1, 'die_cavity_depth_mm':.7,
    'toggle_link_centers_mm':15, 'toggle_knee_closed_x_mm':.6, 'toggle_knee_open_x_mm':-5,
    'actuator_interface':'omitted; factory fork, mount, spring and force not measured',
    'hardware_geometry':'fasteners omitted from this kinematic review; no fastener collision claim',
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
base=feature('B00_ProposedBase300x220x6',box(300,220,6,-110,-110,-141),(.79,.69,.50),
    'Own base outline; may be cut from ordered400x600x6 stock. No mounting holes released.')
frame_parts=[box(96,70,3,-48,-35,-135)]
lever_items=[]

for n in range(1,7):
    row=(n-1)%3
    sign=-1 if n<=3 else 1
    ry=(row-1)*2.4
    z=[-24,-56,-88][row]
    out=V(sign*3.2,-ry,0)
    u=V(sign*math.cos(math.pi/6),-(row-1)*.5,0) if row!=1 else V(sign,0,0)
    axis=V(-u.y,u.x,0)
    pivot_xy=out+u*20
    pivot=V(pivot_xy.x,pivot_xy.y,z)
    input_xy=out+u*60
    stem_x=sign*1.2

    body=capsule(out,out+u*51,8,10,z-5)
    tongue=oriented_box(48,63,-1.1,1.1,z-3,z+3,out,u)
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
        'Own 40:20 lever proposal. Open-top output pocket and removable keeper. Not a factory part.')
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
    frame_parts.append(oriented_box(16,24,-4,4,-132,z-13,out,u))
    frame_parts.append(oriented_box(12,28,-9,9,z-13,z-10,out,u))
    for va,vb in [(-7.2,-4.2),(4.2,7.2)]:
        ear=oriented_box(15,25,va,vb,z-10,z+5,out,u)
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
                 'rod_centerline_approx_mm':length,'cut_blank_study_mm':math.ceil(length+5)})
    lever_items.append({'n':n,'row':row,'sign':sign,'out':out,'u':u,'axis':axis,'pivot':pivot,
        'lever':lever,'keeper':cap,'pin':pin,'bearing':bearing,'envelope':envelope,
        'nominal_shapes':{'lever':body,'keeper':keeper,'pin':pin_shape}})

guide_holes=[(-18,-24),(-18,24),(18,-24),(18,24)]
for x,y in guide_holes:
    post=box(8,8,116,x-4,y-4,-132)
    flange=box(12,12,3,x-6,y-6,-16)
    post=post.fuse(flange)
    post=post.cut(cylinder(1.7,12,x,y,-23))
    post=post.cut(hexagon(6,2.8,x,y,-18.6))
    post=post.cut(box(8,6.6,2.8,x-8,y-3.3,-18.6))
    frame_parts.append(post)
frame_shape=union(frame_parts)
frame=feature('F00_IntegralSupportProposal',frame_shape,BLUE,
    'Own one-piece support tower, includes six pivot brackets and four guide supports. No print/strength approval.')

def guide_shape(z):
    s=box(50,60,3,-25,-30,z)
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
A=V(0,-2.2,42)
B=V(0,2.2,42-closed_separation)
for ya,yb in [(-2.6,-.1),(4.5,7)]:
    ear=box(8,yb-ya,B.z+4-4.2,-4,ya,4.2)
    ear=ear.cut(cylinder(1.7,20,0,-8,B.z,V(0,1,0)))
    die_shape=die_shape.fuse(ear)
die_shape=die_shape.cut(box(8.6,4.6,B.z+4.3-4.2,-4.3,-.1,4.2))
die=feature('D01_MovingDieCarrier',die_shape.removeSplitter(),(.84,.59,.28),
    'Own female die trial geometry. Closed underside0.2 is assumed paper thickness, not a measurement.')

bridge_shape=box(32,60,10,-16,-30,50)
for y in [-24,24]:
    bridge_shape=bridge_shape.cut(cylinder(5.2,8.01,0,y,49.99))
    bridge_shape=bridge_shape.cut(cylinder(1.7,12,0,y,49))
for ya,yb in [(-7,-4.5),(.1,2.6)]:
    ear=box(8,yb-ya,12,-4,ya,38)
    ear=ear.cut(cylinder(1.7,20,0,-10,42,V(0,1,0)))
    bridge_shape=bridge_shape.fuse(ear)
bridge_shape=bridge_shape.fuse(box(6,9,25,4.6,-4.5,25))
bridge_shape=bridge_shape.fuse(box(6,9,25,-15,-4.5,25))
bridge=feature('F01_ToggleBridgeAndStops',bridge_shape.removeSplitter(),BLUE,
    'Own over-center stop proposal. Stop contact and all link lengths are checked geometrically; load not tested.')

def link_shape(a,b,y0):
    # Capsule directly in XZ; no reflective coordinate transform of a solid.
    aa,bb=V(a.x,y0,a.z),V(b.x,y0,b.z)
    delta=bb-aa;delta.normalize()
    normal=V(-delta.z,0,delta.x)
    pts=[aa+normal*4,bb+normal*4,bb-normal*4,aa-normal*4]
    web=Part.Face(Part.makePolygon(pts+[pts[0]])).extrude(V(0,4,0))
    s=union([web,cylinder(4,4,a.x,y0,a.z,V(0,1,0)),cylinder(4,4,b.x,y0,b.z,V(0,1,0))])
    for p in [a,b]:
        s=s.cut(cylinder(1.7,8,p.x,y0-2,p.z,V(0,1,0)))
    return s.removeSplitter()

def toggle_pose(kx):
    half=math.sqrt(225-kx*kx)
    b=V(0,2.2,42-2*half)
    k=V(kx,0,42-half)
    return b,k

b0,k0=toggle_pose(.6)
link_top=feature('T01_UpperToggleLink',link_shape(A,k0,-4.2),(.72,.30,.30),
    'Own upper toggle,15mm between pivots; M3 eye geometry nominal, fasteners omitted.')
link_bottom=feature('T02_LowerToggleLink',link_shape(k0,b0,.2),(.72,.30,.30),
    'Own lower toggle,15mm between pivots; phase includes the0.024mm center-crossing dip.')

balances=[]
for index,y in enumerate([-24,24],1):
    rocker=capsule(V(13,y,0),V(73,y,0),8,8,4.2)
    rocker=rocker.fuse(cylinder(6,8,33,y-4,8.2,V(0,1,0)))
    # A cylindrical cam gives line contact across6mm rather than a point load.
    rocker=rocker.fuse(cylinder(3,6,13,y-3,11.2,V(0,1,0)))
    cup=box(24,16,24,61,y-8,10.2).cut(box(20,12,22.2,63,y-6,12.2))
    for by in [y-8,y+8]:
        boss=cylinder(4,6,73,by,28.2)
        boss=boss.cut(cylinder(1.7,10,73,by,27))
        boss=boss.cut(hexagon(6,2.6,73,by,28.2))
        cup=cup.fuse(boss)
    rocker=rocker.fuse(cup)
    rocker=rocker.cut(cylinder(3.05,20,33,y-10,8.2,V(0,1,0))).removeSplitter()
    lid=box(24,24,2,61,y-12,34.2)
    for by in [y-8,y+8]:lid=lid.cut(cylinder(1.7,4,73,by,33.2))
    obj=feature(f'W{index:02}_RockerAndEmptyWeightCup',rocker,(.54,.66,.24),
        'Own20:40 counterbalance proposal. Empty cup shown: spare-nut payload must be adjusted by physical test.')
    lid_obj=feature(f'W{index:02}_CupCover',lid,(.54,.66,.24),
        'Own cover proposal; M3x12 retention fasteners omitted from CAD. Secure payload before actuation.')
    sleeve=cylinder(3,8.4,33,y-4.2,8.2,V(0,1,0)).cut(cylinder(1.7,10,33,y-5,8.2,V(0,1,0)))
    sleeve_obj=feature(f'W{index:02}_PivotSleeve',sleeve,BLUE,'Own Ø6/3.4 sleeve; M3x20 pivot fastener omitted.')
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

# Static interference check: contacts between pivot sleeves and frame ears are
# intended nominal contacts; all other actual solid penetrations are reported.
actual=[o for o in features if o not in reference_only]
static_overlaps=[]
for i,a in enumerate(actual):
    for b in actual[i+1:]:
        vol=volume_overlap(a.Shape,b.Shape)
        if vol > .002:
            static_overlaps.append({'a':a.Name,'b':b.Name,'overlap_mm3':vol})

# Nominal slot-plane bounds. They do not substitute for clearance checks on the
# actual bent rod, trim edge, keeper keys and support frame below.
def pin_bounds(item,theta):
    sn,cs=math.sin(theta),math.cos(theta)
    ux=abs(item['u'].x)
    radial=math.sqrt(1-(sn*ux)**2)
    lower=(-1.2+sn*(20-.1*ux)+radial)/cs-.2
    upper=(1.2+sn*(20-4*ux)-radial)/cs-.2
    return lower,upper

samples=[]
motion_overlaps=[]
for item in lever_items:
    other_objects=[o for o in actual if o not in [item['lever'],item['keeper'],item['pin']]]
    for fraction in [0,.25,.5,.75,1]:
        theta=math.asin(1.2/20)*fraction
        lo,hi=pin_bounds(item,theta)
        assert lo <= hi
        # Interior test positions avoid claiming numerical tangency as a
        # penetration. Both ends of the admissible backlash interval are tested.
        for bound,pz in [('lower',lo+.003),('upper',hi-.003)]:
            lever_s=transform(item['nominal_shapes']['lever'],item['pivot'],item['axis'],math.degrees(theta))
            cap_s=transform(item['nominal_shapes']['keeper'],item['pivot'],item['axis'],math.degrees(theta))
            pin_s=item['nominal_shapes']['pin'].copy();pin_s.translate(V(0,0,pz))
            moving=[('lever',lever_s),('keeper',cap_s),('pin',pin_s)]
            sample={'dot':item['n'],'theta_deg':math.degrees(theta),'bound':bound,
                'pin_shift_z_mm':pz,'tip_z_mm':-.2+pz,'lower_bound_mm':lo,'upper_bound_mm':hi}
            samples.append(sample)
            for name,s in moving:
                for other in other_objects:
                    vol=volume_overlap(s,other.Shape)
                    if vol>.002:
                        motion_overlaps.append({**sample,'moving':name,'other':other.Name,'overlap_mm3':vol})
            for i,(an,sa) in enumerate(moving):
                for bn,sb in moving[i+1:]:
                    vol=volume_overlap(sa,sb)
                    if vol>.002:
                        motion_overlaps.append({**sample,'moving':an,'other':bn,'overlap_mm3':vol})

# Toggle geometry and interference throughout the full crossing, not only at stops.
toggle_samples=[]
toggle_overlaps=[]
counterbalance_contacts=[]
head_swept_max_x=max(o.Shape.BoundBox.XMax for o in actual if o!=base)
for kx in [.6,.3,0,-1,-2,-3,-4,-5]:
    b,k=toggle_pose(kx)
    ds=die.Shape.copy();ds.translate(V(0,0,b.z-b0.z))
    s1=link_shape(A,k,-4.2);s2=link_shape(k,b,.2)
    assert abs(math.hypot(k.x-A.x,k.z-A.z)-15)<1e-8
    assert abs(math.hypot(k.x-b.x,k.z-b.z)-15)<1e-8
    moving=[('die',ds),('upper_link',s1),('lower_link',s2)]
    rtheta=rocker_theta(b.z-b0.z)
    for index,balance in enumerate(balances,1):
        for key in ['rocker','lid']:
            transformed=transform(balance[key+'_shape'],balance['pivot'],V(0,1,0),math.degrees(rtheta))
            moving.append((f'counterbalance{index}_{key}',transformed))
            if key=='rocker':
                gap,points_pair,_=transformed.distToShape(ds)
                contact=points_pair[0][0]
                counterbalance_contacts.append({'knee_x':kx,'unit':index,'gap_mm':gap,
                    'contact_xyz_mm':[contact.x,contact.y,contact.z],
                    'expected_pad_z_mm':14.2+b.z-b0.z})
    head_swept_max_x=max([head_swept_max_x]+[s.BoundBox.XMax for _,s in moving])
    ts={'knee_x':kx,'die_shift_mm':b.z-b0.z,'die_underside_z_mm':.2+b.z-b0.z}
    toggle_samples.append(ts)
    for name,s in moving:
        for other in actual:
            if other in [die,link_top,link_bottom]+[b[k] for b in balances for k in ['rocker','lid']]:continue
            vol=volume_overlap(s,other.Shape)
            if vol>.002:toggle_overlaps.append({**ts,'moving':name,'other':other.Name,'overlap_mm3':vol})
    for i,(an,sa) in enumerate(moving):
        for bn,sb in moving[i+1:]:
            vol=volume_overlap(sa,sb)
            if vol>.002:toggle_overlaps.append({**ts,'moving':an,'other':bn,'overlap_mm3':vol})

# Assembly paths use the same actual solids. An already-inserted lower link
# prevents the 'slide it through the outer clevis ear' assembly mistake.
core=[base,frame]+[i[k] for i in lever_items for k in ['lever','keeper','pin','bearing']]
insertion_overlaps=[]
insertion_samples=[]
def insertion(name,movers,already_installed,offsets):
    for dz in offsets:
        insertion_samples.append({'stage':name,'translation_z_mm':dz})
        for moving_name,shape in movers:
            s=shape.copy();s.translate(V(0,0,dz))
            for other in already_installed:
                vol=volume_overlap(s,other.Shape)
                if vol>.002:
                    insertion_overlaps.append({'stage':name,'dz_mm':dz,'moving':moving_name,'other':other.Name,'overlap_mm3':vol})
insertion('lower_guide_from_above',[('lower_guide',lower.Shape)],core,[20,10,5,0])
insertion('bed_and_rails_from_above',[('upper_guide',upper.Shape)],core+[lower]+spacers,[20,10,5,0])
counter_parts=[b[k] for b in balances for k in ['rocker','lid','sleeve']]
insertion('counterbalance_into_ears',[(o.Name,o.Shape) for o in counter_parts],core+[lower,upper]+spacers,[20,10,5,0])
insertion('carrier_over_rails',[('carrier',die.Shape)],core+[lower,upper]+spacers+counter_parts,[70,40,10,0])
insertion('lower_link_from_above',[('lower_link',link_bottom.Shape)],core+[lower,upper,die]+spacers+counter_parts,[20,10,5,0])
insertion('upper_link_into_uninstalled_bridge',[('upper_link',link_top.Shape)],[bridge],[-15,-10,-5,0])
insertion('bridge_with_upper_link_from_above',[('bridge',bridge.Shape),('upper_link',link_top.Shape)],core+[lower,upper,die,link_bottom]+spacers+counter_parts,[20,10,5,0])

pin_pair_gaps=[]
for i,a in enumerate(lever_items):
    for b in lever_items[i+1:]:
        pin_pair_gaps.append({'a':a['n'],'b':b['n'],'surface_gap_mm':a['pin'].Shape.distToShape(b['pin'].Shape)[0]})
keepout_overlaps=[]
for r in reference_only:
    for other in actual:
        vol=volume_overlap(r.Shape,other.Shape)
        if vol>.002:keepout_overlaps.append({'reference':r.Name,'part':other.Name,'overlap_mm3':vol})

save_view('01_head_overview')
save_view('02_head_no_envelopes',actual)
save_view('03_top',actual,'top')
save_view('04_front',actual,'front')
save_view('05_right',actual,'right')
pins=[i['pin'] for i in lever_items]
levers=[i['lever'] for i in lever_items]
keepers=[i['keeper'] for i in lever_items]
bearings=[i['bearing'] for i in lever_items]
save_view('06_six_punches',pins)
save_view('07_linkage_core',pins+levers+keepers+bearings)
save_view('08_guide_stack',[lower,upper]+spacers+pins)
save_view('09_toggle_closed',[upper,die,bridge,link_top,link_bottom]+counter_parts)
save_view('27_toggle_closed_close',[die,bridge,link_top,link_bottom])
die.Shape=ds;link_top.Shape=s1;link_bottom.Shape=s2
for balance in balances:
    for key in ['rocker','lid']:balance[key].Shape=transform(balance[key+'_shape'],balance['pivot'],V(0,1,0),math.degrees(rtheta))
save_view('10_toggle_open',[upper,die,bridge,link_top,link_bottom]+counter_parts)
save_view('28_toggle_open_close',[die,bridge,link_top,link_bottom])
die.Shape=die_shape.removeSplitter();link_top.Shape=link_shape(A,k0,-4.2);link_bottom.Shape=link_shape(k0,b0,.2)
for balance in balances:
    for key in ['rocker','lid']:balance[key].Shape=balance[key+'_shape']
item=lever_items[3]
save_view('11_one_linkage',[item[k] for k in ['lever','keeper','pin','bearing']])
cap_original=item['keeper'].Shape.copy()
raised=cap_original.copy();raised.translate(V(0,0,9));item['keeper'].Shape=raised
ac=raised.BoundBox.Center+V(0,-5,0)
save_view('12_removable_keeper',[item[k] for k in ['lever','keeper','pin','bearing']],
    arrows=[(ac,ac-V(0,0,9))])
item['keeper'].Shape=cap_original
item=lever_items[1]
theta=math.asin(1.2/20);lo,hi=pin_bounds(item,theta)
for kind in ['lever','keeper']:
    item[kind].Shape=transform(item['nominal_shapes'][kind],item['pivot'],item['axis'],math.degrees(theta))
ps=item['nominal_shapes']['pin'].copy();ps.translate(V(0,0,lo+.003));item['pin'].Shape=ps
save_view('13_point2_on',pins+levers+keepers+bearings+[lower])
for kind in ['lever','keeper','pin']:item[kind].Shape=item['nominal_shapes'][kind]
save_view('14_frame_only',[frame,base])
assembled=[frame,base]
for row in [0,1,2]:
    group=[i for i in lever_items if i['row']==row]
    if row==0:
        save_view('15_top_levers',assembled+[i[k] for i in group for k in ['lever','bearing']])
    assembled += [i[k] for i in group for k in ['lever','keeper','pin','bearing']]
    save_view(['16_top_punches','17_middle_punches','18_lower_punches'][row],assembled)
save_view('19_lower_guide',assembled+[lower]+spacers,
    arrows=[(V(x,y,8),V(x,y,-10)) for x,y in guide_holes])
save_view('20_bed_and_rails',assembled+[lower,upper]+spacers,
    arrows=[(V(x,y,18),V(x,y,0)) for x,y in guide_holes])
save_view('21_carrier_and_lower_link',assembled+[lower,upper,die,link_bottom]+spacers+counter_parts)
save_view('22_bridge_and_upper_link',actual)
save_view('23_counterbalance',[upper,die]+counter_parts)
save_view('24_lower_guide_close',[lower],'top')
save_view('25_one_punch_close',[lever_items[3]['pin']])
save_view('26_die_underside',[die],'bottom')
save_view('29_guide_stack_only',[lower,upper]+spacers)
(OUT/'assembly_arrows.json').write_text(json.dumps(arrow_projections,indent=2),encoding='utf-8')
for o in features:o.ViewObject.Visibility=True
doc.recompute()
Gui.activeDocument().activeView().viewAxonometric();settle();Gui.activeDocument().activeView().fitAll()
doc.saveAs(str(OUT/'head_motion_review_revC.FCStd'))
Part.export(actual,str(OUT/'head_motion_review_revC.step'))

with (OUT/'point_coordinates.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
with (OUT/'motion_samples.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(samples[0]));w.writeheader();w.writerows(samples)
report={
    'release':'REVIEW ONLY - DO NOT FABRICATE',
    'printer_complete':False,'actual_measurements':False,'force_test':False,
    'previous_goal_turn_classification':'progress: new Uno circuit/fixture book and verified CAD files',
    'source_geometry':'RevA proposed D20 coordinates and lever tiers; own engineering changes explicitly parameterized',
    'parameters':params,'stock_rod_centerline_sum_mm':sum(r['rod_centerline_approx_mm'] for r in rows),
    'stock_rod_cut_blanks_sum_mm':sum(r['cut_blank_study_mm'] for r in rows),
    'raw_rod_stock_mm':1000,
    'own_proposal_solid_volume_mm3':sum(o.Shape.Volume for o in actual if o not in pins+[base]),
    'valid_shapes':all(o.Shape.isValid() for o in features),
    'actual_part_count':len(actual),'reference_keepout_count':len(reference_only),
    'static_overlaps':static_overlaps,'motion_pose_count':len(samples),
    'motion_overlaps':motion_overlaps,'toggle_pose_count':len(toggle_samples),
    'toggle_overlaps':toggle_overlaps,'toggle_samples':toggle_samples,
    'insertion_sample_count':len(insertion_samples),'insertion_samples':insertion_samples,
    'insertion_overlaps':insertion_overlaps,'punch_pair_surface_gaps':pin_pair_gaps,
    'keepout_intersections':keepout_overlaps,
    'open_state_self_hold_demonstrated':False,
    'open_hold_issue':'Without counterbalance, carrier gravity returns knee toward0. A20:40 gravity counterbalance using existing spare nuts is now modeled. It holds either stop only if net carrier bias is upward and exceeds actual friction. Payload/mass, force and retention are unmeasured; automatic feeding is NOT released.',
    'counterbalance_max_angle_deg':math.degrees(rocker_theta(die_lift)),
    'counterbalance_contacts':counterbalance_contacts,
    'head_swept_max_x_mm':head_swept_max_x,
    'feed_station_rule':'RevA feed axisX+40 is NOT retained with this head. Reserve all feed hardware upstream of the reviewed head motion envelope plus clearance. Actual roller axis requires measured diameter/shaft geometry.',
    'rod_bend_issue':'R2 centerline onØ2 stock gives outer-fiber engineering strain estimate50% under a neutral-axis simplification. SUS grade/condition and bend method unverified. CAD shape is not proof it can be formed. A physical trial is mandatory.',
    'stls_released':False,
    'closed_hold_issue':'Positive stop reacts punching compression. Zero-load retention and preload are not proved.',
    'motion_sampling_scope':'One moving dot at a time; other dots at nominal maximum-off positions. Nominal rigid parts only; samples are not a continuous collision proof.',
    'scope_exclusions':['Factory actuator/fork/mount/spring and wire shapes','Fasteners and tool access','Physical tolerances and bearing play','Elastic deformation, forces and wear','Roller feed and automatic clamp actuation'],
    'forbidden_inferences':['No collision in sampled ideal geometry does not prove continuous or physical motion','Orange boxes are not actual parts','CAD validity is not strength or printability validation','Rod blank study is not an approved cut list'],
    'purchase_new_components':False,'hosted_api_used':False,
}
(OUT/'review.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'output':str(OUT),'valid_shapes':report['valid_shapes'],
    'static_overlap_count':len(static_overlaps),'motion_overlap_count':len(motion_overlaps),
    'toggle_overlap_count':len(toggle_overlaps),'poses':len(samples),
    'fabrication_released':False}))
