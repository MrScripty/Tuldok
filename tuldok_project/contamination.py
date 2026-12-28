"""Compare verified records from two pinned products, without opening project code."""
from collections import Counter
from hashlib import sha256
import heapq
import io
from itertools import chain
import unicodedata

from source_groups import SplitError, connected_components
from . import documents, freeze_groups, image_pixels, inside, integrity, near_images
from .errors import ProjectError

FORMAT = 'tuldok_contamination_v1'
LIST_BYTES = 32 << 20
TEXT_BYTES = 1 << 20
TOTAL_TEXT_BYTES = 32 << 20
MAX_RECORDS = 200_000
MAX_LINKS = 1_000_000
MAX_PHRASES = 1_000_000


def _invalid(message):
    raise ProjectError(message, 'invalid')


def _records(listing):
    for number, line in enumerate(io.BytesIO(listing), 1):
        if len(line) > inside.LINE_BYTES:
            _invalid(f'Line {number} of records.jsonl exceeds 64 KiB.')
        if not line.strip():
            continue
        try:
            record = inside.list_entry(documents.decode(line))
        except (ValueError, RecursionError):
            _invalid(f'Invalid JSON record on line {number} of records.jsonl.')
        if isinstance(record, str):
            _invalid(f'Invalid record on line {number} of records.jsonl. {record}')
        yield record


def _verified(product):
    """Bind list and payloads to the very same tree, including files lacking individual hashes."""
    root, digest = product['directory'], product['content_sha256']
    listing = integrity.verified_files(root, digest, [inside.RECORD_LIST], limit=LIST_BYTES)[inside.RECORD_LIST]
    ids, files, texts = set(), {}, set()
    for record in _records(listing):
        if record['id'] in ids:
            _invalid(f'Duplicate record ID {record["id"]!r}.')
        ids.add(record['id'])
        if len(ids) > MAX_RECORDS:
            _invalid(f'More than {MAX_RECORDS:,} records. Use a smaller product.')
        path = record['path']
        if path:
            if '!' in path:
                _invalid(f'Extract the archive member for {record["id"]!r} before checking overlap.')
            files[path] = None
            if record['kind'] == 'text':
                texts.add(path)
    # A second verified walk only when the manifest points to files. Never resolve
    # a path supplied by a record outside the tree walk.
    bodies = integrity.verified_files(root, digest, texts, limit=TEXT_BYTES, total_limit=TOTAL_TEXT_BYTES,
                                      digests=files) if files else {}
    remaining = TOTAL_TEXT_BYTES
    for record in _records(listing):
        path = record['path']
        actual = files[path] if path else sha256(record['text'].encode()).hexdigest()
        if actual is None:
            _invalid(f'Missing file for record {record["id"]!r}.')
        if record['sha256'] is not None and record['sha256'] != actual:
            _invalid(f'Record {record["id"]!r} disagrees with its sha256. Rebuild the product.')
        record['hash'] = actual
        passages = [record['text']] if record['text'] else []
        if path and record['kind'] == 'text':
            remaining -= len(bodies[path])
            if remaining < 0:
                _invalid('Repeated text files exceed the text inspection limit.')
            try:
                passages.append(bodies[path].decode('utf-8'))
            except UnicodeDecodeError:
                _invalid(f'Text file for {record["id"]!r} must be UTF-8.')
        yield record, passages


def _phrases(words, width):
    # Fixed-size word hashes keep windows unambiguous and long words cheap to slide over.
    tokens = b''.join(sha256(word.encode()).digest() for word in words)
    for start in range(0, len(tokens) - 32 * (width - 1), 32):
        yield sha256(tokens[start:start + 32 * width]).digest()


def _remember(index, key, identifier):
    index[key] = min(identifier, index.get(key, identifier))


def _text_keys(passages, coverage, width):
    """Count eligible rows once, even with multiple text fields."""
    has_text = has_phrase = False
    for passage in passages:
        words = unicodedata.normalize('NFKC', passage).casefold().split()
        if not words:
            continue
        has_text = True
        yield 'normalized_text', sha256(' '.join(words).encode()).digest()
        if coverage is not None and width and len(words) >= width:
            has_phrase = True
            for key in _phrases(words, width):
                yield 'phrase', key
    if coverage is not None:
        coverage['with_text'] += int(has_text)
        coverage['with_phrase'] += int(has_phrase)


