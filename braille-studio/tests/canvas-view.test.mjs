// The E canvas screen: view math, sheet export, sample sentences and the bundled font subset.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {layoutBraille,dotPosition,PAPER} from '../src/core/layout.mjs';
import {translateKorean} from '../src/core/translation.mjs';
import {PX_PER_MM,SAMPLES,fitRect,zoomAt,toSheet,cellAt,cellRect,neighbor,visibleRect,sheetSvg,pngSize} from '../src/renderer/view.mjs';

const free={x:0,y:56,w:800,h:600};
test('fit shows the whole sheet centred, and zoom keeps the point under the pointer still',()=>{
  const v=fitRect(free,undefined,40);const k=v.z*PX_PER_MM;
  assert.ok(Math.abs(297*k-(600-80))<0.01);assert.ok(Math.abs(v.x+210*k/2-400)<0.01);
  assert.ok(visibleRect(v,free).whole);
  const before=toSheet(v,300,200),z=zoomAt(v,2,300,200),after=toSheet(z,300,200);
  assert.ok(Math.abs(before.x-after.x)<1e-9&&Math.abs(before.y-after.y)<1e-9);
  assert.equal(zoomAt(v,1e6,0,0).z,8);assert.ok(!visibleRect(zoomAt(v,4,400,300),free).whole);
});
test('a click finds the cell under it, also in the gap between cells, and arrows walk the cells',()=>{
  const {cells}=layoutBraille([[1,2,3],[4,5]]);
  for(const c of cells){const r=cellRect(c);assert.equal(cellAt(cells,r.x+r.w/2,r.y+r.h/2),c.index);}
  const r=cellRect(cells[0]);assert.equal(cellAt(cells,r.x+r.w+0.5,r.y+1),0);
  assert.equal(cellAt(cells,5,5),-1);assert.equal(cellAt(cells,150,200),-1);
  assert.equal(neighbor(cells,0,'ArrowRight'),1);assert.equal(neighbor(cells,0,'ArrowLeft'),0);
  assert.equal(neighbor(cells,2,'ArrowDown'),4);assert.equal(neighbor(cells,4,'ArrowUp'),1);assert.equal(neighbor(cells,-1,'ArrowRight'),0);
});
test('SVG export has one circle per raised dot at the planned place; PNG sizes are 2x and A4 at 300 dpi',()=>{
  const {cells}=layoutBraille([[0x3f,0x01,0x00]]);const svg=sheetSvg(cells);
  assert.equal((svg.match(/<circle /g)||[]).length,7);
  const p=dotPosition(cells[1],1);assert.ok(svg.includes(`cx="${+p.x.toFixed(3)}" cy="${+p.y.toFixed(3)}"`));
  assert.match(svg,/width="210mm" height="297mm"/);
  assert.deepEqual(pngSize('300dpi'),{pxPerMm:300/25.4,w:2480,h:3508});
  assert.equal(pngSize('2x').w,Math.round(PAPER.width*2*PX_PER_MM));
});
test('every booth sample sentence converts and fits on one line',async()=>{
  for(const text of SAMPLES){const r=await translateKorean(text);const plan=layoutBraille(r.lines);assert.ok(plan.cells.length>0&&plan.rowsUsed===1,text);}
});
test('the bundled UI font subset covers every Hangul syllable the screen itself shows',()=>{
  const css=fs.readFileSync(new URL('../src/renderer/fonts.css',import.meta.url),'utf8');
  const face=css.split('@font-face').find(f=>f.includes('WantedSans-UI.woff2'));
  const ranges=[...face.match(/unicode-range:([^}]*)/)[1].matchAll(/U\+([0-9A-F]+)(?:-([0-9A-F]+))?/g)].map(m=>[parseInt(m[1],16),parseInt(m[2]||m[1],16)]);
  const covered=c=>ranges.some(([a,b])=>c>=a&&c<=b);
  const dir=new URL('../src/renderer/',import.meta.url);
  for(const f of fs.readdirSync(dir).filter(f=>/\.(tsx?|mjs)$/.test(f))){
    for(const ch of fs.readFileSync(new URL(f,dir),'utf8').match(/[가-힣]/g)||[])assert.ok(covered(ch.codePointAt(0)),`${f}: ${ch} is not in WantedSans-UI.woff2; run scripts/subset-fonts.py`);
  }
});
