import test from 'node:test';
import assert from 'node:assert/strict';
import {layoutBraille,dotPosition,PAPER,COLUMNS,ROWS,movementForCell} from '../src/core/layout.mjs';
import {DemoPrinter} from '../src/core/demo.mjs';
test('A4 capacity and every dot stay inside the margin',()=>{
  assert.equal(COLUMNS,27);assert.equal(ROWS,26);
  const plan=layoutBraille([Array(COLUMNS*ROWS).fill(63)]);
  for(const cell of plan.cells)for(let d=1;d<=6;d++){
    const p=dotPosition(cell,d);assert.ok(p.x-PAPER.dotRadius>=20&&p.x+PAPER.dotRadius<=190);
    assert.ok(p.y-PAPER.dotRadius>=20&&p.y+PAPER.dotRadius<=277);
  }
  assert.throws(()=>layoutBraille([Array(COLUMNS*ROWS+1).fill(63)]),/A4/);
});
test('blank cells and blank lines preserve space; six-dot ordering is exact',()=>{
  const p=layoutBraille([[1,0],[],[32]]);
  assert.deepEqual(p.cells.map(c=>[c.mask,c.column,c.row]),[[1,0,0],[0,1,0],[32,0,2]]);
  const a=dotPosition(p.cells[0],1), b=dotPosition(p.cells[0],6);
  assert.ok(Math.abs(b.x-a.x-2.4)<1e-9);assert.ok(Math.abs(b.y-a.y-4.8)<1e-9);
  assert.match(movementForCell(p.cells,2),/20mm/);assert.throws(()=>layoutBraille([[64]]),/six-dot/);
  assert.match(movementForCell(layoutBraille([[],[],[1]]).cells,0),/40.75mm/);
});
function fixture(){let queue=[];let n=0;let state;const machine=new DemoPrinter(s=>{state=s;},{schedule:fn=>{const id=++n;queue.push([id,fn]);return id;},cancel:id=>{queue=queue.filter(x=>x[0]!==id);}});return {machine,state:()=>state,advance:()=>{queue.shift()?.[1]();},callbacks:()=>queue.map(x=>x[1])};}
test('pause and STOP make previously queued callbacks inert',()=>{
  const f=fixture();f.machine.load([3]);f.machine.start();const stale=f.callbacks()[0];
  f.machine.pause();stale();assert.deepEqual(f.state().printed,[0]);assert.equal(f.state().activeDot,null);
  f.machine.start();f.advance();assert.deepEqual(f.state().printed,[1]);const stale2=f.callbacks()[0];
  f.machine.stop();stale2();assert.deepEqual(f.state().printed,[1]);assert.equal(f.state().phase,'stopped');
  f.machine.load([32]);stale2();assert.deepEqual(f.state().printed,[0]);
});
test('single-cell stepping pauses after the cell, including an empty cell',()=>{
  const f=fixture();f.machine.load([0,32]);f.machine.start({oneCell:true});f.advance();
  assert.equal(f.state().index,1);assert.equal(f.state().phase,'paused');
  f.machine.start({oneCell:true});f.advance();f.advance();
  assert.deepEqual(f.state().printed,[0,32]);assert.equal(f.state().index,2);assert.equal(f.state().phase,'done');
});
