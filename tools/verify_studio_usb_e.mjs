// 진짜 Chrome 화면에서 버튼을 눌러 컴파일한 펌웨어(가상 Uno)로 출력한다. 실제 보드는 쓰지 않는다.
// E 캔버스 화면용 사본: verify_studio_usb.mjs와 같은 하드웨어 동작·검증을 하고, 주소·이름표·화면 이동만 바꿨다.
// 먼저: python tools/verify_studio_firmware.py, 그리고 braille-studio에서 npm run build && npx vite preview --host 127.0.0.1 --port 5178
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {execFileSync} from 'node:child_process';
import {createRequire} from 'node:module';
import {VirtualUno,root} from './virtual_uno.mjs';
const pw=execFileSync('python',['-c','import pathlib,playwright;print(pathlib.Path(playwright.__file__).parent/"driver"/"package")'],{encoding:'utf8'}).trim();
const {chromium}=createRequire(import.meta.url)(pw);
const out=path.join(root,'tmp/qa_studio_e');fs.mkdirSync(out,{recursive:true});
const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});
const page=await browser.newPage({viewport:{width:1360,height:1100}});
const errors=[];page.on('pageerror',e=>errors.push(String(e)));
let uno,writer;
await page.exposeFunction('__open',async()=>{
  uno=new VirtualUno();await uno.open({baudRate:115200});writer=uno.writable.getWriter();
  const reader=uno.readable.getReader();
  (async()=>{try{for(;;){const {value,done}=await reader.read();if(done)break;await page.evaluate(v=>window.__push(v),[...value]);}}catch{await page.evaluate(()=>window.__unplug());}})();
});
await page.exposeFunction('__write',bytes=>writer.write(Uint8Array.from(bytes)));
await page.exposeFunction('__close',()=>uno.close());
await page.addInitScript(()=>{
  const port={readable:null,writable:null,
    async open(){let out;port.readable=new ReadableStream({start(c){out=c;}});port.writable=new WritableStream({write:chunk=>window.__write([...chunk])});
      window.__push=bytes=>out.enqueue(Uint8Array.from(bytes));window.__unplug=()=>{port.readable=null;out.error(new Error('gone'));};await window.__open();},
    async close(){await window.__close();}};
  Object.defineProperty(navigator,'serial',{value:{requestPort:async o=>{window.__filters=o.filters.length;return port;}}});
});
const button=(name,exact=true)=>page.getByRole('button',{name,exact});
const heading=(name,timeout=60000)=>page.getByRole('heading',{name,exact:true}).waitFor({timeout});
const completed=()=>page.getByTestId('completed').textContent();
const checks=[];const ok=t=>{checks.push(t);console.log('✓',t);};

await page.goto('http://127.0.0.1:5178/');
await page.getByText('8칸 · 1줄',{exact:true}).waitFor({timeout:20000});
await button('USB 프린터').click();await heading('프린터를 USB로 연결해 주세요');
assert.ok(await button('한 칸만 출력').isDisabled()); // 연결 전 화면의 주 버튼은 [장치 연결]이고, 출력 버튼은 잠겨 있다
await button('장치 연결').click();await heading('점자 8칸을 찍을 준비가 됐어요');
assert.equal(uno.pulses.length,0);assert.equal(uno.steps,0);assert.equal(await page.evaluate(()=>window.__filters),5);
ok('웹에서 [장치 연결]을 누르면 펌웨어와 연결되고, 아무것도 움직이지 않는다');

