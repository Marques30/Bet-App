"""Strict price-aware comparisons: no quote, fees, or validation => no value claim."""
from __future__ import annotations
import json
from pathlib import Path

def binary_evaluation(p_model,quote):
    p=float(p_model)
    if not 0<=p<=1:raise ValueError('invalid probability')
    required=('ask_cents','fee_cents','observed_at','market_rules_verified')
    if any(k not in quote or quote[k] is None for k in required):
        return {'status':'NO_EXECUTABLE_QUOTE_AND_FEES','positive_edge_established':False}
    if quote['market_rules_verified'] is not True:
        return {'status':'UNVERIFIED_SETTLEMENT_RULES','positive_edge_established':False}
    ask=float(quote['ask_cents']);fees=float(quote['fee_cents'])
    if not (0<ask<100 and 0<=fees<100):raise ValueError('invalid ask or fees')
    threshold=(ask+fees)/100
    return {'status':'RESEARCH_ONLY_UNCALIBRATED','break_even_probability':round(threshold,4),
      'point_estimate_ev_cents':round(100*p-ask-fees,2),
      'positive_edge_established':False,
      'reason':'A favorable point estimate does not establish a statistically credible edge'}

def combo_evaluation(p_model,quote):
    fields=['total_cost','max_payout','all_fees','observed_at','market_rules_verified']
    if any(quote.get(k) is None for k in fields):
        return {'status':'MISSING_EXECUTABLE_COMBO_QUOTE','positive_edge_established':False}
    if not quote['market_rules_verified']:
        return {'status':'UNKNOWN_SETTLEMENT_RULES','positive_edge_established':False}
    cost,payout,fees=(float(quote[k]) for k in fields[:3]);
    if cost<=0 or payout<=0 or fees<0:raise ValueError('invalid combo quote')
    return {'status':'RESEARCH_ONLY_UNCALIBRATED','break_even_probability':round((cost+fees)/payout,4),
            'model_expected_net_dollars':round(p_model*payout-cost-fees,2),
            'positive_edge_established':False}
