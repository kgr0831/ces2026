"""Generate the Korean design sheet from the checked FreeCAD assembly outputs."""
import io
import json
import math
from pathlib import Path
import zipfile

import fitz
from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "output" / "roll_feed"
REPORT = json.loads((OUT / "verification.json").read_text(encoding="utf-8"))
PDF = fitz.open()
FONTDIR = Path("C:/Windows/Fonts")
REG = fitz.Font(fontfile=str(FONTDIR / "malgun.ttf"))
BOLD = fitz.Font(fontfile=str(FONTDIR / "malgunbd.ttf"))
INK=(.10,.17,.19); SOFT=(.25,.34,.35); TEAL=(.07,.38,.38)
GREEN=(.13,.48,.35); ORANGE=(.70,.31,.12); RULE=(.78,.83,.82)
PALE=(.93,.96,.95); CREAM=(.98,.93,.83)
W,H=595,842
X,R=42,553

REFERENCES=[
 ("국립국어원 · 2024 개정 한국 점자 규정","종이 점의 높이 0.4~0.9 mm와 자간 5.5~6.9 mm를 확인했다. 이 설계의 보호 높이는 0.9 mm이다.","https://www.korean.go.kr/front/etcData/etcDataView.do?etc_seq=710&mn_id=46&pageIndex=2"),
 ("Dover Flexo Electronics · Tension Control by Zone","구동 닙을 경계로 공급 구간과 권취 구간의 장력을 나누는 원리를 채택했다.","https://dfe.com/applications/tension-control-by-zone/"),
 ("Mimaki · JV3-75/130SPII Operation Manual","권취축 토크 리미터를 조절하는 실제 사례다. 이 프린터의 조정값은 본 설계에 전용하지 않았다.","https://www.mimakiaus.com.au/archives/034/201301/JV3-75.130SPII_Operation_D201090_V1.5.pdf"),
 ("3M · WO2016109205A1","필름 양쪽 여백의 높이 차로 권취층을 분리하는 선례다. 점자지에 비접착 필라멘트를 함께 감는 방법과 여유값은 이 설계의 제안이다.","https://patents.google.com/patent/WO2016109205A1/en"),
 ("Index Braille · Index V4 Embosser Manual, §3","제조사가 명시한 120~180 g/m² 시험 범위를 참고했다. 이 시제품의 재질별 성형력은 실측이 필요하다.","https://www.indexbraille.com/getmedia/323e7fe3-4418-4273-9317-88b5c412b2f6/V4-user-1_3_9-english.pdf?ext=.pdf"),
 ("American Printing House for the Blind · Light-Touch Perkins Brailler","일반 복사용지는 점을 유지하기 어렵다는 제조사 안내를 시편 선택에 반영했다.","https://media.aph.org/app/uploads/2025/03/ltb_doc.html"),
 ("Timothy J. Walker · Web Lines, Wrinkling and Spreading","롤 평행도와 좌우 추종 차이가 주름에 미치는 설명을 축 정렬 및 양측 압착 시험에 반영했다.","https://www.webhandling.com/wp-content/uploads/TJWA-WOW8-Web-Lines-2003-2014.pdf"),
 ("Pololu · Continuous-rotation servos and multi-turn servos","위치형과 속도 명령형의 차이를 확인했다. 이 장치의 래칫 구동은 각도를 설정할 수 있는 서보를 전제로 한다.","https://www.pololu.com/blog/24/continuous-rotation-servos-and-multi-turn-servos"),
 ("Prusa Research · Modeling with 3D printing in mind","FDM 끼움 공차와 조립 방향에 관한 지침을 참고했다. 실제 프린터의 공차는 먼저 맞춤 시험으로 확인한다.","https://help.prusa3d.com/article/modeling-with-3d-printing-in-mind_164135"),
 ("Eastman Kodak · Handling of Processed Film","거친 안내면과 불균일한 권취가 만드는 마찰 손상을 참고해 여백 접촉과 안내면 마감을 지정했다.","https://www.kodak.com/en/motion/page/handling-of-processed-film/"),
]


def label(page,x,y,s,size=11,bold=False,color=INK):
    page.insert_text((x,y),s,fontsize=size,fontname="MB" if bold else "MR",color=color)


