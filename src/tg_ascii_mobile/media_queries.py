"""One in-flight message lookup per attachment, never a cross-request result cache."""
import asyncio


class MediaQueries:
    def __init__(self):
        self.batches = {}
        self.reads = {}
        self.users = {}
        self.tasks = set()
        self.slots = asyncio.Semaphore(4)

    async def get(self, account, backend, peer, number):
        key = (account, id(backend), peer)
        token = key, number
        future = self.reads.get(token)
        if future is None or future.done():
            batch = self.batches.get(key)
            if batch is None or len(batch) >= 100:
                batch = self.batches[key] = {}
                task = asyncio.create_task(self._run(key, backend, batch))
                self.tasks.add(task)
                task.add_done_callback(self.tasks.discard)
            future = asyncio.get_running_loop().create_future()
            batch[number] = self.reads[token] = future
            self.users[future] = 0
        self.users[future] += 1
        try:
            return await asyncio.shield(future)
        finally:
            self.users[future] -= 1
            if not self.users[future]:
                del self.users[future]
                if not future.done():
                    future.cancel()
                elif not future.cancelled():
                    future.exception()
                if self.reads.get(token) is future:
                    del self.reads[token]

    async def _run(self, key, backend, batch):
        try:
            # One short burst per visible chat. Keep accepting matching IDs
            # while queued; never query for tiles already scrolled off screen.
            await asyncio.sleep(.012)
            async with self.slots:
                if self.batches.get(key) is batch:
                    del self.batches[key]
                ids = [number for number, item in batch.items() if not item.done()]
                if not ids:
                    return
                async with asyncio.timeout(30):
                    rows = await backend.client.get_messages(key[2], ids=ids)
                found = {getattr(row, 'id', None): row for row in
                         (rows if isinstance(rows, (list, tuple)) else [rows]) if row is not None}
                for number, item in batch.items():
                    if not item.done():
                        item.set_result(found.get(number))
        except Exception as error:
            for item in batch.values():
                if not item.done():
                    item.set_exception(error)
        finally:
            if self.batches.get(key) is batch:
                del self.batches[key]
            for item in batch.values():
                if not item.done():
                    item.cancel()

    def invalidate(self, account, peer, ids):
        removed = set(ids)
        for ((owner, _, chat), number), item in tuple(self.reads.items()):
            if owner == account and (peer is None or peer == chat) and number in removed and not item.done():
                item.set_exception(LookupError('The attachment changed.'))

    async def close(self):
        for item in self.reads.values():
            item.cancel()
        tasks = tuple(self.tasks)
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
