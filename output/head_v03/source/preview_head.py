"""Render orthographic previews from the exported design's exact B-reps."""
import math
import os
from pathlib import Path

import vtk
from vtk.util.numpy_support import vtk_to_numpy
from PIL import Image, ImageDraw, ImageFont
from build_head import V, box, copy_move, prism
from verify_head import moved_shape

COL={"bracket":"#486783","guide":"#278679","slider":"#df8741","pin":"#47627b",
     "body":"#97a8b2","shaft":"#546477","yoke":"#984d61","follower":"#75527d",
     "fork_bolt":"#38556b","fork_nut":"#38556b","lower_bolt":"#485963",
     "lower_nut":"#485963","drive_spring":"#dfab47","return_spring":"#78849b",
     "glue_LIMIT":"#51beb0","pin_guide":"#52878a","die_pedestal":"#78889e",
     "die_REFERENCE":"#7c90a3","paper_REFERENCE":"#ddd1a8"}
INK="#1c3443";MUTED="#476073";PAPER="#ffffff";LINE="#d6e1e3"
SIZE=(1680,1040)


def font(sz,bold=False):
    choices=[os.environ.get("BRAILLE_PREVIEW_FONT_BOLD" if bold else "BRAILLE_PREVIEW_FONT",""),
             "C:/Windows/Fonts/malgunbd.ttf" if bold else "C:/Windows/Fonts/malgun.ttf",
             "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"]
    for f in choices:
        if f and Path(f).exists():return ImageFont.truetype(f,sz)
    raise RuntimeError("Set BRAILLE_PREVIEW_FONT to a Korean TrueType/OpenType font")


def rgb(color):
    return tuple(int(color[i:i+2],16)/255. for i in (1,3,5))


def style(name):
    if name in COL:return COL[name]
    if name.endswith("_bracket"):return COL["bracket"]
    return COL.get(name.split("_",1)[-1],"#8d99a5")


class Scene:
    def __init__(self):
        self.win=vtk.vtkRenderWindow();self.win.SetOffScreenRendering(1)
        self.win.SetMultiSamples(0);self.win.SetAlphaBitPlanes(1)
        self.renderer=vtk.vtkRenderer();self.win.AddRenderer(self.renderer)
        self.renderer.SetBackground(1.,1.,1.)
        self.renderer.SetUseDepthPeeling(True);self.renderer.SetMaximumNumberOfPeels(70)
        self.renderer.SetOcclusionRatio(0.)

    def render(self,size,items,eye,focus,span,marks=None):
        ren=self.renderer;ren.RemoveAllViewProps();self.win.SetSize(*size)
        for sh,color,*op in items:
            if sh.isNull():continue
            pts,tri=sh.tessellate(.035)
            if not tri:continue
            vv=vtk.vtkPoints()
            for v in pts:vv.InsertNextPoint(v.x,v.y,v.z)
            cells=vtk.vtkCellArray()
            for a,b,c in tri:cells.InsertNextCell(3,(a,b,c))
            pd=vtk.vtkPolyData();pd.SetPoints(vv);pd.SetPolys(cells)
            mapper=vtk.vtkPolyDataMapper();mapper.SetInputData(pd)
            act=vtk.vtkActor();act.SetMapper(mapper);prop=act.GetProperty()
            prop.SetColor(*rgb(color));prop.SetAmbient(.40);prop.SetDiffuse(.63);prop.SetSpecular(.08)
            opacity=op[0] if op else 1.;prop.SetOpacity(opacity);ren.AddActor(act)
            if opacity<.5:continue
            edges=vtk.vtkCellArray();edgepts=vtk.vtkPoints()
            for edge in sh.Edges:
                nodes=edge.discretize(Deflection=.045) if edge.Length>.01 else []
                if len(nodes)<2:continue
                ids=[edgepts.InsertNextPoint(a.x,a.y,a.z) for a in nodes]
                edges.InsertNextCell(len(ids),ids)
            wire=vtk.vtkPolyData();wire.SetPoints(edgepts);wire.SetLines(edges)
            mp=vtk.vtkPolyDataMapper();mp.SetInputData(wire)
            e=vtk.vtkActor();e.SetMapper(mp);e.GetProperty().SetColor(*rgb("#354859"))
            e.GetProperty().SetOpacity(.45);e.GetProperty().SetLineWidth(1.)
            ren.AddActor(e)
        camera=vtk.vtkCamera();mag=math.sqrt(sum(x*x for x in eye))
        camera.SetPosition(*(f+800*c/mag for f,c in zip(focus,eye)))
        camera.SetFocalPoint(*focus);camera.SetViewUp(0,0,1);camera.ParallelProjectionOn()
        camera.SetParallelScale(span/2);ren.SetActiveCamera(camera);ren.ResetCameraClippingRange()
        self.win.Render()
        grab=vtk.vtkWindowToImageFilter();grab.SetInput(self.win);grab.SetInputBufferTypeToRGB()
        grab.ReadFrontBufferOff();grab.Update()
        arr=vtk_to_numpy(grab.GetOutput().GetPointData().GetScalars()).reshape(size[1],size[0],3)
        im=Image.fromarray(arr[::-1].copy())
        draw=ImageDraw.Draw(im)
        for point,label,xy in marks or []:
            ren.SetWorldPoint(*point,1);ren.WorldToDisplay();px,py,_=ren.GetDisplayPoint()
            pt=(int(px),int(size[1]-py))
            w=draw.textbbox((0,0),label,font=font(18,True));dx=w[2]+16;dy=30
            x,y=xy;anchor=(min(max(pt[0],x),x+dx),min(max(pt[1],y),y+dy))
            draw.line((pt,anchor),fill=INK,width=2);draw.ellipse((pt[0]-3,pt[1]-3,pt[0]+3,pt[1]+3),fill=INK)
            draw.rounded_rectangle((x,y,x+dx,y+dy),5,fill="white",outline=LINE,width=1)
            draw.text((x+8,y+1),label,font=font(18,True),fill=INK)
        return im


