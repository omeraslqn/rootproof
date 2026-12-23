PILOT, not part of the 60 runs. No Future AGI trace (local OpenTelemetry JSONL only).
Fixed before any run (23 Dec 2026, 10:47 TSI):
- World A = first case_id alphabetically over all worlds.
- World B = last case_id alphabetically among worlds whose complaint group differs from A's.
- Order: A k2, A k3, A k4, B k4. One repeat each. Worst case 1+1+25+25 = 52 requests (limit 60).
- Stop on a quota error or a systematic failure. No re-run to get a better answer.
