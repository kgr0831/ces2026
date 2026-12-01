const ids=[];
const record=n=>{ids.push(n.id);return n;};
const page=await figma.getNodeByIdAsync('0:1');
await figma.setCurrentPageAsync(page);
const [buttonSet,textareaSet,inputSet]=await Promise.all([
 figma.importComponentSetByKeyAsync('cc8b558dc7d9684011b6b99ce8e6509399bc836b'),
 figma.importComponentSetByKeyAsync('45a146b674f858a2c626c056c58ddf0f67e192ee'),
 figma.importComponentSetByKeyAsync('c28150b04d333d34ed9d2b77abd9f2f54e1a878a')
]);
const fonts=new Map();
for(const set of [buttonSet,textareaSet,inputSet])for(const n of set.findAllWithCriteria({types:['TEXT']}))
 for(const s of n.getStyledTextSegments(['fontName']))fonts.set(JSON.stringify(s.fontName),s.fontName);
for(const style of ['Regular','Medium','Bold'])fonts.set(style,{family:'Noto Sans KR',style});
await Promise.all([...fonts.values()].map(f=>figma.loadFontAsync(f)));
const keys={bg:'a4865545b526a5b3399a512667f40c9efe0c2fc4',surface:'34f184ba91e9ebb52258b767a603f5c2c97956a2',
 ink:'cf92d4e8c6a5a5ed82f024d47d11c21d5162ac3c',muted:'3184ed9d395b6588f571919557ce051337792211',
 border:'395870afebb3397e858358930ffdd69a5ec0f73d',brand:'69276caf7d902cb108d2f8f6463078190f11e0ac',
 positive:'3e7fbe1c15d438d8ab94e767a33922f5cc63c73a',space:'16bc6f84b6e7e20e4234ef79030ee580ec0f4505'};
const vars={};
await Promise.all(Object.entries(keys).map(async([name,key])=>{vars[name]=await figma.variables.importVariableByKeyAsync(key);}));
function paint(role,fallback={r:1,g:1,b:1}){
 return figma.variables.setBoundVariableForPaint({type:'SOLID',color:fallback},'color',vars[role]);
}
function text(parent,value,size=14,style='Regular',role='ink',width){
 const n=record(figma.createText());n.fontName={family:'Noto Sans KR',style};n.fontSize=size;
 n.lineHeight={unit:'PERCENT',value:150};n.characters=value;n.fills=[paint(role)];
 parent.appendChild(n);
 if(width){n.textAutoResize='HEIGHT';n.resize(width,n.height);}
 return n;
}
function stack(parent,name,width,direction='VERTICAL',gap=12,padding=0,role='bg'){
 const n=record(figma.createAutoLayout(direction));n.name=name;n.resize(width,10);
 n.primaryAxisSizingMode='AUTO';n.counterAxisSizingMode='FIXED';n.itemSpacing=gap;
 n.paddingLeft=n.paddingRight=n.paddingTop=n.paddingBottom=padding;n.fills=[paint(role)];
 if(parent)parent.appendChild(n);return n;
}
function rawFrame(parent,name,width,height,role='bg'){
 const n=record(figma.createFrame());n.name=name;n.resize(width,height);n.fills=[paint(role)];parent.appendChild(n);return n;
}
function localize(instance){
 for(const t of instance.findAllWithCriteria({types:['TEXT']})){
  t.fontName={family:'Noto Sans KR',style:'Regular'};
 }
}
const primary=buttonSet.children.find(n=>n.type==='COMPONENT'&&n.name==='Variant=Primary, State=Default, Size=Medium');
const neutral=buttonSet.children.find(n=>n.type==='COMPONENT'&&n.name==='Variant=Neutral, State=Default, Size=Medium');
function button(parent,label,width=240,kind='primary'){
 const n=record((kind==='primary'?primary:neutral).createInstance());
 n.setProperties({'Label#2:0':label});localize(n);parent.appendChild(n);n.resize(width,40);return n;
}
function textarea(parent,label,value){
 const base=textareaSet.children.find(n=>n.type==='COMPONENT'&&n.name==='State=Default, Value Type=Default');
 const n=record(base.createInstance());n.setProperties({'Label#280:32':label,'Value#630:0':value,'Has Description#611:14':false});
 localize(n);parent.appendChild(n);n.resize(240,140);return n;
}
function field(parent,label,value){
 const base=inputSet.children.find(n=>n.type==='COMPONENT'&&n.name==='State=Default, Value Type=Default');
 const n=record(base.createInstance());n.setProperties({'Label#280:41':label,'Value#630:14':value});
 localize(n);parent.appendChild(n);n.resize(240,70);return n;
}
let maxX=0;for(const n of page.children)maxX=Math.max(maxX,n.x+n.width);
const wrap=record(figma.createFrame());wrap.name='Braille Studio / CES2026 / Wireflow';wrap.resize(4080,2200);
wrap.x=maxX+200;wrap.y=80;wrap.fills=[paint('surface')];page.appendChild(wrap);
const intro=text(wrap,'Braille Studio  /  입력에서 한 점 출력까지',30,'Bold');intro.x=80;intro.y=40;
const note=text(wrap,'Windows · macOS  |  Electron + React  |  A4 탑뷰 2D 데모  |  실물 모드: 한 셀 출력 후 수동 용지 이동',15,'Regular','muted');note.x=80;note.y=91;

