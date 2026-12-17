"""Verify VIN privacy, offline example, disclosure lookup and search at two widths."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
import json
from playwright.sync_api import expect
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main():
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(Quiet, directory=ROOT/'dist'))
    Thread(target=server.serve_forever, daemon=True).start()
    url = f'http://127.0.0.1:{server.server_port}'
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'))
        for width in (390, 1280):
            context = browser.new_context(viewport={'width':width, 'height':850})
            page = context.new_page()
            requests = []
            page.on('request', lambda req: requests.append(req.url))
            page.goto(url+'/')
            # Read the source shard independently, outside the generated index.
            root = ROOT/'dist/vehicle-history/data'
            makes = json.loads((root/'index.json').read_text())['makes']
            honda = next(m for m in makes if m['make'] == 'HONDA')
            records = json.loads((root/honda['file']).read_text())
            count = sum(['CIVIC','2019'] in row['variants'] for row in records)
            assert count > 0
            page.fill('#query', 'Ford F150')
            expect(page.locator('#vehicle-result a')).to_contain_text('FORD F-150')
            initial = page.locator('#status').inner_text()
            page.fill('#query', 'Ford F-150')
            assert page.locator('#status').inner_text() == initial
            page.fill('#query', '2019 Honda Civic')
            expect(page.locator('#vehicle-result a')).to_contain_text(f'2019 HONDA CIVIC · {count} archive record')
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.click('#vehicle-result a')
            expect(page.locator('#status')).to_contain_text(f'{count} matching records')
            assert page.locator('#year').input_value() == '2019'
            assert page.locator('#exact').is_checked()
            expect(page.locator('#results article').first).to_contain_text('CIVIC 2019')
            page.goto(url+'/vehicle-history/', wait_until='domcontentloaded')
            page.click('#sample')
            page.wait_for_function("document.querySelector('#decode-status').textContent.includes('BMW') && document.querySelector('#status').textContent.includes('11 matching records')")
            page.wait_for_function("document.querySelector('#oem a').href.includes('bmw.ca')")
            raw = '5UXWX7C56BA012345'
            page.fill('#vin', raw)
            page.fill('#vin-year','2011')
            context.set_offline(True)
            page.click('#local')
            page.wait_for_function("document.querySelector('#make').value === 'BMW'")
            assert '11 matching records' in page.locator('#status').inner_text()
            assert 'www.bmw.ca' in page.locator('#oem a').get_attribute('href')
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            assert not any('vpic.nhtsa' in u for u in requests)
            page.fill('#vin-year', '1981')
            page.click('#local')
            assert 'No saved pattern' in page.locator('#decode-status').inner_text()
            assert page.locator('#make').input_value() == ''
            assert not any('vpic.nhtsa' in u for u in requests)
            context.set_offline(False)
            page.click('#sample')
            page.fill('#vin', raw)
            page.route('https://vpic.nhtsa.dot.gov/**', lambda route: route.abort())
            page.click('#decode')
            page.wait_for_function("document.querySelector('#decode-status').textContent.includes('unavailable')")
            remote = [u for u in requests if 'vpic.nhtsa' in u]
            assert remote == ['https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValues/5UXWX7C5*B?format=json&modelyear=2011'], remote
            assert all(raw not in u and '012345' not in u for u in requests)
            assert raw not in page.url and page.evaluate('localStorage.length + sessionStorage.length') == 0
            page.goto(url+'/?issuer=CFIA')
            page.locator('#items > *').first.wait_for()
            assert page.locator('#issuer').input_value() == 'CFIA'
            context.set_offline(False)
            page.goto(url+'/vehicle-history/')
            page.wait_for_selector('#decode:not([disabled])')
            page.route('https://vpic.nhtsa.dot.gov/**',lambda route:route.fulfill(json={'Results':[{'ErrorCode':'6','Make':'BMW','Model':'X3','ModelYear':'2011'}]}))
            page.fill('#vin',raw)
            page.fill('#vin-year','')
            page.click('#decode')
            page.wait_for_selector('#confirm-year')
            assert '1981 or 2011' in page.locator('#decode-status').inner_text()
            assert page.locator('#make').input_value()==''
            page.click('#confirm-year')
            assert page.locator('#year').input_value()=='2011'
            page.goto(url+'/car-seats/?model=56100-NA-01&made=2024-07')
            page.wait_for_function("document.querySelector('#matches').textContent.includes('exact day')")
            page.fill('#seat-model','36812449C')
            page.fill('#seat-date','2025-06-30')
            page.click('#seat-lookup button')
            assert page.locator('#matches article').count()==3
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            page.goto(url+'/vehicle-history/?make=MOTOMASTER&year=1978')
            page.get_by_role('heading', name='Transport Canada 197801T', exact=False).wait_for()
            assert page.locator('#model').input_value()==''
            assert 'SAFETY-99 E78-14' in page.locator('#results').inner_text()
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            context.close()
        browser.close()
    server.shutdown()
    print('Verified local and opt-in VIN flows at mobile and desktop widths')


if __name__ == '__main__':
    main()
