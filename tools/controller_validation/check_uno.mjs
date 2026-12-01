// Executes the compiled AVR machine code locally. Does not access USB or boards.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {CPU,avrInstruction,AVRIOPort,AVRTimer,AVRUSART,PinState,
        portBConfig,portCConfig,portDConfig,timer0Config,timer1Config,timer2Config,usart0Config} from 'avr8js';

const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../..');
const qa=path.join(root,'tmp/qa_controller_revE');
const build=JSON.parse(fs.readFileSync(path.join(qa,'build.json'),'utf8'));
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
function loadProgram(hex) {
  const bytes=new Uint8Array(32768);let base=0;
  for(const line of hex.trim().split(/\r?\n/)) {
    assert.equal(line[0],':');
    const record=Uint8Array.from(line.slice(1).match(/../g),s=>parseInt(s,16));
    assert.equal(record.length,record[0]+5);
    assert.equal(record.reduce((sum,n)=>sum+n,0)&255,0,'Intel HEX checksum');
    const address=(record[1]<<8)|record[2],type=record[3],data=record.slice(4,-1);
    if(type===0) {assert(base+address+data.length<=bytes.length);bytes.set(data,base+address);}
    else if(type===4) base=((data[0]<<8)|data[1])*65536;
    else assert([1,3,5].includes(type),'Unsupported HEX record');
  }
  return new Uint16Array(bytes.buffer);
}
class Uno {
  constructor(record) {
    const hex=fs.readFileSync(path.join(root,record.hex));
    assert.equal(sha(hex),record.hex_sha256);
    assert.equal(sha(fs.readFileSync(path.join(root,record.source))),record.source_sha256);
    this.cpu=new CPU(loadProgram(hex.toString()));
    this.b=new AVRIOPort(this.cpu,portBConfig);this.c=new AVRIOPort(this.cpu,portCConfig);this.d=new AVRIOPort(this.cpu,portDConfig);
    this.timers=[new AVRTimer(this.cpu,timer0Config),new AVRTimer(this.cpu,timer1Config),new AVRTimer(this.cpu,timer2Config)];
    this.uart=new AVRUSART(this.cpu,usart0Config,16e6);
    this.lines=[];this.highEvents=[];this.gpioChanges=0;
    this.uart.onLineTransmit=line=>this.lines.push(line.replace(/\r$/,''));
    this.watched=[[this.b,portBConfig,0x0f],[this.c,portCConfig,0x0c],[this.d,portDConfig,0xfc]];
    for(const [port,config,mask] of this.watched) port.addListener(()=>{
      ++this.gpioChanges;
      for(let pin=0;pin<8;pin++) if((mask&(1<<pin))&&port.pinState(pin)===PinState.High)
        this.highEvents.push({cycle:this.cpu.cycles,port:config.PORT,pin});
    });
    this.instructions=0;
  }
  runMs(ms) {
    const end=this.cpu.cycles+Math.ceil(ms*16000);
    while(this.cpu.cycles<end) {avrInstruction(this.cpu);this.cpu.tick();++this.instructions;}
  }
  send(text,settle=30) {
    const start=this.lines.length;
    for(const byte of Buffer.from(text,'utf8')) {
      assert(this.uart.writeByte(byte),'UART byte accepted');this.runMs(.15);
    }
    this.runMs(settle);this.assertLow();return this.lines.slice(start);
  }
  assertLow() {
    assert.equal(this.highEvents.length,0,'Actuator GPIO drove HIGH');
    for(const [,config,mask] of this.watched) {
      assert.equal(this.cpu.data[config.DDR]&mask,mask,'Actuator pins configured as outputs');
      assert.equal(this.cpu.data[config.PORT]&mask,0,'Output latches LOW');
    }
  }
}
const results=[];
for(const record of build.builds) {
  const u=new Uno(record);u.runMs(40);u.assertLow();
  if(record.name==='ALL_OFF_ONLY') {
    assert.deepEqual(u.lines,['ALL_OFF_ONLY']);
    u.runMs(3000);u.assertLow();
    u.send('HOME\nCELL 3F\nSPACE\nSTOP\n!\n',100);
    assert.deepEqual(u.lines,['ALL_OFF_ONLY']);
    results.push({name:record.name,boot_and_idle:'passed',gpio_high_events:u.highEvents,
      emulated_ms:u.cpu.cycles/16000,instructions:u.instructions,scope:'Application from reset vector; no bootloader or physical circuit'});
    continue;
  }
  assert.deepEqual(u.lines,['FW UNO_PRECHECK 1 REVIEW_ONLY OUTPUTS_DISABLED']);
  const tests=[];
  function check(name,request,expected,settle=30) {
    const actual=u.send(request,settle);assert.deepEqual(actual,expected,name);
    tests.push({name,request,expected,actual});
  }
  check('ping','PING\n',['PONG REVIEW_ONLY']);
  check('status is locked','STATUS\n',['STATE LOCKED OUTPUT_COMMANDS_LOW']);
  check('home is never a fake success','HOME\n',['ERR HARDWARE_NOT_RELEASED']);
  check('space is rejected','SPACE\n',['ERR HARDWARE_NOT_RELEASED']);
  const masks=[];
  for(let mask=0;mask<64;mask++) {
    const hex=mask.toString(16).padStart(2,'0').toUpperCase();
    const dots=Array.from({length:6},(_,i)=>i+1).filter(n=>mask&(1<<(n-1)));
    const expected='PLAN_ONLY '+hex+(mask?' CLOSE_CONFIRMED'+dots.map(n=>' DOT'+n+' RETURN_CONFIRMED').join(''):'')+
      ' OPEN_CONFIRMED MOVE_COMPLETE END_PLAN';
    check('plan '+hex,'PLAN '+hex+'\n',[expected],32);
    check('live CELL '+hex+' rejected','CELL '+hex+'\n',['ERR HARDWARE_NOT_RELEASED']);
    masks.push({mask,hex,dots,plan:expected,physical_output_high_events:0});
  }
  check('lowercase hexadecimal and CRLF','PLAN 0f\r\n',[
    'PLAN_ONLY 0F CLOSE_CONFIRMED DOT1 RETURN_CONFIRMED DOT2 RETURN_CONFIRMED DOT3 RETURN_CONFIRMED DOT4 RETURN_CONFIRMED OPEN_CONFIRMED MOVE_COMPLETE END_PLAN']);
  for(const request of ['CELL 40','CELL FF','CELL -1','CELL 0x15','CELL 1','CELL 015','CELL GG','PLAN 40','PLAN 3F extra','PLAN 3F '])
    check('bad format '+request,request+'\n',['ERR BAD_MASK_OR_FORMAT']);
  check('unknown command','RUN\n',['ERR UNKNOWN_COMMAND']);
  check('case sensitive command','cell 15\n',['ERR UNKNOWN_COMMAND']);
  check('empty lines ignored','\n\r\n',[]);
  check('oversized line cannot execute suffix','X'.repeat(200)+'CELL 15\n',['ERR BAD_LINE']);
  check('recover after overflow','PING\n',['PONG REVIEW_ONLY']);
  check('NUL rejected','CELL\x0015\n',['ERR BAD_LINE']);
  check('non ASCII rejected','가\n',['ERR BAD_LINE']);
  check('CR inside command rejected','PI\rNG\n',['ERR BAD_LINE']);
  check('duplicate CR rejected','PING\r\r\n',['ERR BAD_LINE']);
  check('partial line times out','CELL 15',['ERR RX_ASSEMBLY_TIMEOUT'],270);
  check('no stale line survives timeout','\nPING\n',['PONG REVIEW_ONLY']);
  check('STOP command','STOP\n',['STOPPED OUTPUT_COMMANDS_LOW']);
  check('out of band stop clears partial line','CELL 15!',['STOPPED OUTPUT_COMMANDS_LOW']);
  check('out of band stop clears invalid overflow','X'.repeat(100)+'!PING\n',[
    'STOPPED OUTPUT_COMMANDS_LOW','PONG REVIEW_ONLY']);
  for(const [port,pin] of [[u.c,0],[u.c,1],[u.c,4],[u.b,4]]) {
    assert.equal(port.pinState(pin),PinState.InputPullUp,'Raw input configured INPUT_PULLUP');
    port.setPin(pin,true); // Explicit digital input fixture; no analog pullup model.
  }
  check('externally HIGH raw inputs do not imply readiness','INPUTS\n',['RAW H=1 O=1 C=1 STOP=1']);
  u.c.setPin(0,false);u.c.setPin(1,false);u.c.setPin(4,false);u.b.setPin(4,false);
  check('raw low inputs never arm outputs','INPUTS\n',['RAW H=0 O=0 C=0 STOP=0']);
  check('even asserted raw pins cannot enable HOME','HOME\n',['ERR HARDWARE_NOT_RELEASED']);
  check('even asserted raw pins cannot enable CELL','CELL 3F\n',['ERR HARDWARE_NOT_RELEASED']);
  u.runMs(3000);u.assertLow();
  results.push({name:record.name,tests,masks,gpio_high_events:u.highEvents,gpio_changes_observed:u.gpioChanges,
    emulated_ms:u.cpu.cycles/16000,instructions:u.instructions,
    wire_connection_or_actuation:'none; local AVR emulator only'});
}
const precheck=results.find(r=>r.name==='UNO_PRECHECK');
const report={emulator:'avr8js 0.21.1 MIT, local Node.js',cpu:'ATmega328P,16MHz application, no bootloader',
  compiled_machine_code_executed:true,source_and_hex_hashes_checked:true,
  tests:precheck.tests.length,all64plans_and64live_rejections:true,
  actuator_pins_observed:[2,3,4,5,6,7,8,9,10,11,'A2','A3'],gpio_high_events:0,
  real_board_or_USB_used:false,physical_actuation_verified:false,printer_runtime_complete:false,
  scope_limits:['No bootloader, brownout, real circuit, gate drive, current, timing at hardware pins, sensor qualification or mechanical motion',
    'Raw test inputs explicitly driven HIGH/LOW. Analog pullup behavior not modeled.'],
  builds:build.builds,results};
fs.writeFileSync(path.join(qa,'emulation.json'),JSON.stringify(report,null,2));
console.log(JSON.stringify({tests:report.tests,compiled_firmware_emulated:true,gpio_high_events:0,physical_actuation_verified:false}));
