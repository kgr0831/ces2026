"""Local review handoff, explicit allowlist; no credentials/settings/session data."""
from pathlib import Path
import hashlib,json,zipfile

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output'
CAD=OUT/'freecad/head_revD'
QA=ROOT/'tmp/qa_head_revD'
PDF=OUT/'pdf/assembly_manual_revD.pdf'
DEST=OUT/'braille_printer_design_revD.zip'
qa=json.loads((QA/'verification.json').read_text(encoding='utf-8'))
assert qa['pdf_sha256']==hashlib.sha256(PDF.read_bytes()).hexdigest()
assert qa['source_native_sha256']==hashlib.sha256((CAD/'head_fastened_revD.FCStd').read_bytes()).hexdigest()
assert qa['printer_complete'] is False

(OUT/'START_HERE.txt').write_text('''점자 프린터 - 현재 작업본 Rev D

먼저 열기: pdf/assembly_manual_revD.pdf
기구26쪽 + 회로·Uno36쪽 = 62쪽 통합 설명서.
제작 보류 조건을 먼저 읽으세요. 전체 프린터 제작 승인본은 아닙니다.

화면에서 확대해서 보기
head_revD/assembly_review.html - 현재 기구 조립 검토.
uno_revB/uno_assembly_book.html - 회로·Uno 편.
두 HTML은 서로 연결되어 있습니다.

수정 가능한 실제 CAD
freecad/head_revD/head_fastened_revD.FCStd
freecad/head_revD/head_fastened_revD.step
freecad/uno_revB/uno_mount_fit_check.FCStd
169개 헤드 솔리드는 자체 기구49개 + 명목 체결품120개입니다.
솔레노이드·롤러를 가정한 가짜 부품 형상은 넣지 않았습니다.

이번 기구 검토
- M3 볼트·너트·와셔35세트와 베이스·바닥 발 고정.
- 실제 CAD 투영도28개와 베이스 좌표도1개. 분해 이동·생략 범위 기록.
- 펀치60자세, 토글8자세, 볼트 삽입175위치, 너트 삽입87위치.
- 너트 받침54위치, 부분 조립품26위치, 공구 통로50개 검사.
- 명목 정지·지정 운동·삽입 위치에서 겹침0건.
- FCStd·STEP 별도 재열기, PDF62쪽 렌더 및 페이지 잘림 검사.

검사 기록과 표
freecad/head_revD/build_review.json 및 validation.json
head_revD/drawing_manifest.json
head_revD/fastener_schedule.csv 및 stock_allocation.json
uno_revB/wiring_revB.csv
design_completion_audit.json

아직 미완료
사용자는 현재 실물을 확인할 수 없다고 답변했습니다.
실제 Uno·USB 보유, TAU 치수·포크·힘·전류·복귀, 롤러·축·커플러,
SUS 펀치 가공·성형·강도, PLA 끼움·균형·마찰·반복 수명,
IRF520의5V 신호 구동·열, 기준점·개폐 검출과 전체 동작 프로그램.
CAD 겹침 검사를 실제 힘·전류·열·제작 시험의 합격으로 읽지 않습니다.

무료 로컬 FreeCAD와 MCP만 사용했고 새 구매 부품은 넣지 않았습니다.
전체 프린터용 STL은 없습니다. FIT_CHECK_STL은 낮은 하중의 맞춤 시험용입니다.
Rev C 헤드와 Rev D 부품을 섞지 마세요.
Rev A의 이송축 X+40 배치를 현재 헤드에 그대로 붙이지 마세요.
센서가 주문서에 없다는 이유로 자동 검출이 불가능하다고 단정하지 않습니다.

한 묶음: braille_printer_design_revD.zip
''',encoding='utf-8')
(OUT/'uno_revB/START_HERE.txt').write_text('''회로·Uno 장착대 Rev B

현재 통합본: ../pdf/assembly_manual_revD.pdf
회로·Uno 편만 보기: uno_assembly_book.html
독립 PDF: ../pdf/uno_assembly_book_revB.pdf

이 편은36쪽과68개 연결표를 포함합니다.
Uno D2~D7은6개 구동 채널, D8~D11은ULN2003 입력입니다.
현재 프로그램은 ALL_OFF_ONLY이며 실제 업로드·구동을 확인하지 않았습니다.
Uno·USB 보유, 공급 부품 규격과 IRF520 구동·열은 미확인입니다.
Uno STL은 실제 보드·볼트·PLA 끼움을 먼저 확인하는 맞춤 시험용입니다.
모터용 buck OUT+를 Uno5V에 연결하지 않습니다.

기구의 현재 상태와 새 체결 순서는 ../head_revD/assembly_review.html을 보세요.
기구 CAD는 ../freecad/head_revD/head_fastened_revD.FCStd입니다.
이 편 뒤쪽의 이전 기구 진행상태는 Rev D가 대체합니다.
전체 프린터 제작 승인이나 실제 출력 완료를 뜻하지 않습니다.
''',encoding='utf-8')

