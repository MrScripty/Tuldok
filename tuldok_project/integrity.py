"""Content identity of local products on Linux filesystems with reliable change times."""
import atexit
import hashlib
import os
import sqlite3
import stat
import threading


def _identity(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _stream_digest(stream, identity, *, capture=None, limit=0, max_bytes=None):
    digest = hashlib.sha256()
    fd = stream.fileno()
    if _identity(os.fstat(fd)) != identity:
        raise OSError('file replaced during verification')
    remaining = max_bytes
    while chunk := stream.read(1024 * 1024 if remaining is None else min(1024 * 1024, remaining + 1)):
        if remaining is not None:
            if len(chunk) > remaining:
                raise ValueError('File exceeds the inspection limit.')
            remaining -= len(chunk)
        if capture is not None:
            if len(capture) + len(chunk) > limit:
                raise ValueError('File exceeds the inspection limit.')
            capture.extend(chunk)
        digest.update(chunk)
    if _identity(os.fstat(fd)) != identity:
        raise OSError('file changed during verification')
    return digest.digest()


def _digest(path, identity, *, capture=None, limit=0):
    # Never cache an interrupted read or a digest under another file's identity.
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        return _stream_digest(stream, identity, capture=capture, limit=limit)


def bounded_file_digest(parent_fd, name, *, limit):
    """Verify one selected file beneath an already opened directory, without caching."""
    before = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
    if not stat.S_ISREG(before.st_mode) or before.st_size > limit:
        raise ValueError('Use a regular file within the inspection limit.')
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=parent_fd)
    identity = _identity(before)
    with os.fdopen(fd, 'rb', buffering=0) as stream:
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

    def close(self):
        with self.lock:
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

    def get(self, path, identity):
        key = hashlib.sha256(os.fsencode(path)).digest()
        stamp = repr(identity)
        with self.lock:
            try:
                if self.db is None and self.writable:
                    self.db = self._connect()
                if self.db is not None:
                    row = self.db.execute('SELECT digest FROM hashes WHERE path=? AND identity=?',
                                          (key, stamp)).fetchone()
                    if row:
                        return row[0]
            except sqlite3.Error:
                self.writable = False

        digest = _digest(path, identity)
        with self.lock:
            if self.writable and self.db is not None:
                try:
                    self.db.execute('INSERT OR REPLACE INTO hashes VALUES (?,?,?)', (key, stamp, digest))
                except sqlite3.Error:
                    # Cache exhaustion cannot excuse skipping a content check.
                    self.writable = False
        return digest


_files = _FileDigests()
atexit.register(_files.close)


def file_digest(path):
    info = os.lstat(path)
    if not stat.S_ISREG(info.st_mode):
        raise OSError('expected a regular file')
    return _files.get(path, _identity(info))


def tree_digest(root, *, snapshot=False):
    """Hash names, types, empty directories and all bytes reachable as a product.

    A consumer can request the entire directory even for a named output.
    Walk it on every check, reusing only individual unchanged file digests.
    Names cannot contain NUL. File digests have fixed width.
    """
    return _tree_digest(root, snapshot, {}, 0)


def verified_files(root, expected, paths, *, limit, digests=None, optional=False):
    """Capture selected regular files during the same walk that checks their product identity."""
    selected = {path: None for path in paths}
    # Only publish requested leaf hashes once the full product has passed.
    leaves = dict.fromkeys(digests) if digests is not None else {}
    # Optional files can be absent or too large to display. Their bytes still count toward identity.
    if (not expected or _tree_digest(root, False, selected, limit, leaves, optional=optional) != expected
            or (not optional and None in selected.values())):
        raise OSError('Product identity changed or a declared file is missing.')
    if digests is not None:
        digests.update(leaves)
    return selected


def _tree_digest(root, snapshot, selected, limit, leaves=None, *, optional=False):
    digest = hashlib.sha256(b'tuldok-code-v1\0' if snapshot else b'tuldok-output-v1\0')

    def visit(directory):
        before = os.lstat(directory)
        if not stat.S_ISDIR(before.st_mode):
            raise OSError('expected an output directory')
        for name in sorted(os.listdir(directory), key=os.fsencode):
            path = os.path.join(directory, name)
            relative = os.path.relpath(path, root)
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
                visit(path)
                continue
            if relative in selected and (not optional or info.st_size <= limit):
                if not stat.S_ISREG(mode):
                    raise OSError('expected a regular file')
                selected[relative] = bytearray()
                leaf = _digest(path, _identity(info), capture=selected[relative], limit=limit)
            else:
                leaf = file_digest(path)
            if leaves and relative in leaves:
                leaves[relative] = leaf.hex()
            digest.update(b'f' + key + leaf)
        if _identity(before) != _identity(os.lstat(directory)):
            raise OSError('directory changed during verification')

    visit(root)
    return digest.hexdigest()
