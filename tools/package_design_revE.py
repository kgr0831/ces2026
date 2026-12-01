"""Local current handoff; retain verified RevD sources, add controller review."""
from pathlib import Path,PurePosixPath
import hashlib,json,zipfile

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'output';QA=ROOT/'tmp/qa_controller_revE'
DEST=OUT/'braille_printer_design_revE.zip';PDF=OUT/'pdf/assembly_manual_revE.pdf'
qa=json.loads((QA/'verification.json').read_text(encoding='utf-8'))
assert qa['pdf_sha256']==hashlib.sha256(PDF.read_bytes()).hexdigest() and qa['printer_complete'] is False
old_archive=OUT/'braille_printer_design_revD.zip'
old_report=json.loads((ROOT/'tmp/qa_head_revD/archive_verification.json').read_text(encoding='utf-8'))
assert old_report['sha256']==hashlib.sha256(old_archive.read_bytes()).hexdigest()
oldqa=json.loads((ROOT/'tmp/qa_head_revD/verification.json').read_text(encoding='utf-8'))
for filename,key in [('head_fastened_revD.FCStd','source_native_sha256'),('head_fastened_revD.step','source_step_sha256')]:
    assert oldqa[key]==hashlib.sha256((OUT/'freecad/head_revD'/filename).read_bytes()).hexdigest()

(OUT/'START_HERE.txt').write_text('''점자 프린터 - 현재 통합본 Rev E

먼저 열기: pdf/assembly_manual_revE.pdf
제어10쪽 + 실제 CAD 기구26쪽 + 회로·Uno36쪽 = 총72쪽.
전체 프린터 제작 승인본이 아닙니다. 미확인 치수·실물 시험은 보류했습니다.

바로 찾아가기
- 기구 조립 그림: PDF 실제 쪽11~36 / D00~D25
- 전원·6채널 배선·Uno 장착대: PDF 실제 쪽37~72 / 00~35
- 제어·핀·개폐 예약·USB 점검: PDF 실제 쪽1~10 / E00~E09

화면에서 확대
controller_revE/controller_review.html
head_revD/assembly_review.html
uno_revB/uno_assembly_book.html

수정 가능한 실제 CAD
freecad/head_revD/head_fastened_revD.FCStd 및 .step
freecad/uno_revB/uno_mount_fit_check.FCStd
헤드 기구49개 + 명목 체결품120개 = 169개 단일 솔리드.
실제 솔레노이드·롤러의 미확인 형상을 가정해 넣지 않았습니다.
이번 제어 작업에서 기구 형상을 바꾸지 않았습니다.

새 제어 검토
- 예비 TAU·IRF520 각2개를 Q7 닫기·Q8 열기에 조건부 배정.
- A2·A3 출력 예약, A0·A1·A4·D12 입력 예약. 검출부 실물은 없습니다.
- reserved_wiring.csv의18개 논리 연결은 예약용이며 현재 배선·통전 지시가 아닙니다.
- 예비품을 배정하면 TAU·IRF520 잔량은0개입니다. 실제 재고 수량 확인 전입니다.
- 실제 펄스·복귀·냉각·온도·이송 설정값은 null로 유지했습니다.

프로그램 사전 점검
controller_revE/software/UNO_PRECHECK/UNO_PRECHECK.ino
공식 Uno 컴파일과 로컬 AVR 실행161개 검사를 확인했습니다.
12개 구동 GPIO HIGH 이벤트0건. 실제 보드·USB·코일은 사용하지 않았습니다.
이 프로그램에는 구동 허용 모드가 없고 HOME·CELL·SPACE를 거부합니다.
PLAN은 계획만 보여줍니다. CONFIRMED라는 글자는 실제 센서 판정이 아닙니다.
컴파일·에뮬레이터 시험은 실제 전류·열·성형·이송 시험의 합격이 아닙니다.

검증과 근거
controller_revE/control_contract.json 및 pin_allocation.csv
controller_revE/figure_sources.json 및 reserved_wiring.csv
freecad/head_revD/build_review.json 및 validation.json
head_revD/drawing_manifest.json 및 fastener_schedule.csv
uno_revB/wiring_revB.csv
tmp/qa_controller_revE: 빌드·에뮬레이션·PDF 검사 기록
design_completion_audit.json: 전체 목표의 미완료 항목

아직 확인하지 못한 것
사용자는 지금 실물을 확인할 수 없다고 답변했습니다.
Uno·USB 보유, TAU 치수·포크·힘·전류·복귀, 롤러·축·커플러,
SUS 가공·성형·강도, 실제 PLA 끼움·균형·마찰·수명,
IRF5205V 구동·열, 실제 검출부와 운영 펌웨어·PC 한글 변환.

무료 로컬 CAD·MCP·컴파일·에뮬레이션을 사용했고 새 구매 부품은 넣지 않았습니다.
전체 제작용 STL은 없습니다. FIT_CHECK_STL은 낮은 하중의 맞춤 시험용입니다.
Rev C 기구와 Rev D 부품을 섞지 마세요. Rev A의 이송축 X+40도 그대로 결합하지 마세요.
센서가 주문서에 없다는 이유로 자동 검출 불가능이라고 단정하지 않습니다.
기존 Rev D·Rev B PDF는 출처·이력입니다. 최신 컴파일 상태는 Rev E를 우선합니다.

현재 한 묶음: braille_printer_design_revE.zip
''',encoding='utf-8')
bstart=OUT/'uno_revB/START_HERE.txt'
text=bstart.read_text(encoding='utf-8').replace('../pdf/assembly_manual_revD.pdf','../pdf/assembly_manual_revE.pdf')
tag='제어 Rev E 추가'
if tag in text:text=text.split(tag)[0].rstrip()+'\n'
bstart.write_text(text+'''\n제어 Rev E 추가
../controller_revE/controller_review.html을 함께 봅니다.
기존 ALL_OFF_ONLY와 새 UNO_PRECHECK는 Uno용 컴파일·로컬 AVR 실행을 확인했습니다.
실제 업로드·구동 시험은 하지 않았고 운영 펌웨어는 미완료입니다.
최신 제어·예비품 배정과 프로그램 상태는 Rev E가 우선합니다.
''',encoding='utf-8')
readme=ROOT/'tools/freecad/README.txt'
text=readme.read_text(encoding='utf-8').replace(
 'output/pdf/assembly_manual_revD.pdf: 회로·Uno와 기구 검토를 합친62쪽.',
 'output/pdf/assembly_manual_revE.pdf: 제어·회로·Uno·기구 검토를 합친72쪽.')
