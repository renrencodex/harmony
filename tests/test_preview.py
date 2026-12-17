"""Preview build rules and the browser protocol, without launching the SDK."""
import asyncio
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, patch

from preview.build import preview_records

try:
    from preview import device
    from preview.arkui import connect_images, unpack_frame
    from aiohttp import ClientConnectorError
    from aiohttp.test_utils import TestClient, TestServer
    from PIL import Image
except ModuleNotFoundError as exc:
    if exc.name not in ('aiohttp', 'PIL'):
        raise
    device = None


class RecordTests(unittest.TestCase):
    def test_only_page_records_change(self):
        records = ('a.ts;org.demo/entry/ets/pages/Home;esm;pages/Home.ts;entry\n'
                   'b.ts;org.demo/entry/ets/Helpers;esm;Helpers.ts;entry\n')
        result = preview_records(records, 'org.demo', 'entry', ['pages/Home'])
        self.assertEqual(result, records.replace('entry/ets/pages/', 'pages/'))
        with self.assertRaises(ValueError):
            preview_records(records, 'org.demo', 'entry', ['pages/Missing'])


@unittest.skipIf(device is None, '预览接口测试需要 preview/requirements.txt 中的依赖')
class PreviewTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.preview = device.Preview()
        self.preview.arkui.tap = AsyncMock()
        self.client = TestClient(TestServer(device.create_app(self.preview, watch=False)))
        await self.client.start_server()
        self.addAsyncCleanup(self.client.close)

    async def test_status_tap_and_frame(self):
        response = await self.client.get('/api/status')
        self.assertFalse((await response.json())['ready'])
        self.assertEqual((await self.client.get('/api/frame')).status, 503)
        coords = {'x': 0.5, 'y': 1}
        self.assertEqual((await self.client.post('/api/tap', json=coords)).status, 503)
        stream = io.BytesIO()
        Image.new('RGB', (780, 1688)).save(stream, 'JPEG')
        self.preview.update(stream.getvalue())
        frame = await self.client.get('/api/frame')
        self.assertEqual(frame.content_type, 'image/png')
        self.assertEqual(Image.open(io.BytesIO(await frame.read())).size, (780, 1688))
        self.assertEqual((await self.client.post('/api/tap', json=coords)).status, 204)
        self.preview.arkui.tap.assert_awaited_once_with(390, 1687)
        for payload in ([], {}, {'x': True, 'y': 0}, {'x': 0, 'y': 1.1}, {'x': -0.1, 'y': 0}):
            self.assertEqual((await self.client.post('/api/tap', json=payload)).status, 400)
        self.assertEqual((await self.client.post('/api/tap', data='{}')).status, 415)
        self.assertEqual(self.preview.arkui.tap.await_count, 1)

    async def test_forwarded_pages_and_apis_ignore_domain_headers(self):
        data = io.BytesIO()
        Image.new('RGB', (16, 32)).save(data, 'JPEG')
        self.preview.update(data.getvalue())
        for headers in ({'Host': 'preview.test:9898'},
                        {'Host': '127.0.0.1:8767', 'Origin': 'https://preview.test'},
                        {'Host': 'backend.test', 'Origin': 'https://mobile.test',
                         'X-Forwarded-Host': 'proxy.test, edge.test'},
                        {'Origin': 'null'}):
            with self.subTest(headers=headers):
                for path in ('/', '/device.html'):
                    page = await self.client.get(path, headers=headers)
                    self.assertEqual(page.status, 200)
                    self.assertIn('api/video', await page.text())
                    self.assertEqual(page.headers['Cache-Control'], 'no-store')
                    self.assertNotIn('X-Frame-Options', page.headers)
                for path in ('/api/status', '/api/frame'):
                    self.assertEqual((await self.client.get(path, headers=headers)).status, 200)
                tap = await self.client.post('/api/tap', headers=headers, json={'x': 0.5, 'y': 1})
                self.assertEqual(tap.status, 204)

    async def test_websocket_accepts_different_or_missing_origin(self):
        for headers in ({'Host': 'preview.test:9898'},
                        {'Host': '127.0.0.1:8767', 'Origin': 'https://preview.test'},
                        {'Host': 'backend.test', 'Origin': 'https://mobile.test',
                         'X-Forwarded-Host': 'proxy.test'},
                        {'Origin': 'null'}):
            for path in ('/api/stream', '/api/video?image=webp'):
                with self.subTest(headers=headers, path=path):
                    async with self.client.ws_connect(path, headers=headers) as ws:
                        self.assertFalse((await ws.receive_json(timeout=2))['ready'])

    async def test_browser_profiles_and_native_taps(self):
        data = io.BytesIO()
        Image.new('RGB', (780, 1688), '#235abc').save(data, 'JPEG')
        original = data.getvalue()
        for name, size in [('low', (296, 640)), ('balanced', (370, 800)), ('high', (555, 1200))]:
            preview = device.Preview(name)
            preview.update(original)
            preview.update(original)
            self.assertEqual(preview.version, 1)
            async with TestClient(TestServer(device.create_app(preview, watch=False))) as client:
                async with client.ws_connect('/api/video?image=webp') as ws:
                    frame = await ws.receive_bytes(timeout=2)
                    with Image.open(io.BytesIO(frame)) as image:
                        self.assertEqual(image.format, 'WEBP' if device.WEBP else 'JPEG')
                        self.assertEqual(image.size, size)
                    status = await (await client.get('/api/status')).json()
                    self.assertEqual((status['stream_width'], status['stream_height']), size)
                    self.assertEqual((status['quality'], status['max_fps']), (name, 15))
                    self.assertEqual((status['width'], status['height']), (780, 1688))
                    preview.arkui.tap = AsyncMock()
                    await ws.send_json({'x': 0.5, 'y': 1})
                    await ws.send_str('rebuild')
                    await asyncio.wait_for(preview.rebuild.wait(), 2)
                    preview.arkui.tap.assert_awaited_once_with(390, 1687)
                async with client.ws_connect('/api/stream') as legacy:
                    self.assertEqual(await legacy.receive_bytes(timeout=2), original)

    async def test_jpeg_fallback_and_encoding_shared(self):
        data = io.BytesIO()
        Image.new('RGB', (780, 1688)).save(data, 'JPEG')
        self.preview.update(data.getvalue())
        picture = self.preview.frame
        with patch.object(device, 'WEBP', False), patch.object(picture, '_encode',
                                                              wraps=picture._encode) as encode:
            async with self.client.ws_connect('/api/video?image=webp') as a, \
                    self.client.ws_connect('/api/video') as b:
                first, second = await asyncio.gather(a.receive_bytes(timeout=2), b.receive_bytes(timeout=2))
                self.assertEqual(first, second)
                self.assertTrue(first.startswith(b'\xff\xd8'))
                encode.assert_called_once_with('jpeg')

    async def test_stream_acks_and_rebuild(self):
        async with self.client.ws_connect('/api/stream') as ws:
            self.assertFalse((await ws.receive_json(timeout=2))['ready'])
            self.preview.update(b'one')
            self.assertEqual(await ws.receive_bytes(timeout=2), b'one')
            start = asyncio.get_running_loop().time()
            self.preview.update(b'two')
            await asyncio.sleep(0)
            self.preview.update(b'three')
            await ws.send_str('ack')
            self.assertEqual(await ws.receive_bytes(timeout=2), b'three')
            self.assertGreaterEqual(asyncio.get_running_loop().time() - start, 1 / device.MAX_FPS - 0.01)
            await ws.send_json({'x': 1, 'y': 0})
            await ws.send_str('rebuild')
            await asyncio.wait_for(self.preview.rebuild.wait(), 2)
            self.preview.arkui.tap.assert_awaited_once_with(779, 0)
            self.preview.status('预览失败', '模拟编译失败')
            self.assertEqual((await ws.receive_json(timeout=2))['error'], '模拟编译失败')
            self.assertEqual((await self.client.get('/api/frame')).status, 503)

    def test_previewer_packet(self):
        header = bytes.fromhex('12345678 0000030c 00000698') + bytes(28)
        jpeg = b'\xff\xd8test\xff\xd9'
        self.assertEqual(unpack_frame(header + jpeg), jpeg)
        for bad in (b'', bytes(40) + jpeg, header + jpeg[:-1], header + b'wrong'):
            with self.assertRaises(ValueError):
                unpack_frame(bad)

    async def test_sdk_port_startup_race(self):
        client = AsyncMock()
        refused = ClientConnectorError(None, ConnectionRefusedError(111, 'not listening'))
        client.ws_connect.side_effect = [refused, 'connected']
        self.assertEqual(await connect_images(client, 'http://127.0.0.1'), 'connected')
        self.assertEqual(client.ws_connect.await_count, 2)
        client.ws_connect.side_effect = ClientConnectorError(None, OSError(13, 'permission denied'))
        with self.assertRaises(ClientConnectorError):
            await connect_images(client, 'http://127.0.0.1')
        self.assertEqual(client.ws_connect.await_count, 3)

    def test_watch_inputs(self):
        with TemporaryDirectory() as d:
            root = Path(d) / 'HelloHarmony'
            page = root / 'entry/src/main/ets/pages/Index.ets'
            page.parent.mkdir(parents=True)
            page.write_text('one')
            before = device.source_stamp(root)
            (root / 'entry/build').mkdir()
            (root / 'entry/build/check.log').write_text('ignored')
            self.assertEqual(device.source_stamp(root), before)
            page.write_text('edited')
            self.assertNotEqual(device.source_stamp(root), before)
            page.unlink()
            self.assertEqual(device.source_stamp(root), [])
            for name in ('LICENSE', 'NOTICE'):
                path = root.parent / name
                path.write_text('updated')
                self.assertEqual([item[0] for item in device.source_stamp(root)], [str(path)])
                path.unlink()
