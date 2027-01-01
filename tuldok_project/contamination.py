"""Compare verified records from two pinned products, without opening project code."""
from collections import Counter
from hashlib import sha256
import heapq
from itertools import chain
import os
import unicodedata

from source_groups import SplitError, connected_components
from . import documents, folder, freeze_groups, image_pixels, inside, integrity, near_images
from .errors import ProjectError

FORMAT = 'tuldok_contamination_v1'
LIST_BYTES = 32 << 20
TEXT_BYTES = 1 << 20
TOTAL_TEXT_BYTES = 32 << 20
MAX_CORPUS_MIB = 4096
MAX_PATH_BYTES = 32 << 20
MAX_RECORDS = 200_000
MAX_LINKS = 1_000_000
MAX_PHRASES = 1_000_000


def _invalid(message):
    raise ProjectError(message, 'invalid')


def _records(root, expected, limit, coverage=None):
    """Consume to EOF before using results. Check the exact bytes parsed on each pass."""
    directory = os.open(root, folder.DIRECTORY_FLAGS)
    digest = sha256()
    size = number = 0
    try:
        with folder.regular_file(directory, inside.RECORD_LIST, limit) as fd, os.fdopen(fd, 'rb', closefd=False) as stream:
            while line := stream.readline(min(inside.LINE_BYTES, limit - size) + 1):
                size += len(line)
                number += 1
                if size > limit:
                    _invalid('records.jsonl grew beyond the corpus budget.')
                if len(line) > inside.LINE_BYTES:
                    _invalid(f'Line {number} of records.jsonl exceeds 64 KiB.')
                digest.update(line)
                if not line.strip():
                    continue
                try:
                    record = inside.list_entry(documents.decode(line))
                except (ValueError, RecursionError):
                    _invalid(f'Invalid JSON record on line {number} of records.jsonl.')
                if isinstance(record, str):
                    _invalid(f'Invalid record on line {number} of records.jsonl. {record}')
                yield record
    except folder.Unsafe as exc:
        _invalid(f'Cannot read records.jsonl. {exc} For larger manifests set --corpus-mib or corpus_mib.')
    finally:
        os.close(directory)
    if digest.hexdigest() != expected:
        _invalid('The records.jsonl bytes changed since verification. Rebuild the product.')
    if coverage is not None:
        coverage['manifest_bytes'] = size


def _payloads(root, expected, limit):
    ids, files = set(), {}
    path_bytes = 0
    for record in _records(root, expected, limit):
        if record['id'] in ids:
            _invalid(f'Duplicate record ID {record["id"]!r}.')
        ids.add(record['id'])
        if len(ids) > MAX_RECORDS:
            _invalid(f'More than {MAX_RECORDS:,} records. Use a smaller product.')
        path = record['path']
        if path and path not in files:
            if '!' in path:
                _invalid(f'Extract the archive member for {record["id"]!r} before checking overlap.')
            path_bytes += len(path.encode())
            if path_bytes > MAX_PATH_BYTES:
                _invalid('Distinct payload paths exceed 32 MiB. Use shorter paths or smaller products.')
            files[path] = None
    return files


