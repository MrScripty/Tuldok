"""Content identity of local products on Linux filesystems with reliable change times.

Every file is hashed the first time this process verifies it. A walk that meets
a file it has not hashed yet lets ReadAhead hash that and the remaining files
in parallel, then continues in order and reads their digests from the process
cache. The walk alone decides what a tree's digest is and what is refused.
"""
import atexit
import hashlib
from itertools import islice
import os
import sqlite3
import stat
import threading

from . import usage

CHUNK = 1024 * 1024
WORKERS = 16                    # hashing threads; hashlib releases the interpreter lock
PARALLEL_BYTES = 4 * CHUNK      # less than this is hashed sooner than threads start
RECENT = 16384                  # file digests held in memory before using the SQLite index
_buffers = threading.local()


def _identity(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _stream_digest(stream, identity, *, capture=None, limit=0, max_bytes=None):
    digest = hashlib.sha256()
    fd = stream.fileno()
    if _identity(os.fstat(fd)) != identity:
        raise OSError('file replaced during verification')
    remaining = identity[2]
    if ((max_bytes is not None and remaining > max_bytes)
            or (capture is not None and len(capture) + remaining > limit)):
        raise ValueError('File exceeds the inspection limit.')
    # A concurrent append must not extend a walk indefinitely. Reuse one
    # buffer per thread and never ask for more than the observed file size.
    buffer = getattr(_buffers, 'chunk', None)
    if buffer is None:
        buffer = _buffers.chunk = memoryview(bytearray(CHUNK))
    while remaining:
        count = stream.readinto(buffer[:remaining])
        if not count:
            raise OSError('file truncated during verification')
        block = buffer[:count]
        digest.update(block)
        if capture is not None:
            capture.extend(block)
        remaining -= count
    # Explicit file pins also check for growth past the caller's hard cap.
    if max_bytes is not None and identity[2] == max_bytes and stream.read(1):
        raise ValueError('File exceeds the inspection limit.')
    if _identity(os.fstat(fd)) != identity:
        raise OSError('file changed during verification')
    return digest.digest()


def _digest(path, identity, *, capture=None, limit=0):
    # Never cache an interrupted read or a digest under another file's identity.
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb', buffering=0) as stream:
        return _stream_digest(stream, identity, capture=capture, limit=limit)


def bounded_file_digest(parent_fd, name, *, limit):
    """Verify one selected file beneath an already opened directory, without caching."""
    before = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
    if not stat.S_ISREG(before.st_mode) or before.st_size > limit:
        raise ValueError('Use a regular file within the inspection limit.')
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=parent_fd)
    identity = _identity(before)
    with os.fdopen(fd, 'rb', buffering=0) as stream, usage.stage('files'):
        value = _stream_digest(stream, identity, max_bytes=limit)
    if _identity(os.stat(name, dir_fd=parent_fd, follow_symlinks=False)) != identity:
        raise OSError('file replaced during verification')
    return value


