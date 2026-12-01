완전 로컬 무료 CAD 구성 — 2026-11-04

사용자 조건: CAD 프로그램과 CAD 실행에 추가 요금이 전혀 없는 구성.
활성 구성: FreeCAD 1.1.4 + freecad-mcp 0.1.28.
모델 생성, 형상 검사, 이미지 저장, STEP 내보내기를 모두 이 PC에서 실행합니다.
CAD 사용량 기반 API, 크레딧, 구독, 결제수단, API 토큰을 사용하지 않습니다.
현재 대화에서 사용하는 AI 서비스의 기존 이용 조건과 CAD 소프트웨어 비용은 별개입니다.

시작
이 폴더의 Start-FreeCAD.cmd를 두 번 클릭합니다.
FreeCAD가 열리고 이 프로젝트용 MCP 연결을 127.0.0.1:9875에서 시작합니다.
이 연결은 FreeCAD가 실행 중일 때만 동작합니다. 별도 상주 서비스를 설치하지 않았습니다.
기존 파일이 있으면 output\freecad\stock_400x600x6.FCStd를 엽니다.
FreeCAD 설치 경로:
C:\Users\kimga\AppData\Local\Programs\FreeCADPortable\FreeCAD_1.1.4-Windows-x86_64-py311

실제 통과한 검사
- 공식 1.1.4 Windows 배포 파일의 SHA256 검증.
- FreeCAD 실행 및 로컬 RPC 응답.
- MCP 연결, 도구 17개 수신, addon/server 버전 일치.
- MCP로 솔리드 생성: 400 x 600 x 6 mm, 부피 1,440,000 mm^3.
- 형상 유효성, 솔리드 1개 확인.
- 수정 가능한 FCStd, STEP, 실제 모델에서 뽑은 3개 시점 PNG 저장.

파일
output\freecad\stock_400x600x6.FCStd : 수정할 원본.
output\freecad\stock_400x600x6.step : 다른 CAD와 교환할 파일.
output\freecad\stock_isometric.png : 비스듬한 시점.
output\freecad\stock_top.png : 위에서 본 모습.
output\freecad\stock_front.png : 앞에서 본 모습.
output\freecad\verification.json : 치수와 형상 검사 기록.
output\freecad\mcp_probe.json : 실제 MCP 검사 기록.

조립 설명서 작성 원칙
사용자가 제시한 레고 설명서처럼 단계 번호, 단계별 부품/수량, 삽입 방향,
조립 전후 모습을 같은 실제 CAD 모델에서 뽑습니다.
그림을 위해 임의 부품이나 장착구멍을 추가하지 않습니다.
현재 합판은 주문서 31번의 명목 원자재 규격이며 실측 전입니다.
현재 모델은 완성 프린터 베이스나 천공 지시서가 아닙니다.
모터·롤러·솔레노이드의 고정 인터페이스는 제조사 도면이나 실측 후 설계합니다.

Zoo 상태
.codex/config.toml에서 Zoo MCP를 비활성화했습니다.
tools\zoo\launch_mcp.py와 evaluate_model.py도 실행을 차단했습니다.
예전에 만든 Zoo 모델은 참고용으로 보관하며 새 작업에 Zoo API를 사용하지 않습니다.
Zoo 계정·앱·토큰을 삭제하거나 결제 설정을 변경하지 않았습니다.

근거
FreeCAD 공식 무료 사용 안내:
https://github.com/FreeCAD/FreeCAD-documentation/blob/main/wiki/Frequently_asked_questions.md
FreeCAD MCP MIT 라이선스:
https://github.com/neka-nat/freecad-mcp/blob/main/LICENSE

현재 기구 작업본: Rev D
- output/pdf/assembly_manual_revE.pdf: 제어·회로·Uno·기구 검토를 합친72쪽.
- build_head_fastened_revD.py: 기구49개와 명목 체결품120개 생성.
- validate_head_revD.py: 저장 파일 재열기, 운동·삽입·공구 통로 검사.
- draw_head_revD.py: 실제 BRep에서 숨은 선을 제거한 조립 SVG 생성.
- Windows의 --freecadcmd 경로는 shlex 때문에 / 구분자를 사용한다.
- --headless는 별도 FreeCADCmd를 쓰며 화면 조작과 API 토큰이 필요 없다.
- 예: .venv-freecad/Scripts/python.exe tools/freecad/run_project.py tools/freecad/validate_head_revD.py --headless --timeout 300
- 실제 솔레노이드·롤러 형상은 없다. 전체 제작 승인본이 아니다.
- 이전 Rev C는 이력이다. C의 가이드·토글 방향·체결 생략 모델을 D와 섞지 않는다.
