export const PAPER = Object.freeze({ width:210, height:297, margin:20, dotRadius:.75, dotPitch:2.4, cellPitch:6.2, rowPitch:10 });
const cellWidth = PAPER.dotPitch + 2*PAPER.dotRadius;
const cellHeight = 2*PAPER.dotPitch + 2*PAPER.dotRadius;
export const COLUMNS = Math.floor((PAPER.width-2*PAPER.margin-cellWidth)/PAPER.cellPitch)+1;
export const ROWS = Math.floor((PAPER.height-2*PAPER.margin-cellHeight)/PAPER.rowPitch)+1;

// Coordinates are millimetres on the readable, raised-dot face, from its top left.
export function dotPosition(cell,dot) {
  if (!Number.isInteger(dot)||dot<1||dot>6) throw new RangeError('dot must be 1..6');
  return {x:PAPER.margin+PAPER.dotRadius+cell.column*PAPER.cellPitch+(dot>3?PAPER.dotPitch:0),
    y:PAPER.margin+PAPER.dotRadius+cell.row*PAPER.rowPitch+(dot-1)%3*PAPER.dotPitch};
}
export function layoutBraille(lines) {
  const cells=[];let row=0;
  if(!Array.isArray(lines))throw new TypeError('lines must be arrays of six-dot masks');
  for(let li=0;li<lines.length;li++){
    if(!Array.isArray(lines[li]))throw new TypeError('line must be an array');
    let column=0;
    if(row>=ROWS)throw new RangeError(`A4 한 장에는 ${ROWS}줄까지 배치할 수 있습니다. 내용을 줄여 주세요.`);
    for(const mask of lines[li]){
      if(!Number.isInteger(mask)||mask<0||mask>63)throw new RangeError('six-dot masks must be 00..3F');
      if(column===COLUMNS){column=0;row++;}
      if(row>=ROWS)throw new RangeError(`A4 한 장의 범위를 넘었습니다. 최대 ${COLUMNS}셀 × ${ROWS}줄입니다.`);
      cells.push({mask,row,column,index:cells.length});column++;
    }
    if(li<lines.length-1)row++;
  }
  return {cells,rowsUsed:cells.length?Math.max(row+1,cells.at(-1).row+1):0,columns:COLUMNS,maxRows:ROWS};
}
export function movementForCell(cells,index){
  const next=cells[index];if(!next)return '모든 셀의 출력 신호가 완료되었습니다.';
  const p=dotPosition(next,1);const target=`점1 목표 중심: 용지 왼쪽 ${p.x.toFixed(2)}mm / 위쪽 ${p.y.toFixed(2)}mm.`;
  if(index===0)return `첫 셀 · ${target} 이 지점을 펀치에 맞추세요.`;
  const prev=cells[index-1];
  if(next.row!==prev.row)return `다음 목표는 읽는 면에서 아래 ${(next.row-prev.row)*PAPER.rowPitch}mm의 새 줄입니다. ${target}`;
  return `다음 타격 목표는 읽는 면에서 오른쪽 ${PAPER.cellPitch}mm입니다. ${target}`;
}