readme.write_text(text,encoding='utf-8')

audit_path=OUT/'design_completion_audit.json'
audit=json.loads(audit_path.read_text(encoding='utf-8'))
audit['current_revision']='E controller review + D mechanical chapter + B electrical chapter'
audit['last_goal_turn_classification']='progress'
audit['this_turn_evidence']=['output/controller_revE/control_contract.json',
 'output/controller_revE/software/UNO_PRECHECK/UNO_PRECHECK.ino',
 'tmp/qa_controller_revE/build.json','tmp/qa_controller_revE/emulation.json','output/pdf/assembly_manual_revE.pdf']
for requirement in audit['requirements']:
    requirement['evidence']=[s.replace('output/pdf/assembly_manual_revD.pdf','output/pdf/assembly_manual_revE.pdf') for s in requirement['evidence']]
extra=[
 {'requirement':'Uno 핀과 개폐용 예비품 배정',
  'evidence':['output/controller_revE/pin_allocation.csv','output/controller_revE/reserved_wiring.csv','output/controller_revE/control_contract.json'],
  'state':'핀20개 충돌 없이 배정,2채널18개 논리 연결 예약. 실제 장착·구동·센서 검출은 미검증'},
 {'requirement':'Uno 소프트웨어 사전 검증',
  'evidence':['tmp/qa_controller_revE/build.json','tmp/qa_controller_revE/emulation.json'],
  'state':'기존 OFF와새 PRECHECK 컴파일,AVR 실행161개 검사. 모든 구동 명령 거부·출력 LOW. 실제 운영 펌웨어의 완료가 아님'},
 {'requirement':'SRS의 운영 펌웨어와 PC 한글 변환·전송',
  'evidence':['tmp/source/srs.txt','output/controller_revE/control_contract.json'],
  'state':'미구현·미검증. PRECHECK의 계획 출력과 실제 프린터 구동을 구분하며 전체 목표에 남김'}]
