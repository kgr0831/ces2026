import React,{useCallback,useEffect,useId,useLayoutEffect,useRef,useState} from 'react';
import {PROFILE_NOTICE} from '../core/translation.mjs';
import {COLUMNS,ROWS,PAPER,type PlacedCell} from '../core/layout.mjs';
import {useStudio,serial,CORNERS,hex,type Studio} from './useStudio';
import {Canvas} from './Canvas';
import {Icon,DotCell,DotDefs,Menu,Seg,Tabs,Tick,useChanged,Progress,CheckDraw,Sheet,StopButton,useMedia,type MenuItem} from './ui';
import {PX_PER_MM,SAMPLES,cellRect,clampZoom,fitRect,neighbor,zoomAt,sheetSvg,pngSize,drawSheet,type Rect,type View} from './view.mjs';
import type {IconName} from './icons';

type SideTab='cell'|'device';type PhoneTab='preview'|'text'|SideTab;type SheetName=null|'calibrate'|'command'|'holder'|'info';
type Fit='page'|'content'|null;
type InstallPrompt=Event&{prompt():Promise<unknown>};
const bits=(m:number)=>[1,2,3,4,5,6].filter(d=>m&(1<<(d-1)));
const canFullscreen=!!document.fullscreenEnabled&&!window.studioDesktop; // 데스크톱 앱은 권한을 모두 거절한다

/** The sentence at the top of the dock: what is happening now, in plain words. */
function situation(s:Studio,total:number):{title:string;tone?:'done'|'error'|'wait'|'connecting'}{
  if(s.mode==='usb'){
    if(!serial)return {title:'이 브라우저에서는 USB를 쓸 수 없어요',tone:'error'};
    if(s.manualBusy)return {title:'장치가 움직이고 있어요'};
    const live={printing:'프린터가 찍고 있어요',paused:'잠시 멈췄어요',line:'다음 줄로 종이를 옮겨 주세요',done:'다 찍었어요',stopped:'정지했어요',error:'프린터를 확인해 주세요'} as const;
    if(s.livePhase!=='ready')return {title:live[s.livePhase],tone:s.livePhase==='done'?'done':s.livePhase==='error'?'error':s.livePhase==='line'?'wait':undefined};
    if(!s.connected)return s.connecting?{title:'프린터 응답을 기다리고 있어요',tone:'connecting'}:{title:'프린터를 USB로 연결해 주세요'};
  }else if(s.demo.phase!=='ready'){
    const demo={running:'2D로 찍고 있어요',paused:'잠시 멈췄어요',stopped:'정지했어요',done:'다 찍었어요'} as const;
    return {title:demo[s.demo.phase],tone:s.demo.phase==='done'?'done':undefined};
  }
  if(s.inputError)return {title:'이 문장은 찍을 수 없어요',tone:'error'};
  if(!total)return {title:s.converting?'점자로 바꾸고 있어요':'찍을 문장을 입력해 주세요'};
  return {title:`점자 ${total}칸을 찍을 준비가 됐어요`};
}

