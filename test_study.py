"""Checks against a new authored chronology, not the shipped seeded generator."""
import json
from pathlib import Path
import unittest

from forge_book import checked
from forge_ui import DEFAULT
from study import reopen, seal

RAW=Path(__file__).with_name('study_examples').joinpath('fictional-reversal.csv').read_text()
FIELDS=DEFAULT | dict(source='operator', csv=RAW, asset_class='fictional', feed='AUTHORED-MICRO',
                      symbol='QUEUE-A', continuity='V2', train='1', asof='2025-02-11T12:00:00.000000014Z')


class VerifiedStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result=checked(FIELDS)
        cls.receipt=seal(FIELDS, cls.result)
        cls.text=json.dumps(cls.receipt)

    def test_independent_reversal_arithmetic(self):
        r=self.result
        self.assertEqual(r['train_sessions'], ['CAL-A'])
        self.assertEqual(r['holdout_sessions'], ['TEST-B'])
        self.assertEqual((r['train_pairs'],r['holdout_pairs']),(31,12))
        self.assertEqual(r['pair_loss_reasons']['holdout'],{'sequence_gap':1,'session_end_or_asof':1})
        self.assertEqual(r['class_counts'],{'down':8,'flat':0,'up':4})
        first=r['selected_recent_snapshots'][0]
        self.assertEqual((first['spread_ticks'],first['microprice_proxy_ticks'],first['depth_imbalance']),(2,'801/2','7/13'))
        # All twelve future moves run against the training-aligned queue signal.
        self.assertEqual(r['comparison']['touch']['nonflat_direction_correct'],0)
        self.assertGreater(r['comparison']['touch']['mean_brier'],r['comparison']['prior']['mean_brier'])
        self.assertEqual(r['comparison']['touch']['cost_sensitivity'][0]['mean_net_ticks'],'-3')

    def test_recipe_excludes_raw_and_locks_settings(self):
        self.assertNotIn('csv',self.receipt['recipe'])
        self.assertNotIn(RAW.splitlines()[1],self.text)
        locked, result=reopen(self.text,FIELDS|dict(train='8',fee='4.00'),checked)
        self.assertEqual((locked['train'], locked['fee']),('1','0.25'))
        self.assertEqual(result,self.result)

    def test_future_only_change_fails_exact_submission(self):
        # Last submitted row is after cutoff and does not alter normalized visible hash.
        updated=FIELDS|dict(csv=RAW.rstrip()+'\n\n')
        self.assertNotEqual(updated['csv'],RAW)
        with self.assertRaisesRegex(ValueError,'does not match'):
            reopen(self.text,updated,checked)
        with self.assertRaisesRegex(ValueError,'Reselect'):
            reopen(self.text,FIELDS|dict(csv=''),checked)

    def test_tampered_result_and_duplicate_receipt_fail(self):
        with self.assertRaisesRegex(ValueError,'do not reproduce'):
            reopen(json.dumps(self.receipt|{'study_result_sha256':'1'*64}),FIELDS,checked)
        with self.assertRaisesRegex(ValueError,'Duplicate'):
            reopen(self.text.replace('"schema":','"schema":"fake","schema":'),FIELDS,checked)
