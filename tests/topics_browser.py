"""Exercise category search, counting, archive inclusion and static fallback on the built snapshot."""
from collections import Counter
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
    base = f'http://127.0.0.1:{server.server_port}/records/'
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'))
        for width, path in [(320, 'sports-and-fitness/'), (1280, '')]:
            rows = json.loads((ROOT/'dist/records'/path/'notices.json').read_text())
            page = browser.new_page(viewport={'width':width, 'height':800})
            page.goto(base + path)
            page.wait_for_selector('#term')
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            assert not page.is_visible('#archived') and not page.is_visible('#issues')
            page.fill('#term', 'zzzzzzznoresult')
            page.click('#topic-search button')
            assert 'No matches' in page.inner_text('#matches')
            page.click('#clear')
            page.click('#topic-filters > summary')
            page.click('#issue-chart > summary')
            for archived in (False, True):
                page.set_checked('#archived', archived)
                subset = [r for r in rows if archived or not r['archived']]
                counts = Counter(key for r in subset for key in set(r['issue'].split(' - ')) if key)
                first = page.locator('#issues button').first
                key = first.get_attribute('data-issue')
                assert int(first.locator('strong').inner_text().replace(',', '')) == counts[key] == max(counts.values())
                first.click()
                if counts[key] > 12:
                    page.click('#more')
                urls = page.locator('#notices .topic-source').evaluate_all('links => links.map(a=>a.href)')
                assert urls == [r['url'] for r in subset if key in r['issue'].split(' - ')][:24]
                first.click()
            year = next(r['updated'][:4] for r in rows if r.get('updated'))
            page.select_option('#updated-year',year)
            expected = [r['url'] for r in rows if (r.get('updated') or '').startswith(year)]
            assert page.locator('#notices .topic-source').evaluate_all('links=>links.map(a=>a.href)') == expected[:12]
            page.fill('#term', 'zzzzzzznoresult')
            assert 'No matches' in page.inner_text('#matches')
            page.click('#clear')
            assert not page.is_checked('#archived')
            assert page.input_value('#updated-year') == ''
            assert page.locator('#notices .topic-source').count() == 12
            assert page.url == base + path
            source = next(row for row in rows if not row['archived'])
            page.locator('#notices .record-link').first.click()
            page.wait_for_selector('#record .record-action')
            assert page.url == base.removesuffix('records/') + '#notice-' + source['id']
            assert page.inner_text('#record-title') == source['title']
            assert page.get_attribute('#record .record-action','href') == source['url']
            page.close()
        page = browser.new_page(java_script_enabled=False)
        page.goto(base + 'sports-and-fitness/')
        assert page.locator('#notices a').count() == 12
        assert not page.locator('#term').is_visible()
        browser.close()
    server.shutdown()


if __name__ == '__main__':
    main()
