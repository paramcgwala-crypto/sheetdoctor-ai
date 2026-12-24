import pandas as pd
from cleaner import diagnose, apply_fixes, check_rules

df = pd.DataFrame({"City": ["Raipur", " raipur", "Raipur"], "Amount": ["₹1,200", "950", "950"],
                   "Code": ["007", "008", "009"]})
ok = {(x["fix"], x["column"]) for x in diagnose(df) if x["new"] is not None}
out = apply_fixes(df, ok)
assert list(out["City"]) == ["Raipur"] * 3
assert list(out["Amount"]) == ["1200", "950", "950"]
assert list(out["Code"]) == ["007", "008", "009"]
assert apply_fixes(df, set()).equals(df)
assert len(check_rules(df, [{"column": "Amount", "kind": "min", "value": 1000}])) == 2
print("All tests passed")

from cleaner import apply_spelling
fixed = apply_spelling(pd.DataFrame({"Branch": ["Bhilay", "Durg"]}), {"Branch": {"Bhilay": "Bhilai"}})
assert list(fixed["Branch"]) == ["Bhilai", "Durg"]
print("Spelling test passed")
