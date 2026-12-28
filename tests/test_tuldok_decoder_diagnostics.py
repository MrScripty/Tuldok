"""Saved diagnostic consistency and safe offline presentation, independent of PyTorch."""
from copy import deepcopy
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
from statistics import median
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / 'examples/byte-decoder'
EVIDENCE = ROOT / 'docs/plans/single-computer-ai-research'
with patch.object(sys, 'path', [str(EXAMPLE), *sys.path]):
    import diagnostics_view as view


class Tags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)


class Diagnostics(unittest.TestCase):
    def setUp(self):
        self.raw = (EVIDENCE / 'm4-reference.json').read_bytes()
        self.doc = json.loads(self.raw)

    def test_measured_updates_and_signed_deltas(self):
        for profile, step, count in [('quick', 8, 370176), ('reference', 24, 50563072)]:
            raw = (EVIDENCE / f'm4-{profile}.json').read_bytes()
            doc = json.loads(raw)
            self.assertIn(hashlib.sha256(raw).hexdigest(), view.render(raw))
            self.assertLess(doc['peak_rss_kib'], 4 * 1024**2)
            self.assertLess(doc['seconds'], 600)
            for arm in doc['arms'].values():
                self.assertEqual(arm['step'], step)
                replay = arm['replay']
                self.assertEqual(replay['suffix']['final_parameters'], count)
                self.assertEqual(replay['step'], step + 1)
                self.assertEqual(replay['suffix']['additional_updates'], step - 1)
                times = replay['pairs_seconds']
                self.assertEqual([t['first'] for t in times], ['probes', 'plain'] * 2)
                for key in ('plain', 'probes'):
                    self.assertEqual(median(t[key] for t in times), replay['median_seconds'][key])
                for row in replay['observation']['parameters'].values():
                    self.assertEqual(row['optimizer']['step'], step + 1)
                    self.assertGreater(row['delta']['l2'], 0)
        self.assertEqual(view.render(self.raw), (EVIDENCE / 'm4-reference.html').read_text())
        self.assertIn('+4.0522', view.render(self.raw))
        self.assertIn('-0.0552', view.render(self.raw))

    def test_fixed_affinity_preserved_every_scientific_result(self):
        for profile in ['quick', 'reference']:
            reports = []
            for suffix in ['', '-affinity']:
                raw = (EVIDENCE / f'm4-{profile}{suffix}.json').read_bytes()
                view.render(raw)
                doc = json.loads(raw)
                self.assertLess(doc.pop('seconds'), 600)
                self.assertLess(doc.pop('peak_rss_kib'), 4 * 1024**2)
                for arm in doc['arms'].values():
                    for field in ['median_seconds', 'pairs_seconds', 'overhead_fraction']:
                        arm['replay'].pop(field)
                reports.append(doc)
            self.assertEqual(*reports)

    def test_refuse_mixed_products_bad_masks_and_false_ranking(self):
        for alter in [lambda doc, arm: arm.update(run=doc['arms']['full']['run']),
                      lambda doc, arm: arm.update(checkpoint='invalid'),
                      lambda doc, arm: arm.update(step=23),
                      lambda doc, arm: arm['trace'][0].update(loss=float('nan')),
                      lambda doc, arm: arm['trace'][1].update(offsets=[1, 2]),
                      lambda doc, arm: arm['replay']['suffix'].update(final_tensors=1),
                      lambda doc, arm: arm['replay'].update(overhead_fraction=0),
                      lambda doc, arm: arm['settings'].update(seed=29),
                      lambda doc, arm: arm['validation_nll'].reverse(),
                      lambda doc, arm: doc['selected'].update(case=doc['cases'][0]),
                      lambda doc, arm: arm['last_query']['blocks']['blocks.0']['attention']['weights'].reverse()]:
            doc = deepcopy(self.doc)
            alter(doc, doc['arms']['local'])
            with self.assertRaises(ValueError):
                view.render(json.dumps(doc).encode())

    def test_case_labels_and_generated_samples_never_become_markup(self):
        doc = self.doc
        old = doc['selected']['case']
        payload = '</td><script>alert(1)</script><img src=x>'
        doc['cases'][doc['cases'].index(old)] = doc['selected']['case'] = payload
        doc['arms']['full']['sample']['hex'] = b'<img src=x>'.hex()
        html = view.render(json.dumps(doc).encode())
        reader = Tags()
        reader.feed(html)
        self.assertFalse({'script', 'img', 'link', 'iframe', 'object'} & set(reader.tags))
        self.assertIn('&lt;img src=x&gt;', html)
        self.assertIn('default-src \'none\'', html)
