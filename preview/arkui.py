"""Headless OpenHarmony Previewer lifecycle, image stream and input protocol."""
import asyncio
from contextlib import asynccontextmanager, suppress
import json
import os
from pathlib import Path
import re
import secrets
import signal
import socket
import struct
import sys
import tempfile

import aiohttp


HERE = Path(__file__).resolve().parent
# Linux Ark validates both the bundle prefix and the presence of '.abc' in the path.
BUNDLES = Path('/data/storage/el1/bundle') / f'harmony-{os.getuid()}'
WIDTH, HEIGHT = 780, 1688


@asynccontextmanager
async def process(*args, cwd, **kwargs):
    child = await asyncio.create_subprocess_exec(
        *args, cwd=cwd, start_new_session=True, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT, **kwargs)
    try:
        yield child
    finally:
        # A build includes Node workers. A renderer includes Xvfb and Previewer.
        if child.returncode is None:
            with suppress(ProcessLookupError):
                os.killpg(child.pid, signal.SIGTERM)
            try:
                await asyncio.wait_for(child.communicate(), 2)
            except asyncio.TimeoutError:
                with suppress(ProcessLookupError):
                    os.killpg(child.pid, signal.SIGKILL)
                await child.communicate()


async def build(work, app):
    async with process(sys.executable, HERE / 'build.py', work, app, cwd=HERE.parent) as child:
        output, _ = await asyncio.wait_for(child.communicate(), 180)
    if child.returncode:
        log = re.sub(r'\x1b\[[0-9;]*m', '', output.decode(errors='replace'))
        start = log.find('ERROR:')
        raise RuntimeError(log[start:start+1200] if start >= 0 else log[-1200:])


def unpack_frame(packet):
    # 40-byte network-order header, then a JPEG from the SDK's virtual screen.
    if (len(packet) < 44 or struct.unpack_from('>III', packet) != (0x12345678, WIDTH, HEIGHT)
            or packet[40:42] != b'\xff\xd8' or not packet.endswith(b'\xff\xd9')):
        raise ValueError('预览器返回了不支持的图像格式')
    return packet[40:]


async def connect_images(client, url):
    # The SDK can announce the image port just before it starts accepting connections.
    for attempt in range(7):
        try:
            return await client.ws_connect(url, protocols=['ws'], max_msg_size=8 << 20)
        except aiohttp.ClientConnectorError as exc:
            if attempt == 6 or not isinstance(exc.os_error, ConnectionRefusedError):
                raise
            await asyncio.sleep(min(0.05 * 2**attempt, 0.5))


async def check_logs(stream):
    # Stop immediately on engine failure. Some SDK versions repeat a crash indefinitely.
    tail = b''
    while data := await stream.read(8192):
        combined = tail + data
        for error in (b'[JsEngine Crash]', b'Error message:', b'failed to create page in LoadPage',
                      b'Invalid input assetPath', b'InitGlfwEnv failed', b'Fatal glibc error'):
            if error in combined:
                reason = combined[combined.index(error):].splitlines()[0][:350]
                raise RuntimeError(reason.decode(errors='replace'))
        tail = combined[-1024:]
    raise RuntimeError('预览器已退出 ' + tail.decode(errors='replace').strip()[-450:])


class ArkUI:
    def __init__(self):
        self.writer = None
        self.lock = asyncio.Lock()

    async def tap(self, x, y):
        async with self.lock:
            writer = self.writer
            if writer is None or writer.is_closing():
                raise ConnectionError('预览器未连接')
            for command in ('MousePress', 'MouseRelease'):
                payload = dict(version='1.0.1', command=command, type='action', args=dict(x=x, y=y))
                writer.write(json.dumps(payload).encode() + b'\0')
                await writer.drain()
                if command == 'MousePress':
                    await asyncio.sleep(0.045)

    async def images(self, server, port, token, on_frame):
        conn, _ = await asyncio.wait_for(asyncio.get_running_loop().sock_accept(server), 15)
        server.close()
        reader, writer = await asyncio.open_unix_connection(sock=conn)
        self.writer = writer
        try:
            async def announced():
                while True:
                    message = json.loads((await reader.readuntil(b'\0'))[:-1])
                    if message.get('MessageType') == 'imageWebsocket':
                        return int(message['args']['port'])

            if await asyncio.wait_for(announced(), 10) != port:
                raise RuntimeError('预览器未能打开图像端口')
            # Drain inspector notifications and input acknowledgements independently of images.
            async def drain():
                while await reader.read(65536):
                    pass

            drain_task = asyncio.create_task(drain())
            try:
                async with aiohttp.ClientSession() as client:
                    url = f'http://127.0.0.1:{port}/{token}'
                    async with await connect_images(client, url) as ws:
                        on_frame(unpack_frame(await ws.receive_bytes(timeout=25)))
                        async for msg in ws:
                            if msg.type == aiohttp.WSMsgType.BINARY:
                                on_frame(unpack_frame(msg.data))
                        raise RuntimeError('预览器图像连接已断开')
            finally:
                drain_task.cancel()
                await asyncio.gather(drain_task, return_exceptions=True)
        finally:
            self.writer = None
            writer.close()

    async def render(self, work, app, on_frame):
        launch = json.loads((work / 'launch.json').read_text())
        name = 'harmony-' + secrets.token_hex(12)
        pipe = Path('/tmp') / (name + '_commandPipe')
        token = secrets.token_hex(16)
        with socket.socket() as temp:
            temp.bind(('127.0.0.1', 0))
            port = temp.getsockname()[1]
        size = [str(WIDTH), str(HEIGHT)]
        args = ['xvfb-run', '-a', '-s', f'-screen 0 {WIDTH}x{HEIGHT}x24 -nolisten tcp',
                'env', f'LD_LIBRARY_PATH={work / "bin"}', 'LIBGL_ALWAYS_SOFTWARE=1',
                './Previewer', '-s', name, '-j', app / 'ets', '-arp', app,
                '-pm', 'Stage', '-n', launch['module'], '-bn', launch['bundle'],
                '-av', 'ACE_2_0', '-url', launch['page'], '-pages', launch['profile'],
                '-device', 'phone', '-shape', 'rect', '-sd', '320', '-or', *size, '-cr', *size,
                '-l', 'zh_CN', '-o', 'portrait', '-cm', 'light', '-lws', str(port), '-sid', token,
                '-sm', 'dynamic', '-refresh', 'full', '-card', 'false']
        with socket.socket(socket.AF_UNIX) as server:
            server.bind(str(pipe))
            try:
                pipe.chmod(0o600)
                server.setblocking(False)
                server.listen(1)
                async with process(*args, cwd=work / 'bin', env=dict(os.environ, TMPDIR=str(work))) as child:
                    jobs = [asyncio.create_task(check_logs(child.stdout)),
                            asyncio.create_task(self.images(server, port, token, on_frame))]
                    try:
                        done, _ = await asyncio.wait(jobs, return_when=asyncio.FIRST_COMPLETED)
                        for job in done:
                            job.result()
                    finally:
                        for job in jobs:
                            job.cancel()
                        await asyncio.gather(*jobs, return_exceptions=True)
            finally:
                pipe.unlink(missing_ok=True)

    async def run(self, status, on_frame):
        status('正在编译 ArkTS 和资源…')
        BUNDLES.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir='/tmp', prefix='arkui-') as work, \
                tempfile.TemporaryDirectory(dir=BUNDLES, suffix='.abc') as bundle:
            app = Path(bundle) / 'entry'
            await build(Path(work), app)
            status('正在启动 ArkUI 预览器…')
            await self.render(Path(work), app, on_frame)
