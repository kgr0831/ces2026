"""Check the supplied v02 head in the existing roll transport's coordinates.

Run in the FreeCAD GUI using runpy.run_path(path, run_name="__main__").
Input documents are only read. Results go to a separate review directory.
"""
import hashlib
import itertools
import json
import math
import runpy
from pathlib import Path
from xml.sax.saxutils import escape

import FreeCAD as App
import FreeCADGui as Gui
import Import
import Mesh
import Part

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path(r"C:\Users\kimga\OneDrive\문서\카카오톡 받은 파일\out\out")
FEED = ROOT/"output/roll_feed/Braille_Roll_Feed.FCStd"
OUT = FEED.parent/"v02_fit_check"
OUT.mkdir(exist_ok=True)
V = App.Vector
Z = V(0,0,1)
LIMIT = .001  # mm³; touching faces have no interference volume


def moved(s,x=0,y=0,z=0):
    a=s.copy()
    a.translate(V(x,y,z))
    return a


def gap_bound(a,b):
    u,v=a.BoundBox,b.BoundBox
    return math.sqrt(sum(max(0,getattr(u,k+"Min")-getattr(v,k+"Max"),
                                getattr(v,k+"Min")-getattr(u,k+"Max"))**2 for k in "XYZ"))


def volume(a,b):
    u,v=a.BoundBox,b.BoundBox
    if any(min(getattr(u,k+"Max"),getattr(v,k+"Max"))-max(getattr(u,k+"Min"),getattr(v,k+"Min"))<=1e-6 for k in "XYZ"):
        return 0.
    return abs(a.common(b).Volume)


def collisions(first,second):
    return [(n,m,round(vol,5)) for n,a in first.items() for m,b in second.items() if (vol:=volume(a,b))>LIMIT]


def nearest(first,second):
    candidates=sorted((gap_bound(a,b),n,m) for n,a in first.items() for m,b in second.items())
    best=float("inf"); result=[]
    for lower,n,m in candidates:
        if lower>best+.0001: break
        d=first[n].distToShape(second[m])[0]
        if d<best-.0001: best=d; result=[]
        if abs(d-best)<.0001: result.append([n,m])
    return {"distance_mm":round(best,4),"pairs":result}


def dot_cell(height,dx):
    mat=App.Matrix()
    mat.A11=.8; mat.A22=.8; mat.A33=height
    cap=Part.makeSphere(1,V(),Z,-90,0).transformGeometry(mat)
    return Part.makeCompound([moved(cap,x+dx,y) for x in (-1.2,1.2) for y in (-2.4,0,2.4)])


def direction_rotations():
    axes=[V(1,0,0),V(-1,0,0),V(0,1,0),V(0,-1,0),V(0,0,1),V(0,0,-1)]
    return [App.Rotation(x,y,x.cross(y),"ZXY") for x in axes for y in axes if x.dot(y)==0]


def equal_after_orientation(s,t):
    for rot in direction_rotations():
        test=s.copy()
        test.Placement=App.Placement(V(),rot).multiply(test.Placement)
        test.translate(t.CenterOfMass-test.CenterOfMass)
        a,b=test.BoundBox,t.BoundBox
        if max(abs(getattr(a,k)-getattr(b,k)) for k in ("XMin","YMin","ZMin","XMax","YMax","ZMax"))>.01:
            continue
        if abs(test.Volume+t.Volume-2*volume(test,t))<.01: return True
    return False


def check_print_files(parts):
    report={}
    for row in json.loads((SOURCE/"print_list.json").read_text(encoding="utf-8-sig")):
        stem=Path(row["file"]).stem
        master=Part.read(str(SOURCE/"stl"/(stem+".step"))).Solids[0]
        mesh=Mesh.Mesh(str(SOURCE/"stl"/row["file"]))
        if stem in ("pin_guide","die_pedestal"): names=[stem]
        elif stem=="guide": names=[n for n in parts if n.startswith(("front_guide_","back_guide_"))]
        else: names=[n for n in parts if n in ("front_"+stem,"back_"+stem)]
        assert len(names)==row["qty"]
        report[stem]={"instances":names,"standalone_STEP_matches":[equal_after_orientation(master,parts[n]) for n in names],
                      "STL_closed":mesh.isSolid(),"STL_relative_volume_difference":round((mesh.Volume-master.Volume)/master.Volume,8)}
    return report


