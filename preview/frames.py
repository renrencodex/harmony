"""Encode the SDK's original JPEG only when a viewer requests a different format."""
import asyncio
import io
from dataclasses import dataclass

from PIL import Image, features


MAX_FPS = 15
WEBP = features.check('webp')


@dataclass(frozen=True)
class Quality:
    max_size: int
    quality: int


PROFILES = {
    'low': Quality(640, 70),
    'balanced': Quality(800, 78),
    'high': Quality(1200, 85),
}


class Picture:
    def __init__(self, jpeg, profile):
        self.jpeg = jpeg
        self.profile = profile
        self.encodings = {}

    def _encode(self, codec):
        buffer = io.BytesIO()
        with Image.open(io.BytesIO(self.jpeg), formats=['JPEG']) as image:
            if codec == 'png':
                # Keep /api/frame at the native resolution for inspection.
                image.save(buffer, 'PNG', compress_level=2)
            else:
                image.thumbnail((self.profile.max_size,) * 2, Image.Resampling.LANCZOS)
                image.save(buffer, codec, quality=self.profile.quality, method=2)
        return buffer.getvalue()

    async def encode(self, codec):
        if codec == 'original':
            return self.jpeg
        # Multiple viewers can share one encoding even if one of them disconnects.
        if codec not in self.encodings:
            self.encodings[codec] = asyncio.create_task(asyncio.to_thread(self._encode, codec))
        return await asyncio.shield(self.encodings[codec])
