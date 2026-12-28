"""Publish a private, self-contained review of a completed image search."""
import base64
import io
import json
import os
from pathlib import Path
import secrets
import tempfile

from source_groups import SplitError
from . import image_pixels
from .errors import ProjectError

PREVIEW_EDGE = 1024
MAX_PREVIEW_BYTES = 24 << 20


def _preview(rgb):
    from PIL import Image
    scale = min(1, PREVIEW_EDGE / max(rgb.size))
    size = tuple(max(1, round(n * scale)) for n in rgb.size)
    buffer = io.BytesIO()
    with rgb.resize(size, Image.Resampling.LANCZOS, reducing_gap=4.0) as preview:
        preview.info.clear()
        preview.save(buffer, format='PNG')
    return dict(width=rgb.width, height=rgb.height, preview=list(size),
                png=base64.b64encode(buffer.getvalue()).decode('ascii'))


def _collect(report, training, benchmark):
    from .contamination import _verified
    near = report['near_images']
    wanted = dict(training=set(), benchmark=set())
    for row in near['examples']:
        wanted['benchmark'].add(row['benchmark'])
        wanted['training'].update(item['training'] for item in [row, *row['alternatives']])
    images = {}
    remaining = MAX_PREVIEW_BYTES

    def capture(digest, rgb):
        nonlocal remaining
        if digest not in images:
            item = _preview(rgb)
            remaining -= len(item['png'])
            if remaining < 0:
                raise SplitError('Image previews exceed 24 MiB. Reduce --limit or narrow the input products.')
            images[digest] = item

    records = {}
    for side, product in [('training', training), ('benchmark', benchmark)]:
        records[side] = {}
        if not wanted[side]:
            continue
        index = image_pixels.Index(product['directory'], True, audit=True, capture=capture)
        for record, _ in _verified(product, report.get('corpus_mib')):
            identifier = record['id']
            if identifier in wanted[side]:
                pixels = index.observe(record, True)
                records[side][identifier] = dict(sha256=record['hash'], pixels=pixels)
        if records[side].keys() != wanted[side]:
            raise SplitError('The candidate records changed. Repeat the audit.')
    return dict(report=report, records=records, images=images)


def publish(path, report, training, benchmark):
    """Verify the pinned products again. Never include an original file, path or executable markup from a record."""
    try:
        target = Path(path)
        if target.suffix.lower() != '.html':
            raise ProjectError('Choose a new .html file for the image review.', 'invalid')
        target = target.parent.resolve(strict=True) / target.name
        if any(Path(p['directory']).resolve() in target.parents for p in (training, benchmark)):
            raise ProjectError('Save the image review outside the input products.', 'invalid')
        payload = _collect(report, training, benchmark)
        template = Path(__file__).with_suffix('.html').read_text(encoding='utf-8')
        encoded = json.dumps(payload, allow_nan=False, separators=(',', ':')).replace('<', r'\u003c')
        page = template.replace('@@NONCE@@', secrets.token_urlsafe(18)).replace('@@DATA@@', encoded)
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=target.parent) as stream:
            stream.write(page)
            stream.flush()
            os.fsync(stream.fileno())
            os.link(stream.name, target)
    except FileExistsError:
        raise ProjectError('The review file already exists. Choose a new path.', 'target-exists') from None
    except SplitError as exc:
        raise ProjectError(str(exc), 'invalid') from exc
    except (OSError, TypeError, ValueError, RuntimeError) as exc:
        raise ProjectError('Cannot save the image review. Verify both input products and choose a new file '
                           'in a writable directory.', 'invalid') from exc
