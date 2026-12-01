"""Controller allocation and preflight chapter; no invented calibration/sensors.

Electrical diagrams express logical nets, not unknown module terminal locations.
The original 62-page mechanical/electrical review remains a dated source section.
"""
from pathlib import Path
import csv,json,html,shutil

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/controller_revE';ASSETS=OUT/'assets';ASSETS.mkdir(parents=True,exist_ok=True)
QA=ROOT/'tmp/qa_controller_revE'
emu=json.loads((QA/'emulation.json').read_text(encoding='utf-8'))
build=json.loads((QA/'build.json').read_text(encoding='utf-8'))
geometry=json.loads((ROOT/'output/freecad/uno_revB/official_uno_geometry.json').read_text(encoding='utf-8'))
with (ROOT/'output/design/inventory.csv').open(encoding='utf-8-sig',newline='') as f:
    inventory={int(row['order_no']):row for row in csv.DictReader(f)}
def qty(*ids):return sum(int(inventory[i]['order_quantity_as_written']) for i in ids)
assert qty(2,36)==8 and qty(3,37)==8 and qty(4,42)==20 and qty(5,49)==20

pins=[]
def pin(name,role,status,output=False):pins.append({'pin':name,'role':role,'status':status,'precheck_output':output})
pin('D0','USB serial RX','Reserved for serial')
pin('D1','USB serial TX','Reserved for serial')
for n in range(1,7):pin(f'D{n+1}',f'Q{n} / dot {n}','RevB net; actual actuation unqualified',True)
for n in range(1,5):pin(f'D{n+7}',f'ULN2003 IN{n}','RevB net; actual feed unqualified',True)
pin('D12','STOP/abort input reservation','No contact installed or assumed')
pin('D13','Onboard LED / unused for actuation','Avoid actuator connection; bootloader activity excluded')
pin('A0','HOME input reservation','No detector installed or assumed')
pin('A1','DIE_OPEN input reservation','No detector installed or assumed')
pin('A2','Q7 die-close output reservation','Use order spare set only after mechanical/electrical qualification',True)
pin('A3','Q8 die-open output reservation','Use order spare set only after mechanical/electrical qualification',True)
pin('A4','DIE_CLOSED input reservation','No detector installed or assumed')
pin('A5','Unassigned','No extra sensor function assumed')
assert len(pins)==20 and len({p['pin'] for p in pins})==20

states=[
 {'id':'UNQUALIFIED','action':'All actuator output commands LOW','entry':'Boot/reset/STOP/fault/communication loss',
  'exit':'Hardware release and real runtime implementation are missing'},
 {'id':'VERIFY_OPEN','action':'No dot pulse or feed until open state verified','entry':'HOME or blank cell',
  'exit':'OPEN true, CLOSED false; qualified sensing/timeout required'},
 {'id':'HOME','action':'Bounded home search, with clear-then-assert proof if initially active','entry':'Open die and qualified sensing',
  'exit':'Stable home detection before time/step/travel limit'},
 {'id':'READY','action':'Accept one command at a time; no automatic retry','entry':'Successful HOME',
  'exit':'Valid cell within calibrated travel and line limit'},
 {'id':'CLOSE','action':'Q7 only, measured pulse <=100ms; then all solenoids OFF','entry':'Nonzero cell, valid HOME, feed stopped',
  'exit':'Closed feedback valid and OPEN inactive'},
 {'id':'DOTS','action':'Only selected dots1..6 in order, one solenoid maximum including Q7/Q8',
  'entry':'Closed state verified','exit':'Every selected punch returned by a validated method'},
 {'id':'OPEN','action':'Q8 only, measured pulse <=100ms; then all solenoids OFF','entry':'All punches safely returned',
  'exit':'Open feedback valid and CLOSED inactive'},
 {'id':'FEED','action':'No solenoid energized; calibrated cell travel only','entry':'Open die and verified punch clearance',
  'exit':'Motor command complete, position within qualified travel'},
 {'id':'DONE','action':'Completion response only now','entry':'Whole clamp/print/release/feed sequence finished',
  'exit':'Next single command; current precheck NEVER sends real DONE or OK'}]
