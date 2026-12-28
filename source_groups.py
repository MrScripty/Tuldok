"""Shared split rules for catalog releases and project freezes. Standard library only."""
from collections import Counter
import hashlib


class SplitError(ValueError):
    """The selected source families cannot satisfy the requested split constraints."""


def rgb_digest(image):
    """The catalog identity of an oriented RGB image, including its geometry."""
    if image.mode != 'RGB':
        raise ValueError('Expected an oriented RGB image.')
    digest = hashlib.sha256(str(image.size).encode('ascii'))
    # Preserve the catalog's row-major bytes without materializing another full raster.
    rows = max(1, (1 << 20) // (3 * image.width))
    if rows >= image.height:
        digest.update(image.tobytes())
    else:
        for top in range(0, image.height, rows):
            with image.crop((0, top, image.width, min(top + rows, image.height))) as strip:
                digest.update(strip.tobytes())
    return digest.hexdigest()


def connected_components(edges):
    """Map each ID to its component over the full input, including unselected bridges.

    Edges are (record ID, iterable of link keys). The 'id:' namespace allows
    a parent link to name another record. Roots are local to this traversal.
    Use sorted component membership for any durable identity.
    """
    parent = {}

    def root(key):
        parent.setdefault(key, key)
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    records = {}
    for identifier, links in edges:
        key = 'id:' + identifier
        records[identifier] = key
        root(key)
        for link in links:
            parent[root(link)] = root(key)
    return {identifier: root(key) for identifier, key in records.items()}


def allocate(components, constraints, shares, tie_break, *, weights=None):
    """Assign selected components whole. Honor constraints from *all* their members.

    Each constraint gives the component, a fixed split or None, and whether
    its source history is known. Share order breaks equal deficits.
    """
    active = [name for name, share in shares.items() if share]
    if len(components) < len(active):
        raise SplitError('Too few independent source groups for the requested nonempty splits. '
                         'Select more independent groups or set unused splits to zero.')
    fixed = {}
    for component, split, known in constraints:
        if component not in components:
            continue
        if not known:
            raise SplitError('A related deleted source has no retained source lineage. '
                             'Its split independence cannot be established.')
        if split is None:
            continue
        if component in fixed and fixed[component] != split:
            raise SplitError('Connected source groups have conflicting existing splits. '
                             'Resolve the source assignments before releasing.')
        if not shares.get(split):
            raise SplitError('A selected source is already assigned to a split with zero requested weight.')
        fixed[component] = split

    def weight(ids):
        return len(ids) if weights is None else sum(weights[key] for key in ids)

    assigned, counts, pending = {}, Counter(), []
    total = 0
    for component, ids in components.items():
        size = weight(ids)
        total += size
        if component in fixed:
            split = fixed[component]
            assigned.update(dict.fromkeys(ids, split))
            counts[split] += size
        else:
            pending.append((ids, size))
    if len(pending) < sum(not counts[name] for name in active):
        raise SplitError('Existing source splits leave too few independent groups to populate all requested splits.')
    pending.sort(key=lambda pair: (-pair[1], tie_break(pair[0])))
    denominator = sum(shares.values())
    targets = {name: shares[name] * total / denominator for name in active}
    for index, (ids, size) in enumerate(pending):
        empty = [name for name in active if not counts[name]]
        choices = empty if len(pending) - index == len(empty) else active
        split = max(choices, key=lambda name: targets[name] - counts[name])
        assigned.update(dict.fromkeys(ids, split))
        counts[split] += size
    return assigned, dict(counts)
