"""Build the 30 mm roll transport in Rev D coordinates, inside FreeCAD.

Run in FreeCAD's Python console with runpy.run_path(path, run_name="__main__").
The existing head is read as geometry. Only the new assembly is saved.
"""
import json
import math
import sys
from pathlib import Path

import FreeCAD as App
import Part
import MeshPart

ROOT = Path(r"C:\CES2026")
OUT = ROOT / "output" / "roll_feed"
STL = OUT / "STL"
STL.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT / "tools" / "freecad"))
from fastener_shapes import bolt, nut, washer, hex_prism

V = App.Vector
Y = V(0, 1, 0)
Z = V(0, 0, 1)
TAU = 2 * math.pi
W, T, CELL, DOT = 30.0, 0.20, 6.20, 0.90
CORD, TRACK, CORE, TURNS = 1.75, 8.5, 32.0, 12
PITCH = T + CORD
R_METER = CELL * 12 / TAU
SUP, ENTRY = (195.0, -64.0), (104.0, -8.0)
METER, TAKE = (-80.0, -R_METER), (-195.0, -64.0)
BOBBIN, EYE = (-131.0, 76.0), (-128.0, 15.0)
SAMPLE = 4
R_TAKE = CORE + SAMPLE * PITCH
HEAD = ROOT / "output/freecad/head_revD/head_fastened_revD.FCStd"
BLUE, ICE, GREEN = (.13,.42,.49), (.38,.68,.70), (.23,.59,.43)
GOLD, RED, GREY = (.90,.56,.16), (.70,.29,.20), (.49,.55,.59)
PAPER, CORD_COLOR, LIGHT = (.96,.87,.64), (.83,.31,.13), (.62,.69,.72)


def box(x, y, z, dx, dy, dz):
    return Part.makeBox(dx, dy, dz, V(x, y, z))


def cy(pos, y, r, length):
    return Part.makeCylinder(r, length, V(pos[0], y, pos[1]), Y)


def face(points):
    return Part.Face(Part.makePolygon(points + [points[0]]))


def xz_prism(points, y, thickness):
    return face([V(x,y,z) for x,z in points]).extrude(Y * thickness)


def joined(items):
    return items[0].multiFuse(items[1:]).removeSplitter() if len(items)>1 else items[0]


def move(shape, vec):
    result = shape.copy()
    result.translate(vec)
    return result


def around_y(shape, center, y):
    shape = shape.copy()
    shape.rotate(V(), V(1,0,0), -90)
    shape.translate(V(center[0],y,center[1]))
    return shape


def line_cyl(a,b,r):
    d=b-a
    return Part.makeCylinder(r,d.Length,a,d/d.Length)


def link(p,q,rad,y,width):
    dx,dz=q[0]-p[0],q[1]-p[1]
    length=math.hypot(dx,dz)
    nx,nz=-dz*rad/length,dx*rad/length
    rib=xz_prism([(p[0]+nx,p[1]+nz),(q[0]+nx,q[1]+nz),
                  (q[0]-nx,q[1]-nz),(p[0]-nx,p[1]-nz)],y,width)
    return joined([rib,cy(p,y,rad,width),cy(q,y,rad,width)])


def put(name,label,shape,group,color,role="Design",alpha=0):
    if shape.isNull() or not shape.isValid() or not shape.Solids:
        raise ValueError("Invalid solid: "+name)
    obj=doc.addObject("Part::Feature",name)
    obj.Label=label
    obj.Shape=shape
    obj.addProperty("App::PropertyString","Role","Design basis").Role=role
    obj.addProperty("App::PropertyColor","DisplayColor","Design basis").DisplayColor=color
    if obj.ViewObject:
        obj.ViewObject.ShapeColor=color
        obj.ViewObject.LineColor=(.18,.23,.25)
        obj.ViewObject.LineWidth=1
        obj.ViewObject.Transparency=alpha
    groups[group].addObject(obj)
    return obj


def mesh_file(shape,name):
    mesh=MeshPart.meshFromShape(Shape=shape,LinearDeflection=.075,AngularDeflection=.14,Relative=False)
    assert mesh.isSolid(), name
    mesh.write(str(STL/(name+".stl")))
    return mesh.CountFacets


def spool_geometry(core,flange,gap,wall,hex_drive):
    # Both pieces print on their outside flange. Side-entry nut slots leave a
    # solid roof against which each M3 nut pulls when the lid is tightened.
    end=wall+gap
    body=joined([Part.makeCylinder(flange,wall),Part.makeCylinder(core,end)])
    lid=Part.makeCylinder(flange,wall)
    bore=hex_prism(10.4,end+3,-1) if hex_drive else Part.makeCylinder(3.25,end+3,V(0,0,-1))
    body=body.cut(bore)
    lid=lid.cut(bore)
    for k in range(6):
        ang=TAU*k/6
        for distance,radius in [((core+flange)/2,(flange-core)*.37),(core*.48,core*.18)]:
            cen=V(distance*math.cos(ang),distance*math.sin(ang),-1)
            hole=Part.makeCylinder(radius,end+3,cen)
            body=body.cut(hole)
            lid=lid.cut(hole)
    bolt_r=core-7.5
    for k in range(3):
        angle=30+120*k
        axial=Part.makeCylinder(1.7,11,V(bolt_r,0,end-8))
        sliding=box(bolt_r-3.2,-2.95,end-4.8,core-bolt_r+4.5,5.9,2.7)
        cap_hole=Part.makeCylinder(1.7,wall+2,V(bolt_r,0,-1))
        for tool in (axial,sliding,cap_hole):
            tool.rotate(V(),Z,angle)
        body=body.cut(axial).cut(sliding)
        lid=lid.cut(cap_hole)
    return body.removeSplitter(),lid.removeSplitter()


