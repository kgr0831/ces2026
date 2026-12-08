import React,{useEffect,useId,useRef,useState,useSyncExternalStore} from 'react';
import {ICONS,type IconName} from './icons';
import {hex} from './useStudio';

export function Icon({name,size=20,filled=false}:{name:IconName;size?:number;filled?:boolean}){
  return <svg className="icon" width={size} height={size} viewBox="0 0 24 24" fill={filled?'currentColor':'none'} stroke="currentColor"
    strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false" dangerouslySetInnerHTML={{__html:ICONS[name]}}/>;
}

/** Shading for raised, active and dented dots, shared by every SVG on the page. */
export function DotDefs(){
  return <svg width="0" height="0" className="defs" aria-hidden="true" focusable="false"><defs>
    <radialGradient id="dot-raised" cx="36%" cy="30%" r="72%"><stop offset="0" stopColor="#77796f"/><stop offset=".42" stopColor="#2e2f2b"/><stop offset="1" stopColor="#141513"/></radialGradient>
    <radialGradient id="dot-live" cx="36%" cy="30%" r="72%"><stop offset="0" stopColor="#b6c9b4"/><stop offset=".45" stopColor="#5d7a5c"/><stop offset="1" stopColor="#3c543b"/></radialGradient>
    <radialGradient id="dot-dent" cx="64%" cy="70%" r="78%"><stop offset="0" stopColor="#f4f3ed"/><stop offset=".5" stopColor="#cbc9bf"/><stop offset="1" stopColor="#7f7d75"/></radialGradient>
  </defs></svg>;
}

/** One six-dot cell. In the strip it sits on the dark panel; large, it is a piece of paper with raised dots and their numbers. */
export function DotCell({mask,active=null,large=false,label}:{mask:number;active?:number|null;large?:boolean;label?:string}){
  const r=large?6.2:5.4;
  return <svg className={`cell${large?' cell--large':''}`} viewBox={large?'-16 -2 78 70':'2 2 42 62'} {...(label===''?{'aria-hidden':true}:{role:'img','aria-label':label??`점자 ${hex(mask)}`})}>
    {[1,2,3,4,5,6].map(d=>{
      const cx=d>3?32:14,cy=14+(d-1)%3*18,on=!!(mask&(1<<(d-1))),live=active===d;
      return <g key={d}>
        {large&&on&&<circle cx={cx+.7} cy={cy+1.1} r={r} className="cell__shade"/>}
        {large&&live&&<circle key={`r${mask}-${d}`} cx={cx} cy={cy} r={r} className="dot-ripple"/>}
        <circle key={live?`l${d}`:`d${d}`} cx={cx} cy={cy} r={r} className={live?'dot-live':on?'dot-on':'dot-off'}/>
        {large&&<text x={d>3?55:-9} y={cy+4} textAnchor="middle">{d}</text>}
      </g>;
    })}
  </svg>;
}

export function useMedia(query:string){
  return useSyncExternalStore(cb=>{const m=matchMedia(query);m.addEventListener('change',cb);return()=>m.removeEventListener('change',cb);},()=>matchMedia(query).matches);
}
const reduced=()=>matchMedia('(prefers-reduced-motion: reduce)').matches;

/** A count that ticks: the new value slides in, so progress reads as movement. Only the current value is in the DOM. */
/** 값이 처음 화면 이후로 한 번이라도 바뀌었는지: 움직임은 상태가 바뀔 때만 쓰고, 처음 열 때는 쓰지 않는다. */
export function useChanged(value:unknown){const prev=useRef(value),changed=useRef(false);if(prev.current!==value){prev.current=value;changed.current=true;}return changed.current;}
export function Tick({value,testId}:{value:number;testId?:string}){
  const moved=useChanged(value);
  return <span className="tick"><span key={value} className={moved?'is-new':undefined} data-testid={testId}>{value}</span></span>;
}

export const Progress=({value,max,label}:{value:number;max:number;label:string})=>
  <div className="progress" role="progressbar" aria-label={label} aria-valuemin={0} aria-valuemax={max} aria-valuenow={value}>
    <span style={{transform:`scaleX(${max?Math.min(1,value/max):0})`}}/></div>;

