# Part 1: Loading and cleaning the data (Person 1)

**Your job:** Read the Excel and PDFs, find quality problems, give every record a trust score.

## Your files

| File | What it does |
| --- | --- |
| `veridesk/config.py` | Shared settings: folder paths, loads the YAML files, Groq model name, offline switch. Everyone imports this, so build it first. |
| `veridesk/ingest.py` | load_excel(), load_users(), load_pdf(): read files. quality_flags(): finds 9 problems. topic_of(): real topic from text. trust(): score 0-100 and Green/Amber/Red. make_passage(): builds one clean record. |
| `config/trust_rules.yaml` | Points taken off for each problem, and the band limits. |
| `data/raw/` | The provided Excel and 10 PDFs. |

## You depend on
guard.scan_document() from Part 3 (make_passage calls it to strip attack lines).

## Others depend on you
Part 2 (kb.py calls ingest to build the database), Part 3 (uses QUALITY_LABELS), Part 4 (upload tab).

## In the interview
Open your files in VS Code and point at the functions named above while you explain. Say what each one does in one simple sentence.

See MERGE_GUIDE.md for how all 4 parts join into one app.
