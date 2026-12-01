"""Build a source-traceable assembly book. CAD pictures are local FreeCAD renders.

This edition deliberately does not claim that the unresolved six-punch printer
can already be fabricated. No extra purchased components enter the design.
"""
from pathlib import Path
import csv
import html
import json
import shutil

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/uno_revB'
OUT.mkdir(parents=True, exist_ok=True)
ASSETS = OUT / 'assets'
ASSETS.mkdir(exist_ok=True)
CAD = ROOT / 'output/freecad/uno_revB'
for image in (CAD / 'views').glob('*.png'):
    shutil.copy2(image, ASSETS / image.name)
for name in ('detail-1327605-4.jpg', 'detail-14040474-0.jpg',
             'detail-14040474-3.jpg', 'detail-14040474-4.jpg',
             'detail-1287091-2.jpg', 'detail-1287090-3.jpg'):
    shutil.copy2(ROOT / 'tmp/source' / name, ASSETS / name)
shutil.copytree(ROOT / 'output/beginner/software/ALL_OFF_ONLY',
                OUT / 'software/ALL_OFF_ONLY', dirs_exist_ok=True)
geometry = json.loads((CAD / 'official_uno_geometry.json').read_text(encoding='utf-8'))
verification = json.loads((CAD / 'verification.json').read_text(encoding='utf-8'))
projections = json.loads((CAD / 'assembly_arrow_projection.json').read_text(encoding='utf-8'))

def esc(s):
    return html.escape(str(s), quote=True)

def image(name, caption='', cls=''):
    if name in projections:
        marker='assembly-arrow-'+name.replace('.','-')
        a=f'<svg viewBox="0 0 1800 1200" xmlns="http://www.w3.org/2000/svg"><defs><marker id="{marker}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0 L10 5 L0 10 Z" fill="#1769a0"/></marker></defs><image href="assets/{name}" x="0" y="0" width="1800" height="1200"/>'
        for arrow in projections[name]['arrows']:
            x1,y1=arrow['start'];x2,y2=arrow['end']
            a+=f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="white" stroke-width="18"/>'
            a+=f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#1769a0" stroke-width="8" marker-end="url(#{marker})"/>'
        return f'<figure class="cad {cls}">{a}</svg><figcaption>{caption} 파란 화살표는 CAD 조립축 기준 삽입 방향.</figcaption></figure>'
    return f'<figure class="{cls}"><img src="assets/{esc(name)}"><figcaption>{caption}</figcaption></figure>'

def table(headers, rows):
    return '<table><thead><tr>' + ''.join(f'<th>{x}</th>' for x in headers) + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join(f'<td>{x}</td>' for x in row) + '</tr>' for row in rows) + '</tbody></table>'

def tray(items):
    return '<div class="tray">' + ''.join(f'<span>{part}<b>{count}</b></span>' for part, count in items) + '</div>'

def steps(items):
    return '<ol class="actions">' + ''.join(f'<li>{x}</li>' for x in items) + '</ol>'

def check(s):
    return f'<div class="check"><b>다음으로 가기 전</b> {s}</div>'

def hold(s):
    return f'<div class="hold"><b>여기서 멈춤</b> {s}</div>'

def svg(content, w=840, h=480):
    return f'<svg viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg"><defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 Z" fill="#36434e"/></marker></defs>{content}</svg>'

def txt(x, y, text, size=18, color='#172b38', anchor='start'):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}">{esc(text)}</text>'

