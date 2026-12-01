"""Relevant checks, local Chromium PDF, deterministic merge, page rendering QA."""
from pathlib import Path
import hashlib,json,math,csv,subprocess,sys
import fitz
from PIL import Image,ImageDraw
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/head_revD';CAD=ROOT/'output/freecad/head_revD'
QA=ROOT/'tmp/qa_head_revD';QA.mkdir(exist_ok=True)
TMP=ROOT/'tmp/pdfs';TMP.mkdir(exist_ok=True)
PDF=ROOT/'output/pdf/assembly_manual_revD.pdf'
r=json.loads((CAD/'build_review.json').read_text(encoding='utf-8'))
v=json.loads((CAD/'validation.json').read_text(encoding='utf-8'))
assert r['printer_complete'] is False and r['physical_measurements'] is False
assert r['purchase_new_components'] is False and r['hosted_api_used'] is False
assert r['part_count']==169 and r['hardware_part_count']==120 and r['core_part_count']==49
assert r['all_shapes_valid'] and r['all_parts_single_solid'] and not r['static_collisions']
assert r['coil_study_in_native_file'] is False
for key in ['punch_collisions','toggle_collisions','tool_collisions','bolt_insertion_collisions',
            'nut_holder_collisions','nut_loading_collisions','subassembly_insertion_collisions']:
    assert v[key]==[],(key,v[key])
assert [v[k] for k in ['punch_pose_count','toggle_pose_count','bolt_insertion_sample_count',
    'nut_holder_sample_count','nut_loading_sample_count','subassembly_insertion_sample_count']]==[60,8,175,54,87,26]
assert v['native_and_step_solids']==169
assert v['native_sha256']==hashlib.sha256((CAD/'head_fastened_revD.FCStd').read_bytes()).hexdigest()
assert v['step_sha256']==hashlib.sha256((CAD/'head_fastened_revD.step').read_bytes()).hexdigest()
assert len(list((CAD/'FIT_CHECK_STL').glob('*.stl')))==1
assert not list(CAD.glob('*.stl'))
with (OUT/'fastener_schedule.csv').open(encoding='utf-8-sig',newline='') as f:fast=list(csv.DictReader(f))
assert len(fast)==35 and sum(int(g['washer_qty']) for g in fast)==50
assert len([g for g in fast if g['bolt']=='M3x20'])==23
assert len([g for g in fast if g['bolt']=='M3x12'])==12
manifest=json.loads((OUT/'drawing_manifest.json').read_text(encoding='utf-8'))
assert manifest['count']==28 and not manifest['AI_image_generation'] and not manifest['unknown_factory_parts_drawn']
assert manifest['native_sha256']==v['native_sha256']
assert all((OUT/'assets'/p['file']).is_file() for p in manifest['drawings'])
pages=json.loads((OUT/'pages.json').read_text(encoding='utf-8'))
assert len(pages)==26
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe',headless=True)
    page=browser.new_page(viewport={'width':1200,'height':1000})
    page.goto((OUT/'assembly_review.html').as_uri())
    page.emulate_media(media='print');page.evaluate('document.fonts.ready')
    page.wait_for_function('Array.from(document.images).every(i=>i.complete&&i.naturalWidth>0)')
    layout=page.evaluate('''()=>({pages:[...document.querySelectorAll('.sheet')].map(s=>({id:s.id,
      title:s.querySelector('h1').innerText,
      contentBottom:s.querySelector('.content').getBoundingClientRect().bottom-s.getBoundingClientRect().top,
      footerTop:s.querySelector('.footer').getBoundingClientRect().top-s.getBoundingClientRect().top})),
      brokenImages:[...document.images].filter(i=>!i.complete||i.naturalWidth===0).map(i=>i.getAttribute('src'))})''')
    layout['overflow']=[p for p in layout['pages'] if p['contentBottom']>p['footerTop']-10]
    (QA/'layout.json').write_text(json.dumps(layout,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'pages':len(layout['pages']),'overflow':layout['overflow'],'broken_images':layout['brokenImages']},ensure_ascii=False))
    assert not layout['overflow'] and not layout['brokenImages']
    page.pdf(path=str(TMP/'head_chapter_revD.pdf'),prefer_css_page_size=True,print_background=True,display_header_footer=False,tagged=True)
    browser.close()

