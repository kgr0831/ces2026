Uno 사전 검증 - 이 PC에서 확인한 실행 방법

설치된 도구
- Arduino IDE에 포함된 공식 CLI1.5.1, Arduino AVR core1.8.8
- Node.js22.19.0, AVR8js0.21.1(MIT)
- 유료 API·클라우드 컴파일·실물 USB 장치 접속 없음

프로젝트 루트 C:/CES2026에서
1. python -X utf8 tools/build_uno_precheck.py
2. node tools/controller_validation/check_uno.mjs
3. python -X utf8 tools/build_controller_design.py
4. python -X utf8 tools/check_controller_design.py
5. python -X utf8 tools/package_design_revE.py

AVR8js 의존성이 없는 경우에만
cd C:/CES2026/tools/controller_validation
npm.cmd ci --ignore-scripts --no-audit --no-fund

build_uno_precheck.py에는 이 PC에 설치된 Arduino CLI와 AVR core 경로가 있다.
다른 PC에서 그대로 동작한다고 검증한 스크립트는 아니다.
명령들은 컴파일·로컬 에뮬레이션·문서 생성용이다. 업로드 명령은 포함하지 않는다.

확인한 범위
기존 ALL_OFF_ONLY와 새 UNO_PRECHECK를 Uno용으로 컴파일했다.
HEX와 소스 해시를 확인하고 실제 AVR 명령을 로컬 에뮬레이터에서 실행했다.
161개 명령/계획 검사 중12개 구동 GPIO의 HIGH 이벤트는0건이었다.
전원 투입은 애플리케이션 reset vector부터다. 부트로더·브라운아웃은 모델에 없다.
RAW 입력은 디지털 HIGH/LOW로 명시적으로 주입했다. 풀업 아날로그 성능 검증이 아니다.

UNO_PRECHECK는 실제 프린터 펌웨어가 아니다.
실제 움직임을 허용하는 모드·설정·명령이 없다.
PLAN의 CONFIRMED는 미래 동작의 전제이며 실제 센서 확인 결과가 아니다.
HOME·CELL·SPACE는 HARDWARE_NOT_RELEASED로 거부한다.
실제 센서 구조·개폐 링크·힘·복귀·발열·이송과 전체 운영 프로그램은 미완료다.
