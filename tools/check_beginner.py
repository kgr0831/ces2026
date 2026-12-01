from pathlib import Path
import json,csv,re,hashlib
import fitz
from PIL import Image,ImageDraw
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/beginner'
QA=ROOT/'tmp/qa_beginner'
QA.mkdir(parents=True,exist_ok=True)
PDF=ROOT/'output/pdf/beginner_assembly_manual.pdf'

with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe',headless=True)
    p=b.new_page(viewport={'width':1350,'height':1000})
    p.goto((OUT/'beginner_assembly_manual.html').as_uri())
    p.emulate_media(media='print');p.evaluate('document.fonts.ready')
    report=p.evaluate('''()=>{
      const pages=[...document.querySelectorAll('.sheet')];
      const layout=pages.map(s=>({id:s.id,title:s.querySelector('h1').innerText,bottom:s.querySelector('.content').getBoundingClientRect().bottom-s.getBoundingClientRect().top,footer:s.querySelector('.footer').getBoundingClientRect().top-s.getBoundingClientRect().top}));
      const bounds=[], overlaps=[];
      for(const svg of document.querySelectorAll('svg')){
        const v=svg.viewBox.baseVal, texts=[...svg.querySelectorAll('text')];
        for(const t of texts){const a=t.getBBox();if(a.x < -1 || a.y < -1 || a.x+a.width>v.width+1 || a.y+a.height>v.height+1)bounds.push({id:svg.closest('.sheet').id,text:t.textContent,box:[a.x,a.y,a.width,a.height],view:[v.width,v.height]});}
        for(let i=0;i<texts.length;i++)for(let j=i+1;j<texts.length;j++){
          let a=texts[i].getBBox(),c=texts[j].getBBox();let w=Math.min(a.x+a.width,c.x+c.width)-Math.max(a.x,c.x),h=Math.min(a.y+a.height,c.y+c.height)-Math.max(a.y,c.y);
          if(w>2 && h>2)overlaps.push({id:svg.closest('.sheet').id,a:texts[i].textContent,b:texts[j].textContent,w,h});
        }
      }
      const ids=pages.map(s=>s.id), missing=[...document.querySelectorAll('a[href^="#"]')].filter(a=>!ids.includes(a.getAttribute('href').slice(1))).map(a=>a.getAttribute('href'));
      return {pages:layout,overflow:layout.filter(a=>a.bottom>a.footer-10),svg_bounds:bounds,svg_text_overlaps:overlaps,unique_ids:new Set(ids).size===ids.length,missing_links:missing};
    }''')
    (QA/'layout.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    errors={k:v for k,v in report.items() if k!='pages' and v not in [[],True]}
    print(json.dumps({'page_count':len(report['pages']),'errors':errors},ensure_ascii=False))
    if errors:raise RuntimeError('Layout correction required')
    p.pdf(path=str(PDF),prefer_css_page_size=True,print_background=True,display_header_footer=False,tagged=True)
    b.close()

doc=fitz.open(PDF)
assert len(doc)==len(report['pages'])
toc=[[1,x['title'],i] for i,x in enumerate(report['pages'],1)]
doc.set_toc(toc)
doc.saveIncr()
text='\n'.join(x.get_text() for x in doc)
assert '\ufffd' not in text
assert '{{CONTENTS}}' not in text
for x in ['ALL_OFF_ONLY','Q1A','Q1B','Q1C','Q1D','HOME CONFIRM','A2','A3']:
    assert x in text,x
with (OUT/'steps.csv').open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
assert len(rows)==len(doc) and len({r['step_id'] for r in rows})==len(rows)
code=(OUT/'software/ALL_OFF_ONLY/ALL_OFF_ONLY.ino').read_text(encoding='utf-8')
assert re.search(r'OUTPUT_PINS\[\] = \{2,3,4,5,6,7,8,9,10,11,A2,A3\}',code)
assert not re.search(r'digitalWrite\s*\([^)]*HIGH',code)
assert not re.search(r'analogWrite\s*\(',code)
for i,page in enumerate(doc):page.get_pixmap(matrix=fitz.Matrix(1.4,1.4),alpha=False).save(QA/f'page-{i+1:02}.png')
for start in range(0,len(doc),4):
    sheet=Image.new('RGB',(1240,1760),'#cdd3d8')
    for j,i in enumerate(range(start,min(start+4,len(doc)))):
        im=Image.open(QA/f'page-{i+1:02}.png').convert('RGB');im.thumbnail((595,842))
        tile=Image.new('RGB',(620,880),'#cdd3d8');tile.paste(im,((620-im.width)//2,10));ImageDraw.Draw(tile).text((15,855),f'PAGE {i+1}',fill='black')
        sheet.paste(tile,((j%2)*620,(j//2)*880))
    sheet.save(QA/f'contact-{start//4+1:02}.jpg',quality=91)
verification={'pdf_pages':len(doc),'drawings':len(list((OUT/'drawings').glob('*.svg'))),'layout_checks':'passed','pdf_bookmarks':len(doc.get_toc()),'step_ids':'unique','record_count':len(rows),'all_off_pins_static_check':'passed','arduino_compilation':'not performed; verify on actual board before upload','physical_hardware_test':'not performed','rendered_page_count':len(doc),'pdf_sha256':hashlib.sha256(PDF.read_bytes()).hexdigest()}
(QA/'verification.json').write_text(json.dumps(verification,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(verification,ensure_ascii=False))
