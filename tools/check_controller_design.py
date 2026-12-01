"""Verify the new control chapter and prepend it to the existing review book."""
from pathlib import Path
import csv,hashlib,json,subprocess,sys
import fitz
from PIL import Image,ImageDraw
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/controller_revE';QA=ROOT/'tmp/qa_controller_revE';TMP=ROOT/'tmp/pdfs'
PDF=ROOT/'output/pdf/assembly_manual_revE.pdf'
SOURCE=ROOT/'output/pdf/assembly_manual_revD.pdf'
contract=json.loads((OUT/'control_contract.json').read_text(encoding='utf-8'))
emulation=json.loads((QA/'emulation.json').read_text(encoding='utf-8'))
build=json.loads((QA/'build.json').read_text(encoding='utf-8'))
oldqa=json.loads((ROOT/'tmp/qa_head_revD/verification.json').read_text(encoding='utf-8'))
assert oldqa['pdf_sha256']==hashlib.sha256(SOURCE.read_bytes()).hexdigest()
for filename,key in [('head_fastened_revD.FCStd','source_native_sha256'),('head_fastened_revD.step','source_step_sha256')]:
    assert oldqa[key]==hashlib.sha256((ROOT/'output/freecad/head_revD'/filename).read_bytes()).hexdigest()
assert not contract['printer_complete'] and not contract['physical_actuation_verified']
assert all(v is None for v in contract['actual_qualified_settings'].values())
assert len(contract['pins'])==20 and len({p['pin'] for p in contract['pins']})==20
assert len([p for p in contract['pins'] if p['precheck_output']])==12
assert contract['solenoid_simultaneous_max_including_open_close']==1
assert contract['srs_single_pulse_limit_ms']==100
assert len(emulation['results'][1]['masks'])==64 and emulation['tests']==161 and emulation['gpio_high_events']==0
assert not emulation['physical_actuation_verified'] and not emulation['printer_runtime_complete']
for record in build['builds']:
    source=ROOT/record['source'];binary=ROOT/record['hex']
    assert record['source_sha256']==hashlib.sha256(source.read_bytes()).hexdigest()
    assert record['hex_sha256']==hashlib.sha256(binary.read_bytes()).hexdigest()
with (OUT/'reserved_wiring.csv').open(encoding='utf-8-sig',newline='') as f:wires=list(csv.DictReader(f))
assert len(wires)==18 and all(row['status'].startswith('RESERVED ONLY') for row in wires)
for n,pin in [(7,'A2'),(8,'A3')]:
    rows=[r for r in wires if r['id'].startswith(f'Q{n}-')]
    assert len(rows)==9
    assert next(r for r in rows if r['id'].endswith('-S'))['from']=='UNO.'+pin
    assert next(r for r in rows if r['id'].endswith('-DK'))['to']==f'Q{n}.V+'
    assert next(r for r in rows if r['id'].endswith('-DA'))['to']==f'Q{n}.V-'
pages=json.loads((OUT/'pages.json').read_text(encoding='utf-8'))
assert len(pages)==10
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe',headless=True)
    p=b.new_page(viewport={'width':1200,'height':1000})
    p.goto((OUT/'controller_review.html').as_uri());p.emulate_media(media='print');p.evaluate('document.fonts.ready')
    p.wait_for_function('Array.from(document.images).every(i=>i.complete&&i.naturalWidth>0)')
    layout=p.evaluate('''()=>({pages:[...document.querySelectorAll('.sheet')].map(s=>({id:s.id,
      contentBottom:s.querySelector('.content').getBoundingClientRect().bottom-s.getBoundingClientRect().top,
      footerTop:s.querySelector('.footer').getBoundingClientRect().top-s.getBoundingClientRect().top})),
      brokenImages:[...document.images].filter(i=>!i.complete||i.naturalWidth===0).map(i=>i.src)})''')
    layout['overflow']=[r for r in layout['pages'] if r['contentBottom']>r['footerTop']-10]
    (QA/'layout.json').write_text(json.dumps(layout,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(layout,ensure_ascii=False))
    assert not layout['overflow'] and not layout['brokenImages']
    p.pdf(path=str(TMP/'controller_chapter_revE.pdf'),prefer_css_page_size=True,print_background=True,display_header_footer=False,tagged=True)
    b.close()

head=fitz.open(TMP/'controller_chapter_revE.pdf');old=fitz.open(SOURCE)
assert len(head)==10 and len(old)==62
book=fitz.open();book.insert_pdf(head);book.insert_pdf(old)
toc=[[1,'제어 Rev E / 예약 회로·사전 점검',1]]+[[2,p['code']+' '+p['title'],i] for i,p in enumerate(pages,1)]
toc += [[level,title,page+10] for level,title,page in old.get_toc()]
book.set_toc(toc);book.set_metadata({'title':'점자 프린터 조립·제어 검토 Rev E','author':'CES2026 project',
    'subject':'실제 CAD·Uno 회로·개폐 예약 / 프린터 전체 제작 보류'})
book.save(PDF,garbage=4,deflate=True);book.close();head.close();old.close()
book=fitz.open(PDF);assert len(book)==72
text='\n'.join(p.get_text() for p in book)
assert '\ufffd' not in text and '????' not in text
for s in ['161','4088','313','HARDWARE_NOT_RELEASED','PLAN_ONLY','제작 보류']:
    assert s in text,s
for i,p in enumerate(book):
    assert p.get_text().strip(),i
    if i<10:p.get_pixmap(matrix=fitz.Matrix(1.5,1.5),alpha=False).save(QA/f'page-{i+1:02}.png')
compare='''import fitz,sys
a=fitz.open(sys.argv[1]);b=fitz.open(sys.argv[2])
for i,p in enumerate(a):
 assert p.get_text()==b[i+10].get_text(),('text',i)
 assert p.get_pixmap().samples==b[i+10].get_pixmap().samples,('pixels',i)
print('Original62 pages: text and pixels identical after merge')
'''
subprocess.run([sys.executable,'-c',compare,str(SOURCE),str(PDF)],check=True)
for start in range(0,10,4):
    sheet=Image.new('RGB',(1240,1760),'#ccd3d8')
    for j,i in enumerate(range(start,min(start+4,10))):
        im=Image.open(QA/f'page-{i+1:02}.png').convert('RGB');im.thumbnail((595,842))
        tile=Image.new('RGB',(620,880),'#ccd3d8');tile.paste(im,((620-im.width)//2,8))
        ImageDraw.Draw(tile).text((15,855),pages[i]['code'],fill='black')
        sheet.paste(tile,((j%2)*620,(j//2)*880))
    sheet.save(QA/f'pages-{start//4+1:02}.jpg',quality=94)
report={'pdf_pages':72,'new_control_pages':10,'previous_62_pages_text_and_pixels':'identical',
    'new_pages_rendered':10,'layout':'passed','firmware_compile_and_AVR_emulation':'passed;161cases',
    'source_hashes_verified':True,'no_actual_boards_or_actuators_used':True,
    'physical_actuation_verified':False,'printer_complete':False,
    'pdf_sha256':hashlib.sha256(PDF.read_bytes()).hexdigest(),
    'source_pdf_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest()}
(QA/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))
