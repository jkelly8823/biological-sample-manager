# Biological Sample Manager

Local-first sample tracking application using Python, Streamlit, and SQLite.

## Data relationships
- Studies: primary key `study_id`.
- Study standard collection combinations map studies to default organ/fixative pairs.
- Mice: each mouse has exactly one `study_id` foreign key.
- Samples: each sample references a mouse, organ, and fixative.
- A collection can create multiple samples for one mouse and date; its entries can differ from the study defaults.
- The study for each sample is derived through `Sample -> Mouse -> Study`; it is not duplicated in Samples.
- Audit log records create/update/delete activity.

## Run on Windows
1. Install Python 3.10+ from https://www.python.org/downloads/.
2. Double-click `run_windows.bat`, or run `py -3 run.py` from this folder.

## Run on macOS/Linux

```bash
./run_unix.sh
```

Alternatively, run `python3 run.py`. Both launchers create `.venv` if needed,
install requirements when the manifest changes or dependencies are missing, and
start Streamlit from the application folder. Extra Streamlit arguments can be
passed through, for example `./run_unix.sh --server.port 8502`.

The browser opens at `http://localhost:8501`.
Light and dark palettes are configured in `.streamlit/config.toml`; switch the appearance from Streamlit's app menu.

## First use
1. Add the organs and fixatives you use.
2. In Studies, add a study and optionally define its standard organ/fixative combinations.
3. In Mice, add a mouse and assign it to a study.
4. In Samples, add a collection; the study's standard combinations are prefilled and can be changed, added, or removed for that collection.
5. Use the Search views to filter, edit, and delete records.
6. In Admin, inspect audit events or create a SQLite backup.

## Operational notes
- Intended for a single local user/computer, not simultaneous multi-user use.
- Keep backups in a separate access-controlled location.
- Parent/lookup records referenced by samples cannot be deleted.
- Sample deletion is permanent; the audit log records that deletion occurred.
- Not validated for GLP, GMP, 21 CFR Part 11, or other regulated recordkeeping requirements.