export function App(){
  const s=useStudio();
  const phone=useMedia('(max-width: 639px)'),narrow=useMedia('(max-width: 1279px)');
  const [leftOpen,setLeftOpen]=useState(true);const [rightOpen,setRightOpen]=useState(()=>!matchMedia('(max-width: 1279px)').matches);
  const [side,setSide]=useState<SideTab>('cell');const [phoneTab,setPhoneTab]=useState<PhoneTab>('preview');
  const sideMoved=useChanged(side),phoneMoved=useChanged(phoneTab);
  const [sheet,setSheet]=useState<SheetName>(null);const [guideOpen,setGuideOpen]=useState(false);
  const [ghosts,setGhosts]=useState(true);const [back,setBack]=useState(false);const [turn,setTurn]=useState({origin:PAPER.width/2,instant:false});const turning=useRef(false);const [selected,setSelected]=useState<number|null>(null);
  const [view,setViewState]=useState<View>({z:.6,x:0,y:0});const [free,setFree]=useState<Rect>({x:0,y:0,w:0,h:0});
  const [glide,setGlide]=useState(false);const glideTimer=useRef(0);const fitting=useRef<Fit>('content');
  const [focusMode,setFocusMode]=useState(false);const saved=useRef({left:true,right:true});
  const [notice,setNotice]=useState('');const [install,setInstall]=useState<InstallPrompt|null>(null);
  const area=useRef<HTMLDivElement>(null),right=useRef<HTMLElement>(null);

  // 변환하는 동안에는 바로 전 결과를 흐리게 남겨 둔다 (글자를 칠 때마다 종이가 비었다 차는 깜박임을 막는다).
  const lastPlan=useRef(s.plan);if(s.plan.cells.length||!s.converting)lastPlan.current=s.plan;
  const stale=s.converting&&!s.plan.cells.length&&lastPlan.current.cells.length>0;
  const cells=stale?lastPlan.current.cells:s.plan.cells;

  // 캔버스에서 패널에 가리지 않는 영역. 맞춤 보기와 미니맵이 이것을 기준으로 한다.
  const measure=useCallback(()=>{
    const a=area.current;if(!a)return;const r=a.getBoundingClientRect();
    let w=r.width;if(narrow&&!phone&&rightOpen&&right.current)w=right.current.getBoundingClientRect().left-r.left;
    const next={x:0,y:0,w:Math.round(w),h:Math.round(r.height)};
    setFree(f=>f.w===next.w&&f.h===next.h&&f.y===next.y?f:next);
  },[narrow,phone,rightOpen]);
  useLayoutEffect(()=>{measure();},[measure,leftOpen,s.mode,phoneTab]);
  useEffect(()=>{const ro=new ResizeObserver(measure);if(area.current)ro.observe(area.current);return()=>ro.disconnect();},[measure]);
  // 내용에 맞춤: 찍을 줄이 화면을 채우게 확대하되, 넓은 화면에서는 종이 가장자리가 보이도록 반 장 폭보다 좁히지 않는다.
  // 휴대폰은 폭이 좁아 여백을 10 mm만 남기고 점자를 키운다 (종이 전체는 미니맵과 [종이 전체 보기]로 본다).
  const fitView=(mode:Exclude<Fit,null>,f=free):View=>{
    const pad=phone?16:40,m=phone?10:PAPER.margin;
    if(mode==='page')return fitRect(f,undefined,pad,1.6);
    const cols=cells.reduce((n,c)=>Math.max(n,c.column+1),0),rows=cells.reduce((n,c)=>Math.max(n,c.row+1),1);
    const w=Math.min(PAPER.width,Math.max(phone?0:PAPER.width/2,2*m+cols*PAPER.cellPitch)),h=2*PAPER.margin+rows*PAPER.rowPitch;
    const z=clampZoom(Math.min(3,(f.w-2*pad)/(w*PX_PER_MM),(f.h-2*pad)/(h*PX_PER_MM))),k=z*PX_PER_MM;
    return {z,x:f.x+(f.w-w*k)/2-(PAPER.margin-m)*k,y:f.y+(phone?8:16)};
  };
  const shape=cells.length?`${cells[cells.length-1].row}:${cells.reduce((n,c)=>Math.max(n,c.column),0)}`:'';
  useEffect(()=>{if(fitting.current&&free.w>0)setViewState(fitView(fitting.current,free));},[free,shape]); // eslint-disable-line react-hooks/exhaustive-deps
  const setView=useCallback((v:View)=>{fitting.current=null;setViewState(v);},[]);
  const glideTo=(v:View,fit:Fit=null)=>{fitting.current=fit;setGlide(true);clearTimeout(glideTimer.current);glideTimer.current=window.setTimeout(()=>setGlide(false),380);setViewState(v);};
  const fit=(mode:Exclude<Fit,null>)=>glideTo(fitView(mode),mode);
  const mid=()=>({x:free.x+free.w/2,y:free.y+free.h/2});
  const zoomBy=(f:number)=>{const c=mid();glideTo(zoomAt(view,f,c.x,c.y));};
  const zoom100=()=>zoomBy(1/view.z);
  const focusCell=selected??Math.min(s.currentIndex,cells.length-1);
  const zoomToCell=()=>{const c=cells[focusCell];if(!c)return;const r=cellRect(c);
    const x=back?PAPER.width-r.x-r.w:r.x;glideTo(fitRect(free,{x:x-8,y:r.y-8,w:r.w+16,h:r.h+16},40,5));};
  const reveal=(i:number)=>{
    const c=cells[i];if(!c)return;const r=cellRect(c),k=view.z*PX_PER_MM,x=back?PAPER.width-r.x-r.w:r.x,sx=view.x+x*k,sy=view.y+r.y*k;
    if(sx<free.x+8||sy<free.y+8||sx+r.w*k>free.x+free.w-8||sy+r.h*k>free.y+free.h-8)
      glideTo({...view,x:free.x+free.w/2-(x+r.w/2)*k,y:free.y+free.h/2-(r.y+r.h/2)*k});
  };
  function select(i:number|null){setSelected(i);if(i!=null)reveal(i);}
  useEffect(()=>{if(selected!=null&&selected>=cells.length)setSelected(null);},[cells.length,selected]);
  // 확대해 둔 채 찍으면, 찍는 칸이 화면 밖으로 나갈 때 종이를 그 칸으로 옮긴다.
  useEffect(()=>{if(s.running&&s.currentIndex<cells.length)reveal(s.currentIndex);},[s.currentIndex,s.running]); // eslint-disable-line react-hooks/exhaustive-deps

  function toggleFocus(){
    if(focusMode)return exitFocus();
    saved.current={left:leftOpen,right:rightOpen};setLeftOpen(false);setRightOpen(false);setFocusMode(true);fitting.current='content';
    if(canFullscreen&&!document.fullscreenElement)document.documentElement.requestFullscreen().catch(()=>{});
  }
  function exitFocus(){
    setFocusMode(false);setLeftOpen(saved.current.left);setRightOpen(saved.current.right);fitting.current='content';
    if(document.fullscreenElement)document.exitFullscreen().catch(()=>{});
  }
  const focusRef=useRef(focusMode);focusRef.current=focusMode;
  useEffect(()=>{const on=()=>{if(!document.fullscreenElement&&focusRef.current)exitFocus();};document.addEventListener('fullscreenchange',on);return()=>document.removeEventListener('fullscreenchange',on);});
  useEffect(()=>{const on=(e:Event)=>{e.preventDefault();setInstall(e as InstallPrompt);};addEventListener('beforeinstallprompt',on);return()=>removeEventListener('beforeinstallprompt',on);},[]);
  useEffect(()=>{if(s.fileStatus)setNotice(s.fileStatus);},[s.fileStatus]);
  useEffect(()=>{if(!notice)return;const t=setTimeout(()=>setNotice(''),3600);return()=>clearTimeout(t);},[notice]);

  // 관람객이 바뀔 때: 기존 핸들러(정지, 새 종이)만 부르고 예시 문장을 다시 넣는다. 장치를 움직이는 명령은 없다.
  async function home(){
    setSheet(null);setSelected(null);setBack(false);setTurn({origin:PAPER.width/2,instant:false});setPhoneTab('preview');
    if(focusMode)exitFocus();
    await s.stopAll();await s.resetPaper();s.loadSample(SAMPLES[0]);fit('content');
    setNotice('처음 화면으로 돌아왔어요.');
  }
  // 뒷면 보기: 화면 가운데를 축으로 종이를 뒤집어, 보고 있던 글자가 그 자리에서 거울처럼 바뀌는 것을 보여 준다.
  // 다 돈 뒤에는 축을 종이 가운데로 되돌리고 화면 위치를 그만큼 옮겨, 같은 그림을 유지한다.
  function flip(){
    if(turning.current)return;turning.current=true;
    const k=view.z*PX_PER_MM,d=Math.min(PAPER.width,Math.max(0,(free.x+free.w/2-view.x)/k));
    const ms=matchMedia('(prefers-reduced-motion: reduce)').matches?0:660;fitting.current=null;
    const settle=(fn:()=>void)=>requestAnimationFrame(()=>requestAnimationFrame(fn));
    if(!back){
      setTurn({origin:d,instant:false});setBack(true);
      setTimeout(()=>{
        setTurn({origin:PAPER.width/2,instant:true});setViewState(v=>({...v,x:v.x+v.z*PX_PER_MM*(2*d-PAPER.width)}));
        settle(()=>{setTurn(f=>({...f,instant:false}));turning.current=false;});
      },ms);
    }else{
      // 뒷면은 좌우가 뒤집힌 좌표라, 화면 가운데 축은 종이 안에서 (폭 − d) 자리다.
      const o=PAPER.width-d;
      setTurn({origin:o,instant:true});setViewState(v=>({...v,x:v.x+v.z*PX_PER_MM*(2*d-PAPER.width)}));
      settle(()=>{setTurn({origin:o,instant:false});setBack(false);setTimeout(()=>{turning.current=false;},ms);});
    }
  }

  // 단축키는 화면의 버튼과 같은 핸들러를 부른다. 정지는 입력칸이나 대화상자 안에서도 된다.
  const keys=useRef<(e:KeyboardEvent)=>void>(()=>{});
  keys.current=e=>{
    if((e.ctrlKey||e.metaKey)&&e.key==='.'){e.preventDefault();void s.stopAll();return;}
    const t=e.target as HTMLElement;
    if(e.ctrlKey||e.metaKey||e.altKey||t.closest('input,textarea,select,dialog,[role=menu],[role=tablist]'))return;
    const onCanvas=t===document.body||!!t.closest('.canvas');
    const k=e.key.length===1?e.key.toLowerCase():e.key;
    if(k==='+'||k==='=')zoomBy(1.25);
    else if(k==='-'||k==='_')zoomBy(0.8);
    else if(k==='0')fit('page');
    else if(k==='3')fit('content');
    else if(k==='1')zoom100();
    else if(k==='2')zoomToCell();
    else if(k==='b')flip();
    else if(k==='f'&&!e.shiftKey)toggleFocus();
    else if(k==='Escape'&&selected!=null)setSelected(null);
    else if(onCanvas&&k.startsWith('Arrow')){
      if(selected!=null||(cells.length&&!e.shiftKey&&t.closest('.canvas')))select(neighbor(cells,selected??-1,k));
      else{const d=e.shiftKey?240:48,dx=k==='ArrowLeft'?d:k==='ArrowRight'?-d:0,dy=k==='ArrowUp'?d:k==='ArrowDown'?-d:0;glideTo({...view,x:view.x+dx,y:view.y+dy});}
    }else return;
    e.preventDefault();
  };
  useEffect(()=>{const on=(e:KeyboardEvent)=>keys.current(e);addEventListener('keydown',on);return()=>removeEventListener('keydown',on);},[]);

  function save(name:string,blob:Blob,done:string){
    const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download=name;a.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);setNotice(done);
  }
  const exportSvg=()=>save('braille-sheet.svg',new Blob([sheetSvg(s.plan.cells)],{type:'image/svg+xml'}),'SVG 파일을 저장했어요.');
  function exportPng(kind:'2x'|'300dpi'){
    const {w,h,pxPerMm}=pngSize(kind);const c=document.createElement('canvas');c.width=w;c.height=h;
    const ctx=c.getContext('2d');if(!ctx)return setNotice('이 브라우저에서는 PNG를 만들 수 없어요.');
    drawSheet(ctx,s.plan.cells,pxPerMm);
    c.toBlob(b=>{if(b)save(kind==='2x'?'braille-sheet@2x.png':'braille-sheet-300dpi.png',b,`PNG ${w} × ${h}px를 저장했어요.`);},'image/png');
  }
  const exportJson=()=>void s.exportData().then(()=>{if(!window.studioDesktop?.saveArtifact)setNotice('점자 데이터를 저장했어요.');});
  const fileItems:MenuItem[]=[
    {label:'점자 데이터 저장 (JSON)',onSelect:exportJson,disabled:!s.canOutput},
    {label:'SVG로 내보내기',onSelect:exportSvg,disabled:!s.canOutput},
    {label:'PNG로 내보내기 · 2배',onSelect:()=>exportPng('2x'),disabled:!s.canOutput},
    {label:'PNG로 내보내기 · A4 300 dpi',onSelect:()=>exportPng('300dpi'),disabled:!s.canOutput},'-',
    {label:'A4 고정틀 파일',onSelect:()=>setSheet('holder')},
    {label:'지원 범위와 용지 정보',onSelect:()=>setSheet('info')},
    ...(install?['-' as const,{label:'앱으로 설치',onSelect:()=>{void install.prompt();setInstall(null);}}]:[]),
  ];
  const viewItems:MenuItem[]=[
    {label:'확대',shortcut:'+',onSelect:()=>zoomBy(1.25)},{label:'축소',shortcut:'−',onSelect:()=>zoomBy(0.8)},
    {label:'내용에 맞춤',shortcut:'3',onSelect:()=>fit('content')},{label:'종이 전체 보기',shortcut:'0',onSelect:()=>fit('page')},
    {label:'실제 크기 100%',shortcut:'1',onSelect:zoom100},
    {label:selected!=null?'고른 칸으로 확대':'지금 찍는 칸으로 확대',shortcut:'2',onSelect:zoomToCell,disabled:!cells.length},'-',
    {label:'찍을 점 미리 보기',checked:ghosts,onSelect:()=>setGhosts(g=>!g)},
    {label:'뒷면 보기',checked:back,shortcut:'B',onSelect:flip},
    ...(phone?[]:[{label:focusMode?'집중 모드 끝내기':'집중 모드',shortcut:'F',onSelect:toggleFocus}]),
  ];
  const openDevice=()=>{if(phone)setPhoneTab('device');else{setRightOpen(true);setSide('device');}};
  const zoomLabel=`${Math.round(view.z*100)}%`;
  const stop=()=>void s.stopAll();

  const inputPanel=<InputPanel s={s} cells={cells} stale={stale} selected={selected} onSelect={select} onInfo={()=>setSheet('info')}
    onClose={phone?undefined:()=>setLeftOpen(false)}/>;
  const cellPanel=<CellPanel s={s} selected={selected} onClear={()=>setSelected(null)} onZoom={zoomToCell}/>;
  const devicePanel=<DevicePanel s={s} open={setSheet}/>;
  const sideTabs=[{value:'cell' as const,label:'칸 정보'},{value:'device' as const,label:'장치'}];

  return <div className={`app${focusMode?' is-focus':''}`} data-mode={s.mode}>
    <DotDefs/>
    <a className="skip-link" href="#source-input" onClick={()=>{if(phone)setPhoneTab('text');else setLeftOpen(true);}}>입력으로 건너뛰기</a>
    <header className="toolbar">
      <div className="toolbar__start">
        <span className="brand"><svg viewBox="0 0 20 28" width="15" height="21" aria-hidden="true"><circle cx="5" cy="5" r="3.4"/><circle cx="15" cy="5" r="3.4"/><circle cx="5" cy="14" r="3.4"/><circle cx="15" cy="23" r="3.4" className="brand__live"/></svg>
          <span className="brand__name">Braille Studio</span></span>
        {!phone&&<Menu label="파일" items={fileItems}><span>파일</span><Icon name="chevron-down" size={16}/></Menu>}
      </div>
      <Seg label="출력 모드" className="seg--mode" value={s.mode} disabled={s.transitioning} onChange={m=>void s.switchMode(m)} options={[
        {value:'demo',name:'2D 데모',label:<><span className="long">2D 데모</span><span className="short" aria-hidden="true">데모</span></>},
        {value:'usb',name:'USB 프린터',label:<><span className="long">USB 프린터</span><span className="short" aria-hidden="true">USB</span></>}]}/>
      <div className="toolbar__end">
        {!phone&&s.mode==='usb'&&<button type="button" className="ghost device-chip" onClick={openDevice}>
          <i className={`led${s.connected?' led--on':s.connecting?' led--wait':''}`}/>{s.connected?'Uno 연결됨':s.connecting?'연결 중':'연결 안 됨'}</button>}
        {!phone&&<button type="button" className="ghost ghost--home" aria-label="처음 화면으로" onClick={()=>void home()}><Icon name="house" size={18}/><span className="ghost__label">처음 화면으로</span></button>}
        {phone&&<Menu label="메뉴" tip="메뉴" align="end" className="menu--icon" items={[{label:'처음 화면으로',onSelect:()=>void home()},'-',...fileItems,'-',...viewItems]}><Icon name="ellipsis"/></Menu>}
        <StopButton onStop={stop} short={phone}/>
      </div>
    </header>
    <main className="workspace" id="workspace">
      <div className={`layout${leftOpen&&!phone?' has-left':''}${rightOpen&&!phone?' has-right':''}`}>
        {!phone&&leftOpen&&<section className="panel panel--left" aria-labelledby="input-h">{inputPanel}</section>}
        <div className="stage">
          <div className="area" {...(phone?{id:'phone-panel',role:'tabpanel','aria-labelledby':`phone-tab-${phoneTab}`}:{})}>
            <div className="viewbar">
              {!phone&&!leftOpen&&<button type="button" className="icon-btn" aria-label="입력 패널 열기" data-tip="입력 패널 열기" onClick={()=>setLeftOpen(true)}><Icon name="panel-left-open"/></button>}
              <p className="face-label" aria-live="polite"><strong>{back?'찍는 면':'읽는 면'}</strong>
                <span>{back?'프린터가 위에서 눌러 찍는 면이라 좌우가 거울처럼 바뀌어요':'A4 · 210 × 297 mm'}</span></p>
              <div className="viewbar__tools">
                <button type="button" className="ghost" aria-pressed={back} onClick={flip} data-tip="단축키 B"><Icon name="flip-horizontal-2" size={18}/>뒷면 보기</button>
                {!phone&&<button type="button" className="icon-btn" aria-label="축소" data-tip="축소 · −" onClick={()=>zoomBy(0.8)}><Icon name="minus" size={18}/></button>}
                <Menu label={`보기 · ${zoomLabel}`} items={viewItems} align="end" className="menu--zoom"><span className="num">{zoomLabel}</span></Menu>
                {!phone&&<button type="button" className="icon-btn" aria-label="확대" data-tip="확대 · +" onClick={()=>zoomBy(1.25)}><Icon name="plus" size={18}/></button>}
                {!phone&&canFullscreen&&<button type="button" className="icon-btn" aria-pressed={focusMode} aria-label="집중 모드" data-tip="집중 모드 · F" onClick={toggleFocus}><Icon name={focusMode?'shrink':'expand'} size={18}/></button>}
                {!phone&&!rightOpen&&<button type="button" className="icon-btn" aria-label="칸 정보와 장치 패널 열기" data-tip="칸 정보 · 장치" onClick={()=>setRightOpen(true)}><Icon name="panel-right-open"/></button>}
              </div>
            </div>
            <div className="board" ref={area}>
              <Canvas cells={cells} printed={stale?[]:s.printed} index={stale?-1:s.currentIndex} active={s.currentDot} ghosts={ghosts} back={back} turn={turn} stale={stale} glide={glide}
                view={view} free={free} selected={selected} onView={setView} onSelect={select}/>
              <div className="toasts" aria-live="polite">{notice&&<p key={notice} className="toast" role="status"><Icon name="check" size={18}/>{notice}</p>}</div>
            </div>
            {phone&&phoneTab!=='preview'&&<section className="phone-panel" aria-label={{text:'문장',cell:'칸 정보',device:'장치'}[phoneTab]}>
              <div key={phoneTab} className={phoneMoved?'swap is-new':'swap'}>{phoneTab==='text'?inputPanel:phoneTab==='cell'?cellPanel:devicePanel}</div></section>}
          </div>
          <Dock s={s} total={cells.length} onRun={()=>{if(phone)setPhoneTab('preview');}}/>
          {phone&&<Tabs label="화면" idBase="phone" className="tabs--phone" value={phoneTab} onChange={setPhoneTab}
            options={[{value:'preview',label:'미리보기'},{value:'text',label:'문장'},{value:'cell',label:'칸 정보'},{value:'device',label:'장치'}]}/>}
        </div>
        {!phone&&rightOpen&&<aside className="panel panel--right" aria-label="칸 정보와 장치" ref={right}>
          <div className="panel__tabs">
            <Tabs label="오른쪽 패널" idBase="side" value={side} onChange={setSide} options={sideTabs}/>
            <button type="button" className="icon-btn" aria-label="패널 닫기" data-tip="패널 닫기" onClick={()=>setRightOpen(false)}><Icon name="panel-right-close"/></button>
          </div>
          <div className="panel__scroll" role="tabpanel" id="side-panel" aria-labelledby={`side-tab-${side}`}>
            <div key={side} className={sideMoved?'swap is-new':'swap'}>{side==='cell'?cellPanel:devicePanel}</div></div>
        </aside>}
      </div>
    </main>
    <Sheet open={sheet==='calibrate'} title="찍는 방향 맞추기" onClose={()=>setSheet(null)} onStop={stop}><Calibrate s={s}/></Sheet>
    <Sheet open={sheet==='command'} title="명령 직접 보내기" onClose={()=>setSheet(null)} onStop={stop}><Command s={s}/></Sheet>
    <Sheet open={sheet==='info'} title="지원 범위와 용지" onClose={()=>setSheet(null)} onStop={stop}><Info s={s}/></Sheet>
    <Sheet open={sheet==='holder'} title="A4 용지 고정틀" className="holder-modal" onClose={()=>setSheet(null)} onStop={stop}>
      <p className="lead">210 × 297 mm 종이를 가장자리에서 잡아 주는 틀이에요. 가운데는 타격 받침을 놓을 수 있게 비어 있어요.</p>
      {guideOpen?<iframe title="A4 고정틀 단계별 CAD 조립 설명" src="./holder/ASSEMBLY.html"/>:<img src="./holder/assembly_overview.png" width="1600" height="1000" alt="4분할 A4 프레임과 클램프의 CAD 조립도"/>}
      <dl className="facts"><div><dt>외형</dt><dd className="num">244 × 332 mm</dd></div><div><dt>가장 큰 부품</dt><dd className="num">약 122 × 166 mm</dd></div>
        <div><dt>출력 부품</dt><dd>12개</dd></div><div><dt>볼트</dt><dd>M3×20 8개</dd></div></dl>
      <p className="hint">먼저 맞춤 시험편을 출력해 프린터의 출력 범위와 여유를 확인해 주세요. 이 틀은 헤드 장착이나 자동 종이 이송을 대신하지 않아요.</p>
      <div className="sheet__actions">
        <a className="btn btn--primary" href="./holder/A4_holder_print_pack.zip" download onClick={e=>void s.saveHolder(e)}><Icon name="download"/>STL·CAD·조립 설명 다운로드</a>
        <button type="button" className="text-btn" onClick={()=>setGuideOpen(!guideOpen)}>{guideOpen?'고정틀 개요 보기':'단계별 조립도 보기'}</button>
      </div>
    </Sheet>
  </div>;
}

