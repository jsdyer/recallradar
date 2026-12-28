"""Exercise linked notice graphs against the actual built snapshot."""
from functools import partial
from http.server import ThreadingHTTPServer
import json
import os
import re
from threading import Thread
from playwright.sync_api import sync_playwright, expect
from vehicle_browser import ROOT, Quiet


def check_trends(page, base, snapshot):
    rows = snapshot['rows']
    latest = min(max(r['updated'][:7] for r in rows if r.get('url') and r.get('updated')),
                 (snapshot.get('retrievedAt') or snapshot['built'])[:7])
    year, month = map(int, latest.split('-'))
    end = month - 1
    if not end:
        year -= 1
        end = 12
    page.goto(base + '?group=issue&trend=Salmonella#trends')
    page.click('#refine > summary')
    page.wait_for_selector('#trend-label')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert page.locator('#trends').evaluate('el=>el.open')
    def matching(y, archived):
        return [r for r in rows if r.get('url') and (archived or not r.get('archived')) and
                r.get('updated', '')[:4] == str(y) and int(r['updated'][5:7]) <= end]
    def salmonella(y, archived=False):
        return [r for r in matching(y, archived) if 'Salmonella' in r['issue'].split(' - ')]
    if any(salmonella(y) for y in range(year-2,year+1)):
        assert page.input_value('#trend-label') == 'Salmonella'
        for i,y in enumerate(range(year-2,year+1)):
            hits = salmonella(y)
            cell = page.locator('.trend-years > div').nth(i)
            assert f'{len(hits):,} of {len(matching(y,False)):,}' in cell.inner_text()
            if hits:
                cell.locator('button').click()
                assert page.locator('#trend-records h3 a').evaluate_all('links=>links.map(a=>a.href)') == [r['url'] for r in hits[:12]]
        page.check('#archive')
        expect(page.locator('#trend-link')).to_have_attribute('href', re.compile('archived=1'))
        assert f'{len(salmonella(year,True)):,} of {len(matching(year,True)):,}' in page.inner_text('#trend-detail')
    page.check('#trend-steady')
    for text in page.locator('#trend-ranks strong').all_text_contents():
        a,b,c = [int(n.replace(',', '')) for n in text.split(' → ')]
        assert a < b < c or a > b > c
    page.uncheck('#trend-steady')
    page.select_option('#trend-group','category')
    page.locator('#trend-ranks button').first.click()
    label = page.input_value('#trend-label')
    page.locator('#trend-link').click()
    page.wait_for_selector('#trend-label')
    assert page.input_value('#trend-label') == label
    assert page.input_value('#trend-group') == 'category'
    page.select_option('#trend-period','annual')
    assert 'Jan–Dec' in page.inner_text('#trend-message')
    page.fill('#query','zzzznoresult')
    assert not page.is_visible('#trend-body')
    page.fill('#query','food')
    assert not page.is_visible('#trend-link')
    page.click('#reset')
    assert page.input_value('#trend-group') == 'issue'
    page.click('#refine > summary')
    page.select_option('#vehicle',index=1)
    assert '60-day' in page.inner_text('#trend-message')
    assert not page.is_visible('#trend-body')


def main():
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(Quiet, directory=ROOT/'dist'))
    Thread(target=server.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{server.server_port}/'
    snapshot = json.loads((ROOT/'dist/notices.json').read_text())
    rows = snapshot['rows']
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
            page.click('#refine > summary')
            page.check('#archive')
            expect(page.locator('#status')).to_have_text(f'{len(rows):,} matching notices')
            page.fill('#query','zzzznoresult')
            assert page.inner_text('#status') == '0 matching notices'
            check_trends(page, base, snapshot)
            assert not errors, errors
            page.close()
        page = browser.new_page(java_script_enabled=False)
        page.goto(base)
        page.click("#charts > summary")
        assert f'{len(current):,}' in page.inner_text('#chart-preview')
        browser.close()
    server.shutdown()


if __name__ == '__main__':
    main()