audit={
 'objective':'아두이노 우노 기반으로 회로도와 함ㄴ께 도면을 짜서 레고 조립도 처럼만들어줘',
 'status':'active; not complete','last_goal_turn_classification':'progress',
 'current_revision':'D mechanical chapter + B electrical chapter',
 'requirements':[
  {'requirement':'원본 SRS와 주문서 기반',
   'evidence':['tmp/source/srs.txt','tmp/source/order.json','output/design/inventory.csv'],
   'state':'문서 검토 완료; 실물 재고 확인 전'},
  {'requirement':'추가 구매 없이 보유 부품 우선',
   'evidence':['output/head_revD/stock_allocation.json','output/head_revD/fastener_schedule.csv'],
   'state':'새 구매 부품을 추가하지 않은 부분 설계; 전체 재료 충족과 가공 가능성은 미확인'},
  {'requirement':'무료 로컬 CAD 및 MCP',
   'evidence':['output/freecad/head_revD/validation.json','tools/freecad/run_project.py'],
   'state':'로컬 실행·독립 재열기 확인; hosted CAD API 미사용'},
  {'requirement':'Arduino Uno 기반 회로',
   'evidence':['output/uno_revB/wiring_revB.csv','output/pdf/assembly_manual_revD.pdf'],
   'state':'조건부 회로와68개 연결표 제공; 보드 보유·실제 구동·열 검증 전'},
  {'requirement':'실제 CAD와 일치하는 많은 조립 그림',
   'evidence':['output/freecad/head_revD/head_fastened_revD.FCStd','output/head_revD/drawing_manifest.json'],
   'state':'기구49개와 명목 체결품120개, 실제 BRep 투영28개 및 베이스 좌표도1개; 미확인 공장 부품 형상 미포함'},
  {'requirement':'초보자용 단계·부품·수량·삽입 방향·체결 순서',
   'evidence':['output/pdf/assembly_manual_revD.pdf','tmp/qa_head_revD/verification.json'],
   'state':'62쪽 통합 검토본; 실제 인터페이스·가공·동작 미검증으로 이것만으로 전체 프린터 완성은 아직 불가'},
  {'requirement':'실제로 동작하는 전체 프린터',
   'evidence':['output/freecad/head_revD/validation.json','output/uno_revB/release_status.json'],
   'state':'미달성; 실제 성형·힘·복귀·균형·열·종이 이송·상태 검출·전체 구동 시험 전'}],
 'user_answers':{'physical_parts_can_be_measured_now':False,'additional_components_may_be_purchased':False,
   'axis_preference':'28BYJ-48, ULN2003 and owned rollers; show SRS changes'},
 'external_information_currently_unavailable':['Uno and USB physical ownership',
   'Supplied TAU dimensions, fork, spring, mounting depth and electrical/mechanical measurements',
   'School roller and shaft measurements','Available manufacturing and metrology equipment'],
 'remaining_design_work':['Actual actuator attachment and toggle drive interfaces without invented factory dimensions',
   'Paper feed and roller coupling against supplied hardware and new head envelope',
   'One-dot punch manufacturing and force/return validation before six-dot release',
   'Actual PLA fit, load, counterbalance payload and both-state retention',
   'Electrical current, gate drive and thermal validation',
   'State sensing and full runtime firmware after mechanical/electrical qualification'],
 'completion_claim':False,'nominal_CAD_clearance_is_physical_approval':False,
 'previous_source_correction':'No purchased sensor in the order does not prove automatic sensing impossible; sensing is currently undesigned/unvalidated.'}
(OUT/'design_completion_audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')