def install_spool(prefix,center,cy_mid,group,parts,core,gap,wall,color):
    start=cy_mid-gap/2-wall
    body=put(prefix+"Core",prefix+" · 고정 플랜지와 코어",around_y(parts[0],center,start),group,color)
    lid=put(prefix+"Lid",prefix+" · 탈착 플랜지",around_y(parts[1],center,cy_mid+gap/2),group,color)
    hardware=[]
    for k in range(3):
        a=math.radians(30+120*k)
        x=center[0]+(core-7.5)*math.cos(a)
        z=center[1]-(core-7.5)*math.sin(a)
        y=cy_mid+gap/2
        hardware.append(bolt(8,V(x,y+wall,z),-Y))
        n=hex_prism(5.5,2.4).cut(Part.makeCylinder(1.5,3,V(0,0,-.2)))
        n.rotate(V(),Z,30+120*k)
        hardware.append(around_y(n,(x,z),y-4.6))
    put(prefix+"Fixings",prefix+" · M3×8 / 너트 각 3",Part.makeCompound(hardware),group,GREY,"Nominal hardware")
    return body,lid


def radial(center,r,a):
    return (center[0]+r*math.cos(a),center[1]+r*math.sin(a))


def tangency(c1,r1,c2,r2):
    dx,dz=c2[0]-c1[0],c2[1]-c1[1]
    length=math.hypot(dx,dz)
    q=(r1-r2)/length
    w=math.sqrt(1-q*q)
    normals=[((q*dx-s*w*dz)/length,(q*dz+s*w*dx)/length) for s in (-1,1)]
    nx,nz=max(normals,key=lambda p:p[1])
    return math.atan2(nz,nx)


def spline(points):
    curve=Part.BSplineCurve()
    curve.interpolate(Points=points,Parameters=list(range(len(points))))
    return curve.toShape()


def spiral_edge(radius,theta,turns,y):
    count=math.ceil(turns*40)
    points=[]
    for k in range(count+1):
        f=turns*k/count
        x,z=radial(TAKE,radius-PITCH*f,theta+TAU*f)
        points.append(V(x,y,z))
    return spline(points)


def spiral_paper(theta):
    inner=spiral_edge(R_TAKE,theta,SAMPLE,-W/2)
    outer=spiral_edge(R_TAKE+T,theta,SAMPLE,-W/2)
    a,b=inner.Vertexes[0].Point,inner.Vertexes[-1].Point
    c,d=outer.Vertexes[0].Point,outer.Vertexes[-1].Point
    wire=Part.Wire([inner,Part.makeLine(b,d),outer.reversed(),Part.makeLine(c,a)])
    return Part.Face(wire).extrude(Y*W)


def spiral_cord(theta,track,start_radius,turns):
    # Ruled panels share interpolating parameters. A 16-sided nominal round
    # cross-section avoids a long helical sweep on the GUI thread.
    curves=[]
    for k in range(16):
        beta=TAU*k/16
        r=start_radius+T+CORD/2*(1+math.cos(beta))
        curves.append(spiral_edge(r,theta,turns,track+CORD/2*math.sin(beta)))
    sides=[Part.makeRuledSurface(e,curves[(i+1)%len(curves)]) for i,e in enumerate(curves)]
    for side in (0,-1):
        sides.append(face([e.Vertexes[side].Point for e in curves]))
    shape=Part.makeSolid(Part.makeShell(sides))
    if shape.Volume<0: shape.reverse()
    return shape


def paper_route(take_r, supply_r):
    left=tangency(METER,R_METER,TAKE,take_r)
    right=tangency(SUP,supply_r,ENTRY,8)
    upwards=math.pi/2
    def outline(offset):
        def pt(c,r,a):
            x,z=radial(c,r+offset,a)
            return V(x,-W/2,z)
        def arc(c,r,a,b):
            return Part.Arc(pt(c,r,a),pt(c,r,(a+b)/2),pt(c,r,b)).toShape()
        return [Part.makeLine(pt(SUP,supply_r,right),pt(ENTRY,8,right)),
                arc(ENTRY,8,right,upwards),
                Part.makeLine(pt(ENTRY,8,upwards),pt(METER,R_METER,upwards)),
                arc(METER,R_METER,upwards,left),
                Part.makeLine(pt(METER,R_METER,left),pt(TAKE,take_r,left))]
    lower,upper=outline(0),outline(T)
    first=Part.makeLine(upper[0].Vertexes[0].Point,lower[0].Vertexes[0].Point)
    last=Part.makeLine(lower[-1].Vertexes[-1].Point,upper[-1].Vertexes[-1].Point)
    wire=Part.Wire(lower+[last]+[e.reversed() for e in reversed(upper)]+[first])
    return Part.Face(wire).extrude(Y*W),left


def ratchet(center,y,count,inner,outer,width):
    points=[]
    for k in range(count):
        a,b=TAU*k/count,TAU*(k+1)/count
        points.extend([radial(center,outer,a),radial(center,(outer+inner)/2,(a+b)/2),
                       radial(center,inner,b)])
    return xz_prism(points,y,width)


