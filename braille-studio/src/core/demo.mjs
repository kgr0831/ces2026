// This scheduler never talks to hardware. STOP/PAUSE invalidate queued callbacks.
export class DemoPrinter {
  constructor(onChange,{delay=220,schedule=(fn,ms)=>setTimeout(fn,ms),cancel=id=>clearTimeout(id)}={}){
    this.onChange=onChange;this.delay=delay;this.schedule=schedule;this.cancel=cancel;this.timer=null;this.generation=0;
    this.load([]);
  }
  snapshot(){return {phase:this.phase,index:this.index,printed:[...this.printed],activeDot:this.activeDot,total:this.cells.length};}
  emit(){this.onChange(this.snapshot());}
  invalidate(){this.generation++;if(this.timer!==null)this.cancel(this.timer);this.timer=null;this.activeDot=null;}
  load(cells){this.invalidate();this.cells=[...cells];this.printed=cells.map(()=>0);this.index=0;this.phase='ready';this.emit();}
  setDelay(delay){this.delay=Math.min(1000,Math.max(40,Number(delay)||220));}
  start({oneCell=false}={}){
    if(this.phase==='running'||!this.cells.length||this.index>=this.cells.length)return;
    this.invalidate();this.phase='running';this.stopAt=oneCell?this.index+1:this.cells.length;this.tick();
  }
  later(fn){const g=this.generation;this.timer=this.schedule(()=>{if(g!==this.generation)return;this.timer=null;fn();},this.delay);}
  tick(){
    if(this.index>=this.cells.length){this.phase='done';this.activeDot=null;this.emit();return;}
    if(this.index>=this.stopAt){this.phase='paused';this.activeDot=null;this.emit();return;}
    const mask=this.cells[this.index];let dot=1;
    while(dot<=6&&(!(mask&(1<<(dot-1)))||(this.printed[this.index]&(1<<(dot-1)))))dot++;
    if(dot>6){this.activeDot=null;this.later(()=>{this.index++;this.tick();});this.emit();return;}
    this.activeDot=dot;this.emit();
    this.later(()=>{this.printed[this.index]|=1<<(dot-1);this.activeDot=null;this.emit();this.tick();});
  }
  pause(){if(this.phase!=='running')return;this.invalidate();this.phase='paused';this.emit();}
  stop(){this.invalidate();this.phase='stopped';this.emit();}
  dispose(){this.invalidate();}
}
