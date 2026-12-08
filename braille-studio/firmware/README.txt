BRAILLE_PRINTER: 점자 프린터 펌웨어 (Arduino Uno Rev3)

기준 회로: 점자프린터_아두이노회로_모음.pdf (11~13주차)
실제 보드에 올려 코일·모터를 움직이는 시험은 아직 하지 않았습니다.

올리는 법
1. 12V 전원을 끄고 Uno만 USB로 연결합니다.
2. Arduino IDE에서 BRAILLE_PRINTER/BRAILLE_PRINTER.ino를 엽니다.
3. 보드를 Arduino Uno, 포트를 그 Uno로 고르고 업로드합니다.
4. 시리얼 모니터를 닫습니다. 열려 있으면 앱이 연결하지 못합니다.

핀
- D2~D7  -> 모듈 SIG (솔레노이드 1~6). 한 번에 하나, 100ms 이하.
           솔레노이드 1~6 = D7 D3 D4 D6 D5 D2 (조립 배선에 맞춘 SOLENOID_PIN 표)
- D8~D11 -> ULN2003 IN1~IN4 (28BYJ-48 구동 롤)
- D12    -> 정지 버튼 -> GND (선택. 없어도 됩니다)
- 솔레노이드 12V와 모터 5V는 어댑터에서 옵니다. GND만 모두 공통입니다.
- Uno 5V와 LM2596 OUT+는 잇지 않습니다.

위에서 아래로 찍기 (FLIP)
점이 종이 밑면에 생기므로 종이를 뒤집어 읽습니다. CELL의 비트는 항상 읽는 면의 점 번호이고, 펌웨어가 FLIP 값으로 바로잡습니다.
- 0 그대로 / 1 좌우 교환(1-4 2-5 3-6) / 2 위아래 교환(1-3 4-6) / 3 둘 다
- 처음 값은 2입니다. 헤드를 위에서 볼 때 번호가 1 4 / 2 5 / 3 6이고 종이가 왼쪽으로 나가는 경우입니다.
- 종이가 나가는 방향과 솔레노이드 꽂은 순서에 따라 달라지므로, 앱의 [찍는 방향 맞추기]로 한 번 확인합니다.

명령 (115200 baud, 줄 끝 LF, 대소문자 상관없음)
PING            OK BRAILLE 1   연결 확인
HOME            OK HOME        지금 자리를 칸 0으로
CELL 15         OK             점을 찍고 한 칸 보냄 (00~3F, 두 자리)
SPACE           OK             한 칸만 보냄
STOP            OK STOP        모두 끔. 하던 명령은 ERR STOPPED
DOT 1 20        OK DOT         1번 솔레노이드(D7)를 20ms. FLIP을 쓰지 않는 배선 시험
FEED 1          OK FEED        1칸 보냄 (-100~100, 음수는 뒤로)
STEP A 64       OK STEP        모터만 64 반스텝 (-8192~8192)
SHOW            OK PULSE=...   설정 보기
SET PULSE 30    OK             설정 바꾸기
SAVE / DEFAULTS OK             저장 / 처음 값으로 (DEFAULTS 뒤에도 SAVE 해야 남음)
오류: ERR ARG, ERR RANGE, ERR BUSY, ERR STOPPED, ERR UNKNOWN

설정 (처음 값, 범위)
PULSE 20 (5~100 ms), GAP 80 (20~1000 ms), CELLSTEPS 808 (1~4096), STEPUS 1500 (900~5000 us), DIRA 1 (1 또는 -1), FLIP 2 (0~3)
- 칸 간격이 6.2mm와 다르면 CELLSTEPS를, 모터가 반대로 돌면 DIRA를 -1로 바꾸고 SAVE 합니다.

검사 (프로젝트 루트에서, 실제 보드 없이)
python tools/verify_studio_firmware.py     컴파일
node tools/verify_studio_roundtrip.mjs     앱 코드 + 컴파일한 펌웨어(가상 Uno)
node tools/verify_studio_usb.mjs           Chrome 화면 + 가상 Uno (먼저 braille-studio에서 npm run dev)