/** The bottom of the canvas: what is happening, how far it got, and the one thing to press next. */
function Dock({s,total,onRun}:{s:Studio;total:number;onRun:()=>void}){
  const {title,tone}=situation(s,total);const titleMoved=useChanged(title);
  const usbBlocked=!s.canOutput||!s.connected||s.running||s.transitioning||s.liveInvalid||s.liveIndex===s.total;
  const row=s.mode==='usb'&&s.livePhase==='line'?s.plan.cells[s.liveIndex]?.row+1:0;
  let primary:React.ReactNode,step:React.ReactNode=null;
  // 함수로 부른다 (컴포넌트로 쓰면 렌더마다 버튼이 새로 생겨 포커스를 잃는다).
  const P=({icon,label,onClick,disabled,filled}:{icon:IconName;label:string;onClick:()=>void;disabled?:boolean;filled?:boolean})=>
    <button type="button" className="btn btn--primary btn--hero" disabled={disabled} onClick={()=>{onRun();onClick();}}><Icon name={icon} filled={filled}/>{label}</button>;
  if(s.mode==='demo'){
    const ph=s.demo.phase;
    primary=ph==='running'?P({icon:'pause',filled:true,label:'일시정지',onClick:s.pauseDemo}):
      P({icon:'play',filled:true,disabled:!s.canOutput,label:ph==='done'?'처음부터 다시':ph==='paused'||ph==='stopped'?'데모 계속':'데모 실행',onClick:()=>s.runDemo()});
    step=<button type="button" className="text-btn" aria-label="한 칸씩 보기" disabled={!s.canOutput||s.running} onClick={()=>s.runDemo(true)}><Icon name="step-forward" size={18}/>한 칸씩</button>;
  }else{
    if(!serial)primary=P({icon:'play',label:'출력 시작',disabled:true,onClick:()=>{}});
    else if(!s.connected)primary=P({icon:'usb',label:s.connecting?'연결하는 중…':'장치 연결',disabled:s.connecting,onClick:()=>void s.connect()});
    else if(s.livePhase==='printing')primary=P({icon:'pause',filled:true,label:'이 칸까지 찍고 일시정지',onClick:s.pauseAfterCell});
    else if(s.livePhase==='done')primary=P({icon:'rotate-ccw',label:'새 종이로 초기화',disabled:s.transitioning,onClick:()=>void s.resetPaper()});
    else primary=P({icon:s.livePhase==='line'?'corner-down-left':'play',filled:s.livePhase!=='line',disabled:usbBlocked,
      label:s.livePhase==='line'?'다음 줄 출력':s.liveIndex===0?'출력 시작':'이어서 출력',onClick:()=>void s.printLive()});
    step=<button type="button" className="text-btn" aria-label="한 칸만 출력" disabled={usbBlocked} onClick={()=>void s.printLive(true)}><Icon name="step-forward" size={18}/>한 칸만</button>;
  }
  const sub=s.mode==='usb'&&s.deviceError?<p className="dock__note is-error" role="alert"><Icon name="triangle-alert" size={18}/>{s.deviceError}</p>:
    row?<p className="dock__note" data-testid="movement">{row}번째 줄이에요. 종이를 줄 시작 위치에 다시 놓고 [다음 줄 출력]을 눌러 주세요.</p>:
    s.mode==='usb'&&!serial?<p className="dock__note">Chrome이나 Edge로 열거나 데스크톱 앱을 써 주세요. 2D 데모는 여기서도 돼요.</p>:
    s.mode==='usb'&&s.livePhase==='stopped'?<p className="dock__note">새 종이로 초기화하면 다시 찍을 수 있어요.</p>:
    s.mode==='usb'&&!s.connected?<p className="dock__note">Uno를 USB로 꽂고 [장치 연결]을 눌러 주세요. 연결만으로는 아무것도 움직이지 않아요.</p>:null;
  return <div className="dock">
    <div className="dock__main">
      <div className="dock__head" aria-live="polite">
        {tone==='done'&&<CheckDraw/>}{tone==='error'&&<span className="dock__icon is-error"><Icon name="triangle-alert"/></span>}
        {tone==='connecting'&&<span className="pulse" aria-hidden="true"/>}
        <h1 key={title} className={titleMoved?'is-new':undefined}>{title}</h1>
      </div>
      {sub}
      <div className="dock__meter">
        <span className="dock__count num"><Tick value={s.currentIndex} testId="completed"/><span className="muted"> / {total}칸</span></span>
        <Progress value={s.currentIndex} max={total} label="출력 진행률"/>
      </div>
      {s.mode==='demo'&&<label className="speed" htmlFor="demo-speed"><span>점 간격</span>
        <input id="demo-speed" type="range" min="40" max="600" step="20" value={s.delay} style={{'--v':(s.delay-40)/560} as React.CSSProperties} onChange={e=>s.setDelay(Number(e.target.value))}/>
        <output className="num" htmlFor="demo-speed">{s.delay} ms</output></label>}
    </div>
    <div className="dock__actions">
      {primary}
      <div className="dock__quiet">
        {step}
        {!(s.mode==='usb'&&s.livePhase==='done')&&<button type="button" className="text-btn" aria-label="새 종이로 초기화" onClick={()=>void s.resetPaper()} disabled={s.running||s.transitioning}><Icon name="rotate-ccw" size={18}/>새 종이</button>}
      </div>
    </div>
  </div>;
}

