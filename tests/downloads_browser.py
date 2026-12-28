"""Check actual notice downloads, late filters and safe handling of failed responses."""
from functools import partial
from http.server import ThreadingHTTPServer
import json
import os
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
from vehicle_browser import ROOT, Quiet


def canada(page, base, files):
    rows = json.loads((ROOT / 'dist/notices.json').read_bytes())['rows']
    active = sum(not row.get('archived') for row in rows)
    page.goto(base)
    status = page.locator('#status')
    expect(status).to_have_text(f'{active:,} matching notices')
    assert page.locator('#query').bounding_box()['y'] < 360
    assert page.locator('#items .card').first.bounding_box()['y'] < 650
    assert not page.locator('#charts').evaluate('el=>el.open')
    assert not page.is_visible('#issuer')
    page.fill('#query','zzzxnotfound')
    page.press('#query', 'Enter')
    expect(status).to_have_text('0 matching notices')
    assert page.get_by_text('Search archived notices too',exact=True).is_visible()
    assert 'zzzxnotfound' not in page.url
    page.click('#reset')
    expect(status).to_have_text(f'{active:,} matching notices')
    page.click('#next')
    expect(page.locator('#page')).to_contain_text('Page 2')
    page.click('#back')
    assert 'current.json.gz' in files
    assert not {'archived.json.gz', 'notices.json.gz', 'notices.json'}.intersection(files)
    page.route('**/archived.json.gz*', lambda route: route.fulfill(body=b'wrong edition'))
    page.click('#refine > summary')
    page.click('#archive')
    expect(status).to_contain_text('Only current notices shown')
    assert not page.is_checked('#archive')
    page.unroute('**/archived.json.gz*')
    page.check('#archive')
    expect(status).to_have_text(f'{len(rows):,} matching notices')
    assert page.locator('#items h3 a').all_text_contents() == [r['title'] for r in rows[:24]]
    page.uncheck('#archive')
    page.check('#archive')
    assert files.count('archived.json.gz') == 2
    files.clear()
    page.reload()
    expect(status).to_have_text(f'{len(rows):,} matching notices')
    assert 'notices.json.gz' in files and 'current.json.gz' not in files
    page.goto(base)
    expect(status).to_have_text(f'{active:,} matching notices')
    page.fill('#query', 'Salmonella')
    page.click('#save')
    expect(page.locator('#watch-status')).to_contain_text('Started a comparison')
    saved = page.evaluate("JSON.parse(localStorage.getItem('coolcode:recallradar:watch-check:v1')).ids")
    assert saved == [r['id'] for r in rows]


def products(page, base, files):
    rows = json.loads((ROOT / 'dist/us/data/notices.json').read_bytes())['rows']
    page.goto(base + 'us/')
    status = page.locator('#notice-count')
    expect(status).to_contain_text(f'{len(rows):,} matching notices')
    assert 'recent.json' in files and not {'notices.json.gz', 'notices.json', 'reports.json'}.intersection(files)
    for i in range(3):
        page.click('#next')
        expect(page.locator('#page')).to_contain_text(f'Page {i+2} of')
        assert page.locator('#results h3').first.inner_text() == rows[(i+1)*10]['title']
        assert files.count('notices.json.gz') == int(i == 2)
    year = rows[-1]['date'][:4]
    selected = [r for r in rows if r['date'].startswith(year)]
    page.select_option('#year', year)
    expect(status).to_contain_text(f'{len(selected):,} matching notice')
    assert files.count('notices.json.gz') == 1
    page.reload()
    expect(status).to_contain_text(f'{len(rows):,} matching notices')
    page.route('**/data/notices.json*', lambda route: route.fulfill(status=503))
    page.fill('#term', 'KH158')
    expect(status).to_contain_text('full notice list could not load')
    expect(page.locator('#results article')).to_have_count(0)
    page.unroute('**/data/notices.json*')
    page.press('#term', 'Enter')
    expect(page.locator('#results article').first).to_contain_text('KH158')
    page.select_option('#kind','Warning')
    assert all('Safety warning' in t for t in page.locator('#results .meta').all_text_contents())


if __name__ == '__main__':
    with ThreadingHTTPServer(('127.0.0.1', 0), partial(Quiet, directory=ROOT / 'dist')) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
            for test in (canada, products):
                files, errors = [], []
                page = browser.new_page()
                page.on('request', lambda req: files.append(urlsplit(req.url).path.split('/')[-1]))
                page.on('pageerror', lambda err: errors.append(str(err)))
                test(page, f'http://127.0.0.1:{server.server_port}/', files)
                assert not errors, errors
                page.close()
            browser.close()
        server.shutdown()