class _Comparison:
    """Index benchmark keys first. Retain only one training witness per key."""

    def __init__(self, fields, width, check_images, image_rmse):
        self.fields, self.width = fields, width
        self.check_images = check_images
        self.near = near_images.Search(image_rmse) if image_rmse is not None else None
        if self.near and not check_images:
            _invalid('Image RMSE requires decoded image pixel checks.')
        self.training = []
        self.witnesses = {}
        self.cases = {}
        self.links = self.phrases = 0

    def _edges(self, side, product, coverage):
        training = side == 'training'
        images = image_pixels.Index(product['directory'], self.check_images, audit=True,
                                    capture=self.near.capture if self.near else None)
        for record, passages in _verified(product):
            identifier = record['id']
            selected = coverage['split'] is None or record['split'] == coverage['split']
            coverage['records'] += 1
            if selected:
                coverage['selected'] += 1
                if training:
                    self.training.append(identifier)
                else:
                    self.cases[identifier] = []
            links = []
            pixels = images.observe(record, selected)
            if self.near and selected and pixels is not None:
                self.near.observe(training, identifier, pixels)
            keys = chain(freeze_groups.record_links(record, self.fields, pixels=pixels),
                         _text_keys(passages, coverage if selected else None, self.width))
            for key in keys:
                # Excerpts are direct evidence only. A common phrase should never
                # merge unrelated documents into a single source family.
                if key[0] != 'phrase':
                    links.append(key)
                    self.links += 1
                    if self.links > MAX_LINKS:
                        _invalid(f'Exceeded {MAX_LINKS:,} record links. Use smaller products.')
                elif not training:
                    self.phrases += 1
                    if self.phrases > MAX_PHRASES:
                        _invalid(f'Exceeded {MAX_PHRASES:,} benchmark phrases. Use a smaller benchmark.')
                if not selected:
                    continue
                if not training:
                    self.cases[identifier].append(key)
                    self.witnesses[key] = None
                elif key in self.witnesses:
                    previous = self.witnesses[key]
                    if previous is None or identifier < previous:
                        self.witnesses[key] = identifier
            yield side + '/' + identifier, links
        if images.images:
            coverage['image_pixels'] = images.report()

    def read(self, side, product, coverage):
        try:
            yield from self._edges(side, product, coverage)
            if not coverage['selected']:
                _invalid('No records selected. Check the split name or select the whole product.')
            if self.width and not coverage['with_phrase']:
                _invalid(f'No selected text contains {self.width} words. Review the phrase length.')
        except (ProjectError, SplitError) as error:
            _invalid(f'{side} run {product["id"]}. {error}')
        except (OSError, RecursionError, ValueError) as error:
            raise ProjectError(f'Cannot verify {side} run {product["id"]}. Check the product digest, '
                               'records.jsonl (32 MiB), file access and UTF-8 text files '
                               '(1 MiB each, 32 MiB total).', 'invalid') from error

    def results(self, roots, limit):
        examples, counts = {}, Counter()
        groups = {}
        for identifier in self.training:
            _remember(groups, roots['training/' + identifier], identifier)
        for identifier, keys in self.cases.items():
            hits = {}
            for key in keys:
                if self.witnesses[key] is not None:
                    _remember(hits, key[0], self.witnesses[key])
            group = roots['benchmark/' + identifier]
            if group in groups and not hits.keys() - {'phrase'}:
                hits['connected'] = groups[group]
            if hits:
                examples[identifier] = hits
                counts.update(hits.keys())
        shown = [dict(benchmark=key, training_by_reason=examples[key]) for key in heapq.nsmallest(limit, examples)]
        return dict(status='overlap' if examples else 'no_match', matched=len(examples),
                    by_reason=dict(sorted(counts.items())), examples=shown, truncated=len(shown) < len(examples))


def _coverage(product, split):
    return dict(run=product['id'], reference=product['reference'], content_sha256=product['content_sha256'],
                split=split, records=0, selected=0, with_text=0, with_phrase=0)


def compare(training, benchmark, *, train_split=None, benchmark_split=None, group_by=None, phrase_words=None,
            image_pixels=True, image_rmse=None, image_review=None, image_offset=0, limit=20):
    """Check all rows by default. Only matching examples are truncated, never the search."""
    if type(image_offset) is not int or not 0 <= image_offset < MAX_RECORDS:
        _invalid(f'Choose an image offset from 0 to {MAX_RECORDS - 1}.')
    if (image_review is not None or image_offset) and image_rmse is None:
        _invalid('Choose --image-rmse or image_rmse before requesting image review or paging.')
    for split in (train_split, benchmark_split):
        if split is not None and (not isinstance(split, str) or not documents.NAME.fullmatch(split) or len(split) > 32):
            _invalid('Choose a split name of 1 to 32 lowercase letters, digits, dots, hyphens or underscores.')
    if group_by is not None and not freeze_groups.valid_fields(group_by):
        _invalid(freeze_groups.FIELDS_HELP)
    if phrase_words is not None and (type(phrase_words) is not int or not 2 <= phrase_words <= 64):
        _invalid('Choose a phrase length from 2 to 64 words.')
    if type(limit) is not int or not 1 <= limit <= 1000:
        _invalid('Choose a limit from 1 to 1000 examples.')
    fields = sorted(group_by or [])
    comparison = _Comparison(fields, phrase_words, image_pixels, image_rmse)
    left, right = _coverage(training, train_split), _coverage(benchmark, benchmark_split)

    def edges():
        yield from comparison.read('benchmark', benchmark, right)
        yield from comparison.read('training', training, left)

    results = comparison.results(connected_components(edges()), limit)
    if comparison.near:
        results['near_images'] = comparison.near.report(limit, image_offset)
        if not results['matched'] and results['near_images']['candidates']:
            results['status'] = 'review'
    report = dict(format=FORMAT, training=left, benchmark=right, group_by=fields, phrase_words=phrase_words,
                  unicode_version=unicodedata.unidata_version, independence='unknown', **results)
    if image_review is not None:
        from .image_review import publish
        publish(image_review, report, training, benchmark)
    return report


def products(project, training, benchmark):
    from . import builds
    return builds.inspection_product(project, training), builds.inspection_product(project, benchmark)


def audit(project, training, benchmark, **options):
    return compare(*products(project, training, benchmark), **options)
