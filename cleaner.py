"""Tested pandas logic. The LLM never edits data; only this file does."""
import re
from datetime import datetime
import pandas as pd

NUM = re.compile(r"^-?(\d{1,3}(,\d{2,3})+|\d+)(\.\d+)?$")
DATES = ["%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%d-%m-%Y", "%d/%m/%Y", "%d %b %Y", "%d %B %Y"]
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def to_number(v):
    s = re.sub(r"^(₹|Rs\.?|INR)\s*", "", v.strip(), flags=re.I)
    if NUM.match(s) and not re.match(r"-?0\d", s):   # keep leading-zero IDs
        return s.replace(",", "")


def to_date(v):
    for f in DATES:
        try:
            return datetime.strptime(v.strip(), f).strftime("%Y-%m-%d")
        except ValueError:
            pass


def diagnose(df):
    """Return issues: dict(fix, column, row, old, new). new=None means report only."""
    out = []
    def add(fix, col, i, old, new):
        out.append(dict(fix=fix, column=col, row=i, old=old, new=new))

    empty = df.apply(lambda r: not any(v.strip() for v in r), axis=1)
    for i in df.index[empty]:
        add("empty_row", "(row)", i, "empty", "delete")
    for i in df.index[df.duplicated() & ~empty]:
        add("duplicate", "(row)", i, "duplicate", "delete")

    for col in df.columns:
        s = df[col][~empty]
        clean = s.map(lambda v: " ".join(v.split()))
        for i in s.index[s != clean]:
            add("spaces", col, i, s[i], clean[i])
        filled = clean[clean != ""]
        for i in clean.index[clean == ""]:
            add("blank", col, i, "", None)
        if filled.empty:
            continue
        if "email" in col.lower():
            for i, v in filled.items():
                if not EMAIL.match(v):
                    add("bad_email", col, i, v, None)
            continue
        for fix, fn in (("number", to_number), ("date", to_date)):
            parsed = filled.map(fn)
            if parsed.notna().mean() >= 0.8:
                for i, v in filled.items():
                    if parsed[i] is None or pd.isna(parsed[i]):
                        add("bad_" + fix, col, i, v, None)
                    elif parsed[i] != v:
                        add(fix, col, i, v, parsed[i])
                break
        else:
            for _, g in filled.groupby(filled.str.lower()):
                best = g.value_counts().idxmax()
                for i, v in g.items():
                    if v != best:
                        add("case", col, i, v, best)
    return out


def score(df, issues):
    cells = max(df.size, 1)
    bad = set()
    for x in issues:
        cols = df.columns if x["column"] == "(row)" else [x["column"]]
        bad.update((x["row"], c) for c in cols)
    return round(100 * (1 - len(bad) / cells))


def apply_fixes(df, approved):
    """approved: set of (fix, column). Works on any new file, so it is the recipe."""
    out = df.copy()
    # Cell fixes first; repeat so trimmed values get converted too.
    for _ in range(2):
        for x in diagnose(out):
            key = (x["fix"], x["column"])
            if key in approved and x["new"] is not None and x["column"] != "(row)":
                out.at[x["row"], x["column"]] = x["new"]
    drop = {x["row"] for x in diagnose(out)
            if x["column"] == "(row)" and (x["fix"], "(row)") in approved}
    return out.drop(index=list(drop))


def check_rules(df, rules):
    out = []
    for r in rules:
        col, kind, value = r.get("column"), r.get("kind"), r.get("value")
        if col not in df.columns:
            continue
        for i, v in df[col].items():
            v = v.strip()
            n = to_number(v)
            ok = True
            if kind == "required":
                ok = bool(v)
            elif kind == "min" and v:
                ok = n is not None and float(n) >= float(value)
            elif kind == "max" and v:
                ok = n is not None and float(n) <= float(value)
            elif kind == "allowed" and v:
                ok = v.lower() in [str(a).lower() for a in value]
            if not ok:
                out.append(dict(row=i + 2, column=col, value=v, rule=r.get("text", kind)))
    return out


def apply_spelling(df, mapping):
    """mapping: {column: {old: new}}. Replaces whole cells only."""
    out = df.copy()
    for col, m in mapping.items():
        if col in out.columns:
            out[col] = out[col].replace(m)
    return out