def pawl(center,y,ang,inner,outer):
    # The long leaf is tangent to the wheel. Its narrow end bears on the
    # radial tooth face. The other end is clamped to a carrier or the frame.
    profile=[(inner+.5,-.35),(inner+1.25,-1.25),(outer+1.1,-3.4),
             (outer+2,-11.0),(outer+3.5,-11.0),(outer+2.55,-2.9),(outer+.5,-.35)]
    pts=[(center[0]+u*math.cos(ang)-v*math.sin(ang),
          center[1]+u*math.sin(ang)+v*math.cos(ang)) for u,v in profile]
    return xz_prism(pts,y,2.6)


def detent(center):
    pts=[]
    for k in range(12):
        a=TAU*k/12
        for d,r in [(-.12,14.5),(0,13.1),(.12,14.5),(.26,14.5)]:
            pts.append(radial(center,r,a+d))
    return xz_prism(pts,30,3).cut(cy(center,29,4.05,6))


def locking_collar(name,ctr,y,group):
    mid=y+4
    x,z=ctr
    shape=cy(ctr,y,11,8).cut(cy(ctr,y-.1,4.08,8.2))
    shape=shape.cut(box(x-12,mid-2.97,z+6.8,15.25,5.94,2.7))
    shape=shape.cut(Part.makeCylinder(1.7,10,V(x,mid,z+3.8)))
    put(name,name+" · 축방향 예압 조절",shape,group,GREY)
    screw=bolt(8,V(x,mid,z+12),-Z)
    insert=nut(V(x,mid,z+7),Z)
    put(name+"Lock",name+" · M3 잠금 나사와 너트",Part.makeCompound([screw,insert]),group,GREY,"Nominal hardware")


