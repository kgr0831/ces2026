// Braille Studio: LIVE six-solenoid one-cell controller.
// Target: Arduino Uno Rev3 / ATmega328P,16MHz. D2..D7 -> Q1..Q6 SIG.
// This sketch DOES drive physical outputs after ARM + CELL.
// No paper motor, clamp, die or return sensor is controlled by this sketch.
// Use external 12V,common GND,external10k SIG pulldowns and flyback diodes.
// IRF520 gate drive, coil current, temperature, punch/die alignment need real tests.
#include <Arduino.h>
#include <avr/interrupt.h>
#include <util/atomic.h>
#include <stdarg.h>

#if !defined(__AVR_ATmega328P__) || F_CPU != 16000000UL
#error "BRAILLE_LIVE targets Uno Rev3 ATmega328P at16MHz only."
#endif

const uint8_t NONE=255;
const uint8_t MIN_PULSE_MS=20,MAX_PULSE_MS=80;
const uint16_t COOLDOWN_MS=1000,HEARTBEAT_MS=1500,RX_TIMEOUT_MS=250;
const uint8_t MILLIS_GUARD_MS=2; // Timer0's1.024ms quantization must not shorten the minimum OFF interval.
const uint8_t OTHER_LOW_PINS[]={8,9,10,11,A2,A3};
volatile uint8_t activeDot=NONE,endedDot=NONE,ticksLeft=0;
uint32_t session=0,blockedSession=0,lastHeartbeat=0,lastOffMs=0;
bool armed=false,busy=false;
uint16_t sequence=0,lastSequence=0;
uint8_t cellMask=0,remainingMask=0,cellPulse=20,lastMask=0,lastPulse=0;
char input[32];uint8_t inputLen=0;bool invalidInput=false,sawCR=false;
uint32_t lastByteMs=0;

// Bounded nonblocking serial replies. The ISR never prints.
const uint8_t TX_COUNT=6,TX_SIZE=48;
char tx[TX_COUNT][TX_SIZE];uint8_t txHead=0,txTail=0,txUsed=0;

ISR(TIMER1_COMPA_vect) {
  if(activeDot!=NONE && ticksLeft && --ticksLeft==0) {
    PORTD&=0x03; // D2..D7 OFF,preserve RX/TX.
    endedDot=activeDot;activeDot=NONE;
  }
}