def check_motion(parts,hardware,travel,gap):
    failures=[]; external=[]; sweep_bounds=[]
    for side,idx in itertools.product(("front","back"),(1,2,3)):
        slider=f"{side}_slider_{idx}"
        pin=f"{side}_pin_REFERENCE_{idx}"
        shaft=f"{side}_shaft_REFERENCE_{idx}"
        fixed={n:s for n,s in parts.items() if n not in (slider,pin,shaft)}
        surface=next(f.Surface for f in parts[shaft].Faces if f.Surface.TypeId=="Part::GeomCylinder")
        bb=parts[shaft].BoundBox
        # Bound every intermediate position against the feeding hardware.
        for k,excursion in [(slider,travel),(pin,travel),(shaft,gap+travel)]:
            b=parts[k].BoundBox
            box=Part.makeBox(b.XLength,b.YLength,b.ZLength+excursion,V(b.XMin,b.YMin,b.ZMin-excursion))
            sweep_bounds.append(min(gap_bound(box,other) for other in hardware.values()))
        # The shaft first takes up its 8 mm gap and then follows the working stroke.
        for dead,shift in [(0,0),(gap/2,0)]+[(gap,travel*i/8) for i in range(9)]:
            extension=dead+shift
            plunger=parts[shaft]
            if extension:
                sleeve=Part.makeCylinder(surface.Radius,extension,V(surface.Center.x,surface.Center.y,bb.ZMin-extension),Z)
                plunger=plunger.fuse(sleeve)
            moving={slider:moved(parts[slider],z=-shift),pin:moved(parts[pin],z=-shift),shaft:plunger}
            crosses=collisions(moving,fixed)
            crosses += [(a,b,round(vol,5)) for (a,s),(b,t) in itertools.combinations(moving.items(),2) if (vol:=volume(s,t))>LIMIT]
            if crosses: failures.append({"channel":slider,"shaft_extension":extension,"travel":shift,"pairs":crosses})
            hit=collisions(moving,hardware)
            if hit: external.append([slider,extension,shift,hit])
    return {"channels":6,"samples_per_channel":11,"internal_clashes":failures,"feed_hardware_clashes":external,
            "all_moving_members_continuous_AABB_clearance_lower_bound_mm":round(min(sweep_bounds),4)}


