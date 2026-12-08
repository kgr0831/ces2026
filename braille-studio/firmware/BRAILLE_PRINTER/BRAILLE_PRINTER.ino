// 점자 프린터 펌웨어 — Arduino Uno Rev3 (ATmega328P, 16 MHz)
//
// 회로 (점자프린터_아두이노회로_모음.pdf, 11~13주차)
//   D2~D7  → IRF520 모듈 SIG → 솔레노이드 1~6       HIGH = 켜짐, 한 번에 하나, 100 ms 이하
//            어느 솔레노이드가 어느 핀인지는 SOLENOID_PIN 표 (조립 배선에 맞춤)
//   D8~D11 → ULN2003 IN1~IN4 → 28BYJ-48 구동 롤     반스텝 8단계, 4096 반스텝 ≈ 한 바퀴
//   D12    → 정지 버튼 → GND (선택)                  안 달아도 된다 (내부 풀업)
//   USB    → PC, 115200 baud, 줄 끝 LF
//
// 헤드가 종이 위에서 아래로 찍는다. 점은 종이 밑면으로 튀어나오고, 종이를 뒤집어서 읽는다.
// CELL의 비트는 항상 "읽는 면"의 점 번호다. 뒤집힘은 이 펌웨어가 FLIP 값으로 바로잡는다.
//   FLIP 0 그대로 · 1 좌우 교환(1↔4 2↔5 3↔6) · 2 위아래 교환(1↔3 4↔6) · 3 둘 다
//   처음 값 2: 헤드를 위에서 볼 때 번호가 1 4 / 2 5 / 3 6이고 종이가 왼쪽으로 나가는 경우.
//   종이가 오른쪽으로 나가면 1. 번호를 이미 읽는 면에 맞춰 꽂았다면 0.
//   앱의 [찍는 방향 맞추기]가 실제로 찍어 보고 정해 준다.
#include <Arduino.h>
#include <EEPROM.h>
#include <util/atomic.h>

#if !defined(__AVR_ATmega328P__) || F_CPU != 16000000UL
#error "Arduino Uno Rev3 (ATmega328P, 16 MHz) 전용입니다."
#endif

struct Settings { uint16_t magic; int16_t pulse, gap, cellSteps, stepUs, dirA, flip; };
const Settings FACTORY = {0xB201, 20, 80, 808, 1500, 1, 2};
struct Field { const char *name; int16_t Settings::*value; int16_t low, high; };
const Field FIELDS[] = {
  {"PULSE", &Settings::pulse, 5, 100},          // 점 하나를 누르는 시간(ms)
  {"GAP", &Settings::gap, 20, 1000},            // 누른 뒤 쉬는 시간(ms)
  {"CELLSTEPS", &Settings::cellSteps, 1, 4096}, // 한 칸(6.2 mm) 반스텝 수
  {"STEPUS", &Settings::stepUs, 900, 5000},     // 반스텝 하나의 시간(us)
  {"DIRA", &Settings::dirA, -1, 1},             // 모터 방향: 1 또는 -1
  {"FLIP", &Settings::flip, 0, 3},              // 뒤집힘 보정 (위 설명)
};
Settings cfg = FACTORY;

bool allowed(const Field &f, long v) {
  return v >= f.low && v <= f.high && !(f.value == &Settings::dirA && v == 0);
}
void loadSettings() {
  EEPROM.get(0, cfg);
  bool good = cfg.magic == FACTORY.magic;
  for (const Field &f : FIELDS) good = good && allowed(f, cfg.*f.value);
  if (!good) cfg = FACTORY;
}

// ---- 출력 ----
const uint8_t PHASES[8] = {0b0001, 0b0011, 0b0010, 0b0110, 0b0100, 0b1100, 0b1000, 0b1001};
uint8_t phase = 0;
volatile uint8_t coilTicks = 0;   // 켜진 코일의 남은 시간(ms). 0 = 모두 꺼짐
volatile uint8_t buttonTicks = 0; // D12가 눌린 채 지난 시간(ms), 20에서 멈춤

