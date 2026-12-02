// 한글 → 점자 → 앱의 BraillePrinter → 컴파일한 펌웨어(가상 Uno) → 종이에 찍힌 점 → 뒤집어 읽은 결과.
// 실제 USB나 보드는 쓰지 않는다. 먼저 python tools/verify_studio_firmware.py 로 컴파일한다.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {translateKorean} from '../braille-studio/src/core/translation.mjs';
import {BraillePrinter,FLIP_TEST,saveFlip} from '../braille-studio/src/core/printer.mjs';
import {VirtualUno,qa,build} from './virtual_uno.mjs';
async function connect(uno=new VirtualUno(),options={}){
  const log=[];const printer=new BraillePrinter(uno,{bootMs:0,onLine:l=>log.push(l),...options});
  await printer.connect();return {uno,printer,log};
}
// ---- 종이 모형 (mm, 위에서 봄, y는 위쪽이 +) ----
// place(n) = n번 솔레노이드의 핀 자리, travel = 종이가 나가는 쪽(-1 왼쪽, +1 오른쪽)
const picture=n=>({x:n>3?1.2:-1.2,y:2.4-((n-1)%3)*2.4}); // 위에서 본 1 4 / 2 5 / 3 6
function paperDots(uno,from,fromSteps,place,travel){
  return uno.pulses.slice(from).map(p=>{const at=place(p.solenoid);
    return {x:at.x-travel*6.2*(p.steps-fromSteps)/808,y:at.y};});
}
// 종이를 뒤집고, 먼저 찍힌 칸이 왼쪽에 오게 돌린다. 결과는 y가 아래로 +인 읽는 면 좌표.
const readingFace=(dots,travel)=>dots.map(d=>travel<0?{x:d.x,y:d.y}:{x:-d.x,y:-d.y});
function expected(masks){
  return masks.flatMap((m,i)=>[1,2,3,4,5,6].filter(d=>m&(1<<(d-1))).map(d=>({x:i*6.2+(d>3?1.2:-1.2),y:((d-1)%3)*2.4-2.4})));
}
const key=dots=>dots.map(d=>`${d.x.toFixed(2)},${d.y.toFixed(2)}`.replace(/-0\.00/g,'0.00')).sort().join(' ');
async function print(printer,masks){await printer.command('HOME');for(const m of masks)await printer.command(m?`CELL ${m.toString(16).padStart(2,'0')}`:'SPACE');}

const checks=[];const ok=text=>{checks.push(text);console.log('✓',text);};

