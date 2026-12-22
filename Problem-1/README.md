# Feeder-level demand forecasting for grid balancing
Team NeXus · Odisha Energy Innovation Hackathon 2027 · Problem 1. **Code only: no challenge data is in this repository.**

## What it does
Cleans 15-minute feeder load (flags suspected power cuts and gaps), builds day-ahead-safe features, beats a same-slot-last-week baseline with LightGBM low/median/high forecasts, validates on a time-ordered split, rolls feeders up to substation, division and circle, and serves an operator dashboard. It also builds the Stage 2 deck and technical note from aggregated metrics.

## Requirements
Python 3.10+. `pip install -r requirements.txt`

## Run
1. Download the files yourself from the portal (Downloads › Use this data › Get links) into `data/`. Never commit the data, the download links or the manifest URL.
2. `python inspect_local.py data` prints file names and column names only. If a column is detected wrongly, set it in `config.py` (`COLS`), and add festival dates to `HOLIDAYS`.
3. `bash run_all.sh` trains and validates (writes `outputs/metrics.json`, `outputs/charts/`), then builds `outputs/deck.pdf` and `outputs/technical_note.pdf`.
4. `streamlit run app.py` opens the dashboard. Put aggregated or masked screenshots in `screenshots/` and rerun `python build_docs.py`.

`bash run_all.sh` reproduces every number in the technical note.

## Test without data
`python make_synthetic.py` then `SYNTHETIC=1 DATA_DIR=data_synth OUT_DIR=outputs_synth python forecast.py` runs the whole pipeline on made-up data. Its outputs are labelled synthetic and must not be submitted.

## Data protection
`data/`, `outputs/`, parquet and csv files are git-ignored. Charts and tables in the deck and note are aggregated. The dashboard reads local forecast files and is not deployed.