// 1 ms마다. 코일은 여기서 꺼진다 — 나머지 코드가 멈춰도 100 ms를 넘지 않는다.
ISR(TIMER1_COMPA_vect) {
  if (coilTicks && --coilTicks == 0) PORTD &= 0x03;
  if (PINB & _BV(4)) buttonTicks = 0;
  else if (buttonTicks < 20) buttonTicks++;
}
bool stopPressed() { return buttonTicks >= 20; }
void motorOff() { PORTB &= 0xF0; }
// 솔레노이드 n(1~6)이 실제로 꽂힌 Uno 핀 (12-07 조립 배선). 모두 D2~D7 = PORTD.
// 번호는 아래 FLIP 설명과 같은 기준: 위에서 보고 종이가 왼쪽으로 나갈 때 1 4 / 2 5 / 3 6.
const uint8_t SOLENOID_PIN[6] = {7, 3, 4, 6, 5, 2};
void fire(uint8_t solenoid, uint8_t ms) { // solenoid 1~6 → SOLENOID_PIN
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
    coilTicks = ms;
    TCNT1 = 0;
    TIFR1 = _BV(OCF1A);
    PORTD = (PORTD & 0x03) | _BV(SOLENOID_PIN[solenoid - 1]);
  }
}
uint8_t solenoidFor(uint8_t dot) { // 읽는 면의 점 1~6 → 솔레노이드 1~6
  uint8_t column = (dot - 1) / 3, row = (dot - 1) % 3;
  if (cfg.flip & 1) column ^= 1;
  if (cfg.flip & 2) row = 2 - row;
  return column * 3 + row + 1;
}

// ---- 작업 하나: 점을 차례로 찍고 → 종이를 보낸다 ----
enum State : uint8_t { IDLE, NEXT, PULSING, RESTING, FEEDING };
State state = IDLE;
uint8_t queue[6], queued = 0, taken = 0, pulseMs = 0;
int32_t stepsLeft = 0;
int16_t cellsMoved = 0, position = 0;
uint32_t restFrom = 0, stepAt = 0;
const char *doneReply = "";

void start(const char *reply, int32_t steps, int16_t cells) {
  doneReply = reply;
  stepsLeft = steps * cfg.dirA;
  cellsMoved = cells;
  taken = 0;
  state = NEXT;
}
void allOff() {
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) { coilTicks = 0; PORTD &= 0x03; }
  motorOff();
  queued = taken = 0;
  stepsLeft = 0;
  state = IDLE;
}
void work() {
  switch (state) {
    case IDLE:
      return;
    case NEXT:
      if (taken < queued) { fire(queue[taken++], pulseMs); state = PULSING; }
      else if (stepsLeft) { stepAt = micros() - cfg.stepUs; state = FEEDING; }
      else { queued = taken = 0; position += cellsMoved; state = IDLE; Serial.println(doneReply); }
      return;
    case PULSING:
      if (!coilTicks) { restFrom = millis(); state = RESTING; }
      return;
    case RESTING: // >: millis()의 1 ms 오차 때문에 쉬는 시간이 짧아지지 않게
      if (millis() - restFrom > (uint16_t)cfg.gap + 1) state = NEXT;
      return;
    case FEEDING:
      if (micros() - stepAt < (uint16_t)cfg.stepUs) return;
      stepAt = micros();
      if (!stepsLeft) { motorOff(); state = NEXT; return; }
      phase = (phase + (stepsLeft > 0 ? 1 : 7)) & 7;
      stepsLeft += stepsLeft > 0 ? -1 : 1;
      PORTB = (PORTB & 0xF0) | PHASES[phase];
  }
}

// ---- 명령 ----
bool number(const char *s, int base, long &v) {
  char *end;
  v = strtol(s, &end, base);
  return *s && !*end;
}
void error(const char *why) { Serial.print(F("ERR ")); Serial.println(why); }

