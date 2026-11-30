"""
Example custom check. Files starting with "_" are skipped: copy this file to a name
without the underscore (e.g. order_totals.py) to turn it on, then reload the app.

check(df, roles) receives every cell as text, exactly as in the file, and returns a list
of finding(...) results (an empty list when everything is fine). Don't modify df.
"""

import pandas as pd

from core.plugins import finding

TITLE = "Signup date is not after the last activity"


def check(df, roles):
    if "signup_date" not in df.columns or "last_active" not in df.columns:
        return []                                   # not this dataset: nothing to check
    signup = pd.to_datetime(df["signup_date"], errors="coerce")
    active = pd.to_datetime(df["last_active"], errors="coerce")
    bad = signup > active
    if not bad.any():
        return []
    return [finding(
        "Customers active before they signed up",
        rows=bad,
        severity="warning",
        why="A customer cannot be active before signing up; one of the two dates is wrong.",
        fix="Check how both dates are exported (time zones, swapped columns).",
        columns=["signup_date", "last_active"],
    )]
