export interface DemoSnapshot {phase:'ready'|'running'|'paused'|'stopped'|'done';index:number;printed:number[];activeDot:number|null;total:number}
export class DemoPrinter {
 constructor(onChange:(snapshot:DemoSnapshot)=>void,options?:{delay?:number;schedule?:typeof setTimeout;cancel?:typeof clearTimeout});
 snapshot():DemoSnapshot;load(cells:number[]):void;setDelay(delay:number):void;start(options?:{oneCell?:boolean}):void;
 pause():void;stop():void;dispose():void;
}
