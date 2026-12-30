"""What one process keeps between reads: each kept answer must end with the facts it was worked out from.

Database tests run only when TULDOK_DATABASE_URL names a disposable cluster, as in test_tuldok_project_store.
"""
from concurrent.futures import ThreadPoolExecutor
import contextlib
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from psycopg import sql  # noqa: E402

from metadata import connection_info  # noqa: E402
import release_validation  # noqa: E402
from tuldok_project import __main__, builds, connections, definition_rows, dependencies, folder, results  # noqa: E402
from tuldok_project import kept, operations, result_rows, service, store  # noqa: E402
import test_tuldok_project_store as stores  # noqa: E402


class FileDigests(unittest.TestCase):
    """folder.read_sha256 reads a settled file once, and again whenever it may have changed."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.file = Path(directory.name) / 'a.json'
        self.directory = os.open(directory.name, os.O_RDONLY)
        self.addCleanup(os.close, self.directory)

    def digest(self):
        return folder.read_sha256(self.directory, 'a.json', 100)

    def settle(self):
        """Wait out the window in which another write could leave the same times."""
        now = time.time_ns() + 2 * folder._SETTLED_NS
        patcher = mock.patch.object(folder.time, 'time_ns', return_value=now)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_settled_file_is_read_once(self):
        self.file.write_bytes(b'one')
        self.settle()
        expected = hashlib.sha256(b'one').hexdigest()
        self.assertEqual(self.digest(), expected)
        with mock.patch.object(folder, 'read', side_effect=AssertionError('read again')):
            self.assertEqual(self.digest(), expected)

    def test_a_file_just_written_is_not_kept(self):
        self.file.write_bytes(b'one')
        self.digest()
        with mock.patch.object(folder, 'read', wraps=folder.read) as reads:
            self.digest()
            reads.assert_called_once()

    def test_an_edit_of_the_same_size_and_modification_time_is_seen(self):
        self.file.write_bytes(b'one')
        times = self.file.stat()
        self.settle()
        self.digest()
        time.sleep(0.02)
        self.file.write_bytes(b'two')
        os.utime(self.file, ns=(times.st_atime_ns, times.st_mtime_ns))
        self.assertEqual(self.digest(), hashlib.sha256(b'two').hexdigest())

    def test_a_link_and_an_oversize_file_are_still_refused(self):
        self.file.write_bytes(b'one')
        self.settle()
        self.digest()
        self.file.write_bytes(b'x' * 101)
        with self.assertRaises(folder.Unsafe):
            self.digest()
        self.file.unlink()
        self.file.symlink_to('b.json')
        with self.assertRaises(folder.Unsafe):
            self.digest()


class Kept(unittest.TestCase):
    def test_the_least_recently_used_goes_first(self):
        held = kept.Kept(2)
        held.put('a', 1)
        held.put('b', 2)
        held.get('a')
        held.put('c', 3)
        self.assertEqual([held.get(name) for name in 'abc'], [1, None, 3])

    def test_overlapping_use_keeps_the_bound_and_every_answer_under_its_own_name(self):
        held, wrong = kept.Kept(16), []

        def use(seed):
            for n in range(4000):
                name = (n * seed) % 40
                found = held.get(name)
                if found is None:
                    held.put(name, name * 2)
                elif found != name * 2:
                    wrong.append((name, found))

        with ThreadPoolExecutor(8) as pool:
            for done in [pool.submit(use, seed) for seed in (1, 3, 7, 9, 11, 13, 17, 19)]:
                done.result()
        self.assertEqual(wrong, [])
        self.assertLessEqual(len(held._held), 16)


class ResultsText(unittest.TestCase):
    def test_cells_from_the_database_are_written_as_rows_are(self):
        """The csv module writes the cells itself; its text must stay what the format always had."""
        cells = ('a,b', 'm', 'k=v', 3, 0, 1e-05, -0.0, 1e+16, 0.1, None, 5.0, 'c' * 40, '2026-01-01T00:00:00Z')
        for token, header in (('', results.COLUMNS), ('-', (*results.COLUMNS, 'producer'))):
            row = results.summary_row(*cells, *results.split_producer(token))
            line = '"a,b",m,k=v,3,0,1e-05,-0.0,1e+16,0.1,,5.0,' + 'c' * 40 + ',2026-01-01T00:00:00Z' + (token and ',' + token)
            self.assertEqual(results.write_records([(*cells, token)]), ','.join(header) + '\n' + line + '\n')
            self.assertEqual(results.write_results([row]), results.write_records([(*cells, token)]))


class ProductSizes(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name) / 'product'
        (self.root / 'a/b').mkdir(parents=True)
        (self.root / 'a/b/one').write_bytes(b'12345')
        (self.root / 'two').write_bytes(b'123')

    def problem(self, outputs=None, size=None):
        return builds._shape_problem({'directory': str(self.root), 'run_id': 'f' * 32, 'bytes': size,
                                      'outputs': outputs})

    def test_a_link_counts_as_itself_and_is_never_followed(self):
        (self.root / 'loop').symlink_to('loop')
        (self.root / 'away').symlink_to('/usr')
        # As os.walk lists them: a link to a directory is left out, any other link is a file of its own size.
        self.assertEqual(builds._size(self.root, strict=True), 8 + len('loop'))

    def test_outputs_are_judged_below_the_opened_root(self):
        good = {'x': {'path': 'a/b/one', 'bytes': 5}, 'y': {'path': 'a/b', 'bytes': 5}, 'z': {'path': 'two', 'bytes': 3}}
        self.assertIsNone(self.problem(good))
        self.assertIsNone(self.problem(size=8))
        self.assertIn('changed size', self.problem({**good, 'z': {'path': 'two', 'bytes': 4}}))
        self.assertIn('missing', self.problem({'x': {'path': 'a/b/none', 'bytes': 5}}))
        (self.root / 'a/b').rename(self.root / 'c')
        (self.root / 'a/b').symlink_to(self.root / 'c')
        self.assertIn('replaced by a link', self.problem(good))
        self.assertEqual(builds._shape_problem({'directory': str(self.root / 'a/b'), 'outputs': None, 'bytes': None}),
                         'its local output directory is missing or inaccessible')

    def test_no_descriptor_is_left_open(self):
        before = len(os.listdir('/proc/self/fd'))
        for outputs in (None, {'x': {'path': 'a/b/one', 'bytes': 5}}, {'x': {'path': 'gone', 'bytes': 5}}):
            self.problem(outputs, 1)
        self.assertEqual(len(os.listdir('/proc/self/fd')), before)


class QuickPaths(unittest.TestCase):
    """The short way answers as the full way does."""

    def test_one_command_is_parsed_as_the_whole_command_line_is(self):
        def outcome(parse, words):
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                try:
                    found = vars(parse(words))
                except SystemExit as exc:
                    found = exc.code
            return found, out.getvalue(), err.getvalue()

        for words in (['check', 'F'], ['check', 'F', '--json'], ['check'], ['check', '--help'], ['check', 'F', '--no'],
                      ['nothing', 'F'], ['--help'], [], ['decision-proposal', 'list', 'F', '--revision', '0' * 40],
                      ['decision-proposal', 'list', 'F'], ['status', 'F', 'extra'], ['chec', 'F']):
            with self.subTest(words=words):
                self.assertEqual(outcome(__main__._parse, words), outcome(__main__._parser().parse_args, words))

    def test_a_sound_row_is_one_the_full_check_finds_nothing_in(self):
        benchmark = {'subjects': [{'name': 'a'}], 'metrics': [{'id': 'm'}],
                     'summary': {'group_by': ['k'], 'statistics': ['mean']}}
        sound = {'subject': 'a', 'metric': 'm', 'group': 'k=1', 'count': '2', 'unavailable': '0', 'mean': '1e-05',
                 'median': '', 'p10': '', 'p90': '', 'min': '', 'max': '', 'commit': '', 'produced': '2026-01-02'}
        names = results._benchmark_names(benchmark)
        self.assertTrue(results._row_is_sound(sound, *names))
        for field, value in (('subject', 'b'), ('metric', 'n'), ('group', 'x=1'), ('count', '-1'), ('count', '0'),
                             ('unavailable', ''), ('mean', ''), ('mean', 'nan'), ('median', '1,2'), ('max', '.5'),
                             ('commit', 'A' * 40), ('produced', '2026-02-30')):
            with self.subTest(field=field, value=value):
                row = {**sound, field: value}
                self.assertFalse(results._row_is_sound(row, *names))
                self.assertTrue(results._row_problems(row, *names))

    def test_a_summary_row_equals_one_made_field_by_field(self):
        cells = 'a', 'm', '', 2, 0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, '', '2026-01-02', '-', ''
        self.assertEqual(results.summary_row(*cells), results.SummaryRow(*cells))
        with self.assertRaises(ValueError):
            results.summary_row(*cells[:-1])

    def test_an_unreadable_unrelated_module_does_not_prevent_startup(self):
        source = Path(release_validation.__file__)
        read = Path.read_bytes
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            module = root / source.name
            module.write_bytes(read(source))
            unrelated = root / 'unrelated.py'
            unrelated.touch()

            def limited(path):
                if path == unrelated:
                    raise PermissionError(path)
                return read(path)

            with mock.patch.object(Path, 'read_bytes', limited):
                loaded = runpy.run_path(str(module))
                self.assertEqual(loaded['IMPORTED_DEFINITION_FILES'], release_validation.definition_files(root))
                # A required module must still be readable at import time.
                unrelated = unrelated.rename(root / 'mesh_release.py')
                with self.assertRaises(PermissionError):
                    runpy.run_path(str(module))

    def test_the_import_closure_waits_but_describes_the_files_as_imported(self):
        root = Path(release_validation.__file__).resolve().parent
        self.assertEqual(release_validation.IMPORTED_DEFINITION_FILES, release_validation.definition_files(root))
        with self.assertRaises(AttributeError):
            release_validation.NOTHING_OF_THIS_NAME


class KeptRows(stores.StoreCase):
    def test_an_edit_in_the_database_replaces_only_its_own_document(self):
        project = self.open()
        first = definition_rows.read(project._connection, project.schema)
        self.assertIs(definition_rows.read(project._connection, project.schema), first)
        text = self.edited('steps/solver', lambda document: document.update(title='Another title'))
        project.set_definition('steps/solver', text)
        second = definition_rows.read(project._connection, project.schema)
        self.assertIsNot(second, first)
        before, after = first.definitions(removed=False), second.definitions(removed=False)
        self.assertEqual(after['steps/solver']['title'], 'Another title')
        self.assertIs(after['datasets/waves'], before['datasets/waves'])

    def test_a_change_undone_by_the_server_is_not_kept(self):
        project = self.open()
        with contextlib.suppress(RuntimeError), project._connection.transaction():
            project._execute("UPDATE {schema}.definitions SET title = 'Undone'")
            inside = definition_rows.read(project._connection, project.schema)
            self.assertEqual({row.title for row in inside.rows}, {'Undone'})
            raise RuntimeError
        outside = definition_rows.read(project._connection, project.schema)
        self.assertNotIn('Undone', {row.title for row in outside.rows})

    def test_the_callers_mapping_is_its_own(self):
        project = self.open()
        project._documents().clear()
        self.assertTrue(project._documents())

    def test_answers_about_summary_rows_end_with_any_change_to_them(self):
        project = self.open()
        facts = result_rows.summary_facts(project._connection, project.schema)
        self.assertIs(result_rows.summary_facts(project._connection, project.schema), facts)
        held = project._execute('SELECT count(*) FROM {schema}.result_summaries').fetchone()[0]
        self.assertGreater(held, 0)
        self.database().execute(sql.SQL('UPDATE {}.result_summaries SET unavailable = unavailable').format(
            sql.Identifier(project.schema)))
        self.assertIsNot(result_rows.summary_facts(project._connection, project.schema), facts)

    def test_the_view_key_is_the_fingerprint_of_its_parts(self):
        from tuldok_project import display
        view = display._View(self.open())
        parts = [{'a': 1}, view.inspection.state['project'], view.inspection.texts, view.rows, view.local, view.status, []]
        self.assertEqual(view.key({'a': 1}, []), dependencies.fingerprint(copy.deepcopy(parts)))

    def test_open_while_a_notebook_is_reading_the_runs(self):
        self.close(self.open())
        reader = self.database()
        with reader.transaction():
            reader.execute(sql.SQL('SELECT id FROM {}.runs LIMIT 1').format(sql.Identifier(self.schema)))
            self.close(self.open())

    def test_current_schema_needs_no_exclusive_table_locks(self):
        project = self.open()
        db = project._connection
        with db.transaction():
            project._create_schema()
            exclusive = db.execute("""
                SELECT c.relname FROM pg_locks l JOIN pg_class c ON c.oid = l.relation
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE l.pid = pg_backend_pid() AND l.mode = 'AccessExclusiveLock'
                  AND n.nspname = %s""", (self.schema,)).fetchall()
            self.assertEqual(exclusive, [])

    def test_missing_migration_column_is_restored_on_open(self):
        self.close(self.open())
        db = self.database()
        db.execute(sql.SQL('ALTER TABLE {}.runs DROP COLUMN gpu_report').format(sql.Identifier(self.schema)))
        self.close(self.open())
        db.execute(sql.SQL('SELECT gpu_report FROM {}.runs LIMIT 1').format(sql.Identifier(self.schema)))

    def test_a_table_changed_by_hand_is_brought_up_to_date_again(self):
        for _ in range(2):      # the import that makes the schema, then the first opening of it
            self.close(self.open())
        with mock.patch.object(store.Project, '_create_schema', autospec=True,
                               side_effect=store.Project._create_schema) as create:
            self.close(self.open())
            create.assert_not_called()
            self.database().execute(sql.SQL('ALTER TABLE {}.definitions ADD COLUMN IF NOT EXISTS other text').format(
                sql.Identifier(self.schema)))
            self.close(self.open())
            create.assert_called_once()


class SharedAnswers(stores.StoreCase):
    OWNER = {'kind': 'owner', 'id': 'test', 'name': 'test',
             'scopes': ['inspect', 'edit', 'cancel', 'execute', 'approve-execution']}

    def test_no_read_changes_what_later_reads_share(self):
        """Every operation that needs no more than one reference, over documents and answers held from before."""
        served = service.Service(self.folder)
        project = self.open()
        rows = definition_rows.read(project._connection, project.schema)
        references = [row.reference for row in rows.rows]
        self.close(project)
        before = json.dumps([row.document for row in rows.rows], sort_keys=True)
        answered = set()
        for operation in operations.OPERATIONS:
            if operation.mutation:
                continue
            required = operation.arguments.get('required', [])
            for arguments in ([{}] if not required else
                              [{required[0]: value} for reference in references
                               for value in (reference, reference.split('/')[1])] if len(required) == 1 else []):
                with contextlib.suppress(store.ProjectError):
                    first = json.dumps(served.call(operation.name, dict(arguments), self.OWNER), default=str)
                    answered.add(operation.name)
                    self.assertEqual(json.dumps([row.document for row in rows.rows], sort_keys=True), before,
                                     (operation.name, arguments))
                    self.assertTrue(first)
        self.assertLessEqual({'summary', 'definitions', 'definition', 'graph', 'map', 'status', 'check', 'report',
                              'results_overview'}, answered)
        self.assertIs(self.reread(), rows)

    def reread(self):
        project = self.open()
        return definition_rows.read(project._connection, project.schema)


class Connections(stores.StoreCase):
    def setUp(self):
        super().setUp()
        connections.close_idle()
        self.addCleanup(connections.close_idle)

    def test_closing_without_a_timer_releases_the_database_session(self):
        project = self.open()
        used = project._connection
        with mock.patch.object(connections, '_timer', None), mock.patch.object(
                threading.Timer, 'start', side_effect=RuntimeError("can't start new thread")):
            self.close(project)
            self.assertIsNone(connections._timer)
        self.assertTrue(used.closed)
        self.assertIsNone(connections.take(connection_info()))

    def test_the_next_reader_gets_a_clean_connection(self):
        project = self.open()
        used = project._connection
        used.execute("SET work_mem = '1MB'")
        used.execute('CREATE TEMP TABLE left_behind (n int)')
        self.close(project)
        again = self.open()
        self.assertIs(again._connection, used)
        self.assertNotEqual(used.execute('SHOW work_mem').fetchone()[0], '1MB')
        self.assertIsNone(used.execute("SELECT to_regclass('left_behind')").fetchone()[0])

    def test_a_closed_project_holds_no_lock_and_cannot_be_used(self):
        project = self.open()
        self.close(project)
        with self.assertRaises(store.psycopg.OperationalError):
            project.status()
        free = self.database().execute('SELECT pg_try_advisory_lock(%s)', (store._lock_key(self.schema),)).fetchone()[0]
        self.assertTrue(free)

    def test_a_connection_ended_by_the_server_is_replaced(self):
        project = self.open()
        process = project._connection.info.backend_pid
        self.close(project)
        self.database().execute('SELECT pg_terminate_backend(%s, 5000)', (process,))
        self.assertNotEqual(self.open()._connection.info.backend_pid, process)

    def test_overlapping_readers_never_hold_one_connection_together(self):
        in_use, shared, lock = set(), [], threading.Lock()
        conninfo = connection_info()

        def use():
            for _ in range(25):
                connection = connections.take(conninfo) or store.psycopg.connect(conninfo, autocommit=True)
                with lock:
                    if id(connection) in in_use:
                        shared.append(connection)
                    in_use.add(id(connection))
                connection.execute('SELECT 1')
                with lock:
                    in_use.discard(id(connection))
                connections.give(conninfo, connection)

        with ThreadPoolExecutor(8) as pool:
            for done in [pool.submit(use) for _ in range(8)]:
                done.result()
        self.assertEqual(shared, [])
        self.assertLessEqual(len(connections._idle), connections.KEPT)

    def test_an_unfinished_transaction_is_not_passed_on(self):
        project = self.open()
        used = project._connection
        used.execute('BEGIN')
        self.close(project)
        self.assertTrue(used.closed)


if __name__ == '__main__':
    unittest.main()