def sheet(title,sub):
    im=Image.new("RGB",SIZE,PAPER);d=ImageDraw.Draw(im)
    d.text((50,26),title,font=font(42,True),fill=INK)
    d.text((52,90),sub,font=font(22),fill=MUTED)
    d.line((50,143,1630,143),fill=LINE,width=2)
    return im


def txt(im,xy,s,sz=21,bold=False,color=INK):
    ImageDraw.Draw(im).text(xy,s,font=font(sz,bold),fill=color)


def caption(im,x,y,head,body):
    txt(im,(x,y),head,25,True)
    for j,line in enumerate(body):txt(im,(x,y+40+j*32),line,20,False,MUTED)


def legend(im,x,y,entries):
    d=ImageDraw.Draw(im)
    for label,key in entries:
        d.rounded_rectangle((x,y+8,x+18,y+26),4,fill=COL[key])
        txt(im,(x+27,y),label,18);x+=int(d.textlength(label,font=font(18)))+56


def crop(sh,extent):
    return sh.common(box(*extent))


def render(out,shapes,meta,p):
    target=out/"06_preview";target.mkdir(exist_ok=True)
    scene=Scene()
    main=sheet("점자 타격 헤드  v03","원본 좌표계의 무전원 조립 상태   ·   금속핀 6개   ·   위쪽 포크 연결부는 실측 전 검토 형상")
    scene_items=[(s,style(n),.45 if n=="paper_REFERENCE" else .55 if "spring" in n else 1.)
                 for n,s in shapes.items() if not n.endswith("_glue_LIMIT")]
    view=scene.render((850,754),scene_items,(1.40,-.69,.64),(0,0,100),242)
    main.paste(view,(25,156))
    # A genuine section of the centre assembly, including all six pin seats.
    tips=[]
    for n,s in shapes.items():
        if n.endswith(("_slider","_pin")):
            tips.append((crop(s,(-9,9,-9,9,60.2,95)),style(n)))
    inset=scene.render((735,400),tips,(1.0,-1.7,.8),(0,0,78.9),37.)
    main.paste(inset,(899,197))
    txt(main,(900,163),"중앙 핀 좌석과 다리 끝",26,True)
    caption(main,908,620,"같은 높이의 좌석을 대각선으로 분산",[
        "앞 3번 다리 끝은 7 mm 낮추고 뒤 2번은 7 mm 높였습니다.",
        "구동 위치와 종이에 찍히는 여섯 점의 XY 좌표는 유지했습니다."])
    caption(main,908,770,"핀 돌출량",[
        "정지 시 종이 위 1.00 mm · 최대 타격 시 종이 윗면 아래 1.00 mm",
        "종이 윗면 Z 60.20 mm / 타격 방향 -Z"])
    legend(main,75,940,[("고정대","bracket"),("가이드","guide"),("타격 다리","slider"),
                          ("실측 전 요크","yoke"),("구매품·금속핀","body")])
    main.save(target/"01_assembly.png")

    detail=sheet("핀 좌석과 가이드 고정","실제 솔리드의 절단면과 분해도   ·   단위 mm")
    cx,cy=(-1.2,-2.4);z=75.2;dx,dy=-.72,-.69
    norm=math.hypot(dx,dy);dx/=norm;dy/=norm;nx,ny=-dy,dx
    def xy(t,n,h):return (cx+dx*t+nx*n,cy+dy*t+ny*n,h)
    half=prism([xy(-2,0,z-3.6),xy(4.3,0,z-3.6),xy(4.3,-4,z-3.6),xy(-2,-4,z-3.6)],(0,0,7.62))
    crop_items=[(shapes["front1_"+key].common(half),COL[key]) for key in ("slider","pin","glue_LIMIT")]
    view=scene.render((750,450),crop_items,(nx,ny,.06),xy(.85,0,z+.5),8.8,[
        (xy(0,0,z+4-p["cap"]),"편평한 핀 받침면",(34,47)),
        (xy(1.05,0,z+.45),"접착제 허용 공간",(394,304)),
        (xy(0,0,z-1.75),"Ø1.00 금속핀",(70,362))])
    detail.paste(view,(40,205));txt(detail,(60,164),"아래에서 삽입하는 막힌 홈",26,True)
    # Show the fixed seating features and rear-face pockets separately.
    br=crop(shapes["front_bracket"],(-43.2,-20.8,-62,-47.8,56.8,101))
    guide=shapes["front1_guide"]
    seat=scene.render((395,443),[(br,COL["bracket"])],(1.0,2.4,.9),(-32,-55,78.0),47.,[
        ((-40,-55,83),"측면 기준턱",(9,33)),
        ((-32,-49,73.2),"2 mm 정지턱",(160,288)),
        ((-38,-56,69.2),"가이드 받침",(6,358))])
    rear=scene.render((400,443),[(guide,COL["guide"])],(-1.1,-2.4,.7),(-32,-50,85.5),41.,[
        ((-32,-57.55,90.7),"접착제 홈",(220,41)),
        ((-37.5,-58,84.6),"마른 기준면",(6,333))])
    detail.paste(seat,(846,207));detail.paste(rear,(1240,207))
    txt(detail,(867,164),"고정대의 받침과 가이드 뒷면",26,True)
    caption(detail,60,697,f"막음부 {p['cap']:.2f} · 삽입 깊이 {4-p['cap']:.2f}",[
        f"홈과 비대칭 접착제 포켓 둘레의 최소 벽은 모두 {p['socket_wall']:.2f}입니다.",
        "핀을 먼저 끝까지 밀착시킨 뒤 옆으로 파인 포켓에만 접착제를",
        "넣습니다. 모델은 접착제를 입구 안쪽으로 0.15 들여 놓았습니다."])
    caption(detail,868,697,"접착제 두께와 독립된 위치 결정",[
        "받침·왼쪽 턱·벽 기준면에 눌러 앉힙니다. 오른쪽 여유는 0.20입니다.",
        "뒷면에 깊이 0.45의 홈 2개와 옆으로 열린 배출로가 있습니다.",
        "다리 정지턱을 고정대로 옮겨 가이드 아래에서 기둥을 넣을 수 있습니다."])
    txt(detail,(62,957),"타격력은 금속핀의 평평한 윗끝과 막음면 사이로 전달됩니다.",20,False,MUTED)
    detail.save(target/"02_socket_and_guide.png")

    S=p["study_stroke"]
    motion=sheet("솔레노이드 연결 검토  |  통전과 복귀",f"예시 축 행정 {S:g} mm   ·   좌측부터 한 채널의 순서   ·   실제 행정·볼트 규격·스프링 하중은 미확정")
    ch="front1";post=103.2
    phases=[(0,0,"무전원","축 0 / 다리 0"),(2,2,"다리 정지턱 도달","축 ↓2 / 다리 ↓2"),
            (S,2,"통전 끝",f"축 ↓{S:g} / 다리 ↓2"),(2,2,"복귀 중 재결합",f"축 ↑{S-2:g} / 다리 ↓2"),
            (0,0,"원위치","축 0 / 다리 0")]
    for j,(s,q,label,desc) in enumerate(phases):
        items=[]
        for k,sh in shapes.items():
            if not k.startswith(ch+"_"):continue
            key=k[len(ch)+1:]
            if key in ("pin","glue_LIMIT"):continue
            posed=moved_shape(sh,meta[k]["motion"],s,q)
            if key=="slider":posed=crop(posed,(-40,-24,-53,-38,73,105))
            if key=="body":
                posed=crop(posed,(-44,-20,-58,-46.2,110,142))
            items.append((posed,style(k),.43 if key.endswith("spring") else 1.))
        pic=scene.render((304,524),items,(1.8,1.10,.19),(-32,-46,136),141)
        x=52+j*324;motion.paste(pic,(x,212));txt(motion,(x+15,171),label,23,True)
        txt(motion,(x+10,768),desc,21,True)
    caption(motion,64,842,"구멍이 있는 긴 포크는 몸체 위쪽",[
        "통전하면 포크가 코일 쪽으로 내려옵니다. 하부 짧은 축은 다리의 피난 홈 안으로 들어갑니다."])
    txt(motion,(66,948),"장공은 남는 행정을 허용합니다. 추가 압축 스프링은 타격력을 전달하고, 무전원 복귀력은 내장 스프링이 냅니다.",22,False,MUTED)
    motion.save(target/"03_linkage_motion.png")
    fork=sheet("솔레노이드의 두 축 끝과 포크 체결","앞 1번 채널   ·   몸체는 부분 단면   ·   위치와 체결 치수는 실측 전 CAD 가정")
    st=shapes["front1_shaft"];body=shapes["front1_body"];native=shapes["front1_return_spring"]
    f=post+36+p["study_fork_height_off"]
    cutbody=crop(body,(-44,-20,-58,-45.8,112,140))
    pic=scene.render((744,580),[(cutbody,COL["body"]), (st,COL["shaft"]),(native,COL["return_spring"],.36)],
          (.90,1.5,.19),(-32,-46,136),67,[
          ((-29.,-46.,f),"포크 횡구멍",(26,28)),
          ((-32.,-41.0,147),"내장 복귀 스프링 외피",(470,130)),
          ((-32.,-46.,111.2),"반대쪽 짧은 축 끝",(18,470))])
    fork.paste(pic,(50,200));txt(fork,(65,160),"위쪽 포크가 코일 쪽으로 하강",25,True)
    upper=[]
    for key in ("yoke","shaft","follower","fork_bolt","fork_nut"):
        sh=shapes["front1_"+key]
        sh=crop(sh,(-48,-16,-55,-38,f-14,f+9))
        if key=="fork_bolt":sh=copy_move(sh,x=-14)
        if key=="fork_nut":sh=copy_move(sh,x=10)
        upper.append((sh,COL[key]))
    pic=scene.render((805,556),upper,(.78,1.7,.88),(-33,-46,f-2),39,[
           ((-32-9.95-14,-46,f),"숄더 볼트 · 규격 미정",(464,30)),
           ((-32+9.95+10,-46,f),"너트",(6,370)),
           ((-32+9.6,-46,f-6),"세로 장공",(2,470))])
    fork.paste(pic,(820,206));txt(fork,(858,160),"상부 장공과 볼트 분해 위치",25,True)
    caption(fork,67,810,"원본의 8 mm 간격",[
        "무전원 하부 짧은 축 끝에서 타격 다리의 기존 윗면까지 잰 값입니다.",
        "실물의 포크가 있는 쪽과 두 상태에서의 축 끝 위치를 대조합니다."])
    caption(fork,850,810,"조립시 볼트 위치",[
        "두 장공과 포크·연결자의 횡구멍에 민축을 통과시킵니다.",
        "양쪽 판은 숄더 위에서 움직이고, 너트는 숄더 끝에 체결됩니다."])
    fork.save(target/"04_fork_and_access.png")
    scene.win.Finalize()
