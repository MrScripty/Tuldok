"""Optional Linux wakeups. Always recheck authoritative files and process state."""
from contextlib import contextmanager
import ctypes
import os
import select
import time

# Linux sys/inotify.h. Only directory watches, never follow a final symlink.
_DIRECTORY = 0x01000000 | 0x02000000
_ENTRY = 0x00000100 | 0x00000080  # IN_CREATE | IN_MOVED_TO
_MODIFY = 0x00000002


def _open(directory, writes):
    libc = ctypes.CDLL(None, use_errno=True)
    start, add = libc.inotify_init1, libc.inotify_add_watch
    start.argtypes, start.restype = [ctypes.c_int], ctypes.c_int
    add.argtypes, add.restype = [ctypes.c_int, ctypes.c_char_p, ctypes.c_uint32], ctypes.c_int
    path = os.fsencode(directory)
    fd = start(os.O_NONBLOCK | os.O_CLOEXEC)
    if fd < 0:
        raise OSError(ctypes.get_errno(), 'Cannot open notification queue')
    try:
        if add(fd, path, _DIRECTORY | _ENTRY | (_MODIFY if writes else 0)) < 0:
            raise OSError(ctypes.get_errno(), 'Cannot watch directory')
        return fd
    except BaseException:
        os.close(fd)
        raise


class _Wait:
    def __init__(self, fd, pidfd):
        self.fd = fd
        self.poll = select.poll()
        self.poll.register(fd, select.POLLIN)
        if pidfd is not None:
            self.poll.register(pidfd, select.POLLIN)

    def __call__(self, seconds):
        # Coalescing, replacement or overflow can lose notices. Keep the timeout.
        try:
            events = self.poll.poll(int(seconds * 1000))
            for fd, mask in events:
                if fd == self.fd:
                    if mask & select.POLLIN:
                        os.read(fd, 4096)
                    else:
                        self.poll.unregister(fd)
            return bool(events)
        except OSError:
            time.sleep(seconds)
            return False


@contextmanager
def listen(directory, *, writes=False, pidfd=None):
    """The calling thread owns one watch in this scope and only borrows the pidfd."""
    try:
        fd = _open(directory, writes)
    except (OSError, AttributeError):
        yield None
        return
    try:
        yield _Wait(fd, pidfd)
    finally:
        os.close(fd)
