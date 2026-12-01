"""Novice assembly review chapter; drawings come from the saved FreeCAD BReps.

The PDF build merges this chapter with the unchanged electrical/Uno RevB book.
No physical verification or complete-printer fabrication release is implied.
"""
from pathlib import Path
from collections import Counter
import csv,html,json

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/head_revD';ASSETS=OUT/'assets'
CAD=ROOT/'output/freecad/head_revD'
OUT.mkdir(exist_ok=True)
r=json.loads((CAD/'build_review.json').read_text(encoding='utf-8'))
v=json.loads((CAD/'validation.json').read_text(encoding='utf-8'))
with (CAD/'point_coordinates.csv').open(encoding='utf-8-sig',newline='') as f:coords=list(csv.DictReader(f))
groups=r['fastener_groups']
counts=Counter(f'M3x{g["length"]}' for g in groups)
counts['M3 nut']=len(groups)
counts['M3 washer']=sum(1+(g['far_washer'] is not None) for g in groups)
assert counts=={'M3x20':23,'M3x12':12,'M3 nut':35,'M3 washer':50}

def table(headers,rows):
    return '<table><thead><tr>'+''.join(f'<th>{s}</th>' for s in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{s}</td>' for s in row)+'</tr>' for row in rows)+'</tbody></table>'
def tray(items):return '<div class="tray">'+''.join(f'<span>{name} <b>{qty}</b></span>' for name,qty in items)+'</div>'
def steps(items):return '<ol>'+''.join(f'<li>{s}</li>' for s in items)+'</ol>'
def hold(s):return '<div class="hold"><b>여기서는 진행을 멈춘다</b>'+s+'</div>'
def check(s):return '<div class="check"><b>다음 단계로 가기 전 확인</b>'+s+'</div>'
def fig(name,caption,cls=''):
    assert (ASSETS/(name+'.svg')).is_file(),name
    return f'<figure class="{cls}"><img src="assets/{name}.svg" alt="{html.escape(caption)}"><figcaption>{caption}</figcaption></figure>'
def pair(a,ac,b,bc):return '<div class="pair">'+fig(a,ac)+fig(b,bc)+'</div>'

# Dimensioned plan uses exactly the eight hole centers already present in B00.
parts=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="-45 -35 470 300"><rect x="0" y="0" width="380" height="220" fill="#fff" stroke="#243c48" stroke-width="1.3"/>']
for g in groups:
    if not g['id'].startswith(('FM','FT')):continue
    x=g['origin'][0]+150;y=220-(g['origin'][1]+110)
    parts.append(f'<circle cx="{x}" cy="{y}" r="1.7" fill="none" stroke="#1a586b" stroke-width=".8"/><path d="M{x-4} {y}h8 M{x} {y-4}v8" stroke="#1a586b" stroke-width=".5"/>')
    dx=8 if x<300 else -8;anchor='start' if dx>0 else 'end'
    dy=12 if y<20 else -7
    parts.append(f'<text x="{x+dx}" y="{y+dy}" text-anchor="{anchor}" font-size="8" fill="#15576e">{g["id"]}</text>')
parts+=['<path d="M0 -7V-21 M380 -7V-21 M0 -15H380 M-7 0H-24 M-7 220H-24 M-17 0V220" fill="none" stroke="#15576e"/>',
 '<text x="190" y="-20" text-anchor="middle" font-size="10">380 mm</text>',
 '<text x="-24" y="110" text-anchor="middle" transform="rotate(-90 -24 110)" font-size="10">220 mm</text>',
 '<circle cx="0" cy="220" r="2" fill="#c46a22"/><path d="M0 220h45 M0 220v-35" stroke="#c46a22" fill="none"/>',
 '<text x="47" y="225" font-size="8">+X</text><text x="-2" y="181" font-size="8">+Y</text>',
 '<text x="0" y="244" font-size="9">Origin (0,0) at lower-left. Thickness 6 mm. All 8 bores: nominal 3.4 mm.</text>',
 '<text x="0" y="260" font-size="9" fill="#a45320">REVIEW ONLY / NOT A DRILL TEMPLATE / NOT TO SCALE</text></svg>']
(ASSETS/'20_base_dimensions.svg').write_text(''.join(parts),encoding='utf-8')

pages=[]
def page(code,title,content):pages.append((code,title,content))

page('D00','초보자를 위한 조립 검토 설명서',
 '<p class="lead">보유 부품 우선 · 무료 로컬 FreeCAD · 회로와 기구를 한 권에</p>'+
 fig('19_full','자체 설계 헤드와 베이스의 실제 CAD 투영도. 솔레노이드·모터·롤러·전선은 이 기구 그림에 포함되지 않았다.','hero')+
 hold('현재는 프린터 전체 제작 승인본이 아니다. 사용자가 지금 실물을 확인할 수 없으므로 솔레노이드 장착구멍, 롤러 결합부, 실제 성형력·전류를 확정하지 않았다. 모르는 치수를 임의로 넣어 완성품처럼 그리지 않았다.')+
 '<p>이 앞부분은 <b>기구 Rev D</b>이며 이전 헤드 Rev C를 대체한다. 뒤의 36쪽은 <b>회로·Uno 장착대 Rev B</b>다. Rev B 뒤쪽의 기구 진행상태는 이 앞부분을 우선해서 읽는다.</p>')

page('D01','먼저 읽는 법과 작업 순서를 익힌다',
 table(['표시','뜻 / 따라 할 행동'],[
 ['파란 화살표','부품이 들어가는 방향. 화살표를 그리려고 부품 형상을 바꾸지 않았다.'],
 ['검은 실선','저장된 CAD 부품을 투영한 보이는 윤곽. 나사산의 나선·모따기는 생략한 명목 형상이다.'],
 ['점을 찍은 가는 선','부품 이름을 가리키는 선. 끝의 작은 점이 가리키는 위치다.'],
 ['분해도','부품을 알아보기 좋게 실제 삽입 축으로 벌린 모습. 그림의 틈을 남긴 채 조립하지 않는다.'],
 ['일부만 표시','같은 CAD를 잘라 확대한 그림. 잘린 면을 새로 톱질하라는 뜻이 아니다.'],
 ['제작 보류','설계 검토 단계. 이 조건이 해결되기 전에는 해당 부품을 가공·통전하지 않는다.']])+
 steps(['D02~D04에서 부품과 이름을 구분한다. <b>CAD 이름과 부품 번호를 종이에 적고</b> 그 번호로 부품통을 나눠 둔다. 실제 부품에 번호가 새겨져 있다고 가정하지 않는다.','D05~D20은 치수와 가공법을 검증한 뒤 사용할 기구 조립 순서다. 지금은 그림을 대조하며 검토한다.','배선은 뒤의 회로·Uno 편 04~20을 순서대로 따른다. 기구가 없을 때 코일을 임의로 켜지 않는다.','모르는 항목에는 물음표를 그대로 남긴다. 실제 볼트나 부품이 그림과 다르면 다음 단계로 넘어가지 않는다.'])+
 '<div class="check"><b>이 책의 약속</b>새로 제안한 PLA 부품은 자체 설계라고 표시했다. 주문서에 그 완제품이 들어 있다는 뜻이 아니다. 가공 도구 보유도 확인 전이다. 새 부품 구매를 전제로 설계를 진행하지 않았다.</div>')

page('D02','볼트·너트·와셔를 구분한다',
 fig('01_fasteners','왼쪽부터 M3x20, M3x12, M3 너트, M3 와셔. 실제 CAD 체결품을 같은 방향으로 재배치했다.','medium')+
 table(['부품','뜻 / 확인하는 방법'],[
 ['M3x20 / M3x12','M3는 나사 바깥지름 약3mm, 뒤 숫자는 <b>머리 아래 면부터 끝까지</b>의 길이다. 머리 높이를 더해 재지 않는다.'],
 ['육각 구멍 머리','명목 머리 Ø5.5, 높이3mm, 육각렌치 AF2.5mm로 모델링했다. 실물 렌치와 볼트가 맞는지 확인한다.'],
 ['M3 너트','평행한 두 면 사이(AF) 명목5.5, 높이2.4mm. 여기의 육각 포켓은 자체 제안 AF6mm다.'],
 ['M3 와셔','평평한 고리. 명목 안지름3.2, 바깥지름7, 두께0.5mm다. 너트와 바꿔 쓰지 않는다.']])+
 check('같은 통에 든 볼트라도 길이별로 구분한다. 이 수치는 표준 형상의 공간 검사값이며 실제 주문품의 규격·재질·강도를 확인한 결과가 아니다.')+
 '<p>공구 공간 검사에는 직선 육각축 25mm와 외경10mm·길이20mm의 관통 소켓 공간을 사용했다. 손잡이·손·책상은 모델에 없다. 실제 공구가 그 공간에 들어가는지는 따로 확인한다.</p>')

page('D03','이번 헤드에 쓰는 체결품 수량',
 table(['체결 위치','볼트 / 개수','너트','와셔'],[
 ['P1~P6 지렛대 회전축','M3x20 / 6','6','12'],['K1~K6 복귀 덮개','M3x12 / 6','6','6'],
 ['G1~G4 가이드 묶음','M3x20 / 4','4','4'],['BR1·BR2 윗브리지','M3x12 / 2','2','2'],
 ['CW1·CW2 무게 지렛대 축','M3x20 / 2','2','4'],['WC1A/B·WC2A/B 무게통 덮개','M3x12 / 4','4','4'],
 ['TA·TB·TK 토글 세 축','M3x20 / 3','3','6'],['FM1~FM4 프레임-합판','M3x20 / 4','4','8'],
 ['FT1~FT4 바닥 발','M3x20 / 4','4','4'],['헤드 합계','20mm: 23 / 12mm: 12','35','50']])+
 table(['품목','주문서 수량','헤드 + Uno 배정','아직 배정하지 않은 수량'],[
 ['M3x20','39','23 + 3 = 26','13'],['M3x12','108','12 + 0 = 12','96'],
 ['M3 너트','210','35 + 3 = 38','172'],['M3 와셔','150','50 + 3 = 53','97'],['M3x8','59','0','59']])+
 '<p>수량은 원본 주문서 기준이며 실물 재고를 센 결과가 아니다. 무게통에 넣을 여분 너트, 솔레노이드·이송부 고정부의 체결품은 아직 배정하지 않았다. 따라서 남은 수량만 보고 프린터 전체 재료가 충분하다고 판정하지 않는다.</p>')

page('D04','기구 부품 이름과 개수를 맞춘다',
 table(['CAD 이름 / 이 책 이름','개수','출처·재료 / 주의'],[
 ['B00 헤드 베이스','1','보유 합판에서380x220x6 제안. 실제 두께 확인 전'],
 ['B01~B04 헤드 바닥 발','4','자체 PLA, 높이15mm. Uno 편의 같은 이름 발과 다른 부품'],
 ['F00 일체형 프레임','1','자체 PLA. 출력 방식·강도·장비 적합성 미검증'],
 ['J01~J06 / K01~K06','각6','자체 PLA 지렛대 / 분리형 복귀 덮개'],
 ['S01~S06 회전축 부시','6','자체 PLA Ø6, 길이8.4. Uno 간격재와 혼용 금지'],
 ['H01~H06 L형 펀치','6','보유 Ø2 SUS봉을 가공하는 제안. 목 Ø1.5, 굽힘 가공 보류'],
 ['G01 / G02','각1','자체 하부 가이드 / 종이 받침·레일 일체형 부품'],
 ['G03~G06 간격재','4','자체 PLA, 길이7'],['D01 / F01','각1','자체 가동 다이 캐리어 / 토글 브리지·스토퍼'],
 ['T01 / T02 / TS_A·TS_B·TS_K','1 / 1 / 각1','자체 링크2개, 축 부시3개'],
 ['W01·W02 지렛대 / 덮개 / 부시','각2','자체 PLA, 빈 무게통을 모델링'],
 ['명목 볼트·너트·와셔','120','앞쪽 수량표 기준. 나사산 나선 생략']])+
 '<p><b>기구49개 + 체결품120개 = CAD169개 단일 솔리드</b>다. 자체 기구 중 합판1개, SUS 펀치6개 외의42개는 PLA 제안이다. 너트 받침 도구는 조립 보조물이라 이169개에 포함하지 않았다.</p>'+
 hold('이름이 같아도 <b>head_revD</b> 폴더의 부품과 <b>uno_revB</b> 폴더의 부품은 서로 다른 부품이다. 폴더와 치수를 함께 적어 분류한다. 전체 프린터용 STL은 아직 배포하지 않는다.'))

page('D05','베이스 구멍은 좌표로 검토한다',
 fig('20_base_dimensions','위에서 본 좌표도. 왼쪽 아래를 (0,0)으로 정한 베이스 로컬 좌표이며 CAD 전역 좌표와 다르다. 축척 아님.','short')+
 table(['구멍','왼쪽에서 X (mm)','아래쪽에서 Y (mm)'],[
 [g['id'],f"{g['origin'][0]+150:.0f}",f"{g['origin'][1]+110:.0f}"] for g in groups if g['id'].startswith(('FM','FT'))])+
 '<p>외곽은380x220, 두께6mm 제안이며 여덟 구멍은 명목 Ø3.4mm다. 주문서400x600 합판 안에는 이 판과 Uno용100x80 판의 면적이 들어간다. 절단 폭·가장자리 손상·실제 남은 재료는 확인 전이다.</p>'+
 hold('롤러·모터·솔레노이드 장착이 확정되지 않았으므로 <b>지금 이 종이를 붙여 합판을 자르거나 뚫지 않는다.</b> 이 도면은1:1 천공 종이가 아니다. 최종 배치와 가공 도구를 확인한 뒤 좌표를 검증한다.'))

page('D06','바닥 발에는 너트를 먼저 넣는다',
 tray([('헤드 발15mm','4'),('M3 너트','4'),('M3x20','4'),('와셔','4')])+
 pair('15_foot','① 발 윗면의 육각 포켓에 너트를 먼저 넣는다.','16_base_foot','② 합판 아래에 발을 대고 위에서 와셔·볼트를 넣는다. 합판 모서리만 확대했다.')+
 steps(['실제 발을 만들 수 있다고 확인된 뒤, 포켓이 위로 향하게 놓고 M3 너트를 평평하게 넣는다. 기울거나 튀어나오면 멈춘다.','FT1~FT4 구멍 아래에 발을 하나씩 받친다. 위에서 <b>볼트 → 와셔 → 합판 → 발 안 너트</b> 순서로 맞춘다.','손으로 나사산을 먼저 물린 뒤 렌치로 조금씩 조인다. 발이 찌그러지거나 합판이 휘도록 조이지 않는다.'])+
 check('모델에서 볼트 끝은 발 바닥보다1.5mm 위에 있다. 실제 두께·볼트·너트가 다르면 끝이 책상에 닿을 수 있다. 밑면을 확인한다.'))

page('D07','프레임을 합판에 고정한다',
 tray([('F00 프레임','1'),('M3x20','4'),('너트','4'),('와셔','8')])+
 fig('17_base_frame','FM1 예시: 볼트·와셔 → 프레임 바닥3mm → 합판6mm → 와셔·너트. 같은 CAD의 한 귀퉁이만 표시했다.','medium')+
 steps(['프레임 네 구멍을 FM1~FM4에 맞춘다. 한 귀퉁이만 먼저 세게 조이지 않는다.','각 볼트 머리 아래 와셔1개를 두고 위에서 끼운다. 합판 아래에도 와셔1개를 대고 너트를 손으로 물린다.','대각선 순서로 조금씩 조인다. 프레임이 흔들리지 않으며 바닥이 휘지 않는 상태에서 멈춘다.','실제 아래 너트에 공구를 넣을 공간이 있는지 확인한다. 이 CAD는 외경10mm 소켓 공간을 검사했다.'])+
 hold('일체형 프레임의 적층 방향·받침 제거·치수·강도 검증 전에는 전체 출력을 승인하지 않는다. PLA의 조임 토크를 검증하지 않았으므로 숫자 토크를 임의로 지정하지 않았다.'))

page('D08','지렛대에는 부시부터 끼운다',
 tray([('J04 예시 지렛대','1'),('S04 부시8.4mm','1'),('M3x20','1'),('너트','1'),('와셔','2')])+
 pair('02_sleeve','① S04를 J04의 큰 원형 구멍에 넣는다.','03_pivot','② 프레임 귀 사이에 둔 뒤 축 볼트를 끼운다. 프레임·지렛대 일부만 표시했다.')+
 steps(['지렛대의 큰 회전 구멍 Ø6.1에 부시 Ø6을 넣는다. 작은 구멍은 솔레노이드 연결 후보이며 회전축 구멍이 아니다.','부시와 프레임 두 귀의 구멍을 같은 축으로 맞춘다. <b>볼트 → 와셔 → 프레임 귀 → 부시 → 반대 귀 → 와셔 → 너트</b> 순서다.','부시 길이8.4가 지렛대 폭8보다 길게 제안되어 볼트 조임력이 부시를 지나가게 했다. 지렛대 옆면을 압착해 고정하는 조립이 아니다.'])+
 check('손으로 지렛대를 조금 움직였을 때 걸림이 없어야 한다. 억지로 너트를 풀어 흔들리는 축을 만드는 것으로 맞춤 문제를 덮지 않는다. 실제 출력 공차와 마찰은 별도 시험이다.'))

page('D09','L형 발을 넣고 복귀 덮개를 닫는다',
 tray([('H04 / J04 / K04','각1'),('M3x12','1'),('와셔 / 너트','각1')])+
 fig('04_keeper','점4 예시. 펀치의 위쪽 긴 축은 생략했다. 덮개는9mm, 볼트는15mm 위로 벌려 보였다. 아래 너트부터 준비한다.','medium')+
 steps(['덮개 K04가 열린 상태에서 H04의 L형 발을 J04의 열린 포켓에 눕힌다. 긴 축은 종이 면을 향해 위로 선다.','덮개의 두 맞춤 턱을 지렛대 턱과 맞춘다. 발이 포켓 밖으로 나가지 않게 한다.','다음 장처럼 너트를 아래에서 받친 뒤 <b>M3x12 → 와셔 → 덮개 → 지렛대 → 너트</b> 순서로 끼운다.','덮개가 들뜨지 않게 조이되 펀치 발을 찌그러뜨리거나 포켓을 압착하지 않는다.'])+
 hold('SUS Ø2봉을 중심선 R2로 굽히고 Ø1.5 목을 만드는 가공은 검증 전이다. 실제 재료 상태·균열·직진도·가공장비·성형력·복귀를 한 점에서 먼저 검증해야 한다. 여섯 개를 먼저 잘라 만들지 않는다.'))

page('D10','작은 너트는 받침 도구로 먼저 넣는다',
 pair('05b_fork_only','① PLA 받침 위에 너트를 놓은 모습. 지렛대는 숨겨 위치를 보였다.','05_nut_fork','② 아래에서 올려 포켓에 넣은 상태. 지렛대 밑면을 바라본 그림이다.')+
 steps(['도구의 U자 틈 위에 M3 너트를 평평하게 놓는다. 도구는 두께2mm이고 볼트 통로3.4mm를 열어 두었다.','지렛대와 프레임 받침 사이7mm 공간으로 도구를 넣고, 너트를 아래쪽 육각 포켓에 올린다. 도구가 너트를 받치도록 유지한다.','위의 볼트를 손으로 몇 바퀴 돌려 나사산이 바르게 물리는지 확인한다. 힘으로 밀어 넣지 않는다.','너트가 볼트에 물리면 도구를 <b>지렛대 바깥쪽</b>으로 빼낸다. U자 틈이 볼트를 지나도록 되어 있다. 도구를 기계 안에 남기지 않는다.'])+
 check('점1~6에서 너트 올리기와 도구 빼기54개 위치를 검사했다. 실제 손과 공구 손잡이 공간, 출력 뒤틀림은 검증 전이다.')+
 '<p>보조 도구만 <b>FIT_CHECK_STL/nut_loading_fork_print1.stl</b>로 제공한다. 낮은 하중에서 너트를 놓는 맞춤 시험용이며, 너트를 세게 조이는 렌치로 쓰지 않는다. 실제 너트가 받쳐지는지 먼저 확인한다.</p>')

page('D11','윗행을 먼저, 가운데행을 다음에 넣는다',
 pair('06_row1','① 점1·4를 조립한 상태. 가이드와 윗기구는 아직 없다.','06_row2','② 점2·5를 더한 상태. 가운데 지렛대가 더 길다.')+
 table(['행','점 번호','접점 높이 Z','출력 팔 / 입력 팔'],[
 ['위','1·4','-24mm','20 / 40mm'],['가운데','2·5','-56mm','40 / 80mm'],['아래','3·6','-88mm','20 / 40mm']])+
 steps(['D08~D10의 회전축·펀치·덮개 순서를 <b>점1, 점4</b>에 먼저 적용한다. 윗행 펀치를 아래에서 끼울 중앙 공간을 확보한다.','그다음 <b>점2, 점5</b>를 조립한다. 가운데 지렛대는 볼트·공구 공간을 확보하려고 Rev C보다 길게 바꿨다. 다른 행 부품과 바꾸지 않는다.','모든 행에서 입력 팔은 출력 팔의2배다. 실제 솔레노이드 연결은 아직 설계 보류이며 지렛대 끝을 임의로 묶지 않는다.']))

page('D12','아랫행을 넣고 여섯 축을 확인한다',
 fig('06_row3','③ 점3·6까지 조립한 상태. 여섯 펀치의 윗끝은 같은 종이 기준면을 향한다.','short')+
 table(['점','읽는 면 X / Y','CAD X / Y','접점 Z'],[
 [p['dot'],f"{float(p['read_x']):.1f} / {float(p['read_y']):.1f}",f"{float(p['read_x']):.1f} / {float(p['cad_y']):.1f}",p['tier_z']] for p in coords])+
 '<p>단위mm. 읽는 면은 오른쪽 +X, 아래쪽 +Y다. CAD는 위에서 볼 때 위쪽 +Y여서 Y 부호를 반대로 썼다. 그림을 뒤집었다고 점 번호를 다시 바꾸지 않는다. 종이 아래 면은 CAD Z=0, 명목 복귀 끝은Z=-0.2다.</p>'+
 check('점3·6을 마지막으로 넣는다. 중앙 Ø2봉의 명목 표면 간격은0.4mm뿐이다. 휨·버·편심이 있으면 충돌할 수 있다. 실제 간격과 복귀 위치를 확인하기 전 가이드를 힘으로 누르지 않는다.'))

page('D13','가이드 너트를 먼저 넣고 층을 쌓는다',
 tray([('가이드 너트','4'),('G01','1'),('7mm 간격재','4'),('G02','1'),('M3x20 / 와셔','각4')])+
 fig('07_guide_corner','G3 모서리 한 곳의 실제 CAD를 확대했다. 아래부터 프레임 받침 → G01 → 간격재7 → G02. 판과 간격재는 위로 벌렸고 볼트는 최종 높이로 표시했다.','medium')+
 steps(['가이드 판을 덮기 전에 F00 네 받침의 옆 창으로 M3 너트를 넣는다. 육각 포켓과 위 구멍이 맞도록 한다.','G01의 중앙 여섯 구멍을 펀치 목에 맞춰 위에서 천천히 내린다. 네 모서리 구멍은 프레임 받침 위에 맞춘다.','G03~G06 간격재를 하나씩 올린다. G02를 위에서 내린다. 자세한 전체 모습은 다음 장을 본다.','네 M3x20 머리 아래 와셔1개씩 놓고 위에서 끼워 포획 너트에 물린다. 네 곳을 번갈아 조금씩 조인다.'])+
 check('간격재는 7mm다. Uno 편의5mm 간격재와 혼용하지 않는다. 작은 중앙 구멍에 볼트를 넣지 않는다.'))

page('D14','가이드는 평행하고 펀치는 자유로워야 한다',
 fig('08_guides','G02를17mm 위로 들어 올린 모습. 네 간격재와 중앙 여섯 구멍을 같은 실제 CAD에서 확인할 수 있다.','medium')+
 table(['부분','제안 치수·높이'],[['G01 하부 가이드','50x96x3, Z -13~-10'],['G03~G06','높이7, 구멍 Ø3.4'],['G02 상부 가이드','판 두께3, Z -3~0, 두 레일 일체형'],['중앙 구멍 / 펀치 목','Ø1.6 / Ø1.5, 명목 지름 차0.1'],['판 지지 중심','X ±18 / Y ±38']])+
 check('두 판이 평행하고 한쪽 모서리가 들리지 않아야 한다. 실제 펀치가 걸리지 않고 돌아오는지 한 점씩 확인한다. 구멍 지름 차0.1mm를 CAD에 넣은 것은 실제 끼움 합격을 뜻하지 않는다.')+
 hold('Rev C의50x60 판이나 Y±24 고정부는 여기와 다르다. C와D 부품·구멍 위치를 섞지 않는다. 출력 구멍 보정과 필요 가공은 실제 시험 후 결정한다.'))

page('D15','무게통의 너트도 덮개 전에 넣는다',
 tray([('W01·W02 무게 지렛대','각1'),('덮개','2'),('M3x12 / 너트 / 와셔','각4')])+
 fig('09_weight','한쪽 무게통. 덮개를16mm 올렸고 볼트·와셔도 위로 벌렸다. 양쪽 외부 창으로 너트를 넣는 방향을 표시했다.','medium')+
 steps(['통 바깥쪽의 낮은 창 두 곳으로 너트를 하나씩 밀어 넣는다. 너트의 구멍이 덮개 구멍 바로 아래에 있는지 확인한다.','실물 균형 시험을 할 때만 보유 여분 M3 너트를 대칭으로 조금씩 무게통에 넣는다. 지금 정해진 너트 개수는 없다.','덮개를 얹고 M3x12 머리 아래 와셔1개씩 대어 두 곳을 조인다. 반대 통도 같은 방식으로 준비한다.'])+
 check('통·덮개·내용물이 흔들려도 빠져나오지 않는지 확인한다. 빈 통 CAD만 검토했고 실제 무게·마찰·복귀력은 측정 전이다. 덮개 나사 끝이 움직이는 내용물에 미치는 영향도 실물로 확인한다.'))

page('D16','무게 지렛대의 볼트 머리는 양쪽 바깥으로',
 tray([('회전 부시8.4mm','2'),('M3x20','2'),('너트','2'),('와셔','4')])+
 pair('10_balance_pivot','CW1: CAD Y가 음수인 쪽. 볼트 머리가 바깥쪽이다.','10b_balance_pivot2','CW2: 반대편 실제 CAD. 볼트를 반대로 넣어 머리가 바깥을 향한다.')+
 steps(['각 W 지렛대의 큰 구멍에 부시를 먼저 끼운다. 캐리어를 넣기 전에 G02의 두 귀 사이로 내려 놓는다.','<b>볼트 → 와셔 → 귀 → 부시 → 반대 귀 → 와셔 → 너트</b> 순서로 체결한다. 양쪽 볼트 머리가 서로 멀어지는 바깥을 향해야 한다.','너트를 조인 뒤에도 지렛대가 부시 주위로 움직이는지 확인한다. 컵의 무게로 반대쪽 원통 접촉부가 올라오는 구성이다.'])+
 check('양쪽을 같은 방향으로 끼우면 육각렌치 통로가 반대 볼트 끝에 닿을 수 있다. 이 배치를 수정한 뒤 공구 공간 검사에서 겹침이 없었다. 실제 공구 치수는 별도 확인한다.'))

page('D17','아래 링크는 캐리어에 먼저 연결한다',
 tray([('D01 / T02','각1'),('TS_B 4.6mm','1'),('M3x20 / 너트','각1'),('와셔','2')])+
 fig('11_lower_toggle','레일에 올리기 전의 하부 조립품. 볼트·두 와셔·너트를 실제 축인 X방향으로 벌렸다.','medium')+
 steps(['캐리어 D01을 따로 놓고 아래 링크 T02의 한쪽 눈을 두 귀 사이에 맞춘다. 링크의 다른 눈은 위쪽을 향한다.','TS_B 부시를 링크 구멍에 넣는다. 부시 길이는4.6mm이고 링크 두께는4mm다.','그림 방향으로 M3x20과 두 와셔·너트를 조립한다. <b>조임력은 부시를 통해 귀 사이로 전달</b>되어야 하고 링크 옆면을 눌러 고정하면 안 된다.','캐리어 아래 면의 여섯 오목한 성형 구멍이 종이 쪽을 향하는지 확인한다.'])+
 hold('오목한 구멍과 펀치 끝 형상은 자체 성형 제안이다. 실제 점 높이·종이 파손·성형력·공차 시험 전에는 점자 품질 합격을 주장하지 않는다.'))

page('D18','위 링크는 브리지 아래에서 먼저 끼운다',
 tray([('F01 / T01','각1'),('TS_A 4.6mm','1'),('M3x20 / 너트','각1'),('와셔','2')])+
 fig('12_upper_toggle','윗브리지를 레일에 달기 전의 조립품. TS_A는4.6mm다. 링크를 브리지 아래쪽 열린 틈에 먼저 넣는다.','medium')+
 steps(['브리지 F01을 기계에 올리지 않은 상태에서 T01의 위쪽 눈을 아래에서 귀 사이로 넣는다.','TS_A를 눈에 넣고 그림 방향의 M3x20·두 와셔·너트로 연결한다. 부시 끝이 조임을 받도록 한다.','브리지의 옆 스토퍼를 깎거나 링크를 구부려 끼우지 않는다. 손으로 링크가 움직일 수 있는지 확인한다.'])+
 check('브리지를 레일 위에 고정한 뒤 옆으로 링크를 억지로 밀어 넣는 순서를 사용하지 않는다. 상부 링크를 아래에서 넣는 다섯 위치를 새 CAD로 검사했다.'))

page('D19','두 링크의 무릎에는 긴 부시를 넣는다',
 tray([('TS_K 8.8mm','1'),('M3x20 / 너트','각1'),('와셔','2')])+
 fig('13_knee','두 링크가 겹친 중간 눈과 TS_K. 긴 부시가 두 링크를 함께 지나가며, 볼트·와셔·너트는 축 방향 분해도다.','medium')+
 steps(['두 링크의 자유로운 눈을 같은 축으로 맞춘다. 이 부분이 가운데 무릎이다.','<b>TS_K는8.8mm</b>다. 위·아래 축의4.6mm 부시와 바꾸지 않는다. 긴 부시를 두 눈에 걸쳐 넣는다.','M3x20과 와셔2개·너트1개를 그림 방향으로 연결한다. 링크가 부시 둘레로 움직여야 한다.'])+
 '<p>이 그림은 축의 부품 순서를 보여준다. 실제 장착은 다음 장의 캐리어 → 브리지 → 무릎 연결 순서를 따른다. 볼트 길이를 줄이려고 잘라 쓰라는 지시는 아니다.</p>'+
 check('축 볼트가 명목 너트 바깥으로 나오는 길이를 모두 검사했다. 최솟값은1.3mm였지만, 실제 나사산 물림·풀림·강도 합격을 대신하지 않는다.'))

page('D20','캐리어를 내리고 브리지·무릎을 연결한다',
 pair('21_carrier_insert','① 하부 조립품을20mm 위로 벌린 상태. 위에서 내려 레일에 끼운다.','22_bridge_insert','② 브리지 조립품을16mm 위로 벌렸다. BR 너트는 먼저 넣고 BR 볼트와 무릎 축은 나중에 넣는다.')+
 steps(['무게 지렛대를 먼저 넣은 G02 위에 <b>D01+T02+TS_B+TB</b> 조립품을 위에서 내린다. 두 레일에 동시에 맞춘다. 원통 접촉부가 캐리어 받침 아래에 있어야 한다.','BR1·BR2 너트를 레일 위쪽의 옆 창으로 먼저 넣는다. 위에서 <b>F01+T01+TS_A+TA</b> 조립품을 내린다.','브리지 두 구멍에 M3x12와 와셔를 넣고 BR 너트에 물린다. 한쪽만 먼저 강하게 조이지 않는다.','D19처럼 가운데 두 눈에 TS_K와 TK 축을 연결한다. 캐리어와 링크가 걸리지 않는지 손으로 아주 작게 확인한다.'])+
 hold('코일과 자동 개폐를 연결한 단계가 아니다. 실물 무게 균형과 두 정지 상태 유지, 성형력, 실제 종이 간극을 확인하기 전에는 통전하지 않는다.'))

page('D21','닫힘·열림은 수치와 함께 검토한다',
 pair('23_closed','닫힘: 같은 CAD를 옆에서 본다. 가이드·무게 지렛대는 숨겼다.','24_open','열림: 부품 크기를 바꾸지 않고 실제 자세만 이동했다.')+
 table(['상태','무릎 CAD Y','캐리어 높이 변화'],[['닫힘 스토퍼','+0.6mm','0'],['중심선 통과','0','약-0.024mm'],['열림 스토퍼','-5.0mm','약+1.692mm']])+
 '<p>Rev D 토글은 <b>CAD YZ평면에서 움직이고 축은 X방향</b>이다. Rev C의 X방향 무릎 좌표를 그대로 쓰지 않는다. 위·아래 링크 중심 간 길이는 각각15mm다. 닫힘 때 종이 두께는0.2mm로 가정했다.</p>'+
 steps(['종이와 펀치가 없는 한 점 시험 지그에서 먼저 동작을 검토한다. 장착과 강도·끼움이 검증된 이후에만 손으로 움직인다.','무게통에 보유 너트를 대칭으로 조절하며 링크를 분리한 캐리어가 전 구간에서 올라오는지 확인한다. 실제 마찰·질량이 결정한다.','링크를 다시 연결한 뒤 두 스토퍼에서 상태가 유지되는지 확인한다. 점 성형의 위쪽 반력과 개폐 솔레노이드 힘을 별도로 시험한다.','열린 종이 간극은 실제 종이 두께와 돌출점 높이를 포함해 판정한다. 계산상1.692mm 이동만으로 이송 가능이라고 판단하지 않는다.'])+
 hold('양쪽 정지 유지와 반복 수명은 입증되지 않았다. 이 시험에 필요한 실제 힘·열·시간·종이 조건을 측정하기 전 자동 동작 프로그램을 배포하지 않는다.'))

page('D22','이번 CAD 검사 결과와 한계를 구분한다',
 table(['검사','현재 결과','검사에 포함한 범위'],[
 ['저장 파일 재열기','169개 단일 솔리드','FCStd·STEP를 별도 프로세스에서 확인'],['정지 형상','겹침0건','기구49개 + 체결품120개'],
 ['펀치·지렛대',f"{v['punch_pose_count']}자세 / 겹침{len(v['punch_collisions'])}건",'한 점씩 동작, 부착된 덮개 볼트·너트 포함'],
 ['토글·무게 지렛대',f"{v['toggle_pose_count']}자세 / 겹침{len(v['toggle_collisions'])}건",'중심선 통과와 부착 체결품 포함'],
 ['볼트 삽입',f"{v['bolt_insertion_sample_count']}위치 / 겹침{len(v['bolt_insertion_collisions'])}건",'지정한 조립 단계의 축 방향'],
 ['너트 삽입',f"{v['nut_loading_sample_count']}위치 / 겹침{len(v['nut_loading_collisions'])}건",'옆 창·아래/위 진입, 너트를 먼저 넣는 순서'],
 ['너트 받침 도구',f"{v['nut_holder_sample_count']}위치 / 겹침{len(v['nut_holder_collisions'])}건",'6점에서 올리기·빼기'],
 ['부분 조립품 내리기',f"{v['subassembly_insertion_sample_count']}위치 / 겹침{len(v['subassembly_insertion_collisions'])}건",'가이드·무게 지렛대·캐리어·브리지·상부 링크'],
 ['공구 통로',f"{len(v['tool_checks'])}개 / 겹침{len(v['tool_collisions'])}건",'직선 렌치축과 외경10 관통 소켓 공간'],
 ['무게 접촉','16조건, 명목 접촉','실제 마찰·하중 없음'],['실물 구동·완성 시험','미수행','합격 아님']])+
 '<p>모든 연속 위치의 간섭을 증명한 검사가 아니다. 출력 오차·탄성·마모·마찰·나사산·풀림·손·공구 손잡이·책상은 포함하지 않았다. <b>겹침0건은 실제 제작과 동작의 보증이 아니다.</b></p>')

page('D23','지금 확정하지 않은 부분은 이렇게 남겼다',
 table(['미확인 항목','현재 처리 / 다음 결정에 필요한 근거'],[
 ['TAU-0826B','판매처 도면 치수가 다르다. 몸통·포크·구멍 간격·나사 깊이·스프링·힘·전류를 확정하지 않아 고정부를 그리지 않았다.'],
 ['학교 롤러2개','지름·폭·축·베어링·압착 구조가 미확인. Ø8 튜브를 갖고 있다는 이유로 Ø8 축이 있다고 가정하지 않았다.'],
 ['28BYJ-48·ULN2003','보유품 우선. 실물 축과 감속기 유격·미끄럼을 확인해야 이송 결합부와 보정값을 정할 수 있다.'],
 ['SUS 펀치','짧은 R2 굽힘·Ø1.5 목 가공·균열·좌굴·성형력·복귀를 한 점에서 검증한다.'],
 ['Uno·USB','주문서 밖 보유 여부 미확인. 없는 상태에서 회로가 완성되었다고 처리하지 않았다.'],
 ['IRF520','5V 게이트에서 충분히 켜지는지 전압·전류·온도를 확인해야 한다. 방열판은 보유 미확인.'],
 ['원점·자동 개폐 검출','센서가 주문서에 없다는 이유만으로 불가능하다고 단정하지 않는다. 보유 재료로 만들더라도 설계·검출 시험이 필요하다.'],
 ['가공 장비','3D 프린터·드릴·금속 가공·측정 도구 사용 가능 여부가 미확인. 필요한 시험 전 전체 가공을 승인하지 않는다.']])+
 '<p>이전 Rev A의 이송축 X+40 배치를 이 헤드에 그대로 결합하지 않는다. 실제 롤러 치수와 새 무게 지렛대 운동 공간을 반영한 이송부 배치가 아직 필요하다.</p>'+
 hold('사용자는 현재 실물을 확인할 수 없다고 답변했다. 같은 질문을 반복해서 멈추게 하지 않고, 독립적으로 검토할 수 있는 CAD·체결·회로·설명서를 진행했다. 전체 프린터 완성 설계라는 표시는 하지 않았다.'))

page('D24','SRS 변경점과 뒤쪽 회로 편의 연결',
 table(['항목','SRS / 원래 요구','현재 보유품 기준 제안'],[
 ['이송 구동','NEMA17·A4988 계열','28BYJ-48 5V·ULN2003·롤러 우선. 실제 이송량·유격·미끄럼 보정 필요'],
 ['6점 구동','6점·2:1 지렛대·순차 구동','유지. 중간행 팔40/80, 나머지20/40으로 체결 공간 확보'],
 ['다이 개폐','출력과 이송 상태 전환','자체 토글·보유 너트 무게 방식 제안. 자동 연결·상태 검출·유지 시험 전'],
 ['원점','자동 기준점 요구','구현 방식 미확정. 센서 없음만으로 불가능 판정하지 않음'],
 ['추가 구매','부품 확인 필요','새 구매 부품을 추가하지 않음. 보유 누락이 확인되면 완성 가능성부터 재판정'],
 ['제작 상태','실제 동작하는 프린터','부분 CAD 검토와 회로 조건부 설명. 전체 제작 승인 미달']])+
 '<p>뒤의 <b>회로·Uno 편</b>에는 전원 분리, 퓨즈·스위치, LM2596의5V 조정, Uno핀, 6채널, ULN2003, 전원 전 검사, Uno 장착대, 실측 항목이 있다. 해당 편의 페이지 번호는00~35로 별도 표시된다.</p>'+
 '<div class="check"><b>배선에서 반드시 유지할 내용</b>Uno는 USB 전원, 코일은 별도12V다. GND는 지정 연결로 공통화한다. 모터용 buck OUT+를 Uno5V 핀에 연결하지 않는다. D2~D7은6개 Q채널, D8~D11은ULN2003 입력이다. 다이오드의 띠 K는12V쪽이다.</div>'+
 '<p>현재 펌웨어는 <b>ALL_OFF_ONLY</b>이며 이 PC에서 실제 보드 업로드·컴파일·구동을 확인한 프로그램이 아니다. 기구 개폐와 이송 검증 없이 자동 성형을 시작하지 않는다.</p>')

page('D25','파일을 열고 수정할 때 보는 근거',
 table(['자료','경로 / 범위'],[
 ['이 기구 CAD','freecad/head_revD/head_fastened_revD.FCStd 및 .step'],
 ['동일 CAD의 조립 그림','head_revD/assets/*.svg, drawing_manifest.json에 원본·분해 이동·생략 범위 기록'],
 ['형상·체결·운동 검사','freecad/head_revD/build_review.json, validation.json'],
 ['부품 좌표 / 체결표','freecad/head_revD/point_coordinates.csv, head_revD/fastener_schedule.csv'],
 ['기존 회로·Uno','uno_revB/uno_assembly_book.html, wiring_revB.csv, freecad/uno_revB'],
 ['조립 보조 도구','freecad/head_revD/nut_loading_fork_fit_check.FCStd, FIT_CHECK_STL의1개 STL'],
 ['전체 목표 점검','design_completion_audit.json: 현재 미완료 항목을 유지']])+
 '<p>FreeCAD와 로컬 MCP에서 기구 생성·재열기·STEP·투영도를 실행했다. Zoo API, 크레딧, 내부 AI로 CAD 이미지를 만들지 않았다. 표준 체결품의 외형은 아래 공급사 도면을 참조했으며, 실제 주문품 규격과 재질을 보증하는 자료는 아니다.</p>'+
 '<p class="sources">명목 볼트: <a href="https://www.accu.co.uk/metric-cap-head-screws/3820-SSCF-M3-12-A2">Accu M3 ISO4762 치수</a><br>명목 너트 외형: <a href="https://www.accu.co.uk/api/product-datasheet?id=268686">Accu DIN934 M3 치수</a> (해당 자료의 알루미늄 재질을 보유품에 적용하지 않음)<br>명목 와셔: <a href="https://marketplacemedia.witglobal.net/source/marketplace/stmedia/wuerth/documents/documents/std.lang.all/29208645.pdf">Würth ISO7089 치수</a><br>CAD 투영: <a href="https://freecad.github.io/SourceDoc/d7/d31/namespaceTechDraw.html">FreeCAD TechDraw projectToSVG</a><br>기능 요구·보유 근거: 프로젝트 원본 SRS, 부품주문서. 실물 재고·치수 확인서가 아님.</p>'+
 hold('현재 자료를 사용해 솔레노이드 구멍을 임의로 뚫거나 롤러 축을 추정해서 만들지 않는다. 실제 인터페이스와 한 점 시험을 해결한 뒤 다음 개정을 제작 승인본으로 검토해야 한다.'))

css='''
@page{size:A4;margin:0}*{box-sizing:border-box}body{margin:0;background:#dce3e8;color:#172b38;font-family:"Malgun Gothic",Arial,sans-serif;word-break:keep-all}.sheet{width:210mm;height:297mm;background:white;padding:12mm 13mm 14mm;margin:8mm auto;position:relative;overflow:hidden;break-after:page}.sheet:last-child{break-after:auto}.header{display:flex;gap:14px;align-items:center;border-bottom:2px solid #176979;margin-bottom:12px;padding-bottom:9px}.num{font:700 32px Arial;color:#176979;min-width:72px}h1{margin:0;font-size:20px;line-height:1.35}.status{font-size:10px;color:#986027;margin-top:5px}.content{font-size:12px;line-height:1.65}p{font-size:12px;line-height:1.65;margin:9px 0}.lead{font-size:15px;font-weight:700}figure{margin:7px 0 10px}figure img{display:block;width:100%;height:110mm;object-fit:contain}.hero img{height:132mm}.medium img{height:108mm}.short img{height:77mm}.pair{display:grid;grid-template-columns:1fr 1fr;gap:12px}.pair figure img{height:103mm}figcaption{font-size:10px;line-height:1.55;color:#4c6069;margin-top:5px}table{border-collapse:collapse;width:100%;font-size:11px;line-height:1.55;margin:10px 0}th,td{border:1px solid #bfccd3;padding:7px;vertical-align:top}th{background:#e5eff4;text-align:left}tr:nth-child(even){background:#f8fafb}.tray{display:flex;gap:7px;flex-wrap:wrap;background:#edf3f7;padding:9px;margin-bottom:10px}.tray span{background:white;border:1px solid #b9cbd4;padding:6px 8px;font-size:11px}.tray b{color:#176979;margin-left:9px}ol{padding-left:24px;margin:10px 0}li{padding:3px 0 6px 5px;font-size:12px}.hold,.check{border-left:4px solid #b66729;background:#fff1df;padding:10px 12px;font-size:11px;margin:11px 0}.check{border-color:#3c7846;background:#edf5ee}.hold b,.check b{display:block;margin-bottom:3px}.footer{position:absolute;left:13mm;right:13mm;bottom:7mm;border-top:1px solid #b9c7ce;padding-top:5px;font-size:9px;color:#5f6b72;display:flex;justify-content:space-between}.sources{font-size:10px;line-height:1.8}a{color:#165ca0}.screenbar{padding:14px;text-align:center;background:#173e52;color:white;font-size:13px}.screenbar a{color:white}@media print{body{background:white}.screenbar{display:none}.sheet{margin:0}}
'''
css=css.replace('.hold b,.check b{','.hold>b:first-child,.check>b:first-child{')
body=''.join(f'<section class="sheet" id="{c}"><div class="header"><div class="num">{c}</div><div><h1>{t}</h1><div class="status">기구 Rev D · 명목 체결·조립 순서 검토 · 실물 미검증</div></div></div><main class="content">{b}</main><div class="footer"><span>실제 CAD 투영 · 자체 설계 제안 · 프린터 전체 제작 보류</span><span>기구 {i} / {len(pages)}</span></div></section>' for i,(c,t,b) in enumerate(pages,1))
(OUT/'assembly_review.html').write_text('<!doctype html><html lang="ko"><meta charset="utf-8"><title>초보자 조립 검토 Rev D</title><style>'+css+'</style><div class="screenbar">기구 Rev D · <a href="../uno_revB/uno_assembly_book.html">회로·Uno 편 열기</a> · 제작 보류 조건을 먼저 읽으세요.</div>'+body+'</html>',encoding='utf-8')
(OUT/'pages.json').write_text(json.dumps([{'code':c,'title':t} for c,t,_ in pages],ensure_ascii=False,indent=2),encoding='utf-8')
with (OUT/'fastener_schedule.csv').open('w',encoding='utf-8-sig',newline='') as f:
    writer=csv.writer(f);writer.writerow(['group','bolt','nut_qty','washer_qty','assembly_stage','under_head_x','under_head_y','under_head_z','axis_x','axis_y','axis_z','nut_x','nut_y','nut_z'])
    for g in groups:writer.writerow([g['id'],f'M3x{g["length"]}',1,1+(g['far_washer'] is not None),g['stage'],*g['origin'],*g['axis'],*g['nut_at']])
(OUT/'stock_allocation.json').write_text(json.dumps({'source':'Order PDF, not physical count','head':dict(counts),
    'uno_additional':{'M3x20':3,'M3 nut':3,'M3 washer':3},
    'order':{'M3x20':39,'M3x12':108,'M3x8':59,'M3 nut':210,'M3 washer':150},
    'remaining_excludes_balance_payload_and_unresolved_interfaces':True,'printer_complete':False},indent=2),encoding='utf-8')
print(json.dumps({'pages':len(pages),'drawings':len(list(ASSETS.glob('*.svg'))),'head_fasteners':dict(counts)},ensure_ascii=False))
