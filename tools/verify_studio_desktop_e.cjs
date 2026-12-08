// E 캔버스 화면용 사본: verify_studio_desktop.cjs와 같은 검사, 이름표와 메뉴·탭 이동만 바꿨다.
const {execFileSync}=require('node:child_process');
const path=require('node:path');
const fs=require('node:fs');
const assert=require('node:assert/strict');
const root=path.resolve(__dirname,'..');
const pwDir=execFileSync('python',['-c','import pathlib,playwright;print(pathlib.Path(playwright.__file__).parent/"driver"/"package")'],{encoding:'utf8'}).trim();
const {_electron:electron}=require(pwDir);
(async()=>{
 const env={...process.env};delete env.ELECTRON_RUN_AS_NODE;delete env.STUDIO_DEV_URL;
 const executable=process.argv[2]||require(path.join(root,'braille-studio/node_modules/electron'));
 const app=await electron.launch({executablePath:executable,args:process.argv[2]?[]:[path.join(root,'braille-studio')],env,timeout:30000});
 const out=path.join(root,'tmp/qa_studio');fs.mkdirSync(out,{recursive:true});
 try{
  const page=await app.firstWindow();const errors=[];page.on('pageerror',e=>errors.push(String(e)));
  await page.getByText('8칸 · 1줄',{exact:true}).waitFor({timeout:20000});
  assert.ok(page.url().startsWith('file:'));
  const prefs=await app.evaluate(({BrowserWindow})=>{const w=BrowserWindow.getAllWindows()[0];const p=w.webContents.getLastWebPreferences();return {sandbox:p.sandbox,contextIsolation:p.contextIsolation,nodeIntegration:p.nodeIntegration};});
  assert.deepEqual(prefs,{sandbox:true,contextIsolation:true,nodeIntegration:false});
  const bridge=await page.evaluate(()=>({available:!!window.studioDesktop,serial:!!navigator.serial,secure:window.isSecureContext,node:typeof window.require}));
  assert.deepEqual([bridge.available,bridge.serial,bridge.secure],[true,true,true]);assert.equal(bridge.node,'undefined');
  await page.locator('#demo-speed').fill('40');await page.getByRole('button',{name:'한 칸씩 보기',exact:true}).click();
  await page.getByRole('heading',{name:'잠시 멈췄어요',exact:true}).waitFor();assert.equal(await page.getByTestId('completed').textContent(),'1');
  await page.screenshot({path:path.join(out,'04-desktop.png'),fullPage:true});
  await page.getByRole('button',{name:'새 종이로 초기화'}).click();await page.getByRole('button',{name:'USB 프린터',exact:true}).click();
  // Uno가 없는 PC: 연결을 누르면 앱이 안내 창을 띄우고, 포트는 열지 않는다.
  await app.evaluate(({dialog})=>{globalThis.__boxes=[];dialog.showMessageBox=async(_w,o)=>{globalThis.__boxes.push(o);return {response:o.cancelId??0};};});
  await page.getByRole('button',{name:'장치 연결',exact:true}).click();
  await page.getByRole('button',{name:'장치 연결',exact:true}).waitFor();
  for(let i=0;i<50&&!(await app.evaluate(()=>globalThis.__boxes.length));i++)await page.waitForTimeout(100);
  const boxes=await app.evaluate(()=>globalThis.__boxes.map(b=>b.message));
  assert.deepEqual(boxes,['Arduino Uno를 찾지 못했습니다.']);
  await page.waitForTimeout(300);assert.equal(await page.getByRole('alert').count(),0);
  await page.getByRole('tab',{name:'장치',exact:true}).click();await page.getByRole('button',{name:'A4 고정틀 파일',exact:false}).click(); // E: 고정틀은 장치 탭에 있다
  assert.equal(await page.locator('.holder-modal img').evaluate(i=>i.complete&&i.naturalWidth>0),true);
  await page.getByRole('button',{name:'단계별 조립도 보기',exact:true}).click();
  await page.frameLocator('iframe').getByRole('heading',{name:'A4 종이 고정틀',exact:true}).waitFor();
  const zipPath=path.join(out,'desktop-holder-download.zip');
  await app.evaluate(({dialog},target)=>{dialog.showSaveDialog=async()=>({canceled:false,filePath:target});},zipPath);
  await page.getByRole('link',{name:'STL·CAD·조립 설명 다운로드',exact:true}).click();
  await page.getByText('고정틀 파일을 저장했습니다.',{exact:true}).first().waitFor(); // E: 결과는 토스트로 보인다
  assert.ok(fs.statSync(zipPath).size>1000000);
  const dataPath=path.join(out,'desktop-braille-data.json');
  await page.getByRole('button',{name:'닫기',exact:true}).click();
  await app.evaluate(({dialog},target)=>{dialog.showSaveDialog=async()=>({canceled:false,filePath:target});},dataPath);
  await page.getByRole('button',{name:'파일',exact:true}).click();await page.getByRole('menuitem',{name:'점자 데이터 저장 (JSON)',exact:true}).click(); // E: 파일 메뉴 안
  await page.getByText('점자 데이터를 저장했습니다.',{exact:true}).first().waitFor();
  assert.deepEqual(JSON.parse(fs.readFileSync(dataPath,'utf8')).lines[0],['23','12','09','3B','1A','20','1D','2C']);
  assert.equal(errors.length,0,errors.join('\n'));
  const report={ok:true,executable:path.basename(executable),productionFileURL:true,preferences:prefs,bridgeAvailable:bridge.available,
   localTranslation:true,demoStep:true,localHolderGuide:true,localZipDownload:true,serialDialog:boxes,portsOpened:0,hardwareActivated:false,pageErrors:errors};
  fs.writeFileSync(path.join(out,process.argv[2]?'packaged-result.json':'desktop-result.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report));
 }finally{await app.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
