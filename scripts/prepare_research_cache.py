"""Warm a new profile's private import cache without opening a project or database."""
import importlib.util
from pathlib import Path
import py_compile
import sys


def main():
    root = Path(__file__).resolve().parents[1]
    cache = Path(sys.prefix).parent / 'bytecode'
    if (not sys.flags.isolated or sys.prefix == sys.base_prefix or str(cache) != sys.pycache_prefix
            or sys.dont_write_bytecode):
        raise RuntimeError('Run only from the private research installer.')

    # Load the same modules as a fresh build. This also populates the redirected
    # cache for the standard library and database driver, outside their source trees.
    sys.path[:0] = [str(root), str(root / 'scripts')]
    import local_postgres  # noqa: F401
    import psycopg  # noqa: F401
    from tuldok_project import __main__, builds, plan  # noqa: F401

    # A checkout edit can preserve both file size and modification time.
    # Recompile every generated entry with content-based invalidation.
    sys.dont_write_bytecode = True
    for entry in cache.rglob('*.pyc'):
        source = importlib.util.source_from_cache(str(entry))
        py_compile.compile(source, cfile=str(entry), doraise=True,
                           invalidation_mode=py_compile.PycInvalidationMode.CHECKED_HASH)


if __name__ == '__main__':
    main()