def assembly():
    global doc,groups
    src=next((d for d in App.listDocuments().values() if d.FileName and Path(d.FileName)==HEAD),None)
    opened=src is None
    if opened: src=App.openDocument(str(HEAD),True)
    doc=App.newDocument("BrailleRollFeed")
    doc.Label="점자 롤 급지 · 30 mm"
    groups={}
    for key,title in [("Head","01  타격 헤드와 받침"),("Frame","02  축을 지지하는 프레임"),
            ("Supply","03  무동력 공급"),("Feed","04  S1 정량 이송"),("Wind","05  S2 회수"),
            ("Cord","06  간격재 공급"),("Media","07  용지와 간격재 경로"),("Drive","08  서보 설치 공간")]:
        g=doc.addObject("App::DocumentObjectGroup",key)
        g.Label=title
        groups[key]=g
    original=[o for o in src.Objects if hasattr(o,"Shape") and o.Shape.Solids and getattr(o,"Kind","")!="keepout_not_a_part"]
    bed=src.getObject("G02_BedAndPrintedSlideRails")
    die=src.getObject("D01_MovingDieCarrier")
    base=src.getObject("B00_ProposedBase380x220x6")
    head_others=[o for o in original if o not in (bed,die,base)]
    head_internals=[(o.Name,o.Shape.copy()) for o in head_others]
    original_die_shape=die.Shape.copy()
    head_detail=put("RevDMechanism","Rev D · 구동 기구 및 기존 체결품",
        Part.makeCompound([o.Shape for o in head_others]),"Head",LIGHT,"Copied reference")
    bed_obj=put("RevDBed","Rev D · 타격 받침과 가이드",bed.Shape.copy(),"Head",BLUE,"Copied reference")
    drill=[(x,y) for x in (-134,-68,104,174) for y in (-35,35)]
    base_shape=base.Shape.copy()
    for x,y in drill: base_shape=base_shape.cut(Part.makeCylinder(1.8,8,V(x,y,-142)))
    base_obj=put("BaseWithStations","합판 · 급지부 고정 구멍 8개",base_shape,"Head",(.76,.66,.48))
    revised=die.Shape.cut(box(-20.1,-6,.18,16.85,12,1.52)).removeSplitter()
    die_obj=put("DieExitRelief","타격 다이 · 배출 쪽 점자 통과 홈",revised,"Head",GOLD)
    if opened: App.closeDocument(src.Name)
    App.setActiveDocument(doc.Name)

    main=spool_geometry(CORE,62,31.4,3.0,True)
    small=spool_geometry(28,40,8.0,2.5,False)
    facets={name:mesh_file(shape,name) for shape,name in
            [(main[0],"R01_main_core_x2"),(main[1],"R02_main_flange_x2"),
             (small[0],"R03_cord_core_x2"),(small[1],"R04_cord_flange_x2")]}
    supply=install_spool("Supply",SUP,0,"Supply",main,CORE,31.4,3,ICE)
    take=install_spool("Takeup",TAKE,0,"Wind",main,CORE,31.4,3,GREEN)
    for name,y in [("CordL",-TRACK),("CordR",TRACK)]:
        install_spool(name,BOBBIN,y,"Cord",small,28,8,2.5,GOLD)
    for name,center,group in [("Supply",SUP,"Supply"),("Takeup",TAKE,"Wind")]:
        axle=joined([cy(center,-50,4,83),around_y(hex_prism(10,37.4),center,-18.7)])
        put(name+"Axle",name+" · 육각 구동축 / Ø8 저널",axle,group,GREY)
        spacing=[cy(center,y,6,4.9).cut(cy(center,y-.1,4.12,5.1)) for y in (-23.8,18.9)]
        put(name+"Spacers",name+" · 축방향 위치 슬리브",Part.makeCompound(spacing),group,GREY)
    put("CordAxle","간격재 보빈 공통 고정축 Ø6",cy(BOBBIN,-29,3,58),"Cord",GREY)
    spacers=[cy(BOBBIN,y,5,h).cut(cy(BOBBIN,y-.1,3.2,h+.2)) for y,h in [(-24,8.8),(-1.9,3.8),(15.2,8.8)]]
    put("CordSpacers","보빈 위치 고정 슬리브",Part.makeCompound(spacers),"Cord",GREY)

    frames=[]
    for side in (-1,1):
        y=-28 if side<0 else 24
        for station,posts,a,b in [("Out",(-134,-68),TAKE,METER),("In",(104,174),ENTRY,SUP)]:
            foot1,foot2=(posts[0],-131),(posts[1],-131)
            pieces=[link(foot1,a,8,y,4),link(foot2,b,8,y,4),link(a,b,6,y,4),
                    link(foot1,foot2,4,y,4)]
            bores=[(a,4.25),(b,4.25)]
            if station=="Out":
                eye_mount=(EYE[0],EYE[1]+5)
                pieces.extend([link(a,BOBBIN,5,y,4),link(BOBBIN,b,5,y,4),
                               link(b,eye_mount,4,y,4),link(b,(b[0],T+6),7,y,4)])
                bores.extend([(BOBBIN,3.25),(eye_mount,2.2)])
                # A vertical slot permits adjustment of the idler nip.
                pieces.append(link((b[0],T+4),(b[0],T+8),6,y,4))
                pieces.append(link((b[0],T+6),(b[0]+10,T+9.8),4,y,4))
                if side<0:
                    for ctr in (a,b):
                        for dx in (-20,20):
                            pieces.append(link(ctr,(ctr[0]+dx,ctr[1]-19),3.5,y,4))
                else:
                    pieces.append(link(b,(b[0]+17.5,b[1]-12),3,y,4))
            for px in posts:
                fy=-41 if side<0 else 24
                foot=box(px-8,fy,-135,16,17,4.5)
                foot=foot.cut(Part.makeCylinder(1.8,6,V(px,35*side,-136)))
                pieces.append(foot)
            cheek=joined(pieces)
            cheek=cheek.cut(box(-280,-50,-150,560,100,15))
            for pos,r in bores: cheek=cheek.cut(cy(pos,y-.2,r,4.4))
            if station=="Out":
                cheek=cheek.cut(link((b[0],T+5.3),(b[0],T+7.2),2.1,y-.2,4.4))
                cheek=cheek.cut(cy((b[0]+10,T+9.8),y-.1,1.7,4.2))
            frames.append(put(station+("L" if side<0 else "R")+"Cheek",station+" · 축 지지 측판 "+str(side),
                              cheek.removeSplitter(),"Frame",BLUE))
    fixes=[]
    for x,y in drill:
        fixes.extend([washer(V(x,y,-130.5),Z),bolt(20,V(x,y,-130),-Z),
                      washer(V(x,y,-141.5),Z),nut(V(x,y,-143.9),Z)])
    put("FrameFixings","베이스 체결 · M3×20 8세트",Part.makeCompound(fixes),"Frame",GREY,"Nominal hardware")

    def shelf(name,x0,x1,anchor,tip):
        rear=1 if anchor>tip else -1
        deck=box(x0,-17.5,-2.5,x1-x0,35,2.5)
        lip_start=max(x0,43) if rear==1 else x0
        lips=[box(lip_start,y,0,x1-lip_start,1.3,1.15) for y in (-16.8,15.5)]
        # Two suspension arms reach the station cheek plates at their shafts.
        station_x=ENTRY[0] if rear==1 else METER[0]
        for sign in (-1,1):
            r_y=-24 if sign<0 else 16.5
            lips.append(box(min(anchor,station_x),r_y,-3.8,abs(anchor-station_x)+1,7.5,2.8))
            # Portal feet tie the hold-down and paper bed together.
            lips.append(box(anchor-2,(-18.2 if sign<0 else 15.6),-2.5,4,2.6,10.5))
        lips.append(box(anchor-2,-18.2,5.8,4,36.4,2.2))
        deck=put(name+"Deck",name+" · 받침 / 측면 기준턱 / 고정 브리지",joined([deck]+lips),"Frame",ICE)
        shoes=[]
        for s in (-1,1):
            a=anchor; t=tip
            coords=[(a,5.8),(a-rear*2,5.8),(t+rear*4,1.15),(t,.95),
                    (t-rear*.6,.5),(t,.2),(t+rear*2,.2),(a-rear*1.8,5.05),(a,5.05)]
            shoes.append(xz_prism(coords,s*9.5-1.6,3.2))
        put(name+"Shoes",name+" · 양 여백 탄성 누름발",Part.makeCompound(shoes),"Feed",GREEN)
        return deck
    shelf("Entry",25.15,96,91,29)
    shelf("Exit",-66,-25.15,-47,-29)
    entry_roll=joined([cy(ENTRY,-29,4,58),cy(ENTRY,-15.4,8,30.8)])
    put("EntryRoll","공급 전환 롤러 · 종이 뒷면 접촉",entry_roll,"Supply",GREY)
    brake=cy(SUP,-32.5,11,4.5).cut(cy(SUP,-33,4.15,6))
    put("BrakePad","공급축 조정식 마찰 패드",brake,"Supply",RED)
    locking_collar("BrakeCollar",SUP,-40.5,"Supply")

    rolls=[cy(METER,-50,4,86),cy(METER,-15,6,30)]
    for y in (-14,8.5): rolls.append(cy(METER,y,R_METER,5.5))
    meter_obj=put("MeterRoll","S1 · 12등분 정량 롤러 / 두 여백 접촉",joined(rolls),"Feed",GREEN)
    pin=(METER[0],T+6)
    upper=[cy(pin,-31,2,62),cy(pin,-15,3.4,30)]
    for y in (-14,8.5): upper.append(cy(pin,y,6,5.5))
    pinch=put("PinchRoll","대향 롤러 · 중앙 회피 / 여백 두 곳 압착",joined(upper),"Feed",GOLD)
    cap_hardware=[]
    for sign in (-1,1):
        y=-31 if sign<0 else 28
        x,z=pin
        profile=[(-1.7,2.9),(0,2),(1,2),(6,3.25),(8,1.2),(12.8,1.2),
                 (12.8,6.4),(8,6.4),(6,4.55),(-1.7,3.9)]
        sh=xz_prism([(x+dx,z+dz) for dx,dz in profile],y,3)
        sh=sh.cut(cy((x+10,z+3.8),y-.1,1.7,3.2))
        put("NipCap"+("L" if sign<0 else "R"),"압착축 탄성 누름 탭 "+str(sign),sh,"Feed",BLUE)
        axis=Y*(-sign)
        cap_hardware.extend([washer(V(x+10,sign*31,z+3.8),-axis),
                             bolt(12,V(x+10,sign*31.5,z+3.8),axis),
                             nut(V(x+10,sign*24,z+3.8),axis)])
    put("NipFixings","압착축 조정 탭 · M3×12 두 세트",Part.makeCompound(cap_hardware),"Feed",GREY,"Nominal hardware")
    drive_parts=[]
    for code,ctr,n,ri,ro,group in [("S1",METER,12,12.5,16,"Feed"),("S2",TAKE,24,12.5,15.5,"Wind")]:
        ring=ratchet(ctr,-45,n,ri,ro,3.2).cut(cy(ctr,-45.2,4.07,3.7))
        drive_parts.append(put(code+"Ratchet",code+" · "+str(n)+"치 래칫",ring,group,GOLD))
        root=(ctr[0]+ro+2.5,ctr[1]-10)
        hold=(ctr[0]-ro-2.5,ctr[1]+10)
        carrier=link(ctr,root,3,-55,3.0)
        carrier=joined([carrier,cy(root,-55,2,12.8),pawl(ctr,-44.8,0,ri,ro)])
        put(code+"Horn",code+" · 왕복 구동 암과 탄성 전진 발톱",carrier,group,ICE)
        stay=link((ctr[0]-20,ctr[1]-19),hold,2.6,-41.7,3)
        stay=joined([stay,cy(hold,-44.8,1.8,5.6),
                     box(ctr[0]-22.4,-41.7,ctr[1]-21.3,4.8,13.7,4.6),pawl(ctr,-44.8,math.pi,ri,ro)])
        put(code+"CatchBracket",code+" · 고정 역지 발톱",stay,group,BLUE)
        # Servo envelope starts outside its output face. Bare adaptor plate is
        # slotted to the station; final horn/spline and case holes need the model.
        plate=box(ctr[0]-24,-62,ctr[1]-21,48,3,42)
        plate=plate.cut(cy(ctr,-63,8,5))
        for dx in (-20,20):
            plate=plate.cut(link((ctr[0]+dx,ctr[1]-12),(ctr[0]+dx,ctr[1]+12),1.7,-63,5))
        for dx in (-20,20):
            plate=joined([plate,box(ctr[0]+dx-2,-59,ctr[1]-20.5,4,17.3 if dx<0 else 31,3)])
        put(code+"Plate",code+" · 서보 교체식 장착판",plate,group,BLUE)
        put(code+"Input",code+" · 혼 연결용 블랭크",cy(ctr,-59,4,4),group,ICE)
        put(code+"ServoSpace",code+" · 서보 예약 공간 / 실측 전",
            box(ctr[0]-20,-98,ctr[1]-16,40,36,32),"Drive",(.73,.39,.23),"Unmeasured servo envelope",72)
    # S1 wheel and metering spindle have a transverse drive pin through both.
    # S2's wheel is free on its journal; contact pads transmit limited torque.
    def transverse(ctr,y):
        return Part.makeCylinder(1,14,V(ctr[0]-7,y,ctr[1]),V(1,0,0))
    for obj in (meter_obj,drive_parts[0]):
        obj.Shape=obj.Shape.cut(transverse(METER,-43.4))
    put("MeterCrossPin","S1 · 래칫과 축의 Ø2 구동 핀",transverse(METER,-43.4),"Feed",GREY)
    for y in (-46.8,-41.8):
        pad=cy(TAKE,y,11,1.8).cut(cy(TAKE,y-.1,4.15,2.0))
        put("SlipFace"+("A" if y<-45 else "B"),"S2 · 마찰면 "+str(y),pad,"Wind",RED)
    locking_collar("SlipCollar",TAKE,-40,"Wind")
    back=cy(TAKE,-49,10,2.2).cut(cy(TAKE,-49.1,4,2.4))
    backpin=transverse(TAKE,-47.9)
    put("SlipBackplate","S2 · 고정 마찰판",back.cut(backpin),"Wind",GREY)
    axle2=doc.getObject("TakeupAxle")
    axle2.Shape=axle2.Shape.cut(backpin)
    put("SlipPin","S2 · 고정판 구동핀",backpin,"Wind",GREY)
    put("IndexLock","S1 · 전진 밀림 방지 12홈 디텐트",detent(METER),"Feed",GOLD)
    nose=[(METER[0]+13.13,METER[1]),(METER[0]+14.6,METER[1]-1.5),
          (METER[0]+16.0,METER[1]-1.5),(METER[0]+17,METER[1]-12),
          (METER[0]+18.3,METER[1]-12),(METER[0]+17.2,METER[1]+1),(METER[0]+14.8,METER[1]+1.5)]
    tongue=xz_prism(nose,30.25,2.5)
    support=box(METER[0]+16,28,METER[1]-13.5,3.2,5,2.6)
    put("IndexSpring","S1 · 정지 홈 탄성 걸쇠",joined([tongue,support]),"Feed",RED)
    # Key the rear detent to the spindle with a separate cross pin.
    dpin=transverse(METER,31.5)
    for obj in (doc.getObject("IndexLock"),meter_obj): obj.Shape=obj.Shape.cut(dpin)
    put("DetentCrossPin","S1 · 디텐트 연결핀",dpin,"Feed",GREY)

    blank=cy(SUP,-15,34.8,30).cut(cy(SUP,-15.2,CORE,30.4))
    put("SupplyPaper","공급 용지 · 예시 적재",blank,"Media",PAPER,"Media")
    strip,theta=paper_route(R_TAKE,34.8)
    strip_obj=put("PaperPath","30 mm 종이 · 타격면과 정확한 접선 경로",strip,"Media",PAPER,"Media")
    turns=put("WoundPaper","회수지 · 연속 나선 4회전 표시",spiral_paper(theta),"Media",PAPER,"Media")
    cords=[]
    eye_mount=(EYE[0],EYE[1]+5)
    guide=cy(eye_mount,-28,2,56)
    for name,y in [("Left",-TRACK),("Right",TRACK)]:
        spool_pack=cy(BOBBIN,y-3.5,34,7).cut(cy(BOBBIN,y-3.6,28,7.2))
        put(name+"CordStock",name+" · 간격재 공급량 예시",spool_pack,"Media",CORD_COLOR,"Media")
        # The spacers land above the paper, slightly later around the drum.
        a1=tangency(BOBBIN,34,EYE,0)
        radius=R_TAKE
        for _ in range(4):
            a2=tangency(EYE,0,TAKE,radius+T+CORD/2)
            delta=(a2-theta)%TAU/TAU
            radius=R_TAKE-PITCH*delta
        cords.append(put(name+"WoundCord",name+" · 여백 간격재 나선",spiral_cord(a2,y,radius,SAMPLE-delta),"Media",CORD_COLOR,"Media"))
        def vec(c,r,a):
            x,z=radial(c,r,a)
            return V(x,y,z)
        eye=V(EYE[0],y,EYE[1])
        start=vec(BOBBIN,34,a1); tip=vec(TAKE,radius+T+CORD/2,a2)
        axis=(eye-start).normalize()+(tip-eye).normalize()
        hoop=Part.makeTorus(2.8,1.0,eye,axis)
        ear=line_cyl(eye+V(0,2.8,0),eye+V(0,2.8,5),1)
        guide=joined([guide,hoop,ear])
        thread=[line_cyl(start,eye,CORD/2),line_cyl(eye,tip,CORD/2)]
        put(name+"IncomingCord",name+" · 간격재 인입 경로",Part.makeCompound(thread),"Media",CORD_COLOR,"Media")
    put("CordFairlead","간격재 두 줄 독립 안내 홈",guide.removeSplitter(),"Cord",GREY)
    dots=[]
    for k in range(1,7):
        for dx in (-1.2,1.2):
            for y in (-2.4,0,2.4):
                dots.append(Part.makeSphere(.8,V(-k*CELL+dx,y,T),Z,0,90))
    put("RaisedDots","점자 표시 표본 · 6칸",Part.makeCompound(dots),"Media",GOLD,"Media")
    doc.recompute()
    return locals()


