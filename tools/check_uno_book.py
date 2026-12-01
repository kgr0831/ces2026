"""Meaningful checks: circuit consistency, CAD status, page fit, PDF rendering."""
from pathlib import Path
import csv
import hashlib
import json
import re
import fitz
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/uno_revB'
QA=ROOT/'tmp/qa_uno_revB'
QA.mkdir(parents=True,exist_ok=True)
PDF=ROOT/'output/pdf/uno_assembly_book_revB.pdf'
release=json.loads((OUT/'release_status.json').read_text(encoding='utf-8'))
assert release['purchase_new_components'] is False
assert release['assembly_complete'] is False
assert release['circuit_released_for_actuation'] is False
cad=release['cad_validation']
assert cad['valid_shapes'] and not cad['unintended_intersections_mm3']
with (OUT/'wiring_revB.csv').open(encoding='utf-8-sig',newline='') as f:
    rows=list(csv.DictReader(f))
ids={r['id']:r for r in rows}
assert len(ids)==len(rows)
for n in range(1,7):
    assert ids[f'Q{n}-S']['from']==f'UNO.D{n+1}'
    assert ids[f'Q{n}-S']['to']==f'Q{n}.SIG'
    assert ids[f'Q{n}-DK']['net']=='+12V'
    assert ids[f'Q{n}-DA']['net']==f'SWITCHED_{n}'
    assert ids[f'Q{n}-R1']['net']==f'SIG_{n}'
    assert ids[f'Q{n}-R2']['net']=='GND'
assert ids['P07']['to']=='ULN.+' and ids['P07']['net']=='+5V_MOTOR'
assert not any(r['to']=='UNO.5V' or r['from']=='UNO.5V' for r in rows)
for i in range(1,5):
    assert ids[f'M{i}']['from']==f'UNO.D{i+7}'
code=(OUT/'software/ALL_OFF_ONLY/ALL_OFF_ONLY.ino').read_text(encoding='utf-8')
assert not re.search(r'digitalWrite\s*\([^)]*HIGH',code)
assert not re.search(r'analogWrite\s*\(',code)

with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe',headless=True)
    page=browser.new_page(viewport={'width':1200,'height':1000})
    page.goto((OUT/'uno_assembly_book.html').as_uri())
    page.emulate_media(media='print')
    page.evaluate('document.fonts.ready')
    report=page.evaluate('''()=>{
      const sheets=[...document.querySelectorAll('.sheet')];
      const pages=sheets.map(s=>({id:s.id,title:s.querySelector('h1').innerText,
        contentBottom:s.querySelector('.content').getBoundingClientRect().bottom-s.getBoundingClientRect().top,
        footerTop:s.querySelector('.footer').getBoundingClientRect().top-s.getBoundingClientRect().top}));
      let bounds=[],overlaps=[];
      for(const svg of document.querySelectorAll('svg')){
        const v=svg.viewBox.baseVal,ts=[...svg.querySelectorAll('text')];
        for(const t of ts){const a=t.getBBox();if(a.x < -1 || a.y < -1 || a.x+a.width>v.width+1 || a.y+a.height>v.height+1)bounds.push({page:svg.closest('.sheet').id,text:t.textContent,box:[a.x,a.y,a.width,a.height]});}
        for(let i=0;i<ts.length;i++)for(let j=i+1;j<ts.length;j++){
          const a=ts[i].getBoundingClientRect(),b=ts[j].getBoundingClientRect();
          const w=Math.min(a.right,b.right)-Math.max(a.left,b.left),h=Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top);
          if(w>3&&h>3)overlaps.push({page:svg.closest('.sheet').id,a:ts[i].textContent,b:ts[j].textContent,w,h});
        }
      }
      return {pages,overflow:pages.filter(p=>p.contentBottom>p.footerTop-10),svg_bounds:bounds,svg_text_overlaps:overlaps,
        images:[...document.images].map(i=>({src:i.getAttribute('src'),loaded:i.complete&&i.naturalWidth>0}))};
    }''')
    (QA/'layout.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    errors={k:v for k,v in report.items() if k in ['overflow','svg_bounds','svg_text_overlaps'] and v}
    errors['missing_images']=[x for x in report['images'] if not x['loaded']]
    errors={k:v for k,v in errors.items() if v}
    print(json.dumps({'pages':len(report['pages']),'layout_errors':errors},ensure_ascii=False))
    if errors:
        raise RuntimeError('Correct layout before PDF generation')
    page.pdf(path=str(PDF),prefer_css_page_size=True,print_background=True,display_header_footer=False,tagged=True)
    browser.close()

doc=fitz.open(PDF)
assert len(doc)==len(release['pages'])
doc.set_toc([[1,p['code']+' '+p['title'],i] for i,p in enumerate(release['pages'],1)])
doc.saveIncr()
for i,p in enumerate(doc):
    p.get_pixmap(matrix=fitz.Matrix(1.35,1.35),alpha=False).save(QA/f'page-{i+1:02}.png')
text='\n'.join(p.get_text() for p in doc)
assert '\ufffd' not in text
assert all(x in text for x in ['IRF520','ALL_OFF_ONLY','100 mm','VCC','SRS'])
for start in range(0,len(doc),4):
    sheet=Image.new('RGB',(1240,1760),'#ccd3d8')
    for j,i in enumerate(range(start,min(start+4,len(doc)))):
        im=Image.open(QA/f'page-{i+1:02}.png').convert('RGB');im.thumbnail((595,842))
        tile=Image.new('RGB',(620,880),'#ccd3d8');tile.paste(im,((620-im.width)//2,8))
        ImageDraw.Draw(tile).text((15,855),f'PAGE {i+1} / STEP {release["pages"][i]["code"]}',fill='black')
        sheet.paste(tile,((j%2)*620,(j//2)*880))
    sheet.save(QA/f'contact-{start//4+1:02}.jpg',quality=92)
# Verify the PDF really preserves the 100mm print calibration line width.
template_page=doc[22]
target=100*72/25.4
lines=[]
for drawing in template_page.get_drawings():
    for item in drawing['items']:
        if item[0]=='l':
            p,q=item[1],item[2]
            if abs(p.y-q.y)<.05 and abs(abs(q.x-p.x)-target)<.2:
                lines.append(abs(q.x-p.x))
assert lines,'PDF 100mm line missing or scaled'
base_rectangles=[d['rect'] for d in template_page.get_drawings()
    if abs(d['rect'].width-100*72/25.4)<.2 and abs(d['rect'].height-80*72/25.4)<.2]
assert base_rectangles,'PDF base rectangle is not 100x80mm'
result={'pdf_pages':len(doc),'cad_renders':len(list((ROOT/'output/freecad/uno_revB/views').glob('*.png'))),
        'wiring_rows':len(rows),'layout':'pass','cad_valid_shapes':True,'modeled_intersections':0,
        'pdf_100mm_line_pt':lines,'firmware_check':'static all-off only; AVR compilation and upload not performed',
        'pdf_base_rectangle_mm':[base_rectangles[0].width*25.4/72,base_rectangles[0].height*25.4/72],
        'physical_hardware_test':'not performed','printer_complete':False,
        'pdf_sha256':hashlib.sha256(PDF.read_bytes()).hexdigest()}
(QA/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
