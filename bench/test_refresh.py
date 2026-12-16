"""Real refresh state, overlap prevention, and content-hash regression checks."""
import asyncio
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from pramaan import ledger
from pramaan.refresh import RefreshService,RefreshFailure,refresh_corpus,SCHEMA
from pramaan.fetch import FetchResult
from pramaan.extraction import Chunk


class RefreshChecks(unittest.IsolatedAsyncioTestCase):
    """Exercise the scheduler against a private temporary ledger."""
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        connect=ledger.connect
        self.db=Path(self.tmp.name)/'ledger.db'
        self.patch=patch('pramaan.ledger.connect',side_effect=lambda:connect(self.db))
        self.patch.start()

    async def asyncTearDown(self):
        self.patch.stop();self.tmp.cleanup()

    async def test_no_overlap_and_real_state(self):
        calls=[];reloads=[]
        def worker(job):
            calls.append(job);time.sleep(.05)
            return dict(status='succeeded',found=3,fetched=3,failed=0,changed=1)
        async def reload(): reloads.append(1)
        service=RefreshService(reload,worker=worker,enabled=False)
        first,second=await asyncio.gather(service.trigger(),service.trigger())
        self.assertEqual(second['status'],'already_running')
        await service.close()
        status=service.status()
        self.assertEqual(calls,[first['job_id']]);self.assertEqual(reloads,[1])
        self.assertEqual(status['last_job']['changed'],1)
        self.assertIsNotNone(status['last_successful_refresh'])

    async def test_scheduled_failure_is_visible(self):
        def worker(job): raise RuntimeError('TEST_NETWORK_FAILURE')
        async def reload(): self.fail('Failed refresh cannot publish an index')
        service=RefreshService(reload,worker=worker,interval=.04)
        service.start()
        await asyncio.sleep(.07)
        await service.close()
        status=service.status()
        self.assertEqual(status['status'],'failed')
        self.assertIn('TEST_NETWORK_FAILURE',status['last_job']['error'])
        self.assertIsNone(status['last_successful_refresh'])
        self.assertEqual(status['last_job']['origin'],'scheduled')
        self.assertIsNone(status['last_job']['fetched'])

    async def test_failed_job_retains_measured_counts(self):
        def worker(job): raise RefreshFailure('TEST_LATE_FAILURE',dict(found=4,fetched=3,failed=1,changed=2))
        async def reload(): self.fail('A failed worker must not publish an index')
        service=RefreshService(reload,worker=worker,enabled=False)
        await service.trigger();await service.close()
        self.assertEqual(service.status()['last_job']['fetched'],3)
        self.assertEqual(service.status()['last_job']['status'],'failed')

    async def test_hash_changes_only_reextract_changed_document(self):
        urls=['https://test.invalid/unchanged','https://test.invalid/changed']
        c=ledger.connect();c.executescript(SCHEMA)
        for url in urls:
            ledger.upsert_document(c,url,'html','sitemap',content_hash=ledger.content_hash(b'OLD'),extraction_confidence=1)
        c.commit();c.close()
        def fetch(url,*,force,conn):
            self.assertTrue(force)
            body=b'OLD' if url.endswith('unchanged') else b'NEW'
            ledger.record_fetch(conn,url,http_status=200,content_hash=ledger.content_hash(body))
            return FetchResult(url,200,'text/html',body,None,False,None)
        discovery=dict(routes={u:'sitemap' for u in urls},seed_errors=[],sitemap=urls,llms=urls)
        with patch('pramaan.discover.discover',return_value=discovery),patch('pramaan.fetch.fetch',side_effect=fetch),patch('pramaan.extract_html.extract',return_value=[]) as extract,patch('pramaan.index.build') as build,patch('pramaan.versions.detect'),patch('pramaan.runtime_cache.export'),patch('pramaan.runtime_cache.load',return_value={'rows':[]}),patch('pramaan.runtime_cache.topics'):
            c=ledger.connect();c.execute("INSERT INTO refresh_jobs(id,origin,started_at,status) VALUES (1,'test',?,'running')",(ledger.now(),));c.commit();c.close()
            result=refresh_corpus(1)
        self.assertEqual(result['changed'],1);self.assertEqual(result['fetched'],2)
        extract.assert_called_once();build.assert_called_once()
        c=ledger.connect()
        self.assertEqual(c.execute('SELECT COUNT(*) FROM content_changes').fetchone()[0],1)
        self.assertEqual(c.execute('SELECT failed FROM crawl_log').fetchone()[0],0)
        c.close()


if __name__=='__main__': unittest.main()