{ // 연결, 한글 한 줄, 뒤집어 읽기
  const {uno,printer}=await connect();
  assert.equal(uno.pulses.length,0);assert.equal(uno.steps,0);uno.assertOff();
  ok('연결만으로는 코일도 모터도 움직이지 않는다');
  const {cells}=await translateKorean('가 나');assert.deepEqual(cells,[43,0,9]);
  await print(printer,cells);uno.assertOff();
  assert.equal(uno.steps,808*3);
  assert.equal(key(readingFace(paperDots(uno,0,0,picture,-1),-1)),key(expected(cells)));
  ok('"가 나": 위에서 찍은 점을 뒤집어 읽으면 같은 점자다 (칸 순서·좌우·위아래)');
  assert.ok(uno.pulses.every(p=>Math.abs(p.width-20)<.2));
  for(let i=1;i<uno.pulses.length;i++)assert.ok(uno.pulses[i].start-uno.pulses[i-1].end>=80);
  const gaps=uno.stepTimes.slice(1).map((t,i)=>t-uno.stepTimes[i]);assert.ok(Math.min(...gaps)>=1.49);
  ok('누름 20 ms, 쉼 80 ms 이상, 반스텝 1.5 ms 이상, 한 칸 808 반스텝');
  const before=uno.ms;await printer.command('CELL 15');const took=uno.ms-before;assert.ok(took>1400&&took<1800,String(took));
  ok(`CELL 15 한 번에 약 ${(took/1000).toFixed(2)}초 (PDF: 약 1.5초)`);
  await printer.close();
}
{ // 64가지 점 모양 × FLIP 4가지
  const {uno,printer}=await connect();
  await printer.command('SET CELLSTEPS 1');await printer.command('SET GAP 20');await printer.command('SET PULSE 5');
  const maps=[[1,2,3,4,5,6],[4,5,6,1,2,3],[3,2,1,6,5,4],[6,5,4,3,2,1]];
  for(let flip=0;flip<4;flip++){
    await printer.command(`SET FLIP ${flip}`);
    for(let m=0;m<64;m++){
      const from=uno.pulses.length;await printer.command(`CELL ${m.toString(16).padStart(2,'0')}`);
      assert.deepEqual(uno.pulses.slice(from).map(p=>p.solenoid),[1,2,3,4,5,6].filter(d=>m&(1<<(d-1))).map(d=>maps[flip][d-1]));
    }
  }
  ok('점 모양 64가지 × FLIP 4가지가 모두 맞는 핀을 켠다');
  await printer.close();
}
{ // 찍는 방향 맞추기: 어떤 번호 배치·종이 방향이어도 한 번에 맞는다
  let n=0;
  for(const travel of [-1,1])for(const mx of [1,-1])for(const my of [1,-1]){
    const place=s=>{const p=picture(s);return {x:p.x*mx,y:p.y*my};};
    const {uno,printer}=await connect();
    for(const line of FLIP_TEST)await printer.command(line);
    const first=readingFace(paperDots(uno,0,0,place,travel),travel)[0];
    await saveFlip(printer,{right:first.x>0,bottom:first.y>0});
    const from=uno.pulses.length,steps=uno.steps;await print(printer,[0x15,0x0b]);
    assert.equal(key(readingFace(paperDots(uno,from,steps,place,travel),travel)),key(expected([0x15,0x0b])));
    await printer.close();
    const again=await connect(new VirtualUno(uno.eeprom)); // 전원을 껐다 켜도 남는다
    const show=s=>/ FLIP=(\d)/.exec(s)[1];
    const saved=show(await again.printer.command('SHOW'));
    await again.printer.command('DEFAULTS');assert.equal(show(await again.printer.command('SHOW')),'2');
    assert.ok(travel<0&&mx>0&&my>0?saved==='2':true);await again.printer.close();n++;
  }
  ok(`찍는 방향 맞추기: 헤드 번호 배치 4가지 × 종이 방향 2가지 = ${n}가지 모두 한 번에 맞고, 전원을 꺼도 남는다`);
}
{ // 정지
  const {uno,printer}=await connect();
  await printer.command('SET PULSE 100');
  let job=printer.command('CELL 3F');const rejected=assert.rejects(job,{code:'STOPPED'});
  while(!uno.on)await new Promise(setImmediate);
  const at=uno.ms;await assert.rejects(printer.command('PING'),{code:'BUSY'});
  await printer.stop();await rejected;uno.assertOff();
  assert.ok(uno.pulses.at(-1).width<100,'누르던 코일이 바로 꺼진다');const pulses=uno.pulses.length;
  job=printer.command('SPACE');const moved=assert.rejects(job,{code:'STOPPED'});const s=uno.steps;
  while(uno.steps===s)await new Promise(setImmediate);
  await printer.stop();await moved;uno.assertOff();const left=uno.steps;
  await printer.command('PING');assert.equal(uno.steps,left);assert.equal(uno.pulses.length,pulses);
  ok('정지: 누르는 중에도, 종이를 보내는 중에도 바로 꺼지고 이어서 움직이지 않는다');
  const pressed=assert.rejects(printer.command('CELL 3F'),{code:'STOPPED'});
  while(!uno.on)await new Promise(setImmediate);
  uno.button(true);await pressed;uno.assertOff();
  await assert.rejects(printer.command('CELL 01'),{code:'STOPPED'});
  uno.button(false);const t=uno.ms;while(uno.ms<t+5)await new Promise(setImmediate);
  await printer.command('DOT 1 5');
  ok('D12 정지 버튼: 누르면 멈추고, 누르고 있는 동안은 찍기를 거부한다');
  await printer.close();
}
{ // 펌웨어가 바쁠 때와 잘못된 명령
  const {uno,printer,log}=await connect();
  const raw=async text=>{const n=log.length;await printer.writer.write(new TextEncoder().encode(text));
    const t=uno.ms;while(uno.ms<t+30)await new Promise(setImmediate);return log.slice(n).map(l=>l.slice(2));};
  assert.deepEqual(await raw('CELL 40\nCELL 1\nCELL ZZ\nCELL -1\nCELL\nDOT 7 20\nDOT 1 101\nSET PULSE 101\nSET DIRA 0\nSET X 1\n'),
    ['ERR RANGE','ERR ARG','ERR ARG','ERR ARG','ERR ARG','ERR RANGE','ERR RANGE','ERR RANGE','ERR RANGE','ERR ARG']);
  assert.deepEqual(await raw('WHAT\n'+'A'.repeat(60)+'\n\r\nping\r\n'),['ERR UNKNOWN','ERR ARG','OK BRAILLE 1']);
  assert.deepEqual(await raw('CELL 01\nCELL 02\nstop\n'),['ERR BUSY','ERR STOPPED','OK STOP']);
  uno.assertOff();assert.ok(uno.pulses.every(p=>p.solenoid===3),'거부한 명령은 아무것도 켜지 않는다');
  ok('틀린 명령은 ERR ARG·RANGE·UNKNOWN, 바쁠 때는 ERR BUSY, 켜지는 것 없음');
  await printer.close();
}
{ // USB가 빠지면
  let lost=0;const {uno,printer}=await connect(undefined,{onLost:()=>lost++});
  const job=assert.rejects(printer.command('CELL 3F'),{code:'LOST'});
  while(!uno.on)await new Promise(setImmediate);
  uno.unplug();await job;assert.equal(lost,1);
  await assert.rejects(printer.command('CELL 01'),{code:'LOST'});
  ok('USB가 빠지면 "완료"가 아니라 끊김으로 알린다');
}
fs.writeFileSync(path.join(qa,'roundtrip.json'),JSON.stringify({checks,firmwareSourceSha256:build.source_sha256,realBoardUsed:false},null,2));
console.log(`${checks.length}개 통과 (가상 Uno, 실제 보드 아님)`);process.exit(0);