const cell=record(figma.createComponent());cell.name='Studio/BrailleCell';cell.resize(7,11);cell.fills=[];
cell.x=wrap.x+wrap.width+120;cell.y=wrap.y;page.appendChild(cell);
const dotKeys=[];
for(let d=1;d<=6;d++){
 const dot=record(figma.createEllipse());dot.name='Dot '+d;dot.resize(2.54,2.54);
 dot.x=d<=3?0:4.068;dot.y=((d-1)%3)*4.068;dot.fills=[paint('ink')];cell.appendChild(dot);
 const key=cell.addComponentProperty('Dot '+d,'BOOLEAN',false);dot.componentPropertyReferences={visible:key};dotKeys.push(key);
}
function maskCell(parent,mask,x,y,opacity=1){
 const n=record(cell.createInstance());const p={};for(let d=0;d<6;d++)p[dotKeys[d]]=!!(mask&(1<<d));
 n.setProperties(p);n.x=x;n.y=y;n.opacity=opacity;parent.appendChild(n);return n;
}
const sample=[35,18,9,59,26,32,29,44];
const screens=[];
const config=[
 {title:'01  한글 입력 · 실시간 변환',x:80,y:170,mode:'text',state:'ready',action:'데모 실행',status:'출력 준비',printed:0},
 {title:'03  한 점씩 종이에 표시',x:1440,y:170,mode:'text',state:'running',action:'일시정지',status:'데모 재생 중',printed:3},
 {title:'04  완료 · 결과 확인',x:2800,y:170,mode:'text',state:'done',action:'처음부터 다시',status:'데모 완료',printed:8},
 {title:'02  점자 데이터 직접 입력',x:80,y:1190,mode:'data',state:'ready',action:'데모 실행',status:'데이터 입력',printed:0},
 {title:'05  USB 장치 연결',x:1440,y:1190,mode:'usb',state:'connect',action:'장치 연결',status:'USB 연결 대기',printed:0},
 {title:'06  한 셀 출력 · 수동 이송',x:2800,y:1190,mode:'usb',state:'manual',action:'종이 이동 완료 · 다음 셀',status:'다음 셀 대기',printed:1}
];
for(const c of config){
 const label=text(wrap,c.title,22,'Bold');label.x=c.x;label.y=c.y-36;
 const screen=stack(wrap,c.title,1200,'VERTICAL',0,0);screen.x=c.x;screen.y=c.y;
 screen.primaryAxisSizingMode='FIXED';screen.resize(1200,840);screen.cornerRadius=12;
 screen.strokes=[paint('border')];screen.strokeWeight=1;screen.clipsContent=true;
 const header=stack(screen,'App header',1200,'HORIZONTAL',24,24);header.counterAxisAlignItems='CENTER';
 const brand=text(header,'Braille Studio',23,'Bold');brand.resize(350,35);
 text(header,'한글 입력    /    2D 데모    /    USB 실물',14,'Medium','muted');
 const badge=text(header,c.mode==='usb'?'USB · 수동 이송':'데모 · 장치 연결 없음',13,'Medium');badge.layoutSizingHorizontal='FILL';badge.textAlignHorizontal='RIGHT';
 const main=stack(screen,'Workspace',1200,'HORIZONTAL',20,24,'surface');
 main.primaryAxisSizingMode='FIXED';main.counterAxisSizingMode='FIXED';main.resize(1200,708);
 const left=stack(main,'Input panel',272,'VERTICAL',12,16);left.cornerRadius=10;
 text(left,c.mode==='data'?'점자 데이터':c.mode==='usb'?'USB 출력':'입력할 문장',19,'Bold');
 text(left,'한글   |   점자 직접 입력',13,'Medium','muted');
 textarea(left,c.mode==='data'?'6비트 마스크 / 점자 문자':'한국어',c.mode==='data'?'15 2A 3F 00':'안녕하세요');
 text(left,c.mode==='data'?'00~3F · 공백 또는 점자 문자':'한글 점자 · 약자 사용',12,'Regular','muted',240);
 if(c.mode==='usb'){
  field(left,'USB 포트',c.state==='connect'?'포트를 선택하세요':'COM3 · Arduino Uno');
  text(left,'한 번에 한 셀만 출력합니다.\n다음 셀은 종이를 옮긴 뒤 실행합니다.',12,'Regular','muted',240);
 }else{
  const preview=stack(left,'Braille data strip',240,'HORIZONTAL',6,12,'surface');preview.cornerRadius=8;
  const vals=c.mode==='data'?[21,42,63,0]:sample;
  for(let i=0;i<vals.length;i++){const box=rawFrame(preview,'Cell '+i,18,26,'surface');const n=maskCell(box,vals[i],2,2);n.rescale(1.6);}
  text(left,c.mode==='data'?'4셀 · 직접 입력':'8셀 · 입력 즉시 변환',12,'Regular','muted');
 }
 const start=button(left,c.action);
 const secondary=button(left,c.state==='running'?'정지':'한 셀씩 보기',240,'neutral');
 text(left,'기본 한글·숫자·검증된 문장부호를 지원합니다. 변환 범위는 앱에서 확인할 수 있습니다.',11,'Regular','muted',240);
 const middle=stack(main,'Paper preview',592,'VERTICAL',12,16);middle.cornerRadius=10;
 const paperHeader=stack(middle,'Preview toolbar',560,'HORIZONTAL',20,0);
 const ph=text(paperHeader,'A4 미리보기',17,'Bold');ph.resize(310,28);text(paperHeader,'210 × 297 mm  ·  탑뷰',12,'Regular','muted');
 const paperStage=rawFrame(middle,'Paper stage',560,540,'surface');paperStage.cornerRadius=8;
 const paper=rawFrame(paperStage,'A4 paper · actual aspect ratio',356,503.49);paper.x=102;paper.y=18;
 paper.strokes=[paint('border')];paper.strokeWeight=1;
 const vals=c.mode==='data'?[21,42,63,0]:sample;
 for(let i=0;i<vals.length;i++)maskCell(paper,vals[i],34+i*10.51,34,i<c.printed?1:.15);
 if(c.state==='running'){
  const halo=record(figma.createEllipse());halo.resize(10,10);halo.x=34+c.printed*10.51-4;halo.y=30;
  halo.fills=[paint('positive')];halo.opacity=.4;paper.appendChild(halo);
 }
 text(middle,'찍힌 점은 진하게, 예정된 점은 연하게 표시합니다.',12,'Regular','muted');
 const right=stack(main,'Output status',228,'VERTICAL',14,16);right.cornerRadius=10;
 text(right,c.status,19,'Bold');
 text(right,c.state==='running'?'3 / 8 셀':c.state==='done'?'8 / 8 셀':c.state==='manual'?'1 / 8 셀':'0 / '+vals.length+' 셀',24,'Bold');
 const progress=rawFrame(right,'Progress track',196,6,'surface');progress.cornerRadius=3;
 if(c.printed){const fill=rawFrame(progress,'Completed progress',196*c.printed/8,6,'brand');fill.cornerRadius=3;}
 text(right,'현재 셀',13,'Medium','muted');
 const current=rawFrame(right,'Current dot pattern',196,110,'surface');current.cornerRadius=8;
 const selected=maskCell(current,vals[Math.min(c.printed,vals.length-1)]||0,68,20);selected.rescale(6);
 text(right,c.state==='running'?'점 4 출력 신호':'점1~6 · D2~D7 순서',12,'Regular','muted',196);
 text(right,c.mode==='usb'?'펄스 20ms / 개별 출력':'시각화 간격 220ms / 점',12,'Regular','muted',196);
 const stop=button(right,'정지 · 모두 OFF',196,'neutral');
 const model=button(right,'A4 고정틀 파일',196,'neutral');
 text(right,'통신 기록',13,'Medium');
 text(right,c.state==='manual'?'DONE · 셀 출력 신호 완료\n종이를 6.2mm 옮겨 주세요.':c.mode==='usb'?'연결 후 장치 응답을 확인합니다.':'하드웨어 연결 없이 실행합니다.',11,'Regular','muted',196);
 const footer=stack(screen,'App footer',1200,'HORIZONTAL',16,14);text(footer,'CES2026',11,'Bold');
 text(footer,'2D 출력 데모 · 실물 출력은 용지 이동과 성형 상태를 직접 확인합니다.',11,'Regular','muted');
 screens.push({id:screen.id,title:c.title,startId:start.id,secondaryId:secondary.id,stopId:stop.id,modelId:model.id});
}
function arrow(x,y,w,label){
 const svg='<svg width="'+w+'" height="48" viewBox="0 0 '+w+' 48" xmlns="http://www.w3.org/2000/svg"><path d="M4 24 H'+(w-9)+' M'+(w-18)+' 16 L'+(w-8)+' 24 L'+(w-18)+' 32" fill="none" stroke="#666666" stroke-width="2"/></svg>';
 const n=record(figma.createNodeFromSvg(svg));n.name='Wireflow / '+label;n.x=x;n.y=y;wrap.appendChild(n);
 const t=text(wrap,label,12,'Medium','muted');t.x=x;t.y=y-25;return n;
}
arrow(1290,540,140,'데모 실행');arrow(2650,540,140,'모든 셀 완료');
arrow(1290,1550,140,'USB 모드');arrow(2650,1550,140,'장치 연결');
const branch=record(figma.createNodeFromSvg('<svg width="80" height="150" viewBox="0 0 80 150" xmlns="http://www.w3.org/2000/svg"><path d="M40 4 V140 M32 131 L40 141 L48 131" fill="none" stroke="#666" stroke-width="2"/></svg>'));
branch.x=620;branch.y=1018;branch.name='Wireflow / 입력 방식 전환';wrap.appendChild(branch);
const branchLabel=text(wrap,'직접 입력으로 전환',12,'Medium','muted');branchLabel.x=705;branchLabel.y=1080;
const usbRoute=record(figma.createNodeFromSvg('<svg width="1380" height="172" viewBox="0 0 1380 172" xmlns="http://www.w3.org/2000/svg"><path d="M10 0 V70 H1370 V165 M1362 156 L1370 166 L1378 156" fill="none" stroke="#777" stroke-width="2"/></svg>'));
usbRoute.name='Wireflow / 한글에서 USB 모드';usbRoute.x=670;usbRoute.y=1015;wrap.appendChild(usbRoute);
const usbRouteLabel=text(wrap,'USB 실물 모드 선택',12,'Medium','muted');usbRouteLabel.x=1010;usbRouteLabel.y=1050;
const directRoute=record(figma.createNodeFromSvg('<svg width="1270" height="165" viewBox="0 0 1270 165" xmlns="http://www.w3.org/2000/svg"><path d="M10 165 V120 H1260 V8 M1252 17 L1260 7 L1268 17" fill="none" stroke="#777" stroke-width="2"/></svg>'));
directRoute.name='Wireflow / 직접 데이터 데모';directRoute.x=770;directRoute.y=1015;wrap.appendChild(directRoute);
const directRouteLabel=text(wrap,'직접 데이터로 데모 실행',12,'Medium','muted');directRouteLabel.x=1110;directRouteLabel.y=1140;
const stopRule=text(wrap,'정지·통신 오류 → 모든 구동 OFF / 자동 재전송 없음 / 종이를 확인한 뒤 새 세션으로 시작',15,'Medium','muted');stopRule.x=1440;stopRule.y=2100;
figma.viewport.scrollAndZoomIntoView([wrap]);
return {createdNodeIds:ids,wrapperId:wrap.id,screens,componentization:{brailleCell:cell.id,library:'Simple Design System',buttons:buttonSet.key,textarea:textareaSet.key,input:inputSet.key},
 typography:'Noto Sans KR Regular/Medium/Bold; localized control overrides',
 compositeDecision:'Examples/AI Chat desktop is a marketing chat example with Header/Chatbot/Footer; not suitable for the braille workspace',
 editor:'Design wireflow: editable screen snapshots, 2D paper dots and explicit arrow vectors. Nested snapshots are not click-through prototype destinations.'};