void outputsOff() {
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
    PORTD&=0x03;activeDot=NONE;endedDot=NONE;ticksLeft=0;
  }
  lastOffMs=millis();
}
void resetInput() {inputLen=0;invalidInput=false;sawCR=false;}
void disarm() {
  outputsOff();busy=false;armed=false;remainingMask=0;
  if(session)blockedSession=session;
  session=0;
}
void emit(const char *format,...) {
  if(txUsed==TX_COUNT) {
    disarm();txHead=txTail=txUsed=0;
    strcpy(tx[txTail],"ERR TX_OVERFLOW");txTail=1;txUsed=1;return;
  }
  va_list args;va_start(args,format);
  vsnprintf(tx[txTail],TX_SIZE,format,args);va_end(args);
  txTail=(txTail+1)%TX_COUNT;++txUsed;
}
void stopNow() {
  disarm();resetInput();txHead=txTail=txUsed=0;
  emit("STOPPED");
}
void fault(const char *reason) {disarm();emit("ERR %s",reason);}
void drainOutput() {
  if(!txUsed)return;
  uint8_t n=strlen(tx[txHead]);
  if(Serial.availableForWrite()<(int)n+1)return;
  Serial.write((const uint8_t*)tx[txHead],n);Serial.write('\n');
  txHead=(txHead+1)%TX_COUNT;--txUsed;
}
bool number(const char *s,uint8_t base,uint32_t maximum,uint32_t &value,uint8_t exactLength=0) {
  if(!s||!*s||(exactLength&&strlen(s)!=exactLength))return false;
  value=0;
  for(;*s;++s) {
    uint8_t digit;
    if(*s>='0'&&*s<='9')digit=*s-'0';
    else if(*s>='A'&&*s<='F')digit=*s-'A'+10;
    else if(*s>='a'&&*s<='f')digit=*s-'a'+10;
    else return false;
    if(digit>=base||value>(maximum-digit)/base)return false;
    value=value*base+digit;
    if(value>maximum)return false;
  }
  return true;
}
bool validSession(char *token) {
  uint32_t supplied;
  return armed&&number(token,16,0xffffffffUL,supplied,8)&&supplied==session;
}
void finishCell() {
  busy=false;lastSequence=sequence;lastMask=cellMask;lastPulse=cellPulse;
  emit("DONE %08lX %u %02X",session,sequence,cellMask);
}
void handle(char *line) {
  char *parts[6];uint8_t count=0;char *save;
  char *token=strtok_r(line," ",&save);
  while(token&&count<6){parts[count++]=token;token=strtok_r(NULL," ",&save);}
  if(token||!count){fault("BAD_FORMAT");return;}
  if(count==1&&strcmp(parts[0],"STOP")==0){stopNow();return;}
  if(count==1&&strcmp(parts[0],"HELLO")==0){emit("READY BB1 6");return;}
  if(strcmp(parts[0],"ARM")==0) {
    uint32_t supplied;
    if(count!=2||!number(parts[1],16,0xffffffffUL,supplied,8)||!supplied){fault("BAD_SESSION");return;}
    if(supplied==blockedSession){emit("ERR OLD_SESSION");return;}
    if(armed&&supplied==session){lastHeartbeat=millis();emit("ARMED %08lX",session);return;}
    if(busy){emit("ERR BUSY");return;}
    outputsOff();session=supplied;armed=true;lastSequence=0;lastMask=lastPulse=0;
    lastHeartbeat=millis();emit("ARMED %08lX",session);return;
  }
  if(strcmp(parts[0],"PING")==0) {
    if(count!=2||!validSession(parts[1])){emit("ERR NOT_ARMED");return;}
    lastHeartbeat=millis();emit("PONG %08lX",session);return;
  }
  if(strcmp(parts[0],"CELL")==0) {
    uint32_t seq,mask,pulse;
    if(count!=5||!number(parts[2],10,65535,seq)||seq==0||
       !number(parts[3],16,63,mask,2)||!number(parts[4],10,MAX_PULSE_MS,pulse)||pulse<MIN_PULSE_MS) {
      fault("BAD_CELL");return;
    }
    if(!validSession(parts[1])){emit("ERR NOT_ARMED");return;}
    if(busy) {
      if(seq==sequence&&mask==cellMask&&pulse==cellPulse)emit("BUSY %08lX %u",session,sequence);
      else emit("ERR BUSY");
      return;
    }
    if(seq==lastSequence&&lastSequence) {
      if(mask==lastMask&&pulse==lastPulse)emit("DONE %08lX %u %02X",session,lastSequence,lastMask);
      else emit("ERR SEQUENCE_REUSE");
      return;
    }
    if(lastSequence==65535||seq!=(uint16_t)(lastSequence+1)){emit("ERR SEQUENCE_ORDER");return;}
    sequence=seq;cellMask=remainingMask=mask;cellPulse=pulse;busy=true;lastHeartbeat=millis();
    emit("BEGIN %08lX %u %02X",session,sequence,cellMask);
    if(!remainingMask)finishCell();
    return;
  }
  emit("ERR UNKNOWN_COMMAND");
}
void consume(char ch) {
  if(ch=='!'){stopNow();return;}
  if(ch=='\n') {
    if(invalidInput)fault("BAD_LINE");
    else if(inputLen){input[inputLen]='\0';handle(input);}
    resetInput();return;
  }
  if(ch=='\r'){if(sawCR)invalidInput=true;sawCR=true;return;}
  if(sawCR||ch<0x20||ch>0x7e||inputLen>=sizeof(input)-1){invalidInput=true;return;}
  input[inputLen++]=ch;
}
void tickCell() {
  uint8_t ended,current;
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE){ended=endedDot;endedDot=NONE;current=activeDot;}
  if(ended!=NONE) {
    lastOffMs=millis();emit("DOT %08lX %u %u 0",session,sequence,ended+1);
    if(!remainingMask){finishCell();return;}
  }
  if(!busy||current!=NONE||(uint32_t)(millis()-lastOffMs)<(uint16_t)(COOLDOWN_MS+MILLIS_GUARD_MS))return;
  uint8_t next=0;while(next<6&&!(remainingMask&(1<<next)))++next;
  if(next>=6){finishCell();return;}
  remainingMask&=~(1<<next);
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
    ticksLeft=cellPulse;endedDot=NONE;TCNT1=0;TIFR1=_BV(OCF1A);
    activeDot=next;PORTD=(PORTD&0x03)|_BV(next+2);
  }
  emit("DOT %08lX %u %u 1",session,sequence,next+1);
}
void setup() {
  for(uint8_t pin=2;pin<=7;++pin){digitalWrite(pin,LOW);pinMode(pin,OUTPUT);}
  for(uint8_t i=0;i<sizeof(OTHER_LOW_PINS);++i){digitalWrite(OTHER_LOW_PINS[i],LOW);pinMode(OTHER_LOW_PINS[i],OUTPUT);}
  outputsOff();
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
    TCCR1A=0;TCCR1B=0;TCNT1=0;OCR1A=249;TIFR1=_BV(OCF1A);
    TIMSK1=_BV(OCIE1A);TCCR1B=_BV(WGM12)|_BV(CS11)|_BV(CS10);
  }
  Serial.begin(115200);emit("READY BB1 6");
}
void loop() {
  if(armed&&(uint32_t)(millis()-lastHeartbeat)>=HEARTBEAT_MS)fault("HEARTBEAT_TIMEOUT");
  if((inputLen||invalidInput||sawCR)&&(uint32_t)(millis()-lastByteMs)>=RX_TIMEOUT_MS) {
    resetInput();fault("RX_TIMEOUT");
  }
  for(uint8_t n=0;n<32&&Serial.available();++n){char ch=(char)Serial.read();lastByteMs=millis();consume(ch);}
  tickCell();drainOutput();
}
