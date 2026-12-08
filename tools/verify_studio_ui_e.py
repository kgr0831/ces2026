"""Exercise the React UI without USB. USB printing: verify_studio_usb_e.mjs
E canvas copy of verify_studio_ui.py: same checks; only the address, labels and the navigation to the device tab differ.
Run against the production build: npx vite preview --host 127.0.0.1 --port 5178"""
from pathlib import Path
import json
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'tmp/qa_studio_e'; OUT.mkdir(parents=True,exist_ok=True)
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe',headless=True)
    page=browser.new_page(viewport={'width':1360,'height':940}); errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto('http://127.0.0.1:5178/')
    expect(page.get_by_text('8칸 · 1줄',exact=True)).to_be_visible(timeout=15000)
    page.screenshot(path=str(OUT/'01-ready.png'),full_page=True)
    page.locator('#demo-speed').fill('40')
    page.get_by_role('button',name='한 칸씩 보기',exact=True).click()
    expect(page.get_by_test_id('completed')).to_have_text('1')
    expect(page.get_by_role('heading',name='잠시 멈췄어요',exact=True)).to_be_visible()
    assert page.locator('#a4-paper [data-printed=true]').count()==3
    page.get_by_role('button',name='데모 계속',exact=True).click()
    expect(page.get_by_role('heading',name='다 찍었어요',exact=True)).to_be_visible(timeout=10000)
    assert page.get_by_test_id('completed').inner_text()=='8'
    assert page.locator('#a4-paper [data-printed=true]').count()==23
    page.screenshot(path=str(OUT/'02-done.png'),full_page=True)
    page.get_by_role('button',name='새 종이로 초기화').click()
    page.get_by_role('button',name='점자 데이터',exact=True).click()
    page.locator('#source-input').fill('01 20\n3F 00')
    expect(page.get_by_text('4칸 · 2줄',exact=True)).to_be_visible()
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
    expect(page.get_by_text('8칸 · 1줄',exact=True)).to_be_visible()
    page.get_by_role('tab',name='장치',exact=True).click()  # 고정틀 파일은 장치 탭에 있다
    page.get_by_role('button',name='A4 고정틀 파일',exact=False).click()
    expect(page.locator('.holder-modal img')).to_be_visible()
    assert page.locator('.holder-modal img').evaluate('(i)=>i.complete&&i.naturalWidth>0')
    with page.expect_download() as download:
        page.get_by_role('link',name='STL·CAD·조립 설명 다운로드').click()
    assert download.value.suggested_filename=='A4_holder_print_pack.zip'
    page.get_by_role('button',name='단계별 조립도 보기').click()
    expect(page.frame_locator('iframe').get_by_role('heading',name='A4 종이 고정틀',exact=True)).to_be_visible()
    page.get_by_role('button',name='닫기',exact=True).click()
    assert not errors, errors
    report={'ok':True,'checks':['Korean conversion','2D single-cell/complete','STOP timer cancellation','direct multiline masks','invalid six-dot mask','A4 overflow','unreviewed Korean punctuation rejected','holder images/download/embedded guide'], 'pageErrors':errors,'actualHardware':False}
    (OUT/'ui-result.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))
    browser.close()
