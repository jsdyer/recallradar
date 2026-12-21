"""Check photo scan, local OCR, limited coverage and mobile reflow on the built page."""
import base64
from functools import partial
from http.server import ThreadingHTTPServer
import os
from threading import Thread
from playwright.sync_api import sync_playwright, expect
from vehicle_browser import ROOT, Quiet

def image(page, bits):
    data = page.evaluate("""bits=>{
      const c=document.createElement('canvas');
      c.width=bits?bits.length*5:680;c.height=120;
      const ctx=c.getContext('2d');
      ctx.fillStyle='white'; ctx.fillRect(0,0,c.width,c.height);ctx.fillStyle='black';
      if(bits) bits.split('').forEach((b,i)=>{if(b==='1')ctx.fillRect(5*i,0,5,120)});
      else{ctx.font='bold 70px sans-serif';ctx.fillText('123456789',80,86)}
      return c.toDataURL().split(',')[1];
    }""", bits)
    return dict(name="label.png",mimeType="image/png",buffer=base64.b64decode(data))

def main():
    server=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=ROOT/'dist'))
    Thread(target=server.serve_forever,daemon=True).start()
    base=f'http://127.0.0.1:{server.server_port}/'
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        for width in [1280,320]:
            page=browser.new_page(viewport={"width":width,"height":875},color_scheme="light" if width>500 else "dark")
            requests=[]; errors=[]
            page.on('pageerror', lambda error:errors.append(str(error)))
            page.on('request',lambda request:requests.append((request.url,request.method)))
            page.goto(base+'food/')
            expect(page.locator('#submit')).to_be_enabled()
            expect(page.locator('#cards article')).to_have_count(2)
            if 'FOOD_PREVIEW' in os.environ:page.screenshot(path=f'.cache/food{width}.png',full_page=True)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.get_by_role("button",name="0512L/THA").click()
            assert "Text appears" in page.locator('#cards article').last.inner_text()
            page.locator('#photo').set_input_files(image(page,'00000000010100100110001001010000100011010001101010011101010111010011100101011100111010010010001110010101000000000'))
            expect(page.locator('#number')).to_have_value('5283000904980')
            expect(page.locator('#cards article')).to_have_count(0)
            if width>500:
                page.locator('#lens input').set_input_files(image(page,None))
                page.get_by_role('button',name='Read selected text').click()
                expect(page.locator('#lot')).to_have_value('123456789',timeout=60000)
                expect(page.locator('#confirm')).to_be_visible()
                assert not page.locator('#cards article').count()
            page.fill('#lot','0907L/THA')
            page.fill('#date','2026 JL08')
            page.click('#submit')
            expect(page.locator('#cards article')).to_have_count(2)
            assert "Text appears" in page.locator('#cards article').first.inner_text()
            assert "Exact text not found" in page.locator('#cards article').last.inner_text()
            page.fill('#number','5283000904981')
            page.click('#submit')
            expect(page.locator('#error')).to_be_visible()
            expect(page.locator('#cards article')).to_have_count(0)
            page.fill('#number','96385074')
            page.click('#submit')
            assert 'No matching barcode' in page.inner_text('#result-title')
            page.fill('#name','Aoun')
            assert page.locator('#items-food article').count()>=2
            page.locator('#items-food .load').first.click()
            assert page.input_value('#lot')==''
            assert page.input_value('#number')
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.click('#clear')
            assert page.input_value('#number')==''
            assert page.url==base+'food/'
            assert all(url.startswith(base) and method=='GET' and '?' not in url for url,method in requests),requests
            assert not errors,errors
            page.close()
        browser.close()
    server.shutdown()

if __name__=='__main__':main()
