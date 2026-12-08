import type {PlacedCell} from '../core/layout.mjs';
export interface View {z:number;x:number;y:number}
export interface Rect {x:number;y:number;w:number;h:number}
export const SAMPLES:string[];
export const PX_PER_MM:number;
export const ZOOM_MIN:number;
export const ZOOM_MAX:number;
export function clampZoom(z:number):number;
export function fitRect(free:Rect,rect?:Rect,pad?:number,maxZoom?:number):View;
export function zoomAt(view:View,factor:number,cx:number,cy:number):View;
export function toSheet(view:View,sx:number,sy:number):{x:number;y:number};
export function cellRect(cell:PlacedCell):Rect;
export function cellAt(cells:PlacedCell[],x:number,y:number):number;
export function neighbor(cells:PlacedCell[],index:number,key:string):number;
export function visibleRect(view:View,free:Rect):Rect&{whole:boolean};
export function sheetSvg(cells:PlacedCell[]):string;
export function pngSize(kind:'2x'|'300dpi'):{pxPerMm:number;w:number;h:number};
export function drawSheet(ctx:CanvasRenderingContext2D,cells:PlacedCell[],pxPerMm:number):void;