def overlap(a,b):
    u,v=a.BoundBox,b.BoundBox
    for axis in ("X","Y","Z"):
        if min(getattr(u,axis+"Max"),getattr(v,axis+"Max"))-max(getattr(u,axis+"Min"),getattr(v,axis+"Min"))<.0001:
            return 0.
    return abs(a.common(b).Volume)


def audit(p):
    mechanisms=[o for g in ("Frame","Supply","Feed","Wind","Cord") for o in groups[g].Group]
    solids=[(o.Name,o.Shape) for o in mechanisms]
    imported=p.get("head_internals")
    if imported is None:
        imported=[(o.Name,o.Shape) for o in p["head_others"]]
    head=imported+[(o.Name,o.Shape) for o in (p["base_obj"],p["bed_obj"],p["die_obj"])]
    overlaps=[]
    for i,(name,a) in enumerate(solids):
        for other,b in solids[i+1:]+head:
            volume=overlap(a,b)
            if volume>.01: overlaps.append([name,other,round(volume,4)])
    paper_clashes=[]
    for rs,rt in [(32,32),(32,CORE+TURNS*PITCH),(CORE+TURNS*PITCH,32),(CORE+TURNS*PITCH,CORE+TURNS*PITCH)]:
        route,_=paper_route(rt,rs)
        for name,b in solids+head:
            volume=overlap(route,b)
            if volume>.001: paper_clashes.append([rs,rt,name,round(volume,5)])
    pack_clashes=[]
    for sid,ctr in [("Supply",SUP),("Takeup",TAKE)]:
        pack=cy(ctr,-W/2,CORE+PITCH*TURNS+CORD+T,W).cut(cy(ctr,-W/2-.1,CORE,W+.2))
        for name,b in solids+head:
            vol=overlap(pack,b)
            if vol>.01: pack_clashes.append([sid,name,round(vol,4)])
    horn_clashes=[]
    for code,ctr,step in [("S1",METER,30),("S2",TAKE,15)]:
        horn=doc.getObject(code+"Horn")
        for k in range(7):
            moving_horn=horn.Shape.copy()
            moving_horn.rotate(V(ctr[0],0,ctr[1]),-Y,k*step/6)
            for name,b in solids:
                if name in (horn.Name,code+"Ratchet"): continue
                vol=overlap(moving_horn,b)
                if vol>.01: horn_clashes.append([code,k*step/6,name,round(vol,4)])
    # Maximum embossed dot height and +/-0.5 tracking. The exit coupon includes
    # +/-0.2 indexing error at the nearest previously embossed column.
    previous=box(-23,-3.7,T,19,7.4,DOT)
    moving=box(-25,-3.7,T,50,7.4,DOT)
    lift=2*(math.sqrt(15**2-.6**2)-math.sqrt(15**2-5**2))
    toggle_dip=2*(15-math.sqrt(15**2-.6**2))
    revised=p["die_obj"].Shape
    orig=p.get("original_die_shape")
    if orig is None: orig=p["die"].Shape
    closed=revised.distToShape(previous)[0]
    open_gap=move(revised,V(0,0,lift)).distToShape(moving)[0]
    dip_gap=move(revised,V(0,0,-toggle_dip)).distToShape(previous)[0]
    # Intersections with the actual B-rep at twelve sections across four turns.
    sampled=[]
    for j in range(12):
        a=p["theta"]+TAU*(j+.37)/12
        end=radial(TAKE,60,a)
        ray=Part.makeLine(V(TAKE[0],0,TAKE[1]),V(end[0],0,end[1]))
        hits=sorted(v.Point.distanceToPoint(V(TAKE[0],0,TAKE[1])) for v in p["turns"].Shape.section(ray).Vertexes)
        assert len(hits)==2*SAMPLE,(j,hits)
        sampled.extend(hits[i+2]-hits[i+1] for i in range(0,len(hits)-2,2))
    nipple=box(METER[0]-10,-3.7,T,20,7.4,DOT)
    nip_gap=p["pinch"].Shape.distToShape(nipple)[0]
    shoe_gaps=[doc.getObject(n).Shape.distToShape(p["strip_obj"].Shape)[0] for n in ("EntryShoes","ExitShoes")]
    # Conservative centerline length integral; radial derivative is small and
    # positive. Capacity includes the length consumed by any leaders/splices.
    length=TAU*(TURNS*(CORE+T/2)+PITCH*TURNS*TURNS/2)
    return {"geometry_count":len(solids),"original_head_components":len(head),
            "pair_overlaps_mm3":overlaps,"paper_path_overlaps_at_four_extremes_mm3":paper_clashes,"max_pack_overlaps_mm3":pack_clashes,
            "horn_samples_excluding_working_tooth_contact":14,"horn_fixed_collisions_mm3":horn_clashes,
            "hold_down_contact_gap_mm":[round(d,5) for d in shoe_gaps],
            "paper_width_mm":W,"sample_paper_thickness_mm":T,"cell_pitch_mm":CELL,
            "meter_diameter_mm":2*R_METER,"detent_step_deg":30,"rewind_step_deg":15,
            "core_radius_mm":CORE,"max_winding_turns":TURNS,"outer_radius_mm":CORE+TURNS*PITCH,
            "capacity_lower_bound_mm":round(length,2),"nominal_spacer_mm":CORD,"max_dot_mm":DOT,
            "rev_d_original_previous_dot_envelope_overlap_mm3":round(overlap(orig,previous),3),
            "previous_dot_clearance_closed_mm":round(closed,4),"previous_dot_clearance_overcentre_mm":round(dip_gap,4),
            "moving_dot_clearance_open_mm":round(open_gap,4),"open_lift_mm":round(lift,4),
            "nip_dot_clearance_mm":round(nip_gap,4),"rewind_sections":12,"rewind_interlayer_gaps":len(sampled),
            "min_interlayer_air_mm":round(min(sampled),5),"max_interlayer_air_mm":round(max(sampled),5),
            "geometric_tip_clearance_mm":round(min(sampled)-DOT,4),
            "allowance_mm":{"cord_indent":.2,"web_bow_and_runout":.3,"splice_tape":.1},
            "residual_tip_clearance_budget_mm":round(min(sampled)-DOT-.2-.3-.1,4),
            "new_mount_holes_xy_mm":p["drill"],"print_mesh_triangles":p["facets"],
            "scope":"Nominal CAD, static part pairs and four path extremes. Paper elasticity, material indentation, dynamic motion, servo fit and physical dot retention are unmeasured."}


