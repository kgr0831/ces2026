// Review/preflight firmware for Uno Rev3 / ATmega328P.
// No code path intentionally drives any actuator output HIGH.
// Not printer runtime firmware. No qualification switch or live mode exists.
// Disconnect USB, 12V and actuator modules before changing any wiring.
// For a later USB-only check, leave 12V and every actuator disconnected.
#include <Arduino.h>

const uint8_t OUTPUT_PINS[] = {2,3,4,5,6,7,8,9,10,11,A2,A3};
const uint8_t RAW_INPUT_PINS[] = {A0,A1,A4,12};
const uint16_t RX_ASSEMBLY_TIMEOUT_MS = 250;
char lineBuffer[32];
uint8_t lineLength=0;
bool badLine=false, sawCR=false;
uint32_t lastRxMs=0;

void forceOutputsLow() {
  for (uint8_t i=0;i<sizeof(OUTPUT_PINS);++i) digitalWrite(OUTPUT_PINS[i],LOW);
}
void clearLine() { lineLength=0;badLine=false;sawCR=false; }
int8_t hexNibble(char ch) {
  if(ch>='0'&&ch<='9') return ch-'0';
  if(ch>='A'&&ch<='F') return ch-'A'+10;
  if(ch>='a'&&ch<='f') return ch-'a'+10;
  return -1;
}
bool maskAfter(const char *line,const char *prefix,uint8_t &mask) {
  const size_t n=strlen(prefix);
  if(strncmp(line,prefix,n)!=0 || strlen(line)!=n+2) return false;
  const int8_t a=hexNibble(line[n]),b=hexNibble(line[n+1]);
  if(a<0||b<0) return false;
  mask=(uint8_t)((a<<4)|b);
  return mask<=0x3f;
}
void printPlan(uint8_t mask) {
  Serial.print(F("PLAN_ONLY "));
  if(mask<16) Serial.print('0');
  Serial.print(mask,HEX);
  if(mask) {
    Serial.print(F(" CLOSE_CONFIRMED"));
    for(uint8_t bit=0;bit<6;++bit) if(mask&(1<<bit)) {
      Serial.print(F(" DOT"));Serial.print(bit+1);
      Serial.print(F(" RETURN_CONFIRMED"));
    }
  }
  Serial.println(F(" OPEN_CONFIRMED MOVE_COMPLETE END_PLAN"));
}
void handleLine(const char *line) {
  uint8_t mask=0;
  if(strcmp(line,"STOP")==0) {
    forceOutputsLow();Serial.println(F("STOPPED OUTPUT_COMMANDS_LOW"));
  } else if(strcmp(line,"PING")==0) {
    Serial.println(F("PONG REVIEW_ONLY"));
  } else if(strcmp(line,"STATUS")==0) {
    Serial.println(F("STATE LOCKED OUTPUT_COMMANDS_LOW"));
  } else if(strcmp(line,"VERSION")==0) {
    Serial.println(F("FW UNO_PRECHECK 1 REVIEW_ONLY"));
  } else if(strcmp(line,"INPUTS")==0) {
    Serial.print(F("RAW H="));Serial.print(digitalRead(A0));
    Serial.print(F(" O="));Serial.print(digitalRead(A1));
    Serial.print(F(" C="));Serial.print(digitalRead(A4));
    Serial.print(F(" STOP="));Serial.println(digitalRead(12));
  } else if(strcmp(line,"HELP")==0) {
    Serial.println(F("REVIEW: PING STATUS INPUTS VERSION PLAN xx STOP !"));
    Serial.println(F("HOME CELL xx SPACE: ERR HARDWARE_NOT_RELEASED"));
  } else if(strncmp(line,"PLAN",4)==0) {
    if(maskAfter(line,"PLAN ",mask)) printPlan(mask);
    else Serial.println(F("ERR BAD_MASK_OR_FORMAT"));
  } else if(strcmp(line,"HOME")==0 || strcmp(line,"SPACE")==0) {
    Serial.println(F("ERR HARDWARE_NOT_RELEASED"));
  } else if(strncmp(line,"CELL",4)==0) {
    if(maskAfter(line,"CELL ",mask)) Serial.println(F("ERR HARDWARE_NOT_RELEASED"));
    else Serial.println(F("ERR BAD_MASK_OR_FORMAT"));
  } else {
    Serial.println(F("ERR UNKNOWN_COMMAND"));
  }
}
void consume(char ch) {
  if(ch=='!') {
    forceOutputsLow();clearLine();Serial.println(F("STOPPED OUTPUT_COMMANDS_LOW"));return;
  }
  if(ch=='\n') {
    if(badLine) Serial.println(F("ERR BAD_LINE"));
    else if(lineLength) { lineBuffer[lineLength]='\0';handleLine(lineBuffer); }
    clearLine();return;
  }
  if(ch=='\r') { if(sawCR) badLine=true;sawCR=true;return; }
  if(sawCR || ch<0x20 || ch>0x7e) { badLine=true;return; }
  if(lineLength>=sizeof(lineBuffer)-1) { badLine=true;return; }
  lineBuffer[lineLength++]=ch;
}
void setup() {
  // LOW latch before DDR=output. External pulldowns remain required in hardware.
  for(uint8_t i=0;i<sizeof(OUTPUT_PINS);++i) {
    digitalWrite(OUTPUT_PINS[i],LOW);pinMode(OUTPUT_PINS[i],OUTPUT);
  }
  // These are raw reserved inputs, NOT installed/validated sensor claims.
  for(uint8_t i=0;i<sizeof(RAW_INPUT_PINS);++i) pinMode(RAW_INPUT_PINS[i],INPUT_PULLUP);
  Serial.begin(115200);
  Serial.println(F("FW UNO_PRECHECK 1 REVIEW_ONLY OUTPUTS_DISABLED"));
}
void loop() {
  forceOutputsLow();
  if((lineLength||badLine||sawCR) && (uint32_t)(millis()-lastRxMs)>=RX_ASSEMBLY_TIMEOUT_MS) {
    clearLine();Serial.println(F("ERR RX_ASSEMBLY_TIMEOUT"));
  }
  for(uint8_t n=0;n<16 && Serial.available();++n) {
    const char ch=(char)Serial.read();lastRxMs=millis();consume(ch);
  }
  forceOutputsLow();
}
