// 장치·변환 제어 로직. 이전 main.tsx의 App에서 그대로 옮겼다 (동작과 보내는 명령은 바뀌지 않는다).
// 화면은 이 훅이 돌려주는 상태와 핸들러만 쓴다. 새 기능은 장치에 직접 명령을 보내지 않는다.
import React, {useEffect,useMemo,useRef,useState} from 'react';
import {translateKorean,parseDirectBraille,type TranslationResult} from '../core/translation.mjs';
import {layoutBraille,PAPER,type PlacedCell} from '../core/layout.mjs';
import {DemoPrinter,type DemoSnapshot} from '../core/demo.mjs';
import {BraillePrinter,FLIP_TEST,saveFlip,type Corner,type SerialPortLike} from '../core/printer.mjs';
import type {} from '../shared/bridge';

const EMPTY:DemoSnapshot={phase:'ready',index:0,printed:[],activeDot:null,total:0};
export type LivePhase='ready'|'printing'|'paused'|'line'|'done'|'stopped'|'error';
// 정품 Uno와 호환 보드가 쓰는 USB 칩 제조사 번호. 블루투스 포트를 목록에서 빼 준다.
const USB_CHIPS=[0x2341,0x2a03,0x1a86,0x0403,0x10c4].map(usbVendorId=>({usbVendorId}));
export const serial=(navigator as unknown as {serial?:{requestPort(options:object):Promise<SerialPortLike>}}).serial;
export const CORNERS:[string,Corner][]=[['왼쪽 위',{right:false,bottom:false}],['오른쪽 위',{right:true,bottom:false}],['왼쪽 아래',{right:false,bottom:true}],['오른쪽 아래',{right:true,bottom:true}]];
export const hex=(mask:number)=>mask.toString(16).toUpperCase().padStart(2,'0');