for r in extra:
    matching=next((x for x in audit['requirements'] if x['requirement']==r['requirement']),None)
    if matching:matching.update(r)
    else:audit['requirements'].append(r)
for r in audit['requirements']:
    if r['requirement']=='초보자용 단계·부품·수량·삽입 방향·체결 순서':
        r['state']='72쪽 통합 검토본. 실제 인터페이스·가공·동작 미검증으로 이것만으로 전체 프린터 완성은 아직 불가'
audit['completion_claim']=False
audit['status']='active; not complete'
audit_path.write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
(QA/'visual_review.json').write_text(json.dumps({'new_pages_inspected':list(range(1,11)),
 'clipping_or_missing_images_observed':False,'new_diagrams':'logical reservations, expected mask symbols, USB isolation; no invented component shapes',
 'previous62_pages':'independently pixel-identical to previously reviewed source',
 'pdf_sha256':qa['pdf_sha256'],'physical_verification':False},ensure_ascii=False,indent=2),encoding='utf-8')

replacement_files=[OUT/'START_HERE.txt',audit_path,bstart,readme,PDF]
allowed={'.html','.csv','.json','.txt','.svg','.ino'}
replacement_files += [p for p in (OUT/'controller_revE').rglob('*') if p.is_file() and p.suffix.lower() in allowed]
for rel in ['tools/build_uno_precheck.py','tools/build_controller_design.py','tools/check_controller_design.py','tools/package_design_revE.py',
 'tools/controller_validation/package.json','tools/controller_validation/package-lock.json',
 'tools/controller_validation/check_uno.mjs','tools/controller_validation/README.txt',
 'tmp/qa_controller_revE/build.json','tmp/qa_controller_revE/emulation.json','tmp/qa_controller_revE/layout.json',
 'tmp/qa_controller_revE/verification.json','tmp/qa_controller_revE/visual_review.json',
 'tmp/qa_controller_revE/ALL_OFF_ONLY/compile.txt','tmp/qa_controller_revE/UNO_PRECHECK/compile.txt']:
    replacement_files.append(ROOT/rel)
assert len(replacement_files)==len(set(replacement_files))
payload={}
with zipfile.ZipFile(old_archive) as z:
    assert z.testzip() is None
    for name in z.namelist():payload[name]=z.read(name)
for p in replacement_files:
    assert p.is_file() and p.is_relative_to(ROOT)
    payload[p.relative_to(ROOT).as_posix()]=p.read_bytes()
for name,data in payload.items():
    p=PurePosixPath(name)
    assert not p.is_absolute() and '..' not in p.parts
    assert not any(s.lower() in {'.codex','node_modules','sessions','secrets','.venv-freecad'} for s in p.parts)
    assert p.suffix.lower() not in {'.fcbak','.env','.dpapi','.hex','.elf','.o'}
    if p.suffix.lower() in {'.html','.csv','.json','.txt','.ino'}:assert '????' not in data.decode('utf-8-sig'),name
with zipfile.ZipFile(DEST,'w',zipfile.ZIP_DEFLATED,compresslevel=7) as z:
    for name in sorted(payload):z.writestr(name,payload[name])
with zipfile.ZipFile(DEST) as z:
    assert z.testzip() is None
    assert z.read('output/pdf/assembly_manual_revE.pdf')==PDF.read_bytes()
    assert z.read('output/freecad/head_revD/head_fastened_revD.FCStd')==(OUT/'freecad/head_revD/head_fastened_revD.FCStd').read_bytes()
    assert z.read('output/controller_revE/software/UNO_PRECHECK/UNO_PRECHECK.ino')==(OUT/'controller_revE/software/UNO_PRECHECK/UNO_PRECHECK.ino').read_bytes()
report={'archive':str(DEST),'files':len(payload),'bytes':DEST.stat().st_size,
 'sha256':hashlib.sha256(DEST.read_bytes()).hexdigest(),'integrity':'passed',
 'credentials_settings_sessions_or_build_binaries_included':False,'printer_complete':False}
(QA/'archive_verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report))