function InputPanel({s,cells,stale,selected,onSelect,onInfo,onClose}:{s:Studio;cells:PlacedCell[];stale:boolean;selected:number|null;onSelect:(i:number|null)=>void;onInfo:()=>void;onClose?:()=>void}){
  const shown=cells.slice(0,60);
  const focusIndex=selected!=null&&selected<shown.length?selected:Math.max(0,Math.min(s.currentIndex,shown.length-1));
  function stripKey(e:React.KeyboardEvent){
    if(!e.key.startsWith('Arrow'))return;e.preventDefault();e.stopPropagation();
    const n=Math.min(shown.length-1,neighbor(cells,focusIndex,e.key));onSelect(n);
    (e.currentTarget.querySelector(`[data-strip="${n}"]`) as HTMLElement|null)?.focus();
  }
  const korean=s.inputMode==='korean';
  return <>
    <div className="panel__head"><h2 id="input-h">어떤 문장을 찍을까요?</h2>
      {onClose&&<button type="button" className="icon-btn" aria-label="입력 패널 닫기" data-tip="입력 패널 닫기" onClick={onClose}><Icon name="panel-left-close"/></button>}</div>
    <div className="panel__body">
      <Seg label="입력 방식" className="seg--fill" value={s.inputMode} disabled={s.editingLocked} onChange={m=>s.setInputMode(m)}
        options={[{value:'korean',label:'한글 입력'},{value:'direct',label:'점자 데이터'}]}/>
      <div className={`field${s.inputError?' is-invalid':''}`}>
        <label htmlFor="source-input">{korean?'한국어 문장':'6점 점자 또는 HEX'}</label>
        <textarea id="source-input" className={korean?undefined:'mono'} value={korean?s.source:s.direct} disabled={s.editingLocked} spellCheck={false} rows={2}
          aria-invalid={!!s.inputError} aria-describedby={s.inputError?'input-error':korean?undefined:'direct-hint'}
          onCompositionStart={s.onCompositionStart} onCompositionEnd={s.onCompositionEnd} onChange={e=>s.onSourceChange(e.target.value)}
          placeholder={korean?'여기에 문장을 써 주세요':'⠕⠪⠿ 또는 15 2A 3F 00'}/>
        {s.inputError&&<p id="input-error" className="field__error" role="alert"><Icon name="triangle-alert" size={16}/>{s.inputError}</p>}
        {s.editingLocked&&!s.transitioning&&<p className="hint">찍는 동안에는 문장을 바꿀 수 없어요. [새 종이]로 초기화하면 바꿀 수 있어요.</p>}
      </div>
      {korean?<>
        <div className="samples" role="group" aria-label="예시 문장">
          {SAMPLES.map(t=><button key={t} type="button" className="chip" aria-pressed={s.source===t} disabled={s.editingLocked} onClick={()=>s.loadSample(t)}>{t}</button>)}
        </div>
        <div className="field-row"><label htmlFor="grade">약자</label>
          <span className="select"><select id="grade" disabled={s.editingLocked} value={s.grade} onChange={e=>s.setGrade(e.target.value as typeof s.grade)}>
            <option value="contracted">약자 사용</option><option value="uncontracted">약자 안 씀</option></select><Icon name="chevron-down" size={16}/></span></div>
      </>:<p id="direct-hint" className="hint">00–3F 16진수 두 자리나 점자 문자를 써 주세요. 줄바꿈과 빈 칸(00)은 그대로 찍어요.</p>}
      <div className="result">
        <div className="result__head"><h3>점자</h3><span className="num" aria-live="polite">{s.converting?'바꾸는 중…':s.inputError?'입력 확인':`${s.total}칸 · ${s.plan.rowsUsed}줄`}</span></div>
        <div className={`strip${stale?' is-stale':''}`} data-testid="braille-strip" role="group" aria-label="변환된 점자 칸" onKeyDown={stripKey}>
          {shown.length?shown.map(c=><button type="button" key={c.index} data-strip={c.index} tabIndex={c.index===focusIndex?0:-1}
            className={`strip-cell${!stale&&c.index===s.currentIndex&&s.currentIndex<s.total?' is-current':''}`} aria-pressed={selected===c.index}
            aria-label={`${c.index+1}번째 칸 ${hex(c.mask)}`} onClick={()=>onSelect(selected===c.index?null:c.index)}>
            <DotCell mask={c.mask} label=""/><code>{hex(c.mask)}</code></button>):
            s.converting?Array.from({length:8},(_,i)=><span key={i} className="strip-cell skeleton" aria-hidden="true"/>):
            <p className="hint">{s.inputError?'고치면 여기에 점자가 나와요.':'문장을 쓰면 여기에 점자가 나와요.'}</p>}
          {s.converting&&!shown.length&&<span className="sr-only">점자 표를 불러오고 있어요</span>}
          {cells.length>60&&<span className="hint num">+{cells.length-60}칸</span>}
        </div>
      </div>
      <button type="button" className="text-btn text-btn--start" onClick={onInfo}><Icon name="info" size={18}/>지원 범위와 용지 정보</button>
    </div>
  </>;
}