def _verified(product, corpus_mib=None, coverage=None):
    """Pin leaf digests to one product. Retain only the current text payload."""
    root, digest = product['directory'], product['content_sha256']
    limit = LIST_BYTES if corpus_mib is None else corpus_mib << 20
    remaining = TOTAL_TEXT_BYTES if corpus_mib is None else corpus_mib << 20
    manifest = {inside.RECORD_LIST: None}
    integrity.verified_files(root, digest, (), limit=0, digests=manifest)
    expected = manifest[inside.RECORD_LIST]
    if not expected:
        _invalid('Missing records.jsonl in this product.')
    files = _payloads(root, expected, limit)
    if files:
        integrity.verified_files(root, digest, (), limit=0, digests=files)
    for record in _records(root, expected, limit, coverage):
        path = record['path']
        actual = files.get(path) if path else sha256(record['text'].encode()).hexdigest()
        if actual is None:
            _invalid(f'Missing file for record {record["id"]!r}.')
        if record['sha256'] is not None and record['sha256'] != actual:
            _invalid(f'Record {record["id"]!r} disagrees with its sha256. Rebuild the product.')
        record['hash'] = actual
        passages = [('inline', record['text'])] if record['text'] else []
        if path and record['kind'] == 'text':
            try:
                raw = folder.read_relative(root, path, min(TEXT_BYTES, remaining))
                if sha256(raw).hexdigest() != actual:
                    _invalid(f'Text bytes for {record["id"]!r} changed since verification.')
                remaining -= len(raw)
                if coverage is not None:
                    coverage['file_text_bytes'] += len(raw)
                passages.append(('file', raw.decode('utf-8')))
                del raw
            except folder.Unsafe:
                _invalid(f'Cannot read text for {record["id"]!r}. Check access and the 1 MiB file limit. '
                         'Set --corpus-mib or corpus_mib for the total including repeated references.')
            except UnicodeDecodeError:
                _invalid(f'Text file for {record["id"]!r} must be UTF-8.')
        yield record, passages


def _phrases(words, width):
    # Fixed-size word hashes keep windows unambiguous and long words cheap to slide over.
    carry = b''
    for offset in range(0, len(words), 2048):
        tokens = carry + b''.join(sha256(word.encode()).digest() for word in words[offset:offset + 2048])
        for start in range(0, len(tokens) - 32 * (width - 1), 32):
            yield sha256(tokens[start:start + 32 * width]).digest()
        carry = tokens[-32 * (width - 1):]


def _remember(index, key, identifier):
    index[key] = min(identifier, index.get(key, identifier))


class _PhraseIndex:
    """Keep benchmark windows in passage order and only the first training witness for each key."""

    def __init__(self, width, details):
        self.width = width
        self.details = details
        self.cases = {}
        self.witnesses = {}
        self.windows = 0

    def passage(self, identifier, training, source, words):
        count = max(0, len(words) - self.width + 1)
        if not count and (training or not self.details):
            return 0
        if training:
            for start, key in enumerate(_phrases(words, self.width)):
                if key not in self.witnesses:
                    continue
                previous = self.witnesses[key]
                if previous is None or identifier < previous[0]:
                    self.witnesses[key] = (identifier, source, start)
        else:
            self.windows += count
            if self.windows > MAX_PHRASES:
                _invalid(f'Exceeded {MAX_PHRASES:,} benchmark phrases. Use a smaller benchmark.')
            keys = list(_phrases(words, self.width)) if count else []
            for key in keys:
                self.witnesses[key] = None
            self.cases.setdefault(identifier, []).append((source, len(words), keys))
        return count

    def witness(self, identifier):
        matches = (self.witnesses[key] for _, _, keys in self.cases.get(identifier, ()) for key in keys)
        return min((match[0] for match in matches if match is not None), default=None)

    def annotate(self, result):
        totals = dict(words=0, covered_words=0, matched_windows=0)
        shown = {item['benchmark']: item for item in result['examples']}
        for identifier, passages in self.cases.items():
            example = shown.get(identifier)
            detail = dict(words=0, covered_words=0, matched_windows=0)
            for source, size, keys in passages:
                detail['words'] += size
                end = 0
                for start, key in enumerate(keys):
                    match = self.witnesses[key]
                    if match is None:
                        continue
                    if (example and 'benchmark' not in detail
                            and match[0] == example['training_by_reason']['phrase']):
                        detail['benchmark'] = dict(passage=source, start=start)
                        detail['training'] = dict(passage=match[1], start=match[2])
                    # Increasing starts give the union without a per-word bitmap.
                    detail['matched_windows'] += 1
                    detail['covered_words'] += start + self.width - max(start, end)
                    end = start + self.width
            for key in totals:
                totals[key] += detail[key]
            if example and detail['matched_windows']:
                example['phrase_detail'] = detail
        result['phrase_coverage'] = totals


