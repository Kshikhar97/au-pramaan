"""Bounded request workers: explicit backpressure and all-or-nothing timeouts."""
import asyncio,time,logging
from collections.abc import Callable


def busy(reason: str) -> dict:
    """Return no partial evidence when capacity or a deadline is exceeded."""
    return {'answer':'The service is busy. Please try again shortly.','status':reason,'complete':False,'verified':False,'citations':[],'refused':True,'route':'published_information'}


class Workers:
    """Bound expensive CPU work; abandoned results are never shown as complete."""
    def __init__(self,workers: int = 2,capacity: int = 8,timeout: float = 30) -> None:
        self.queue=asyncio.Queue(maxsize=capacity);self.count=workers;self.timeout=timeout;self.tasks=[]

    def start(self) -> None:
        """Start only the configured number of workers."""
        self.tasks=[asyncio.create_task(self._worker()) for _ in range(self.count)]

    async def _worker(self) -> None:
        while True:
            job=await self.queue.get()
            if job is None:self.queue.task_done();return
            function,args,future,deadline=job
            try:
                if future.cancelled() or time.monotonic()>deadline:continue
                try:result=await asyncio.to_thread(function,*args)
                except Exception as exc:
                    logging.getLogger(__name__).warning('Answer worker failed: %s',type(exc).__name__)
                    result=busy('unavailable')
                if not future.done():future.set_result(result)
            finally:self.queue.task_done()

    async def submit(self,function: Callable,*args) -> dict:
        """Reject overflow immediately; include queue and execution in the deadline."""
        future=asyncio.get_running_loop().create_future()
        try:self.queue.put_nowait((function,args,future,time.monotonic()+self.timeout))
        except asyncio.QueueFull:return busy('queue_full')
        try:return await asyncio.wait_for(asyncio.shield(future),self.timeout)
        except asyncio.TimeoutError:future.cancel();return busy('timeout')

    async def close(self) -> None:
        """Drain accepted jobs before stopping workers."""
        await self.queue.join()
        for _ in self.tasks:await self.queue.put(None)
        await asyncio.gather(*self.tasks)
