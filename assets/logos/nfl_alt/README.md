# Alternate NFL logos

One PNG per alternate mark, named `<TEAM>_<slug>.png` (for example `PHI_kelly.png`), transparent and uncropped like `../nfl_full/`.
A file belongs here only when a team's alternate look uses a mark that differs from its primary logo.
`nfl/data/alt_looks_<season>.csv` points at these files in its `alt_logo` column; `nfl/alt_looks.py` falls back to the standard logo when the column is empty or the file is missing.

No files yet. Marks to source first (logo_differs = yes): PHI Kelly Green throwback eagle, DEN throwback D.