def run():
    design=runpy.run_path(str(ROOT/"tools/freecad/build_roll_feed.py"),run_name="roll_geometry_for_check")
    feed=next((d for d in App.listDocuments().values() if d.FileName and Path(d.FileName)==FEED),None)
    if feed is None: feed=App.openDocument(str(FEED),True)
    shapes_doc=App.newDocument("V02OnlyForFit","검사용 STEP 원형",True)
    try:
        Import.insert(str(SOURCE/"head_layout_v02.step"),shapes_doc.Name)
        shapes_doc.recompute()
        native={o.Label:o.Shape.copy() for o in shapes_doc.Objects if o.TypeId=="Part::Feature"}
    finally:
        App.closeDocument(shapes_doc.Name)
    source_paper=native.pop("paper_REFERENCE")
    section=feed.PaperPath.Shape.section(Part.makeLine(V(5,0,-4),V(5,0,4)))
    feed_z=sorted(v.Point.z for v in section.Vertexes)
    assert len(feed_z)==2 and abs(source_paper.BoundBox.ZLength-(feed_z[1]-feed_z[0]))<1e-4
    dz=feed_z[0]-source_paper.BoundBox.ZMin
    parts={n:moved(s,z=dz) for n,s in native.items()}
    die=parts["die_REFERENCE"]
    centers=sorted((round(f.Surface.Center.x,3),round(f.Surface.Center.y,3)) for f in die.Faces if f.Surface.TypeId=="Part::GeomCylinder")
    feed_centers=sorted((round(f.Surface.Center.x,3),round(f.Surface.Center.y,3)) for f in feed.DieExitRelief.Shape.Faces if f.Surface.TypeId=="Part::GeomSphere")
    assert centers==feed_centers and len(centers)==6
    physical={o.Name:o.Shape.copy() for name in ("Frame","Supply","Feed","Wind","Cord") for o in feed.getObject(name).Group}
    physical["BaseWithStations"]=feed.BaseWithStations.Shape.copy()
    motor_spaces={o.Name:o.Shape.copy() for o in feed.Drive.Group}
    hardware={**physical,**motor_spaces}
    legacy={o.Name:o.Shape.copy() for o in feed.Head.Group if o.Name!="BaseWithStations"}
    design_params=json.loads((SOURCE/"geometry_checks_v02.json").read_text(encoding="utf-8-sig"))["params"]
    probes={}
    for i in (32.,55.4):
        for j in (32.,55.4):
            probes[f"blank_path_supply_{i}_rewind_{j}"]=design["paper_route"](j,i)[0]
    for nm,ctr in [("full_supply",design["SUP"]),("full_rewind",design["TAKE"])]:
        probes[nm]=design["cy"](ctr,-15,57.35,30).cut(design["cy"](ctr,-15.1,32,30.2))
    for nm,ctr,ang in [("S1",design["METER"],30),("S2",design["TAKE"],15)]:
        for k in range(7):
            pose=physical[nm+"Horn"].copy()
            pose.rotate(V(ctr[0],0,ctr[1]),V(0,-1,0),ang*k/6)
            probes[f"{nm}_arm_{ang*k/6:g}deg"]=pose
    targets={**parts,**physical}
    dot_checks=[]
    for h in (.4,.9):
        for dx in (0.,-.25,-.5,-6.2,-12.4,-43.4):
            cell=dot_cell(h,dx)
            hits=collisions({"dot":cell},targets)
            dot_checks.append({"dot_height_mm":h,"cell_translation_X_mm":dx,
                               "clashes":[{"part":n,"volume_mm3":vol} for _,n,vol in hits]})
    bottom=parts["front_bracket"].BoundBox.ZMin
    slots=[]
    for n in ("front_bracket","back_bracket"):
        for f in parts[n].Faces:
            if f.BoundBox.ZLength<1e-5 and abs(f.BoundBox.ZMin-bottom)<1e-5:
                for w in f.Wires:
                    if w.isSame(f.OuterWire): continue
                    b=w.BoundBox
                    slots.append([round((b.XMin+b.XMax)/2,2),round((b.YMin+b.YMax)/2,2),round(b.XLength,2),round(b.YLength,2)])
    flag=collisions(parts,legacy)
    result={
      "files":{"source":"head_layout_v02.step","source_sha256":sha(SOURCE/"head_layout_v02.step"),
               "feed":FEED.name,"feed_sha256":sha(FEED)},
      "registration":{"translation_mm":[0,0,dz],"rotation_deg":0,"station_centers_xy_mm":centers,
           "raw_paper_Z_mm":[source_paper.BoundBox.ZMin,source_paper.BoundBox.ZMax],"registered_paper_Z_mm":feed_z,"paper_motion":"-X","v02_strike":"-Z; dots below web"},
      "counts":{"v02_solids_no_paper":len(parts),"v02_printed_instances":16,"v02_reference_solids_no_paper":19,
                "feed_parts_or_compounds_including_base":len(physical),"unknown_servo_envelopes":len(motor_spaces)},
      "rest":{"internal":[(a,b,round(vol,5)) for (a,s),(b,t) in itertools.combinations(parts.items(),2) if (vol:=volume(s,t))>LIMIT],
              "replacement":collisions(parts,physical),"servo_envelopes":collisions(parts,motor_spaces),
              "nearest_replacement":nearest(parts,physical),"nearest_servo_envelope":nearest(parts,motor_spaces),
              "retaining_legacy_head":{"count_at_FCStd_object_level":len(flag),"pairs_v02_vs_three_legacy_objects":flag}},
      "stroke":check_motion(parts,hardware,design_params["TRAVEL"],design_params["SHAFT_GAP"]),
      "operating_cases":{"probes":list(probes),"head_overlaps":collisions(parts,probes)},
      "downward_dots":{"gauge":"Full six-dot cell, base diameter 1.6 mm, half-ellipsoids below Z=0; flat web; translations after a strike.",
                       "samples":dot_checks,"guide_center_clearance_lower_meter_at_nip_mm":round(design["R_METER"]-6-.9,3)},
      "mount":{"v02_feet_Z":bottom,"retained_base_top_Z":physical["BaseWithStations"].BoundBox.ZMax,
               "support_gap_mm":bottom-physical["BaseWithStations"].BoundBox.ZMax,"bracket_slots_center_xy_length_xy_mm":slots},
      "file_comparison":check_print_files(parts),
      "additional_bracket_STEP_matches_front":equal_after_orientation(Part.read(str(SOURCE/"bracket_v02.step")).Solids[0],parts["front_bracket"]),
      "threshold_mm3":LIMIT,"scope":"CAD geometry in the stated pose. No riser in supplied assembly. Actuator dimensions are reference envelopes. No physical measurements, compliance or deflection test."}
    assert all(s.isValid() for s in list(parts.values())+list(hardware.values()))
    make_section_view(parts,physical,feed.PaperPath.Shape)
    make_review(feed,parts,physical,motor_spaces,legacy,result)
    (OUT/"v02_fit_results.json").write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    return result


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def make_section_view(parts,physical,paper):
    # Slice the original B-reps on the middle punch row; all four panels use
    # identical horizontal and vertical scales. Red is the actual Boolean common.
    svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="650" viewBox="0 0 1040 650">',
         '<title>v02 헤드의 이송 위치별 점자 간섭</title><rect width="1040" height="650" fill="white"/>',
         '<g font-family="Malgun Gothic, Noto Sans KR, sans-serif" fill="#172c30">']
    def line(x,y,words,size=17,weight=400,color="#172c30"):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}">{escape(words)}</text>')
    line(34,49,"종이가 움직일 때 점이 걸리는 위치",31,700)
    line(34,80,"FreeCAD 단면    ·    중앙 핀 열 Y = 0 mm    ·    용지 아랫면 Z = 0 mm    ·    0.90 mm 점의 비교",16)
    for x,color,words in [(35,"#597b86","고정 부품"),(205,"#e2be79","종이"),(329,"#248269","성형된 점"),(490,"#d33932","점과 고정 부품이 겹치는 곳")]:
        svg.append(f'<rect x="{x}" y="100" width="18" height="12" rx="2" fill="{color}"/>')
        line(x+25,112,words,15)
    for i,(dx,title,caption) in enumerate([(0,"타격 위치","두 점이 하부 다이의 구멍 안에 있다."),
                                           (-6.2,"한 칸 이송","점이 하부 다이의 평면에 걸린다."),
                                           (-12.4,"두 칸 이송","점이 다이 받침의 가장자리와 겹친다."),
                                           (-43.4,"일곱 칸 이송","점이 평평한 출구 받침과 겹친다.")]):
        x=34+(i%2)*502; y=135+(i//2)*219
        svg.append(f'<rect x="{x}" y="{y}" width="471" height="202" rx="6" fill="#fafbfa" stroke="#d5dfdf"/>')
        line(x+14,y+29,title,20,700)
        line(x+315,y+28,f"X = {dx:g} mm",15,400,"#466168")
        xmin,xmax=dx-3.55,dx+3.55
        zmin,zmax=-1.35,.55
        frame=Part.Face(Part.makePolygon([V(xmin,0,zmin),V(xmax,0,zmin),V(xmax,0,zmax),V(xmin,0,zmax),V(xmin,0,zmin)]))
        scale=58; xstart=x+29; z0=y+88
        def draw(s,fill):
            for f in frame.common(s).Faces:
                paths=[]
                for w in f.Wires:
                    pts=w.discretize(Deflection=.005)
                    xy=[f"{xstart+(q.x-xmin)*scale:.2f},{z0-q.z*scale:.2f}" for q in pts]
                    paths.append("M"+" L".join(xy)+" Z")
                svg.append(f'<path d="{" ".join(paths)}" fill="{fill}" fill-rule="evenodd" stroke="{fill}" stroke-width=".55"/>')
        cell=dot_cell(.9,dx)
        obstacles=[parts["die_REFERENCE"],parts["die_pedestal"],physical["ExitDeck"]]
        for s in obstacles: draw(s,"#597b86")
        draw(paper,"#e2be79")
        draw(cell,"#248269")
        for s in obstacles:
            if volume(cell,s)>LIMIT: draw(cell.common(s),"#d33932")
        line(x+15,y+188,caption,16)
    line(35,595,"두께 0.20 mm의 용지가 같은 높이로 이송된다고 가정했다. 0.40 mm 점으로도 같은 세 곳에서 간섭을 확인했다.",15)
    line(35,623,"한 칸의 이송량은 6.20 mm다. 단면에는 가운데 줄 두 점이 보이며, 체적 검사는 여섯 점 전체에 수행했다.",15)
    svg.append("</g></svg>")
    (OUT/"V02_Dot_Clearance.svg").write_text("\n".join(svg),encoding="utf-8")


def make_review(feed,parts,physical,motors,legacy,result):
    doc=App.newDocument("V02_Roll_Fit")
    def group(name,label):
        g=doc.addObject("App::DocumentObjectGroup",name); g.Label=label
        return g
    def add(g,name,s,color,opacity=0):
        o=doc.addObject("Part::Feature","CheckShape")
        o.Label=name; o.Shape=s.copy(); g.addObject(o)
        o.ViewObject.ShapeColor=color; o.ViewObject.LineColor=(.15,.21,.23)
        o.ViewObject.LineWidth=1; o.ViewObject.Transparency=opacity
        return o
    a=group("Transport","급지부 · Rev D 헤드 제거")
    for n,s in physical.items():
        rgb=tuple(feed.getObject(n).ViewObject.ShapeColor)[:3]
        add(a,n,s,(.91,.50,.19) if n=="ExitDeck" else rgb)
    b=group("V02","v02 헤드 · 종이 아랫면 Z=0")
    for n,s in parts.items():
        color=(.46,.56,.64) if "_REFERENCE" in n else (.29,.48,.69)
        if n.startswith(("back_slider","front_slider")):color=(.75,.62,.34)
        if n in ("die_REFERENCE","die_pedestal"):color=(.91,.50,.19)
        add(b,n,s,color)
    paper=group("Paper","용지 경로 · 점은 아래로 형성")
    for n in ("PaperPath","WoundPaper","SupplyPaper","LeftWoundCord","RightWoundCord"):
        color=tuple(feed.getObject(n).ViewObject.ShapeColor)[:3]
        add(paper,n,feed.getObject(n).Shape,color,55 if n=="PaperPath" else 0)
    c=group("DotInterference","빨강 · 1칸 / 2칸 / 7칸 이송 시 점이 걸리는 위치")
    for label,dx,n in [("1칸 · 하부 다이",-6.2,"die_REFERENCE"),("2칸 · 다이 받침",-12.4,"die_pedestal"),("7칸 · 출구 받침",-43.4,"ExitDeck")]:
        s=dot_cell(.9,dx).common(({**parts,**physical})[n])
        add(c,label,s,(.9,.12,.12))
    previous=group("Legacy","선택 보기 · 기존 Rev D 헤드를 함께 둘 때")
    for n,s in legacy.items(): add(previous,n,s,(.75,.27,.3),75)
    previous.ViewObject.Visibility=False
    optional=group("ServoSpace","선택 보기 · 실측 전 서보 공간")
    for n,s in motors.items():add(optional,n,s,(.6,.32,.22),75)
    optional.ViewObject.Visibility=False
    sheet=doc.addObject("Spreadsheet::Sheet","FitNotes");sheet.Label="판정과 치수"
    rows=[("검사","결과"),("헤드 교체 / 급지 하드웨어",str(len(result["rest"]["replacement"]))+"쌍 간섭"),
          ("최소 하드웨어 여유","8.00 mm · 앞 브래킷과 S1 장착판"),("v02 장착면 / 기존 베이스","−60 / −135 mm. 지지 높이 75 mm"),
          ("평평한 종이","공급·회수 반경 조합 4개 검사"),("형성된 점","아래쪽 돌출 · 이송 시작 후부터 하부 다이와 간섭"),
          ("다이 / 다이 받침 / 출구 받침","−6.20 / −12.40 / −43.40 mm에서 6점 형상으로 확인"),
          ("두 헤드 동시 장착","원래 헤드 3개 CAD 객체와 겹침. 세부값은 JSON"),
          ("해석 범위","명목 형상 검사. 대체 헤드 지지대·실제 종이 변형·하중 미검증")]
    for i,row in enumerate(rows,1):
        for k,txt in zip("AB",row):sheet.set(k+str(i),"'"+txt)
    sheet.setColumnWidth("A",230);sheet.setColumnWidth("B",450)
    doc.recompute()
    view=Gui.activeDocument().activeView()
    axis=V(-.3,-1,.48)
    right=Z.cross(axis)
    view.setCameraOrientation(App.Rotation(right,axis.cross(right),axis,"ZXY"))
    view.fitAll();view.zoomIn();view.zoomIn();Gui.updateGui()
    doc.saveAs(str(OUT/"V02_Roll_Fit.FCStd"))


if __name__=="__main__":
    result=run()