function Kv({k,children}:{k:string;children:React.ReactNode}){return <div className="kv"><dt>{k}</dt><dd>{children}</dd></div>;}

function CellPanel({s,selected,onClear,onZoom}:{s:Studio;selected:number|null;onClear:()=>void;onZoom:()=>void}){
  const cell:PlacedCell|undefined=selected!=null?s.plan.cells[selected]:s.current;
  if(!cell)return <div className="empty"><h2>칸 정보</h2><p className="hint">문장을 쓰면 찍을 칸이 여기에 나와요.</p></div>;
  const r=cellRect(cell),done=cell.index<s.currentIndex,live=cell.index===s.currentIndex&&s.running;
  const dots=bits(cell.mask);
  return <div className="cellinfo">
    <div className="panel__head">
      <h2>{selected!=null?`${cell.index+1}번째 칸`:'지금 찍는 칸'}</h2>
      {selected!=null?<button type="button" className="icon-btn" aria-label="선택 해제" data-tip="선택 해제 · Esc" onClick={onClear}><Icon name="x"/></button>:
        <span className="num muted">{Math.min(s.currentIndex+1,s.total)} / {s.total}</span>}
    </div>
    <div className="paper-tile"><DotCell mask={cell.mask} active={cell.index===s.currentIndex?s.currentDot:null} large label={`${cell.index+1}번째 칸, 점 ${dots.join(', ')||'없음'}`}/></div>
    <p className="cellinfo__dots"><span>{dots.length?<>점 <span className="num">{dots.join(' · ')}</span></>:'빈 칸'}</span><span className="num muted">{hex(cell.mask)}</span></p>
    <dl className="kvs">
      <Kv k="상태">{live?'찍는 중':done?(s.mode==='usb'?'Uno가 찍었다고 답함':'찍힘'):'찍을 차례를 기다려요'}</Kv>
      <Kv k="줄 · 칸"><span className="num">{cell.row+1}줄 {cell.column+1}번째</span></Kv>
      <Kv k="종이 위치"><span className="num">x {r.x.toFixed(1)} · y {r.y.toFixed(1)} mm</span></Kv>
      <Kv k="유니코드"><span className="num">{String.fromCodePoint(0x2800+cell.mask)} U+{(0x2800+cell.mask).toString(16).toUpperCase()}</span></Kv>
    </dl>
    <ul className="legend" aria-label="점 색 안내">
      <li><i className="swatch swatch--ink"/>{s.mode==='usb'?'찍었다고 답한 점':'찍힌 점'}</li><li><i className="swatch swatch--planned"/>찍을 점</li><li><i className="swatch swatch--live"/>지금 찍는 점</li>
    </ul>
    {selected!=null&&<button type="button" className="btn btn--secondary" onClick={onZoom}><Icon name="scan"/>이 칸으로 확대</button>}
    {selected==null&&<p className="hint">종이나 점자 줄에서 칸을 누르면 그 칸을 자세히 볼 수 있어요.</p>}
  </div>;
}

