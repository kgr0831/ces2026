export interface SerialPortLike {
  open(options:{baudRate:number}):Promise<void>;close():Promise<void>;
  readable:ReadableStream<Uint8Array>|null;writable:WritableStream<Uint8Array>|null;
}
export class PrinterError extends Error {code:string;constructor(code:string);}
export class BraillePrinter {
  constructor(port:SerialPortLike,options?:{onLine?:(line:string)=>void;onLost?:()=>void;bootMs?:number});
  connect():Promise<void>;command(line:string,timeoutMs?:number):Promise<string>;stop():Promise<void>;close():Promise<void>;
}
export interface Corner {right:boolean;bottom:boolean}
export const FLIP_TEST:string[];
export function flipFor(current:number,corner:Corner):number;
export function saveFlip(printer:BraillePrinter,corner:Corner):Promise<void>;