class _FileDigests:
    """Private process cache. Only the stored product hash is authoritative."""

    def __init__(self):
        self.lock = threading.Lock()
        self.db = None
        self.writable = True
        self.recent = {}    # path -> (identity, digest), the first RECENT paths stay here

    def close(self):
        with self.lock:
            self.recent.clear()
            if self.db is not None:
                self.db.close()
                self.db = None

    def _connect(self):
        # SQLite's empty filename gives us a temporary index, removed on close.
        # Bound the page cache and stop admitting new keys at 64 MiB. A scan
        # beyond capacity must not evict the entries it is about to reuse.
        db = sqlite3.connect('', isolation_level=None, check_same_thread=False)
        db.execute('PRAGMA cache_size = -2048')
        page_bytes = db.execute('PRAGMA page_size').fetchone()[0]
        db.execute(f'PRAGMA max_page_count = {64 * 1024 * 1024 // page_bytes}')
        db.execute('CREATE TABLE hashes (path BLOB PRIMARY KEY, identity TEXT, digest BLOB) WITHOUT ROWID')
        return db

    def known(self, path, identity):
        """The digest this process computed for exactly this file, or None."""
        path = os.fspath(path)
        found = self.recent.get(path)
        if found is not None and found[0] == identity:
            return found[1]
        # A path stays in one tier until close. Before the first spill
        # there are no other hits, including on read-ahead workers.
        if found is not None or self.db is None:
            return None
        with self.lock:
            if self.db is None:
                return None
            try:
                key = hashlib.sha256(os.fsencode(path)).digest()
                row = self.db.execute('SELECT digest FROM hashes WHERE path=? AND identity=?',
                                      (key, repr(identity))).fetchone()
                return row[0] if row else None
            except sqlite3.Error:
                self.writable = False
                return None

    def get(self, path, identity, ahead=None):
        path = os.fspath(path)
        digest = self.known(path, identity)
        if digest is None and ahead is not None:
            with usage.stage('files'):
                ahead()
            digest = self.known(path, identity)
            # This file may have finished before the other workers. A
            # same-size edit need not change the parent directory stamp.
            if digest is not None and _identity(os.lstat(path)) != identity:
                raise OSError('file changed during read-ahead')
        if digest is None:
            with usage.stage('files'):
                digest = _digest(path, identity)
            self.keep(path, identity, digest)
        return digest

    def keep(self, path, identity, digest):
        with self.lock:
            if path in self.recent or len(self.recent) < RECENT:
                self.recent[path] = identity, digest
            elif self.writable:
                try:
                    if self.db is None:
                        self.db = self._connect()
                    self.db.execute('INSERT OR REPLACE INTO hashes VALUES (?,?,?)',
                                    (hashlib.sha256(os.fsencode(path)).digest(), repr(identity), digest))
                except sqlite3.Error:
                    # Cache exhaustion cannot excuse skipping a content check.
                    self.writable = False


_files = _FileDigests()
atexit.register(_files.close)


class ReadAhead:
    """Hash the files beneath these directories in parallel, once, when a walk first meets one it must read.

    A hint and never a verdict: it only fills the process cache, under the
    identity each digest was read with. What it cannot list, open or keep is
    left for the walk that needs it, which reports the problem. roots may be
    a generator: it is consumed only if something has to be read.
    """

    def __init__(self, roots, *, skip=(), max_pending=None):
        self._max_pending = max_pending
        self._roots, self._skip = roots, skip
        self._lock = threading.Lock()

    def __call__(self):
        with self._lock:
            roots, self._roots = self._roots, ()
        if not _files.writable:
            return
        # Only cap speculative work. The caller still walks every tree in full.
        unread = (item for root in roots for item in self._unread(os.fspath(root)))
        pending = list(islice(unread, self._max_pending))
        unread.close()  # Release a partially consumed directory scan before launching workers.
        if len(pending) < 2 or sum(identity[2] for _, identity in pending) < PARALLEL_BYTES:
            return
        # Largest first, so no long file is left to run alone at the end.
        pending.sort(key=lambda item: item[1][2], reverse=True)
        from concurrent.futures import ThreadPoolExecutor   # here: most processes never read ahead
        try:
            workers = min(WORKERS, len(pending), len(os.sched_getaffinity(0)))
        except OSError:
            return
        with ThreadPoolExecutor(workers, thread_name_prefix='tuldok-digest') as pool:
            try:
                results = pool.map(self._read, pending)
            except RuntimeError:
                # Worker startup failed. The walk will hash every outstanding file itself.
                return
            for _ in results:
                pass

    def _unread(self, root):
        directories = [(root, '')]
        while directories:
            directory, prefix = directories.pop()
            try:
                with os.scandir(directory) as entries:
                    for entry in entries:
                        if entry.is_dir(follow_symlinks=False):
                            directories.append((os.path.join(directory, entry.name), prefix + entry.name + '/'))
                        elif entry.is_file(follow_symlinks=False) and prefix + entry.name not in self._skip:
                            path = os.path.join(directory, entry.name)
                            identity = _identity(os.lstat(path))
                            if _files.known(path, identity) is None:
                                yield path, identity
            except OSError:
                continue

    @staticmethod
    def _read(item):
        path, identity = item
        try:
            _files.keep(path, identity, _digest(path, identity))
        except OSError:
            pass


