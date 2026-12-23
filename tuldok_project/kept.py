"""A bounded store of answers that one process works out once and several requests may ask for together.

Each owner decides what names an answer completely, so that a changed fact is a different
name or a different stamp; nothing here judges whether an answer still holds. Two requests
that miss at once both work the answer out, and the later one is kept. What is kept is
shared: whoever takes a value must not change it.
"""
from collections import OrderedDict
import threading


class Kept:
    def __init__(self, most):
        self._most = most
        self._held = OrderedDict()      # least recently used first
        self._lock = threading.Lock()

    def get(self, name):
        """The value kept under name, or None."""
        with self._lock:
            if name not in self._held:
                return None
            self._held.move_to_end(name)
            return self._held[name]

    def put(self, name, value):
        with self._lock:
            self._held[name] = value
            self._held.move_to_end(name)
            while len(self._held) > self._most:
                self._held.popitem(last=False)
