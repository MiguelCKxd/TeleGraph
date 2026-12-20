"""Private on-device export jobs shared by native and web composers."""
import asyncio


async def wait_export(job, read_state):
    try:
        async with asyncio.timeout(3600):
            while (state := read_state()) == 0:
                await asyncio.sleep(.2)
    except (asyncio.CancelledError, TimeoutError):
        job.cancel()
        # The outbox owns the target directory. Do not remove it under a writer.
        while read_state() == 0:
            try:
                await asyncio.sleep(.1)
            except asyncio.CancelledError:
                pass
        raise
    if state not in (1, 2):
        raise ValueError('Video export failed')
    return state == 1


def install_video_encoder(system, app):
    if system not in ('Android', 'iOS'):
        return
    from tg_ascii.video_quality import install_native

    async def export(source, target, limit):
        if system == 'iOS':
            from rubicon.objc import ObjCClass
            job = ObjCClass('TGMediaExport').start_target_limit_(str(source), str(target), limit)
            return await wait_export(job, lambda: int(job.stateCode))
        from java import jclass
        worker = jclass('org.tgas.nativeui.TGMediaExport')
        job = worker.start(app._impl.native, str(source), str(target), limit)
        return await wait_export(job, lambda: int(job.getStateCode()))

    install_native(export)
