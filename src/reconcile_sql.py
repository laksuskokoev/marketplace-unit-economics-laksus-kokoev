"""Reconcile SQLite channel KPIs against the Python pipeline."""
import sqlite3

import pandas as pd

from src.analysis import DATA, ROOT, calculate

SQL = ROOT / 'sql' / 'analysis.sql'


def reconcile(users, orders, marketing):
    _, expected = calculate(users, orders, marketing)
    with sqlite3.connect(':memory:') as conn:
        for name, frame in [('users', users), ('orders', orders), ('marketing', marketing)]:
            frame.to_sql(name, conn, index=False)
        actual = pd.read_sql_query(SQL.read_text(encoding='utf-8'), conn)
    expected = expected[actual.columns]
    actual = actual.astype({name: float for name in actual.columns if name != "channel"})
    pd.testing.assert_frame_equal(
        expected, actual, check_dtype=False, check_exact=False, rtol=1e-10, atol=1e-8
    )
    return actual


def main():
    inputs = [pd.read_csv(DATA / f'{name}_synthetic.csv') for name in ('users', 'orders', 'marketing')]
    matched = reconcile(*inputs)
    print(f"SQLite and Python agree on {len(matched.columns) - 1} metrics across {len(matched)} channels.")


if __name__ == '__main__':
    main()
