#!/bin/sh
set -eu

: "${DHANVANTARI_API_TOKEN:?Set DHANVANTARI_API_TOKEN to a random secret of at least 32 characters}"

python -m database.migrate
python -m tools.import_curated_profiles
exec python main.py
