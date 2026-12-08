import React,{useEffect,useRef,useState} from 'react';
import {dotPosition,PAPER,type PlacedCell} from '../core/layout.mjs';
import {PX_PER_MM,cellAt,cellRect,toSheet,visibleRect,zoomAt,type Rect,type View} from './view.mjs';

type Props={cells:PlacedCell[];printed:number[];index:number;active:number|null;ghosts:boolean;back:boolean;turn:{origin:number;instant:boolean};stale:boolean;glide:boolean;
  view:View;free:Rect;selected:number|null;onView:(v:View)=>void;onSelect:(i:number|null)=>void};

/** The A4 sheet on the canvas: drag to pan, wheel or pinch to zoom, click a cell to select it.
 *  The sheet is drawn at 1 px per mm and scaled, so pan, zoom and the flip are transforms only. */
export function Canvas({cells,printed,index,active,ghosts,back,turn,stale,glide,view,free,selected,onView,onSelect}:Props){
  const box=useRef<HTMLDivElement>(null);
  const viewRef=useRef(view);viewRef.current=view;
  const [hover,setHover]=useState(-1);const [grab,setGrab]=useState(false);
  const [backMounted,setBackMounted]=useState(back);if(back&&!backMounted)setBackMounted(true);
  const pointers=useRef(new Map<number,{x:number;y:number}>());
  const drag=useRef<{x:number;y:number;view:View;moved:boolean;pinch?:{d:number;mx:number;my:number}}|null>(null);
  const k=view.z*PX_PER_MM;
  const local=(e:{clientX:number;clientY:number})=>{const r=box.current!.getBoundingClientRect();return {x:e.clientX-r.left,y:e.clientY-r.top};};
  // 뒷면은 좌우가 뒤집혀 보이므로, 누른 곳도 거울로 바꿔 셀을 찾는다.
  const hit=(p:{x:number;y:number})=>{const m=toSheet(viewRef.current,p.x,p.y);return cellAt(cells,back?PAPER.width-m.x:m.x,m.y);};

  useEffect(()=>{
    const el=box.current!;
    const wheel=(e:WheelEvent)=>{e.preventDefault();const p=local(e);
      onView(zoomAt(viewRef.current,Math.exp(-e.deltaY*(e.ctrlKey?0.01:0.0015)),p.x,p.y));};
    el.addEventListener('wheel',wheel,{passive:false});return()=>el.removeEventListener('wheel',wheel);
  },[onView]);

  function down(e:React.PointerEvent){
    if(e.button!==0&&e.button!==1)return;
    box.current!.setPointerCapture(e.pointerId);pointers.current.set(e.pointerId,local(e));
    const pts=[...pointers.current.values()];
    if(pts.length===2){const [a,b]=pts;drag.current={x:0,y:0,view:viewRef.current,moved:true,pinch:{d:Math.hypot(a.x-b.x,a.y-b.y),mx:(a.x+b.x)/2,my:(a.y+b.y)/2}};return;}
    drag.current={...local(e),view:viewRef.current,moved:false};
  }
  function move(e:React.PointerEvent){
    const p=local(e);
    if(!drag.current){if(e.pointerType==='mouse')setHover(hit(p));return;}
    pointers.current.set(e.pointerId,p);
    const d=drag.current;
    if(d.pinch){const pts=[...pointers.current.values()];if(pts.length<2)return;const [a,b]=pts;
      const mx=(a.x+b.x)/2,my=(a.y+b.y)/2,z=zoomAt(d.view,Math.hypot(a.x-b.x,a.y-b.y)/d.pinch.d,d.pinch.mx,d.pinch.my);
      onView({...z,x:z.x+mx-d.pinch.mx,y:z.y+my-d.pinch.my});return;}
    if(!d.moved&&Math.hypot(p.x-d.x,p.y-d.y)<4)return;
    d.moved=true;setGrab(true);onView({...d.view,x:d.view.x+p.x-d.x,y:d.view.y+p.y-d.y});
  }
  function up(e:React.PointerEvent){
    pointers.current.delete(e.pointerId);
    const d=drag.current;if(!d)return;
    if(pointers.current.size){if(d.pinch)drag.current={...local(e),view:viewRef.current,moved:true};return;}
    drag.current=null;setGrab(false);
    if(!d.moved&&e.button===0){const i=hit(local(e));onSelect(i<0?null:i);}
  }
  const vis=visibleRect(view,free);
  const face={cells,printed,index,active,ghosts,hover,selected};
  return <><p id="canvas-keys" className="sr-only">드래그해 옮기고 휠로 확대해요. 칸을 누르거나 화살표 키로 골라요. 더하기·빼기 확대·축소, 0 종이 전체, 1 실제 크기, 2 칸으로 확대, 3 내용에 맞춤, B 뒷면 보기.</p>
  <div ref={box} className={`canvas${grab?' is-grabbing':hover>=0?' is-cell':''}${glide?' is-glide':''}${stale?' is-stale':''}`}
    role="group" aria-roledescription="캔버스" aria-label="A4 캔버스" aria-describedby="canvas-keys" tabIndex={0}
    onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up} onPointerLeave={()=>setHover(-1)}>
    <div className="paper-wrap" style={{transform:`translate(${view.x}px,${view.y}px) scale(${k})`,'--k':k} as React.CSSProperties}>
      <div className={`flipper${back?' is-back':''}${turn.instant?' is-instant':''}`} style={{transformOrigin:`${turn.origin}px 50%`}}>
        <Face {...face} id="a4-paper"/>
        {backMounted&&<Face {...face} back/>}
      </div>
    </div>
    {!vis.whole&&<Minimap cells={cells} vis={vis} free={free} view={view} back={back} onView={onView}/>}
  </div></>;
}