def _text_keys(passages, coverage, phrases, identifier, training):
    """Count eligible rows once, even with multiple text fields."""
    has_text = has_phrase = False
    for source, passage in passages:
        words = unicodedata.normalize('NFKC', passage).casefold().split()
        if not words:
            continue
        has_text = True
        yield 'normalized_text', sha256(' '.join(words).encode()).digest()
        if coverage is not None and phrases is not None:
            count = phrases.passage(identifier, training, source, words)
            coverage['phrase_windows'] += count
            has_phrase |= count > 0
    if coverage is not None:
        coverage['with_text'] += int(has_text)
        coverage['with_phrase'] += int(has_phrase)


class _Comparison:
    """Index benchmark keys first. Retain only one training witness per key."""

    def __init__(self, fields, width, check_images, image_rmse, corpus_mib, phrase_details):
        self.fields, self.width = fields, width
        self.corpus_mib = corpus_mib
        self.check_images = check_images
        self.near = near_images.Search(image_rmse) if image_rmse is not None else None
        if self.near and not check_images:
            _invalid('Image RMSE requires decoded image pixel checks.')
        self.training = []
        self.witnesses = {}
        self.cases = {}
        self.links = 0
        self.phrases = _PhraseIndex(width, phrase_details) if width else None

    def _edges(self, side, product, coverage):
        training = side == 'training'
        images = image_pixels.Index(product['directory'], self.check_images, audit=True,
                                    capture=self.near.capture if self.near else None)
        for record, passages in _verified(product, self.corpus_mib, coverage):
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
                         _text_keys(passages, coverage if selected else None, self.phrases, identifier, training))
            for key in keys:
                # Only whole passages and declared record links connect source groups.
                if key[0] in self.fields:
                    key = key[0], sha256(key[1].encode()).digest()
                links.append(key)
                self.links += 1
                if self.links > MAX_LINKS:
                    _invalid(f'Exceeded {MAX_LINKS:,} record links. Use smaller products.')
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
                               'records.jsonl, file access and UTF-8 text files.', 'invalid') from error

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
            if self.phrases:
                witness = self.phrases.witness(identifier)
                if witness is not None:
                    hits['phrase'] = witness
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
                split=split, records=0, selected=0, with_text=0, with_phrase=0,
                manifest_bytes=0, file_text_bytes=0, phrase_windows=0)


def compare(training, benchmark, *, train_split=None, benchmark_split=None, group_by=None, phrase_words=None,
            image_pixels=True, image_rmse=None, image_review=None, image_offset=0, limit=20, corpus_mib=None, phrase_details=False):
    """Check all rows by default. Only matching examples are truncated, never the search."""
    if corpus_mib is not None and (type(corpus_mib) is not int or not 1 <= corpus_mib <= MAX_CORPUS_MIB):
        _invalid(f'Choose a corpus budget of 1 to {MAX_CORPUS_MIB} MiB.')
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
    if type(phrase_details) is not bool or (phrase_details and phrase_words is None):
        _invalid('Phrase details require a boolean selection and an explicit phrase length.')
    if type(limit) is not int or not 1 <= limit <= 1000:
        _invalid('Choose a limit from 1 to 1000 examples.')
    fields = sorted(group_by or [])
    comparison = _Comparison(fields, phrase_words, image_pixels, image_rmse, corpus_mib, phrase_details)
    left, right = _coverage(training, train_split), _coverage(benchmark, benchmark_split)

    def edges():
        yield from comparison.read('benchmark', benchmark, right)
        yield from comparison.read('training', training, left)

    results = comparison.results(connected_components(edges()), limit)
    if phrase_details:
        comparison.phrases.annotate(results)
    if comparison.near:
        results['near_images'] = comparison.near.report(limit, image_offset)
        if not results['matched'] and results['near_images']['candidates']:
            results['status'] = 'review'
    report = dict(format=FORMAT, training=left, benchmark=right, group_by=fields, phrase_words=phrase_words,
                  corpus_mib=corpus_mib if corpus_mib is not None else LIST_BYTES >> 20,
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
