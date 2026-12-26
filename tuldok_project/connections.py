"""Database connections that the next request of the same process can use again.

Connecting costs more than most requests ask of the database. A connection given
back is first cleared by the server (locks, settings and temporary tables), then
kept for a few seconds. One that is in a transaction, broken or old is closed.
"""
import atexit
import threading
import time

import psycopg

IDLE_SECONDS = 15
KEPT = 4

_idle = []          # (conninfo, connection, the time it was given back), oldest first
_lock = threading.Lock()
_timer = None


class Closed:
    """What a project holds once its connection may serve another request."""

    closed = True

    def __getattr__(self, name):
        raise psycopg.OperationalError('the connection is closed')


def take(conninfo):
    """An idle connection for conninfo, or None. Its server may have gone: the first statement tells."""
    with _lock:
        for position in range(len(_idle) - 1, -1, -1):
            if _idle[position][0] == conninfo:
                return _idle.pop(position)[1]
    return None


def give(conninfo, connection):
    """Clear a connection and keep it, or close it. Its locks are released when this returns."""
    try:
        if connection.closed or connection.info.transaction_status != psycopg.pq.TransactionStatus.IDLE:
            connection.close()
            return
        # Not DISCARD ALL: psycopg would go on naming the prepared statements that it drops.
        connection.execute('SELECT pg_advisory_unlock_all(); RESET ALL; DISCARD TEMP', prepare=False)
    except psycopg.Error:
        connection.close()      # a broken connection gives its locks up when the server ends its session
        return
    with _lock:
        _idle.append((conninfo, connection, time.monotonic()))
        extra = [_idle.pop(0) for _ in range(len(_idle) - KEPT)]
        _schedule_cleanup(extra)
    for _, old, _ in extra:
        old.close()


def _schedule_cleanup(closing):
    """Under the lock, keep idle sessions only if a timer can retire them."""
    global _timer
    if _timer is not None or not _idle:
        return
    timer = threading.Timer(IDLE_SECONDS, _close_old)
    timer.daemon = True
    try:
        timer.start()
    except RuntimeError:
        closing.extend(_idle)
        _idle.clear()
    else:
        _timer = timer


def _close_old():
    global _timer
    limit = time.monotonic() - IDLE_SECONDS
    with _lock:
        old = [item for item in _idle if item[2] <= limit]
        _idle[:] = [item for item in _idle if item[2] > limit]
        _timer = None
        _schedule_cleanup(old)
    for _, connection, _ in old:
        connection.close()


@atexit.register
def close_idle():
    with _lock:
        old = list(_idle)
        _idle.clear()
    for _, connection, _ in old:
        connection.close()
