"""Offline maintenance checks for the independent Wire. No collection is started."""
from pathlib import Path
import unittest
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

DOCS = Path(__file__).resolve().parents[1]/'docs'


class WireReaderTests(unittest.TestCase):
    def test_health_keyboard_failure_and_motion(self):
        requests, errors = [], []
        items = [dict(title='Report '+str(i),link='https://example.org/'+str(i),
                      published_at='2026-12-27T09:00:00Z') for i in [1,2]]
        items.insert(0,dict(items[0],title='Older headline',published_at='2026-12-27T08:30:00Z'))
        report = dict(status='degraded',last_success_at='2026-12-27T10:00:00Z')
        def route(r):
            path = urlsplit(r.request.url).path.split('/')[-1]
            if path in ['wire-health.json','live-wire.json']:
                requests.append(path)
                if not report:return r.abort()
                return r.fulfill(json=report if path=='wire-health.json' else items)
            if path=='portal-archive.html':return r.fulfill(path=DOCS/path)
            if path=='wire.js':return r.fulfill(path=DOCS/'assets'/path)
            return r.abort()
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={'width':320,'height':660},reduced_motion='reduce')
            page.set_default_timeout(4000)
            page.route('**/*',route)
            page.on('pageerror',lambda e: errors.append(str(e)))
            page.clock.install(time='2026-12-27T10:30:00Z')
            page.goto('https://example.org/portal-archive.html')
            health = page.locator('#wireHealth')
            page.wait_for_function("document.querySelector('#wireHealth').textContent.includes('μερική')")
            self.assertIn('12:00',health.text_content())
            self.assertTrue(page.locator('#wirePause').is_hidden())
            page.clock.fast_forward(7000)
            self.assertIn('Report 1',page.locator('#liveWireTicker').text_content())
            self.assertEqual(len(requests),2)
            open_button = page.locator('#openWireDrawerBtn')
            open_button.press('Enter')
            self.assertEqual(page.locator('#wireDrawerContent a').all_text_contents(),['Report 1','Report 2'])
            self.assertEqual(page.evaluate('document.activeElement.id'),'closeWireDrawerBtn')
            page.keyboard.press('Tab')
            self.assertTrue(page.locator('#wireDrawerContent a:focus').count())
            page.keyboard.press('Escape')
            page.wait_for_selector('#openWireDrawerBtn:focus')
            page.emulate_media(reduced_motion='no-preference')
            page.locator('#wirePause').click()
            page.clock.fast_forward(61000)
            self.assertEqual(len(requests),2)
            self.assertIn('Report 1',page.locator('#liveWireTicker').text_content())
            report.update(status='failed')
            page.clock.fast_forward(65*60000)
            page.wait_for_function("document.querySelector('#wireHealth').textContent.includes('απέτυχε')")
            self.assertIn('καθυστερημένη',health.text_content())
            self.assertIn('12:00',health.text_content())
            report.clear()
            page.reload()
            page.wait_for_function("document.querySelector('#wireHealth').textContent.includes('αποθηκευμένοι')")
            self.assertIn('Άγνωστη',health.text_content())
            self.assertTrue(page.locator('#liveWireTicker a').count())
            self.assertFalse(errors)
            static = browser.new_page(java_script_enabled=False)
            static.route('**/*',route)
            static.goto('https://example.org/portal-archive.html')
            self.assertEqual(static.locator('button:visible').count(),0)
            self.assertTrue(static.locator('a[href="live-wire.json"]').is_visible())
            browser.close()
