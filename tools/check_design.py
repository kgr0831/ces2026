from pathlib import Path
import json
import fitz
from PIL import Image, ImageOps, ImageDraw
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
QA=ROOT/'tmp/qa'
QA.mkdir(parents=True,exist_ok=True)
PDF=ROOT/'output/pdf/assembly_manual.pdf'
PDF.parent.mkdir(parents=True,exist_ok=True)

with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe',headless=True)
    page=browser.new_page(viewport={'width':1300,'height':1000})
    page.goto((ROOT/'output/design/assembly_manual.html').as_uri())
    page.emulate_media(media='print')
    page.evaluate('document.fonts.ready')
    audit=page.evaluate('''() => {
      const layout=[...document.querySelectorAll('.sheet')].map(s=>({page:s.id,title:s.querySelector('h1').innerText,bottom:s.querySelector('.content').getBoundingClientRect().bottom-s.getBoundingClientRect().top,footer:s.querySelector('.footer').getBoundingClientRect().top-s.getBoundingClientRect().top,overflow:s.querySelector('.content').getBoundingClientRect().bottom>s.querySelector('.footer').getBoundingClientRect().top-8}));
      const svg=[];
      for(const t of document.querySelectorAll('svg text')){
        const box=t.getBBox(), root=t.ownerSVGElement, v=root.viewBox.baseVal;
        if(box.x < -1 || box.y < -1 || box.x+box.width>v.width+1 || box.y+box.height>v.height+1) svg.push({page:t.closest('.sheet').id,text:t.textContent,x:box.x,y:box.y,width:box.width,height:box.height,viewBox:[v.width,v.height]});
      }
      return {layout,svg};
    }''')
    (QA/'layout.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
    bad=[x for x in audit['layout'] if x['overflow']]
    print(json.dumps({'pages':len(audit['layout']),'page_overflows':bad,'svg_overflows':audit['svg']},ensure_ascii=False))
    if bad or audit['svg']: raise RuntimeError('Fix layout before PDF generation')
    page.pdf(path=str(PDF),prefer_css_page_size=True,print_background=True,display_header_footer=False)
    browser.close()

doc=fitz.open(PDF)
assert len(doc)==len(audit['layout']), (len(doc),len(audit['layout']))
text='\n'.join(p.get_text() for p in doc)
for expected in ['188,610','199,500','10,890','HOME CONFIRM','734.868','135']:
    assert expected in text, expected
assert '\ufffd' not in text
print(json.dumps({'pdf_pages':len(doc),'pdf_bytes':PDF.stat().st_size,'text_chars':len(text)},ensure_ascii=False))
for i,p in enumerate(doc):
    p.get_pixmap(matrix=fitz.Matrix(1.4,1.4),alpha=False).save(QA/f'page-{i+1:02}.png')
for start in range(0,len(doc),4):
    thumbs=[]
    for i in range(start,min(start+4,len(doc))):
        im=Image.open(QA/f'page-{i+1:02}.png').convert('RGB')
        im.thumbnail((595,842))
        canvas=Image.new('RGB',(620,880),'#cdd3d8')
        canvas.paste(im,((620-im.width)//2,10))
        ImageDraw.Draw(canvas).text((15,855),f'PAGE {i+1}',fill='black')
        thumbs.append(canvas)
    sheet=Image.new('RGB',(1240,1760),'#cdd3d8')
    for j,im in enumerate(thumbs):sheet.paste(im,((j%2)*620,(j//2)*880))
    sheet.save(QA/f'contact-{start//4+1:02}.jpg',quality=90)
(QA/'verification.json').write_text(json.dumps({'pdf_pages':len(doc),'page_overflow_count':0,'svg_overflow_count':0,'text_chars':len(text),'rendered_pages':len(doc),'checks':'DOM bounds; SVG text bounds; PDF page count; selected technical values; replacement glyph scan; PNG rendering'},ensure_ascii=False,indent=2),encoding='utf-8')