function Row({title,desc,icon,onClick,disabled}:{title:string;desc:string;icon:IconName;onClick:()=>void;disabled?:boolean}){
  const id=useId();
  return <button type="button" className="row" aria-label={title} aria-describedby={id} onClick={onClick} disabled={disabled}>
    <Icon name={icon}/><span className="row__text"><span className="row__title">{title}</span><span id={id} className="row__desc">{desc}</span></span><Icon name="chevron-right" size={18}/></button>;
}

function DevicePanel({s,open}:{s:Studio;open:(n:SheetName)=>void}){
  const off=!s.connected||s.running;
  return <div className="device">
    <div className="panel__head"><h2>USB 프린터</h2></div>
    {!serial?<p className="notice"><Icon name="info" size={18}/>이 브라우저는 USB 연결을 지원하지 않아요. Chrome이나 Edge로 열거나 데스크톱 앱을 써 주세요.</p>:
    s.mode==='demo'?<>
      <p className="device__state"><i className="led"/>지금은 2D 데모예요. 하드웨어는 움직이지 않아요.</p>
      <button type="button" className="btn btn--secondary" disabled={s.transitioning} onClick={()=>void s.switchMode('usb')}><Icon name="usb"/>USB 프린터로 전환</button>
    </>:<>
      <p className="device__state"><i className={`led${s.connected?' led--on':s.connecting?' led--wait':''}`}/>{s.connected?'Uno가 연결됐어요':s.connecting?'Uno 응답을 기다리고 있어요':'아직 연결하지 않았어요'}</p>
      {s.connected&&<button type="button" className="btn btn--secondary" onClick={()=>void s.disconnect()}><Icon name="unplug"/>연결 해제</button>}
      <h3>종이 옮기기</h3>
      <div className="btn-pair"><button type="button" className="btn btn--secondary" disabled={off} onClick={()=>s.feed(-1)}><Icon name="arrow-up"/>뒤로 1칸</button>
        <button type="button" className="btn btn--secondary" disabled={off} onClick={()=>s.feed(1)}><Icon name="arrow-down"/>앞으로 1칸</button></div>
      <p className="hint">한 줄은 모터가 종이를 보내며 이어서 찍어요. 줄을 바꿀 때만 종이를 손으로 다시 놓아요.</p>
    </>}
    <div className="rows">
      {serial&&s.mode==='usb'&&<>
        <Row icon="crosshair" title="찍는 방향 맞추기" desc="처음 한 번만 하면 돼요" onClick={()=>open('calibrate')}/>
        <Row icon="terminal" title="명령 직접 보내기" desc={`통신 기록 ${s.logs.length}줄`} onClick={()=>open('command')}/>
      </>}
      <Row icon="package" title="A4 고정틀 파일" desc="STL·CAD·조립 설명" onClick={()=>open('holder')}/>
    </div>
  </div>;
}

