#!/usr/bin/env bash
set -e
python inspect_local.py data > outputs_schema.txt || true   # schema only, no values
python forecast.py        # trains, validates, writes outputs/metrics.json and charts
python build_docs.py      # writes outputs/deck.pdf and outputs/technical_note.pdf
echo "Dashboard: streamlit run app.py"
