"""Bounded, verified image reads for catalog-compatible project split and overlap checks."""
from hashlib import sha256
import io
import os
import struct

from source_groups import SplitError, rgb_digest
from . import documents, folder

POLICY = 'oriented-rgb-v1'
MAX_BYTES = 25 << 20
MAX_PIXELS = 40_000_000
MAX_AUDIT_PIXELS = 4_000_000_000
FORMATS = ('PNG', 'JPEG', 'WEBP', 'BMP', 'GIF')


def _read(root, path):
    if documents.relative_path_problem(path) or '!' in path:
        raise SplitError('Use a regular image file under the product directory.')
    *parts, name = path.split('/')
    fd = os.open(root, folder.DIRECTORY_FLAGS)
    try:
        for part in parts:
            child = os.open(part, folder.DIRECTORY_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = child
        return folder.read(fd, name, MAX_BYTES)
    finally:
        os.close(fd)


def _decode(raw, remaining, capture=None):
    def inspect(rgb):
        digest = rgb_digest(rgb)
        if capture is not None:
            capture(digest, rgb)
        return digest, size

    try:
        from PIL import Image, ImageFile, ImageOps
    except ImportError as exc:
        raise SplitError('Install Pillow in the Tuldok application interpreter for RGB checks.') from exc
    if ImageFile.LOAD_TRUNCATED_IMAGES:
        raise SplitError('Use a fresh interpreter with strict Pillow decoding.')
    try:
        with Image.open(io.BytesIO(raw), formats=FORMATS) as source:
            size = source.width * source.height
            if size > MAX_PIXELS:
                raise SplitError(f'Use images of at most {MAX_PIXELS:,} pixels.')
            if remaining is not None and size > remaining:
                raise SplitError(f'Exceeds {MAX_AUDIT_PIXELS:,} decoded pixels per product. Audit smaller products.')
            if getattr(source, 'is_animated', False):
                raise SplitError('Extract individual frames and declare a shared source for animated images.')
            source.load()
            ImageOps.exif_transpose(source, in_place=True)
            if source.mode == 'RGB':
                return inspect(source)
            with source.convert('RGB') as rgb:
                return inspect(rgb)
    except SplitError:
        raise
    except (Image.DecompressionBombError, OSError, ValueError, TypeError, SyntaxError, OverflowError,
            IndexError, KeyError, struct.error) as exc:
        raise SplitError('Use a readable still PNG, JPEG, WebP, BMP or GIF.') from exc


class Index:
    """Only retain digests. The caller verifies the encoded hash of every occurrence."""

    def __init__(self, root, enabled, *, audit=False, capture=None):
        if type(enabled) is not bool:
            raise SplitError('Use true or false for image_pixels.')
        self.root = root
        self.enabled = enabled
        self.by_hash = {}
        self.images = 0
        self.selected = 0
        self.total_pixels = 0
        self.audit = audit
        self.capture = capture

    def observe(self, record, selected):
        if record['kind'] != 'image':
            return None
        self.images += 1
        self.selected += int(selected)
        if not self.enabled:
            return None
        digest = record['hash']
        if digest not in self.by_hash:
            try:
                raw = _read(self.root, record['path'])
                if sha256(raw).hexdigest() != digest:
                    raise SplitError('Image bytes changed since verification.')
                remaining = MAX_AUDIT_PIXELS - self.total_pixels if self.audit else None
                self.by_hash[digest], size = _decode(raw, remaining, self.capture)
                self.total_pixels += size
            except (folder.Unsafe, OSError) as exc:
                raise SplitError(f"Cannot read image {record['id']!r}. Check the 25 MiB limit, links and access.") from exc
            except SplitError as exc:
                raise SplitError(f"Cannot compare pixels of image {record['id']!r}. {exc}") from exc
        return self.by_hash[digest]

    def report(self):
        report = dict(method=POLICY if self.enabled else 'bytes_only', records=self.images, selected=self.selected,
                      decoded=len(self.by_hash), decoded_pixels=self.total_pixels)
        if self.by_hash:
            from PIL import Image, features
            report.update(distinct_rgb=len(set(self.by_hash.values())), pillow=Image.__version__,
                          codecs={key: features.version(key) for key in ('jpg', 'libjpeg_turbo', 'webp', 'zlib')})
        return report