type FaceProps={cells:PlacedCell[];printed:number[];index:number;active:number|null;ghosts:boolean;hover:number;selected:number|null;back?:boolean;id?:string};
function Face({cells,printed,index,active,ghosts,hover,selected,back=false,id}:FaceProps){
  const sel=selected!=null?cells[selected]:undefined;
  const body=<>
    <rect width="210" height="297" className="paper__sheet"/>
    <path d="M20 16v-3h-4 M190 16v-3h4 M20 281v3h-4 M190 281v3h4" className="paper__marks"/>
    {hover>=0&&hover!==selected&&cells[hover]&&<rect {...rectAttrs(cells[hover],.7)} className="paper__hover"/>}
    {cells.map(c=><g key={c.index}>
      {[1,2,3,4,5,6].filter(d=>(c.mask&(1<<(d-1)))||((printed[c.index]||0)&(1<<(d-1)))).map(d=>{
        const p=dotPosition(c,d),complete=!!((printed[c.index]||0)&(1<<(d-1))),live=c.index===index&&active===d;
        if(!complete&&!ghosts&&!live)return null;
        const cls=live?'paper-dot paper-dot--live':complete?(back?'paper-dot paper-dot--dent':'paper-dot paper-dot--ink'):'paper-dot paper-dot--planned';
        return <g key={d}>
          {complete&&!live&&!back&&<circle cx={p.x+.1} cy={p.y+.16} r={PAPER.dotRadius} className="paper-dot__shade"/>}
          {live&&<circle key={`r${c.index}`} cx={p.x} cy={p.y} r={PAPER.dotRadius} className="dot-ripple"/>}
          <circle key={live?`l${c.index}`:'d'} cx={p.x} cy={p.y} r={PAPER.dotRadius} className={cls}
            data-printed={!back&&complete?'true':undefined} data-active={!back&&live?'true':undefined}/>
        </g>;
      })}
    </g>)}
    {sel&&<rect {...rectAttrs(sel,1)} className="paper__selection"/>}
  </>;
  return <svg id={id} className={`face${back?' face--back':''}`} viewBox="0 0 210 297" width="210" height="297"
    role={back?undefined:'img'} aria-label={back?undefined:'A4 종이 점자 출력 미리보기, 읽는 면'} aria-hidden={back||undefined}>
    {back?<g transform="matrix(-1 0 0 1 210 0)">{body}</g>:body}
  </svg>;
}
function rectAttrs(c:PlacedCell,pad:number){const r=cellRect(c);return {x:r.x-pad,y:r.y-pad,width:r.w+2*pad,height:r.h+2*pad,rx:1};}

/** Where the screen is on the sheet. Press or drag on it to move there. */
function Minimap({cells,vis,free,view,back,onView}:{cells:PlacedCell[];vis:Rect;free:Rect;view:View;back:boolean;onView:(v:View)=>void}){
  // 좁은 화면에서는 미니맵이 점자를 가리지 않게 작게 둔다.
  const W=free.w<480?56:88,S=W/PAPER.width,H=Math.round(W*PAPER.height/PAPER.width),gap=free.w<480?16:28;
  const go=(e:React.PointerEvent<SVGSVGElement>)=>{
    const r=e.currentTarget.getBoundingClientRect(),mx=(e.clientX-r.left)/S,my=(e.clientY-r.top)/S,k=view.z*PX_PER_MM;
    onView({...view,x:free.x+free.w/2-mx*k,y:free.y+free.h/2-my*k});
  };
  return <div className="minimap" style={{left:`${free.x+free.w-W-gap}px`,top:`${free.y+free.h-H-gap}px`}}
    onPointerDown={e=>e.stopPropagation()} onPointerUp={e=>e.stopPropagation()} onPointerMove={e=>e.stopPropagation()}>
    <svg width={W} height={H} viewBox="0 0 210 297" role="img" aria-label="미니맵: 화면에 보이는 종이 영역"
      onPointerDown={e=>{e.currentTarget.setPointerCapture(e.pointerId);go(e);}} onPointerMove={e=>{if(e.buttons)go(e);}}>
      <rect width="210" height="297" className="minimap__sheet"/>
      <g transform={back?'matrix(-1 0 0 1 210 0)':undefined}>
        {cells.filter(c=>c.mask).map(c=>{const r=cellRect(c);return <rect key={c.index} x={r.x} y={r.y} width={r.w} height={r.h} className="minimap__cell"/>;})}
      </g>
      <rect x={vis.x} y={vis.y} width={vis.w} height={vis.h} className="minimap__view"/>
    </svg>
  </div>;
}
