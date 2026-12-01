"""Exercise the actual React UI and a deterministic, no-hardware USB bridge."""
from pathlib import Path
import json
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'tmp/qa_studio'; OUT.mkdir(parents=True,exist_ok=True)
BRIDGE=r"""(() => {
 let callback=()=>{}, pending=null;
 const state={connected:false,ready:false,path:null,armed:false};
 window.__usb={calls:[],failStop:false,finish(){
   if(!pending)return;let p=pending;pending=null;
   for(let dot=1;dot<=6;dot++)if(p.options.mask&(1<<(dot-1))){callback({type:'dot',dot,on:true,sequence:1});callback({type:'dot',dot,on:false,sequence:1});}
   const r={sequence:1,mask:p.options.mask,pulseMs:p.options.pulseMs};callback({type:'cellDone',...r});p.resolve(r);
 }};
 window.brailleDevice={
  async listPorts(){window.__usb.calls.push('LIST');return [{path:'TEST_UNO',manufacturer:'Mock Uno'}];},
  async connect(path){window.__usb.calls.push('CONNECT');Object.assign(state,{connected:true,ready:true,path});callback({type:'connection',...state});return {...state};},
  async disconnect(){window.__usb.calls.push('DISCONNECT');Object.assign(state,{connected:false,ready:false,path:null,armed:false});callback({type:'connection',...state});return {...state};},
  printCell(options){window.__usb.calls.push({CELL:options});return new Promise((resolve,reject)=>{pending={options,resolve,reject};});},
  async stop(){window.__usb.calls.push('STOP');if(window.__usb.failStop)throw Error('mock STOP timeout');if(pending){pending.reject(Error('stopped'));pending=null;}state.armed=false;return {...state};},
  onEvent(fn){callback=fn;return()=>{callback=()=>{}};}
 };
})();"""

