import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('wire', ROOT/'scripts/monitor-breaking.py')
wire = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wire)
gate_spec = importlib.util.spec_from_file_location('wire_due', ROOT/'scripts/wire_due.py')
gate = importlib.util.module_from_spec(gate_spec)
gate_spec.loader.exec_module(gate)


class WireTimingTests(unittest.TestCase):
    def test_schedule_and_publication_share_the_latest_state(self):
        now = datetime(2026, 12, 28, 0, 11, tzinfo=timezone.utc)
        for minutes, scheduled, pushed in ((1,False,False),(12,False,False),
                                           (30,True,False),(59,True,False),(60,True,True)):
            when = (now - timedelta(minutes=minutes)).isoformat()
            health = dict(checked_at=when,last_success_at=when)
            self.assertEqual(gate.decision(health, now, 'schedule')[0], scheduled)
            self.assertEqual(gate.decision(health, now, 'push')[0], pushed)
            self.assertTrue(gate.decision(health, now, 'workflow_dispatch')[0])
        health = dict(checked_at=now.isoformat(),last_success_at=None)
        self.assertFalse(gate.decision(health, now, 'push')[0])
        self.assertTrue(gate.decision(health, now + timedelta(minutes=30), 'push')[0])

    def test_deduplicate_delayed_jobs_and_recover_bad_receipts(self):
        now = datetime(2026, 12, 28, 7, 29, tzinfo=timezone.utc)
        for value in (None, {}, 'bad', '2026-12-28T07:28', '2099-12-28T07:29Z'):
            self.assertTrue(gate.decision({'checked_at':value}, now, 'schedule')[0])
        health = {'checked_at':'2026-12-28T09:01:00+02:00'}
        self.assertFalse(gate.decision(health, now, 'schedule')[0])
        self.assertTrue(gate.decision(health, now + timedelta(minutes=12), 'schedule')[0])

    def test_workflow_can_recover_without_triggering_on_its_own_outputs(self):
        text = (ROOT/'.github/workflows/wire-monitor.yml').read_text(encoding='utf-8')
        self.assertIn('docs/data/day-latest.json', text)
        self.assertIn('ref: main', text)
        self.assertIn('group: oracle-wire-main', text)
        self.assertEqual(text.count('cron:'), 2)
        self.assertLess(text.index('scripts/wire_due.py\n      - uses:'), text.index('pip install'))
        for path in ('live-wire.json','wire-health.json','breaking-cache.json'):
            self.assertNotIn(path, text.split('permissions:')[0])

    def test_repeated_items_do_not_displace_other_headlines(self):
        stamp = datetime.now(timezone.utc).isoformat()
        item = dict(title='Recent report',link='https://example.org/a',description='',source='Test',lang='en',pub_date=stamp)
        key = wire.hashlib.sha256((item['link']+item['title']).encode()).hexdigest()
        old = dict(item,id=key,published_at=stamp,retrieved_at=stamp)
        new = dict(item,title='Another report',link='https://example.org/b')
        def fetch(source):
            wire.PROVIDER_HEALTH['test'] = {'status':'ok'}
            return [item,new,new]
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(wire.PROVIDER_HEALTH,clear=True), \
                mock.patch.object(wire,'SOURCES',[{}]), mock.patch.object(wire,'fetch_feed',side_effect=fetch), \
                mock.patch.object(wire,'load_live_wire',return_value=[old,old]), \
                mock.patch.object(wire,'save_live_wire') as save, mock.patch.object(wire,'write_health'), \
                mock.patch.object(wire,'CACHE_FILE',str(Path(tmp)/'cache.json')):
            wire.save_cache({'seen_hashes':[str(i) for i in range(500)]})
            self.assertEqual(wire.run_monitor(),1)
            items = save.call_args.args[0]
            self.assertEqual(len(items),2)
            self.assertTrue(items[0]['time_str'].endswith(' · Κύπρος'))
            self.assertEqual(items[1],old)
            self.assertEqual(wire.load_cache()['seen_hashes'],[str(i) for i in range(1,500)]+[items[0]['id']])

    def test_same_publisher_link_uses_newest_revision_before_category_cap(self):
        items = [dict(source='News',category='sports',timestamp=i,title=str(i),
                      link=f'https://example.org/{i}') for i in range(8)]
        items.append(dict(items[-1],timestamp=8,title='Revised'))
        items.append(dict(items[-1],source='Another source',timestamp=9))
        with tempfile.TemporaryDirectory() as tmp:
            paths = [str(Path(tmp)/str(i)) for i in range(3)]
            with mock.patch.multiple(wire,LIVE_WIRE_FILE=paths[0],DOCS_WIRE_FILE=paths[1],DOCS_SUB_WIRE_FILE=paths[2]):
                wire.save_live_wire(items)
            for path in paths:
                saved = json.loads(Path(path).read_text())
                self.assertEqual([x['timestamp'] for x in saved],[9,8,6,5,4,3,2,1])

    def test_total_outage_keeps_saved_headlines_cache_and_last_success(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(wire.PROVIDER_HEALTH,clear=True), \
                mock.patch.object(wire,'SOURCES',[]),mock.patch.object(wire,'save_cache') as cache, \
                mock.patch.object(wire,'save_live_wire') as feed, \
                mock.patch.object(wire,'HEALTH_FILE',str(Path(tmp)/'health.json')):
            previous = '2026-12-27T23:11:00Z'
            Path(wire.HEALTH_FILE).write_text(json.dumps({'last_success_at':previous}))
            self.assertEqual(wire.run_monitor(),0)
            cache.assert_not_called()
            feed.assert_not_called()
            report=json.loads(Path(wire.HEALTH_FILE).read_text())
            self.assertEqual(report['last_success_at'],previous)
            self.assertEqual(report['status'],'failed')


class WireTests(unittest.TestCase):
    def test_certificate_verification_is_enabled(self):
        context = wire.create_ssl_context()
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.verify_mode, __import__('ssl').CERT_REQUIRED)

    def test_old_advertising_and_undated_pages_are_not_fresh_news(self):
        now = datetime(2026, 10, 12, 10, tzinfo=timezone.utc)
        self.assertFalse(wire.eligible({'title': 'Mobile App Advert', 'pub_date': now.isoformat()}, now))
        self.assertFalse(wire.eligible({'title': 'Βαθμολογία Α Κατηγορίας 2021-2022', 'pub_date': now.isoformat()}, now))
        self.assertFalse(wire.eligible({'title': 'News', 'pub_date': (now-timedelta(days=3)).isoformat()}, now))
        self.assertFalse(wire.eligible({'title': 'Undated', 'pub_date': ''}, now))
        self.assertTrue(wire.eligible({'title': 'Actual news', 'pub_date': 'Mon, 12 Oct 2026 09:30:00 GMT'}, now))

    def test_health_survives_provider_failure_without_claiming_success(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'wire-health.json'
            with mock.patch.object(wire, 'HEALTH_FILE', str(path)), mock.patch.dict(wire.PROVIDER_HEALTH, {'A': {'status': 'error', 'items': 0}}, clear=True):
                wire.write_health(0)
                result = json.loads(path.read_text(encoding='utf-8'))
                self.assertEqual(result['status'], 'failed')
                self.assertIsNone(result['last_success_at'])

    def test_all_failed_providers_fail_the_job(self):
        with tempfile.TemporaryDirectory() as directory, mock.patch.object(wire, 'BASE_DIR', directory), \
                mock.patch.object(wire, 'run_monitor') as collect, \
                mock.patch.dict(wire.PROVIDER_HEALTH, {'A': {'status': 'error'}}, clear=True):
            self.assertEqual(wire.main(), 1)
            collect.assert_called_once_with()

    def test_collection_releases_the_publication_lock_after_an_error(self):
        with tempfile.TemporaryDirectory() as directory, mock.patch.object(wire, 'BASE_DIR', directory), \
                mock.patch.object(wire, 'run_monitor', side_effect=[RuntimeError('offline'), 1]) as collect, \
                mock.patch.dict(wire.PROVIDER_HEALTH, {'A': {'status': 'ok'}}, clear=True):
            self.assertEqual(wire.main(), 1)
            self.assertEqual(wire.main(), 0)
            self.assertEqual(collect.call_count, 2)

    @unittest.skipUnless(wire.os.name == 'nt', 'Windows publisher uses a first-byte lock')
    def test_busy_windows_publisher_blocks_collection(self):
        with tempfile.TemporaryDirectory() as directory, mock.patch.object(wire, 'BASE_DIR', directory), \
                mock.patch.object(wire, 'run_monitor') as collect:
            path = Path(directory) / '.work/publication.lock'
            path.parent.mkdir()
            with path.open('a+') as lock:
                wire.msvcrt.locking(lock.fileno(), wire.msvcrt.LK_NBLCK, 1)
                try:
                    self.assertEqual(wire.main(), 1)
                    collect.assert_not_called()
                finally:
                    lock.seek(0)
                    wire.msvcrt.locking(lock.fileno(), wire.msvcrt.LK_UNLCK, 1)

    def test_wire_does_not_have_telegram_dispatch(self):
        self.assertFalse(hasattr(wire, 'send_telegram_flash'))
        text = (ROOT/'.github/workflows/wire-monitor.yml').read_text(encoding='utf-8')
        self.assertNotIn('TELEGRAM_BOT_TOKEN', text)


if __name__ == '__main__':
    unittest.main()
