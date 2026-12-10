import csv
from fractions import Fraction
from itertools import pairwise
import json
from pathlib import Path
import unittest

from forge_book import checked
from forge_ui import DEFAULT, render
from study import reopen, seal

FILE = Path(__file__).with_name('study_examples') / 'fictional-probability-tie.csv'
OPTIONS = DEFAULT | dict(source='operator',csv=FILE.read_text(),feed='AUTHORED-TIE',symbol='NEUTRAL',
                         train='1',asof='2025-05-02T13:00:00Z')


class ThreeWayDecisionPolicyTest(unittest.TestCase):
    def test_fixture_oracle_and_coverage(self):
        with FILE.open(newline='') as source:
            rows = list(csv.DictReader(source))
        def changes(session):
            bids = [int(r['bid_ticks']) for r in rows if r['session']==session]
            return [b-a for a,b in pairwise(bids)]
        self.assertEqual(changes('CAL'),[1,-1]*12)
        self.assertEqual(changes('LATER'),[-1,2,0,-4])
        p = [Fraction(13,27),Fraction(1,27),Fraction(13,27)]
        brier = sum(sum((proba-int(i==truth))**2 for i,proba in enumerate(p))
                    for truth in [0,2,1,0])/4
        out=checked(OPTIONS)
        for model in out['comparison'].values():
            self.assertEqual((model['three_way_abstentions'],model['three_way_calls']),(4,0))
            self.assertEqual((model['three_way_coverage'],model['correct_three_way']),(0,0))
            self.assertIsNone(model['three_way_accuracy_given_call'])
            self.assertAlmostEqual(model['mean_brier'],float(brier))
        self.assertIn('Equal highest probabilities yield no three-way class call',render(out))

    def test_unambiguous_caller_and_legacy_receipt_do_not_silently_change_rule(self):
        current=checked(OPTIONS)
        old=checked(OPTIONS,legacy=True)
        self.assertEqual(old['comparison']['prior']['correct_three_way'],2)
        self.assertEqual(old['comparison']['prior']['mean_brier'],current['comparison']['prior']['mean_brier'])
        for out,version in [(current,'v2'),(old,'v1')]:
            receipt=seal(OPTIONS,out)
            self.assertTrue(receipt['schema'].endswith(version))
            self.assertEqual(reopen(json.dumps(receipt),OPTIONS,checked)[1],out)
        with self.assertRaisesRegex(ValueError,'do not reproduce'):
            reopen(json.dumps(seal(OPTIONS,old)|{'schema':'q01-portable-study-v2'}),OPTIONS,checked)
        self.assertIn('Legacy receipt reproduced exactly',render(old))
        changed=OPTIONS['csv'].replace('12:00:24Z,24,99,101','12:00:24Z,24,101,103')
        decisive=checked(OPTIONS | {'csv':changed})['comparison']['prior']
        self.assertEqual((decisive['three_way_calls'],decisive['three_way_coverage']),(4,1))
        self.assertEqual(decisive['three_way_accuracy_given_call'],0.25)