head=fitz.open(TMP/'head_chapter_revD.pdf')
electrical=fitz.open(ROOT/'output/pdf/uno_assembly_book_revB.pdf')
assert len(head)==26 and len(electrical)==36
book=fitz.open();book.insert_pdf(head);book.insert_pdf(electrical)
toc=[[1,'기구 Rev D / 제작 검토',1]]+[[2,p['code']+' '+p['title'],i] for i,p in enumerate(pages,1)]
bpages=json.loads((ROOT/'output/uno_revB/release_status.json').read_text(encoding='utf-8'))['pages']
toc += [[1,'회로·Uno Rev B / 기구 진행상태는 앞부분 우선',27]]+[[2,p['code']+' '+p['title'],i+26] for i,p in enumerate(bpages,1)]
book.set_toc(toc)
book.set_metadata({'title':'보유 부품 기반 초보자 조립 검토 Rev D','author':'CES2026 project',
    'subject':'실제 CAD 투영과 회로 / 프린터 전체 제작 보류','keywords':'FreeCAD, braille, Uno, assembly review'})
book.save(PDF,garbage=4,deflate=True)
book.close()
book=fitz.open(PDF)
assert len(book)==62
text='\n'.join(p.get_text() for p in book)
assert '\ufffd' not in text and '????' not in text
for s in ['175','87','54','169','제작 보류','ALL_OFF_ONLY','TS_K','IRF520']:
    assert s in text,s
for i,p in enumerate(book):
    assert p.get_text().strip(),i
    assert abs(p.rect.width-595.28)<1 and abs(p.rect.height-841.89)<1
    # Render the final PDF, not a preview of the source HTML.
    p.get_pixmap(matrix=fitz.Matrix(1.4,1.4),alpha=False).save(QA/f'page-{i+1:02}.png')
# Reopen independently for this comparison: insert_pdf retains source resource
# caches in this process. A fresh reader checks the actual files on disk.
comparison='''import fitz,sys
a=fitz.open(sys.argv[1]);b=fitz.open(sys.argv[2])
for i,p in enumerate(a):
 assert p.get_text()==b[i+26].get_text(),('text',i)
 assert p.get_pixmap().samples==b[i+26].get_pixmap().samples,('pixels',i)
print('36 electrical pages: text and pixels identical')
'''
subprocess.run([sys.executable,'-c',comparison,str(ROOT/'output/pdf/uno_assembly_book_revB.pdf'),str(PDF)],check=True)
for start in range(0,26,4):
    contact=Image.new('RGB',(1240,1760),'#ccd3d8')
    for j,i in enumerate(range(start,min(start+4,26))):
        im=Image.open(QA/f'page-{i+1:02}.png').convert('RGB');im.thumbnail((595,842))
        tile=Image.new('RGB',(620,880),'#ccd3d8');tile.paste(im,((620-im.width)//2,8))
        ImageDraw.Draw(tile).text((15,855),pages[i]['code'],fill='black')
        contact.paste(tile,((j%2)*620,(j//2)*880))
    contact.save(QA/f'pages-{start//4+1:02}.jpg',quality=94)
result={'pdf_pages':len(book),'mechanical_chapter_pages':26,'electrical_chapter_pages':36,
    'CAD_hidden_line_drawings':28,'dimensioned_plan':1,'layout':'passed',
    'final_pdf_rendered_pages':62,'electrical_36_pages_pixel_equivalence':'passed',
    'native_STEP_solids':169,'nominal_static_and_sampled_collisions':0,
    'physical_tests_performed':False,'printer_complete':False,
    'pdf_sha256':hashlib.sha256(PDF.read_bytes()).hexdigest(),
    'source_native_sha256':v['native_sha256'],'source_step_sha256':v['step_sha256']}
(QA/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
