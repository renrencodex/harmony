"""Preview build rules and the browser protocol, without launching the SDK."""
import asyncio
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock

from preview.build import preview_records

try:
    from preview import device
    from preview.arkui import unpack_frame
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

    async def test_local_access_only(self):
        page = await self.client.get('/')
        self.assertIn('api/stream', await page.text())
        self.assertEqual(page.headers['Cache-Control'], 'no-store')
        for headers in ({'Origin': 'https://example.org'}, {'Host': 'example.org'}):
            for path in ('/api/stream', '/api/frame'):
                self.assertEqual((await self.client.get(path, headers=headers)).status, 403)

    async def test_stream_acks_and_rebuild(self):
        async with self.client.ws_connect('/api/stream') as ws:
            self.assertFalse((await ws.receive_json(timeout=2))['ready'])
            self.preview.update(b'one')
            self.assertEqual(await ws.receive_bytes(timeout=2), b'one')
            self.preview.update(b'two')
            await asyncio.sleep(0)
            self.preview.update(b'three')
            await ws.send_str('ack')
            self.assertEqual(await ws.receive_bytes(timeout=2), b'three')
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

    def test_watch_inputs(self):
        with TemporaryDirectory() as d:
            root = Path(d)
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
