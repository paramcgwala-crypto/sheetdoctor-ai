# 🩺 SheetDoctor AI

Find problems in messy Excel/CSV files, approve the fixes and download a clean file.

**Live demo:** https://sheetdoctor-ai.streamlit.app

## Features

- Health score with a cell-level problem report
- Fixes for extra spaces, duplicate and empty rows, number and date formats, and capitalisation
- Nothing changes without your approval
- AI spelling suggestions, applied only after approval
- Data rules in Hindi, Hinglish or English
- Save fixes as a recipe and reuse it on next month's file

## How it works

Upload → Diagnose → Approve → Download

The LLM turns rules into JSON and suggests spellings. All data checks and edits are done by pandas.

## Privacy

- Rule check sends only column names and your rule to the LLM.
- Spelling fix is opt-in and sends the unique values of the chosen column.

## Tech stack

Python, Streamlit, pandas, openpyxl, Groq

## Run locally

```bash
git clone https://github.com/paramcgwala-crypto/sheetdoctor-ai.git
cd sheetdoctor-ai
pip install -r requirements.txt
python test_cleaner.py
python -m streamlit run app.py
```

AI features need a Groq API key, entered in the sidebar.

## Limitations

- Reads the first sheet only
- Excel formulas and formatting are not kept
- Dates are read day first
