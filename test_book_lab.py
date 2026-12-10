from fractions import Fraction as F
import hashlib,json,subprocess,sys,unittest
from pathlib import Path
R=Path(__file__).resolve().parent

class BookLab(unittest.TestCase):
    def cli(self,*args,rc=0):
        p=subprocess.run([sys.executable,'-B','book_lab.py',*args],cwd=R,capture_output=True,timeout=10)
        self.assertEqual(p.returncode,rc,p.stderr)
        if rc:
            self.assertEqual(p.stdout,b'');return p.stderr
        self.assertFalse(p.stderr)
        return p.stdout

    def test_direct_cli_and_exact_oracle(self):
        args=('--seed','7109','--session','17','--start','214','--end','225','--lag','0','--lag','2',
              '--fee','0.35','--stress','widen','--omit-event','218')
        raw=self.cli(*args)
        self.assertEqual(raw,self.cli(*args))
        doc=json.loads(raw)
        digest=doc.pop('report_sha256')
        self.assertEqual(digest,hashlib.sha256(json.dumps(doc,sort_keys=True,separators=(',',':')).encode()).hexdigest())
        self.assertIsNone(doc['regimes']['reversal']['mean_abs_depth_imbalance'])
        expected={'observed':0,'abstain_missing_anchor':0,'abstain_missing_snapshot_in_path':0,
                  'abstain_outside_selected_interval':0}
        rows={r['event']:r for r in doc['snapshots']}
        for event,row in rows.items():
            if event!=218:
                for version in ('base','stress'):
                    q=row[version]; b=q['book']
                    bids=sum(F(v)*w for v,w in zip(b['bid_size'],(F(1),F(3,5),F(7,20))))
                    asks=sum(F(v)*w for v,w in zip(b['ask_size'],(F(1),F(3,5),F(7,20))))
                    self.assertEqual(F(q['depth_imbalance']),(bids-asks)/(bids+asks))
                    self.assertEqual(F(q['weighted_bid_depth_units']),bids)
                    self.assertEqual(F(q['weighted_ask_depth_units']),asks)
                    low,high=b['bid'][0],b['ask'][0]
                    bs,az=b['bid_size'][0],b['ask_size'][0]
                    mid=F(high+low,2);spread=F(high-low,2)
                    self.assertEqual(F(q['touch_microprice_proxy_ticks']),mid+spread*F(bs-az,bs+az))
            for pair in row['lags']:
                lag=pair['lag'];j=event+lag
                tag=('abstain_missing_anchor' if event==218 else
                     'abstain_outside_selected_interval' if j+1>=225 else
                     'abstain_missing_snapshot_in_path' if event<=218<=j+1 else 'observed')
                expected[tag]+=1; self.assertEqual(pair['status'],tag)
                if tag=='observed':
                    for version in ('base','stress'):
                        first,last=(rows[t][version]['book'] for t in (j,j+1))
                        e_bid,e_ask=first['bid'][0],first['ask'][0]
                        x_bid,x_ask=last['bid'][0],last['ask'][0]
                        # Better of the two purely hypothetical opposite quote differences,
                        # independent of midpoint arithmetic; not an attainable return.
                        oracle=max(x_bid-e_ask,e_bid-x_ask)-F(7,20)
                        self.assertEqual(F(pair[version]['absolute_move_minus_hurdle_ticks']),oracle)
                    self.assertEqual(F(pair['stress']['illustrative_total_hurdle_ticks'])-
                                     F(pair['base']['illustrative_total_hurdle_ticks']),2)
        self.assertEqual(doc['lag_path_counts'],expected)
        self.assertEqual(expected,{'observed':12,'abstain_missing_anchor':2,
                         'abstain_missing_snapshot_in_path':4,'abstain_outside_selected_interval':4})

    def test_reversal_and_empty_missing_cases(self):
        r=json.loads(self.cli('--session','19','--start','10','--end','13','--stress','thin-bid'))
        self.assertEqual(r['selected_regime'],'reversal')
        for snap in r['snapshots']:
            a,b=snap['base'],snap['stress']
            self.assertEqual(b['book']['bid_size'],[max(1,n//2) for n in a['book']['bid_size']])
            self.assertEqual(a['half_spread_ticks'],b['half_spread_ticks'])
            self.assertLess(F(b['touch_imbalance']),F(a['touch_imbalance']))
        r=json.loads(self.cli('--session','19','--start','10','--end','11','--omit-event','10'))
        self.assertTrue(all(v['mean_abs_depth_imbalance'] is None for v in r['regimes'].values()))
        self.assertIn(b'1',self.cli('--session','19','--start','10','--end','10',rc=2))
