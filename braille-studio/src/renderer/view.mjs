// Canvas math and sheet export. Plain JS so node --test can check it (tests/canvas-view.test.mjs).
import {PAPER,dotPosition} from '../core/layout.mjs';

// 부스에서 한 번에 넣어 볼 예시 문장. 모두 지원 범위 안에서 변환된다 (tests/canvas-view.test.mjs).
export const SAMPLES=['안녕하세요','CES 2026','점자 프린터','식후 30분에 드세요','따뜻한 아메리카노'];
export const PX_PER_MM=96/25.4; // 100% = the sheet at its real size on a 96 dpi screen
export const ZOOM_MIN=0.25,ZOOM_MAX=8;
const CELL_W=PAPER.dotPitch+2*PAPER.dotRadius,CELL_H=2*PAPER.dotPitch+2*PAPER.dotRadius;
export const clampZoom=z=>Math.min(ZOOM_MAX,Math.max(ZOOM_MIN,z));

/** The view that shows a w x h mm rect whole inside the free area, centred. */
export function fitRect(free,rect={x:0,y:0,w:PAPER.width,h:PAPER.height},pad=32,maxZoom=ZOOM_MAX){
  const k=Math.max(0.0001,Math.min((free.w-2*pad)/rect.w,(free.h-2*pad)/rect.h));
  const z=Math.min(maxZoom,clampZoom(k/PX_PER_MM)),s=z*PX_PER_MM;
  return {z,x:free.x+(free.w-rect.w*s)/2-rect.x*s,y:free.y+(free.h-rect.h*s)/2-rect.y*s};
}
/** Zoom by a factor while the screen point (cx, cy) stays over the same spot of the sheet. */
export function zoomAt(view,factor,cx,cy){
  const z=clampZoom(view.z*factor),r=z/view.z;
  return {z,x:cx-(cx-view.x)*r,y:cy-(cy-view.y)*r};
}
export const toSheet=(view,sx,sy)=>({x:(sx-view.x)/(view.z*PX_PER_MM),y:(sy-view.y)/(view.z*PX_PER_MM)});
export const cellRect=cell=>({x:PAPER.margin+cell.column*PAPER.cellPitch,y:PAPER.margin+cell.row*PAPER.rowPitch,w:CELL_W,h:CELL_H});

/** The cell under a sheet point (mm); the hit box is the cell's pitch, so the gaps between cells count too. */
export function cellAt(cells,x,y){
  const column=Math.floor((x-PAPER.margin+(PAPER.cellPitch-CELL_W)/2)/PAPER.cellPitch);
  const row=Math.floor((y-PAPER.margin+(PAPER.rowPitch-CELL_H)/2)/PAPER.rowPitch);
  if(column<0||row<0)return -1;
  const hit=cells.find(c=>c.row===row&&c.column===column);
  return hit?hit.index:-1;
}
/** Arrow-key navigation: left/right walk the reading order, up/down keep the column as near as the row allows. */
export function neighbor(cells,index,key){
  if(!cells.length)return -1;
  if(index<0||index>=cells.length)return 0;
  if(key==='ArrowLeft')return Math.max(0,index-1);
  if(key==='ArrowRight')return Math.min(cells.length-1,index+1);
  const from=cells[index],row=from.row+(key==='ArrowUp'?-1:1);
  const line=cells.filter(c=>c.row===row);
  if(!line.length)return index;
  return line.reduce((a,b)=>Math.abs(b.column-from.column)<Math.abs(a.column-from.column)?b:a).index;
}
/** The part of the sheet the screen shows, in mm, for the minimap. */
export function visibleRect(view,free){
  const a=toSheet(view,free.x,free.y),b=toSheet(view,free.x+free.w,free.y+free.h);
  const x=Math.max(0,a.x),y=Math.max(0,a.y),r=Math.min(PAPER.width,b.x),btm=Math.min(PAPER.height,b.y);
  return {x,y,w:Math.max(0,r-x),h:Math.max(0,btm-y),whole:a.x<=0&&a.y<=0&&b.x>=PAPER.width&&b.y>=PAPER.height};
}
function dotsOf(cells){
  const out=[];
  for(const c of cells)for(let d=1;d<=6;d++)if(c.mask&(1<<(d-1)))out.push(dotPosition(c,d));
  return out;
}
/** The whole sheet as the printer plans it (readable face), in millimetres. */
export function sheetSvg(cells){
  const dots=dotsOf(cells).map(p=>`<circle cx="${+p.x.toFixed(3)}" cy="${+p.y.toFixed(3)}" r="${PAPER.dotRadius}"/>`).join('');
  return `<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="${PAPER.width}mm" height="${PAPER.height}mm" viewBox="0 0 ${PAPER.width} ${PAPER.height}">`+
    `<title>A4 점자 시트 · 읽는 면 · ${cells.length}셀</title><rect width="${PAPER.width}" height="${PAPER.height}" fill="#ffffff"/><g fill="#1c1c1c">${dots}</g></svg>\n`;
}
/** PNG sizes: 2x the 100% view, and A4 at 300 dpi (2480 x 3508). */
export const pngSize=kind=>{const pxPerMm=kind==='300dpi'?300/25.4:2*PX_PER_MM;return {pxPerMm,w:Math.round(PAPER.width*pxPerMm),h:Math.round(PAPER.height*pxPerMm)};};
export function drawSheet(ctx,cells,pxPerMm){
  ctx.fillStyle='#ffffff';ctx.fillRect(0,0,Math.round(PAPER.width*pxPerMm),Math.round(PAPER.height*pxPerMm));
  ctx.fillStyle='#1c1c1c';
  for(const p of dotsOf(cells)){ctx.beginPath();ctx.arc(p.x*pxPerMm,p.y*pxPerMm,PAPER.dotRadius*pxPerMm,0,Math.PI*2);ctx.fill();}
}
