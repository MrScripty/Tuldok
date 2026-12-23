"""Project-generated static SVG previews. Never expose a project document to the page."""
import base64
import re
from xml.etree import ElementTree as ET

from .errors import ProjectError

_NAMESPACE = 'http://www.w3.org/2000/svg'
_TAGS = {'svg', 'g', 'title', 'desc', 'rect', 'circle', 'ellipse', 'line', 'polyline', 'polygon', 'path', 'text'}
_LENGTHS = {'x', 'y', 'x1', 'x2', 'y1', 'y2', 'width', 'height', 'cx', 'cy', 'rx', 'ry', 'r',
            'stroke-width', 'opacity', 'fill-opacity', 'stroke-opacity', 'font-size'}
_NUMBER = re.compile(r'[-+]?(?:[0-9]{1,7}(?:\.[0-9]{0,16})?|\.[0-9]{1,16})(?:[eE][-+]?[0-9]{1,2})?')
_VALUES = {
    'fill': r'#[0-9a-fA-F]{3,8}|[A-Za-z]{1,32}',
    'stroke': r'#[0-9a-fA-F]{3,8}|[A-Za-z]{1,32}',
    'font-family': r"[A-Za-z0-9 ',_-]{1,100}",
    'shape-rendering': r'crispEdges|geometricPrecision|auto',
    'stroke-linejoin': r'round|bevel|miter',
    'stroke-linecap': r'butt|square|round',
    'paint-order': r'stroke',
    'font-weight': r'[1-9]00|normal|bold',
    'text-anchor': r'start|middle|end',
    'transform': r'(?:translate|scale|rotate|matrix)\([0-9eE., +\-]+\)',
    'viewBox': r'[0-9eE., +\-]+',
    'points': r'[0-9eE., +\-]+',
    'd': r'[0-9eE., +\-MmZzLlHhVvCcSsQqTtAa]+',
}


def _allowed(key, value):
    if key in ('width', 'height') and value == '100%':
        return True
    if key in _LENGTHS:
        return _NUMBER.fullmatch(value) and abs(float(value)) <= 100000
    return key in _VALUES and len(value) <= 32768 and re.fullmatch(_VALUES[key], value)


class _Drawing(ET.TreeBuilder):
    """Build only known geometry, stripping private data attributes and all namespace declarations."""
    count = depth = 0

    def start(self, tag, attrs):
        self.count += 1
        self.depth += 1
        if self.count > 10000 or self.depth > 32 or not tag.startswith('{' + _NAMESPACE + '}'):
            raise ValueError
        name = tag.split('}', 1)[1]
        if name not in _TAGS or (name == 'svg') != (self.depth == 1):
            raise ValueError
        plain = {}
        for key, value in attrs.items():
            if key in ('id', 'role', 'aria-labelledby') or key.startswith('data-'):
                continue
            # Drop the numeric alignment hint in exported charts. No CSS enters the preview.
            if key == 'style' and value == 'font-variant-numeric:tabular-nums':
                continue
            if not _allowed(key, value):
                raise ValueError
            plain[key] = value
        return super().start(name, plain)

    def end(self, tag):
        self.depth -= 1
        return super().end(tag.split('}', 1)[1])


def preview(raw):
    """Return only a reconstructed image. The original file digest stays on the source record."""
    try:
        # Check decoded UTF-8 before XML parsing. No declarations, DTDs or processing instructions.
        text = raw.decode('utf-8-sig')
        if '<!' in text or '<?' in text or '\0' in text:
            raise ValueError
        root = ET.fromstring(text, parser=ET.XMLParser(target=_Drawing()))
        width, height = (int(root.get(key, '0')) for key in ('width', 'height'))
        if not (1 <= width <= 4096 and 1 <= height <= 4096):
            raise ValueError
        for item in root.iter():
            if item.tag in ('text', 'title', 'desc'):
                # Chart labels may begin with a plain title tooltip.
                if len(item) and not (item.tag == 'text' and len(item) == 1 and item[0].tag == 'title'):
                    raise ValueError
                if sum(map(len, item.itertext())) > 2048:
                    raise ValueError
            elif (item.text or '').strip() or any((child.tail or '').strip() for child in item):
                raise ValueError
        root.set('xmlns', _NAMESPACE)
        svg = ET.tostring(root, encoding='utf-8')
        return dict(width=width, height=height, title=root.findtext('title', '').strip(),
                    svg_base64=base64.b64encode(svg).decode('ascii'))
    except (ValueError, ET.ParseError):
        raise ProjectError('Cannot preview this drawing. Use a static UTF-8 SVG with plain shapes and labels, '
                           'integer width and height up to 4096, and no scripts, links, styles or declarations. '
                           'You can still inspect the original output locally.', 'unsupported') from None
