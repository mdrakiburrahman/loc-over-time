# loc-over-time

GitHub-style stacked area chart of lines added per contributor per month.

## Setup

```powershell
cd E:\git\loc-over-time
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Run

```powershell
.venv\Scripts\activate
python loc_over_time.py E:\git\...
```

Pass `--top N` to change the number of contributors shown (default 15).