/** Drawn once when a job completes. */
export const CheckDraw=()=><svg className="check-draw" viewBox="0 0 28 28" width="28" height="28" aria-hidden="true"><circle cx="14" cy="14" r="12"/><path d="m8.5 14.5 3.8 3.8 7.2-8"/></svg>;

type Opt<T>={value:T;label:React.ReactNode;name?:string};
/** Segmented control with a sliding thumb (the thumb shows which side you moved to). */
export function Seg<T extends string>({label,value,options,onChange,disabled,className=''}:{label:string;value:T;options:Opt<T>[];onChange:(v:T)=>void;disabled?:boolean;className?:string}){
  const i=Math.max(0,options.findIndex(o=>o.value===value));
  return <div className={`seg ${className}`} role="group" aria-label={label} style={{'--n':options.length,'--i':i} as React.CSSProperties}>
    <span className="seg__thumb" aria-hidden="true"/>
    {options.map(o=><button key={o.value} type="button" aria-pressed={o.value===value} aria-label={o.name} disabled={disabled} onClick={()=>onChange(o.value)}>{o.label}</button>)}
  </div>;
}
/** Tabs with a sliding indicator; arrow keys move between tabs. */
export function Tabs<T extends string>({label,value,options,onChange,idBase,className=''}:{label:string;value:T;options:Opt<T>[];onChange:(v:T)=>void;idBase:string;className?:string}){
  const i=Math.max(0,options.findIndex(o=>o.value===value));
  function key(e:React.KeyboardEvent){
    const step=e.key==='ArrowRight'?1:e.key==='ArrowLeft'?-1:0;if(!step)return;e.preventDefault();
    const n=options[(i+step+options.length)%options.length].value;onChange(n);document.getElementById(`${idBase}-tab-${n}`)?.focus();
  }
  return <div role="tablist" aria-label={label} className={`tabs ${className}`} style={{'--n':options.length,'--i':i} as React.CSSProperties} onKeyDown={key}>
    <span className="tabs__bar" aria-hidden="true"/>
    {options.map(o=><button key={o.value} id={`${idBase}-tab-${o.value}`} type="button" role="tab" aria-selected={o.value===value} aria-controls={`${idBase}-panel`}
      tabIndex={o.value===value?0:-1} onClick={()=>onChange(o.value)}>{o.label}</button>)}
  </div>;
}

export function StopButton({onStop,short=false}:{onStop:()=>void;short?:boolean}){
  return <button type="button" className="btn btn--stop" aria-label="정지 · 모두 OFF" data-tip="Ctrl + ." onClick={onStop}>
    <Icon name="square" size={16} filled/><span className="stop__text">{short?'정지':'정지 · 모두 OFF'}</span></button>;
}

/** A dialog for details and maintenance tools. On a phone it is a bottom sheet you can drag down to close.
 *  The page behind it is inert, so it carries its own STOP. */
export function Sheet({open,title,onClose,onStop,children,className=''}:{open:boolean;title:string;onClose:()=>void;onStop:()=>void;children:React.ReactNode;className?:string}){
  const ref=useRef<HTMLDialogElement>(null);const id=useId();const [closing,setClosing]=useState(false);
  const drag=useRef<{y:number;dy:number}|null>(null);
  useEffect(()=>{const d=ref.current!;if(open&&!d.open){d.style.transform='';d.style.transition='';d.showModal();}if(!open&&d.open)d.close();},[open]);
  const close=()=>{if(reduced()||closing)return onClose();setClosing(true);};
  const down=(e:React.PointerEvent)=>{if((e.target as HTMLElement).closest('button'))return;drag.current={y:e.clientY,dy:0};e.currentTarget.setPointerCapture(e.pointerId);};
  const move=(e:React.PointerEvent)=>{const g=drag.current;if(!g)return;g.dy=Math.max(0,e.clientY-g.y);ref.current!.style.transform=`translateY(${g.dy}px)`;};
  const up=()=>{const g=drag.current;drag.current=null;if(!g)return;const d=ref.current!;
    if(g.dy>90){d.style.transition='transform .2s ease-in';d.style.transform='translateY(100%)';setTimeout(onClose,190);}
    else{d.style.transition='transform .2s var(--ease)';d.style.transform='';}};
  return <dialog ref={ref} className={`sheet ${className}`} data-closing={closing||undefined} aria-labelledby={id}
    onCancel={e=>{e.preventDefault();close();}} onClose={()=>{if(open)onClose();}}
    onClick={e=>{if(e.target===e.currentTarget)close();}}
    onAnimationEnd={e=>{if(e.target===e.currentTarget&&closing){setClosing(false);onClose();}}}>
    {open&&<div className="sheet__body">
      <div className="sheet__head" onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up}>
        <span className="sheet__grab" aria-hidden="true"/>
        <h2 id={id}>{title}</h2>
        <StopButton onStop={onStop} short/>
        <button type="button" className="icon-btn" aria-label="닫기" onClick={close}><Icon name="x"/></button>
      </div>
      <div className="sheet__content">{children}</div>
    </div>}
  </dialog>;
}

