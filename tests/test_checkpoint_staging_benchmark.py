"""Recompute the B39 comparisons, including the failed plume control."""
from statistics import median
import unittest

from scripts import benchmark_decoder as decoder, benchmark_staging


class StagingEvidence(unittest.TestCase):
    def test_worker_observations_and_small_control(self):
        data = decoder.b1.read(decoder.REFERENCE.with_name('b39-timing.json'))
        reference = decoder.b1.read(decoder.REFERENCE.with_name('b36-recovery.json'))
        two = data['attempts']['d8d90098']['two']
        self.assertEqual(two['decoder']['sha256'], reference['fingerprint']['checkpoint'])
        self.assertEqual(set(data['attempts']), {'c1321a89', 'd8d90098'})
        pairs = [(p, e) for p in range(1, 7) for e in (('before', 'after') if p % 2 else ('after', 'before'))]
        for attempt, results in data['attempts'].items():
            for label, affinity in [('one', [8]), ('two', [6, 8])]:
                record = results[label]
                self.assertEqual(record['script'], benchmark_staging.digest(decoder.b1.ROOT / 'scripts/benchmark_staging.py'))
                for model in ('decoder', 'image', 'plume'):
                    sample = record[model]
                    for key in ('sha256', 'identity', 'size'):
                        self.assertEqual(sample[key], two[model][key])
                    self.assertEqual(sample['affinity'], affinity)
                    self.assertEqual(sample['readers'], results['two']['decoder']['readers'])
                    rows = sample['trials']
                    self.assertEqual([(r['pair'], r['engine']) for r in rows], pairs)
                    for metric in ('wall', 'cpu'):
                        values = {e: median(r[metric] for r in rows if r['engine'] == e) for e in ('before', 'after')}
                        self.assertEqual(sample['summary'][metric], dict(values, ratio=values['after']/values['before']))
                    self.assertEqual(sample['summary']['peak_rss_kib'], max(r['rss_kib'] for r in rows))
                if attempt == 'd8d90098':
                    small = record['within_process']
                    self.assertEqual(small['affinity'], affinity)
                    self.assertEqual(small['identity'], record['plume']['identity'])
                    self.assertEqual(len(small['trials_ns']), 60)
                    times = {e: median(r[e] for r in small['trials_ns']) for e in ('before', 'after')}
                    self.assertEqual(small['median_ns'], times)
                    self.assertEqual(small['ratio'], times['after']/times['before'])
        self.assertLessEqual(two['decoder']['summary']['wall']['ratio'], 0.90)
        self.assertLessEqual(two['decoder']['summary']['cpu']['ratio'], 1.15)
        self.assertLess(two['decoder']['summary']['peak_rss_kib'], 64 * 1024)
        self.assertLessEqual(two['image']['summary']['wall']['ratio'], 1.05)
        self.assertGreater(two['plume']['summary']['wall']['ratio'], 1.05)
        self.assertLess(two['within_process']['ratio'], 1)
