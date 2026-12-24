import io, json
import pandas as pd
import streamlit as st
from cleaner import diagnose, score, apply_fixes, check_rules, apply_spelling

st.set_page_config(page_title="SheetDoctor AI", page_icon="🩺", layout="wide")
st.title("🩺 SheetDoctor AI")
st.write("Upload a messy sheet, approve the fixes, download a clean file.")
key = st.sidebar.text_input("Groq API key", type="password")
model = st.sidebar.text_input("Groq model", "openai/gpt-oss-120b")

LABELS = {"empty_row": "Delete empty rows", "duplicate": "Delete duplicate rows",
          "spaces": "Trim extra spaces", "number": "Fix number format",
          "date": "Standardise dates (day first)", "case": "Unify capital/small letters"}
SAMPLE = """Customer,City,Amount,Order Date,Email
Amit,Raipur,"₹1,200",05/01/2026,amit@example.com
  Neha ,raipur,950,2026-01-07,neha@example
Ravi,Bhilai,Rs 2500,09-01-2026,ravi@example.com
Ravi,Bhilai,Rs 2500,09-01-2026,ravi@example.com
Sana,Raipur,,31/02/2026,sana@example.com
Imran,Bhilai,700,11/01/2026,imran@example.com
John,Raipur,1800,12/01/2026,john@example.com
"""

up = st.file_uploader("Excel or CSV (first sheet only)", type=["xlsx", "csv"])
sample = st.toggle("Try with sample data", value=False)
if not (up or sample):
    st.stop()

opts = dict(dtype=str, keep_default_na=False)
try:
    if up and up.name.lower().endswith("xlsx"):
        df = pd.read_excel(up, **opts)
    else:
        df = pd.read_csv(up if up else io.StringIO(SAMPLE), **opts)
except Exception as e:
    st.error(f"Could not read this file: {e}")
    st.stop()
df.columns = df.columns.astype(str)
df = df.fillna("")

issues = diagnose(df)
a, b, c = st.columns(3)
a.metric("Health score", f"{score(df, issues)}/100")
b.metric("Rows", len(df))
c.metric("Problems found", len(issues))
if issues:
    report = pd.DataFrame(issues)
    report["row"] += 2
    st.dataframe(report, hide_index=True)

st.subheader("Approve fixes")
recipe_file = st.file_uploader("Have a saved recipe? Upload it", type="json")
saved, saved_spell = set(), {}
if recipe_file:
    try:
        data = json.load(recipe_file)
        saved = {tuple(x) for x in data["fixes"]}
        saved_spell = data.get("spelling", {})
    except Exception:
        st.error("This is not a SheetDoctor recipe.")

found = sorted({(x["fix"], x["column"]) for x in issues if x["new"] is not None} | saved)
approved = {k for k in found
            if st.checkbox(f"{LABELS.get(k[0], k[0])}: {k[1]}", value=k in saved,
                           key=f"{k}-{k in saved}")}
clean = apply_fixes(df, approved)
st.subheader("Smart spelling fix")
st.caption("This sends the unique values of the chosen column to the AI. Do not use it on private data.")
col = st.selectbox("Column", list(clean.columns))
values = sorted(v for v in clean[col].unique() if v)
if len(values) > 100:
    st.info("This column has more than 100 different values. Pick a category column such as city or branch.")
elif st.button("Suggest spelling fixes", disabled=not (key and values)):
    from groq import Groq
    prompt = ("Find spelling or capital letter mistakes in these values from an Indian spreadsheet column "
              f"named {col!r}: {json.dumps(values)}. Only fix clear mistakes, never merge different names. "
              'Reply only JSON {"mapping": {"wrong": "right"}}.')
    try:
        res = Groq(api_key=key).chat.completions.create(
            model=model, temperature=0, response_format={"type": "json_object"},
            messages=[{"role": "user", "content": prompt}])
        m = json.loads(res.choices[0].message.content)["mapping"]
        m = {o: n for o, n in m.items() if o in values and isinstance(n, str) and n and n != o}
        st.session_state.setdefault("spell", {})[col] = m
        if not m:
            st.success("No spelling mistakes found.")
    except Exception as e:
        st.error(f"Spelling check failed: {e}")

spelling = {}
suggested = st.session_state.get("spell", {})
for c in clean.columns:
    for old, new in {**suggested.get(c, {}), **saved_spell.get(c, {})}.items():
        was_saved = saved_spell.get(c, {}).get(old) == new
        if old in clean[c].values and st.checkbox(f"{c}: {old} → {new}", value=was_saved,
                                                  key=f"sp-{c}-{old}-{new}-{was_saved}"):
            spelling.setdefault(c, {})[old] = new
clean = apply_spelling(clean, spelling)

st.write(f"Preview: score {score(clean, diagnose(clean))}/100")
st.dataframe(clean, hide_index=True)

export = clean.copy()
for col in export:
    filled = export[col][export[col] != ""]
    if len(filled) and filled.str.fullmatch(r"-?(0|[1-9]\d{0,10})(\.\d+)?").all():
        export[col] = pd.to_numeric(export[col].where(export[col] != ""))
buf = io.BytesIO()
with pd.ExcelWriter(buf, engine="openpyxl") as w:
    export.to_excel(w, index=False)
    for row in w.sheets["Sheet1"].iter_rows():
        for cell in row:
            if cell.data_type == "f":      # never turn uploaded text into formulas
                cell.data_type = "s"
x, y = st.columns(2)
x.download_button("Download clean Excel", buf.getvalue(), "clean.xlsx")
y.download_button("Save recipe", json.dumps({"fixes": sorted(approved), "spelling": spelling}), "recipe.json")

st.subheader("Check your own rules (Hindi, Hinglish or English)")
text = st.text_input("Rule", placeholder="Amount 500 se kam nahi hona chahiye")
st.caption("Only column names and your rule are sent to the AI, not your rows.")
if st.button("Check rule", disabled=not (key and text)):
    from groq import Groq
    prompt = (f"Columns: {list(df.columns)}. Rule: {text}\n"
              'Reply only JSON {"column": str, "kind": "required"|"min"|"max"|"allowed", '
              '"value": number, list or null}. If unsupported use kind "unsupported".')
    try:
        res = Groq(api_key=key).chat.completions.create(
            model=model, temperature=0, response_format={"type": "json_object"},
            messages=[{"role": "user", "content": prompt}])
        rule = json.loads(res.choices[0].message.content)
        if rule.get("kind") not in ("required", "min", "max", "allowed") or rule.get("column") not in df.columns:
            st.warning("I can only check required, minimum, maximum and allowed values.")
        else:
            st.write("Understood as:", rule)
            bad = check_rules(df, [{**rule, "text": text}])
            if bad:
                st.dataframe(pd.DataFrame(bad))
            else:
                st.success("All rows pass.")
    except Exception as e:
        st.error(f"Rule check failed: {e}")
