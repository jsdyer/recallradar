"""Serve built pages and replay dated captures in temporary browser contexts."""
import gzip
import json
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
archive = json.loads(gzip.decompress((ROOT / 'history/portal.json.gz').read_bytes()))
edits = archive['changes']
ids = {r['id'] for r in edits}
records = dict(first=archive['first'], last=archive['last'], changes=edits, mentions=[])
rows = [dict(id=key, url='https://recalls-rappels.canada.ca/en', org='HC',
             updated=archive['last'][:10], **archive['seen'][key]['fields']) for key in ids]


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def check(browser, base, width):
    page = browser.new_page(viewport={'width':width, 'height':860})
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.route('**/changes/records.json', lambda route: route.fulfill(json=records))
    page.goto(base+'changes/?show=changes')
    expect(page.locator('#status')).to_contain_text(f'{len(ids)} distinct notices · {len(edits)} recorded edits')
    group = page.locator('#results details').first
    group.locator('summary').click()
    assert group.locator('.wording').count() >= 2
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    stamp = archive['first']
    # Replay the retained fields with an extra shared search label, without modifying the archive.
    sample = [{**row,'archived':False,'category':'Replay brand'} for row in rows]
    page.route('**/current.json.gz', lambda route: route.fulfill(status=404))
    page.route('**/notices.json.gz', lambda route: route.fulfill(status=404))
    page.route('**/notices.json', lambda route: route.fulfill(json={
        'built':stamp[:10],'retrievedAt':stamp,'matched':0,'rows':sample,
    }))
    page.route('**/changes/records.json', lambda route: route.fulfill(json={**records,'last':stamp}))
    page.goto(base)
    page.fill('#query','Replay brand')
    page.click('#save')
    expect(page.locator('#watch-status')).to_contain_text('Started a comparison')
    stamp = archive['last']
    page.reload()
    page.click('#watchlist > summary')
    expect(page.locator('#watch-status')).to_contain_text(f'{len(ids)} changed notices')
    page.locator('#watch-summary > details').nth(1).locator('summary').first.click()
    expect(page.locator('#watch-summary article')).to_have_count(len(ids))
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert 'Replay' not in page.url
    page.reload()
    page.click('#watchlist > summary')
    expect(page.locator('#watch-status')).to_contain_text('0 changed notices')
    page.get_by_role('button',name='Remove Replay brand').click()
    assert page.evaluate("!localStorage.getItem('coolcode:recallradar:watch-check:v1')")
    assert not errors, errors
    page.close()


if __name__=='__main__':
    with ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(ROOT/'dist'))) as server:
        Thread(target=server.serve_forever,daemon=True).start()
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'))
            for size in (1280,360):
                check(browser,f'http://127.0.0.1:{server.server_port}/',size)
            browser.close()
        server.shutdown()
    print(f'Checked {len(edits)} edits for {len(ids)} notices, repeat visits and removal at both widths.')