# Replace a previously misencoded handoff paragraph without touching other setup.
readme=ROOT/'tools/freecad/README.txt'
old=readme.read_text(encoding='utf-8')
marker='Rev C ?? ??'
if marker in old:old=old.split(marker)[0]
heading='현재 기구 작업본: Rev D'
if heading in old:old=old.split(heading)[0]
readme.write_text(old.rstrip()+'''\n\n현재 기구 작업본: Rev D
- output/pdf/assembly_manual_revD.pdf: 회로·Uno와 기구 검토를 합친62쪽.
- build_head_fastened_revD.py: 기구49개와 명목 체결품120개 생성.
- validate_head_revD.py: 저장 파일 재열기, 운동·삽입·공구 통로 검사.
- draw_head_revD.py: 실제 BRep에서 숨은 선을 제거한 조립 SVG 생성.
- Windows의 --freecadcmd 경로는 shlex 때문에 / 구분자를 사용한다.
- --headless는 별도 FreeCADCmd를 쓰며 화면 조작과 API 토큰이 필요 없다.
- 예: .venv-freecad/Scripts/python.exe tools/freecad/run_project.py tools/freecad/validate_head_revD.py --headless --timeout 300
- 실제 솔레노이드·롤러 형상은 없다. 전체 제작 승인본이 아니다.
- 이전 Rev C는 이력이다. C의 가이드·토글 방향·체결 생략 모델을 D와 섞지 않는다.
''',encoding='utf-8')

visual={'scope':'Final PDF rendered pages inspected: new mechanical chapter26 pages. Electrical36 pages previously reviewed and independently proven pixel-identical after merge.',
 'reviewed_new_pages':list(range(1,27)),
 'fixed_during_review':['Hardware label leaders clarified','Inline bold text kept inline in callout boxes',
   'Replaced assumed engraved part numbering with paper/CAD labels','Added actual carrier insertion and open/closed pose views'],
 'clipping_or_missing_images_observed':False,'physical_verification':False,
 'pdf_sha256':qa['pdf_sha256']}
(QA/'visual_review.json').write_text(json.dumps(visual,ensure_ascii=False,indent=2),encoding='utf-8')

allowed={'.html','.csv','.json','.txt','.png','.jpg','.svg','.ino','.fcstd','.step','.stl'}
files=[OUT/'START_HERE.txt',OUT/'design_completion_audit.json',PDF]
for rel in ['output/uno_revB','output/head_revD','output/freecad/uno_revB','output/freecad/head_revD']:
    files += [p for p in (ROOT/rel).rglob('*') if p.is_file() and p.suffix.lower() in allowed]
for rel in ['output/pdf/uno_assembly_book_revB.pdf','output/design/inventory.csv',
  'tmp/qa_head_revD/verification.json','tmp/qa_head_revD/layout.json','tmp/qa_head_revD/visual_review.json',
  'tmp/qa_uno_revB/verification.json','tmp/source/srs.txt','tmp/source/order.json',
  '프로젝트 부품주문서.pdf','SRS 김가람, 박석현, 손석현, 류기현.doc',
  'tools/build_manual_revD.py','tools/check_manual_revD.py','tools/package_design_revD.py',
  'tools/build_uno_book.py','tools/check_uno_book.py',
  'tools/freecad/fastener_shapes.py','tools/freecad/build_head_fastened_revD.py',
  'tools/freecad/validate_head_revD.py','tools/freecad/draw_head_revD.py',
  'tools/freecad/build_uno_fixture.py','tools/freecad/run_project.py',
  'tools/freecad/launch_mcp.py','tools/freecad/README.txt']:
    files.append(ROOT/rel)
files+=list((ROOT/'tmp/source/arduino/cad/A000066-cad-files').glob('*'))
assert len(files)==len(set(files))
assert all(p.is_file() and p.is_relative_to(ROOT) for p in files)
for p in files:
    assert not any(s.lower() in {'.codex','.venv-freecad','secrets','sessions'} for s in p.parts)
    assert p.suffix.lower() not in {'.fcbak','.dpapi','.env','.log'}
    # Source code intentionally contains the rejection literal being checked.
    if p.suffix.lower() in {'.txt','.json','.csv','.html','.ino'}:
        assert '????' not in p.read_text(encoding='utf-8-sig'),p
with zipfile.ZipFile(DEST,'w',zipfile.ZIP_DEFLATED,compresslevel=7) as z:
    for p in sorted(files):z.write(p,p.relative_to(ROOT).as_posix())
with zipfile.ZipFile(DEST) as z:
    assert z.testzip() is None
    for rel in ['output/pdf/assembly_manual_revD.pdf','output/freecad/head_revD/head_fastened_revD.FCStd',
        'output/freecad/head_revD/validation.json','output/head_revD/assembly_review.html']:
        assert z.read(rel)==(ROOT/rel).read_bytes(),rel
report={'archive':str(DEST),'files':len(files),'bytes':DEST.stat().st_size,
    'sha256':hashlib.sha256(DEST.read_bytes()).hexdigest(),'integrity':'passed',
    'credentials_settings_or_sessions_included':False,'printer_complete':False}
(QA/'archive_verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report))
