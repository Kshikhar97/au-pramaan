"""Twenty simultaneous callers complete or receive an explicit whole-response degradation."""
import asyncio,time,unittest
from pramaan.workers import Workers
class WorkerTests(unittest.IsolatedAsyncioTestCase):
 async def test_twenty(self):
  worker=Workers(workers=2,capacity=8,timeout=2);worker.start()
  def answer():time.sleep(.04);return {'status':'answered','complete':True,'verified':True,'citations':['TEST_CITATION']}
  replies=await asyncio.gather(*(worker.submit(answer) for _ in range(20)));await worker.close()
  self.assertEqual(len(replies),20);self.assertTrue(any(r['status']=='queue_full' for r in replies))
  for r in replies:
   if r['status']=='answered':self.assertTrue(r['complete'] and r['verified'])
   else:self.assertFalse(r['complete']);self.assertFalse(r['citations'])
 async def test_timeout(self):
  worker=Workers(timeout=.01);worker.start()
  r=await worker.submit(lambda:(time.sleep(.04) or {'status':'answered'}));self.assertEqual(r['status'],'timeout');self.assertFalse(r['complete']);await worker.close()
if __name__=='__main__':unittest.main()
