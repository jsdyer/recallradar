"""Exercise linked notice graphs against the actual built snapshot."""
from functools import partial
from http.server import ThreadingHTTPServer
import json
import os
from threading import Thread
from playwright.sync_api import sync_playwright
from vehicle_browser import ROOT, Quiet


def main():
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(Quiet, directory=ROOT/'dist'))
    Thread(target=server.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{server.server_port}/'
    rows = json.loads((ROOT/'dist/notices.json').read_text())['rows']
    current = [r for r in rows if not r.get('archived')]
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'))
        for width in (320, 1280):
            page = browser.new_page(viewport={'width':width, 'height':800})
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.goto(base + '#charts')
            page.wait_for_selector('#timeline button')
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            assert page.inner_text('#chart-total') == f'{len(current):,} matching notices'
            year = max(r['updated'][:4] for r in current)
            page.locator('#period-' + year).press('Enter')
            assert page.locator('#timeline button').count() == 12
            month = max(r['updated'][5:7] for r in current if r['updated'].startswith(year))
            page.click('#period-' + month)
            subset = [r for r in current if r['updated'].startswith(year+'-'+month)]
            assert page.inner_text('#status') == f'{len(subset):,} matching notices'
            if page.is_visible('#more-labels'):
                before = page.locator('#label-bars button').count()
                page.click('#more-labels')
                assert page.locator('#label-bars button').count() > before
            page.select_option('#breakdown','org')
            page.locator('#label-bars button').first.press('Enter')
            org = next(r['org'] for r in subset if r['title'] == page.locator('#items h3 a').first.inner_text())
            selected = [r for r in subset if r['org']==org]
            assert page.inner_text('#status') == f'{len(selected):,} matching notices'
            assert page.locator('#items h3 a').all_text_contents() == [r['title'] for r in selected[:24]]
            page.click('#clear-chart')
            page.click('#undated')
            assert page.inner_text('#status') == f"{sum(not r['updated'] for r in current):,} matching notices"
            page.click('#reset')
            page.check('#archive')
            assert page.inner_text('#status') == f'{len(rows):,} matching notices'
            page.fill('#query','zzzznoresult')
            assert page.inner_text('#status') == '0 matching notices'
            assert not errors, errors
            page.close()
        page = browser.new_page(java_script_enabled=False)
        page.goto(base)
        assert f'{len(current):,}' in page.inner_text('#chart-preview')
        browser.close()
    server.shutdown()


if __name__ == '__main__':
    main()
