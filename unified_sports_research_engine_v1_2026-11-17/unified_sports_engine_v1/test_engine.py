"""Deterministic tests. `python -m unittest -v test_engine.py`."""
import unittest
from datetime import date
import json
import numpy as np
from pathlib import Path
from sports_engine import ROOT,load_fixtures,model_for,forecast,combo,check_leg,backtest,ScoreModel,stable_seed

class TestEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixtures=load_fixtures()
        cls.sas=next(f for f in cls.fixtures if f.id=='NBA-2026-11-17-PISTONS-SPURS')
    def test_fixture_timezone(self):
        self.assertEqual(self.sas.jst,'2026-11-18 10:00 JST')
        self.assertEqual(self.sas.date_et,date(2026,11,17))
    def test_all_fixtures(self):
        tomorrow=[f for f in self.fixtures if f.jst.startswith('2026-11-18')]
        self.assertEqual(len([f for f in tomorrow if f.sport=='NBA']),5)
        self.assertEqual(len([f for f in tomorrow if f.sport=='NHL']),11)
        self.assertEqual(len([f for f in tomorrow if f.sport=='NFL']),0)
    def test_nhl_nfl_abstain(self):
        for s in ('NHL','NFL'):
            f=next(f for f in self.fixtures if f.sport==s)
            _,err=model_for(f)
            self.assertIn('INSUFFICIENT',err)
    def test_nba_regression(self):
        out=forecast(self.sas,[{'name':'spurs','type':'home_win'}],n=8000)
        self.assertEqual(out['status'],'RESEARCH_ONLY')
        self.assertGreater(out['market_forecasts']['spurs']['frequency'],.5)
        self.assertLess(out['market_forecasts']['spurs']['frequency'],.9)
    def test_same_game_logical(self):
        score=np.array([[100,105],[100,129],[102,101],[95,96]],float)
        a=check_leg(score,'home_win');b=check_leg(score,'home_win_margin_at_most',10)
        self.assertEqual((a&b).sum(),2)
        self.assertLessEqual((a&b).mean(),min(a.mean(),b.mean()))
    def test_cross_sport_abstains(self):
        ticket=json.loads((ROOT/'examples'/'research_combo_spurs_bruins.json').read_text())
        out=combo(ticket,self.fixtures,n=4000)
        self.assertEqual(out['status'],'ABSTAIN_INCOMPLETE_CROSS_SPORT_MODELS')
        self.assertIsNone(out['joint_probability'])
    def test_no_future_leakage(self):
        from legacy_nba_v3 import model_v3 as m
        games=m.load_games();teams=sorted({t for g in games for t in (g.away,g.home)})
        with self.assertRaises(AssertionError):m.fit(games,teams,m.CONFIGS[1],date(2026,11,14))
    def test_untrained_audit(self):
        self.assertEqual(backtest('NHL')['status'],'ABSTAIN_INSUFFICIENT_DATA')

if __name__=='__main__':unittest.main()

# Additional price tests are invoked by standard test discovery with this module.
class TestPriceSafety(unittest.TestCase):
    def test_missing_quote_abstention(self):
        from market_evaluation import binary_evaluation
        self.assertFalse(binary_evaluation(.8,{'ask_cents':None})['positive_edge_established'])
    def test_priced_but_unvalidated(self):
        from market_evaluation import binary_evaluation
        out=binary_evaluation(.8,{'ask_cents':60,'fee_cents':1,'observed_at':'2026-11-17T01:00:00+09:00','market_rules_verified':True})
        self.assertEqual(out['status'],'RESEARCH_ONLY_UNCALIBRATED')
        self.assertFalse(out['positive_edge_established'])
    def test_no_fabricated_combo_quote(self):
        from market_evaluation import combo_evaluation
        self.assertEqual(combo_evaluation(.5,{} )['status'],'MISSING_EXECUTABLE_COMBO_QUOTE')

class TestSyntheticAdapterMechanics(unittest.TestCase):
    def make_games(self,sport):
        from sports_engine import Game
        from datetime import timedelta
        teams=[f"T{i:02d}" for i in range(20)]
        games=[]
        for d in range(36):
            # Synthetic unit-test data, NOT real historical games.
            date0=date(2026,9,1)+timedelta(days=d*2)
            for j in range(8):
                a=teams[(j+d)%20];h=teams[(j+d+9)%20]
                if a==h:continue
                if sport=='NHL':ap=2+(j+d)%3;hp=3+(j+d)%3
                else:ap=13+(j*3+d)%22;hp=17+(j*2+d)%21
                games.append(Game(date0,a,h,ap,hp))
        return games
    def test_hockey_full_game_no_draw_after_ot(self):
        games=self.make_games('NHL')
        m=ScoreModel('NHL',games,date(2026,12,1))
        self.assertTrue(m.ready)
        s=m.sample('T00','T01',800,12345)
        self.assertTrue(np.all(s[:,0]!=s[:,1]))
    def test_football_adapter_can_fit(self):
        games=self.make_games('NFL')
        m=ScoreModel('NFL',games,date(2026,12,1))
        self.assertTrue(m.ready)
        s=m.sample('T00','T01',500,12345)
        self.assertEqual(s.shape,(500,2))
        self.assertTrue(np.all(s>=0))
    def test_data_older_than_four_days_stale(self):
        from sports_engine import Fixture, model_for
        f=Fixture('NBA','Pistons','Spurs','2026-11-24T01:00:00+00:00','test-staleness')
        _,error=model_for(f)
        self.assertIn('stale',error)
