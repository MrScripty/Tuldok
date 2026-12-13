"""Content identity of local products on Linux filesystems with reliable change times."""
from functools import lru_cache
import hashlib
import os
import stat


def _identity(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


@lru_cache(maxsize=8192)
def _digest(path, identity):
    # Never cache an interrupted read or a digest under another file's identity.
    digest = hashlib.sha256()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        if _identity(os.fstat(fd)) != identity:
            raise OSError('file replaced during verification')
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
        if _identity(os.fstat(fd)) != identity:
            raise OSError('file changed during verification')
    return digest.digest()


def file_digest(path):
    info = os.lstat(path)
    if not stat.S_ISREG(info.st_mode):
        raise OSError('expected a regular file')
    return _digest(path, _identity(info))


def tree_digest(root):
    """Hash names, types, empty directories and all bytes reachable as a product.

    A consumer can request the entire directory even for a named output.
    Walk it on every check, reusing only individual unchanged file digests.
    Names cannot contain NUL. File digests have fixed width.
    """
    digest = hashlib.sha256(b'tuldok-output-v1\0')

    def visit(directory):
        before = os.lstat(directory)
        if not stat.S_ISDIR(before.st_mode):
            raise OSError('expected an output directory')
        for name in sorted(os.listdir(directory), key=os.fsencode):
            path = os.path.join(directory, name)
            key = os.fsencode(os.path.relpath(path, root)) + b'\0'
            if stat.S_ISDIR(os.lstat(path).st_mode):
                digest.update(b'd' + key)
                visit(path)
            else:
                digest.update(b'f' + key + file_digest(path))
        if _identity(before) != _identity(os.lstat(directory)):
            raise OSError('directory changed during verification')

    visit(root)
    return digest.hexdigest()
