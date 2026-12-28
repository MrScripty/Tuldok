"""Rank visual review candidates without adding approximate edges to source groups."""
from bisect import bisect_left, bisect_right, insort
from collections import defaultdict
import math

from source_groups import SplitError
from .errors import ProjectError

METHOD = 'oriented-rgb-bilinear-16-gaussian-rmse-v1'
SIZE = 16
CHANNELS = SIZE * SIZE * 3
MAX_IMAGES = 100_000
MAX_COARSE_PAIRS = 25_000_000
MAX_FINE_PAIRS = 250_000


def _thumbnail(rgb):
    from PIL import Image, ImageFilter
    # Reduce long axes before allocating bilinear filter tables or widening a narrow image.
    with rgb.resize((SIZE, SIZE), Image.Resampling.BILINEAR, reducing_gap=4.0) as thumbnail:
        with thumbnail.filter(ImageFilter.GaussianBlur(0.5)) as smoothed:
            return smoothed.tobytes()


def _tiles(data):
    """RGB sums for the sixteen disjoint 4 × 4 tiles of a thumbnail."""
    totals = [0] * 48
    offset = 0
    for y in range(SIZE):
        for x in range(SIZE):
            i = 3 * (4 * (y // 4) + x // 4)
            totals[i] += data[offset]
            totals[i + 1] += data[offset + 1]
            totals[i + 2] += data[offset + 2]
            offset += 3
    return tuple(totals)


class Search:
    """Keep one preview per oriented raster, including repeated encoded references."""

    def __init__(self, threshold):
        if type(threshold) is not int or not 0 <= threshold <= 32:
            raise ProjectError('Choose an integer image RMSE from 0 to 32.', 'invalid')
        self.threshold = threshold
        self.previews = {}
        self.train_pixels = set()
        self.names = defaultdict(list)
        self.queries = {}
        self.coarse_pairs = self.fine_pairs = 0

    def capture(self, digest, rgb):
        """Called while the existing verified decoder holds its oriented RGB image."""
        if digest in self.previews:
            return
        if len(self.previews) >= MAX_IMAGES:
            raise SplitError(f'Near-image review limit of {MAX_IMAGES:,} distinct rasters. Use smaller products.')
        self.previews[digest] = _thumbnail(rgb)

    def observe(self, training, identifier, digest):
        if training:
            self.train_pixels.add(digest)
            data = self.previews[digest]
            self.names[data].append(identifier)
        else:
            self.queries[identifier] = digest

    def _closest(self, data, index, sums):
        # Cauchy-Schwarz bounds a sum of n differences by sqrt(n * squared error).
        # First apply it globally, then to each disjoint tile and channel.
        total, radius = sum(data), self.threshold * CHANNELS
        start = bisect_left(sums, total - radius)
        stop = bisect_right(sums, total + radius)
        self.coarse_pairs += stop - start
        if self.coarse_pairs > MAX_COARSE_PAIRS:
            raise ProjectError('Image comparison limit exceeded. Use smaller products or a lower RMSE.', 'invalid')
        tiles = _tiles(data)
        maximum = self.threshold**2 * CHANNELS
        # Round the rejection bound outwards. Final decisions use integer arithmetic.
        bound = math.isqrt(16 * maximum) + 1
        ranked = []
        tied = within = 0
        for position in range(start, stop):
            _, other_tiles, other = index[position]
            if math.dist(tiles, other_tiles) > bound:
                continue
            self.fine_pairs += 1
            if self.fine_pairs > MAX_FINE_PAIRS:
                raise ProjectError('Image distance limit exceeded. Use smaller products or a lower RMSE.', 'invalid')
            error = sum((a - b)**2 for a, b in zip(data, other))
            if error > maximum:
                continue
            names = self.names[other]
            within += len(names)
            if not ranked or error < ranked[0][0]:
                tied = len(names)
            elif error == ranked[0][0]:
                tied += len(names)
            for name in names[:3]:
                insort(ranked, (error, name))
            del ranked[3:]
        if ranked:
            return ranked, tied, within

    def report(self, limit, offset=0):
        if not self.names or not self.queries:
            side = 'training' if not self.names else 'benchmark'
            raise ProjectError(f'No selected {side} image records. Review the split filters.', 'invalid')
        pending = defaultdict(list)
        exact = 0
        for identifier, digest in self.queries.items():
            if digest in self.train_pixels:
                exact += 1
            else:
                pending[self.previews[digest]].append(identifier)
        index = sorted((sum(data), _tiles(data), data) for data in self.names) if pending else []
        for names in self.names.values():
            names.sort()
        sums = [entry[0] for entry in index]
        hits = []
        ambiguous = 0
        for data, identifiers in pending.items():
            if closest := self._closest(data, index, sums):
                ranked, tied, within = closest
                if within > 1:
                    ambiguous += len(identifiers)
                hits.extend((ranked[0][0], identifier, ranked, tied, within) for identifier in identifiers)

        def score(error, name):
            return dict(training=name, squared_error=error, rmse=math.sqrt(error / CHANNELS))

        if offset and offset >= len(hits):
            raise ProjectError(f'Image offset exceeds the last candidate. Found {len(hits)}. Start at zero.', 'invalid')
        hits.sort()
        examples = [dict(benchmark=case, **score(*ranked[0]), tied_records=tied, within_threshold=within,
                         alternatives=[score(*pair) for pair in ranked[1:]])
                    for _, case, ranked, tied, within in hits[offset:offset + limit]]
        return dict(method=METHOD, max_rmse=self.threshold, already_exact=exact, searched=len(self.queries) - exact,
                    training_thumbnails=len(self.names), query_thumbnails=len(pending),
                    coarse_pairs=self.coarse_pairs, fine_pairs=self.fine_pairs, candidates=len(hits),
                    ambiguous=ambiguous, examples=examples, offset=offset, truncated=len(examples) < len(hits))
