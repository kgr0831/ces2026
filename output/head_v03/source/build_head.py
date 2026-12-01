"""Build the v03 Braille head from the named solids in the supplied v02 ZIP.

Run with a FreeCAD 1.1 Python environment (FreeCAD, Part, Import, MeshPart).
python build_head.py --input /path/to/out.zip --out /path/to/new/output
Coordinates are millimetres. Local channel +Y faces the centre of the head.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import FreeCAD as App
import Import
import Mesh
import MeshPart
import Part

V = App.Vector
X, Y, Z = V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)
DEFAULTS = {
    "cap": 1.6, "socket_diameter": 1.2, "socket_wall": 0.90,
    "glue_recess_depth": 0.8, "glue_tail": 1.45,
    "guide_pocket_depth": 0.45, "keeper_clearance": 0.20,
    "study_stroke": 10.0, "study_fork_height_off": 24.0,
    "study_fork_hole": 2.6, "study_fork_inner": 2.8, "study_fork_outer": 6.0,
    "study_shoulder_diameter": 2.4, "study_slot_diametral_clearance": 0.40,
    "study_relative_travel": 10.4, "study_spring_seat_distance_off": 20.0,
    "study_shoulder_length":19.90, "study_head_diameter":4.80, "study_head_height":2.00,
    "study_nut_across_flats":4.10, "study_nut_height":2.35, "study_thread_envelope_diameter":1.70,
    "study_short_tip_diameter":3.00, "study_short_tip_off_projection":2.00,
    "study_internal_spring_OD":11.40, "study_internal_spring_ID":6.60,
    "study_drive_spring_OD":10.00, "study_drive_spring_ID":7.00,
}
# No measurement or commercial thread size is implied by a study parameter.
TRAVEL = 2.0
SIDES = ("front", "back")
INDICES = (1, 2, 3)
ARM = (75.2, 82.2, 89.2)
XPOS = (-32., 32., 0.)
PIN = ((-1.2, -2.4), (1.2, -2.4), (-1.2, 0.))
CORE_ID = "out/head_layout_v02.step"


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1-x0, y1-y0, z1-z0, V(x0, y0, z0))


def cyl(r, h, x, y, z, axis=Z):
    return Part.makeCylinder(r, h, V(x, y, z), axis)


def copy_move(shape, x=0, y=0, z=0):
    s = shape.copy()
    s.translate(V(x, y, z))
    return s


def rotate_back(shape):
    s = shape.copy()
    s.rotate(V(), Z, 180.)
    return s


def poly(points):
    verts = [V(*p) for p in points]
    return Part.makePolygon(verts + verts[:1])


def prism(points, vector):
    return Part.Face(poly(points)).extrude(V(*vector))


def one(shape):
    shape = shape.removeSplitter()
    if len(shape.Solids) != 1 or not shape.isValid():
        raise ValueError(f"Expected one valid solid, got {len(shape.Solids)}")
    return shape.Solids[0]


def join(*parts):
    return one(parts[0].multiFuse(list(parts[1:])))


def capsule_xy(p, q, r, z, height):
    dx, dy = q[0]-p[0], q[1]-p[1]
    length = math.hypot(dx, dy)
    nx, ny = -dy*r/length, dx*r/length
    side = prism([(p[0]+nx, p[1]+ny, z), (q[0]+nx, q[1]+ny, z),
                  (q[0]-nx, q[1]-ny, z), (p[0]-nx, p[1]-ny, z)], (0, 0, height))
    return join(cyl(r, height, *p, z), side, cyl(r, height, *q, z))


def tier(side, i):
    # Exchange only the distal elevations. Actuator, post and dot XY stay put.
    return {("front", 3): 2, ("back", 2): 3}.get((side, i), i)


def slider_id(side, i):
    return f"slider_{i}" if i == 1 else f"slider_{i}_{side}"


def source_shapes(path):
    with ZipFile(path) as archive, TemporaryDirectory() as scratch:
        payload = archive.read(CORE_ID)
        step = Path(scratch)/"source.step"
        step.write_bytes(payload)
        doc = App.newDocument("V02Input")
        try:
            Import.insert(str(step), doc.Name)
            parts = {o.Label:o.Shape.Solids[0].copy() for o in doc.Objects
                     if o.TypeId == "Part::Feature" and len(o.Shape.Solids) == 1}
        finally:
            App.closeDocument(doc.Name)
    if len(parts) != 36:
        raise ValueError(f"Expected 36 v02 components, found {len(parts)}")
    return parts, hashlib.sha256(payload).hexdigest()


def slider(base, side, i, p):
    n = i-1
    arm_z, tip_z = ARM[n], ARM[tier(side, i)-1]
    x0 = XPOS[n]
    post = arm_z+28
    cx, cy = PIN[n]
    direction = ((-.72, -.69), (.72, -.69), (-.58, -.82))[n]
    norm = math.hypot(*direction)
    dx, dy = (c/norm for c in direction)
    r = p["socket_diameter"]/2
    ro = r + p["socket_wall"]
    def at(t):
        return (cx+dx*t, cy+dy*t)
    # Read the actual edges of the old arm at the splice station from the STEP.
    cut_y = -20.
    plane = Part.makePlane(110, 150, V(-55, cut_y, 160), Y, X)
    section = base.section(plane)
    xs = [v.Point.x for v in section.Vertexes if abs(v.Point.z-arm_z)<.002]
    if len(xs)<2:
        raise ValueError(f"Cannot locate the arm at Y={cut_y}: {xs}")
    old = base.cut(box(-60, 60, cut_y, 5, arm_z-1, arm_z+6))
    def section_wire(xlo, xhi, yy, zz):
        return poly([(xlo,yy,zz),(xhi,yy,zz),(xhi,yy,zz+4),(xlo,yy,zz+4)])
    # The shifted tips keep their upper and lower faces parallel to the paper.
    # A ramp joins them to the unmodified root; the round capsule carries the bore.
    tail = at(4.3)
    xmid = (min(xs)+max(xs))/2
    midx = xmid*0.35 + tail[0]*0.65
    join_y = tail[1]
    ramp = Part.makeLoft([section_wire(min(xs), max(xs), cut_y, arm_z),
                          section_wire(midx-2.2, midx+2.2, -10.5, tip_z),
                          section_wire(tail[0]-1.35, tail[0]+1.35, join_y, tip_z)],
                         True, True)
    tip = capsule_xy((cx,cy), tail, ro, tip_z, 4.)
    root = join(old, ramp, tip)
    depth = 4.-p["cap"]
    bore = cyl(r, depth+.02, cx, cy, tip_z-.02)
    recess = capsule_xy((cx,cy), at(p["glue_tail"]), r,
                        tip_z-.02, p["glue_recess_depth"]+.02)
    # Lower yoke cross-pin is independent of the solenoid fork. The shallow
    # central relief clears the opposite, unperforated short shaft end.
    lower_hole = cyl(1.05, 12., x0-6, -46., post-5.3, X)
    short_relief = cyl(2.2, 3.02, x0, -46., post-3.0)
    independent = one(root.cut(bore.fuse(recess)))
    finished = one(independent.cut(lower_hole).cut(short_relief))
    glue = capsule_xy((cx,cy), at(p["glue_tail"]), r, tip_z+.15,
                      p["glue_recess_depth"]-.15).cut(cyl(.5, 2., cx, cy, tip_z-.2))
    return independent, finished, one(glue)


def guide(base, xc, low, p):
    # Two enclosed metering wells in the original rear face; outer-only vents.
    pockets = []
    for zz in (low+3., low+17.):
        pockets.append(box(xc-5.5,xc+5.5,-58.02,-58+p["guide_pocket_depth"],zz,zz+10.))
        pockets.append(box(xc+5.4,xc+8.02,-58.02,-58+p["guide_pocket_depth"],
                           zz+4.5,zz+5.5))
    # The open service notches clear the lower yoke pin, nut and retention ears.
    # Leave the original fore/aft bearing walls and the lower full collar.
    top = low+31
    # The original integral lower strike stop blocks insertion of the post from
    # underneath. Transfer the nose to the bracket. The back spine stays intact.
    s=base.cut(box(xc-8.02,xc+8.02,-54.,-47.95,low-.02,low+4.02))
    for pocket in pockets:
        s=s.cut(pocket)
    independent=one(s)
    for notch in (box(xc-8.1,xc-5.17,-49.15,-42.85,top-7.4,top+.02),
                  box(xc+5.17,xc+8.1,-49.15,-42.85,top-7.4,top+.02)):
        s=s.cut(notch)
    return independent,one(s)


def bracket(base, p):
    additions=[]
    for x, az in zip(XPOS, ARM):
        low=az-6
        # Under-shelf has an integral 45 degree underside, and an actual flat seat.
        additions.append(prism([(x-8.15,-58.25,low-12.0),(x-8.15,-48,low-1.75),
                                (x-8.15,-48,low),(x-8.15,-58.25,low)], (16.30,0,0)))
        additions.append(box(x-8.,x+8.,-52.5,-48.,low-.10,low+4.))
        for xa, xb in ((x-10.,x-8.),(x+8.+p["keeper_clearance"],x+10.+p["keeper_clearance"])):
            # The end datum is on the left. A single right-side cheek leaves the
            # upper and lower vent exits open, with clearance for dry assembly.
            h0, h1 = (1.,25.) if xa<x else (11.,20.)
            additions.append(prism([(xa,-58.25,low+h0-1),(xa,-54.,low+h0+3.25),
                                    (xa,-54.,low+h1),(xa,-58.25,low+h1)],(xb-xa,0,0)))
    return join(base,*additions)


def slot_tool(x0, x1, cy, arc_top, arc_bottom, rr):
    return join(box(x0,x1,cy-rr,cy+rr,arc_bottom,arc_top),
                cyl(rr,x1-x0,x0,cy,arc_top,X),cyl(rr,x1-x0,x0,cy,arc_bottom,X))


def ring(ro, ri, zlo, zhi):
    return one(cyl(ro,zhi-zlo,0,0,zlo).cut(cyl(ri,zhi-zlo+.04,0,0,zlo-.02)))


def hex_nut(x0, thick, flat, bore, z0):
    r=flat/math.sqrt(3.)
    face=[(x0,r*math.cos(k*math.pi/3),z0+r*math.sin(k*math.pi/3)) for k in range(6)]
    return one(prism(face,(thick,0,0)).cut(cyl(bore,thick+.04,x0-.02,0,z0,X)))


def link_parts(p):
    """Channel template. Origin = v02 post upper face, shaft on (0,0)."""
    bottom=10.; top=36.
    f=top+p["study_fork_height_off"]
    sr=p["study_shoulder_diameter"]/2
    rr=sr+p["study_slot_diametral_clearance"]/2
    slot_hi=f+sr-rr
    slot_lo=f+rr-sr-p["study_relative_travel"]
    cheek_floor=slot_lo-rr-1.7
    base=box(-14.6,14.6,-8.8,3.4,0,3.0).cut(cyl(2.2,3.2,0,0,-.1))
    items=[base,box(-14.6,14.6,-8.8,5.7,f+8.,f+11.).cut(cyl(3.35,3.2,0,0,f+7.9))]
    for sign in (-1,1):
        a,b=sorted((sign*12.0,sign*14.6))
        items.append(box(a,b,-8.8,-4.8,2.9,f+8.1))
        a,b=sorted((sign*7.2,sign*9.6))
        cheek=box(a,b,-3.3,3.3,cheek_floor,f+8.1)
        items.append(cheek.cut(slot_tool(a-.02,b+.02,0,slot_hi,slot_lo,rr)))
        a,b=sorted((sign*5.22, sign*7.5))
        lug=box(a,b,-2.65,2.65,-7.5,.1)
        items.append(lug.cut(cyl(1.05,b-a+.1,a-.05,0,-5.3,X)))
    yoke=join(*items)
    footbolt=join(cyl(1.,15.2,-7.6,0,-5.3,X),
                  cyl(1.9,1.8,-9.3,0,-5.3,X),cyl(.84,3.1,7.5,0,-5.3,X))
    footnut=hex_nut(7.60,2.3,4.,.86,-5.3)
    # One rigid plunger through an assumed bore; both ends translate together.
    half=p["study_fork_outer"]/2
    inner=p["study_fork_inner"]/2
    zlo=bottom-p["study_short_tip_off_projection"]
    core=cyl(p["study_short_tip_diameter"]/2,f-4.8-zlo,0,0,zlo)
    pieces=[core,cyl(5.9,.8,0,0,f-8),cyl(3.15,3.2,0,0,f-7.2)]
    for a,b in ((-half,-inner),(inner,half)):
        pieces.extend([box(a,b,-3.0,3.0,f-4.2,f),
                       cyl(3.,b-a,a,0,f,X)])
    fork=one(join(*pieces).cut(cyl(p["study_fork_hole"]/2,2*half+.2,-half-.1,0,f,X)))
    tongue=join(box(-1.1,1.1,-2.45,2.45,f,f+5.1),
                cyl(2.45,2.2,-1.1,0,f,X))
    cap_z=f+11+p["study_spring_seat_distance_off"]
    follower=one(join(tongue,cyl(1.95,cap_z-f-4.7,0,0,f+4.9),
                      cyl(5.7,2.6,0,0,cap_z)).cut(cyl(sr+.06,2.4,-1.2,0,f,X)))
    halfshoulder=p["study_shoulder_length"]/2
    hr=p["study_head_diameter"]/2;hh=p["study_head_height"]
    tr=p["study_thread_envelope_diameter"]/2;nh=p["study_nut_height"]
    bolt=join(cyl(sr,2*halfshoulder,-halfshoulder,0,f,X),
              cyl(hr,hh,-halfshoulder-hh,0,f,X),
              cyl(tr,nh+.77,halfshoulder-.01,0,f,X))
    nut=hex_nut(halfshoulder,nh,p["study_nut_across_flats"],tr+.01,f)
    return {"yoke":yoke,"lower_bolt":footbolt,"lower_nut":footnut,"shaft":fork,
            "follower":follower,"fork_bolt":bolt,"fork_nut":nut,
            "drive_spring":ring(p["study_drive_spring_OD"]/2,p["study_drive_spring_ID"]/2,f+11.,cap_z),
            "return_spring":ring(p["study_internal_spring_OD"]/2,p["study_internal_spring_ID"]/2,top,f-8.)}


def oriented(s,side):
    return rotate_back(s) if side=="back" else s.copy()


def assemble(src,p):
    assert 0<p["cap"]<4 and .15<p["glue_recess_depth"]<4-p["cap"]
    assert p["study_stroke"]>=TRAVEL and p["socket_wall"]>0
    assert p["study_shoulder_diameter"] < p["study_fork_hole"]
    assert p["study_fork_inner"]>2.2 and p["study_slot_diametral_clearance"]>0
    assert p["study_relative_travel"]>=p["study_stroke"]-TRAVEL
    models={}
    meta={}
    masters={}
    def add(name,shape,group,channel=None,motion="fixed"):
        models[name]=shape
        meta[name]={"group":group,"channel":channel,"motion":motion}
    for k,group in (("pin_guide","plastic"),("die_pedestal","plastic"),
                    ("die_REFERENCE","reference"),("paper_REFERENCE","reference")):
        add(k,src[k],group)
        if group=="plastic":
            masters[k]=src[k].copy()
    front_bracket=bracket(src["front_bracket"],p)
    master_link=link_parts(p)
    masters["bracket"]=front_bracket
    masters["yoke_STUDY_ONLY"]=master_link["yoke"]
    masters["follower_STUDY_ONLY"]=master_link["follower"]
    for side in SIDES:
        add(side+"_bracket",oriented(front_bracket,side),"plastic")
        for i in INDICES:
            n=i-1
            code=f"{side}{i}"
            arm_z=ARM[n]
            ti=tier(side,i)
            tip_z=ARM[ti-1]
            cx,cy=PIN[n]
            xc=XPOS[n]
            proto=src[f"front_slider_{i}"]
            basic,s,g=slider(proto,side,i,p)
            masters.setdefault(slider_id(side,i),basic)
            masters.setdefault(slider_id(side,i)+"_link_STUDY_ONLY",s)
            add(code+"_slider",oriented(s,side),"concept",code,"output")
            add(code+"_glue_LIMIT",oriented(g,side),"glue",code,"output")
            basic_guide,gd=guide(src[f"front_guide_{i}"],xc,arm_z-6,p)
            masters.setdefault("guide",basic_guide)
            masters.setdefault("guide_link_STUDY_ONLY",gd)
            add(code+"_guide",oriented(gd,side),"concept",code)
            length=tip_z+4-p["cap"]-61.2
            add(code+"_pin",oriented(cyl(.5,length,cx,cy,61.2),side),"reference",code,"output")
            casing=src[f"front_solenoid_REFERENCE_{i}"].cut(cyl(1.9,26.2,xc,-46,arm_z+37.9))
            add(code+"_body",oriented(one(casing),side),"reference",code)
            for key,sh in master_link.items():
                group="concept" if key in ("follower","yoke") else "reference"
                motion=("output" if key in ("yoke","lower_bolt","lower_nut") else
                        key if key in ("return_spring","drive_spring") else "input")
                add(code+"_"+key,oriented(copy_move(sh,xc,-46,arm_z+28),side),group,code,motion)
    return models,meta,masters


def independent_assembly(src,models,meta,masters):
    basic={}; attributes={}
    for name,s in models.items():
        m=meta[name].copy()
        channel=m["channel"]
        if channel:
            key=name[len(channel)+1:]
            i=int(channel[-1]); side=channel[:-1]
            if key=="slider":
                s=oriented(masters[slider_id(side,i)],side);m["group"]="plastic"
            elif key=="guide":
                master=masters["guide"]
                s=oriented(copy_move(master,XPOS[i-1]-XPOS[0],0,ARM[i-1]-ARM[0]),side)
                m["group"]="plastic"
            elif key=="body":
                s=src[f"{side}_solenoid_REFERENCE_{i}"]
            elif key=="shaft":
                s=src[f"{side}_shaft_REFERENCE_{i}"]
                m["motion"]="fixed";name=channel+"_v02_short_end_OFF"
            elif key not in ("pin","glue_LIMIT"):continue
        basic[name]=s;attributes[name]=m
    return basic,attributes


def export_pose(shape, name):
    s=shape.copy()
    if name=="yoke_STUDY_ONLY":
        s.rotate(V(),X,90)
    elif name=="follower_STUDY_ONLY":
        s.rotate(V(),Y,90)
    elif name=="pin_guide":
        s.rotate(V(),X,180)
    b=s.BoundBox
    s.translate(V(-(b.XMin+b.XMax)/2,-(b.YMin+b.YMax)/2,-b.ZMin))
    return s


def component_doc(shapes,meta,path,stem):
    doc=App.newDocument("HeadV03")
    try:
        root=doc.addObject("App::Part","Head");root.Label="Braille Head v03 | OFF"
        groups={}
        for g,n in [("plastic","01 PRINT plastics"),("concept","02 STUDY ONLY linkage"),
                    ("reference","03 REFERENCE hardware and paper"),("glue","04 LIMIT pin adhesive")]:
            if not any(m["group"]==g for m in meta.values()):continue
            group=doc.addObject("App::Part",g.title()+"Group");group.Label=n
            root.addObject(group);groups[g]=group
        for name,shape in shapes.items():
            ob=doc.addObject("Part::Feature","Component")
            group=meta[name]["group"]
            suffix={"plastic":"","concept":"_STUDY_ONLY","reference":"_REF","glue":""}[group]
            ob.Label=name+suffix if not name.endswith("REFERENCE") else name
            ob.Shape=shape
            groups[group].addObject(ob)
        doc.recompute()
        Import.export([root],str(path/(stem+".step")))
        with TemporaryDirectory(dir=path) as tmp:
            target=Path(tmp)/(stem+".FCStd")
            doc.saveAs(str(target))
            target.replace(path/target.name)
    finally:
        App.closeDocument(doc.Name)


def main():
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("--input",required=True,type=Path)
    args.add_argument("--out",required=True,type=Path)
    args.add_argument("--params",type=Path,default=Path(__file__).with_name("parameters.json"))
    opts=args.parse_args()
    p=DEFAULTS.copy()
    if opts.params.exists():
        custom=json.loads(opts.params.read_text(encoding="utf-8"))
        unknown=set(custom)-set(p)
        if unknown: raise ValueError(f"Unknown parameters: {unknown}")
        p.update(custom)
    out=opts.out.resolve()
    dirs=[out/k for k in ("01_print_plastic","02_linkage_STUDY_ONLY","03_hardware_REFERENCE",
                           "04_assembly","05_verification")]
    for folder in dirs: folder.mkdir(parents=True,exist_ok=True)
    src,sha=source_shapes(opts.input)
    shapes,meta,masters=assemble(src,p)
    for key,s in masters.items():
        directory=dirs[1] if key.endswith("STUDY_ONLY") else dirs[0]
        item=export_pose(s,key)
        item.exportStep(str(directory/(key+".step")))
        mesh=MeshPart.meshFromShape(Shape=item,LinearDeflection=.025,AngularDeflection=.12,
                                    Relative=False)
        mesh.write(str(directory/(key+".stl")))
    hardware={"pin_short":shapes["front1_pin"],"pin_middle":shapes["front2_pin"],
              "pin_long":shapes["back3_pin"],"solenoid_body":shapes["front1_body"],
              "die":shapes["die_REFERENCE"]}
    hardware.update({k:s for k,s in link_parts(p).items() if k not in ("yoke","follower")})
    for name,shape in hardware.items():
        export_pose(shape,name).exportStep(str(dirs[2]/(name+"_REF.step")))
    basic,basic_meta=independent_assembly(src,shapes,meta,masters)
    component_doc(basic,basic_meta,dirs[3],"head_v03_independent")
    component_doc(shapes,meta,dirs[3],"head_v03_OFF")
    from verify_head import verify
    verify(out,p,src,sha,shapes,meta,masters,basic,basic_meta)
    from preview_head import render
    render(out,shapes,meta,p)


if __name__=="__main__":
    main()
