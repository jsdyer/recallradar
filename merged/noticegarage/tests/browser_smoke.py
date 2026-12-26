"""Test the actual built pages under a project prefix at mobile and desktop sizes."""

import os, json, threading, functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
k = json.loads((root / "tool.json").read_text())["id"]


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


server = ThreadingHTTPServer(
    ("127.0.0.1", 0), functools.partial(Handler, directory=str(root))
)
threading.Thread(target=server.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{server.server_port}/dist/"
(root / "browser-checks").mkdir(exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
    for width in [375, 1240]:
        t = b.new_page(viewport={"width": width, "height": 870})
        errors = []
        t.on("pageerror", lambda e: errors.append(str(e)))
        t.route(
            "**/assets/**", lambda r: r.fulfill(content_type="text/javascript", body="")
        )
        if k == "noticegarage":
            t.route(
                "**/vehicle-history/data/index.json",
                lambda r: r.fulfill(
                    json=dict(
                        retrieved="2026-01-01",
                        makes=[dict(make="HONDA", file="a.json")],
                    )
                ),
            )
            t.route(
                "**/vehicle-history/data/a.json",
                lambda r: r.fulfill(
                    json=[
                        dict(
                            number="123",
                            date="2020-01-01",
                            system="Example",
                            description="Example",
                            variants=[["CIVIC", "2016"], ["CIVIC", "2017"]],
                        ),
                        dict(number="456", date="2019-01-01", system="Other",
                             description="Read more", variants=[["CIVIC", "2017"]]),
                    ]
                ),
            )
        t.goto(base)
        if k == "noticegarage":
            t.wait_for_selector("#makes option", state="attached")
            t.click("#example")
            t.wait_for_selector("article details")
            assert "1 shared" in t.inner_text("#summary")
            assert t.locator("#notice-list li").count() == 2
            t.get_by_role("button", name="Shared (1)").click()
            assert t.locator("#notice-list li").count() == 1
            assert "123" in t.inner_text("#notice-list")
            assert t.locator("#notice-list .histories a").count() == 2
            t.get_by_role("button", name="2017 only (1)").click()
            t.click("#notice-list summary")
            assert "Read more" in t.inner_text("#notice-list")
            assert "year=2017" in t.get_attribute("#notice-list .histories a", "href")
            assert "fulltext=456" in t.get_attribute("#notice-list details a", "href")
            t.check("#keep")
            t.reload()
            t.wait_for_selector("article details")
            t.uncheck("#keep")
            t.click("#clear")
            assert t.is_hidden("#notices")
            t.fill("#year", "2019")
            t.click("#add button")
            t.get_by_text("0 matching notices").wait_for()
            t.check("#keep")
            t.goto(base + "#civics")
            t.reload()
            t.get_by_text("0 matching notices").wait_for()
            assert t.locator("article").count() == 1
            t.uncheck("#keep")
            t.reload()
            t.wait_for_selector("#notice-list li")
            assert t.locator("article").count() == 2
        elif k == "bankfamily":
            t.wait_for_selector("article")
            assert t.locator("article").count() >= 2
            t.fill("#q", "Simplii")
            assert "Canadian Imperial Bank" in t.inner_text("#results")
        elif k == "foodlicence":
            t.wait_for_selector("article")
            t.fill("#q", "Sydney")
            assert t.locator("#results article").count()
            t.click("#import summary")
            t.set_input_files(
                "#file",
                dict(
                    name="test.csv",
                    mimeType="text/csv",
                    buffer=b"Food licence number,Legal name,Address,Also doing business as,Included establishments\n123,Example,Place,Shop,Depot",
                ),
            )
            t.fill("#federal", "Depot")
            t.get_by_text("Example", exact=True).wait_for()
            t.click("#forget")
            assert not t.locator("#local article").count()
        else:
            t.wait_for_selector("article")
            t.click("#sample")
            t.get_by_text("Identifier listed in", exact=False).first.wait_for()
            t.click("#all")
            t.select_option("#state", "archived")
            t.wait_for_selector(".warn")
            assert "Archived file" in t.inner_text("#results")
        assert t.evaluate("document.documentElement.scrollWidth<=innerWidth+1"), width
        assert not errors, errors
        t.screenshot(path=root / "browser-checks" / f"{width}.png")
        t.close()
    b.close()
server.shutdown()