contract={'revision':'E','status':'Engineering proposal; no actual runtime or assembly release',
 'inventory_source':'Original order PDF; physical counts and dimensions unverified',
 'spares_reassigned_conditionally':{'TAU_12V':2,'IRF520':2,'1N5822':2,'10kOhm':2},
 'counts_if_all_eight_channels_qualified':{'TAU_used':8,'TAU_unassigned':0,'IRF520_used':8,'IRF520_unassigned':0,
    '1N5822_used':8,'1N5822_unassigned':12,'10kOhm_used':8,'10kOhm_unassigned':12,
    '28BYJ_used':1,'28BYJ_unassigned':1,'ULN2003_used':1,'ULN2003_unassigned':1},
 'pins':pins,'states':states,'solenoid_simultaneous_max_including_open_close':1,
 'srs_single_pulse_limit_ms':100,'srs_initial_test_range_ms':[20,80],
 'actual_qualified_settings':{k:None for k in ['dot_pulse_ms','close_pulse_ms','open_pulse_ms','coil_cooldown_ms',
    'punch_return_method_and_limit','driver_temperature_limit','coil_temperature_limit',
    'home_detection_method','home_timeout_ms','home_step_limit','feed_steps_per_mm','feed_step_period_us',
    'feed_travel_limit_mm','maximum_cells_per_line','open_closed_sensor_mounting_and_thresholds']},
 'proposed_protocol_policy':{'precheck_baud':115200,'format':'ASCII LF or CRLF, max31 printable chars',
    'mask':'Exactly2 hex digits,00..3F','real_runtime_protocol_finalized':False,
    'retry':'No automatic retry of ambiguous actuation; STOP, re-home and inspect job. Runtime duplicate guard still required.',
    'precheck_commands':'PING STATUS INPUTS VERSION HELP PLAN xx STOP or !; motion commands rejected'},
 'power_budget':'I_adapter = I_active_TAU + (5V*I_motor)/(V_adapter*eta_buck) + I_misc; measure all inputs, do not insert guessed efficiencies/currents',
 'release_gaps':['Actual solenoid mount/fork/force and IRF5205V performance','Actual feedback structure and qualification',
    'Punch return and die clearance','Actual roller/coupler/travel calibration','Thermal duty limits and timeout behavior',
    'Actual runtime, duplicate protection and hardware pulse measurement'],
 'physical_actuation_verified':False,'printer_complete':False}
