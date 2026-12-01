"""Head-specific assembly review appendix, using the actual local CAD renders."""
from pathlib import Path
import csv
import html
import json
import shutil
from PIL import Image,ImageChops

ROOT=Path(__file__).resolve().parents[1]
CAD=ROOT/'output/freecad/head_revC'
OUT=ROOT/'output/head_revC'
ASSETS=OUT/'assets'
ASSETS.mkdir(parents=True,exist_ok=True)
report=json.loads((CAD/'review.json').read_text(encoding='utf-8'))
arrows=json.loads((CAD/'assembly_arrows.json').read_text(encoding='utf-8'))
with (CAD/'point_coordinates.csv').open(encoding='utf-8-sig',newline='') as f:
    points=list(csv.DictReader(f))
for p in (CAD/'views').glob('*.png'):shutil.copy2(p,ASSETS/p.name)
view_windows={}
head_focus={'02_head_no_envelopes.png','03_top.png',*[f'{i:02}_{name}.png' for i,name in [
    (15,'top_levers'),(16,'top_punches'),(17,'middle_punches'),(18,'lower_punches'),
    (19,'lower_guide'),(20,'bed_and_rails'),(21,'carrier_and_lower_link'),(22,'bridge_and_upper_link')]]}

def viewport(name):
    im=Image.open(ASSETS/name).convert('RGB');width,height=im.size
    if name in head_focus:
        r,g,b=im.split()
        blue=ImageChops.subtract(b,r).point(lambda p:255 if p>15 else 0)
        green=ImageChops.subtract(g,r).point(lambda p:255 if p>15 else 0)
        purple=ImageChops.multiply(ImageChops.subtract(r,g).point(lambda p:255 if p>20 else 0),ImageChops.subtract(b,g).point(lambda p:255 if p>20 else 0))
        bounds=ImageChops.lighter(ImageChops.lighter(blue,green),purple).getbbox()
        assert bounds,name
        x0,y0,x1,y1=bounds;dx,dy=x1-x0,y1-y0
        top=.20 if name.startswith(('16_','17_','18_','19_')) else .06
        x0=max(0,x0-dx*.08);x1=min(width,x1+dx*.08)
        y0=max(0,y0-dy*top);y1=min(height,y1+dy*.07)
    else:
        bounds=ImageChops.difference(im,Image.new('RGB',im.size,'white')).getbbox()
        assert bounds,name
        x0,y0,x1,y1=bounds;dx,dy=x1-x0,y1-y0
        x0=max(0,x0-dx*.05);x1=min(width,x1+dx*.05)
        y0=max(0,y0-dy*.05);y1=min(height,y1+dy*.05)
    view_windows[name]={'source_pixels':[width,height],'viewbox':[x0,y0,x1-x0,y1-y0],
        'operation':'SVG viewport only; original CAD PNG is unchanged','head_focus':name in head_focus}
    return width,height,view_windows[name]['viewbox']