await button('출력 시작').click();await heading('프린터가 찍고 있어요');
assert.ok(await page.locator('#source-input').isDisabled());
await heading('다 찍었어요');
const masks=[0x23,0x12,0x09,0x3b,0x1a,0x20,0x1d,0x2c],flip2=[3,2,1,6,5,4];
assert.deepEqual(uno.pulses.map(p=>p.solenoid),masks.flatMap(m=>[1,2,3,4,5,6].filter(d=>m&(1<<(d-1))).map(d=>flip2[d-1])));
assert.equal(uno.steps,808*8);assert.equal(await completed(),'8');
assert.equal(await page.locator('#a4-paper [data-printed=true]').count(),uno.pulses.length);
await page.screenshot({path:path.join(out,'05-usb-done.png'),fullPage:true});
ok('"안녕하세요" 8칸이 버튼 한 번에 이어서 찍히고, 화면의 점과 찍힌 점 수가 같다');

await button('새 종이로 초기화').click();await heading('점자 8칸을 찍을 준비가 됐어요');
await button('한 칸만 출력').click();await heading('잠시 멈췄어요');assert.equal(await completed(),'1');
await button('이어서 출력').click();await heading('프린터가 찍고 있어요');await button('이 칸까지 찍고 일시정지').click();await heading('잠시 멈췄어요');
const paused=uno.pulses.length;await page.waitForTimeout(800);assert.equal(uno.pulses.length,paused);
ok('한 셀만 출력, 일시정지, 이어서 출력');

await button('이어서 출력').click();await heading('프린터가 찍고 있어요');
await button('정지 · 모두 OFF',false).click();await heading('정지했어요');uno.assertOff();
const stopped=uno.pulses.length;await page.waitForTimeout(800);assert.equal(uno.pulses.length,stopped);
assert.ok(await button('이어서 출력').isDisabled());
ok('정지하면 바로 꺼지고, 새 종이로 초기화하기 전에는 다시 찍지 않는다');

await button('새 종이로 초기화').click();
await button('점자 데이터').click();await page.locator('#source-input').fill('01 00\n3F');
await page.getByText('3칸 · 2줄',{exact:true}).waitFor();
const from=uno.pulses.length,steps=uno.steps;
await button('출력 시작').click();await heading('다음 줄로 종이를 옮겨 주세요');
assert.equal(uno.steps-steps,808*2);assert.match(await page.getByTestId('movement').textContent(),/2번째 줄/);
await button('다음 줄 출력').click();await heading('다 찍었어요');assert.equal(uno.pulses.length-from,7);
ok('빈 칸은 찍지 않고 보내기만 하고, 줄이 바뀌면 종이를 기다린다');

await page.getByRole('tab',{name:'장치'}).click();await button('찍는 방향 맞추기').click(); // 장치 탭 → 방향 맞추기 대화상자
const t=uno.pulses.length;await button('시험 출력').click();await page.getByText('찍었습니다.',{exact:false}).waitFor({timeout:60000});
assert.equal(uno.pulses.length-t,7);
await button('오른쪽 아래').click();await page.getByText('맞췄습니다.',{exact:false}).waitFor();
await button('닫기').click();await button('명령 직접 보내기').click();await button('보내기').click(); // 대화상자를 닫고 명령 대화상자로 (통신 기록은 펼치지 않아도 보인다)
await page.locator('.device-log pre').getByText('FLIP=1',{exact:false}).waitFor();
await page.screenshot({path:path.join(out,'06-usb-setup.png'),fullPage:true});await button('닫기').click();
ok('찍는 방향 맞추기와 명령 직접 보내기(SHOW)가 화면에서 된다');

await button('새 종이로 초기화').click();await button('출력 시작').click();await heading('프린터가 찍고 있어요');
while(!uno.on)await new Promise(setImmediate);
uno.unplug();await heading('프린터를 확인해 주세요');await page.getByRole('alert').getByText('USB 연결이 끊겼습니다',{exact:false}).waitFor();
ok('찍는 중에 USB가 빠지면 오류로 알린다');
assert.deepEqual(errors,[]);
fs.writeFileSync(path.join(out,'usb-result.json'),JSON.stringify({ok:true,checks,realBoardUsed:false},null,2));
console.log(`${checks.length}개 통과 (Chrome + 가상 Uno, 실제 보드 아님)`);
await browser.close();process.exit(0);