export function useStudio(){
  const [mode,setMode]=useState<'demo'|'usb'>('demo');
  const [inputMode,setInputMode]=useState<'korean'|'direct'>('korean');
  const [source,setSource]=useState('안녕하세요');const [direct,setDirect]=useState('15 2A 3F 00');
  const [grade,setGrade]=useState<'contracted'|'uncontracted'>('contracted');
  const [result,setResult]=useState<TranslationResult|null>(null);const [error,setError]=useState('');
  const [converting,setConverting]=useState(true);const [composing,setComposing]=useState(false);
  const [demo,setDemo]=useState<DemoSnapshot>(EMPTY);const demoRef=useRef<DemoPrinter|null>(null);
  const [delay,setDelay]=useState(220);
  const printerRef=useRef<BraillePrinter|null>(null);const [connected,setConnected]=useState(false);const [connecting,setConnecting]=useState(false);
  const [manualBusy,setManualBusy]=useState(false);const [manualLine,setManualLine]=useState('SHOW');const [setupNote,setSetupNote]=useState('');
  const pauseRef=useRef(false);
  const [livePhase,setLivePhase]=useState<LivePhase>('ready');const [liveIndex,setLiveIndex]=useState(0);
  const [livePrinted,setLivePrinted]=useState<number[]>([]);
  const [deviceError,setDeviceError]=useState('');const [logs,setLogs]=useState<string[]>([]);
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
  const currentDot=mode==='demo'?demo.activeDot:null;
  const printed=mode==='demo'?demo.printed:livePrinted;
  const current=plan.cells[Math.min(currentIndex,Math.max(0,plan.cells.length-1))];
  const total=plan.cells.length;
  const canOutput=total>0&&!converting&&!composing&&!inputError;
  const running=mode==='demo'?demo.phase==='running':livePhase==='printing'||manualBusy;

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
    liveIndexRef.current=0;setLiveIndex(0);setLivePrinted(plan.cells.map(()=>0));setLivePhase('ready');
  },[plan]);
  useEffect(()=>()=>{void printerRef.current?.close();},[]);

  async function stopAll():Promise<boolean>{
    demoRef.current?.stop();liveGeneration.current++;liveBusy.current=false;liveInvalid.current=true;
    setManualBusy(false);setLivePhase('stopped');
    try{await printerRef.current?.stop();}catch(e){setConnected(false);printerRef.current=null;setLivePhase('error');setDeviceError(`정지 확인 실패: ${(e as Error).message}`);return false;}
    return true;
  }
  async function resetPaper(){
    if(transitionLock.current)return;transitionLock.current=true;setTransitioning(true);
    try{
      if(mode==='usb'&&!await stopAll())return;
      const latest=planRef.current;
      demoRef.current?.load(latest.cells.map(c=>c.mask));liveGeneration.current++;liveBusy.current=false;liveInvalid.current=false;
      liveIndexRef.current=0;setLiveIndex(0);setLivePrinted(latest.cells.map(()=>0));setLivePhase('ready');setDeviceError('');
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
  async function connect(){
    if(!serial||connecting)return;
    setConnecting(true);setDeviceError('');
    try{
      const port=await serial.requestPort({filters:USB_CHIPS});
      const printer=new BraillePrinter(port,{
        onLine:line=>setLogs(prev=>[...prev.slice(-59),line]),
        onLost:()=>{if(printerRef.current!==printer)return;printerRef.current=null;setConnected(false);
          if(!liveBusy.current)setDeviceError('USB 연결이 끊겼습니다. 선을 확인하고 다시 연결하세요.');},
      });
      await printer.connect();printerRef.current=printer;setConnected(true);
    }catch(e){if((e as Error).name!=='NotFoundError')setDeviceError((e as Error).message);}finally{setConnecting(false);} // NotFoundError: 포트 창을 닫음
  }
  async function disconnect(){
    await stopAll();const printer=printerRef.current;printerRef.current=null;await printer?.close();setConnected(false);
  }
  // 한 줄(점자 27칸까지)을 이어서 찍는다. 줄이 바뀌면 종이를 손으로 다시 놓아야 하므로 멈춘다.
  async function printLive(oneCell=false){
    const printer=printerRef.current;
    if(!printer||!canOutput||liveBusy.current||liveInvalid.current||transitionLock.current||liveIndexRef.current>=total)return;
    const cells=plan.cells;const generation=++liveGeneration.current;
    liveBusy.current=true;pauseRef.current=oneCell;setLivePhase('printing');setDeviceError('');
    try{
      for(;;){
        const index=liveIndexRef.current;const cell=cells[index];
        if(index===0||cell.row!==cells[index-1].row){await printer.command('HOME');if(generation!==liveGeneration.current)return;}
        await printer.command(cell.mask?`CELL ${hex(cell.mask)}`:'SPACE');
        if(generation!==liveGeneration.current)return;
        setLivePrinted(prev=>{const next=[...prev];next[index]=cell.mask;return next;});
        liveIndexRef.current=index+1;setLiveIndex(index+1);
        const next=cells[index+1];
        if(!next){setLivePhase('done');return;}
        if(next.row!==cell.row){setLivePhase('line');return;}
        if(pauseRef.current){setLivePhase('paused');return;}
      }
    }catch(e){if(generation===liveGeneration.current){liveInvalid.current=true;setLivePhase('error');setDeviceError((e as Error).message);}}
    finally{if(generation===liveGeneration.current)liveBusy.current=false;}
  }
  // 종이 이송·방향 맞추기·직접 명령처럼 문장 출력이 아닌 동작
  async function manual(action:(printer:BraillePrinter)=>Promise<unknown>){
    const printer=printerRef.current;
    if(!printer||liveBusy.current||transitionLock.current)return;
    const generation=++liveGeneration.current;liveBusy.current=true;setManualBusy(true);setDeviceError('');
    try{await action(printer);}
    catch(e){if(generation===liveGeneration.current)setDeviceError((e as Error).message);}
    finally{if(generation===liveGeneration.current){liveBusy.current=false;setManualBusy(false);}}
  }
  function runDemo(oneCell=false){if(!canOutput||transitionLock.current)return;if(demo.phase==='done')demoRef.current?.load(plan.cells.map(c=>c.mask));demoRef.current?.start({oneCell});}
  async function exportData(){
    if(!result)return;
    const data={format:'braille-studio-six-dot-v1',face:'readable',bitOrder:'bit0=dot1 ... bit5=dot6',profile:result.profile,
      lines:result.lines.map(line=>line.map(hex)),unicode:result.unicode,paperMm:{...PAPER},warnings:result.warnings};
    const text=JSON.stringify(data,null,2);
    if(window.studioDesktop?.saveArtifact){try{if(await window.studioDesktop.saveArtifact({kind:'braille-data',text}))setFileStatus('점자 데이터를 저장했습니다.');}catch(e){setFileStatus(`저장 실패: ${(e as Error).message}`);}return;}
    const url=URL.createObjectURL(new Blob([text],{type:'application/json'}));
    const a=document.createElement('a');a.href=url;a.download='braille-data.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  async function saveHolder(event:React.MouseEvent<HTMLAnchorElement>){
    if(!window.studioDesktop?.saveArtifact)return;
    event.preventDefault();
    try{if(await window.studioDesktop.saveArtifact({kind:'holder-pack'}))setFileStatus('고정틀 파일을 저장했습니다.');}
    catch(e){setFileStatus(`저장 실패: ${(e as Error).message}`);}
  }
  // 이전 화면에서 버튼에 바로 달려 있던 동작들. 본문은 그대로다.
  const pauseDemo=()=>demoRef.current?.pause();
  const pauseAfterCell=()=>{pauseRef.current=true;};
  const feed=(step:-1|1)=>void manual(p=>p.command(step<0?'FEED -1':'FEED 1'));
  const flipTest=()=>void manual(async p=>{setSetupNote('');for(const line of FLIP_TEST)await p.command(line);setSetupNote('찍었습니다. 종이를 꺼내 뒤집어 보세요.');});
  const saveCorner=(corner:Corner)=>void manual(async p=>{await saveFlip(p,corner);setSetupNote('맞췄습니다. 장치에 저장되어 전원을 꺼도 남습니다.');});
  const sendManual=()=>void manual(p=>p.command(manualLine.trim(),600000));
  const onCompositionStart=()=>{setComposing(true);setConverting(true);setResult(null);};
  const onCompositionEnd=()=>setComposing(false);
  const onSourceChange=(value:string)=>{setConverting(true);setResult(null);inputMode==='korean'?setSource(value):setDirect(value);};
  // 예시 문장과 [처음 화면으로]: 한글 입력에 문장을 넣는다 (장치에는 아무것도 보내지 않는다).
  const loadSample=(value:string)=>{setConverting(true);setResult(null);setInputMode('korean');setGrade('contracted');setSource(value);};
  const status=mode==='demo'?({ready:'출력 준비',running:'데모 재생 중',paused:'일시정지',stopped:'데모 정지',done:'데모 완료'}[demo.phase]):
    manualBusy?'장치 동작 중':({ready:connected?'출력 준비':'USB 연결 대기',printing:'출력 중',paused:'일시정지',line:'다음 줄 종이 대기',done:'출력 완료',stopped:'출력 정지',error:'장치 확인 필요'}[livePhase]);
  return {mode,inputMode,setInputMode,source,direct,grade,setGrade,result,converting,demo,delay,setDelay,connected,connecting,
    manualBusy,manualLine,setManualLine,setupNote,livePhase,liveIndex,deviceError,logs,fileStatus,transitioning,
    liveInvalid:liveInvalid.current,editingLocked,plan,inputError,currentIndex,currentDot,printed,current,total,canOutput,running,status,
    stopAll,resetPaper,switchMode,connect,disconnect,printLive,runDemo,exportData,saveHolder,
    pauseDemo,pauseAfterCell,feed,flipTest,saveCorner,sendManual,onCompositionStart,onCompositionEnd,onSourceChange,loadSample};
}
export type Studio=ReturnType<typeof useStudio>;