def table(headers,rows):
    return '<table><thead><tr>'+''.join(f'<th>{v}</th>' for v in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{v}</td>' for v in row)+'</tr>' for row in rows)+'</tbody></table>'

def fig(name,caption,cls=''):
    width,height,window=viewport(name)
    marker='arr-'+name.replace('.','-')
    content=f'<svg viewBox="{" ".join(map(str,window))}" xmlns="http://www.w3.org/2000/svg">'
    if name in arrows:
        content+=f'<defs><marker id="{marker}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0 L10 5 L0 10 Z" fill="#125fa0"/></marker></defs>'
    content+=f'<image href="assets/{name}" x="0" y="0" width="{width}" height="{height}"/>'
    if name in arrows:
        for a in arrows[name]:
            x,y=a['start'];xx,yy=a['end']
            content+=f'<line x1="{x}" y1="{y}" x2="{xx}" y2="{yy}" stroke="white" stroke-width="18"/><line x1="{x}" y1="{y}" x2="{xx}" y2="{yy}" stroke="#125fa0" stroke-width="8" marker-end="url(#{marker})"/>'
    content+='</svg>'
    if name in head_focus:caption+=' 베이스 외곽은 확대 범위 밖이다.'
    return f'<figure class="{cls}">{content}<figcaption>{caption}</figcaption></figure>'

def pair(a,ac,b,bc):
    return '<div class="pair">'+fig(a,ac)+fig(b,bc)+'</div>'

def tray(items):
    return '<div class="tray">'+''.join(f'<span>{name} <b>{qty}</b></span>' for name,qty in items)+'</div>'

def steps(items):
    return '<ol>'+''.join(f'<li>{s}</li>' for s in items)+'</ol>'

def hold(text):
    return '<div class="hold"><b>제작 보류 조건</b> '+text+'</div>'

pages=[]
def page(code,title,content):pages.append((code,title,content))

page('C00','6점 헤드의 조립 구조 검토',
    '<p class="lead">Rev C · 실제 CAD 형상 · 추가 구매 부품을 넣지 않은 기구 제안</p>'+
    fig('02_head_no_envelopes.png','같은 FreeCAD 문서에서 뽑은 헤드 모습. 솔레노이드·롤러·볼트는 이 검토 모델에 포함되지 않았다.','large')+
    hold('이 부록은 프린터 전체의 제작 승인본이 아니다. 자체 설계한 부품의 공간과 조립 순서를 검토한 CAD다. 소재 가공·끼움·힘·열·자동 구동은 실물 시험 전이다.')+
    '<p>회로와 Uno 장착대는 <a href="../uno_revB/uno_assembly_book.html">Rev B 설명서</a>를 함께 본다. 이 부록의 파란 부품과 무게 지렛대는 보유 PLA로 만들려는 새 설계이며, 주문서에 완제품이 있다는 뜻이 아니다.</p>')

page('C01','점 번호와 좌표를 맞춘다',
    pair('03_top.png','위에서 본 전체. 읽는 면의 점 번호를 기준으로 한다.','24_lower_guide_close.png','실제 하부 가이드 CAD. 중앙 여섯 구멍과 외곽 네 구멍을 구분한다.')+
    table(['점 / 코일','읽는 면 X / Y (mm)','CAD X / Y (mm)','레버 높이 Z'],[
        [p['dot']+' / L'+p['dot'],f"{float(p['read_x']):.1f} / {float(p['read_y']):.1f}",f"{float(p['read_x']):.1f} / {float(p['cad_y']):.1f}",p['tier_z']] for p in points])+
    '<p>읽는 면에서 오른쪽이 +X, 아래쪽이 +Y다. 오른손 좌표계를 쓰는 CAD에는 Y 부호를 반대로 넣었다. 그림을 뒤집어 보면서 점 번호까지 바꾸지 않는다. 종이 아래 면은 CAD Z=0이다.</p>')

page('C02','펀치 여섯 개의 형상을 확인한다',
    tray([('Ø2 보유 환봉에서 가공할 H01~H06','6개')])+
    fig('06_six_punches.png','세 길이 그룹의 L형 펀치. 축소된 Ø1.5 구간이 두 가이드 안에서 움직이도록 제안했다.','medium')+
    table(['점 그룹','복귀 접점 높이','중심선 길이의 계산값','절단 승인'],[
        ['1·4','Z -24','약28.74mm씩','보류'],['2·5','Z -56','약60.74mm씩','보류'],['3·6','Z -88','약92.74mm씩','보류']])+
    '<p>중심선 길이 합은 약364.45mm이며, 5mm 가공 여유를 더해 올림한 검토용 길이 합은 396mm다. 주문서의 1m 환봉 길이 안에 들어간다는 계산일 뿐, 바로 자르라는 지시가 아니다.</p>'+
    hold('Ø2 스테인리스 봉을 중심선 R2로 굽히는 가공은 아직 검증되지 않았다. 중립축을 단순 가정한 바깥 섬유 변형률은 약50%다. 소재 상태·굽힘 방법·균열·끝단 연삭을 한 점에서 먼저 검증해야 한다.'))

page('C03','복귀 덮개는 분리해서 조립한다',
    tray([('점4 예시 J04','1'),('K04 덮개','1'),('H04 펀치','1'),('S04 부시','1')])+
    fig('12_removable_keeper.png','실제 점4 부품. 덮개를 위로 9mm 벌린 상태다. 파란 화살표는 같은 CAD 좌표에서 계산한 끼우는 방향이다.','large')+
    steps(['덮개를 분리한 상태에서 L형 발을 지렛대의 열린 포켓에 놓는 순서로 검토했다.','덮개 아래의 맞춤 턱과 지렛대의 턱을 맞춘 후 체결하는 구성이다.','덮개 고정은 M3x12와 포획 너트를 쓰는 제안이다. 이번 CAD에서는 볼트·너트·와셔 형상을 생략했다.'])+
    hold('포켓 높이2.4mm와 Ø2 발 사이에는 유격이 있다. 실제 복귀 위치와 돌출량은 스토퍼·유격·하중을 함께 시험해야 한다.'))

page('C04','윗행부터 펀치를 넣는다',
    tray([('F00 일체형 프레임','1'),('점1·4 지렛대/펀치/덮개/부시','각 2')])+
    pair('15_top_levers.png','① 윗행 지렛대와 부시를 먼저 배치. 나머지 행의 가동부는 숨겼다.','16_top_punches.png','② 점1·4의 L형 펀치와 덮개를 넣은 단계.')+
    steps(['그림의 프레임은 하나로 연결된 자체 설계 부품이다. 아직 출력 방향·지지대·강도·베이스 고정 상세는 승인 전이다.','실제 조립 검토 순서는 부시를 레버에 넣고 포크 사이에 놓은 뒤 M3 회전축을 끼우는 방식이다.','가이드 두 장은 아직 얹지 않는다. 펀치의 긴 축이 서 있는 중앙 영역을 비워 둔다.'])+
    hold('아래 행 레버를 모두 넣은 뒤 윗행 L형 발을 아래에서 올리면 다른 레버에 걸릴 수 있다. 행별 조립 순서를 유지해야 한다.'))

page('C05','가운데행, 아랫행 순서로 추가한다',
    pair('17_middle_punches.png','③ 점2·5를 추가. 이미 선 윗행 축은 중앙에 남는다.','18_lower_punches.png','④ 점3·6까지 추가. 여섯 축의 끝이 같은 종이 면을 향한다.')+
    table(['행','점','레버 접점 높이','문서와의 관계'],[['위','1·4','-24mm','Rev A의 층 제안 유지'],['가운데','2·5','-56mm','32mm 아래'],['아래','3·6','-88mm','64mm 아래']])+
    '<p>중앙에서 새 부품의 재료가 시작하는 경계는 |X|=3.3mm로 잡았다. Ø2 축들이 서로 2.4mm 간격에 놓일 때 명목 표면 간격은 0.4mm다. 구부러짐·편심·버·출력 오차는 이 명목값을 줄인다.</p>')

page('C06','두 가이드를 위에서 내려 끼운다',
    tray([('G01 하부 가이드','1'),('7mm 간격재','4'),('G02 받침·레일','1')])+
    pair('19_lower_guide.png','⑤ 하부 가이드와 간격재. 화살표는 위에서 내려가는 실제 조립 축.','20_bed_and_rails.png','⑥ 받침 겸 상부 가이드를 얹는다. 위쪽 면이 종이 아래 기준 Z=0.')+
    table(['부분','제안 치수 / 높이'],[['하부 가이드','50x60x3mm, Z -13~-10'],['간격재','높이7mm'],['상부 가이드','두께3mm, Z -3~0'],['중앙 구멍 / 펀치 목','Ø1.6 / Ø1.5mm, 지름 차0.1mm'],['가이드 구멍 사이 재료','명목0.8mm']])+
    hold('작은 구멍이 실제 출력에서 그대로 나오는지는 확인되지 않았다. 0.1mm 지름 차를 CAD에서 확보한 것과, 실제로 곧고 부드럽게 움직이는 것은 별도 검증이다.'))

page('C07','보유 너트로 균형 무게를 조정한다',
    tray([('무게 지렛대·통 W01/W02','2'),('덮개','2'),('부시','2'),('보유 여분 M3 너트','시험 후 결정')])+
    fig('23_counterbalance.png','녹색 지렛대의 폭6mm 원통 접촉부가 갈색 캐리어 옆 받침을 아래에서 민다. 그림의 무게통은 비어 있다.','medium')+
    '<p>다이 쪽 팔20mm, 무게 쪽 팔40mm다. 두 무게통으로 캐리어를 위쪽으로 받치는 힘을 만든다. 이 힘이 캐리어 무게와 실제 마찰을 이길 때 양쪽 스토퍼에 머무를 수 있다. 무게통·지렛대 자체 무게도 작용한다.</p>'+
    steps(['실물 시험에서는 무게를 양쪽에 조금씩 대칭으로 추가하고, 링크를 분리한 상태에서 캐리어가 전체 이동 구간에서 올라오는지 확인한다.','열림과 닫힘 모두 스토퍼에 머무르는지 반복 확인한다. 닫기 솔레노이드가 중심선을 넘길 수 있는 힘도 별도로 확인한다.','무게통 덮개와 내용물을 고정한 뒤 시험한다. 너트 수를 임의의 고정값으로 미리 지정하지 않았다.'])+
    hold('균형과 유지 시험은 아직 안 했다. 이 설계를 추가했다고 자동 운전이 승인된 것은 아니다.'))

page('C08','다이의 닫힘·열림 높이를 비교한다',
    pair('27_toggle_closed_close.png','닫힘: 무릎 X=+0.6. 링크 중심 간 길이는 위·아래 각각15mm.','28_toggle_open_close.png','열림: 무릎 X=-5.0. 같은 실제 CAD 부품을 이동한 모습.')+
    table(['상태','다이의 높이 변화','이 검토의 의미'],[['닫힘','0mm','종이 두께를0.2mm로 가정'],['중심선 통과','약-0.024mm','닫힘보다 잠깐 더 내려감'],['열림','약+1.692mm','실제 간극은 종이·돌출점 높이 실측 후 판정']])+
    '<p>닫힘 스토퍼는 펀치가 올려 미는 반력을 받는 방향이다. 열림 유지는 앞장의 균형 무게 조건에 의존한다. 실제 코일과 연결하는 자동 개폐 링크, 센서, 전원 차단 시 상태는 아직 검증 전이다.</p>')

page('C09','캐리어 다음에 위쪽 브리지를 올린다',
    pair('21_carrier_and_lower_link.png','⑦ 무게 지렛대를 먼저 넣고 캐리어를 레일 위에서 내린다. 아래쪽 링크는 캐리어에 먼저 연결하는 순서.','22_bridge_and_upper_link.png','⑧ 위쪽 링크를 브리지에 먼저 넣고, 브리지·링크 조립품을 내려 무릎 축을 연결하는 순서.')+
    steps(['무게 지렛대와 부시는 캐리어가 없는 상태에서 위에서 내리는 경로로 검토했다. 캐리어를 먼저 넣으면 접촉 돌기가 받침을 통과할 수 없다.','상부 링크는 브리지를 설치하기 전에 아래에서 끼우는 순서다. 설치 후 옆으로 밀어 넣는 것으로 가정하지 않는다.','브리지·상부 링크를 내려 두 링크의 무릎 구멍을 맞춘다.'])+
    hold('이번 검사에는 볼트·너트 삽입과 렌치 공간이 포함되지 않았다. 이 단계는 실제 공구를 포함한 조립 승인 전이다.'))

page('C10','어디까지 검사했는지 확인한다',
    table(['검사','결과','범위'],[
        ['CAD 형상','유효','실제 BRep 솔리드'],['저장 파일 재열기','42개 솔리드','별도 FreeCAD 프로세스의 FCStd·STEP 검사'],['정지 자세 겹침',str(len(report['static_overlaps']))+'건','모델에 포함한 부품'],
        ['펀치·지렛대',str(report['motion_pose_count'])+'자세 / 겹침 '+str(len(report['motion_overlaps']))+'건','한 번에 한 점, 다른 점은 명목 복귀 위치'],
        ['다이·무게 지렛대',str(report['toggle_pose_count'])+'자세 / 겹침 '+str(len(report['toggle_overlaps']))+'건','중심선 통과 포함'],
        ['위·아래 삽입 경로',str(report['insertion_sample_count'])+'위치 / 겹침 '+str(len(report['insertion_overlaps']))+'건','지정한 부분 조립 순서'],
        ['펀치 사이 최소 간격',f"{min(v['surface_gap_mm'] for v in report['punch_pair_surface_gaps']):.3f}mm",'명목 정지 CAD'],
        ['자동 출력 실물 시험','미수행','통과 아님']])+
    '<p>각도나 경로의 모든 연속 위치를 수학적으로 증명한 검사는 아니다. 베어링 유격, 탄성 변형, 마찰, 제조 오차, 전기 응답은 포함하지 않았다. 간섭이 없는 CAD를 곧바로 출력·작동 보증으로 읽지 않는다.</p>'+
    '<p>상세 데이터: <a href="../freecad/head_revC/review.json">검토 기록</a>, <a href="../freecad/head_revC/motion_samples.csv">운동 자세별 수치</a>, <a href="../freecad/head_revC/point_coordinates.csv">좌표표</a>.</p>')

page('C11','전체 프린터 제작까지 남은 항목',
    table(['항목','현재 상태 / 다음에 필요한 근거'],[
        ['Uno·USB','실제 보유 미확인'],['솔레노이드 설치','판매처 치수 상충. 실물 몸통·포크·구멍·스프링·힘 확인 필요'],
        ['SUS 펀치','소재·작은 굽힘 반경·목 가공·성형력·복귀 시험 필요'],['무게 균형','실제 질량·마찰·너트 수·양쪽 정지 유지 미검증'],
        ['회전축·체결·공구','이번 모델에 형상 미포함. 전체 간섭 검사 아님'],['종이 이송','롤러 치수·축·커플러 미확인. Rev A의 X+40 위치를 그대로 결합하면 안 됨'],
        ['IRF520','5V 신호에서 코일 전압·전류·열을 실제 측정해야 함'],['원점·자동 개폐','센서가 주문서에 없음. SRS와의 차이 및 동작 상태 확인 미해결']])+
    f'<p>이번 헤드 운동 범위의 +X 끝은 약 {report["head_swept_max_x_mm"]:.1f}mm다. 이송부는 이 공간과 여유를 확보한 뒤 롤러 실측값으로 배치한다. 부품 치수가 없는 상태에서 최종 베이스 구멍이나 커플러를 확정하지 않는다.</p>'+
    hold('전체 프린터 조립 완료가 아니다. 이 Rev C에는 제작용 STL을 배포하지 않았다. 형상 검토 원본과 수치만 제공한다.')+
    '<p class="sources">근거: 프로젝트 SRS의 6점·2:1 지렛대·순차 구동 요구, 주문서의 Ø2 환봉·PLA·합판·M3 체결품, 기존 Rev A D20의 배치 제안. 부품 형상·공차·균형 무게는 이 검토에서 새로 제안한 값이며 판매처 실측값이 아니다. 형상과 이미지 생성은 이 PC의 로컬 FreeCAD MCP에서 수행했다.</p>')

css='''
@page{size:A4;margin:0}*{box-sizing:border-box}body{margin:0;background:#dce3e8;color:#172b38;font-family:"Malgun Gothic",Arial,sans-serif;word-break:keep-all}.sheet{width:210mm;height:297mm;background:white;padding:12mm 13mm 14mm;margin:8mm auto;position:relative;overflow:hidden;break-after:page}.sheet:last-child{break-after:auto}.header{display:flex;gap:14px;align-items:center;border-bottom:2px solid #176979;margin-bottom:12px;padding-bottom:9px}.num{font:700 32px Arial;color:#176979;min-width:72px}h1{margin:0;font-size:21px;line-height:1.35}.status{font-size:10px;color:#986027;margin-top:5px}.content{font-size:12px;line-height:1.65}p{font-size:12px;line-height:1.65;margin:9px 0}.lead{font-size:15px;font-weight:700}figure{margin:7px 0 10px}figure img,figure svg{display:block;width:100%;height:100mm;object-fit:contain}.large img,.large svg{height:137mm}.medium img,.medium svg{height:109mm}.pair{display:grid;grid-template-columns:1fr 1fr;gap:12px}.pair figure img,.pair figure svg{height:104mm}figcaption{font-size:10px;line-height:1.55;color:#4c6069;margin-top:5px}table{border-collapse:collapse;width:100%;font-size:11px;line-height:1.5;margin:10px 0}th,td{border:1px solid #bfccd3;padding:7px;vertical-align:top}th{background:#e5eff4;text-align:left}tr:nth-child(even){background:#f8fafb}.tray{display:flex;gap:7px;flex-wrap:wrap;background:#edf3f7;padding:9px;margin-bottom:10px}.tray span{background:white;border:1px solid #b9cbd4;padding:6px 8px;font-size:11px}.tray b{color:#176979;margin-left:9px}ol{padding-left:24px;margin:10px 0}li{padding:3px 0 6px 5px;font-size:12px}.hold{background:#fff1df;border-left:4px solid #b66729;padding:10px 12px;font-size:11px;margin:11px 0}.hold b{display:block;margin-bottom:3px}.footer{position:absolute;left:13mm;right:13mm;bottom:7mm;border-top:1px solid #b9c7ce;padding-top:5px;font-size:9px;color:#5f6b72;display:flex;justify-content:space-between}.sources{font-size:10px}a{color:#165ca0}.screenbar{padding:14px;text-align:center;background:#173e52;color:white;font-size:13px}.screenbar a{color:white}@media print{body{background:white}.screenbar{display:none}.sheet{margin:0}}
'''
body=''.join(f'<section class="sheet" id="{code}"><div class="header"><div class="num">{code}</div><div><h1>{title}</h1><div class="status">실물 미검증 · 조립 순서 검토 · 제작 보류</div></div></div><main class="content">{content}</main><div class="footer"><span>6점 헤드 Rev C · 볼트·실물 공차·하중 시험 미포함</span><span>{i} / {len(pages)}</span></div></section>' for i,(code,title,content) in enumerate(pages,1))
(OUT/'head_assembly_review.html').write_text('<!doctype html><html lang="ko"><meta charset="utf-8"><title>6점 헤드 조립 검토 Rev C</title><style>'+css+'</style><div class="screenbar">이 문서는 제작 승인 전의 CAD 검토 부록입니다. <a href="../uno_revB/uno_assembly_book.html">회로·Uno 설명서 열기</a></div>'+body+'</html>',encoding='utf-8')
(OUT/'pages.json').write_text(json.dumps([{'code':c,'title':t} for c,t,_ in pages],ensure_ascii=False,indent=2),encoding='utf-8')
(OUT/'view_windows.json').write_text(json.dumps(view_windows,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'pages':len(pages),'html':str(OUT/'head_assembly_review.html')},ensure_ascii=False))
