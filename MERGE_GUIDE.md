# How to merge the 4 parts into one app

Every part uses the same folder layout, so merging is just unzipping all 4 into ONE folder.

## Steps (Person 4 leads)

1. Make an empty folder, for example `VeriDesk_Final`.
2. Unzip all 4 part zips into it. Each zip holds a `veridesk/` folder; let them merge into one (choose "merge"/"replace" if asked; the only shared file is this guide).
3. You should now have:

```
veridesk/
  app.py  scripts_demo.py  README.md  requirements.txt  .env.example  .gitignore   (Part 4)
  config/  trust_rules.yaml (P1)  policy.yaml (P2)  guard.yaml (P3)
  data/raw/  Excel + 10 PDFs (P1)
  veridesk/  __init__.py (P4)  config.py ingest.py (P1)  kb.py policy.py (P2)  guard.py assistant.py (P3)
  tests/  conftest.py test_scenarios.py (P4)
```

4. Install and test:

```
cd veridesk
pip install -r requirements.txt
pytest -q                 # must show: 12 passed
```

5. Run the app with the Groq key as an environment variable (never inside the code):

```
set GROQ_API_KEY=your_key          (Windows CMD)
$env:GROQ_API_KEY="your_key"       (Windows PowerShell)
export GROQ_API_KEY=your_key       (Mac / Linux)
streamlit run app.py
```

## Build order (who needs whom)

| Order | Part | Needs first |
| --- | --- | --- |
| 1 | Part 1: config.py | nothing; everyone imports it |
| 2 | Part 3: guard.py | config.py |
| 3 | Part 1: ingest.py | config.py, guard.py |
| 4 | Part 2: kb.py, policy.py | config.py, ingest.py |
| 5 | Part 3: assistant.py | all of the above |
| 6 | Part 4: app.py, tests | everything |

## If something breaks after merging

- `ModuleNotFoundError: veridesk...` -> a file is in the wrong folder; compare with the tree above.
- `FileNotFoundError ... config/...yaml` -> a YAML file is missing; check the `config/` folder has all 3.
- Old data showing -> delete `data/veridesk.db`; it rebuilds in about 2 seconds.
