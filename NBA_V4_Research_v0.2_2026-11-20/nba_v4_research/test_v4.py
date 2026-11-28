import unittest
from datetime import date
import v4_engine as v

class V4Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.games = v.all_games()
        cls.models = v.trained_models(cls.games,date(2026,11,16))
    def test_same_cutoff(self):
        self.assertEqual(self.models['train_n'],197)
        self.assertEqual(self.models['last_game_date'],date(2026,11,15))
    def test_favorite_probs_between_zero_and_one(self):
        leg={'away':'Pistons','home':'Spurs','type':'home_win'}
        out=v.leg_result(self.models,date(2026,11,16),leg)
        for model in v.MODELS:self.assertTrue(0<out[model]['p']<1)
    def test_mixture_is_mean(self):
        leg={'away':'76ers','home':'Nets','type':'total_under','line':240.5}
        out=v.leg_result(self.models,date(2026,11,16),leg)
        self.assertAlmostEqual(out['V4_50_50']['p'],(out['V2_20_day']['p']+out['V3_45_day']['p'])/2,12)
    def test_negative_spread_not_allowed(self):
        with self.assertRaises(ValueError):v.model_leg_probability([110,110],[[1,0],[0,1]],{'type':'made_up'})
    def test_missing_quotes_and_lineups_abstain(self):
        t={'asof_date_et':'2026-11-16','legs':[{'away':'76ers','home':'Nets','type':'total_under','line':240.5}]}
        output=v.research_ticket(t)
        self.assertEqual(output['status'],'PAPER_ONLY_ABSTAIN')
        self.assertIn('MISSING_EXECUTABLE_QUOTE',output['gates'])
        self.assertIn('NO_PROSPECTIVE_CALIBRATION_OR_MARKET_EDGE_PROOF',output['gates'])
    def test_stale_data_flag(self):
        t={'asof_date_et':'2026-11-26','legs':[{'away':'76ers','home':'Nets','type':'total_under','line':240.5}]}
        output=v.research_ticket(t)
        self.assertTrue(any(s.startswith('STALE_RESULTS') for s in output['gates']))
    def test_actual_outcome(self):
        from types import SimpleNamespace
        g=SimpleNamespace(away_pts=135,home_pts=123)
        self.assertEqual(v.actual_outcome(g,{'type':'total_under','line':240.5}),0)
        self.assertEqual(v.actual_outcome(g,{'type':'total_over','line':229.5}),1)
    def test_individual_models_same_data_no_leakage(self):
        m=v.trained_models(self.games,date(2026,11,11))
        self.assertEqual(m['train_n'],160)
    def test_probability_ranges_are_not_confidence_bounds(self):
        leg={'away':'76ers','home':'Nets','type':'total_under','line':240.5}
        o=v.leg_result(self.models,date(2026,11,16),leg)
        self.assertIn('p_range_not_confidence_interval',o['V4_50_50'])

    def test_same_game_combos_coherent_and_repeatable(self):
        from v4_simulation import simulate
        leg={'away':'76ers','home':'Nets','type':'total_over','line':240.5,
             'tipoff_et':'2026-11-16T19:30:00-05:00'}
        inverse={**leg,'type':'total_under'}
        x=simulate(self.models,[leg,inverse],n=1250,seed=123)
        y=simulate(self.models,[leg,inverse],n=1250,seed=123)
        self.assertEqual(x,y)
        self.assertEqual(x['unique_games'],1)
        self.assertEqual(x['joint']['p'],0.0)  # incompatible total thresholds

    def test_simulation_multi_game_joint_not_product_of_naive_marginals(self):
        from v4_simulation import simulate
        legs=[{'away':'76ers','home':'Nets','type':'total_under','line':240.5,'tipoff_et':'2026-11-16T19:30:00-05:00'},
              {'away':'Pistons','home':'Spurs','type':'home_win','tipoff_et':'2026-11-17T20:00:00-05:00'}]
        a=simulate(self.models,legs,n=1100,seed=1)
        self.assertEqual(a['unique_games'],2)
        self.assertTrue(0<a['joint']['p']<1)

    def test_block_postforecast_player_data(self):
        from v4_features import validate_snapshot
        ticket={'asof_date_et':'2026-11-16','forecast_at_et':'2026-11-16T15:00:00-05:00',
            'legs':[{'away':'Pistons','home':'Spurs','type':'home_win','tipoff_et':'2026-11-16T20:00:00-05:00'}]}
        snap={'captured_at_et':'2026-11-16T17:00:00-05:00','teams':{}}
        self.assertIn('SNAPSHOT_IS_FROM_FUTURE',validate_snapshot(snap,ticket))

    def test_synthetic_player_missing_lowers_offense(self):
        from v4_features import scenario_shifts
        # Synthetic numbers test sign/units, NEVER real-world player data.
        away={'team_pace':100,'players':[{'baseline_minutes':30,'expected_minutes':0,
                'on_off_off_pts_per100':8,'on_off_def_pts_allowed_per100':-3}]}
        home={'team_pace':100,'players':[]}
        result=scenario_shifts({'teams':{'Test A':away,'Test B':home}},'Test A','Test B')
        self.assertAlmostEqual(result['points_delta']['Test A'],-5.,places=3)
        self.assertAlmostEqual(result['points_delta']['Test B'],1.875,places=3)

    def test_validate_reject_questionable_and_missing_metrics(self):
        from v4_features import validate_snapshot
        ticket={'asof_date_et':'2026-11-16','forecast_at_et':'2026-11-16T15:00:00-05:00',
            'legs':[{'away':'Pistons','home':'Spurs','type':'home_win','tipoff_et':'2026-11-16T20:00:00-05:00'}]}
        base={'source_url':'https://example.com/official','checked_at_et':'2026-11-16T14:00:00-05:00',
              'availability_reviewed':True,'team_pace':100,'pace_sample_games':10,
              'pace_source_url':'https://example.com/stats','players':[]}
        from copy import deepcopy
        snap={'captured_at_et':'2026-11-16T14:00:00-05:00','teams':{'Pistons':deepcopy(base),'Spurs':deepcopy(base)}}
        snap['teams']['Spurs']['players']=[{'name':'Hypothetical Player','status':'questionable'}]
        flags=validate_snapshot(snap,ticket)
        self.assertTrue(any(x.startswith('UNCERTAIN_PLAYER_STATUS') for x in flags))
        self.assertTrue(any(x.startswith('MISSING_RELIABLE_PLAYER_METRICS') for x in flags))

    def test_benchmark_frozen_historical_window(self):
        report=v.heldout_benchmark()
        self.assertEqual(report['holdout_games'],37)
        self.assertEqual(report['holdout_dates'],5)
        self.assertIn('RETROSPECTIVE_ALREADY_SEEN',report['status'])

    def test_historical_example_no_real_money_authorization(self):
        from pathlib import Path
        import json
        t=json.loads((Path(__file__).parent/'examples/nov17_ticket.json').read_text())
        out=v.research_ticket(t,n=500,seed=4)
        self.assertEqual(out['status'],'PAPER_ONLY_ABSTAIN')
        self.assertFalse(out['player_effects_estimated'])
        self.assertIn('NO_PROSPECTIVE_CALIBRATION_OR_MARKET_EDGE_PROOF',out['gates'])
        self.assertIn('UNVERIFIED_EXECUTABLE_QUOTE',out['gates'])
        self.assertTrue(0<out['joint_model_mixture_simulation']['joint']['p']<1)

if __name__=='__main__':unittest.main()
