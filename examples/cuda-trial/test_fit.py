"""Run with the example's PyTorch interpreter and CUDA hidden."""
import unittest

import fit


class Recall(unittest.TestCase):
    def test_no_repeated_sequences(self):
        train, validation = fit.examples()
        self.assertEqual((len(train), len(validation)), (8192, 256))
        self.assertEqual(len({row for row, query in train + validation}), 8448)
        for row, query in train + validation:
            self.assertEqual(sorted(row), list(range(16)))
            self.assertIn(query, range(16))

    def test_paired_recall_and_repeatability(self):
        _, validation = fit.examples()
        for positions in (False, True):
            rows = fit.train('cpu', positions)
            self.assertEqual(rows, fit.train('cpu', positions))
            self.assertEqual(len(rows), len(validation))
            correct = 0
            for i, (case, truth, prediction, confidence) in enumerate(rows):
                row, query = validation[i]
                self.assertEqual((case, truth), (i, row[query]))
                self.assertIn(prediction, range(16))
                self.assertTrue(0 <= confidence <= 1)
                correct += prediction == truth
            if positions:
                self.assertGreaterEqual(correct / len(rows), 0.90)
            else:
                self.assertLess(correct / len(rows), 0.15)
