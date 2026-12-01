import React, {useEffect,useMemo,useRef,useState} from 'react';
import {createRoot} from 'react-dom/client';
import {translateKorean,parseDirectBraille,PROFILE_NOTICE,type TranslationResult} from '../core/translation.mjs';
import {layoutBraille,dotPosition,movementForCell,PAPER,COLUMNS,ROWS,type PlacedCell} from '../core/layout.mjs';
import {DemoPrinter,type DemoSnapshot} from '../core/demo.mjs';
import type {DeviceConnection,SerialPortInfo} from '../shared/bridge';
import './style.css';

const EMPTY:DemoSnapshot={phase:'ready',index:0,printed:[],activeDot:null,total:0};
const OFF:DeviceConnection={connected:false,ready:false,path:null,armed:false};
type LivePhase='ready'|'printing'|'waiting'|'done'|'stopped'|'error';
const hex=(mask:number)=>mask.toString(16).toUpperCase().padStart(2,'0');
function DotCell({mask,active=null,large=false}:{mask:number;active?:number|null;large?:boolean}){
  return <svg className={large?'cell large-cell':'cell'} viewBox="0 0 46 66" role="img" aria-label={`점자 마스크 ${hex(mask)}`}>
    {[1,2,3,4,5,6].map(d=><g key={d}>
      <circle cx={d>3?32:14} cy={14+(d-1)%3*18} r="5" className={active===d?'active-dot':mask&(1<<(d-1))?'ink-dot':'empty-dot'}/>
      {large&&<text x={d>3?43:3} y={17+(d-1)%3*18} textAnchor="middle">{d}</text>}
    </g>)}
  </svg>;
}
function PaperView({cells,printed,index,active,ghosts,zoom,live}:{cells:PlacedCell[];printed:number[];index:number;active:number|null;ghosts:boolean;zoom:number;live:boolean}){
  return <div className={`paper-scroll zoom-${zoom}`}>
    <svg id="a4-paper" className="paper" viewBox="0 0 210 297" role="img" aria-label="A4 종이를 위에서 본 점자 출력 미리보기">
      <rect width="210" height="297" fill="white"/>
      <path d="M20 16v-3h170v3 M16 20h-3v257h3" fill="none" stroke="#e5e5e5" strokeWidth=".25"/>
      {cells.map(c=><g key={c.index} data-cell={c.index}>
        {[1,2,3,4,5,6].filter(d=>(c.mask&(1<<(d-1)))||((printed[c.index]||0)&(1<<(d-1)))).map(d=>{
          const p=dotPosition(c,d);const complete=!!((printed[c.index]||0)&(1<<(d-1)));
          const isActive=c.index===index&&active===d;
          return <g key={d}>
            {isActive&&<circle cx={p.x} cy={p.y} r="2.2" className="dot-halo"/>}
            {(complete||ghosts||isActive)&&<circle cx={p.x} cy={p.y} r={PAPER.dotRadius}
              data-printed={complete?'true':undefined} data-active={isActive?'true':undefined}
              className={isActive?'active-dot':complete?'ink-dot':'planned-dot'}/>}
          </g>;
        })}
      </g>)}
      <text x="20" y="288" fill="#aaa" fontSize="2.3">A4 · 210 × 297 mm · {live?'출력 신호 기준':'2D 시뮬레이션'} · 읽는 면</text>
    </svg>
  </div>;
}
function App(){
  const [mode,setMode]=useState<'demo'|'usb'>('demo');
  const [inputMode,setInputMode]=useState<'korean'|'direct'>('korean');
  const [source,setSource]=useState('안녕하세요');const [direct,setDirect]=useState('15 2A 3F 00');
  const [grade,setGrade]=useState<'contracted'|'uncontracted'>('contracted');
  const [result,setResult]=useState<TranslationResult|null>(null);const [error,setError]=useState('');
  const [converting,setConverting]=useState(true);const [composing,setComposing]=useState(false);
  const [demo,setDemo]=useState<DemoSnapshot>(EMPTY);const demoRef=useRef<DemoPrinter|null>(null);
  const [delay,setDelay]=useState(220);const [ghosts,setGhosts]=useState(true);const [zoom,setZoom]=useState(1);
  const [connection,setConnection]=useState<DeviceConnection>(OFF);const [ports,setPorts]=useState<SerialPortInfo[]>([]);
  const [path,setPath]=useState('');const [connecting,setConnecting]=useState(false);const [pulse,setPulse]=useState(20);
  const [livePhase,setLivePhase]=useState<LivePhase>('ready');const [liveIndex,setLiveIndex]=useState(0);
  const [livePrinted,setLivePrinted]=useState<number[]>([]);const [liveDot,setLiveDot]=useState<number|null>(null);
  const [deviceError,setDeviceError]=useState('');const [logs,setLogs]=useState<string[]>([]);
  const [holderOpen,setHolderOpen]=useState(false);const [guideOpen,setGuideOpen]=useState(false);
  const [fileStatus,setFileStatus]=useState('');
  const [transitioning,setTransitioning]=useState(false);const transitionLock=useRef(false);
  const liveIndexRef=useRef(0);const liveGeneration=useRef(0);const liveBusy=useRef(false);const liveInvalid=useRef(false);
  const editingLocked=transitioning||demo.phase==='running'||demo.phase==='paused'||liveBusy.current||(mode==='usb'&&(liveIndex>0||liveInvalid.current));
  const plan=useMemo(()=>{
    if(!result)return {cells:[] as PlacedCell[],rowsUsed:0,error:''};
    try{return {...layoutBraille(result.lines),error:''};}catch(e){return {cells:[] as PlacedCell[],rowsUsed:0,error:(e as Error).message};}
  },[result]);
  const planRef=useRef(plan);planRef.current=plan;
  const inputError=error||plan.error;
  const currentIndex=mode==='demo'?demo.index:liveIndex;
  const currentDot=mode==='demo'?demo.activeDot:liveDot;
  const printed=mode==='demo'?demo.printed:livePrinted;
  const current=plan.cells[Math.min(currentIndex,Math.max(0,plan.cells.length-1))];
  const total=plan.cells.length;
  const canOutput=total>0&&!converting&&!composing&&!inputError;
  const running=mode==='demo'?demo.phase==='running':livePhase==='printing';

  useEffect(()=>{const machine=new DemoPrinter(setDemo);demoRef.current=machine;return()=>{machine.dispose();demoRef.current=null;};},[]);
  useEffect(()=>{demoRef.current?.setDelay(delay);},[delay]);
  useEffect(()=>{
    if(composing)return;
    let cancelled=false;setConverting(true);setError('');setResult(null);
    const timer=setTimeout(async()=>{
      try{const translated=inputMode==='korean'?await translateKorean(source,{grade}):parseDirectBraille(direct);
        if(!cancelled){setResult(translated);setConverting(false);}
      }catch(e){if(!cancelled){setError((e as Error).message);setConverting(false);}}
    },120);
    return()=>{cancelled=true;clearTimeout(timer);};
  },[source,direct,grade,inputMode,composing]);
  useEffect(()=>{
    demoRef.current?.load(plan.cells.map(c=>c.mask));
    // New input must never clear a hardware STOP/error lock or an outstanding cell.
    if(liveBusy.current||liveInvalid.current)return;
    liveGeneration.current++;
    liveIndexRef.current=0;setLiveIndex(0);setLivePrinted(plan.cells.map(()=>0));setLiveDot(null);setLivePhase('ready');
  },[plan]);
  useEffect(()=>{
    const bridge=window.brailleDevice;if(!bridge)return;
    return bridge.onEvent(event=>{
      if(event.type==='connection'){
        setConnection(event);
        if(!event.connected&&liveBusy.current){liveGeneration.current++;liveBusy.current=false;liveInvalid.current=true;setLiveDot(null);setLivePhase('error');setDeviceError('USB 연결이 끊겼습니다. 종이를 확인하고 새 종이로 초기화하세요.');}
      }else if(event.type==='ready'){setConnection(c=>({...c,ready:true}));
      }else if(event.type==='dot'&&liveBusy.current){
        setLiveDot(event.on?event.dot:null);
        if(!event.on)setLivePrinted(prev=>{const next=[...prev];next[liveIndexRef.current]=(next[liveIndexRef.current]||0)|(1<<(event.dot-1));return next;});
      }else if(event.type==='error'){
        setDeviceError(event.message);
        if(liveBusy.current){liveGeneration.current++;liveBusy.current=false;liveInvalid.current=true;setLiveDot(null);setLivePhase('error');}
      }else if(event.type==='stopped'){setLiveDot(null);
      }else if(event.type==='log')setLogs(prev=>[...prev.slice(-39),event.line]);
    });
  },[]);

  async function stopAll():Promise<boolean>{
    demoRef.current?.stop();liveGeneration.current++;liveBusy.current=false;liveInvalid.current=true;
    setLiveDot(null);setLivePhase('stopped');
    if(window.brailleDevice){try{setConnection(await window.brailleDevice.stop());}catch(e){setLivePhase('error');setDeviceError(`정지 확인 실패: ${(e as Error).message}`);return false;}}
    return true;
  }
  async function resetPaper(){
    if(transitionLock.current)return;transitionLock.current=true;setTransitioning(true);
    try{
      if(mode==='usb'&&!await stopAll())return;
      const latest=planRef.current;
      demoRef.current?.load(latest.cells.map(c=>c.mask));liveGeneration.current++;liveBusy.current=false;liveInvalid.current=false;
      liveIndexRef.current=0;setLiveIndex(0);setLivePrinted(latest.cells.map(()=>0));setLiveDot(null);setLivePhase('ready');setDeviceError('');
    }finally{transitionLock.current=false;setTransitioning(false);}
  }
  async function switchMode(next:'demo'|'usb'){
    if(next===mode||transitionLock.current)return;transitionLock.current=true;setTransitioning(true);
    try{
      if(!await stopAll())return;
      const latest=planRef.current;
      setMode(next);demoRef.current?.load(latest.cells.map(c=>c.mask));
      liveIndexRef.current=0;setLiveIndex(0);setLivePrinted(latest.cells.map(()=>0));setLivePhase('ready');liveInvalid.current=false;
    }finally{transitionLock.current=false;setTransitioning(false);}
  }
  async function refreshPorts(){
    setDeviceError('');if(!window.brailleDevice)return;
    try{const list=await window.brailleDevice.listPorts();setPorts(list);if(!list.some(p=>p.path===path))setPath(list[0]?.path||'');}
    catch(e){setDeviceError((e as Error).message);}
  }
  async function connect(){
    if(!window.brailleDevice||!path||connecting)return;
    setConnecting(true);setDeviceError('');
    try{setConnection(await window.brailleDevice.connect(path));}catch(e){setDeviceError((e as Error).message);}finally{setConnecting(false);}
  }
  async function disconnect(){
    await stopAll();if(window.brailleDevice){try{setConnection(await window.brailleDevice.disconnect());}catch(e){setDeviceError((e as Error).message);}}
  }
  async function printNextCell(){
    const bridge=window.brailleDevice;
    if(!bridge||!connection.ready||!canOutput||liveBusy.current||liveInvalid.current||transitionLock.current||liveIndexRef.current>=total)return;
    const index=liveIndexRef.current;const cell=plan.cells[index];const generation=++liveGeneration.current;
    liveBusy.current=true;setLivePhase('printing');setDeviceError('');
    try{
      const done=await bridge.printCell({mask:cell.mask,pulseMs:pulse});
      if(generation!==liveGeneration.current)return;
      if(done.mask!==cell.mask)throw new Error('완료 응답의 셀 데이터가 다릅니다. 출력을 중단했습니다.');
      setLivePrinted(prev=>{const next=[...prev];next[index]=done.mask;return next;});
      liveIndexRef.current=index+1;setLiveIndex(index+1);setLiveDot(null);setLivePhase(index+1===total?'done':'waiting');
    }catch(e){if(generation===liveGeneration.current){liveInvalid.current=true;setLivePhase('error');setLiveDot(null);setDeviceError((e as Error).message);}}
    finally{if(generation===liveGeneration.current)liveBusy.current=false;}
  }
  function runDemo(oneCell=false){if(!canOutput||transitionLock.current)return;if(demo.phase==='done')demoRef.current?.load(plan.cells.map(c=>c.mask));demoRef.current?.start({oneCell});}
  async function exportData(){
    if(!result)return;
    const data={format:'braille-studio-six-dot-v1',face:'readable',bitOrder:'bit0=dot1 ... bit5=dot6',profile:result.profile,
      lines:result.lines.map(line=>line.map(hex)),unicode:result.unicode,paperMm:{...PAPER},warnings:result.warnings};
    const text=JSON.stringify(data,null,2);
    if(window.brailleDevice?.saveArtifact){try{if(await window.brailleDevice.saveArtifact({kind:'braille-data',text}))setFileStatus('점자 데이터를 저장했습니다.');}catch(e){setFileStatus(`저장 실패: ${(e as Error).message}`);}return;}
    const url=URL.createObjectURL(new Blob([text],{type:'application/json'}));
    const a=document.createElement('a');a.href=url;a.download='braille-data.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  async function saveHolder(event:React.MouseEvent<HTMLAnchorElement>){
    if(!window.brailleDevice?.saveArtifact)return;
    event.preventDefault();
    try{if(await window.brailleDevice.saveArtifact({kind:'holder-pack'}))setFileStatus('고정틀 파일을 저장했습니다.');}
    catch(e){setFileStatus(`저장 실패: ${(e as Error).message}`);}
  }
  const status=mode==='demo'?({ready:'출력 준비',running:'데모 재생 중',paused:'일시정지',stopped:'데모 정지',done:'데모 완료'}[demo.phase]):
    ({ready:connection.ready?'첫 셀 출력 준비':'USB 연결 대기',printing:'장치 출력 중',waiting:'종이 이동 대기',done:'출력 신호 완료',stopped:'출력 정지',error:'장치 확인 필요'}[livePhase]);
  return <div className="app-shell">
    <header className="app-header">
      <div className="brand"><span className="brand-mark" aria-hidden="true"><DotCell mask={63}/></span><strong>Braille Studio</strong><span className="version">CES2026</span></div>
      <div className="mode-tabs" aria-label="출력 모드">
        <button className={mode==='demo'?'selected':''} disabled={transitioning} onClick={()=>void switchMode('demo')}>2D 데모</button>
        <button className={mode==='usb'?'selected':''} disabled={transitioning} onClick={()=>void switchMode('usb')}>USB 실물 출력</button>
      </div>
      <span className={`connection-badge ${connection.ready?'online':''}`}><i/>{mode==='demo'?'데모 · 하드웨어 구동 없음':connection.ready?`${connection.path} · 준비됨`:'장치 연결 없음'}</span>
    </header>
    <main className="workspace">
      <section className="panel input-panel" aria-label="점자 입력">
        <div className="section-heading"><span className="step-tag">01</span><h1>입력할 문장</h1></div>
        <div className="segmented">
          <button className={inputMode==='korean'?'selected':''} disabled={editingLocked} onClick={()=>setInputMode('korean')}>한글 입력</button>
          <button className={inputMode==='direct'?'selected':''} disabled={editingLocked} onClick={()=>setInputMode('direct')}>점자 데이터</button>
        </div>
        <label htmlFor="source-input">{inputMode==='korean'?'한국어':'6점 점자 또는 HEX 데이터'}</label>
        <textarea id="source-input" value={inputMode==='korean'?source:direct} disabled={editingLocked} spellCheck={false}
          onCompositionStart={()=>{setComposing(true);setConverting(true);setResult(null);}} onCompositionEnd={()=>setComposing(false)}
          onChange={e=>{setConverting(true);setResult(null);inputMode==='korean'?setSource(e.target.value):setDirect(e.target.value);}}
          placeholder={inputMode==='korean'?'안녕하세요':'⠕⠪⠿ 또는 15 2A 3F 00'}/>
        {inputMode==='korean'?<div className="inline-setting"><label htmlFor="grade">한글 점자</label><select id="grade" disabled={editingLocked} value={grade} onChange={e=>setGrade(e.target.value as typeof grade)}><option value="contracted">약자 사용</option><option value="uncontracted">약자 미사용</option></select></div>:
          <p className="help">00~3F의 두 자리 16진수 또는 점자 문자를 입력하세요. 줄바꿈과 빈 셀(00)을 유지합니다.</p>}
        <div className="result-heading"><span>변환된 점자</span><span aria-live="polite">{converting?'변환 중…':inputError?'입력 확인':`${total}셀 · ${plan.rowsUsed}줄`}</span></div>
        <div className="braille-strip" data-testid="braille-strip">
          {canOutput?plan.cells.slice(0,80).map(c=><div className={`strip-cell ${c.index===currentIndex?'current':''}`} key={c.index} title={`${c.index+1}셀 · ${hex(c.mask)}`}><DotCell mask={c.mask}/><code>{hex(c.mask)}</code></div>):<span className="muted">{converting?'점자 표를 불러오고 있습니다.':'여기에 변환 결과가 표시됩니다.'}</span>}
          {total>80&&<span className="muted">+{total-80}셀</span>}
        </div>
        {inputError&&<p className="error-message" role="alert">{inputError}</p>}
        {mode==='demo'?<div className="action-stack">
          <button className="primary" disabled={!canOutput} onClick={()=>demo.phase==='running'?demoRef.current?.pause():runDemo()}>
            {demo.phase==='running'?'일시정지':demo.phase==='done'?'처음부터 다시':demo.phase==='paused'||demo.phase==='stopped'?'데모 계속':'데모 실행'}<span aria-hidden="true">{demo.phase==='running'?'Ⅱ':'▶'}</span>
          </button>
          <button disabled={!canOutput||running} onClick={()=>runDemo(true)}>한 셀씩 보기</button>
          <label className="slider-label" htmlFor="demo-speed">점 표시 간격 <span>{delay}ms</span></label>
          <input id="demo-speed" type="range" min="40" max="600" step="20" value={delay} onChange={e=>setDelay(Number(e.target.value))}/>
        </div>:<div className="usb-panel">
          <h2>USB 연결</h2>
          {!window.brailleDevice?<p className="notice">브라우저에서는 2D 데모를 볼 수 있습니다. USB 출력은 함께 제공한 Windows·macOS 데스크톱 앱에서 사용하세요.</p>:<>
            <label htmlFor="usb-port">Arduino Uno 포트</label>
            <div className="port-row"><select id="usb-port" value={path} disabled={connection.connected||connecting} onChange={e=>setPath(e.target.value)}><option value="">포트 선택</option>{ports.map(p=><option key={p.path} value={p.path}>{p.path}{p.manufacturer?` · ${p.manufacturer}`:''}</option>)}</select><button title="포트 새로고침" aria-label="포트 새로고침" disabled={connecting||connection.connected} onClick={()=>void refreshPorts()}>↻</button></div>
            <button className="wide" disabled={connecting||(!connection.connected&&!path)} onClick={()=>void (connection.connected?disconnect():connect())}>{connecting?'Uno 응답 확인 중…':connection.connected?'연결 해제':'장치 연결'}</button>
            <p className="help">연결만으로는 솔레노이드가 작동하지 않습니다.</p>
            <div className="inline-setting"><label htmlFor="pulse">타격 펄스</label><select id="pulse" disabled={running||transitioning} value={pulse} onChange={e=>setPulse(Number(e.target.value))}>{[20,30,40,60,80].map(n=><option value={n} key={n}>{n}ms</option>)}</select></div>
            <p className="movement" data-testid="movement">{movementForCell(plan.cells,liveIndex)}</p>
            <button className="primary wide" disabled={!canOutput||!connection.ready||running||transitioning||liveInvalid.current||liveIndex===total} onClick={()=>void printNextCell()}>{running?'Uno 출력 응답 대기…':liveIndex===0?'첫 셀 출력':'종이 이동 완료 · 다음 셀'}</button>
          </>}
          {deviceError&&<p className="error-message" role="alert">{deviceError}</p>}
          <p className="help">실물은 한 셀씩 출력합니다. 안내 좌표는 종이 위의 타격 목표입니다. 헤드가 고정되어 있으면 종이는 목표와 반대 방향으로 옮겨 맞춥니다.</p>
        </div>}
        <details className="translation-scope"><summary>지원 범위와 점자 표</summary><p>{result?.profile||'Liblouis 3.39.0 · 한국어 표'}</p><p>{PROFILE_NOTICE}</p>{result?.warnings.map((w,i)=><p key={i}>{w}</p>)}<p>한글 완성형·기본 영문·숫자·검증한 기본 문장부호를 지원합니다. 괄호·따옴표·숫자 중간 문장부호 등 미검증 조합은 오류로 알려 줍니다.</p></details>
      </section>
      <section className="panel preview-panel" aria-label="2D 종이 미리보기">
        <div className="preview-heading"><div><span className="eyebrow">02 / PAPER PREVIEW</span><h2>A4 미리보기</h2></div><span className="paper-size">210 × 297 mm · 탑뷰</span></div>
        <div className="paper-toolbar"><label><input type="checkbox" checked={ghosts} onChange={e=>setGhosts(e.target.checked)}/> 예정 점 보기</label><div className="zoom-buttons"><button className={zoom===1?'selected':''} onClick={()=>setZoom(1)}>전체</button><button className={zoom===2?'selected':''} onClick={()=>setZoom(2)}>200%</button></div></div>
        <PaperView cells={plan.cells} printed={printed} index={currentIndex} active={currentDot} ghosts={ghosts} zoom={zoom} live={mode==='usb'}/>
        <div className="paper-legend"><span><i className="legend-ink"/>{mode==='usb'?'출력 신호 확인':'찍힌 점'}</span><span><i className="legend-planned"/>예정된 점</span><span><i className="legend-active"/>현재 출력</span></div>
        <p className="help paper-caption">읽는 면 기준 · 점 간격 2.4mm · 셀 간격 6.2mm · 줄 간격 10mm</p>
      </section>
      <aside className="panel status-panel" aria-label="출력 상태">
        <span className="eyebrow">03 / OUTPUT</span><h2 aria-live="polite">{status}</h2>
        <div className="cell-counter"><strong data-testid="completed">{currentIndex}</strong><span>/ {total} 셀</span></div>
        <progress max={total||1} value={currentIndex} aria-label="셀 진행률"/>
        <div className="current-cell-header"><span>현재 셀</span><code>{current?hex(current.mask):'—'}</code></div>
        <div className="current-cell"><DotCell mask={current?.mask||0} active={currentDot} large/></div>
        <p className="signal-text" aria-live="polite">{currentDot?`점 ${currentDot} ${mode==='usb'?`· D${currentDot+1} ON`:'표시 중'}`:mode==='usb'?'D2~D7 · 점 1~6 개별 제어':'선택된 점을 순서대로 표시합니다.'}</p>
        <button className="stop-button wide" onClick={()=>void stopAll()}>■ 정지 · 모두 OFF</button>
        <button className="wide" onClick={()=>void resetPaper()} disabled={running||transitioning}>새 종이로 초기화</button>
        <div className="status-divider"/>
        <button className="wide" onClick={()=>setHolderOpen(true)}>A4 고정틀 파일 <span>↗</span></button>
        <button className="text-button wide" disabled={!canOutput} onClick={()=>void exportData()}>점자 데이터 저장 ↓</button>
        {fileStatus&&<p className="help" role="status">{fileStatus}</p>}
        <p className="help">{mode==='demo'?'이 화면은 구동 순서를 보여주는 2D 데모입니다.':livePhase==='waiting'?'Uno의 DONE 응답을 받았습니다. 종이를 이동한 후 다음 셀을 출력하세요.':'점은 Uno의 출력 응답을 표시합니다. 종이의 실제 성형 상태는 직접 확인하세요.'}</p>
        {mode==='usb'&&<details className="device-log"><summary>통신 기록 ({logs.length})</summary><pre>{logs.join('\n')||'아직 통신 기록이 없습니다.'}</pre></details>}
      </aside>
    </main>
    <footer className="app-footer"><strong>CES2026</strong><span>{mode==='demo'?'한글 입력 → 점자 변환 → A4 2D 출력':'한글 입력 → 점자 마스크 → USB → Uno → 출력 응답'}</span><span>{COLUMNS}셀 × {ROWS}줄 / A4 1장</span></footer>
    {holderOpen&&<div className="modal-backdrop" onClick={()=>setHolderOpen(false)}><section className="holder-modal" role="dialog" aria-modal="true" aria-label="A4 고정틀 다운로드" onClick={e=>e.stopPropagation()}>
      <div className="section-heading"><h2>A4 용지 고정틀</h2><button aria-label="닫기" onClick={()=>setHolderOpen(false)}>×</button></div>
      {guideOpen?<iframe title="A4 고정틀 단계별 CAD 조립 설명" src="./holder/ASSEMBLY.html" style={{width:'100%',height:'60vh',border:'1px solid #ddd'}}/>:<img src="./holder/assembly_overview.png" alt="4분할 A4 프레임과 클램프의 CAD 조립도"/>}
      <p>210 × 297mm A4 용지를 가장자리에서 잡는 개방형 고정틀입니다. 중앙은 타격 받침을 놓을 수 있게 열려 있습니다.</p>
      <p className="help">외형 244 × 332mm · 최대 인쇄 부품 약 122 × 166mm · 출력 부품 12개 · 보유 M3×20 볼트 8개 사용. 먼저 맞춤 시험편을 출력하세요.</p>
      <div className="download-links"><a className="button primary" href="./holder/A4_holder_print_pack.zip" download onClick={e=>void saveHolder(e)}>STL·CAD·조립 설명 다운로드</a><button onClick={()=>setGuideOpen(!guideOpen)}>{guideOpen?'고정틀 개요 보기':'단계별 조립도 보기'}</button></div>
      {fileStatus&&<p className="help" role="status">{fileStatus}</p>}
      <p className="help">실제 프린터의 출력 범위와 맞춤 여유는 시험편으로 확인해야 합니다. 이 고정틀은 헤드 장착이나 자동 종이 이송을 대신하지 않습니다.</p>
    </section></div>}
  </div>;
}
createRoot(document.getElementById('root')!).render(<App/>);
