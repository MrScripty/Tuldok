"""Give CPU stand-ins their own project storage and GPU policy."""
from contextlib import contextmanager
import os
from unittest import mock

from tuldok_project import gpu_guard, local


@contextmanager
def simulated_project_home(path):
    with mock.patch.dict(os.environ, {local.HOME_VARIABLE: str(path)}):
        # Tests that exercise admission supply their own readings and limits.
        for key in (gpu_guard.RESERVE, gpu_guard.LIMIT, gpu_guard.BACKGROUND):
            os.environ.pop(key, None)
        yield
