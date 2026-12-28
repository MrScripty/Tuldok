"""B23 workflow declarations, accounting and retained evidence."""
from pathlib import Path
import tempfile
import unittest

from scripts import benchmark_evaluator_reverts as trial


class Workflow(unittest.TestCase):
    def test_rule_edges_cover_producers_sources_and_one_directory_per_stage(self):
        spec = dict(deps=['code/evaluate.py', 'products/data/one', 'products/data/two',
                          'products/fit/model.safetensors'], cmd="env python 'a{b}'", outs=['products/evaluate'])
        text = trial.snakefile(dict(evaluate=spec))
        self.assertIn("input: ['code/evaluate.py', 'products/data', 'products/fit']", text)
        self.assertIn("output: directory('products/evaluate')", text)
        self.assertIn("env python 'a{{b}}'", text)

    def test_restoration_may_reuse_the_evaluation_but_must_never_refit(self):
        for task, stages in [('first', ['fit', 'evaluate']), ('edit', []), ('edit', ['evaluate', 'evaluate']),
                             ('restore', ['data']), ('restore', ['fit', 'evaluate'])]:
            with self.subTest(task=task, stages=stages), self.assertRaises(ValueError):
                trial.check_stages(task, stages)
        trial.check_stages('restore', [])
        trial.check_stages('restore', ['evaluate'])

    def test_upstream_check_notices_identical_replacement_but_ignores_the_evaluator(self):
        with tempfile.TemporaryDirectory() as folder:
            dirs = {key: Path(folder) / key for key in trial.b.STAGES}
            for path in dirs.values():
                path.mkdir()
                (path / 'out').write_bytes(b'x')
            original = trial.upstream(dirs)
            (dirs['evaluate'] / 'out').write_bytes(b'y')
            self.assertEqual(trial.upstream(dirs), original)
            replacement = dirs['fit'] / 'new'
            replacement.write_bytes(b'x')
            replacement.replace(dirs['fit'] / 'out')
            self.assertNotEqual(trial.upstream(dirs), original)

    def test_answer_timing_and_recomputation_are_separate_from_throughput(self):
        workflows = {}
        for i, name in enumerate(trial.ENGINES):
            rows = [dict(task=task, answer=x, command=0.1, executed=['evaluate'] if x > 2 or task == 'edit' else [])
                    for task in ('edit', 'restore') for x in (8, 1, 3, 2)]
            workflows[name] = dict(training=dict(rate=100 - 5 * i, peak_rss_kib=100), requests=rows)
        trial.summary(workflows)
        self.assertEqual(workflows['dvc']['restore'], dict(median=2.5, evaluations=2))
        self.assertEqual(workflows['tuldok']['edit'], dict(median=2.5, evaluations=4))
        self.assertTrue(workflows['snakemake']['within_budget'])
        self.assertFalse(workflows['tuldok']['within_budget'])