def linked(page,x,y,s,url,size=10):
    label(page,x,y,s,size,True,TEAL)
    width=BOLD.text_length(s,fontsize=size)
    page.insert_link({"kind":fitz.LINK_URI,"from":fitz.Rect(x,y-size-2,x+width,y+3),"uri":url})


def para(page,x,y,s,width=511,size=10.5,leading=17,color=INK):
    line=""
    for word in s.split():
        trial=(line+" "+word).strip()
        if line and REG.text_length(trial,fontsize=size)>width:
            label(page,x,y,line,size,color=color)
            y+=leading
            line=word
        else: line=trial
    if line:
        label(page,x,y,line,size,color=color)
        y+=leading
    return y


def new_page(title,sub):
    p=PDF.new_page(width=W,height=H)
    p.insert_font(fontname="MR",fontfile=str(FONTDIR/"malgun.ttf"))
    p.insert_font(fontname="MB",fontfile=str(FONTDIR/"malgunbd.ttf"))
    label(p,X,39,"CES2026  /  한글 점자 프린터",10,True,TEAL)
    p.draw_line((X,50),(R,50),color=RULE,width=.7)
    label(p,X,88,title,25,True)
    label(p,X,112,sub,10.1,color=SOFT)
    p.draw_line((X,796),(R,796),color=RULE,width=.7)
    label(p,X,815,"FreeCAD 설계 검토본  ·  길이 단위 mm",8.3,color=SOFT)
    label(p,525,815,str(len(PDF))+" / 6",8.3,color=SOFT)
    return p


def item(p,y,title,body):
    label(p,X,y,title,12.7,True,TEAL)
    return para(p,X,y+21,body)+13


def actual_image(p,name,area):
    # Use the actual CAD render. Remove only unused page margin when embedding.
    with Image.open(OUT/name) as src:
        img=src.convert("RGB")
        delta=ImageChops.difference(img,Image.new("RGB",img.size,"white")).convert("L")
        bb=delta.point(lambda k:255 if k>25 else 0).getbbox()
        if not bb: raise ValueError("Empty render "+name)
        x0,y0,x1,y1=bb
        img=img.crop((max(0,x0-22),max(0,y0-18),min(img.width,x1+22),min(img.height,y1+18)))
        data=io.BytesIO()
        img.save(data,"PNG")
    p.insert_image(fitz.Rect(*area),stream=data.getvalue(),keep_proportion=True)


def block(p,y,title,body,bottom):
    p.draw_rect(fitz.Rect(X,y,R,bottom),color=None,fill=PALE)
    label(p,X+12,y+22,title,12.3,True,TEAL)
    end=para(p,X+12,y+43,body,487,10.3,16)
    assert end<=bottom+5,(title,end,bottom)


p=new_page("30 mm 점자 롤 급지 장치","A4 재단 띠지  ·  기존 6점 타격 헤드 Rev D  ·  왕복 서보 2개")
actual_image(p,"assembly.png",(X,127,R,410))
label(p,X,428,"실제 조립 CAD. 왼쪽 녹색이 회수 스풀, 오른쪽 청록색이 공급 스풀이다.",9.3,color=SOFT)
label(p,X,445,"위의 황색 보빈 두 개가 점자 양쪽 여백에 놓일 간격재를 공급한다.",9.3,color=SOFT)
p.draw_line((X,462),(R,462),color=RULE,width=.7)
y=item(p,490,"공급 롤은 무동력으로 풀린다","종이의 읽는 면을 위로 둔다. 고정된 입구 롤러가 용지를 타격 받침 높이로 보내고, 공급축의 마찰 패드가 급정지 때 풀림을 억제한다. 공급 롤은 손으로 풀 수 있게 조정한다.")
y=item(p,y,"S1이 글자 간격을 정하고 S2가 남은 길이를 감는다","타격 뒤 S1이 양쪽 여백을 물어 6.20 mm 당긴다. S2는 그다음 회수축을 돌린다. 코어가 굵어지면 S2 마찰 클러치가 미끄러지므로 글자 간격은 S1에서 정해진다.")
block(p,y+1,"A4 한 장에서 띠지 7개","210 mm 변을 따라 30 mm 간격으로 칼재단하면 30 × 297 mm 띠 7개가 나온다. 7개를 맞대어 이은 원지는 2,079 mm이며, 이음 보호 구간과 스풀에 끼워 고정할 앞뒤 여분은 별도로 잡는다.",y+91)