export type MenuItem={label:string;onSelect:()=>void;shortcut?:string;disabled?:boolean;checked?:boolean}|'-';
/** A menu button: arrow keys move, Escape closes and returns focus, a click outside closes. */
export function Menu({label,items,children,className='',tip,align='start'}:{label:string;items:MenuItem[];children:React.ReactNode;className?:string;tip?:string;align?:'start'|'end'}){
  const [open,setOpen]=useState(false);const id=useId();
  const btn=useRef<HTMLButtonElement>(null);const list=useRef<HTMLDivElement>(null);
  const focusItem=(i:number)=>{const els=[...(list.current?.querySelectorAll<HTMLButtonElement>('[role^=menuitem]:not(:disabled)')||[])];if(els.length)els[(i+els.length)%els.length].focus();};
  useEffect(()=>{
    if(!open)return;
    focusItem(0);
    const away=(e:PointerEvent)=>{if(!btn.current?.contains(e.target as Node)&&!list.current?.contains(e.target as Node))setOpen(false);};
    addEventListener('pointerdown',away);return()=>removeEventListener('pointerdown',away);
  },[open]);
  function onKey(e:React.KeyboardEvent){
    const els=[...(list.current?.querySelectorAll<HTMLButtonElement>('[role^=menuitem]:not(:disabled)')||[])];const at=els.indexOf(document.activeElement as HTMLButtonElement);
    if(e.key==='ArrowDown'){e.preventDefault();focusItem(at+1);}
    else if(e.key==='ArrowUp'){e.preventDefault();focusItem(at-1);}
    else if(e.key==='Home'){e.preventDefault();focusItem(0);}
    else if(e.key==='End'){e.preventDefault();focusItem(-1);}
    else if(e.key==='Escape'){e.preventDefault();e.stopPropagation();setOpen(false);btn.current?.focus();}
    else if(e.key==='Tab')setOpen(false);
  }
  return <div className={`menu ${className}`}>
    <button ref={btn} type="button" className="ghost" aria-haspopup="menu" aria-expanded={open} aria-controls={id} aria-label={label} data-tip={tip}
      onClick={()=>setOpen(o=>!o)} onKeyDown={e=>{if(e.key==='ArrowDown'){e.preventDefault();setOpen(true);}}}>{children}</button>
    {open&&<div ref={list} id={id} role="menu" aria-label={label} className={`menu__list menu__list--${align}`} onKeyDown={onKey}>
      {items.map((it,i)=>it==='-'?<div key={i} role="separator" className="menu__sep"/>:
        <button key={i} type="button" role={it.checked===undefined?'menuitem':'menuitemcheckbox'} aria-checked={it.checked} disabled={it.disabled}
          onClick={()=>{setOpen(false);btn.current?.focus();it.onSelect();}}>
          <span className="menu__check" aria-hidden="true">{it.checked&&<Icon name="check" size={16}/>}</span>
          <span className="menu__label">{it.label}</span>{it.shortcut&&<kbd>{it.shortcut}</kbd>}
        </button>)}
    </div>}
  </div>;
}
