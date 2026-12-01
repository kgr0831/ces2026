"""Check engineering invariants, source images, printed layout and PDF renders."""
from pathlib import Path
import csv
import hashlib
import json
import math
import fitz
from PIL import Image, ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
CAD=ROOT/'output/freecad/head_revC'
OUT=ROOT/'output/head_revC'
QA=ROOT/'tmp/qa_head_revC'
QA.mkdir(exist_ok=True)
PDF=ROOT/'output/pdf/head_assembly_review_revC.pdf'
r=json.loads((CAD/'review.json').read_text(encoding='utf-8'))
assert r['printer_complete'] is False and r['actual_measurements'] is False
assert r['purchase_new_components'] is False and r['hosted_api_used'] is False
assert r['stls_released'] is False and r['valid_shapes']
assert not any(CAD.rglob('*.stl'))
for key in ['static_overlaps','motion_overlaps','toggle_overlaps','insertion_overlaps','keepout_intersections']:
    assert r[key]==[],(key,r[key])
assert r['motion_pose_count']==60 and r['toggle_pose_count']==8
assert r['insertion_sample_count']==28
assert abs(min(p['surface_gap_mm'] for p in r['punch_pair_surface_gaps'])-.4)<1e-6
with (CAD/'point_coordinates.csv').open(encoding='utf-8-sig',newline='') as f:
    coords=list(csv.DictReader(f))
assert len(coords)==6
for p in coords:
    dot=int(p['dot']);sign=-1 if dot<=3 else 1
    assert float(p['cad_y'])==-float(p['read_y'])
    out=(sign*3.2,float(p['cad_y']))
    assert abs(math.hypot(float(p['pivot_x'])-out[0],float(p['pivot_y'])-out[1])-20)<1e-6
    assert abs(math.hypot(float(p['input_x'])-float(p['pivot_x']),float(p['input_y'])-float(p['pivot_y']))-40)<1e-6
assert r['stock_rod_cut_blanks_sum_mm']<=r['raw_rod_stock_mm']
assert len(r['counterbalance_contacts'])==16
for p in r['counterbalance_contacts']:
    assert p['gap_mm']<1e-5,p
    x,y,z=p['contact_xyz_mm']
    unit_y=-24 if p['unit']==1 else 24
    assert 6<=x<=17 and abs(y-unit_y)<=3+1e-5,p
    assert abs(z-p['expected_pad_z_mm'])<1e-5,p
assert r['open_state_self_hold_demonstrated'] is False
audit=json.loads((CAD/'saved_file_audit.json').read_text(encoding='utf-8'))
assert audit['native_actual_solids']==audit['step_solids']==42
assert audit['all_native_parts_single_solid'] is True
assert audit['native_sha256']==hashlib.sha256((CAD/'head_motion_review_revC.FCStd').read_bytes()).hexdigest()
assert audit['step_sha256']==hashlib.sha256((CAD/'head_motion_review_revC.step').read_bytes()).hexdigest()

# Reject a clipped or blank CAD screenshot. This does not assert physical truth.
for p in (CAD/'views').glob('*.png'):
    im=Image.open(p).convert('RGB')
    bb=ImageChops.difference(im,Image.new('RGB',im.size,'white')).getbbox()
    assert bb and bb[0]>=5 and bb[1]>=5 and bb[2]<=im.width-5 and bb[3]<=im.height-5,(p.name,bb)

with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe',headless=True)
    page=browser.new_page(viewport={'width':1200,'height':1000})
    page.goto((OUT/'head_assembly_review.html').as_uri())
    page.emulate_media(media='print');page.evaluate('document.fonts.ready')
    layout=page.evaluate('''()=>{
      const sheets=[...document.querySelectorAll('.sheet')];
      return {pages:sheets.map(s=>({id:s.id,title:s.querySelector('h1').innerText,
        contentBottom:s.querySelector('.content').getBoundingClientRect().bottom-s.getBoundingClientRect().top,
        footerTop:s.querySelector('.footer').getBoundingClientRect().top-s.getBoundingClientRect().top})),
        brokenImages:[...document.images].filter(i=>!i.complete||i.naturalWidth===0).map(i=>i.getAttribute('src'))};
    }''')
    layout['overflow']=[p for p in layout['pages'] if p['contentBottom']>p['footerTop']-10]
    (QA/'layout.json').write_text(json.dumps(layout,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'pages':len(layout['pages']),'overflow':layout['overflow'],'broken_images':layout['brokenImages']},ensure_ascii=False))
    assert not layout['overflow'] and not layout['brokenImages']
    page.pdf(path=str(PDF),prefer_css_page_size=True,print_background=True,display_header_footer=False,tagged=True)
    browser.close()

doc=fitz.open(PDF)
pages=json.loads((OUT/'pages.json').read_text(encoding='utf-8'))
assert len(doc)==len(pages)==12
doc.set_toc([[1,p['code']+' '+p['title'],i] for i,p in enumerate(pages,1)])
doc.saveIncr()
for i,p in enumerate(doc):
    p.get_pixmap(matrix=fitz.Matrix(1.4,1.4),alpha=False).save(QA/f'page-{i+1:02}.png')
text='\n'.join(p.get_text() for p in doc)
assert '\ufffd' not in text and all(s in text for s in ['제작 보류','396mm','50%','IRF520'])
for start in range(0,len(doc),4):
    contact=Image.new('RGB',(1240,1760),'#ccd3d8')
    for j,i in enumerate(range(start,start+4)):
        im=Image.open(QA/f'page-{i+1:02}.png').convert('RGB');im.thumbnail((595,842))
        tile=Image.new('RGB',(620,880),'#ccd3d8');tile.paste(im,((620-im.width)//2,8))
        ImageDraw.Draw(tile).text((15,855),pages[i]['code'],fill='black')
        contact.paste(tile,((j%2)*620,(j//2)*880))
    contact.save(QA/f'contact-{start//4+1:02}.jpg',quality=93)
result={'pdf_pages':len(doc),'cad_views':len(list((CAD/'views').glob('*.png'))),
    'static_overlap_count':0,'punch_poses':60,'toggle_poses':8,'insertion_positions':28,
    'counterbalance_nominal_contact_checks':16,'layout':'passed','physical_build_verified':False,
    'independent_native_and_STEP_reopen':'passed;42solids, six measured BRep tip coordinates',
    'printer_complete':False,'pdf_sha256':hashlib.sha256(PDF.read_bytes()).hexdigest()}
(QA/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
