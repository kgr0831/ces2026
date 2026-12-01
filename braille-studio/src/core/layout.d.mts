export interface PlacedCell {mask:number;row:number;column:number;index:number}
export const PAPER:Readonly<{width:number;height:number;margin:number;dotRadius:number;dotPitch:number;cellPitch:number;rowPitch:number}>;
export const COLUMNS:number;
export const ROWS:number;
export function dotPosition(cell:PlacedCell,dot:number):{x:number;y:number};
export function layoutBraille(lines:number[][]):{cells:PlacedCell[];rowsUsed:number;columns:number;maxRows:number};
export function movementForCell(cells:PlacedCell[],index:number):string;
