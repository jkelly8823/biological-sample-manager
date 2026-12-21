# Biological Sample Manager

Local-first sample tracking application using Python, Streamlit, and SQLite.

## Data relationships
- Studies: primary key `study_id`.
- Mice: each mouse has exactly one `study_id` foreign key.
- Samples: each sample references a mouse, organ, and fixative.
- The study for each sample is derived through `Sample -> Mouse -> Study`; it is not duplicated in Samples.
- Audit log records create/update/delete activity.

## Run on Windows
1. Extract this folder.
2. Install Python 3.10+ from https://www.python.org/downloads/.
3. Open Command Prompt in this folder and run:

```bat
py -m venv .venv
.venv\Scripts\activate
py -m pip install -r requirements.txt
streamlit run app.py
```

Or double-click `run_windows.bat`.

## Run on macOS/Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run app.py
```

The browser opens at `http://localhost:8501`.

## First use
1. Manage categories -> Studies: create a study.
2. Manage categories -> Mice: create a mouse and assign it to a study.
3. Add at least one organ and fixative.
4. Add sample: select mouse, date, organ, fixative. Study is displayed automatically.
5. Search & records: filter, edit, delete, and export results to CSV or Excel.
6. Audit & backups: inspect recent audit events and create/download a SQLite backup.

## Operational notes
- Intended for a single local user/computer, not simultaneous multi-user use.
- Keep backups in a separate access-controlled location.
- Parent/lookup records referenced by samples cannot be deleted.
- Sample deletion is permanent; the audit log records that deletion occurred.
- Not validated for GLP, GMP, 21 CFR Part 11, or other regulated recordkeeping requirements.
