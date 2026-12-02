// 펌웨어(BRAILLE_PRINTER)와 말하는 쪽. 한 줄 보내면 한 줄 답이 온다.
// port는 Web Serial의 SerialPort다. 브라우저(Chrome·Edge)와 데스크톱 앱이 이 코드를 같이 쓴다.
const ERRORS={BUSY:'앞 명령이 아직 끝나지 않았습니다.',ARG:'명령의 형식이 틀렸습니다.',RANGE:'값이 허용 범위를 벗어났습니다.',
  STOPPED:'출력이 정지되었습니다. 찍던 칸은 덜 찍혔을 수 있습니다.',UNKNOWN:'펌웨어가 모르는 명령입니다.',
  TIMEOUT:'Uno가 제때 답하지 않았습니다. 종이를 확인하고 다시 연결하세요.',
  LOST:'USB 연결이 끊겼습니다. 찍던 칸은 덜 찍혔을 수 있습니다.',
  NO_FIRMWARE:'점자 프린터 펌웨어의 답이 없습니다. Uno에 BRAILLE_PRINTER를 올렸는지, 아두이노 시리얼 모니터를 닫았는지 확인하세요.'};
export class PrinterError extends Error{
  constructor(code){super(ERRORS[code]??`Uno 오류: ${code}`);this.code=code;}
}
const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));
// 답이 명령과 맞는지 본다. 늦게 온 다른 명령의 답을 "찍기 완료"로 잘못 읽지 않기 위해서다.
function matches(line,reply){
  const name=line.split(' ')[0].toUpperCase();
  if(name==='PING')return reply==='OK BRAILLE 1';
  if(name==='SHOW')return reply.startsWith('OK PULSE=');
  if(['HOME','STOP','DOT','FEED','STEP'].includes(name))return reply===`OK ${name}`;
  return reply==='OK';
}

export class BraillePrinter{
  constructor(port,{onLine=()=>{},onLost=()=>{},bootMs=1800}={}){
    Object.assign(this,{port,onLine,onLost,bootMs,pending:null,stopping:null,stopReply:null,closing:false,open:false,buffer:''});
  }
  async connect(){
    await this.port.open({baudRate:115200});
    this.open=true;this.writer=this.port.writable.getWriter();this.reading=this.read();
    try{
      await sleep(this.bootMs); // 포트를 열면 Uno가 다시 켜진다
      for(let tries=0;tries<5;tries++){
        if(!this.open)throw new PrinterError('LOST');
        try{await this.command('PING',1000);return;}
        catch(e){if(!['TIMEOUT','BUSY'].includes(e.code))throw e;}
      }
      throw new PrinterError('NO_FIRMWARE');
    }catch(e){await this.close();throw e;}
  }
  async read(){
    const decoder=new TextDecoder();
    try{
      while(this.port.readable&&!this.closing){
        this.reader=this.port.readable.getReader();
        try{
          for(;;){
            const {value,done}=await this.reader.read();
            if(done)break;
            this.receive(decoder.decode(value,{stream:true}));
          }
        }catch(e){if(!this.port.readable)throw e;} // 잡음 한 번은 다시 읽는다
        finally{this.reader.releaseLock();}
      }
    }catch{/* 아래에서 끊김으로 처리 */}
    if(!this.closing)this.lost();
  }
  receive(text){
    this.buffer+=text;
    const lines=this.buffer.split('\n');this.buffer=lines.pop().slice(-200);
    for(const raw of lines){const line=raw.trim();if(line)this.line(line);}
  }
  line(line){
    this.onLine('← '+line);
    if(line==='OK STOP'){this.settle(new PrinterError('STOPPED'));this.stopReply?.();return;}
    if(line.startsWith('ERR '))this.settle(new PrinterError(line.slice(4)));
    else if(this.pending&&matches(this.pending.line,line))this.settle(null,line);
  }
  settle(error,value){
    const p=this.pending;if(!p)return;
    this.pending=null;clearTimeout(p.timer);
    error?p.reject(error):p.resolve(value);
  }
  async send(line){this.onLine('→ '+line);await this.writer.write(new TextEncoder().encode(line+'\n'));}
  // 자동으로 다시 보내지 않는다. 다시 보내면 같은 칸을 두 번 찍을 수 있다.
  command(line,timeout=30000){
    if(!this.open)return Promise.reject(new PrinterError('LOST'));
    if(this.pending||this.stopping)return Promise.reject(new PrinterError('BUSY'));
    return new Promise((resolve,reject)=>{
      this.pending={line,resolve,reject,timer:setTimeout(()=>this.settle(new PrinterError('TIMEOUT')),timeout)};
      this.send(line).catch(()=>this.lost());
    });
  }
  stop(){
    if(!this.open)return Promise.resolve();
    return this.stopping??=(async()=>{
      let timer;
      try{
        await new Promise((resolve,reject)=>{
          this.stopReply=resolve;
          timer=setTimeout(()=>reject(new PrinterError('TIMEOUT')),1500);
          this.send('STOP').catch(()=>reject(new PrinterError('LOST')));
        });
      }catch(e){this.settle(e);await this.close();throw e;} // 멈췄는지 모르면 연결을 끊는다
      finally{clearTimeout(timer);this.stopReply=null;this.stopping=null;}
    })();
  }
  lost(){
    if(!this.open)return;
    void this.close();this.onLost();
  }
  async close(){
    if(!this.open)return;
    this.open=false;this.closing=true;this.settle(new PrinterError('LOST'));
    try{await this.reader?.cancel();}catch{/* 이미 끊긴 포트 */}
    await this.reading;
    try{this.writer.releaseLock();await this.port.close();}catch{/* 이미 끊긴 포트 */}
  }
}

// 시험 출력은 "점 1만 있는 칸, 여섯 점 칸" 순서다. 종이를 뒤집어 한 점짜리 칸을 왼쪽에 놓았을 때
// 그 점이 보이는 구석(right, bottom)으로 새 FLIP을 정한다. 왼쪽 위에 보이면 이미 맞은 것이다.
export const FLIP_TEST=['HOME','CELL 01','CELL 3F','FEED 3'];
export const flipFor=(current,{right,bottom})=>current^(right?1:0)^(bottom?2:0);
export async function saveFlip(printer,corner){
  const current=Number(/ FLIP=(\d)/.exec(await printer.command('SHOW'))[1]);
  await printer.command(`SET FLIP ${flipFor(current,corner)}`);
  await printer.command('SAVE');
}
