import csv, json, tempfile, unittest
from datetime import date, datetime, timezone
from pathlib import Path
from unittest import mock

import import_results as im
import paper_log
import v4_engine as eng
from v4_features import validate_snapshot

class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder=Path(self.temp.name)

    def _csv(self,path, rows):
        with path.open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=im.COLUMNS)
            w.writeheader();w.writerows(rows)

    def test_import_dry_run_and_provenance(self):
        current=self.folder/'nba_results.csv';incoming=self.folder/'new.csv'
        self._csv(current,[dict(date='2026-11-15',away='Spurs',home='Jazz',away_pts=110,home_pts=102)])
        self._csv(incoming,[dict(date='2026-11-16',away='Spurs',home='Jazz',away_pts=113,home_pts=108)])
        with mock.patch.object(im,'DEST',current),mock.patch.object(im,'LOG',self.folder/'audit.jsonl'):
            info=im.import_file(incoming,'https://www.nba.com/games','manual review',date(2026,11,17),True,True)
            self.assertEqual(info['added'],1)
            self.assertEqual(len(im.read_table(current)),1)
            result=im.import_file(incoming,'https://www.nba.com/games','manual review',date(2026,11,17),True,False)
            self.assertEqual(result['total'],2)
            self.assertTrue((self.folder/'audit.jsonl').exists())
            with self.assertRaises(ValueError):
                im.import_file(incoming,'https://www.nba.com/games','manual review',date(2026,11,17),True,False)

    def test_import_no_backfill_or_same_day_future(self):
        current=self.folder/'nba_results.csv';incoming=self.folder/'new.csv'
        self._csv(current,[dict(date='2026-11-15',away='Spurs',home='Jazz',away_pts=110,home_pts=102)])
        self._csv(incoming,[dict(date='2026-11-16',away='Spurs',home='Jazz',away_pts=113,home_pts=108)])
        with mock.patch.object(im,'DEST',current):
            with self.assertRaises(ValueError):
                im.import_file(incoming,'https://www.nba.com/games','manual review',date(2026,11,16),True,True)
            with self.assertRaises(ValueError):
                im.import_file(incoming,'http://example.com','manual review',date(2026,11,17),True,True)

    def test_import_requires_final_score_approval(self):
        with self.assertRaises(ValueError):
            im.import_file(Path('/not/there'),'https://www.nba.com','manual',date(2026,11,17),False,True)

    def test_paper_log_rejects_hindsight(self):
        row={'status':'PAPER_ONLY_ABSTAIN','version':'V4 research 0.2','gates':[],
             'source_ticket':{'legs':[{'away':'Spurs','home':'Jazz','tipoff_et':'2026-11-16T20:00:00-05:00'}]}}
        with self.assertRaises(ValueError):
            paper_log.record(row,now=datetime(2026,11,17,3,0,tzinfo=timezone.utc),log=self.folder/'p.jsonl')

    def test_paper_log_hash_locked_before_game(self):
        row={'status':'PAPER_ONLY_ABSTAIN','version':'V4 research 0.2','gates':[],
             'source_ticket':{'legs':[{'away':'Spurs','home':'Jazz','tipoff_et':'2026-11-16T20:00:00-05:00'}]}}
        h=paper_log.record(row,now=datetime(2026,11,16,23,0,tzinfo=timezone.utc),log=self.folder/'p.jsonl')
        self.assertEqual(len(h),64)
        self.assertEqual(json.loads((self.folder/'p.jsonl').read_text())['sha256'],h)

    def test_quote_no_sham_routing(self):
        ticket=json.loads((Path(__file__).parent/'examples/nov17_ticket.json').read_text())
        x=eng.research_ticket(ticket,n=200,seed=1)
        self.assertEqual(x['status'],'PAPER_ONLY_ABSTAIN')
        self.assertIn('UNVERIFIED_EXECUTABLE_QUOTE',x['gates'])
        self.assertIsInstance(x['joint_model_mixture_simulation']['joint']['p'],float)
        self.assertEqual(x['unvalidated_feature_scenario'].split(':')[0],'DISABLED')

    def test_benchmark_has_logloss_and_uncertainty_warning(self):
        x=eng.heldout_benchmark()
        self.assertIn('warning',x)
        self.assertIn('log_loss',x['markets']['home_win']['V4_50_50'])

if __name__=='__main__':unittest.main()
