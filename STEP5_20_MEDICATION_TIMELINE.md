# Step 5.20 — Medication Timeline & Exposure Overlap

Adds `engine/medication_timeline.py` and `POST /api/medications/timeline`.
Builds a bounded event timeline and identifies same-text active-ingredient date overlaps. Missing dates are represented as bounded to the requested window for display, not as confirmed exposure. An overlap is a review signal, not proof of harm. Nothing is persisted.