def camera(direction):
    import FreeCADGui as Gui
    view=Gui.activeDocument().activeView()
    right=Z.cross(direction)
    view.setCameraOrientation(App.Rotation(right,direction.cross(right),direction,"ZXY"))
    view.fitAll()
    view.zoomIn()
    view.zoomIn()
    Gui.updateGui()
    return view


def write_deliverables(p,result):
    import FreeCADGui as Gui
    import Import
    for key in ("pair_overlaps_mm3","paper_path_overlaps_at_four_extremes_mm3","max_pack_overlaps_mm3","horn_fixed_collisions_mm3"):
        assert not result[key],(key,result[key])
    assert min(result["geometric_tip_clearance_mm"],result["previous_dot_clearance_overcentre_mm"],result["moving_dot_clearance_open_mm"])>0
    sheet=doc.getObject("DesignData") or doc.addObject("Spreadsheet::Sheet","DesignData")
    sheet.Label="설계 치수와 검사 결과"
    rows=[("항목","설계값","근거 / 용도"),("띠지 폭","30 mm","A4 210 mm 변에서 7등분"),
          ("모델 종이 두께","0.20 mm","실측 후 다이 높이와 누름 조정"),("점 높이 상한","0.90 mm","한국 점자 규정"),
          ("셀 이송","6.20 mm","S1 12치 중 1치"),("이송 피치 지름","23.6823 mm","눌린 실효 지름을 시험"),
          ("회수 코어 반지름","32 mm","12회전 외측 기저 반지름 55.4 mm"),("플랜지 지름","124 mm","분해형"),
          ("간격재 중심","±8.5 mm","보유 Ø1.75 mm 필라멘트 두 줄"),("닫힘 여유",str(result["previous_dot_clearance_closed_mm"])+" mm","직전 셀"),
          ("열림 여유",str(result["moving_dot_clearance_open_mm"])+" mm","이송 중 0.9 mm 점에 대한 값"),
          ("권취층 점 여유",str(result["geometric_tip_clearance_mm"])+" mm","종이 변형 전 CAD 형상"),
          ("예산 차감 후",str(result["residual_tip_clearance_budget_mm"])+" mm","눌림 0.20 / 휨 0.30 / 이음 0.10 가정"),
          ("회수 토크 예시","8 mN·m","시험 시작 가정. 스프링 저울로 검증"),("기준","Rev D / 종이 이송 −X","치수 변경은 build_roll_feed.py에서 재생성")]
    for row,(label,value,basis) in enumerate(rows,1):
        for col,s in zip("ABC",(label,value,basis)):
            sheet.set(col+str(row),"'"+s)
    sheet.setColumnWidth("A",170); sheet.setColumnWidth("B",180); sheet.setColumnWidth("C",330)
    sheet.setStyle("A1:C1","bold","add")
    doc.recompute()
    # STEP contains mechanical solids. Media and unknown servo envelopes are
    # kept in separate, named groups in the native document.
    mech=[o for key in ("Head","Frame","Supply","Feed","Wind","Cord") for o in groups[key].Group]
    step=OUT/"Braille_Roll_Feed.step"
    Import.export(mech,str(step))
    step_shape=Part.read(str(step))
    expected=sum(len(o.Shape.Solids) for o in mech)
    assert len(step_shape.Solids)==expected,(len(step_shape.Solids),expected)
    result["step_reimport_solids"]=expected
    expected_volume=sum(sum(abs(s.Volume) for s in o.Shape.Solids) for o in mech)
    actual_volume=sum(abs(s.Volume) for s in step_shape.Solids)
    result["step_volume_relative_error"]=abs(actual_volume-expected_volume)/expected_volume
    assert result["step_volume_relative_error"]<1e-5
    all_shapes=[o for group in groups.values() for o in group.Group]
    full_bounds=Part.makeCompound([o.Shape for o in all_shapes]).BoundBox
    result["overall_xyz_mm_including_servo_envelopes"]=[round(n,2) for n in (full_bounds.XLength,full_bounds.YLength,full_bounds.ZLength)]
    Gui.Selection.clearSelection()
    capture_views(all_shapes)
    doc.recompute()
    doc.saveAs(str(OUT/"Braille_Roll_Feed.FCStd"))
    (OUT/"verification.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return result


def capture_views(all_shapes):
    for o in all_shapes:
        o.ViewObject.DisplayMode="Flat Lines"
        o.ViewObject.LineWidth=1
    for o in groups["Drive"].Group:
        o.ViewObject.DisplayMode="Wireframe"
    maincam=V(-.35,-1,.54)
    view=camera(maincam)
    view.saveImage(str(OUT/"assembly.png"),2000,1200,"White")
    hidden=[o for o in all_shapes if o.Role in ("Unmeasured servo envelope","Nominal hardware")]
    hidden.extend([doc.getObject(n) for n in ("RevDMechanism","BaseWithStations","OutLCheek","InLCheek",
                  "TakeupCore","SupplyCore","CordLCore","CordRCore","S1Plate","S2Plate",
                  "S1Horn","S2Horn","S1CatchBracket","S2CatchBracket","S1Ratchet","S2Ratchet")])
    for o in hidden: o.ViewObject.Visibility=False
    view=camera(V(-.08,-1,.28))
    view.saveImage(str(OUT/"paper_path.png"),2000,960,"White")
    for o in hidden: o.ViewObject.Visibility=True
    camera(maincam)


if __name__=="__main__":
    build_state=assembly()
    write_deliverables(build_state,audit(build_state))
