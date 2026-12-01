"""Local strict-CSP browser check of the offline translation modules."""
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from threading import Thread
from playwright.sync_api import sync_playwright
import json

ROOT=Path(__file__).resolve().parents[1]
SCRIPT="""import {translateKorean,parseDirectBraille} from '/braille-studio/src/core/translation.mjs';
try {
 const a=await translateKorean('\\uc548\\ub155\\ud558\\uc138\\uc694');
 const b=parseDirectBraille('01 15 3F');
 const result={ok:a.unicode==='\\u2823\\u2812\\u2809\\u283b\\u281a\\u2820\\u281d\\u282c',cells:a.cells,direct:b.cells,profile:a.profile};
 console.log('BRAILLE_PROBE:'+JSON.stringify(result));
} catch(e) {console.log('BRAILLE_PROBE:'+JSON.stringify({ok:false,error:String(e)}));}
"""
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path=='/':
            content=b'<!doctype html><meta charset="utf-8"><script type="module" src="/probe.mjs"></script>';mime='text/html'
        elif self.path=='/probe.mjs':content=SCRIPT.encode();mime='text/javascript'
        elif self.path in ['/braille-studio/src/core/translation.mjs','/braille-studio/vendor/liblouis/engine.mjs','/braille-studio/vendor/liblouis/tables.mjs']:
            content=(ROOT/self.path[1:]).read_bytes();mime='text/javascript'
        else:self.send_error(404);return
        self.send_response(200);self.send_header('Content-Type',mime)
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'self'; connect-src 'self'")
        self.end_headers();self.wfile.write(content)
    def log_message(self,*args):pass

server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
thread=Thread(target=server.serve_forever,daemon=True);thread.start()
try:
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe',headless=True)
        page=browser.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        # Console events avoid Playwright's string predicate eval under strict CSP.
        with page.expect_console_message(predicate=lambda m:m.text.startswith('BRAILLE_PROBE:'),timeout=15000) as event:
            page.goto('http://127.0.0.1:'+str(server.server_port))
        result=json.loads(event.value.text.split(':',1)[1]);result['page_errors']=errors;result['CSP_unsafe_eval']=False
        print(json.dumps(result,ensure_ascii=False));assert result['ok'] and not errors
        (ROOT/'tools/translation_probe/browser-result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        browser.close()
finally:
    server.shutdown();server.server_close();thread.join(2)
