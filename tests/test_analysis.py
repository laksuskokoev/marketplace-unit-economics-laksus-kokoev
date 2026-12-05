import sys
from pathlib import Path
import pandas as pd
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.generate_data import generate
from src.analysis import calculate, verify, enrich_orders

def test_reproducibility():
    a=generate(); b=generate()
    for x,y in zip(a,b): pd.testing.assert_frame_equal(x,y)

def test_economic_identity():
    u,o,m=generate()
    ev,summary=calculate(u,o,m)
    verify(u,ev,summary)
    assert np.isclose(summary['ltv90_to_cac'],summary['contribution_90d_rub']/summary['marketing_spend_rub']).all()

def test_refund_only_handling_cost():
    users=pd.DataFrame([{'user_id':1,'channel':'X','acquired_at':'2026-01-01'}])
    orders=pd.DataFrame([{'order_id':1,'user_id':1,'ordered_at':'2026-01-02','gmv_rub':1000.,'status':'refunded'}])
    ev=enrich_orders(users,orders)
    assert ev.loc[0,'contribution_rub']==-45
    assert ev.loc[0,'net_gmv_rub']==0

def test_fulfilled_order_contribution():
    users=pd.DataFrame([{'user_id':1,'channel':'X','acquired_at':'2026-01-01'}])
    orders=pd.DataFrame([{'order_id':1,'user_id':1,'ordered_at':'2026-01-02','gmv_rub':1000.,'status':'fulfilled'}])
    ev=enrich_orders(users,orders)
    assert np.isclose(ev.loc[0,'contribution_rub'], 150+35-22-65-12)


def test_channel_with_no_orders_and_no_spend_keeps_denominators_explicit():
    users = pd.DataFrame([{'user_id': 1, 'channel': 'X', 'acquired_at': '2026-01-01'}])
    orders = pd.DataFrame(
        {'order_id': pd.Series(dtype=int), 'user_id': pd.Series(dtype=int),
         'ordered_at': pd.Series(dtype=str), 'gmv_rub': pd.Series(dtype=float),
         'status': pd.Series(dtype=str)}
    )
    marketing = pd.DataFrame([{'channel': 'X', 'marketing_spend_rub': 0.}])
    _, result = calculate(users, orders, marketing)
    row = result.iloc[0]
    assert row['acquired_users'] == 1
    assert row['orders'] == row['buyers'] == row['purchase_conversion'] == 0
    assert row['net_after_marketing_90d_rub'] == 0
    assert pd.isna(row['refund_rate'])
    assert pd.isna(row['ltv90_to_cac'])
    assert pd.isna(row['contribution_margin'])


def test_rejects_missing_spend_and_negative_gmv():
    import pytest
    users, orders, marketing = generate()
    with pytest.raises(ValueError, match='Marketing spend must be finite'):
        calculate(users, orders, marketing.assign(marketing_spend_rub=np.nan))
    with pytest.raises(ValueError, match='Order GMV must be finite'):
        calculate(users, orders.assign(gmv_rub=-1.), marketing)


def test_reconciliation_checks_generated_data_and_no_order_channels():
    from src.reconcile_sql import reconcile
    users, orders, marketing = generate()
    assert len(reconcile(users, orders, marketing)) == len(marketing)
    result = reconcile(users, orders.iloc[0:0], marketing.assign(marketing_spend_rub=0))
    assert result['orders'].eq(0).all()
    assert result['refund_rate'].isna().all()
