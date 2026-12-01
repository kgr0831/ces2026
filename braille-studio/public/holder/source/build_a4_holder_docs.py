"""Local assembly HTML and PNG previews from unchanged BRep-derived SVGs."""
from pathlib import Path
import hashlib,html,json,shutil,zipfile
from PIL import Image,ImageDraw
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'output/a4_holder';DRAW=OUT/'drawings'
r=json.loads((OUT/'build_report.json').read_text(encoding='utf-8'))
v=json.loads((OUT/'verification.json').read_text(encoding='utf-8'))
assert not v['nominal_collision_results']
assert v['native_sha256']==hashlib.sha256((OUT/'A4_holder_assembly.FCStd').read_bytes()).hexdigest()

def table(headers,rows):
    return '<table><thead><tr>'+''.join(f'<th>{c}</th>' for c in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{c}</td>' for c in row)+'</tr>' for row in rows)+'</tbody></table>'
def image(name,caption):return f'<figure><img src="drawings/{name}.svg" alt="{html.escape(caption)}"><figcaption>{caption}</figcaption></figure>'
def steps(items):return '<ol>'+''.join(f'<li>{x}</li>' for x in items)+'</ol>'
parts=[]
for p in v['STL_files']:
    dims=' × '.join(f'{n:.1f}' for n in p['measured_STL_build_mm'])
    parts.append([f'<a href="STL/{p["file"]}">{p["file"]}</a>',p['quantity'],dims])
sections=[]
def section(num,title,body):sections.append(f'<section id="s{num}"><div class="step">{num:02}</div><div class="body"><h2>{title}</h2>{body}</div></section>')

section(1,'먼저 작은 맞춤 시험편을 출력한다',
 image('09_fit_coupon','원본 CAD에서 투영한 실제 시험편이다. 좌표와 구멍의 대응은 아래 표를 본다.')+
 table(['왼쪽에서 X','아래 행 Y7 원형 구멍','위 행 Y18 육각 포켓'],[['10mm','Ø3.4','AF5.8'],['30mm','Ø3.6','AF6.0'],['50mm','Ø3.8','AF6.2']])+
 steps(['FIT_FIRST_M3_coupon_print1.stl을1개 출력한다. 단위mm, 배율100%다. 아래 왼쪽의 작은 모서리 홈을 기준으로 좌표를 본다.','실제 M3 볼트가 Ø3.8 구멍을 손으로 통과하는지, 너트가 AF6.2 포켓에 평평하게 들어가면서 자유롭게 헛돌지는 않는지 확인한다. 억지로 밀어 넣지 않는다.','너트가 너무 헐거우면 AF6.0 결과와 비교한다. 치수 보정이 필요하면 parameters.json의 해당 구멍·포켓 값만 수정하고 재생성한다. A4 전체 STL을 확대·축소해 맞추지 않는다.']))

section(2,'틀4개·연결 발4개·클램프4개를 출력한다',
 table(['파일','출력 수량','실제 STL 바운딩박스 mm'],parts)+
 steps(['틀F01~F04는 각1개다. 바깥 모서리에 실제로 모델링한 작은 식별점이1·2·3·4개 있다. 이 점은 조립 식별용이고 점자 출력 결과가 아니다.','S01_SpliceFoot_print4를4개, C01_ToeClamp_print4를4개 출력한다. 클램프 STL은 이미 넓은 윗면이 출력 바닥을 향하도록 뒤집어 놓았다. 다시 뒤집지 않아도 된다.','가장 큰 부품은 약121.8×165.8mm다. 프린터의 실제 가용 범위와 브림 여유까지 슬라이서에서 확인한다.','PLA·0.2mm 층높이·벽4줄·채움30~40%는 맞춤 시제품의 시작 조건이다. 강도 합격 수치가 아니다. 바닥이 휘거나 구멍이 막힌 부품은 조립하지 않는다.']))

section(3,'연결 발의 너트를 먼저 넣는다',
 image('06_nuts_before_frame','연결 발1개의 실제 CAD. 두 너트를 최종 자리보다8mm 위에 벌려 그린 분해도다.')+
 steps(['발4개의 육각 포켓이 위로 향하도록 놓는다. 각 발에 M3 너트2개씩, 합계8개를 넣는다.','너트 구멍과 발의 관통 구멍을 맞춘다. 너트가 포켓 바닥에 앉았다가 볼트를 조일 때 위쪽 프레임 밑면으로 밀착하는 구성이다.','틀로 덮은 다음에는 위에서 너트를 새로 넣을 수 없다. 반드시 너트를 먼저 넣는다.']))

section(4,'식별점 순서대로 네 조각을 연결한다',
 '<div class="pair">'+image('03_frame_top','종이를 숨긴 위쪽 모습. 중앙190×277mm는 비워 두었다.')+image('04_exploded','같은 CAD의 분해도. 프레임 조각·발·금속 체결품을 알아보기 좋게 벌렸으며 이 간격을 남기라는 뜻은 아니다.')+'</div>'+
 table(['틀','실제 식별점','위에서 볼 때 위치'],[['F01_BL','1개','왼쪽 아래 / 왼쪽·아래 종이 멈춤턱'],['F02_BR','2개','오른쪽 아래'],['F03_TL','3개','왼쪽 위 / 왼쪽 종이 멈춤턱'],['F04_TR','4개','오른쪽 위']])+
 steps(['네 조각을 평평한 곳에 그림처럼 놓는다. 긴 변이332mm 방향, 짧은 변이244mm 방향이다.','각 이음새 아래에 너트를 넣은 발을 하나씩 받친다. 발에는 이음새 양쪽으로 볼트 구멍이 하나씩 있다.','접합부의 명목 틈은0.4mm다. 조각을 억지로 붙여 틈을 없애거나 모서리를 깎지 않는다. 네 조각이 같은 높이에 놓이는지 확인한다.']))

section(5,'8개 볼트 중4개에만 클램프를 함께 단다',
 image('05_joint_close','아래쪽 이음새만 실제 CAD에서 잘라 확대한 그림. 둥근 뒤꿈치와 종이를 누르는 앞부분의 높이 차를 실제 형상으로 반영했다.')+
 table(['이음새','클램프를 함께 다는 볼트'],[['아래쪽','두 볼트 중 왼쪽'],['위쪽','두 볼트 중 오른쪽'],['왼쪽','두 볼트 중 위쪽'],['오른쪽','두 볼트 중 아래쪽']])+
 steps(['클램프를 다는4곳은 볼트 → 와셔 → 클램프 → 틀 → 발 안 너트 순서다. 클램프의 짧고 둥근 뒤꿈치는 바깥, 긴 앞부분은 종이 안쪽을 향한다.','나머지4곳은 볼트 → 와셔 → 틀 → 발 안 너트 순서다. 모든 볼트는 보유 M3x20이며 와셔는 머리 아래1개씩이다.','처음에는 모두 가볍게 물린다. 전체 틀의 직각·평탄함과 종이 여유를 맞춘 뒤, 클램프 없는4개 볼트부터 조금씩 조인다.','실제 볼트 끝이 발 바닥보다 위에 있는지 확인한다. 모델에서 최소 여유는1.5mm다. 전체 프레임에 점자 성형 헤드를 체결하는 용도로 쓰지 않는다.']))

section(6,'클램프를 열고 A4 종이를 내려 놓는다',
 '<div class="pair">'+image('07_open_clamps_top','열린 자세: 위에서 볼 때4개 클램프를 모두 반시계 방향90° 돌려 종이 영역 밖으로 놓는다.')+image('02_loaded_top','A4 종이를 넣고 클램프를 닫은 실제 CAD 위쪽 모습. 종이가 가운데 개구를 덮는다.')+'</div>'+
 steps(['클램프가 달린4개 볼트만 약2mm, M3 보통 피치 기준 약4바퀴 푼다. 나머지 연결 볼트4개는 그대로 둔다. 각 틀 조각에는 조인 볼트가1개씩 남는다.','클램프를 약1mm 들어 올린 뒤 위에서 보아 반시계 방향으로90° 돌린다. 옆의 다른 볼트와 멀어지는 방향이다.','A4(210×297mm)를 위에서 내려 놓는다. 왼쪽·아래 멈춤턱에 가볍게 맞추고, 가장자리 약10mm가 틀에 걸치게 한다. 종이에 구멍을 뚫지 않는다.','클램프를 되돌려 긴 앞부분을 종이 가장자리 위에 올린다. 종이가 움직이지 않을 정도로 손으로 조금씩 조인다. 전동공구로 세게 누르지 않는다.','종이가 주름지거나 틀이 들리면 풀어서 다시 맞춘다. 중앙 창은 펀치·상부 다이 접근 공간이며, 그 장치의 고정·정렬을 이 고정틀이 대신하지 않는다.']))

section(7,'치수·검사 범위와 수정 방법',
 image('10_dimensions','명목 치수도다. 1:1 출력·천공 종이가 아니다. 주황 점선은 A4 영역이며 종이의 실제 가공선이 아니다.')+
 table(['검사','확인 결과'],[['저장 CAD·STEP','36개 실제 단일 솔리드 재열기 확인'],['STL','7파일 모두 닫힌 메시, 최대XY 약165.8mm'],['정지·종이 관통·열린 자세','명목 겹침0건'],['클램프와 종이','명목0.2mm 종이에4곳 실제 BRep 접촉'],['중앙 접근 공간','190×277mm 수직 공간에 부품 겹침 없음'],['삽입·회전 샘플',f"너트{v['nut_loading_positions']} / 프레임{v['frame_quarter_loading_positions']} / 볼트{v['bolt_insertion_positions']} / 클램프{v['clamp_lift_and_swing_positions']} / 종이{v['paper_insert_positions']} 위치"],['실물 출력·끼움·고정력','미수행']])+
 '<p>FCStd는 FreeCAD에서 편집할 수 있는 저장 조립 형상이다. 생성 치수를 바꾸려면 <b>parameters.json</b>을 수정하고, 같은 폴더의 <b>Regenerate_A4_Holder.FCMacro</b>를 실행한다. FreeCAD에서 먼저 A4_holder_assembly.FCStd를 열고 매크로를 실행하면 폴더를 찾는다. 사용자 속성 숫자만 바꿔도 자동으로 재생성되는 문서라고 주장하지 않는다.</p>'+
 '<p>매크로는 이 폴더의 nominal_fasteners.py와 parameters.json을 사용하므로 같이 보관한다. 재생성이 끝나면 FCStd를 다시 연다. 모델 재생성 시 SVG 도면도 갱신된다. 기본값으로 만든 PNG 미리보기와 이 설명서의 수량·조건은 변경 치수에 대해 다시 검토해야 한다. Windows FreeCAD1.1.4에서 폴더 단독 재생성을 시험했다. macOS의 FreeCAD 실행은 별도로 시험하지 않았다.</p>'+
 '<div class="note">이것은 별도의 자체 설계 종이 고정 시제품이다. 실제 프린터의 솔레노이드·롤러·헤드 장착 규격이나 성형력을 검증한 도면이 아니다. 나사산 나선, 조임력, 마찰, PLA 변형, 모든 연속 운동 위치는 검사 모델에 없다.</div>')

css='''*{box-sizing:border-box}body{margin:0;background:#eef2f4;color:#18313d;font:15px/1.8 "Malgun Gothic",Arial,sans-serif}main{max-width:1120px;margin:0 auto;padding:38px 26px 80px}header{margin-bottom:35px}h1{font-size:34px;margin:0}h2{font-size:24px;margin:0 0 16px}p{margin:12px 0}.lead{font-size:18px;color:#315e6d}.links{display:flex;gap:14px;flex-wrap:wrap}.links a{padding:8px 14px;border:1px solid #9db9c4;border-radius:6px;background:white}a{color:#115b78}section{display:flex;gap:20px;background:white;border:1px solid #ccdbe1;border-radius:12px;padding:28px;margin:24px 0}.step{font-size:32px;font-weight:700;color:#176979}.body{min-width:0;flex:1}.pair{display:grid;grid-template-columns:1fr 1fr;gap:20px}figure{margin:15px 0}figure img{display:block;width:100%;height:400px;object-fit:contain;background:white}figcaption{font-size:12px;line-height:1.6;color:#516b76;margin-top:8px}.pair img{height:340px}table{border-collapse:collapse;width:100%;margin:15px 0;font-size:13px}th,td{border:1px solid #bcced6;text-align:left;padding:9px;vertical-align:top;overflow-wrap:anywhere}th{background:#e6eff3}li{margin:10px 0}.note{background:#fff0db;border-left:4px solid #b86a24;padding:14px;font-size:13px}code{font-family:Consolas,monospace}footer{font-size:12px;color:#5b6e78}@media(max-width:700px){section{display:block;padding:20px}.pair{display:block}h1{font-size:28px}figure img{height:300px}}@media print{body{background:white}main{padding:0}section{break-inside:avoid}.links{display:none}figure img{height:100mm}}'''
body=f'''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>A4 종이 고정틀 조립 안내</title><style>{css}</style><main><header><h1>A4 종이 고정틀</h1><p class="lead">전체244×332mm · A4 210×297mm · 최대 출력 부품165.8mm · 4분할 프레임</p><p>인쇄 부품12개와 보유 M3x20·너트·와셔 각8개로 조립한다. 중앙190×277mm는 펀치·다이 접근을 위해 열려 있다.</p><div class="links"><a href="A4_holder_assembly.FCStd">FreeCAD 원본</a><a href="A4_holder_assembly.step">STEP</a><a href="A4_holder_print_pack.zip">출력·조립 자료 ZIP</a><a href="parameters.json">생성 치수</a></div><div class="note">실물 출력·끼움·고정력 시험 전인 자체 설계 시제품이다. 먼저 작은 맞춤 시험편을 출력한다. 아래 그림들은 같은 실제 CAD에서 뽑은 도면이다.</div>{image('01_assembly_isometric','종이를 숨긴 조립 모습. 보이는 부품은 모두 저장된 CAD 형상이다. 외부 성형 헤드는 포함되지 않는다.')}</header>{''.join(sections)}<footer>생성 근거: 이 폴더 build_report.json·verification.json. 체결품은 명목 M3 외형이며 실제 주문품의 규격 확인을 대신하지 않는다.</footer></main></html>'''
(OUT/'ASSEMBLY.html').write_text(body,encoding='utf-8')
(OUT/'START_HERE.txt').write_text('''A4 종이 고정틀 - 독립3D프린팅 시제품

먼저 ASSEMBLY.html을 열어 실제 CAD 조립 그림을 보세요.
전체244x332x6mm, A4명목210x297mm, 중앙창190x277mm.
프레임4개 + 연결 발4개 + 클램프4개 = 출력부품12개.
M3x20볼트8개, M3너트8개, 와셔8개는 보유품을 사용합니다.

1. FIT_FIRST_M3_coupon_print1.stl부터1개 출력해 볼트·너트 끼움을 확인합니다.
2. F01~F04각1개, S01연결 발4개, C01클램프4개를 출력합니다.
3. 파일은mm/100%입니다. 가장 큰 부품XY약121.8x165.8mm. 프린터·브림 여유를 확인합니다.
4. 틀 바깥 모서리의 식별점 1/2/3/4개로 BL/BR/TL/TR을 구분합니다.
5. 발 안에 너트2개씩 먼저 넣습니다. 네 이음새 아래 발을 받칩니다.
6. 아래쪽 왼쪽·위쪽 오른쪽·왼쪽 위쪽·오른쪽 아래쪽 볼트에만 클램프를 함께 답니다.
7. 네 클램프 볼트만 약4바퀴 풀고 클램프를1mm 들어 반시계90도 회전해 종이를 넣습니다.
8. 종이를 왼쪽·아래 턱에 가볍게 맞추고 클램프를 돌려 손으로 약하게 조입니다.

FreeCAD 원본: A4_holder_assembly.FCStd
STEP: A4_holder_assembly.step (종이 참조는 제외)
출력 STL: STL 폴더. 클램프는 이미 윗면이 바닥을 향하도록 배치되어 있습니다.
치수 변경: parameters.json을 수정하고 FreeCAD에서 원본을 연 뒤 Regenerate_A4_Holder.FCMacro를 실행합니다.
재생성이 끝나면 FCStd를 다시 엽니다. nominal_fasteners.py와 매크로·parameters.json은 같은 폴더에 보관합니다.
사용자 속성값만 바꿔도 자동 재생성되는 문서가 아닙니다.

실제 출력·고정력·PLA강도·모든 연속 운동·외부 헤드 장착은 미검증입니다.
이 틀은 종이를 고정하는 부품이며 솔레노이드나 상부 암형 다이를 고정·정렬한 완성 프린터가 아닙니다.
모델에서 볼트 끝은 최소1.5mm 발 바닥 위에 있습니다. 실물도 책상에 닿지 않는지 확인합니다.
''',encoding='utf-8')

with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe',headless=True)
    page=b.new_page(viewport={'width':1400,'height':1050})
    for source in sorted(DRAW.glob('*.svg')):
        page.set_content('<style>body{margin:0;background:white}svg{width:1400px;height:1000px;display:block;}</style>'+source.read_text(encoding='utf-8'))
        page.screenshot(path=str(source.with_suffix('.png')))
    page.goto((OUT/'ASSEMBLY.html').as_uri());page.evaluate('document.fonts.ready')
    page.wait_for_function('Array.from(document.images).every(i=>i.complete&&i.naturalWidth>0)')
    assert not page.evaluate('Array.from(document.images).some(i=>!i.complete||i.naturalWidth===0)')
    page.screenshot(path=str(OUT/'assembly_guide_preview.png'),full_page=True)
    b.close()

files=sorted(DRAW.glob('*.png'))
for start in range(0,len(files),6):
    canvas=Image.new('RGB',(1500,1080),'#dce5e9');d=ImageDraw.Draw(canvas)
    for j,p in enumerate(files[start:start+6]):
        im=Image.open(p).convert('RGB');im.thumbnail((500,480));x=(j%3)*500;y=(j//3)*540
        canvas.paste(im,(x,y+30));d.text((x+10,y+7),p.stem,fill='black')
    canvas.save(OUT/f'cad_views_{start//6+1}.jpg',quality=94)

SOURCE=OUT/'source';SOURCE.mkdir(exist_ok=True)
for name in ['build_a4_holder.py','verify_a4_holder.py','verify_a4_holder_macro.py','build_a4_holder_docs.py']:
    shutil.copy2(ROOT/'tools/freecad'/name,SOURCE/name)
(SOURCE/'README.txt').write_text('Repository source copies for inspection. Run the top-level portable FreeCAD macro to regenerate geometry. These command-line verification scripts use the original repository layout.\n',encoding='utf-8')
selected=[]
allowed={'.fcstd','.step','.json','.csv','.txt','.py','.fcmacro','.stl','.svg','.png','.jpg','.html'}
for path in OUT.rglob('*'):
    relative=path.relative_to(OUT)
    if path.is_file() and path.suffix.lower() in allowed and not any(part.startswith(('_','.')) for part in relative.parts):
        if path.name!='package_verification.json':selected.append(path)
archive=OUT/'A4_holder_print_pack.zip'
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for path in sorted(selected):z.write(path,str(path.relative_to(OUT)).replace('\\','/'))
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    assert all(not name.startswith('_') and not name.lower().endswith('.fcbak') for name in z.namelist())
    assert all(required in z.namelist() for required in ['ASSEMBLY.html','STL/FIT_FIRST_M3_coupon_print1.stl','A4_holder_assembly.FCStd','Regenerate_A4_Holder.FCMacro','nominal_fasteners.py'])
package={'archive':archive.name,'files':len(selected),'zip_CRC_verified':True,
    'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'native_sha256':v['native_sha256'],
    'excluded':'FreeCAD backups, Python caches and independent macro smoke-test working directory'}
(OUT/'package_verification.json').write_text(json.dumps(package,indent=2),encoding='utf-8')
print(json.dumps({'guide':str(OUT/'ASSEMBLY.html'),'PNG_previews':len(files),'CAD_nominal_collision_count':0,'package':package},ensure_ascii=False))