def file_digest(path, *, info=None, ahead=None):
    """The digest of one regular file. info is the lstat a caller just made; ahead runs before a file must be read."""
    info = info or os.lstat(path)
    if not stat.S_ISREG(info.st_mode):
        raise OSError('expected a regular file')
    return _files.get(path, _identity(info), ahead)


def tree_digest(root, *, snapshot=False, ahead=None, on_file=None, expected_files=None, on_entry=None):
    """Hash names, types, empty directories and all bytes reachable as a product.

    A consumer can request the entire directory even for a named output.
    Walk it on every check, reusing only individual unchanged file digests.
    Names cannot contain NUL. File digests have fixed width. ahead is a
    ReadAhead a caller shares between the trees it is about to verify.
    on_file receives relative names and sizes during the walk. Treat its
    observations as provisional until the entire digest has been checked.
    on_entry gets the relative path and raw digest for each regular file
    or None for a directory in an output tree, under the same restriction.
    expected_files pins the bytes of named regular files to their SHA256 hex digests.
    """
    leaves = dict.fromkeys(expected_files) if expected_files else None
    digest = _tree_digest(root, snapshot, {}, 0, leaves, ahead=ahead, on_file=on_file, on_entry=on_entry)
    if leaves and (None in leaves.values() or leaves != expected_files):
        raise OSError('Copied file content differs from the verified selection.')
    return digest


class ProductMismatch(OSError):
    """A completed tree digest differed from the stored product digest."""


def verified_files(root, expected, paths, *, limit, digests=None, optional=False, total_limit=None):
    """Capture selected regular files during the same walk that checks their product identity."""
    selected = {path: None for path in paths}
    # Only publish requested leaf hashes once the full product has passed.
    leaves = dict.fromkeys(digests) if digests is not None else {}
    # Optional files can be absent or too large to display. Their bytes still count toward identity.
    if not expected:
        raise OSError('Product identity changed or a declared file is missing.')
    if _tree_digest(root, False, selected, limit, leaves, optional=optional, total_limit=total_limit) != expected:
        raise ProductMismatch('Product identity changed or a declared file is missing.')
    if not optional and None in selected.values():
        raise OSError('Product identity changed or a declared file is missing.')
    if digests is not None:
        digests.update(leaves)
    return selected


def _tree_digest(root, snapshot, selected, limit, leaves=None, *, optional=False, ahead=None, total_limit=None,
                 on_file=None, on_entry=None):
    digest = hashlib.sha256(b'tuldok-code-v1\0' if snapshot else b'tuldok-output-v1\0')
    ahead = ahead or ReadAhead([root], skip=selected)

    def visit(directory, prefix):
        nonlocal total_limit
        before = os.lstat(directory)
        if not stat.S_ISDIR(before.st_mode):
            raise OSError('expected an output directory')
        for name in sorted(os.listdir(directory), key=os.fsencode):
            path = os.path.join(directory, name)
            relative = prefix + name
            key = os.fsencode(relative) + b'\0'
            info = os.lstat(path)
            mode = info.st_mode
            if snapshot:
                digest.update(mode.to_bytes(4, 'big'))
                if stat.S_ISLNK(mode):
                    digest.update(b'l' + key + os.fsencode(os.readlink(path)) + b'\0')
                    continue
            if stat.S_ISDIR(mode):
                digest.update(b'd' + key)
                if on_entry is not None:
                    on_entry(relative, None)
                visit(path, relative + '/')
                continue
            if relative in selected and (not optional or info.st_size <= limit):
                if not stat.S_ISREG(mode):
                    raise OSError('expected a regular file')
                selected[relative] = bytearray()
                allowed = limit if total_limit is None else min(limit, total_limit)
                leaf = _digest(path, _identity(info), capture=selected[relative], limit=allowed)
                if total_limit is not None:
                    total_limit -= len(selected[relative])
            else:
                leaf = file_digest(path, info=info, ahead=ahead)
            if leaves and relative in leaves:
                leaves[relative] = leaf.hex()
            if on_file is not None:
                on_file(relative, info.st_size)
            if on_entry is not None:
                on_entry(relative, leaf)
            digest.update(b'f' + key + leaf)
        if _identity(before) != _identity(os.lstat(directory)):
            raise OSError('directory changed during verification')

    visit(root, '')
    return digest.hexdigest()
