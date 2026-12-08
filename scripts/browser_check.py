"""Run a local-only browser check; serve on an ephemeral loopback port and shut down."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import json
from playwright.sync_api import sync_playwright
from editorial import ROOT


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def luminance(color):
    rgb = [int(color[i:i+2],16)/255 for i in (1,3,5)]
    return sum((x/12.92 if x <= .04045 else ((x+.055)/1.055)**2.4)*w for x,w in zip(rgb,(.2126,.7152,.0722)))


def main():
    evidence = ROOT / 'docs/evidence'
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(ROOT)))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    origin = f'http://127.0.0.1:{server.server_port}'
    errors, results = [], []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.on('pageerror', lambda e: errors.append(str(e)))
            for width, height in [(1440,1000),(390,844),(320,700)]:
                page.set_viewport_size({'width':width,'height':height})
                for path in sorted((ROOT / 'preview').glob('*.html')):
                    response = page.goto(origin + '/preview/' + path.name)
                    assert response.status == 200
                    assert page.locator('main').count() == 1
                    assert page.locator('h1').count() == 1
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (width,path)
                    assert page.locator('main').inner_text()
                    results.append({'page':path.name,'width':width,'horizontal_overflow':False,'status':'pass'})
                    if width in (1440,390) and path.name in ('index.html','how-rag-works.html'):
                        page.screenshot(path=str(evidence / f'{path.stem}-{width}.png'),full_page=path.name=='index.html')
            page.goto(origin + '/preview/index.html')
            page.keyboard.press('Tab')
            assert page.locator(':focus').inner_text() == 'Skip to content'
            page.keyboard.press('Enter')
            assert page.evaluate('document.activeElement.id') == 'main'
            page.get_by_role('link',name='Read article').first.click()
            assert page.url.endswith('how-rag-works.html')
            page.locator('aside nav a[href="#summary"]').click()
            assert page.url.endswith('#summary')
            with page.expect_download() as download:
                page.get_by_role('link',name='Download Word').click()
            assert download.value.failure() is None
            assert download.value.suggested_filename == 'how-rag-works.docx'
            for path in (ROOT / 'preview').glob('*.html'):
                page.goto(origin+'/preview/'+path.name)
                page.set_viewport_size({'width':640,'height':900})
                page.evaluate('document.documentElement.style.fontSize="200%"')
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), ('200%',path)
            browser.close()
        assert not errors, errors
        background = luminance('#f7f5ef')
        contrast = {c:round((background+.05)/(luminance(c)+.05),2) for c in ['#242a27','#59615b','#8c3d28']}
        assert min(contrast.values()) >= 4.5
        report = {'checks':results,'javascript_errors':errors,'keyboard_skip_link':'pass','collection_navigation':'pass','table_of_contents':'pass','word_download':'pass','200_percent_text_resize_all_pages':'pass','contrast_ratios_on_paper':contrast,'wcag_scope':'Targeted checks only; no full WCAG conformance or screen-reader audit claimed.'}
        (evidence / 'browser-checks.json').write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps(report,indent=2))
    finally:
        server.shutdown()
        server.server_close()


if __name__ == '__main__':
    main()