p=new_page("타격면 고정과 한 칸 이송","종이는 오른쪽에서 왼쪽으로 이동한다. 아래 펀치와 위 다이가 닫힐 때는 양 축이 정지한다.")
actual_image(p,"paper_path.png",(X,123,R,321))
label(p,X,342,"앞쪽 측판과 플랜지를 숨긴 CAD. 베이지색이 종이이고 가는 주황색 두 줄이 간격재다.",9,color=SOFT)
y=item(p,376,"받침과 누름발","기존 헤드의 받침과 전후 가이드가 용지 밑면을 Z = 0에 지지한다. 전후에 각각 두 개씩 둔 탄성 누름발이 중앙에서 7.9~11.1 mm 떨어진 빈 여백을 누른다. 양쪽 턱 사이는 31.0 mm로 잡았다.")
y=item(p,y,"앞 글자를 보호하는 다이","Rev D 다이를 복제해 배출 쪽에 폭 12.0, 깊이 1.50 mm의 홈을 냈다. 현재 셀의 여섯 성형 포켓은 유지했다. 직전 셀의 0.90 mm 점 위로 닫힘 위치에서 0.60 mm, 토글이 중심을 지날 때 0.576 mm가 남는다.")
y=item(p,y,"서보와 기구의 순서","① S1 디텐트 정지와 다이 닫힘 확인  →  ② 타격과 펀치 복귀  →  ③ 다이 열림 확인  →  ④ S1 12치 래칫 한 치 전진 및 복귀  →  ⑤ S2 24치 래칫 한 치 권취 및 복귀  →  ⑥ 정지 확인 뒤 다음 타격. 이음이 다이 아래에 있으면 열린 채 통과시킨다.")
block(p,y,"정지 중 밀림 방지","S1의 역지 발톱이 후진을 막고, 반대쪽 12홈 디텐트가 회수 장력에 의한 전진을 억제한다. 정지 중 종이에 표시를 하고 S2만 작동시켜 밀림을 측정한다. 펀치 복귀 또는 다이 열림을 확인할 수 없으면 이송을 멈춘다.",y+95)

p=new_page("회수 롤 안에서 점을 보호하는 방법","읽는 면이 바깥쪽을 향하게 감고, 양 여백에서만 다음 겹을 받친다.")
p.draw_rect(fitz.Rect(X,133,R,322),color=RULE,fill=(.98,.98,.965),width=.5)
label(p,X+12,155,"권취층을 폭 방향으로 자른 단면",11.2,True,TEAL)
left,right=83,510
for yy in (195,252):
    p.draw_rect(fitz.Rect(left,yy,right,yy+6),color=(.53,.42,.24),fill=(.96,.86,.67),width=.8)
for xx in (175,418):
    p.draw_circle((xx,226.5),25.5,color=(.63,.24,.09),fill=(.88,.46,.21),width=1)
for xx in (263,296,329):
    points=[fitz.Point(xx-12,252)]+[fitz.Point(xx+12*math.cos(math.pi-i*math.pi/20),252-25*math.sin(math.pi-i*math.pi/20)) for i in range(21)]+[fitz.Point(xx+12,252)]
    sh=p.new_shape(); sh.draw_polyline(points); sh.finish(color=(.51,.38,.19),fill=(.95,.83,.61),closePath=True); sh.commit()
label(p,83,283,"Ø1.75 간격재",10,True,ORANGE)
label(p,242,283,"점 높이 ≤ 0.90",10,True)
label(p,394,283,"Ø1.75 간격재",10,True,ORANGE)
label(p,84,305,"양쪽 중심은 용지 중심에서 각각 8.5 mm. 높이 방향은 확대해서 그렸다.",8.7,color=SOFT)
y=item(p,353,"층간 여유","4회전을 모델링한 실제 나선 단면 12곳에서 인접 층 사이의 공기층 36개를 측정했다. 최소 1.74976 mm에서 점 높이 0.90 mm를 빼면 0.850 mm가 남는다. 간격재 눌림 0.20, 종이 휨·편심 0.30, 이음 테이프 0.10 mm를 차감한 설계 여유는 약 0.25 mm다.")
y=item(p,y,"코어와 용량","코어 Ø64, 플랜지 Ø124, 안쪽 폭 31.4 mm다. 종이 0.20 mm와 간격재 1.75 mm를 함께 감을 때의 명목 반경 피치는 1.95 mm다. 12회전 기준 이론 길이는 약 3.30 m다. 마지막 간격재까지 포함한 보수적인 한계 외경은 Ø114.7 mm다.")
y=item(p,y,"권취력 조정","시험 시작 예시로 회수축 슬립 토크를 8 mN·m로 잡으면, 합산 접선력 T = τ/r은 빈 코어에서 0.25 N, 반지름 55.4 mm에서 0.14 N이다. 이 힘은 종이와 간격재에 나뉘므로 종이 장력은 따로 측정한다. 두 보빈이 가볍게 풀리는지도 확인한다.")
block(p,y,"양 여백을 따라가는지 확인","필라멘트 두 줄을 독립 보빈에 감아 안내 고리에 한 줄씩 끼운다. 저속에서 두 줄이 ±8.5 mm 경로에 안착하는지 확인한다. 한쪽이 빠지거나 중심부가 아래 겹에 닿으면 정지하고 해당 구간의 점 높이를 다시 잰다.",y+95)