function Calibrate({s}:{s:Studio}){
  const off=!s.connected||s.running;
  return <>
    {!s.connected&&<p className="notice"><Icon name="info" size={18}/>먼저 프린터를 연결해 주세요.</p>}
    <p className="lead">헤드가 위에서 아래로 찍어서 점은 종이 밑면에 생겨요. 처음 한 번 방향을 맞춰 두면 장치에 저장돼요.</p>
    <ol className="steps">
      <li><span className="steps__n num">1</span><div><p>시험 출력을 눌러요. 점 하나짜리 칸과 여섯 점 칸이 찍혀요.</p>
        <button type="button" className="btn btn--primary" disabled={off} onClick={s.flipTest}><Icon name="crosshair"/>시험 출력</button></div></li>
      <li><span className="steps__n num">2</span><div><p>종이를 뒤집어 볼록한 면을 보고, 점 하나짜리 칸이 왼쪽에 오게 돌려요. 그 점은 칸의 어디에 있나요?</p>
        <div className="corner-grid">{CORNERS.map(([name,corner])=><button type="button" key={name} className="btn btn--secondary" disabled={off} onClick={()=>s.saveCorner(corner)}>{name}</button>)}</div></div></li>
    </ol>
    {s.setupNote&&<p role="status" className="done-note"><Icon name="check" size={18}/>{s.setupNote}</p>}
  </>;
}