void handle(char *line) {
  char *arg[4] = {}, *save;
  uint8_t n = 0;
  strupr(line);
  for (char *t = strtok_r(line, " ", &save); t; t = strtok_r(NULL, " ", &save))
    if (n < 4) arg[n++] = t;
  if (!n) return;
  #define IS(name) (!strcmp(arg[0], name))
  long a, b;

  if (IS("STOP")) {
    bool busy = state != IDLE;
    allOff();
    if (busy) error("STOPPED"); // 하던 명령의 답
    Serial.println(F("OK STOP"));
    return;
  }
  if (state != IDLE) { error("BUSY"); return; }

  if (IS("PING") || IS("HOME") || IS("SPACE") || IS("SHOW") || IS("SAVE") || IS("DEFAULTS")) {
    if (n != 1) { error("ARG"); return; }
    if (IS("PING")) Serial.println(F("OK BRAILLE 1"));
    else if (IS("HOME")) { position = 0; Serial.println(F("OK HOME")); }
    else if (IS("SAVE")) { EEPROM.put(0, cfg); Serial.println(F("OK")); }
    else if (IS("DEFAULTS")) { cfg = FACTORY; Serial.println(F("OK")); }
    else if (IS("SHOW")) {
      Serial.print(F("OK"));
      for (const Field &f : FIELDS) {
        Serial.print(' '); Serial.print(f.name); Serial.print('='); Serial.print(cfg.*f.value);
      }
      Serial.print(F(" POS=")); Serial.println(position);
    }
    else if (stopPressed()) error("STOPPED");
    else start("OK", cfg.cellSteps, 1);
  } else if (IS("SET")) {
    if (n != 3 || !number(arg[2], 10, a)) { error("ARG"); return; }
    for (const Field &f : FIELDS) if (!strcmp(arg[1], f.name)) {
      if (!allowed(f, a)) { error("RANGE"); return; }
      cfg.*f.value = a;
      Serial.println(F("OK"));
      return;
    }
    error("ARG");
  } else if (IS("CELL")) {
    if (n != 2 || strlen(arg[1]) != 2 || !isxdigit(arg[1][0]) || !number(arg[1], 16, a)) { error("ARG"); return; }
    if (a > 0x3F) { error("RANGE"); return; }
    if (stopPressed()) { error("STOPPED"); return; }
    for (uint8_t dot = 1; dot <= 6; dot++) if (a & _BV(dot - 1)) queue[queued++] = solenoidFor(dot);
    pulseMs = cfg.pulse;
    start("OK", cfg.cellSteps, 1);
  } else if (IS("DOT")) { // 배선 시험: 보정 없이 n번 솔레노이드(SOLENOID_PIN)를 바로 켠다
    if (n != 3 || !number(arg[1], 10, a) || !number(arg[2], 10, b)) { error("ARG"); return; }
    if (a < 1 || a > 6 || b < 1 || b > 100) { error("RANGE"); return; }
    if (stopPressed()) { error("STOPPED"); return; }
    queue[queued++] = a;
    pulseMs = b;
    start("OK DOT", 0, 0);
  } else if (IS("FEED")) {
    if (n != 2 || !number(arg[1], 10, a)) { error("ARG"); return; }
    if (a < -100 || a > 100) { error("RANGE"); return; }
    if (stopPressed()) { error("STOPPED"); return; }
    start("OK FEED", a * cfg.cellSteps, a);
  } else if (IS("STEP")) {
    if (n != 3 || strcmp(arg[1], "A") || !number(arg[2], 10, a)) { error("ARG"); return; }
    if (a < -8192 || a > 8192) { error("RANGE"); return; }
    if (stopPressed()) { error("STOPPED"); return; }
    start("OK STEP", a, 0);
  } else error("UNKNOWN");
}

char input[32];
uint8_t inputLength = 0;
bool tooLong = false;
void readSerial() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\r') continue;
    if (c != '\n') {
      if (inputLength < sizeof(input) - 1) input[inputLength++] = c;
      else tooLong = true;
      continue;
    }
    input[inputLength] = '\0';
    if (tooLong) error("ARG");
    else handle(input);
    inputLength = 0;
    tooLong = false;
  }
}

void setup() {
  PORTD &= 0x03; DDRD |= 0xFC;            // D2~D7 꺼진 채로 출력
  PORTB = (PORTB & 0xF0) | _BV(4);        // D8~D11 꺼짐, D12 풀업
  DDRB = (DDRB & 0xE0) | 0x0F;
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {     // Timer1: 1 kHz
    TCCR1A = 0;
    TCCR1B = _BV(WGM12) | _BV(CS11) | _BV(CS10);
    TCNT1 = 0;
    OCR1A = 249;
    TIFR1 = _BV(OCF1A);
    TIMSK1 = _BV(OCIE1A);
  }
  loadSettings();
  Serial.begin(115200);
}
void loop() {
  if (state != IDLE && stopPressed()) { allOff(); error("STOPPED"); }
  readSerial();
  work();
}