def line(x1, y1, x2, y2, color='#36434e', width=3, arrow=False):
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{width}"' + (' marker-end="url(#arrow)"' if arrow else '') + '/>'

def rect(x, y, w, h, text, color='#e8f0f5'):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{color}" stroke="#36434e" stroke-width="2"/>' + txt(x+w/2,y+h/2+6,text,18,anchor='middle')

RED, BLUE, GREEN, PURPLE = '#bb3136', '#165ca0', '#176747', '#793eb0'

def power_diagram():
    a = rect(20,30,165,70,'12V DC 출력') + rect(225,30,130,70,'F1 5A') + rect(400,30,140,70,'S1 접점') + rect(595,30,220,70,'TB1 +12V')
    for x1,x2 in ((185,225),(355,400),(540,595)):
        a += line(x1,65,x2,65,RED,5)
    a += txt(26,130,'DC +선만 퓨즈와 스위치를 통과',18,RED)
    for y, label in [(190,'A 분기: Q1 · Q2 VIN'),(270,'B 분기: Q3 · Q4 VIN'),(350,'C 분기: Q5 · Q6 VIN'),(430,'D 분기: LM2596 IN+')]:
        a += line(705,100,705,y+25,RED,4) + line(705,y+25,585,y+25,RED,4) + rect(270,y,315,50,label)
    a += rect(20,185,175,65,'DC - / TB1 GND', '#e5edf7')
    a += line(106,250,106,535,BLUE,5) + line(106,535,705,535,BLUE,5)
    a += txt(280,525,'GND: Q1~Q6 · LM2596 IN- · Uno GND',18,BLUE)
    a += txt(22,595,'분기 끝에서 두 모듈로 갈라짐. 한 단자에 여러 선을 억지로 넣지 않는다.',18)
    return svg(a,h=620)

def channel_diagram(n):
    pin=n+1
    a = txt(30,30,f'점 {n} / Q{n} / L{n} / Uno D{pin}',25)
    a += '<rect x="260" y="110" width="260" height="310" rx="10" fill="#f9eeee" stroke="#36434e" stroke-width="2"/>'
    a += txt(390,145,f'Q{n} IRF520 모듈',21,anchor='middle')
    a += txt(277,190,'VIN',19) + txt(466,190,'V+',19) + txt(466,290,'V-',19)
    a += txt(277,390,'GND',19) + txt(277,280,'SIG',19) + txt(370,390,'VCC: 비워둠',16)
    a += line(315,185,460,185,RED,4) + txt(388,173,'보드 내부 공통',13,anchor='middle')
    a += line(80,185,260,185,RED,5) + txt(30,166,'TB1 +12V',20,RED)
    a += line(520,185,635,185,RED,5) + line(635,185,635,215,RED,5)
    a += rect(575,215,120,70,f'L{n} 코일', '#fff0d6')
    a += line(635,285,635,320,BLUE,5) + line(635,320,540,320,BLUE,5) + line(540,320,540,285,BLUE,5) + line(540,285,520,285,BLUE,5)
    a += txt(584,209,'+',20,RED) + txt(584,311,'-',20,BLUE)
    # Physical diode body: band K on the +12V side. Conducts V- -> V+ on turnoff.
    a += line(635,185,765,185,RED,4) + line(765,185,765,230,RED,4)
    a += '<rect x="751" y="230" width="28" height="60" rx="7" fill="#353535"/><rect x="751" y="237" width="28" height="7" fill="#ddd"/>'
    a += line(765,290,765,320,BLUE,4) + line(765,320,635,320,BLUE,4)
    a += txt(720,210,'K 띠',17,RED) + txt(715,350,'A / 1N5822',16,BLUE)
    a += line(50,275,260,275,GREEN,4) + txt(30,250,f'Uno D{pin}',20,GREEN)
    a += line(160,275,160,300,GREEN,3)
    a += '<rect x="149" y="300" width="22" height="53" fill="white" stroke="#36434e" stroke-width="2"/>' + txt(183,333,'10kΩ',17)
    a += line(160,353,160,390,BLUE,3) + line(50,390,260,390,BLUE,4) + txt(30,432,'TB1 GND와 Uno GND 공통',18,BLUE)
    a += txt(30,485,'이 그림은 전기 연결도. 단자의 실제 좌우 위치는 Q 모듈 사진과 인쇄 글자로 확인.',17)
    return svg(a,h=510)

def buck_diagram():
    a=rect(20,100,190,180,'12V 분배 TB1')+rect(300,100,240,180,'LM2596')+rect(630,100,190,180,'ULN2003')
    a+=line(210,145,300,145,RED,5)+txt(250,130,'IN+',17,RED,anchor='middle')
    a+=line(210,235,300,235,BLUE,5)+txt(250,263,'IN-',17,BLUE,anchor='middle')
    a+=line(540,145,630,145,PURPLE,5)+txt(585,130,'OUT+',17,PURPLE,anchor='middle')
    a+=line(540,235,630,235,BLUE,5)+txt(585,263,'OUT-',17,BLUE,anchor='middle')
    a+=rect(310,330,230,65,'테스터 DCV = 5.00V','#f0e8fa')
    a+=line(530,145,565,145,PURPLE,3)+line(565,145,565,363,PURPLE,3)+line(565,363,540,363,PURPLE,3)
    a+=line(530,235,585,235,BLUE,3)+line(585,235,585,410,BLUE,3)+line(585,410,300,410,BLUE,3)+line(300,410,300,363,BLUE,3)+line(300,363,310,363,BLUE,3)
    a+=txt(30,465,'조정할 때 Uno·ULN2003·모터는 모두 분리한다.',20)
    return svg(a,h=490)

def uno_map():
    scale=7.2
    def pos(x,y):return (90+x*scale,90+(53.34-y)*scale)
    a='<rect x="90" y="90" width="494" height="384" fill="#e0eff1" stroke="#176979" stroke-width="3"/>'
    a+=txt(340,260,'Arduino Uno R3',30,anchor='middle')+txt(340,294,'공식 Eagle 핀 좌표 사용',18,anchor='middle')
    for h in geometry['headers']:
        for p in h['pins']:
            x,y=pos(p['x'],p['y']);net=p['net'] or 'NC'
            label={'SS':'D10','MOSI':'D11','MISO':'D12','SCK':'D13','AD4/SDA':'A4','AD5/SCL':'A5','+5V':'5V','+3V3':'3V3'}.get(net,net.replace('IO','D').replace('AD','A'))
            if h['name']=='POWER' and p['pad']=='2':label='IOREF'
            used=label in [f'D{i}' for i in range(2,12)] or label=='GND'
            c=GREEN if used else '#777'
            a+=f'<circle cx="{x}" cy="{y}" r="4" fill="{c}"/>'
            yy=y-12 if p['y']>25 else y+12
            anchor='start' if p['y']>25 else 'end'
            a+=f'<text x="{x}" y="{yy}" font-size="14" fill="{c}" text-anchor="{anchor}" transform="rotate(-90 {x} {yy})">{label}</text>'
    for x,y,d in geometry['holes_mm']:
        xx,yy=pos(x,y);a+=f'<circle cx="{xx}" cy="{yy}" r="{d*scale/2}" fill="white" stroke="#36434e"/>'
    a+=txt(65,300,'USB 쪽',17,anchor='end')+line(65,310,90,310,arrow=True)
    a+=txt(610,180,'D2~D7 → Q1~Q6 SIG',18,GREEN)
    a+=txt(610,225,'D8 → IN1',18)+txt(610,260,'D9 → IN2',18)+txt(610,295,'D10 → IN3',18)+txt(610,330,'D11 → IN4',18)
    a+=txt(610,400,'GND → TB1 GND',18,BLUE)
    a+=txt(90,560,'외곽은 핀 안내용 직사각형 표시. 천공은 별도의 1:1 도면만 사용한다.',17)
    return svg(a,900,580)

def drill_template():
    # The SVG coordinate mm is printed at exactly 1mm per unit via fixed CSS width.
    a='<rect x="10" y="10" width="100" height="80" fill="#fbf7ed" stroke="black" stroke-width=".3"/>'
    for i,(x,y) in enumerate(verification['mounts_on_base_mm'],1):
        yy=10+80-y;xx=10+x
        a+=f'<circle cx="{xx}" cy="{yy}" r="1.7" fill="white" stroke="black" stroke-width=".2"/>'
        a+=line(xx-3,yy,xx+3,yy,width=.15)+line(xx,yy-3,xx,yy+3,width=.15)
        a+=txt(xx-4,yy-4,f'H{i}',2.8)
    a+=line(10,103,110,103,width=.3)+line(10,100,10,106,width=.3)+line(110,100,110,106,width=.3)
    a+=txt(60,111,'100 mm 확인선',3.2,anchor='middle')
    a+=txt(10,94,'왼쪽 아래 모서리 = X0, Y0',3)
    return '<div class="template">'+svg(a,120,120)+'</div>'

pages=[]
def page(code,title,body,status='조립·확인 단계'):
    pages.append((code,title,status,body))

page('00','Uno 회로와 장착대 조립서',
    '<p class="lead">추가 부품 구매 0개 · 로컬 FreeCAD · 초보자용 Rev B</p>'+
    image('08_exploded.png','실제 FreeCAD 모델에서 뽑은 분해도. 파란 부품은 보유 PLA로 출력하는 새 설계 부품.','hero')+
    hold('이 책은 회로 확인과 Uno 장착대의 맞춤 시험판이다. 6점 프린터 전체의 제작 승인본이 아니다. 롤러·펀치·다이 결합부는 실측과 작동 시험이 남아 있다.')+
    '<p>실제 부품과 다른 모습을 만들어 완성품처럼 보여주지 않는다. PCB 그림은 외곽·구멍·헤더만 모델링했으며 USB 커넥터·전자부품은 생략했다.</p>','제작 전 확인판 / 전체 프린터 미완료')

page('01','먼저 부품을 분류한다',table(['꺼낼 부품','사용 수량','보유 근거 / 확인'],[
    ['TAU-0826B 12V','6개 / 예비 2개','주문서 2·36번'],['IRF520 모듈','6개 / 예비 2개','3·37번'],
    ['1N5822 / 10kΩ','각 6개','4·5번, 예비 포함 각 20개'],['28BYJ-48 5V / ULN2003','각 1개','9·10번, 예비 각 1개'],
    ['LM2596 / 12V 5A','각 1개','11·6번'],['분배 단자대 / 스위치 / 퓨즈홀더','각 1개','8·7·35번'],
    ['자동차용 5A 퓨즈','1개','34번: 수량·포장 단위는 현물 확인'],['실리콘 튜브 / Ø2 SUS 환봉','보유분','12·13번'],
    ['M3x20 / 너트 / 와셔','각 3개','16·17·18번, Uno 장착대용'],['합판 / PLA','100x80x6 + 소량','31·30번'],
    ['학교 압착 롤러','2개','33번. 지름·축·길이 정보 없음'],['Arduino Uno / USB 케이블','각 1개','SRS 지정. 주문서에는 없고 실제 보유는 아직 확인 안 됨']])+hold('Uno 또는 USB 케이블이 없으면 현재 조건으로 Uno 장치를 완성할 수 없다. 이 책은 새로 구매하라고 지시하지 않는다.'))

page('02','필요한 도구와 확인 순서',
    table(['작업','학교/작업실에서 확인할 도구'],[['치수 확인','mm 자, 가능하면 버니어캘리퍼스'],['전기 확인','DC 전압·저항·도통을 잴 수 있는 멀티미터'],['전선 연결','전선 피복 벗기개, 인두·납, 절연용 수축튜브'],['M3 조립','실제 볼트에 맞는 육각렌치, 너트 고정 도구'],['PLA 출력','3D 프린터와 슬라이서'],['합판 가공','톱, 드릴, 목재 받침. Ø3.4mm 또는 시험편으로 확인한 구멍 크기']])+
    steps(['도구는 보유 부품과 별도로 학교에서 사용 가능한지 확인한다. 이 목록은 추가 부품 주문서가 아니다.','전원 어댑터는 콘센트에서 뽑는다. Uno의 USB도 뽑는다.','부품을 종류별로 나누고 이 책의 부품 ID를 작은 종이에 써 옆에 둔다.'])+
    check('전기를 넣기 전까지는 어댑터와 USB 둘 다 분리되어 있어야 한다. 전압을 조정할 때만 지정한 순서로 연결한다.'))

page('03','비슷한 부품을 구분한다',
    '<div class="pair">'+image('detail-14040474-0.jpg','판매처 TAU 사진. 왼쪽 12V, 오른쪽 6V가 함께 찍힘. 실제 라벨 12V 확인.')+
    image('detail-1287091-2.jpg','판매처 28BYJ-48 5V 사진. 이 모터에 12V를 직접 넣지 않는다.')+'</div>'+
    image('detail-1327605-4.jpg','판매처 IRF520 모듈 사진. 같은 방향으로 놓으면 아래 왼쪽 단자대는 GND | VIN, 아래 오른쪽은 V- | V+.','short')+
    check('판매처 사진과 보유 모듈의 인쇄·부품·단자 수가 같아야 이 책의 단자 안내를 적용할 수 있다. 다르면 전원 연결 전에 회로를 대조한다.'))

page('04','전원 세 가지를 구분한다',
    table(['선 색 / 이름','연결 대상','주의'],[['빨강 / +12V','솔레노이드 드라이버 VIN, LM2596 IN+','Uno의 5V 핀·ULN2003에 연결 금지'],['보라 표시 / +5V_MOTOR','LM2596 OUT+ → ULN2003 +','실제 보유 전선에 +5V 표시를 붙인다'],['파랑 / GND','어댑터 -, Q 모듈 GND, LM2596 -, Uno GND','전부 같은 전기 기준점'],['여러 색 / SIG','Uno D2~D11 → 모듈 입력','코일 전류가 흐르는 전력선과 구분']])+
    svg(rect(40,50,200,70,'USB → Uno')+rect(40,210,200,70,'12V → 구동부')+rect(430,50,330,70,'Uno 5V: USB 전원')+rect(430,210,330,70,'모터 5V: LM2596 출력')+line(240,85,430,85,GREEN,4)+line(240,245,430,245,PURPLE,4)+txt(420,175,'두 +5V 선은 서로 연결하지 않음',22,RED,anchor='middle')+line(180,330,700,330,BLUE,5)+txt(440,375,'GND만 서로 공통 연결',23,BLUE,anchor='middle'),h=420)+
    check('USB를 꽂아도 외부 12V 쪽으로 전력이 흘러 들어가도록 +전원을 서로 묶지 않는다.'))

page('05','전체 전원 연결도',power_diagram()+
    '<p>TB1의 4개 +출력과 4개 -출력이 실제로 같은 극끼리 연결되는지 도통으로 먼저 확인한다. A/B/C는 각각 두 모듈로 갈라지는 Y 분기, D는 벅 컨버터 분기다.</p>'+
    check('코일은 한 번에 1개만 켠다. 분기 전력선은 보유 VSF 0.5sq를 사용하고 듀퐁 점퍼선을 코일 전력선으로 쓰지 않는다.'))

page('06','어댑터·퓨즈·스위치',tray([('12V 어댑터','1'),('홀더 + 5A 퓨즈','1세트'),('NW3','1'),('TB1','1')])+
    steps(['어댑터의 DC 출력선 +와 -를 멀티미터로 확인한다. 피복 색이나 배럴 잭 모양만 보고 극성을 정하지 않는다.','콘센트에서 다시 뽑는다. DC + → 퓨즈홀더 → 스위치의 스위칭 접점 → TB1 + 순서로 잇는다. DC -는 TB1 GND로 간다.','NW3의 세 다리 중 스위칭 접점 쌍을 도통 시험으로 찾는다. ON일 때만 연결되는 쌍이다. LED용 다리는 절연해 비워둔다.','스위치 접점을 찾을 수 없으면 연결을 멈춘다. 이 책은 확인 안 된 좌우 핀 순서를 지정하지 않는다.'])+
    svg(rect(40,120,150,70,'DC +')+line(190,155,240,155,RED,5)+rect(240,120,160,70,'5A 퓨즈')+line(400,155,455,155,RED,5)+rect(455,120,170,70,'ON/OFF 접점')+line(625,155,680,155,RED,5)+rect(680,120,120,70,'TB1 +')+txt(420,260,'퓨즈는 +선의 앞쪽. 접점 확인 중 어댑터·USB 모두 분리.',20,anchor='middle'),h=330)+
    hold('배럴 플러그만 있고 맞는 입력 커넥터가 없다면 연결을 완료했다고 표시하면 안 된다. 추가 구매를 피하려면 학교 담당자가 기존 DC 출력 케이블 재가공 가능 여부를 판단해야 한다. 어댑터 본체는 열지 않는다.'))

page('07','모터용 5V를 먼저 맞춘다',tray([('LM2596','1'),('멀티미터','1')])+buck_diagram()+
    steps(['Uno·ULN2003·모터를 분리한 채 TB1 +/GND를 LM2596 IN+/IN-에 연결한다.','멀티미터를 DC 전압 범위로 맞추고 빨강 탐침은 OUT+, 검정은 OUT-에 댄다.','전원을 켜고 조절 나사를 조금씩 돌려 5.00V를 맞춘다. 방향과 회전 수를 외워서 조정하지 않는다.','전원을 끄고 나서 OUT+를 ULN2003 +, OUT-를 ULN2003 -에 연결한다.'])+
    check('모터를 연결하기 전 기록: 출력 ______ V. 5V로 맞지 않으면 모터를 연결하지 않는다.'))

page('08','Uno 핀은 이렇게 쓴다',uno_map()+
    table(['Uno 핀','연결','예약/미사용'],[['D2 / D3 / D4','Q1 / Q2 / Q3 SIG','점 1 / 2 / 3'],['D5 / D6 / D7','Q4 / Q5 / Q6 SIG','점 4 / 5 / 6'],['D8 / D9 / D10 / D11','ULN2003 IN1 / IN2 / IN3 / IN4','순서 고정'],['GND','TB1 GND','전력 귀환은 Uno를 통과시키지 않음'],['D0·D1 / 그 밖의 핀','연결 안 함','D0·D1은 USB 시리얼용']]))

page('09','Q 모듈의 인쇄를 읽는다',image('detail-1327605-4.jpg','판매처 원본 사진. 사진에 없는 핀 번호를 새로 붙여 단정하지 않는다.','module')+
    table(['인쇄','이번 회로 연결'],[['VIN','TB1의 퓨즈·스위치를 통과한 +12V'],['GND (전력 단자)','TB1 GND'],['V+','코일의 +12V 쪽 끝 + 다이오드 띠(K) 쪽'],['V-','코일의 반대 끝 + 다이오드 A 쪽'],['SIG','해당 Uno D핀 + 10kΩ 풀다운'],['GND (3핀 헤더)','같은 모듈의 GND인지 도통 확인. 신호용 기준점'],['VCC','현재 배선에서는 비움. VIN과 혼동해 12V를 넣지 않음']])+
    hold('5V SIG 입력으로 이 부하를 충분히 구동할 수 있는지는 별도 검사 대상이다. 판매처도 1A 초과 부하에 방열판을 요구한다. 보유 방열판이 확인되지 않아 연속 구동은 승인하지 않았다.'))

page('10','한 채널의 실제 전기 연결',channel_diagram(1)+
    check('1N5822의 은색 띠가 +12V 쪽이다. 거꾸로 달면 켰을 때 전원을 단락시킬 수 있다. 코일은 Q의 V+와 V- 사이에 놓인다.'))

wires=[]
for n in range(1,7):
    q,l=f'Q{n}',f'L{n}';d=f'D{n+1}';group='ABC'[(n-1)//2]
    wires.extend([
        {'id':f'{q}-P','from':f'TB1 +12V branch {group}','to':f'{q}.VIN','net':'+12V','wire':'VSF 0.5sq red'},
        {'id':f'{q}-G','from':f'TB1 GND branch {group}','to':f'{q}.GND','net':'GND','wire':'VSF 0.5sq blue'},
        {'id':f'{q}-L+','from':f'{q}.V+','to':f'{l}.coil_plus','net':'+12V','wire':'power wire'},
        {'id':f'{q}-L-','from':f'{q}.V-','to':f'{l}.coil_minus','net':f'SWITCHED_{n}','wire':'power wire'},
        {'id':f'{q}-S','from':f'UNO.{d}','to':f'{q}.SIG','net':f'SIG_{n}','wire':'signal jumper'},
        {'id':f'{q}-R1','from':f'R{n}.1','to':f'{q}.SIG','net':f'SIG_{n}','wire':'10k pulldown'},
        {'id':f'{q}-R2','from':f'R{n}.2','to':f'{q}.GND','net':'GND','wire':'10k pulldown'},
        {'id':f'{q}-DK','from':f'DF{n}.K_band','to':f'{q}.V+','net':'+12V','wire':'1N5822'},
        {'id':f'{q}-DA','from':f'DF{n}.A','to':f'{q}.V-','net':f'SWITCHED_{n}','wire':'1N5822'}])
    page(f'{10+n:02}',f'점 {n}: {q}와 {l}을 연결한다',tray([(q,'1'),(l+' 12V','1'),('1N5822','1'),('10kΩ','1')])+channel_diagram(n)+
        steps([f'전원을 모두 뽑고 {q} VIN에 {group} 분기 +12V, GND에 같은 분기의 GND를 연결한다.',f'{l} 코일 두 끝을 V+와 V-에 잇고, 다이오드 띠는 V+, 반대 끝은 V-에 잇는다.',f'Uno {d} → {q} SIG를 잇는다. 10kΩ 저항은 SIG와 GND 사이에 잇는다. 저항은 방향이 없다.'])+
        check(f'이 채널 점 번호 {n}, Uno {d}, 다이오드 띠 방향을 소리 내 읽고 체크한다. 통전 시험은 아직 하지 않는다. □'))

page('17','ULN2003와 모터를 연결한다',tray([('ULN2003','1'),('28BYJ-48 5V','1'),('점퍼선','4')])+
    '<div class="pair">'+image('detail-1287090-3.jpg','판매처 ULN2003. IN1~4와 +/- 확인. 5-12V 인쇄가 있어도 이번 5V 모터에는 5V만 공급.')+image('detail-1287091-2.jpg','모터의 흰 5핀 플러그를 보드의 맞는 소켓에 연결.')+'</div>'+
    table(['Uno','ULN2003','전원/플러그'],[['D8','IN1','LM2596 OUT+ → 보드 +'],['D9','IN2','LM2596 OUT- → 보드 -'],['D10','IN3','5핀 플러그는 걸림 모양이 맞는 방향'],['D11','IN4','모터 연결·분리는 전원을 끈 뒤']])+
    check('상수 4096스텝/회전을 완제품 이동 거리로 확정하지 않는다. 기어비 오차·미끄럼·롤러 실제 지름을 포함해 이동 거리를 보정해야 한다.'))

page('18','전원을 넣기 전 검사',table(['상태','멀티미터 검사 / 눈으로 확인','기록'],[
    ['어댑터·USB 모두 분리','TB1 +와 GND에 지속적인 낮은 저항/도통이 없는지. 커패시터 충전 반응과 구분','□'],
    ['S1 OFF / ON','DC +에서 TB1 +까지 OFF 단선 / ON 연결','□'],['모듈 6개','VIN ↔ V+가 도통하는 동일 보드인지 확인','□'],
    ['모듈 6개','V-가 GND와 영구 단락되어 있지 않은지 확인','□'],['신호','D2~D7이 각각 정확히 하나의 SIG로 가는지','□'],
    ['다이오드 6개','띠(K)가 모두 V+ 쪽, 금속 노출은 절연','□'],['전선','전력선 연결부는 당겨도 빠지지 않음. 가는 점퍼로 코일 전류를 흘리지 않음','□'],
    ['5V','LM2596 OUT+와 Uno 5V를 서로 묶지 않았음','□']])+
    '<p>처음 쓰는 멀티미터는 모델별 사용설명서로 DC 전압·저항·도통 범위를 확인한다. 전류(A) 모드로 전원 +와 -를 가로질러 대면 단락된다.</p>'+
    hold('검사 결과가 다르거나 부저가 계속 울리는 이유를 모르면 전원을 넣지 말고 학교 담당자에게 연결도를 보여준다.'))

page('19','USB만 연결해 OFF부터 확인',steps([
    '외부 12V는 끄고 플러그도 뽑아 둔다. Uno는 USB로만 PC에 연결한다.',
    'Arduino IDE에서 보드 Arduino Uno와 실제 포트를 선택한다. software/ALL_OFF_ONLY/ALL_OFF_ONLY.ino를 연다.',
    '컴파일·업로드 후 D2~D7 전압이 GND 기준 LOW인지 확인한다. 이 스케치는 모터와 솔레노이드를 켜는 코드를 포함하지 않는다.',
    'USB 리셋·재연결 시에도 저항 풀다운이 남아 있는지 확인한다. 외부 전원은 아직 분리한 상태다.'
    ])+table(['파일','기능 / 검증 상태'],[['ALL_OFF_ONLY.ino','출력 핀을 LOW로 설정. 현재 문서 생성 때 정적 검사만 함. 실제 보드 컴파일·업로드는 아직 수행하지 않음'],['Uno 핀','D2~D11 및 예비 A2/A3 모두 LOW. 코일 통전 명령 없음'],['다음 단계','실물 회로·보드 확인 후 담당자 입회하에 전원 검증']])+
    check('스케치가 업로드되었다고 기구부가 완성된 것은 아니다. 이 책에 자동 출력 펌웨어가 포함된 것으로 해석하지 않는다.'))

page('20','IRF520 구동 가능 여부를 판정한다',
    '<p class="lead">현재 부품만으로 자동 동작을 확정하기 전의 필수 시험</p>'+
    table(['근거','의미'],[['Vishay IRF520: RDS(on) 보증 조건 VGS=10V','Uno의 약 5V 신호에서 낮은 손실을 보장한다는 뜻이 아님'],['문턱전압은 매우 작은 시험 전류 기준','문턱전압보다 높다고 솔레노이드 전류를 충분히 흘리는 것은 아님'],['판매처: 1A 초과에 방열판 필요','TAU 표기 1.6A / 사진 라벨 2A. 보유 방열판은 미확인'],['추가 구매 금지','새 MOSFET·방열판·드라이버를 있는 부품처럼 추가하지 않음']])+
    steps(['먼저 전원을 끈 상태의 회로 검사와 USB OFF 시험을 끝낸다.','장착하지 않은 코일과 움직이는 플런저가 튀지 않게 고정한다. 전기·계측 담당자가 짧은 단발 펄스 시험 방법을 준비한다.','권장 초기 시험 조건은 20ms 단발, 충분한 냉각 간격이다. 이 책에는 미검증 통전 프로그램을 넣지 않았다.','켜진 동안 코일 양단 전압·Q의 VDS·피크 전류를 파형으로 측정한다. 보통 멀티미터만으로 20ms 피크를 판정할 수 없다.'])+
    hold('예비 합격 목표: 코일 전압 ≥실측 공급 전압의 90%, VDS ≤0.5V. 이는 이 설계의 시험 목표이며 제조사 보증값이 아니다. 실패하면 이 회로로 자동 출력 불가. 측정 없이 통전 시간을 늘리지 않는다.'))

page('21','Uno 장착대의 전체 순서',tray([('B01 합판','1'),('F01 발','3'),('S01 간격재','3'),('M3x20 / 너트 / 와셔','각 3')])+
    image('08_exploded.png','위에서 아래: 볼트 → 와셔 → Uno PCB → 간격재 → 합판 → 너트를 담은 발.','hero')+
    check('이 장착대는 전체 프린터 베이스가 아닌 전자부품 정리용 부분 조립품이다. 3점 지지이며, 헤더 옆에 가까운 네 번째 구멍은 사용하지 않는다.'))

page('22','합판 B01을 가공한다',drill_template()+
    table(['구멍','왼쪽 아래 기준 X / Y (mm)','가공'],[(f'H{i}',f'{x:.2f} / {y:.2f}','Ø3.4 관통, 맞춤 시험 후') for i,(x,y) in enumerate(verification['mounts_on_base_mm'],1)])+
    steps(['합판에서 100x80mm 조각을 준비한다. 원자재는 주문서 400x600x6mm이다. 남은 판은 프린터용으로 보관한다.','이 페이지를 100% / 실제 크기로 출력한다. 인쇄된 100mm 확인선이 자로 정확히 100mm인지 먼저 잰다.','실제 Uno를 종이 도면과 겹쳐 세 구멍이 일치하는지 확인한 뒤 가공실에서 천공한다.'])+
    hold('페이지 맞춤 인쇄 또는 실제 보드와 구멍이 다르면 이 종이를 천공 지그로 쓰지 않는다. 화면 표시 배율은 실제 크기 검증이 아니다.'))

page('23','PLA 간격재와 발을 출력한다','<div class="pair">'+image('13_spacer.png','S01: 높이 5 / 바깥 Ø6 / 구멍 Ø3.4mm. 3개 출력.')+image('12_foot_nut_exploded.png','F01: 바깥 Ø12 / 높이 8 / 너트 포켓 AF6, 깊이 2.8mm. 3개 출력.')+'</div>'+
    steps(['FIT_CHECK_STL에서 S01을 3개, F01을 3개 슬라이서에 넣는다. 단위는 mm, 배율은 100%다.','평평한 면을 바닥에 놓고 출력한다. F01은 너트 포켓이 위를 향하게 둔다. 초기 시험은 층높이 0.2mm, 벽 3줄을 출발값으로 삼는다.','출력 후 실제 M3 볼트가 손으로 통과하고 너트가 포켓에 들어가는지 확인한다. 억지로 끼우지 않는다.'])+
    check('출력 수축은 프린터마다 다르다. 맞지 않으면 C01 시험편 결과로 구멍을 수정한다. STL을 출력했다는 이유만으로 공차가 맞는다고 판정하지 않는다.'))

page('24','발 3개에 너트를 넣는다',tray([('F01','3'),('M3 너트','3')])+image('12_foot_nut_exploded.png','그림의 너트를 발 윗면 육각 포켓으로 내려 넣는다. 분해도 간격은 조립 순서를 보여주기 위한 것.','hero')+
    steps(['발의 육각 구멍이 위를 향하게 놓는다.','너트를 육각 포켓에 평평하게 넣는다. 너트의 구멍과 발 중앙 구멍을 맞춘다.','발 3개를 합판 밑의 H1~H3 구멍 아래에 놓는다. 아직 나사로 고정되지 않아 움직일 수 있다.'])+
    check('너트가 기울거나, 발 윗면보다 튀어나오거나, 포켓 안에서 헛돌면 다음 조립을 진행하지 않는다.'))

page('25','합판 위에 간격재를 놓는다',tray([('B01','1'),('S01','3'),('너트를 넣은 F01','3')])+image('03_spacers.png','세 구멍 위에 같은 높이의 간격재를 놓는다. 아래 발은 이 시점에서 일부 가려진다.','hero')+
    steps(['합판을 받치면서 너트를 넣은 발 3개를 각 구멍 아래에 맞춘다.','합판 위의 H1·H2·H3에 S01을 하나씩 올린다. 간격재 구멍과 합판 구멍이 통한다.'])+
    check('세 간격재 높이가 모두 같고, 아래 발의 너트와 위 구멍이 같은 축에 있는지 확인한다.'))

page('26','Uno를 세 간격재 위에 올린다',tray([('Arduino Uno','1')])+image('04_board.png','보드 밑면은 합판에 직접 닿지 않고 높이 5mm 간격재 위에 놓인다.','hero')+
    steps(['USB 케이블을 뽑은 보드를 잡는다. 보드 위 전자부품을 누르지 말고 가장자리를 잡는다.','공식 Uno R3와 같은 세 장착구멍을 S01 위에 맞춰 올린다.','보드 밑의 납땜 다리·핀·금속이 합판이나 볼트 주변에 닿지 않는지 옆에서 확인한다.'])+
    hold('CAD는 보드 외곽·구멍·헤더만 포함한다. 생략된 USB 잭·DC 잭·IC·납땜 다리의 실물 간섭도 반드시 확인한다. 보드가 다르면 억지로 눌러 끼우지 않는다.'))

page('27','와셔와 볼트로 고정한다',tray([('M3x20 유두볼트','3'),('M3 와셔','3')])+image('05_washers_bolts.png','세 볼트를 위에서 넣고 아래 발의 너트에 물린다. 볼트 나사산은 CAD에서 생략했다.','hero')+
    steps(['각 볼트에 와셔 한 장씩을 끼운다. 금속 와셔가 보드의 부품·핀·구리 패턴에 닿는지 확인한다.','보드 → S01 → 합판 → F01 안의 너트 순서로 볼트를 통과시킨다. 아래 발을 손으로 받친다.','세 볼트를 번갈아 조금씩 조인다. 보드가 휘지 않고 흔들림이 없어지는 지점에서 멈춘다.'])+
    check('전동공구로 강하게 조이지 않는다. 실제 와셔가 너무 크거나 다른 부품과 닿으면 이 조립은 승인하지 않는다.'))

page('28','위와 아래를 모두 검사한다','<div class="pair">'+image('07_top.png','위: 세 곳만 체결. 나머지 공식 장착구멍은 비워둔다.')+image('15_bottom.png','아래: 발 3개가 평평하게 바닥에 닿아 볼트 끝을 보호한다.')+'</div>'+
    image('06_complete.png','부분 조립 완료 모습. 사진 속 색상은 부품 식별용이며 실제 PLA·합판 색상을 보증하지 않는다.','medium')+
    check('보드가 흔들리지 않음 □ / 보드 휨 없음 □ / 금속 접촉 없음 □ / 볼트 끝이 발 밑으로 나오지 않음 □ / USB 케이블 연결 공간 있음 □'))

page('29','C01 맞춤 시험편을 쓴다',tray([('C01 PLA 시험편','1'),('Ø2 환봉','1'),('M3 볼트','1'),('실리콘 튜브','보유분')])+
    image('10_fit_coupon.png','시험편 80x35x4mm. 오른쪽 기둥은 Ø7.8과 Ø8.0, 높이 12mm. 낮은 하중의 맞춤 확인용.','medium')+
    table(['시험편 좌표 / 형태','치수 (mm)','기록'],[['X8 / 21 / 34 / 47, Y8 구멍','Ø2.0 / 2.1 / 2.2 / 2.3','환봉 통과: ______'],['같은 X, Y24 구멍','Ø3.0 / 3.2 / 3.4 / 3.6','M3 통과: ______'],['X61 / 73, Y17.5 기둥','Ø7.8 / 8.0','튜브 맞춤: ______']])+
    check('좌표 기준은 시험편 위에서 본 왼쪽 아래 모서리. 기둥을 롤러 축으로 사용하는 설계가 아니다. 튜브는 무리하게 잡아 늘리지 말고 짧게 끼워 맞춤만 확인한다.'))

page('30','솔레노이드 치수가 서로 다르다','<div class="pair">'+image('detail-14040474-3.jpg','판매처 도면 A: 길이 27, 높이 22, 구멍 간 X14.5/Y12, M3.')+image('detail-14040474-4.jpg','판매처 도면 B: 길이 26, 단면 22x25, 구멍 간 X15/Y12, M3x0.5.')+'</div>'+
    table(['같은 판매 페이지의 항목','표기'],[['본문 크기','15(W)x17.2(H)x30(L)mm'],['본문 전류 / 사진 12V 라벨','1.6A / 2A'],['도면의 힘','스트로크와 통전율에 따라 변함. 20N이 전 구간에서 나오는 것이 아님']])+
    hold('세 자료 중 무엇이 실제 납품품인지 아직 확인되지 않았다. 따라서 이 치수로 솔레노이드 고정구를 바로 뚫거나 전체 프린터용 STL을 확정하지 않았다.'))

page('31','기구부 치수는 이 항목을 잰다',table(['부품','mm 단위로 확인할 항목','기록'],[
    ['솔레노이드 1개','금속 몸통 가로 / 세로 / 길이','____ / ____ / ____'],['솔레노이드 바닥','고정구멍 중심 간 X / Y, 나사 깊이','____ / ____ / ____'],
    ['솔레노이드 포크','핀 구멍 지름 / 포크 안쪽 간격','____ / ____'],['플런저','전원 OFF 위치에서 실제 사용 가능한 당김 거리','____'],
    ['학교 롤러 2개 각각','고무 바깥 지름 / 전체 길이 / 구르는 폭','____ / ____ / ____'],['롤러 축','축 포함 여부 / 지름 / 돌출 길이 / 양쪽 형상','____ / ____ / ____'],
    ['28BYJ 축','축 외경 / 평면 사이 치수 / 돌출 길이','____ / ____ / ____'],['A4 3mm 판','재질 이름 / 실제 두께','____ / ____']])+
    steps(['자 눈금만으로 애매한 값은 확정하지 않고 범위를 기록한다. Ø1.5 펀치·미세 가이드는 캘리퍼스 등 더 적합한 도구가 필요하다.','솔레노이드 내부에 볼트를 끝까지 넣어 나사 깊이를 알아내지 않는다. 코일을 손상시킬 수 있다.','SRS의 약 2:1 지렛대는 목표 비율이며, 실제 힘·정렬·마찰 시험 전 완성 기구로 간주하지 않는다.'])+
    check('현재는 이 표의 실측값이 모두 미제공 상태다. 문서에 값이 없는 부분을 사진 비율로 추정해 가공 치수로 바꾸지 않는다.'))

page('32','6점 헤드는 왜 아직 제작 보류인가',
    svg(rect(30,40,190,65,'6개 솔레노이드')+rect(320,40,190,65,'약 2:1 지렛대')+rect(620,40,190,65,'6개 펀치')+line(220,73,320,73,arrow=True)+line(510,73,620,73,arrow=True)+rect(90,220,260,65,'위쪽 암형 다이')+rect(480,220,270,65,'다이 해제 후 종이 이동')+line(350,253,480,253,arrow=True)+txt(420,160,'이 그림은 기능 순서. 실물 조립 형상이나 제작 도면이 아님.',18,anchor='middle')+txt(420,355,'힘 · 스트로크 · 복귀 · 가이드 마찰 · 다이 해제를 실제로 검증해야 함',19,anchor='middle'),h=400)+
    table(['아직 없는 검증','확정 없이 제작하면 생기는 문제'],[['힘-스트로크 실측','당기는 힘이 부족해 점이 안 나오거나 통전 시간을 늘리게 됨'],['펀치·가이드 공차와 복귀','지름 2mm 환봉을 바로 좁은 6점 배열에 넣을 수 없음. 끝단 가공·지지 설계 필요'],['위쪽 다이의 고정/해제','종이를 움직일 때 이미 만든 돌출점을 눌러 평평하게 만들 수 있음'],['6개 링크의 3차원 간섭','평면의 연결선이 겹치지 않아도 실제 몸통·볼트·레버는 충돌할 수 있음']])+
    hold('이 책의 Uno 장착대를 만들 수 있다는 사실은 6점 헤드가 동작한다는 증명이 아니다. 기존 Rev A의 개념도도 이 실측과 시험을 대신하지 않는다.'))

page('33','SRS와 달라진 점을 기록한다',table(['SRS','보유 부품 기준 설계 / 상태'],[
    ['NEMA17 + A4988','28BYJ-48 5V + ULN2003 + LM2596. 사용자 선택 반영'],['X축 시작 기준점 검출','현재 검출 구조가 없어 자동 HOME 미지원. 보유 재료로 검출기를 만들려면 별도 설계·시험 필요. 수동 정렬은 SRS와의 차이'],
    ['셀마다 자동 고정·찍기·해제·이동','다이 개폐 기구 및 검출 검증 전. 수동 개폐를 자동 완료처럼 표시하지 않음'],['12V 5A / coil당 1.6A','실제 부품 사진은 2A 표기도 있음. 1개씩 구동 원칙 유지'],
    ['한 번 통전 100ms 이하','100ms는 상한. 실제 성형 시간 확정값 아님. 장시간·연속 통전 금지'],['USB 중단·STOP·기동 시 OFF','풀다운과 상태 제어 필요. 현재 제공 펌웨어는 ALL_OFF_ONLY뿐'],
    ['점자 변환·한 줄 자동 출력','변환기·최종 프로토콜·자동 출력 펌웨어는 이 부분 조립판의 완료 범위가 아님']])+
    check('이번 책은 사용자 조건을 숨기지 않고 반영한 작업 기록이다. 원래 SRS를 자동으로 충족했다고 선언하지 않는다.'))

page('34','추가 구매 없이 가능한지 판정한다',table(['조건','현재 근거','판정'],[
    ['CAD 비용','로컬 FreeCAD + 로컬 MCP 실행 검증','0원 사용 가능'],['새 전자부품 구매','이번 배선도에 주문서 밖 새 부품을 추가하지 않음','준수'],['Uno/USB 보유','SRS에 있으나 주문서에 없음','미확인'],['실물 모듈 연결','사진·핀 이름·도통 확인 필요','미시험'],['IRF520 + TAU 조합','5V 게이트 / 전류·발열 문제','미검증'],['롤러·축 연결','부품 2개만 기재, 치수 없음','설계 보류'],['프린터 6점 동작','힘·공차·복귀·다이 개폐 미검증','완료 아님']])+
    '<p>새 부품을 사지 않는 조건과 현재 부품으로 모든 SRS를 충족한다는 주장은 다르다. 확인·시험에서 실패하면 기존 부품을 재사용하는 재설계가 필요하며, 실패를 숨기고 다음 조립으로 넘길 수 없다.</p>'+
    check('지금 진행 가능한 작업은 부품 분류, 전원 OFF 검사, Uno 보유 확인, 치수 기록, C01 맞춤 시험, 실제 보드가 맞을 때의 Uno 장착대 조립이다.'))

page('35','파일과 근거를 함께 보관한다',table(['파일/폴더','내용'],[
    ['uno_assembly_book.html','이 책의 확대 가능한 오프라인 HTML'],['../pdf/uno_assembly_book_revB.pdf','인쇄용 PDF. 22번 페이지의 확인선을 재어 100% 인쇄 검증'],
    ['../freecad/uno_revB/uno_mount_fit_check.FCStd','수정 가능한 실제 CAD 부분 조립품'],['../freecad/uno_revB/uno_mount_fit_check.step','다른 CAD에서 열 수 있는 교환 파일'],['../freecad/uno_revB/FIT_CHECK_STL','S01 3개 + F01 3개 + C01 1개. 모두 맞춤 시험용'],
    ['../head_revC/head_assembly_review.html','6점 헤드의 실제 CAD·조립 순서 검토 부록. 제작 보류 상태'],
    ['wiring_revB.csv / release_status.json','전선별 연결과 현재 검증 상태'],['software/ALL_OFF_ONLY','켜지지 않는 초기 확인용 스케치']])+
    '<p class="sources">근거: 프로젝트 부품주문서.pdf 1~5쪽, SRS의 2.5·3.2·3.3절. Arduino UNO 공식 CAD: UNO-TH_Rev3e.brd (CC BY-SA 4.0), <a href="https://docs.arduino.cc/hardware/uno-rev3/">docs.arduino.cc/hardware/uno-rev3</a>. IRF520: <a href="https://www.vishay.com/docs/91017/irf520.pdf">Vishay IRF520 데이터시트</a>. 판매처: devicemart.co.kr 상품 14040474, 1327605, 1287090, 1287091. 사진·도면은 해당 판매처 자료이며 부품 식별·조립 대조용으로만 포함했다.</p>'+
    '<p>FreeCAD 모델과 렌더: 이 PC에서 로컬 MCP로 생성. AI 이미지 생성·Zoo API 사용 없음. CAD 형상 유효성 및 모델링된 부품 간 부피 간섭 검사는 통과했으나, 생략된 전자부품·실물 공차·하중·실제 조립은 검증 전이다.</p>')

wires.extend([
    {'id':'P01','from':'Adapter.DC+','to':'F1.input','net':'DC_RAW+','wire':'power cable'},
    {'id':'P02','from':'F1.output','to':'S1.switch_contact_1','net':'FUSED+','wire':'power cable'},
    {'id':'P03','from':'S1.switch_contact_2','to':'TB1.+input','net':'+12V','wire':'power cable'},
    {'id':'P04','from':'Adapter.DC-','to':'TB1.GND_input','net':'GND','wire':'power cable'},
    {'id':'P05','from':'TB1.+branch_D','to':'BUCK.IN+','net':'+12V','wire':'VSF 0.5sq red'},
    {'id':'P06','from':'TB1.GND_branch_D','to':'BUCK.IN-','net':'GND','wire':'VSF 0.5sq blue'},
    {'id':'P07','from':'BUCK.OUT+','to':'ULN.+','net':'+5V_MOTOR','wire':'power wire'},
    {'id':'P08','from':'BUCK.OUT-','to':'ULN.-','net':'GND','wire':'power wire'},
    {'id':'P09','from':'UNO.GND','to':'TB1.GND_branch_D_fanout','net':'GND','wire':'separate signal ground wire'},
    *[{'id':f'M{i}','from':f'UNO.D{i+7}','to':f'ULN.IN{i}','net':f'MOTOR_IN{i}','wire':'signal jumper'} for i in range(1,5)],
    {'id':'M05','from':'ULN.motor_socket','to':'MOTOR.5pin_plug','net':'5_PIN_KEYED','wire':'existing keyed motor harness'},
])
with (OUT / 'wiring_revB.csv').open('w',encoding='utf-8-sig',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=['id','from','to','net','wire']);writer.writeheader();writer.writerows(wires)
status={
    'purchase_new_components':False,'local_cad_cost':0,'hosted_api_used':False,
    'assembly_complete':False,'cad_fixture_fit_check_only':True,
    'actual_hardware_measured':False,'circuit_released_for_actuation':False,
    'unresolved':['Uno and USB ownership','DC adapter output connection','Actual TAU dimensions: source conflicts','School roller and motor shaft interfaces','IRF520 5V drive and cooling','Punch and die force / recovery / lift mechanism'],
    'part_inventory_source':'Original parts order PDF, not a physical stock count',
    'sources':{'arduino':'https://docs.arduino.cc/hardware/uno-rev3/',
               'irf520':'https://www.vishay.com/docs/91017/irf520.pdf',
               'tau':'https://www.devicemart.co.kr/goods/view?no=14040474'},
    'pages':[{'code':c,'title':t,'status':s} for c,t,s,_ in pages],
    'cad_validation':verification,
}
(OUT/'release_status.json').write_text(json.dumps(status,ensure_ascii=False,indent=2),encoding='utf-8')
css='''
@page{size:A4;margin:0}*{box-sizing:border-box}body{margin:0;background:#dce3e8;font-family:"Malgun Gothic",Arial,sans-serif;color:#172b38;word-break:keep-all}a{color:#165ca0}p{font-size:12px;line-height:1.65;margin:9px 0}.sheet{width:210mm;height:297mm;padding:12mm 13mm 14mm;background:white;margin:8mm auto;position:relative;break-after:page;overflow:hidden}.sheet:last-child{break-after:auto}.header{display:flex;align-items:center;border-bottom:2px solid #176979;padding-bottom:9px;gap:14px;margin-bottom:12px}.num{font:700 38px Arial;color:#176979;min-width:55px}.header h1{font-size:22px;line-height:1.35;margin:0}.status{font-size:10px;color:#6d5b43;margin-top:5px}.content{font-size:12px;line-height:1.6}.lead{font-size:16px;font-weight:700}.footer{position:absolute;left:13mm;right:13mm;bottom:7mm;border-top:1px solid #b7c7ce;padding-top:5px;font-size:9px;color:#5f6b72;display:flex;justify-content:space-between}figure{margin:7px 0 10px}figure img{display:block;width:100%;height:102mm;object-fit:contain}figcaption{font-size:10px;line-height:1.5;color:#4c6069;margin-top:5px}.hero img{height:139mm}.medium img{height:100mm}.short img{height:72mm}.module img{height:95mm}.pair{display:grid;grid-template-columns:1fr 1fr;gap:12px}.pair figure img{height:82mm}.pair figcaption{font-size:10px}table{border-collapse:collapse;width:100%;font-size:11px;line-height:1.55;margin:10px 0}td,th{border:1px solid #becdd4;padding:7px 8px;vertical-align:top}th{background:#e5eff4;text-align:left}tr:nth-child(even) td{background:#f8fafb}.tray{display:flex;gap:7px;flex-wrap:wrap;padding:9px;background:#edf3f7;border-radius:5px;margin-bottom:11px}.tray span{border:1px solid #bacbd3;background:white;padding:6px 8px;font-size:11px}.tray b{padding-left:12px;color:#176979}.actions{padding-left:24px;margin:10px 0}.actions li{padding:3px 0 6px 5px;font-size:12px;line-height:1.65}.check,.hold{padding:10px 12px;font-size:11px;line-height:1.65;margin:11px 0}.check{background:#edf5ee;border-left:4px solid #3c7846}.hold{background:#fff1df;border-left:4px solid #ba6726}.check b,.hold b{display:block;margin-bottom:3px}.content>svg{display:block;width:100%;height:auto;max-height:135mm;margin:9px 0}svg text{font-family:"Malgun Gothic",Arial,sans-serif}.template{width:120mm;height:120mm;margin:2mm auto}.template svg{width:120mm;height:120mm;display:block}.sources{font-size:10px;word-break:break-all}.screenbar{padding:15px;text-align:center;font-size:13px;background:#173e52;color:white}.screenbar a{color:white}@media print{body{background:white}.screenbar{display:none}.sheet{margin:0;box-shadow:none}}
'''
css+='figure.cad>svg{display:block;width:100%;height:102mm}figure.cad.hero>svg{height:139mm}.pair figure.cad>svg{height:82mm}'
body=''.join(f'<section class="sheet" id="p{c}"><div class="header"><div class="num">{c}</div><div><h1>{t}</h1><div class="status">{s}</div></div></div><main class="content">{b}</main><div class="footer"><span>Uno 조립서 Rev B · 맞춤 시험판 · 프린터 전체 제작 승인 아님</span><span>{i} / {len(pages)}</span></div></section>' for i,(c,t,s,b) in enumerate(pages,1))
(OUT/'uno_assembly_book.html').write_text('<!doctype html><html lang="ko"><meta charset="utf-8"><title>Uno 조립서 Rev B</title><style>'+css+'</style><div class="screenbar">페이지 번호 00~35 · 확대해서 보기 가능 · 인쇄할 때 A4 / 배율 100% / 머리글·바닥글 끄기</div>'+body+'</html>',encoding='utf-8')
print(json.dumps({'pages':len(pages),'wires':len(wires),'html':str(OUT/'uno_assembly_book.html')},ensure_ascii=False))
