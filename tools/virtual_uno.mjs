// 컴파일한 BRAILLE_PRINTER.ino를 돌리는 가상 Uno. Web Serial의 SerialPort처럼 쓴다. 실제 보드는 쓰지 않는다.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {fileURLToPath} from 'node:url';
import avr from './controller_validation/node_modules/avr8js/dist/cjs/index.js';
const {CPU,avrInstruction,AVRIOPort,AVRTimer,AVRUSART,AVREEPROM,EEPROMMemoryBackend,PinState,
  portBConfig,portDConfig,timer0Config,timer1Config,usart0Config}=avr;
export const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
export const qa=path.join(root,'tmp/qa_studio_device');
export const build=JSON.parse(fs.readFileSync(path.join(qa,'build.json'),'utf8'));
const read=p=>fs.readFileSync(path.join(root,p));
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
assert.equal(sha(read(build.source)),build.source_sha256,'스케치가 바뀌었으면 다시 컴파일');
assert.equal(sha(read(build.hex)),build.hex_sha256);

function program(){
  const bytes=new Uint8Array(32768);
  for(const line of read(build.hex).toString().trim().split(/\r?\n/)){
    const r=Uint8Array.from(line.slice(1).match(/../g),x=>parseInt(x,16));
    if(r[3]===0)bytes.set(r.slice(4,-1),(r[1]<<8)|r[2]);
  }
  return new Uint16Array(bytes.buffer);
}
const PHASES=[1,3,2,6,4,12,8,9];
const SOLENOID_PIN=[7,3,4,5,6,2]; // BRAILLE_PRINTER.ino의 SOLENOID_PIN과 같게
// Web Serial의 SerialPort처럼 보이는 가상 Uno.
export class VirtualUno{
  constructor(eeprom=new EEPROMMemoryBackend(1024)){
    this.eeprom=eeprom;this.cpu=new CPU(program(),2048);const cpu=this.cpu;
    this.b=new AVRIOPort(cpu,portBConfig);this.d=new AVRIOPort(cpu,portDConfig);
    this.parts=[new AVRTimer(cpu,timer0Config),new AVRTimer(cpu,timer1Config),new AVREEPROM(cpu,eeprom)];
    this.serial=new AVRUSART(cpu,usart0Config,16e6);
    // avr8js 버그: 수신을 켠 채 UCSRB에 쓰면 막 도착한 글자의 수신 신호(RXC)를 지운다. 실제 칩은 지우지 않는다.
    const {UCSRA,UCSRB}=usart0Config,hook=cpu.writeHooks[UCSRB];
    cpu.writeHooks[UCSRB]=(...args)=>{const waiting=cpu.data[UCSRA]&0x80,done=hook(...args);if(waiting)cpu.setInterruptFlag(this.serial.RXC);return done;};
    this.input=[];this.pulses=[];this.on=null;this.steps=0;this.stepTimes=[];this.lastPhase=null;this.running=false;
    this.b.setPin(4,true); // D12 풀업
    this.serial.onByteTransmit=byte=>this.out?.enqueue(Uint8Array.of(byte));
    this.d.addListener(()=>this.watch());this.b.addListener(()=>this.watch());
  }
  get ms(){return this.cpu.cycles/16000;}
  get coils(){return this.cpu.data[portDConfig.PORT]&this.cpu.data[portDConfig.DDR]&0xfc;}
  get motor(){return this.cpu.data[portBConfig.PORT]&this.cpu.data[portBConfig.DDR]&0x0f;}
  watch(){
    const coils=this.coils,motor=this.motor;
    assert.equal(coils&(coils-1),0,'코일은 한 번에 하나만');
    assert.ok(!(coils&&motor),'찍는 동안 모터는 꺼져 있어야 한다');
    const solenoid=coils?SOLENOID_PIN.indexOf(Math.log2(coils))+1:null;
    if(this.on&&this.on.solenoid!==solenoid){this.pulses.push({...this.on,end:this.ms,width:this.ms-this.on.start});this.on=null;}
    if(solenoid&&!this.on)this.on={solenoid,start:this.ms,steps:this.steps};
    if(motor){
      const now=PHASES.indexOf(motor);assert.ok(now>=0,'반스텝 8단계 중 하나');
      if(now!==this.lastPhase){
        const diff=this.lastPhase===null?1:(now-this.lastPhase+8)%8;assert.ok(diff===1||diff===7,'한 단계씩만');
        this.steps+=diff===1?1:-1;this.lastPhase=now;this.stepTimes.push(this.ms);
      }
    }
  }
  async open(options){
    assert.equal(options.baudRate,115200);
    this.readable=new ReadableStream({start:c=>{this.out=c;},cancel:()=>{this.out=null;}});
    this.writable=new WritableStream({write:chunk=>{this.input.push(...chunk);}});
    this.running=true;this.pump();
  }
  pump(){
    if(!this.running)return;
    const end=this.cpu.cycles+320000;
    while(this.cpu.cycles<end){
      if(this.input.length&&!this.serial.rxBusy&&this.serial.writeByte(this.input[0]))this.input.shift();
      avrInstruction(this.cpu);this.cpu.tick();
    }
    setImmediate(()=>this.pump());
  }
  async close(){this.running=false;this.readable=this.writable=null;}
  unplug(){this.running=false;const out=this.out;this.out=null;this.readable=null;out.error(new Error('unplugged'));}
  button(down){this.b.setPin(4,!down);}
  assertOff(){assert.equal(this.coils,0);assert.equal(this.motor,0);}
}
