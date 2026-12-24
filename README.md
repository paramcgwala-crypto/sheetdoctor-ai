# SheetDoctor AI
Find problems in messy Excel/CSV files, approve fixes, download a clean file.

## Features
- Health score and cell-level problem report
- Nothing changes without your approval
- Save fixes as a recipe and reuse it on next month's file
- Write rules in Hinglish; only column names and the rule go to the LLM
- AI spelling suggestions (opt-in, sends that column's unique values), applied only after approval

## Design
The LLM turns rules into JSON and suggests spellings. All data checks and edits are done by pandas.

## Run
    pip install -r requirements.txt
    python test_cleaner.py
    streamlit run app.py

## Limits
First sheet only; formulas and formatting are not kept. Dates are read day first.
