"""Exercise the first mobile result, public record IDs and return to private results."""
from functools import partial
from http.server import ThreadingHTTPServer
import json
import os
from threading import Thread
from playwright.sync_api import sync_playwright, expect
from vehicle_browser import ROOT, Quiet


def bottom(locator):
    box = locator.bounding_box()
    return box['y'] + box['height']


def check(browser, base, snapshot, width):
    page = browser.new_page(viewport={'width': width, 'height': 844})
    requests, errors = [], []
    page.on('request', lambda request: requests.append(request.url))
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(base)
    page.wait_for_selector('#items h3')
    page.fill('#query', 'Whirlpool')
    first = page.locator('#items article').first
    row = next(r for r in snapshot['rows'] if not r.get('archived') and
               'whirlpool' in ' '.join(r.get(k,'') for k in ('title','product','issue','category')).lower())
    expect(first.locator('h3 a')).to_have_text(row['title'])
    assert first.locator('h3 a').get_attribute('href') == row['url']
    assert bottom(first.locator('h3')) < 660
    assert bottom(first.locator('.record-link')) < 750
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    first.locator('.record-link').click()
    expect(page.locator('#record-title')).to_have_text(row['title'])
    assert page.url == base + '#notice-' + row['id']
    assert page.locator('#record .record-action').get_attribute('href') == row['url']
    assert bottom(page.locator('#record .record-action')) < 650
    assert row['issue'] in page.inner_text('#record')
    assert not page.is_visible('#items')
    assert not any('whirlpool' in url.lower() or 'models.json' in url for url in requests)
    page.go_back()
    expect(first.locator('h3 a')).to_be_visible()
    assert page.input_value('#query') == 'Whirlpool'
    assert not page.locator('#charts').evaluate('el=>el.open')
    page.click('#charts > summary')
    expect(page.locator('#chart-total')).to_have_text(page.inner_text('#status'))
    archived = next(r for r in snapshot['rows'] if r.get('archived') and not r.get('transport'))
    page.goto(base + '#notice-' + archived['id'])
    expect(page.locator('#record-title')).to_have_text(archived['title'])
    expect(page.locator('#record')).to_contain_text('Archived')
    assert page.locator('#record .record-action').get_attribute('href') == archived['url']
    page.reload()
    expect(page.locator('#record-title')).to_have_text(archived['title'])
    assert not page.is_checked('#archive')
    page.click('#return-search')
    expect(page.locator('#query')).to_be_focused()
    page.goto(base + '#notice-not-in-the-file')
    expect(page.locator('#record-title')).to_have_text('Notice unavailable')
    assert page.locator('#record a[href^="https://recalls-rappels.canada.ca/"]').count() == 1
    page.click('#return-search')
    reference = 'RA-' + row['id']
    page.fill('#query', reference)
    expect(page.locator('#items article')).to_have_count(1)
    assert first.locator('.record-link').get_attribute('href') == '#notice-' + row['id']
    assert reference not in page.url and not any(reference in url for url in requests)
    page.route('**/changes/records.json', lambda route: route.fulfill(json={
        'changes': [], 'mentions': [row, dict(row, id=row['id']+'0', title=reference)],
    }))
    page.goto(base+'changes/')
    page.fill('#term', reference)
    expect(page.locator('#results article')).to_have_count(1)
    expect(page.locator('#results article a')).to_have_text(row['title'])
    page.select_option('#mode', 'changes')
    expect(page.locator('#results article')).to_have_count(0)
    page.locator('#results a').click()
    expect(page.locator('#record-title')).to_have_text(row['title'])
    for path in (ROOT/'dist/vehicle-history').glob('*/index.html'):
        page.goto(base + 'vehicle-history/' + path.parent.name + '/')
        assert bottom(page.locator('.vehicle-record div a')) < 550
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.locator('.record-summary').first.click()
        assert page.locator('.record-list details p').first.is_visible()
    assert not errors, errors
    page.close()


if __name__ == '__main__':
    with ThreadingHTTPServer(('127.0.0.1', 0), partial(Quiet, directory=ROOT / 'dist')) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        snapshot = json.loads((ROOT / 'dist/notices.json').read_bytes())
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
            for width in (320, 390, 1280):
                check(browser, f'http://127.0.0.1:{server.server_port}/', snapshot, width)
            browser.close()
        server.shutdown()
    print('Verified notice links, archive and model-year pages at 320, 390 and 1280 px')