function Command({s}:{s:Studio}){
  const off=!s.connected||s.running;
  return <>
    {!s.connected&&<p className="notice"><Icon name="info" size={18}/>먼저 프린터를 연결해 주세요.</p>}
    <form className="command" onSubmit={e=>{e.preventDefault();s.sendManual();}}>
      <label htmlFor="device-command">명령</label>
      <div className="command__row"><input id="device-command" className="mono" value={s.manualLine} maxLength={30} autoComplete="off" spellCheck={false} onChange={e=>s.setManualLine(e.target.value)}/>
        <button className="btn btn--secondary" disabled={off||!s.manualLine.trim()}><Icon name="send"/>보내기</button></div>
      <p className="hint mono">DOT 1 20 · STEP A 64 · SHOW · SET PULSE 30 · SAVE</p>
    </form>
    <section className="device-log" aria-labelledby="log-h"><h3 id="log-h">통신 기록 <span className="num muted">{s.logs.length}줄</span></h3>
      <pre tabIndex={0}>{s.logs.join('\n')||'아직 주고받은 내용이 없어요.'}</pre></section>
  </>;
}

function Info({s}:{s:Studio}){
  return <>
    <h3>점자 표</h3>
    <p>{s.result?.profile||'Liblouis 3.39.0 · 한국어 표'}</p><p className="hint">{PROFILE_NOTICE}</p>
    {s.result?.warnings.filter(w=>w!==PROFILE_NOTICE).map((w,i)=><p key={i} className="hint">{w}</p>)}
    <p className="hint">한글 완성형, 기본 영문, 숫자, 검증한 기본 문장부호를 찍을 수 있어요. 괄호·따옴표·숫자 사이 문장부호처럼 아직 검증하지 않은 조합은 오류로 알려 드려요.</p>
    <h3>용지</h3>
    <dl className="kvs">
      <Kv k="크기"><span className="num">A4 · 210 × 297 mm</span></Kv>
      <Kv k="한 장에"><span className="num">{COLUMNS}칸 × {ROWS}줄</span></Kv>
      <Kv k="간격"><span className="num">점 {PAPER.dotPitch} · 칸 {PAPER.cellPitch} · 줄 {PAPER.rowPitch} mm</span></Kv>
      <Kv k="미리보기">읽는 면 (볼록한 쪽)</Kv>
    </dl>
  </>;
}