with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe',headless=True)
    page=browser.new_page(viewport={'width':1360,'height':940}); errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto('http://127.0.0.1:5173/')
    expect(page.get_by_text('8셀 · 1줄',exact=True)).to_be_visible(timeout=15000)
    page.screenshot(path=str(OUT/'01-ready.png'),full_page=True)
    page.locator('#demo-speed').fill('40')
    page.get_by_role('button',name='한 셀씩 보기',exact=True).click()
    expect(page.get_by_test_id('completed')).to_have_text('1')
    expect(page.get_by_role('heading',name='일시정지',exact=True)).to_be_visible()
    assert page.locator('#a4-paper [data-printed=true]').count()==3
    page.get_by_role('button',name='데모 계속',exact=True).click()
    expect(page.get_by_role('heading',name='데모 완료',exact=True)).to_be_visible(timeout=10000)
    assert page.get_by_test_id('completed').inner_text()=='8'
    assert page.locator('#a4-paper [data-printed=true]').count()==23
    page.screenshot(path=str(OUT/'02-done.png'),full_page=True)
    page.get_by_role('button',name='새 종이로 초기화').click()
    page.get_by_role('button',name='점자 데이터',exact=True).click()
    page.locator('#source-input').fill('01 20\n3F 00')
    expect(page.get_by_text('4셀 · 2줄',exact=True)).to_be_visible()
    page.get_by_role('button',name='데모 실행',exact=True).click()
    page.get_by_role('button',name='정지 · 모두 OFF',exact=False).click()
    count=page.locator('#a4-paper [data-printed=true]').count();page.wait_for_timeout(350)
    assert page.locator('#a4-paper [data-printed=true]').count()==count
    page.get_by_role('button',name='새 종이로 초기화').click()
    page.locator('#source-input').fill('40')
    expect(page.get_by_role('alert')).to_be_visible()
    assert page.get_by_role('button',name='데모 실행',exact=True).is_disabled()
    page.locator('#source-input').fill(' '.join(['3F']*703))
    expect(page.get_by_role('alert')).to_contain_text('A4')
    page.get_by_role('button',name='한글 입력',exact=True).click()
    page.locator('#source-input').fill('9,375명')
    expect(page.get_by_role('alert')).to_be_visible()
    page.locator('#source-input').fill('안녕하세요')
    expect(page.get_by_text('8셀 · 1줄',exact=True)).to_be_visible()
    page.get_by_role('button',name='USB 실물 출력',exact=True).click()
    expect(page.get_by_text('브라우저에서는 2D 데모를 볼 수 있습니다.',exact=False)).to_be_visible()
    page.get_by_role('button',name='A4 고정틀 파일',exact=False).click()
    expect(page.locator('.holder-modal img')).to_be_visible()
    assert page.locator('.holder-modal img').evaluate('(i)=>i.complete&&i.naturalWidth>0')
    with page.expect_download() as download:
        page.get_by_role('link',name='STL·CAD·조립 설명 다운로드').click()
    assert download.value.suggested_filename=='A4_holder_print_pack.zip'
    page.get_by_role('button',name='단계별 조립도 보기').click()
    expect(page.frame_locator('iframe').get_by_role('heading',name='A4 종이 고정틀',exact=True)).to_be_visible()
    page.get_by_role('button',name='닫기',exact=True).click()
    page.close()

    page=browser.new_page(viewport={'width':1360,'height':940});page.on('pageerror',lambda e:errors.append(str(e)));page.add_init_script(BRIDGE)
    page.goto('http://127.0.0.1:5173/');expect(page.get_by_text('8셀 · 1줄',exact=True)).to_be_visible(timeout=15000)
    page.get_by_role('button',name='USB 실물 출력',exact=True).click()
    page.get_by_role('button',name='포트 새로고침',exact=True).click()
    page.get_by_role('button',name='장치 연결',exact=True).click()
    expect(page.get_by_role('heading',name='첫 셀 출력 준비',exact=True)).to_be_visible()
    assert not [c for c in page.evaluate('window.__usb.calls') if isinstance(c,dict)]
    page.locator('#source-input').dispatch_event('compositionstart')
    page.locator('#source-input').fill('가')
    page.wait_for_timeout(200)
    expect(page.get_by_role('button',name='첫 셀 출력',exact=True)).to_be_disabled()
    page.locator('#source-input').dispatch_event('compositionend')
    expect(page.get_by_text('1셀 · 1줄',exact=True)).to_be_visible()
    page.locator('#source-input').fill('안녕하세요')
    expect(page.get_by_text('8셀 · 1줄',exact=True)).to_be_visible()
    page.get_by_role('button',name='첫 셀 출력',exact=True).click()
    assert page.get_by_test_id('completed').inner_text()=='0'
    expect(page.get_by_role('button',name='Uno 출력 응답 대기…',exact=True)).to_be_disabled()
    page.evaluate('window.__usb.finish()')
    expect(page.get_by_test_id('completed')).to_have_text('1')
    expect(page.get_by_role('heading',name='종이 이동 대기',exact=True)).to_be_visible()
    calls=[c for c in page.evaluate('window.__usb.calls') if isinstance(c,dict)]
    assert calls==[{'CELL':{'mask':35,'pulseMs':20}}]
    page.wait_for_timeout(300);assert len([c for c in page.evaluate('window.__usb.calls') if isinstance(c,dict)])==1
    page.screenshot(path=str(OUT/'03-usb-waiting.png'),full_page=True)
    page.get_by_role('button',name='종이 이동 완료 · 다음 셀',exact=True).click()
    page.get_by_role('button',name='정지 · 모두 OFF',exact=False).click()
    expect(page.get_by_role('button',name='종이 이동 완료 · 다음 셀',exact=True)).to_be_disabled()
    assert page.get_by_test_id('completed').inner_text()=='1'
    page.evaluate('window.__usb.failStop=true')
    page.get_by_role('button',name='새 종이로 초기화').click()
    expect(page.get_by_role('alert')).to_contain_text('정지 확인 실패')
    assert page.get_by_test_id('completed').inner_text()=='1'
    assert page.locator('#source-input').is_disabled()
    page.get_by_role('button',name='2D 데모',exact=True).click()
    expect(page.get_by_role('heading',name='장치 확인 필요',exact=True)).to_be_visible()
    page.evaluate('window.__usb.failStop=false')
    page.get_by_role('button',name='새 종이로 초기화').click()
    expect(page.get_by_test_id('completed')).to_have_text('0')
    expect(page.get_by_role('button',name='첫 셀 출력',exact=True)).to_be_enabled()
    assert not errors, errors
    report={'ok':True,'checks':['Korean conversion','2D single-cell/complete','STOP timer cancellation','direct multiline masks','invalid six-dot mask','A4 overflow','unreviewed Korean punctuation rejected','holder images/download/embedded guide','USB connect does not print','IME composition blocks stale output','same translated mask reaches USB bridge','completion waits for DONE','no automatic next cell','STOP locks next cell','failed STOP does not reset or switch mode'], 'pageErrors':errors,'actualHardware':False}
    (OUT/'ui-result.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))
    browser.close()
