"""Stream a shared, interactive ArkUI page to a local browser."""
import argparse
import asyncio
from contextlib import suppress
import io
import json
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent / 'HelloHarmony'
sys.path.insert(0, str(HERE.parent / '.tools/preview/python'))

from aiohttp import web, WSMsgType
from PIL import Image

if __package__:
    from .arkui import ArkUI, WIDTH, HEIGHT
else:
    from arkui import ArkUI, WIDTH, HEIGHT


def source_stamp(project=PROJECT):
    """Only watch inputs. Hvigor outputs and caches must never trigger a rebuild."""
    inputs = []
    for folder in ('AppScope', 'entry/src/main', 'hvigor'):
        inputs.extend((project / folder).rglob('*'))
    for folder in (project, project / 'entry'):
        inputs.extend(folder.glob('*.json5'))
        inputs.append(folder / 'hvigorfile.ts')
    stamp = []
    for path in inputs:
        try:
            if path.is_file():
                stat = path.stat()
                stamp.append((str(path), stat.st_mtime_ns, stat.st_size))
        except FileNotFoundError:
            continue  # An editor may have replaced the path during this scan.
    return sorted(stamp)


def png(jpeg):
    with Image.open(io.BytesIO(jpeg)) as image:
        result = io.BytesIO()
        image.save(result, format='PNG', compress_level=2)
        return result.getvalue()


class Preview:
    def __init__(self):
        self.arkui = ArkUI()
        self.message = '正在准备预览…'
        self.error = ''
        self.frame = None
        self.version = 0
        self.clients = {}
        self.rebuild = asyncio.Event()

    def notify(self):
        for event in self.clients.values():
            event.set()

    def status(self, message, error=''):
        self.message, self.error = message, error
        self.frame = None
        print(message, error, flush=True)
        self.notify()

    def update(self, frame):
        if not self.frame:
            self.message, self.error = 'ArkUI 已运行', ''
            print(self.message, flush=True)
        self.frame = frame
        self.version += 1
        self.notify()

    def state(self):
        return dict(status=self.message, error=self.error, ready=self.frame is not None,
                    width=WIDTH, height=HEIGHT, frame_version=self.version, transport='arkui')

    async def run(self):
        try:
            await self.arkui.run(self.status, self.update)
        except asyncio.TimeoutError:
            self.status('预览超时', '构建或预览器启动超时，请重新构建')
        except Exception as error:
            self.status('预览失败', str(error) or type(error).__name__)

    async def watch(self):
        stamp = source_stamp()
        worker = asyncio.create_task(self.run())
        try:
            while True:
                with suppress(asyncio.TimeoutError):
                    await asyncio.wait_for(self.rebuild.wait(), timeout=0.5)
                current = source_stamp()
                if not self.rebuild.is_set() and stamp == current:
                    continue
                self.rebuild.clear()
                self.status('正在重新构建…')
                worker.cancel()
                await asyncio.gather(worker, return_exceptions=True)
                # Coalesce saves and atomic renames in the same edit.
                while True:
                    await asyncio.sleep(0.4)
                    stamp = source_stamp()
                    if current == stamp:
                        break
                    current = stamp
                worker = asyncio.create_task(self.run())
        finally:
            worker.cancel()
            await asyncio.gather(worker, return_exceptions=True)

    async def lifecycle(self, app):
        watcher = asyncio.create_task(self.watch())
        try:
            yield
        finally:
            watcher.cancel()
            await asyncio.gather(watcher, return_exceptions=True)

    async def shutdown(self, app):
        await asyncio.gather(*(ws.close(code=1001) for ws in list(self.clients)))

    async def tap(self, payload):
        if not isinstance(payload, dict):
            raise web.HTTPBadRequest()
        x, y = payload.get('x'), payload.get('y')
        if any(type(v) not in (int, float) or not 0 <= v <= 1 for v in (x, y)):
            raise web.HTTPBadRequest(reason='Expected normalized x and y')
        if not self.frame:
            raise web.HTTPServiceUnavailable()
        try:
            await asyncio.wait_for(self.arkui.tap(round(x * (WIDTH - 1)), round(y * (HEIGHT - 1))), 3)
        except (OSError, asyncio.TimeoutError) as error:
            raise web.HTTPBadGateway(reason='Tap failed') from error

    async def http_tap(self, request):
        if request.content_type != 'application/json':
            raise web.HTTPUnsupportedMediaType()
        try:
            await self.tap(await request.json())
        except ValueError as error:
            raise web.HTTPBadRequest() from error
        return web.Response(status=204)

    async def http_status(self, request):
        return web.json_response(self.state())

    async def http_frame(self, request):
        if not self.frame:
            raise web.HTTPServiceUnavailable(reason='Screen not ready')
        return web.Response(body=await asyncio.to_thread(png, self.frame), content_type='image/png')

    async def stream(self, request):
        ws = web.WebSocketResponse(heartbeat=20, max_msg_size=2048)
        await ws.prepare(request)
        changed = self.clients[ws] = asyncio.Event()
        changed.set()
        waiting = False

        async def send():
            nonlocal waiting
            last = -1
            while not ws.closed:
                await changed.wait()
                changed.clear()
                if self.frame is None:
                    await ws.send_json(self.state())
                elif not waiting and last != self.version:
                    # Keep only the latest frame while the browser paints the previous one.
                    waiting, last = True, self.version
                    await ws.send_bytes(self.frame)

        sender = asyncio.create_task(send())
        try:
            async for msg in ws:
                if msg.type != WSMsgType.TEXT:
                    break
                if msg.data == 'ack':
                    waiting = False
                    changed.set()
                elif msg.data == 'rebuild':
                    if self.frame or self.error:
                        self.rebuild.set()
                else:
                    try:
                        await self.tap(json.loads(msg.data))
                    except (ValueError, web.HTTPException):
                        await ws.send_json({'error': '点击失败，请稍后重试'})
        finally:
            self.clients.pop(ws, None)
            sender.cancel()
            await asyncio.gather(sender, return_exceptions=True)
        return ws


@web.middleware
async def local_only(request, handler):
    host = request.headers.get('Host', '')
    origin = request.headers.get('Origin')
    if (request.url.host not in ('127.0.0.1', 'localhost', '::1')
            or (origin and origin not in (f'http://{host}', f'https://{host}'))):
        raise web.HTTPForbidden()
    response = await handler(request)
    response.headers['Cache-Control'] = 'no-store'
    return response


async def page(request):
    return web.Response(text=(HERE / 'device.html').read_text(), content_type='text/html',
                        headers={'X-Frame-Options': 'DENY'})


def create_app(preview, watch=True):
    app = web.Application(middlewares=[local_only], client_max_size=2048)
    app.add_routes([web.get('/', page), web.get('/device.html', page),
                    web.get('/api/status', preview.http_status),
                    web.get('/api/frame', preview.http_frame),
                    web.post('/api/tap', preview.http_tap),
                    web.get('/api/stream', preview.stream)])
    if watch:
        app.cleanup_ctx.append(preview.lifecycle)
    app.on_shutdown.append(preview.shutdown)
    return app


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='在本机浏览器预览 HelloHarmony')
    parser.add_argument('--host', default='127.0.0.1', choices=('127.0.0.1', 'localhost', '::1'))
    parser.add_argument('--port', default=8767, type=int)
    args = parser.parse_args()
    web.run_app(create_app(Preview()), host=args.host, port=args.port, shutdown_timeout=3)