p=new_page("스풀 출력과 용지 끼우기","STL은 mm 단위이며 평평한 플랜지 면이 출력판을 향하도록 저장했다.")
data=[("출력 파일","수량","용도"),("R01_main_core_x2.stl","2","공급·회수용 코어와 고정 플랜지"),
      ("R02_main_flange_x2.stl","2","주 스풀 탈착 플랜지"),
      ("R03_cord_core_x2.stl","2","간격재 좌우 보빈 코어"),
      ("R04_cord_flange_x2.stl","2","간격재 보빈 탈착 플랜지")]
for i,(a,b,c) in enumerate(data):
    top=134+i*27
    p.draw_rect(fitz.Rect(X,top,R,top+27),color=None,fill=TEAL if i==0 else (PALE if i%2 else (.98,.98,.97)))
    col=(1,1,1) if i==0 else INK
    for xx,txt in [(X+9,a),(269,b),(320,c)]:label(p,xx,top+18,txt,9.8,i==0,col)
y=item(p,306,"1. 코어 조립","주 스풀 지름은 124 mm, 보빈 지름은 80 mm다. 4종을 각각 2개 출력한다. 몸통 옆의 세 슬롯에 M3 너트를 끼우고, 뚜껑을 M3×8 세 개로 고정한다. 네 통 전체에 볼트·너트 각 12개가 필요하다. 구멍과 용지 접촉면의 돌기를 제거한다.")
y=item(p,y,"2. 축과 용지 준비","주 스풀은 자체 설계 육각축 대변 10.0 / 스풀 구멍 10.4 mm, 보빈은 Ø6 축 / 구멍 Ø6.5 mm다. 축을 끼워 손으로 회전과 흔들림을 확인한다. 용지는 두께를 잰다. 복사용지로 경로를 확인하고, 점 보존 시험에는 120~180 g/m² 점자지를 사용한다.")
y=item(p,y,"3. 이은 띠와 빈 여분 끼우기","끝을 직각으로 맞대고 뒷면 양 여백에 얇은 테이프를 붙인다. 종이를 겹치지 않는다. 이음 전후 각 25 mm는 비우고 열린 다이로 넘긴다. 450 mm씩의 빈 앞띠와 뒤띠를 붙이면 총 2.979 m다. 한쪽 경로에 약 0.21 m, 코어 한 바퀴에 약 0.20 m가 든다.")
y=item(p,y,"4. 권취 시작","앞띠를 공급 롤러, 타격 받침, 두 가장자리 닙 순으로 통과시킨다. 뒷면을 회수 코어에 임시 고정하고 읽는 면이 바깥을 향하게 한 바퀴 감는다. 보빈마다 약 3.2 m의 간격재를 준비해 양 여백에 함께 건다. 노출된 접착제가 안내면에 닿지 않게 마감한다.")
assert y<789,y