(OUT/'control_contract.json').write_text(json.dumps(contract,ensure_ascii=False,indent=2),encoding='utf-8')
with (OUT/'pin_allocation.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=pins[0].keys());w.writeheader();w.writerows(pins)

# Reserved extension has nine logical connections per channel. No terminal-board
# fanout capacity or module physical pin order is inferred from logical nets.
extension=[]
for n,uno,role in [(7,'A2','DIE_CLOSE'),(8,'A3','DIE_OPEN')]:
    for suffix,origin,target,net in [
      ('P','+12V fused/switched bus',f'Q{n}.VIN','+12V'),
      ('G','Common GND bus',f'Q{n}.GND','GND'),
      ('L+',f'Q{n}.V+',f'L{n}.coil_plus','+12V'),
      ('L-',f'Q{n}.V-',f'L{n}.coil_minus',f'SWITCHED_{n}'),
      ('S',f'UNO.{uno}',f'Q{n}.SIG',role),
      ('R1',f'R{n}.1',f'Q{n}.SIG',role),('R2',f'R{n}.2',f'Q{n}.GND','GND'),
      ('DK',f'DF{n}.K_band',f'Q{n}.V+','+12V'),('DA',f'DF{n}.A',f'Q{n}.V-',f'SWITCHED_{n}')]:
        extension.append({'id':f'Q{n}-{suffix}','from':origin,'to':target,'net':net,
            'status':'RESERVED ONLY; no install/power instruction; actual parts and fanout unqualified'})
with (OUT/'reserved_wiring.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=extension[0].keys());w.writeheader();w.writerows(extension)

def txt(x,y,s,size=18,color='#173746',anchor='start'):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}">{html.escape(str(s))}</text>'
def line(x,y,xx,yy,color='#315766',width=3):return f'<line x1="{x}" y1="{y}" x2="{xx}" y2="{yy}" stroke="{color}" stroke-width="{width}"/>'
def svg(name,body,w=900,h=580):
    (ASSETS/(name+'.svg')).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" font-family="Malgun Gothic,Arial,sans-serif"><rect width="100%" height="100%" fill="white"/>{body}</svg>',encoding='utf-8')

# Header pad locations copied by coordinates from Arduino's official Eagle CAD.
def pos(x,y):return 75+x*7,75+(53.34-y)*7
body='<rect x="75" y="75" width="480" height="374" fill="#eaf3f5" stroke="#176979" stroke-width="2"/>'
body+=txt(315,245,'UNO Rev3',32,anchor='middle')+txt(315,278,'공식 헤더 좌표 / 안내용 외곽',17,anchor='middle')
for h in geometry['headers']:
    for p in h['pins']:
        x,y=pos(p['x'],p['y']);net=p['net'] or 'NC'
        label={'SS':'D10','MOSI':'D11','MISO':'D12','SCK':'D13','AD4/SDA':'A4','AD5/SCL':'A5','+5V':'5V','+3V3':'3V3'}.get(net,net.replace('IO','D').replace('AD','A'))
        if h['name']=='POWER' and p['pad']=='2':label='IOREF'
        color='#b86822' if label in ['A2','A3'] else '#176747' if label in [f'D{i}' for i in range(2,8)] else '#713ca6' if label in [f'D{i}' for i in range(8,12)] else '#667783'
        body+=f'<circle cx="{x}" cy="{y}" r="4" fill="{color}"/>'
        yy=y-11 if p['y']>25 else y+11;anchor='start' if p['y']>25 else 'end'
        body+=f'<text x="{x}" y="{yy}" font-size="14" text-anchor="{anchor}" fill="{color}" transform="rotate(-90 {x} {yy})">{label}</text>'
for x,y,d in geometry['holes_mm']:
    xx,yy=pos(x,y);body+=f'<circle cx="{xx}" cy="{yy}" r="{d*3.5}" fill="white" stroke="#315766"/>'
for y,s,c in [(125,'D2~D7: 점1~6','#176747'),(175,'D8~D11: ULN2003','#713ca6'),(225,'A2: Q7 닫기 예약','#b86822'),(270,'A3: Q8 열기 예약','#b86822'),(330,'A0 / A1 / A4: 검출 예약','#667783'),(375,'D12: 정지 입력 예약','#667783'),(420,'D0 / D1: USB serial','#667783')]:
    body+=txt(580,y,s,18,c)
body+=txt(75,535,'헤더 위치만 공식 CAD 기준. 부품 실루엣·배선 길이·모듈 단자 위치를 나타내지 않는다.',16)
svg('pin_map',body,h=565)

for n,uno,role in [(7,'A2','닫기'),(8,'A3','열기')]:
    b=txt(30,32,f'예약 회로: Q{n} / L{n} / Uno {uno} / 다이 {role}',24,'#95521d')
    b+='<rect x="270" y="100" width="250" height="315" fill="#fff3e6" stroke="#9e612c" stroke-width="2" stroke-dasharray="7 4"/>'
    for x,y,s in [(288,143,f'Q{n} IRF520 모듈'),(286,188,'VIN'),(463,188,'V+'),(463,293,'V-'),(286,280,'SIG'),(286,390,'GND'),(370,390,'VCC 미연결')]:b+=txt(x,y,s,18)
    b+=line(310,183,460,183,'#b52e3d',4)+txt(388,171,'내부 공통은 보드판 확인',12,anchor='middle')
    b+=line(65,183,270,183,'#b52e3d',5)+txt(30,162,'퓨즈·스위치 뒤 +12V',18,'#b52e3d')
    b+=line(520,183,640,183,'#b52e3d',5)+line(640,183,640,220,'#b52e3d',5)
    b+='<rect x="580" y="220" width="120" height="65" fill="#fff2cf" stroke="#315766"/>'+txt(640,259,f'L{n} 코일',19,anchor='middle')
    b+=line(640,285,640,325,'#165ca0',5)+line(640,325,540,325,'#165ca0',5)+line(540,325,540,288,'#165ca0',5)+line(540,288,520,288,'#165ca0',5)
    b+=line(640,183,780,183,'#b52e3d',4)+line(780,183,780,232,'#b52e3d',4)
    b+='<rect x="766" y="232" width="28" height="60" rx="5" fill="#333"/><rect x="766" y="239" width="28" height="7" fill="#ddd"/>'
    b+=line(780,292,780,325,'#165ca0',4)+line(780,325,640,325,'#165ca0',4)
    b+=txt(731,212,'K 띠',17,'#b52e3d')+txt(720,355,'A / 1N5822',17,'#165ca0')
    b+=line(55,275,270,275,'#176747',4)+txt(30,253,f'UNO {uno}',20,'#176747')
    b+=line(160,275,160,300,'#176747')+'<rect x="150" y="300" width="20" height="53" fill="white" stroke="#315766"/>'+txt(182,330,'10kΩ',18)
    b+=line(160,353,160,390,'#165ca0')+line(55,390,270,390,'#165ca0',4)+txt(30,434,'Uno GND와 구동부 GND 공통',18,'#165ca0')
    b+=txt(30,488,'논리 연결만 표시. 실물 단자 인쇄·모듈판·분배 단자 용량·5V 구동 검증 전 배선 보류.',16,'#95521d')
    svg(f'channel{n}',b,h=510)

# Stage sequence, not a timing chart or a photograph of working hardware.
b=txt(30,28,'동작 순서 설계안 / 시간축 아님 / 실제 제어 미구현',21,'#95521d')
stages=[('HOME 검증','열림 확인 후 기준점 검출'),('닫기 Q7','1회 통전 → OFF → 닫힘 확인'),('선택 점만 순서대로','DOT1 → 복귀 → DOT3 → 복귀 → DOT5 → 복귀'),('열기 Q8','1회 통전 → OFF → 열림 확인'),('이송','펀치 간극 확인 후 보정된 셀 거리'),('완료 응답','모든 단계가 끝난 뒤에만 전송')]
for i,(a,sub) in enumerate(stages):
    y=55+i*83
    b+=f'<rect x="165" y="{y}" width="570" height="64" rx="6" fill="#edf4f6" stroke="#2a6473"/>'+txt(450,y+25,a,20,anchor='middle')+txt(450,y+48,sub,15,anchor='middle')
    if i<5:b+=line(450,y+64,450,y+83)+f'<path d="M444 {y+76}l6 7 6 -7" fill="none" stroke="#315766" stroke-width="2"/>'
b+=txt(20,590,'어느 단계든 STOP·오류·통신 상실: 모든 코일·모터 명령 OFF, 위치 무효화, 재원점 전 재개 금지.',16)
svg('sequence',b,h=610)

# Expected dot patterns use the same reading-face coordinates as the saved CAD.
with (ROOT/'output/freecad/head_revD/point_coordinates.csv').open(encoding='utf-8-sig',newline='') as f:
    point_coords=list(csv.DictReader(f))
mask_by_hex={m['hex']:m for m in emu['results'][1]['masks']}
b=txt(20,22,'읽는 면의 기대 점형 / 확대 기호 / 실제 돌출 크기를 나타내지 않음',19)
for column,hexmask in enumerate(['00','01','15','3F']):
    cx=112+column*225
    b+=txt(cx,52,'PLAN '+hexmask,20,anchor='middle')
    selected=mask_by_hex[hexmask]['dots']
    for p in point_coords:
        n=int(p['dot']);x=cx+float(p['read_x'])*18;y=126+float(p['read_y'])*18
        fill='#176979' if n in selected else '#fff'
        b+=f'<circle cx="{x}" cy="{y}" r="9" fill="{fill}" stroke="#176979" stroke-width="1.8"/>'
        b+=txt(x+(-18 if n<=3 else 18),y+5,str(n),15,anchor='end' if n<=3 else 'start')
    b+=txt(cx,201,'선택 '+('·'.join(map(str,selected)) if selected else '없음'),16,anchor='middle')
svg('expected_masks',b,h=225)

b=txt(30,27,'USB만 점검할 때 / 논리 블록도 / 실물 배치 아님',21)
for x,y,w,h,s in [(40,75,210,85,'PC USB'),(540,75,290,85,'UNO_PRECHECK / Uno'),
    (40,250,210,85,'12V 어댑터'),(540,250,290,85,'코일·드라이버·모터')]:
    b+=f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#edf3f6" stroke="#315766"/>'+txt(x+w/2,y+h/2+6,s,19,anchor='middle')
b+=line(250,117,540,117,'#176979',5)+txt(395,98,'USB만 연결',18,'#176979',anchor='middle')
b+=line(250,292,540,292,'#9b7772',3)+txt(395,274,'12V 연결 분리',18,'#9b3224',anchor='middle')
b+=line(395-10,282,395+10,302,'#a53125',4)+line(385,302,405,282,'#a53125',4)
b+=line(685,160,685,250,'#9b7772',3)+line(675,195,695,215,'#a53125',4)+line(675,215,695,195,'#a53125',4)
b+=txt(705,210,'신호·GND도 분리',15,'#9b3224')
b+=txt(30,380,'배선을 바꿀 때는 USB와12V 모두 먼저 분리한다. 이 그림은 USB-only 점검 상태다.',17)
svg('usb_precheck',b,h=405)
shutil.copy2(ROOT/'output/head_revD/assets/14_upper_complete.svg',ASSETS/'current_head.svg')
(OUT/'figure_sources.json').write_text(json.dumps({
    'current_head.svg':'Unchanged FreeCAD BRep projection from head_revD/assets/14_upper_complete.svg; same native RevD',
    'pin_map.svg':'Official Arduino Eagle header coordinates from freecad/uno_revB/official_uno_geometry.json; outline is schematic',
    'channel7.svg':'reserved_wiring.csv, Q7 logical nets; module physical pin order and supply part unqualified',
    'channel8.svg':'reserved_wiring.csv, Q8 logical nets; module physical pin order and supply part unqualified',
    'sequence.svg':'control_contract.json engineering state proposal, not actual timing or achieved behavior',
    'expected_masks.svg':'head_revD/point_coordinates.csv reading coordinates + compiled PRECHECK emulation masks; expected symbols only',
    'usb_precheck.svg':'Logical isolation diagram for USB-only precheck, not component shapes or physical layout',
    'AI_created_engineering_images':False},ensure_ascii=False,indent=2),encoding='utf-8')

def table(headers,rows):return '<table><thead><tr>'+''.join(f'<th>{s}</th>' for s in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{s}</td>' for s in row)+'</tr>' for row in rows)+'</tbody></table>'
def fig(name,caption,cls=''):return f'<figure class="{cls}"><img src="assets/{name}.svg"><figcaption>{caption}</figcaption></figure>'
def steps(items):return '<ol>'+''.join(f'<li>{s}</li>' for s in items)+'</ol>'
def hold(s):return '<div class="hold"><b>현재 제작 보류</b>'+s+'</div>'
def check(s):return '<div class="check"><b>확인할 내용</b>'+s+'</div>'
pages=[]
def page(code,title,body):pages.append((code,title,body))

page('E00','개폐 제어와 Uno 검증을 추가한 현재본',
 '<p class="lead">총72쪽: 제어 검토10쪽 + 실제 CAD 기구26쪽 + 회로·Uno36쪽</p>'+
 fig('current_head','현재 기구 Rev D의 실제 CAD 투영. 개폐 솔레노이드·센서 고정부가 만들어졌다는 뜻이 아니다.','cover')+
 '<p>실물 치수를 모르는 상태에서 할 수 있는 작업으로, 빠져 있던 <b>다이 개폐 채널과 Uno 핀 계획</b>을 검토했다. 실제 기구 형상은 Rev D 그대로다. 보유 예비 솔레노이드·IRF520 각2개를 개폐에 쓸 수 있는지 조건부 배정했으며 새 구매 부품은 넣지 않았다.</p>'+
 table(['보려는 내용','이 PDF에서 찾아갈 곳'],[['제어 배정·검증','앞부분 E00~E09 / 실제 쪽1~10'],['레고식 기구 조립 그림','D00~D25 / 실제 쪽11~36'],['전원·6채널 배선·Uno 장착대','회로 편00~35 / 실제 쪽37~72'],['수정 가능한 형상','동봉한 freecad/head_revD의 FCStd·STEP']])+
 check('구판의 “컴파일 확인 전” 설명은 E08의 새 결과로 갱신한다. 공식 Uno용 컴파일과 로컬 AVR 실행은 확인했다. 실제 보드 업로드와 성형·이송은 하지 않았다. 기구 치수와 배선의 다른 제작 보류는 그대로다.')+
 '<p>새 <b>UNO_PRECHECK</b>는 출력 명령을 LOW로 유지한다. 실제 구동 명령에는 오류를 반환하고, <b>PLAN xx</b>에는 계획만 글자로 보여준다. 센서가 연결되었다고 가정하거나 실제 출력 완료처럼 OK를 보내지 않는다.</p>'+
 hold('프린터 전체 제작 승인본은 아니다. 솔레노이드·롤러 실측, Uno·USB 보유 확인, 금속 가공·성형력·복귀·발열·실제 검출·전체 구동 프로그램이 아직 필요하다.'))

page('E01','Uno 핀을 겹치지 않게 배정한다',
 fig('pin_map','초록: 6점, 보라: 모터, 주황: 개폐 출력 예약. 회색 입력은 실제 센서가 있다는 뜻이 아니다.','medium')+
 table(['핀','배정 / 현재 상태'],[['D0·D1','USB serial에 남김'],['D2~D7','Q1~Q6 SIG → 점1~6'],['D8~D11','ULN2003 IN1~IN4'],['A2 / A3','Q7 닫기 / Q8 열기 출력 예약'],['A0 / A1 / A4','HOME / 열림 / 닫힘 입력 예약, 검출부 미설계·미장착'],['D12','정지 요청 입력 예약, 실제 접점 미장착'],['D13 / A5','내장 LED용·미사용 / 미배정']])+
 '<p>PRECHECK는 D2~D11·A2·A3의12개 출력을 LOW로 유지한다. A0·A1·A4·D12는 내부 풀업 입력으로 읽지만, RAW값을 준비 완료나 센서 존재로 해석하지 않는다. D13은 부트로더 동작 가능성이 있어 구동 출력에 쓰지 않는다.</p>')

page('E02','예비품 한 세트를 닫기용으로 예약한다',
 fig('channel7','Q7·L7은 주문서의 예비품에서 조건부 배정한다. 번호는 이 설계의 이름이며 공장 부품에 인쇄된 번호가 아니다.','large')+
 steps(['실물 시험이 가능해질 때 Q7·L7·1N5822·10kΩ을 각1개 배정한다. 지금은 별도 보관한다.','예약 신호는 A2 → Q7.SIG다. 10kΩ은 SIG와 공통 GND 사이, 다이오드 띠 K는 +12V쪽이다.','Q7의 실제 보드판·인쇄·입출력 단자와 외부5V 신호 구동 가능성을 확인한다. VCC는 이 안에서 연결하지 않는다.','TAU 포크·장착·스트로크·힘을 확인한 뒤 닫기 연결 링크를 설계해야 한다. 이 그림만으로 기구에 묶지 않는다.'])+
 hold('이것은 예약 회로다. 현재 통전·장착 지시가 아니다. 분배기의 남은 실제 단자 수와 전류·접속 방법을 확인하지 않았으므로 단자 하나에 선을 억지로 여러 개 넣지 않는다.'))

page('E03','나머지 예비품은 열기용으로 예약한다',
 fig('channel8','Q8·L8은 열기용 예약. Q7과 동시에 켜지 않는다. 물리 단자의 좌우 위치를 그린 그림이 아니다.','large')+
 steps(['두 번째 예비 솔레노이드·IRF520, 1N5822·10kΩ을 각1개 배정한다. 예약 신호는 A3다.','논리 연결은 앞장과 같지만 Q8·L8·DF8·R8 이름으로 분리한다. Q7과 선을 교차하지 않는다.','개폐 코일도 “동시 통전 솔레노이드 최대1개” 제한에 포함한다. 닫기·열기·성형 코일이 서로 겹치면 안 된다.'])+
 table(['품목','6점 + 개폐 배정','주문서 기준 남음'],[['TAU / IRF520','각8개 전부','각0개'],['1N5822 / 10kΩ','각8개','각12개'],['모터 / ULN2003','각1개','각1개']])+
 hold('예비품을 개폐에 쓰면 솔레노이드·IRF520 여유분은 남지 않는다. 이 배정이 실제 장착이나 구동 가능성을 입증하지 않는다. 분배·배선·열 검증 전 예약 상태로 유지한다.'))

page('E04','동작 확인 없이 다음 단계로 넘기지 않는다',
 fig('sequence','CELL 15(점1·3·5)의 제어 순서 제안. 시간축이나 실제 동작 영상이 아니다.','large')+
 '<p>현재 기구는 토글에 두 정지 위치를 제안했지만 실제 상태를 읽는 구조가 없다. 따라서 “시간이 지났으니 닫혔다”는 가정으로 다음 점을 찍도록 만들지 않았다. 닫힘·열림 검출부와 한 점 복귀 방법을 먼저 검증해야 한다.</p>'+
 hold('원점 탐색 거리·시간, 코일 펄스·반복 간격, 복귀 판정, 이송 보정값은 미정이다. control_contract.json의 실제 설정값을 null로 남겼다. 임의 시험값을 실물 설정처럼 넣지 않았다.'))

page('E05','점 마스크와 완료 응답을 구분한다',
 fig('expected_masks','점 번호와 선택된 점을 대조하는 조립·배선 확인용 기대 그림. 실제 종이에 출력해 합격한 결과가 아니다.','short')+
 table(['입력 계획','선택되는 점','제안 순서'],[['PLAN 00','없음','열림 확인 → 이송 / 고정·성형 없음'],['PLAN 01','1','닫힘 확인 → 점1·복귀 → 열림 → 이송'],['PLAN 15','1·3·5','닫힘 확인 → 점1·복귀 → 점3·복귀 → 점5·복귀 → 열림 → 이송'],['PLAN 3F','1·2·3·4·5·6','여섯 점을 한 점씩 / 동시 통전 금지']])+
 '''<pre>PLAN_ONLY 15 CLOSE_CONFIRMED
 DOT1 RETURN_CONFIRMED
 DOT3 RETURN_CONFIRMED
 DOT5 RETURN_CONFIRMED
 OPEN_CONFIRMED MOVE_COMPLETE END_PLAN</pre>'''+
 '<p>위 내용은 PRECHECK가 내보낸 한 줄을 읽기 좋게 줄바꿈한 <b>계획 출력</b>이다. CONFIRMED 단어는 앞으로 충족해야 할 전제이며 실제 센서 확인 결과가 아니다. 프로그램은 물리 구동 명령을 거부하고 실제 완료 응답 OK를 보내지 않는다.</p>'+
 check('6비트 bit0~5는 점1~6이다. xx는16진 두 자리00~3F만 받는다. 실제 통신 규약의 SPACE=CELL00, 마지막 셀 이동, 재전송·중복 방지 정책은 학교 SRS의 미정 항목으로 남아 있다.')+
 '<p>제안 정책은 모호한 구동 결과에 자동 재전송하지 않는 것이다. STOP 후 원점과 출력 위치를 재확인한다. 실제 운영 프로그램에는 중복 방지와 완료 확인을 구현·검증해야 한다.</p>')

page('E06','보드가 준비되면 USB만으로 점검한다',
 fig('usb_precheck','12V와 코일·모터·드라이버를 분리한 USB 사전 점검 상태. 모듈의 GND·신호선도 Uno에 남기지 않는다.','short')+
 steps(['아직 Uno·USB 보유가 확인되지 않았다. 실제 보드가 준비될 때 모델명이 Uno Rev3·ATmega328P인지 확인한다. 다른 Uno 계열을 같은 것으로 취급하지 않는다.','배선을 바꾸기 전에 USB와12V를 모두 분리한다. USB만 시험할 때도12V와 모든 코일·모터·드라이버 모듈을 Uno에서 분리한 상태를 유지한다.','Arduino IDE에서 software/UNO_PRECHECK/UNO_PRECHECK.ino를 연다. 보드 Arduino AVR Boards → Arduino Uno를 고른다. 체크 표시로 먼저 컴파일한다.','실제 보드 종류와 포트를 본인이 확인한 뒤 USB로 업로드한다. 이 프로젝트 작업에서는 업로드를 실행하지 않았다.','시리얼 모니터를115200, 줄 끝 LF 또는 CRLF로 맞춘다. 첫 문구가 REVIEW_ONLY OUTPUTS_DISABLED인지 읽는다.'])+
 table(['보낼 내용','예상 표시 / 의미'],[['PING','PONG REVIEW_ONLY: 통신 경로 점검'],['STATUS','STATE LOCKED OUTPUT_COMMANDS_LOW'],['PLAN 15','점1·3·5의 계획만 표시'],['HOME / CELL 15 / SPACE','ERR HARDWARE_NOT_RELEASED: 실제 움직임 없음'],['STOP 또는 !','STOPPED OUTPUT_COMMANDS_LOW'],['INPUTS','RAW H/O/C/STOP 값. 센서 존재·준비 완료로 해석 금지']])+
 hold('이 절차는 USB·프로그램 사전 점검이다. 출력 핀 LOW 명령이 실제 코일 무전류를 보장하는 것은 아니다. 모듈 불량·배선 오류·전원·전기 성능은 별도 시험이다.'))

page('E07','잘못된 명령과 멈춤을 확인한다',
 table(['상황','프로그램에서 확인한 처리'],[['CELL 40 / FF / -1 / 0x15','범위·형식 오류'],['지나치게 긴 한 줄','BAD_LINE. 다음 줄에서 다시 해석'],['NUL·비ASCII·중간 CR','BAD_LINE. 잘못된 줄을 실행하지 않음'],['줄 끝이 없는 부분 명령','250ms 수신 조립 제한 뒤 RX_ASSEMBLY_TIMEOUT'],['잘못된 줄 도중 !','부분 명령을 버리고 STOP 응답'],['센서 예약 입력을 모두 HIGH/LOW','RAW만 표시. HOME·CELL 구동 허용으로 바뀌지 않음']])+
 '<p>250ms는 짧은 명령 한 줄을 조립하는 통신 설정값이다. 기구 동작 시간, 코일 냉각 시간, 실제 통신 중단 정지 지연으로 쓰는 값이 아니다. PRECHECK에는 활성 구동 모드나 이를 여는 명령이 없다.</p>'+
 '''<pre>HOME
ERR HARDWARE_NOT_RELEASED
CELL 3F
ERR HARDWARE_NOT_RELEASED
STOP
STOPPED OUTPUT_COMMANDS_LOW</pre>'''+
 check('이 출력은 로컬 에뮬레이터에서 실제 컴파일 코드를 실행해 대조했다. 실제 USB 포트·보드·센서·모터·전류 측정으로 확인한 기록과 구분한다.'))

page('E08','컴파일·에뮬레이션과 실물 시험을 나눈다',
 table(['항목','이번에 확인한 근거'],[['컴파일','설치된 Arduino CLI1.5.1 / AVR core1.8.8 / arduino:avr:uno'],['새 PRECHECK 크기','프로그램4088바이트 / 전역 RAM313바이트'],['기존 ALL_OFF_ONLY','동일 Uno 대상으로 컴파일·로컬 실행 확인'],['실행한 코드','컴파일한 AVR HEX와 소스의 해시를 대조한 뒤 AVR8js에서 실행'],['점형·명령 검사',f"{emu['tests']}개 / 64개 PLAN과64개 실제 CELL 거부 포함"],['관찰한 구동 출력','D2~D11·A2·A3 / GPIO HIGH 이벤트0건'],['입력 시험','HIGH/LOW를 디지털 시험 입력으로 주입. 아날로그 풀업 동작은 모델링하지 않음'],['보드·기구 시험','미수행. 업로드·성형·이송·열·실제 파형 미검증']])+
 '<p>GPIO 변화 감시와 초기화 뒤의 출력 방향·LOW 래치를 확인했다. 부트로더, 브라운아웃, 드라이버의 게이트 전압·전류·발열, 실제 센서·기계 상태는 모델에 없다. 이 시험을 통과했다고 실제 출력이 완성된 것은 아니다.</p>'+
 '<p>소스와 컴파일 기록, 해시와 시험 결과를 동봉했다. 코드 실행은 이 PC의 로컬 Node.js와 MIT AVR8js에서 했으며 유료 시뮬레이터나 클라우드 컴파일을 사용하지 않았다.</p>')

page('E09','다음 제작 승인에 필요한 값을 남긴다',
 table(['빠진 값·구조','현재 기록'],[['TAU 장착·포크·힘 / IRF520 구동','실측·시험 전. 개폐용 장착 링크 미설계'],['HOME·열림·닫힘 검출','핀만 예약. 실제 접점·센서·고정부 없음'],['펄스·복귀·냉각·온도 한계','실제 설정값 null. SRS의100ms 상한만 유지'],['이송 보정·범위·한 줄 셀 수','롤러·축·미끄럼·반복 편차 확인 전'],['운영 펌웨어·PC 변환','PRECHECK로 대체 완료 처리하지 않음. 전체 제어·한글 변환은 미구현'],['정지·통신 상실·중복 방지','실제 운영의 시간 한계·재개·작업 상태 복구 검증 전']])+
 '<p>주문서에 없는 센서를 새 구매 부품으로 넣지 않았다. 보유 재료로 검출부를 만들려면 실제 접촉·복귀·산화·배선 단선·잘못된 상태를 포함한 시험이 필요하다. 센서가 없다는 이유만으로 구현 불가능하다고 단정하지 않는다.</p>'+
 '<p class="sources">근거: 원본 SRS 2.5·2.7·3.3·FR-02~04·NFR-01 및 부품주문서 예비품.<br><a href="https://docs.arduino.cc/hardware/uno-rev3/">Arduino 공식 Uno Rev3</a> · <a href="https://content.arduino.cc/assets/Pinout-UNOrev3_latest.pdf">공식 핀 자료</a> · <a href="https://docs.arduino.cc/arduino-cli/">Arduino CLI</a><br><a href="https://github.com/wokwi/avr8js">AVR8js 원본·MIT</a> · <a href="https://www.vishay.com/docs/91017/irf520.pdf">Vishay IRF520 데이터시트</a><br>파일: control_contract.json, pin_allocation.csv, reserved_wiring.csv, software/UNO_PRECHECK. 검증 원본은 tmp/qa_controller_revE.</p>'+
 hold('전체 목표는 실제 작동하는 조립 설명서다. 이번에 실제 기구·전기 시험이나 최종 운영 프로그램까지 완성됐다고 표시하지 않았다.'))

css='''@page{size:A4;margin:0}*{box-sizing:border-box}body{margin:0;background:#dce3e8;color:#172b38;font-family:"Malgun Gothic",Arial,sans-serif;word-break:keep-all}.sheet{width:210mm;height:297mm;background:white;padding:12mm 13mm 14mm;margin:8mm auto;position:relative;overflow:hidden;break-after:page}.sheet:last-child{break-after:auto}.header{display:flex;gap:14px;align-items:center;border-bottom:2px solid #176979;margin-bottom:12px;padding-bottom:9px}.num{font:700 32px Arial;color:#176979;min-width:72px}h1{margin:0;font-size:20px;line-height:1.35}.status{font-size:10px;color:#986027;margin-top:5px}.content{font-size:12px;line-height:1.65}p{font-size:12px;line-height:1.65;margin:9px 0}.lead{font-size:15px;font-weight:700}figure{margin:7px 0 10px}figure img{display:block;width:100%;height:100mm;object-fit:contain}.large img{height:120mm}.medium img{height:95mm}figcaption{font-size:10px;line-height:1.55;color:#4c6069;margin-top:5px}table{border-collapse:collapse;width:100%;font-size:11px;line-height:1.55;margin:10px 0}th,td{border:1px solid #bfccd3;padding:7px;vertical-align:top}th{background:#e5eff4;text-align:left}tr:nth-child(even){background:#f8fafb}ol{padding-left:24px;margin:10px 0}li{padding:3px 0 6px 5px;font-size:12px}.hold,.check{border-left:4px solid #b66729;background:#fff1df;padding:10px 12px;font-size:11px;margin:11px 0}.check{border-color:#3c7846;background:#edf5ee}.hold>b:first-child,.check>b:first-child{display:block;margin-bottom:3px}.footer{position:absolute;left:13mm;right:13mm;bottom:7mm;border-top:1px solid #b9c7ce;padding-top:5px;font-size:9px;color:#5f6b72;display:flex;justify-content:space-between}.sources{font-size:10px;line-height:1.8}a{color:#165ca0}pre{font:12px/1.8 Consolas,monospace;white-space:pre-wrap;background:#eef3f7;padding:12px}.screenbar{padding:14px;text-align:center;background:#173e52;color:white;font-size:13px}.screenbar a{color:white}@media print{body{background:white}.screenbar{display:none}.sheet{margin:0}}'''
body=''.join(f'<section class="sheet" id="{c}"><div class="header"><div class="num">{c}</div><div><h1>{t}</h1><div class="status">제어 Rev E · 핀·예약 회로·프로그램 사전 점검 · 실제 구동 보류</div></div></div><main class="content">{b}</main><div class="footer"><span>센서·기구 실물 미검증 · PRECHECK는 실제 구동 불가</span><span>제어 {i} / {len(pages)}</span></div></section>' for i,(c,t,b) in enumerate(pages,1))
css+='.cover img{height:73mm}.short img{height:65mm}'
(OUT/'controller_review.html').write_text('<!doctype html><html lang="ko"><meta charset="utf-8"><title>Uno 제어 설계 검토 Rev E</title><style>'+css+'</style><div class="screenbar">현재 제어 검토 · <a href="../head_revD/assembly_review.html">기구 조립 그림</a> · <a href="../uno_revB/uno_assembly_book.html">회로·Uno 장착대</a></div>'+body+'</html>',encoding='utf-8')
(OUT/'pages.json').write_text(json.dumps([{'code':c,'title':t} for c,t,_ in pages],ensure_ascii=False,indent=2),encoding='utf-8')
shutil.copy2(ROOT/'tools/controller_validation/node_modules/avr8js/LICENSE',OUT/'AVR8js_LICENSE.txt')
print(json.dumps({'pages':len(pages),'reserved_channel_nets':len(extension),'pins':len(pins),'emulator_tests':emu['tests']},ensure_ascii=False))
