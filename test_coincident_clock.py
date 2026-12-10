import csv
from fractions import Fraction
import io
import itertools
from pathlib import Path
import unittest

from forge_book import checked
from forge_ui import DEFAULT,render

FIXTURE=Path(__file__).with_name('study_examples')/'fictional-coincident-clock.csv'
FIELDS=DEFAULT|dict(source='operator',csv=FIXTURE.read_text(),feed='INVENTED-CLOCK',symbol='SAME-BIN',
                    continuity='clock-v1',train='1',asof='2025-03-02T12:00:00.000000004Z')


class CoarseClockTest(unittest.TestCase):
    def test_independent_fraction_clock_and_sequence_oracle(self):
        rows=[a for a in csv.DictReader(io.StringIO(FIELDS['csv'])) if a['session']=='LATER']
        def mid(d):return Fraction(int(d['bid_ticks'])+int(d['ask_ticks']),2)
        pairs=[];gaps=ties=0
        for a,b in itertools.pairwise(rows):
            if int(b['sequence'])-int(a['sequence'])!=1:
                gaps+=1
            elif a['timestamp_utc']==b['timestamp_utc']:
                ties+=1
            else:
                pairs.append(mid(b)-mid(a))
        self.assertEqual(pairs,[-3,0,4])
        result=checked(FIELDS)
        self.assertEqual(result['train_pairs'],27)
        self.assertEqual(result['holdout_pairs'],len(pairs))
        self.assertEqual(result['pair_loss_reasons']['holdout'],{'sequence_gap':gaps,'same_capture_timestamp':ties,'session_end_or_asof':1})
        self.assertEqual(result['class_counts'],{'down':1,'flat':1,'up':1})
        self.assertEqual(len(result['selected_recent_snapshots']),8)
        self.assertIn('same endpoint capture clock',render(result))

    def test_no_distinct_capture_endpoints_refuses_with_explicit_reason(self):
        f=FIELDS|{'asof':'2025-03-02T12:00:00.000000000Z'}
        with self.assertRaisesRegex(ValueError,'share a capture timestamp'):
            checked(f)