p=new_page("조립 후 실물 시험","아래 수치는 시제품 합격 목표다. 지금 확인한 값은 FreeCAD의 명목 강체 형상에서 얻었다.")
y=item(p,150,"서보 종류와 장착을 먼저 확인한다","S1은 30°, S2는 15°의 유효 왕복이 가능한 위치형 서보를 가정했다. 두 모터의 모델명, 혼 체결, 축 중심과 케이스 구멍, 전압·전류·작동 토크를 확인해 장착판을 마무리한다. 속도 명령형 연속회전 서보라면 별도 위치 검출이 필요하다. 기존 제어기의 구동 펌웨어는 이번 설계에 포함되지 않는다.")
y=item(p,y,"S1 구동력과 디텐트","가정 이송 저항 0.50 N에 유효 반지름 11.84 mm를 곱하면 5.9 mN·m가 필요하다. 빈 회수 롤의 0.25 N이 S1에 주는 토크는 최대 3.0 mN·m다. 디텐트 이탈 토크 8 mN·m, 전달효율 60%, 여유 배수 2를 가정한 S1 작동 토크 목표는 약 0.047 N·m다. 실측 기동저항과 부하 시 서보 토크로 다시 계산한다.")
for title,body in [
 ("평탄도와 좌우 정렬","타격 전후 양쪽 여백을 같은 힘으로 누른다. 축의 양끝에서 간격 차이 0.10 mm 이내를 초기 목표로 맞춘다. 타격창 주변의 비성형면 들뜸 ≤0.20 mm, 기준선에서 좌우 쏠림 ≤0.50 mm, 주름 0개를 확인한다."),
 ("이송량과 정지 유지","빈 롤·중간·만권 조건에서 각각 10칸을 세 번 이송한다. 10칸 62.0 ±0.5 mm, 각 칸 6.2 ±0.2 mm, 정지 중 밀림 ≤0.10 mm를 시험 목표로 삼는다. 차이가 반복되면 눌린 실효 롤러 지름, 디텐트와 좌우 압착을 조정한다."),
 ("슬립과 점 보존","코어에 실을 접선으로 걸고 스프링 저울로 미끄러지기 시작하는 힘을 잰다. 첫 겹·중간·마지막 겹의 같은 6점 셀을 감기 전, 푼 직후, 24시간 권취 후 비교한다. 저하량은 측정 반복오차 목표 0.05 mm 이내, 각 점 ≥0.40 mm, 갈라짐·마찰 흔적 0개와 촉독성을 확인한다."),
 ("이음과 최대 외경","여백 테이프 두께 ≤0.10 mm를 확인한다. 이음 5곳 이상이 열린 다이와 닙을 통과하는지 보고, 간격재 이탈·중앙 처짐을 점검한다. 12회전 또는 권취 외경 한계에 먼저 도달하면 멈춘다.")]:
    y=item(p,y,title,body)
block(p,y,"CAD에서 검사한 범위",f"기존 헤드 구성 {REPORT['original_head_components']}개를 기준으로 급지부 {REPORT['geometry_count']}개 CAD 객체의 정지 간섭, 용지 경로의 네 극단 조합, 만권 외곽과 구동 암 14자세를 검사했다. STEP을 다시 읽어 솔리드 {REPORT['step_reimport_solids']}개를 확인했다. 종이 변형·동적 충격·힘·수명은 시제품 시험 대상이다.",y+95)

p=new_page("설계에 사용한 자료","각 제목을 누르면 원문이 열린다. 외부 자료의 적용 범위와 이 시제품에서 정한 값을 구분했다.")
y=147
for heading,body,url in REFERENCES:
    linked(p,X,y,heading,url,10.3)
    y=para(p,X,y+17,body,511,9.1,14,color=SOFT)+11
    p.draw_line((X,y-5),(R,y-5),color=RULE,width=.35)
assert y<695,y
block(p,y+6,"프로젝트에서 이어받은 치수","타격 위치와 169개 구성은 head_fastened_revD.FCStd, 셀 이송 6.2 mm는 기존 점자 프린터 설계, Ø1.75 mm PLA+ 보유 표기는 주문 재고표를 따랐다. 공급·회수축, 여백 간격재, 서보 래칫과 다이 배출 홈은 이번에 설계했다.",y+97)

PDF.set_metadata({"title":"30 mm 점자 롤 급지 장치","subject":"FreeCAD 설계·스풀 출력·점 보존 시험"})
PDF.subset_fonts()
PDF.save(OUT/"Roll_Feed_Guide_KO.pdf",garbage=4,deflate=True)
PDF.close()
with zipfile.ZipFile(OUT/"Printable_Spools_STL.zip","w",compression=zipfile.ZIP_DEFLATED) as pack:
    for stl in sorted((OUT/"STL").glob("*.stl")):
        pack.write(stl,stl.name)
