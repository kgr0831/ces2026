Zoo MCP 연결 — C:\CES2026 전용

중지됨 — 사용자 요구: CAD 추가 사용료가 전혀 없는 구성.
Zoo MCP는 비활성화했고 실행 스크립트도 차단했습니다.
아래는 이전 연결 검사 기록입니다. 새 작업에는 사용하지 않습니다.

현재 상태
- 공식 Zoo MCP 0.33.0을 .venv-zoo에 설치했습니다.
- .codex/config.toml에 zoo 서버를 등록했습니다. 기존 전역 서버 설정은 수정하지 않았습니다.
- MCP 실제 초기화, 도구 42개 목록 수신, main.kcl 로컬 mock 검사를 통과했습니다.
- API 토큰 암호화 보관 및 실제 호스팅 CAD 엔진 인증을 확인했습니다.
- 실제 MCP 실행에서 400 x 600 x 6 mm, 부피 약 1,440,000 mm^3, 완전 구속 스케치 1개를 확인했습니다.
- top/front/isometric 3개 시점의 CAD 그림 및 STEP 내보내기를 통과했습니다.
- 실제 검사 기록: output\zoo\mcp_run_20261104_170954_967811\evaluation.json
- 설치판 Zoo Studio 1.5.3 로그인과 CES2026 CAD 로컬 라이브러리를 설정했습니다.
- 라이브러리 경로: C:\CES2026\output\zoo
- 작업할 프로젝트: stock_400x600x6 (main.kcl)
- MCP는 Zoo 내장 AI Zookeeper와 별개입니다. Codex가 KCL을 작성합니다.
- 첫 UI 점검 때 보낸 Zookeeper 요청 1회는 완료됐으며, 이후 사용자 요청에 따라 사용하지 않습니다.

사용자가 할 일
1. Set-ZooToken.cmd를 두 번 클릭합니다.
2. 한글 창의 'Zoo API 토큰 발급 페이지 열기'를 누릅니다.
3. https://zoo.dev/account/developer 에서 API 토큰을 생성·복사합니다.
4. 한글 입력창에 붙여 넣고 '로컬에 저장'을 누릅니다.
5. 채팅에 '저장 완료'라고만 알려주세요. 실제 토큰 값은 보내지 마세요.

토큰 보관
Windows 사용자 DPAPI로 암호화하여 LOCALAPPDATA\CES2026\ZooMcp\token.dpapi에 보관합니다.
토큰을 프로젝트, .codex/config.toml, .env 파일 또는 채팅에 기록하지 않습니다.
다른 Windows 사용자나 PC에서는 토큰 입력을 다시 해야 합니다.

검사와 사용
로컬 검사: .venv-zoo\Scripts\python.exe tools\zoo\probe_mcp.py
실제 CAD 검사: .venv-zoo\Scripts\python.exe tools\zoo\evaluate_model.py output\zoo\stock_400x600x6\main.kcl
실제 검사는 KCL을 한 번 실행하여 치수/부피, 3개 시점의 CAD 그림, STEP을 함께 요청합니다.
출력은 output\zoo\mcp_run_날짜시간 폴더에 저장합니다.
실제 검사는 Zoo API 사용량을 소비할 수 있습니다. 내장 AI를 호출하지 않습니다.
지속 세션을 열어 방치하는 방식은 사용하지 않습니다.

현재 대화에서 직접 MCP 도구가 보이지 않아도 로컬 MCP 클라이언트로 호출할 수 있습니다.
Codex의 직접 도구 목록에는 새 세션에서 프로젝트 설정이 반영될 수 있습니다.
서버가 enabled로 보이는 것과 Zoo API 인증이 확인된 것은 서로 다른 상태입니다.

공식 근거
https://zoo.dev/docs/developer-tools/mcp
https://github.com/KittyCAD/mcp
https://zoo.dev/docs/faq
https://developers.openai.com/codex/mcp
